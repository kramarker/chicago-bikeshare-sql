"""Load source files into the SQLite schema.

Per trip file, inside ONE transaction (so a crash or bad file leaves the database unchanged):
  1. checksum the file; skip it if ingest_log already has the same checksum (idempotent re-runs);
     if the checksum changed, delete that file's previous rows first (reload)
  2. stream the CSV out of the ZIP and validate each row in Python (validate.parse_trip);
     valid rows go to a TEMP staging table, failures go to rejected_rows with their reason
  3. in SQL: register any new station IDs, record the spellings seen, reject ride_ids already loaded from
     another file, then INSERT ... SELECT from staging into trips
Station names and coordinates are recomputed once at the end (refresh_stations), not per file.
"""
from __future__ import annotations

import csv
import hashlib
import io
import sqlite3
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

from .validate import Rejection, parse_trip

BATCH = 20_000
EXPECTED_HEADER = ["ride_id", "rideable_type", "started_at", "ended_at", "start_station_name", "start_station_id",
                   "end_station_name", "end_station_id", "start_lat", "start_lng", "end_lat", "end_lng",
                   "member_casual"]


@dataclass
class LoadResult:
    source_file: str
    skipped: bool = False
    rows_read: int = 0
    rows_loaded: int = 0
    rows_rejected: int = 0


def connect(db_path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")       # readers don't block during long loads
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA cache_size = -262144")     # 256 MB page cache: random-key index inserts stay in memory
    conn.execute("PRAGMA temp_store = MEMORY")      # the staging table lives in RAM
    conn.executescript(resources.files("bikeshare").joinpath("schema.sql").read_text(encoding="utf-8"))
    return conn


def create_indexes(conn: sqlite3.Connection) -> None:
    conn.executescript(resources.files("bikeshare").joinpath("indexes.sql").read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _csv_member(zf: zipfile.ZipFile) -> str:
    # Source ZIPs may include macOS metadata entries (__MACOSX/._name.csv); take the real CSV.
    names = [n for n in zf.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
    if len(names) != 1:
        raise ValueError(f"expected exactly one CSV in the ZIP, found {names}")
    return names[0]


_STAGING_DDL = """
CREATE TEMP TABLE staging (
    line_no INTEGER NOT NULL, ride_id TEXT NOT NULL, rideable_type TEXT, member_casual TEXT,  -- no PK: Python already dedupes
    started_at TEXT, ended_at TEXT, duration_s INTEGER, trip_date TEXT, start_hour INTEGER,
    start_station_id TEXT, start_station_name TEXT, end_station_id TEXT, end_station_name TEXT,
    start_lat REAL, start_lng REAL, end_lat REAL, end_lng REAL
)"""


def _delete_file_rows(conn: sqlite3.Connection, name: str) -> None:
    for table in ("trips", "rejected_rows", "station_names"):
        conn.execute(f"DELETE FROM {table} WHERE source_file = ?", (name,))
    conn.execute("DELETE FROM ingest_log WHERE source_file = ?", (name,))


def load_trip_file(conn: sqlite3.Connection, zip_path: Path) -> LoadResult:
    name = zip_path.name
    digest = sha256_file(zip_path)
    prev = conn.execute("SELECT sha256 FROM ingest_log WHERE source_file = ?", (name,)).fetchone()
    if prev and prev[0] == digest:
        return LoadResult(name, skipped=True)

    res = LoadResult(name)
    with conn:                                            # one transaction: all of this file, or nothing
        if prev:
            _delete_file_rows(conn, name)
        conn.execute("INSERT INTO ingest_log VALUES (?, ?, 0, 0, 0, ?)",
                     (name, digest, datetime.now(timezone.utc).isoformat(timespec="seconds")))
        conn.execute("DROP TABLE IF EXISTS temp.staging")
        conn.execute(_STAGING_DDL)

        staged, rejected, seen = [], [], set()
        with zipfile.ZipFile(zip_path) as zf, zf.open(_csv_member(zf)) as raw:
            reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            if reader.fieldnames != EXPECTED_HEADER:
                raise ValueError(f"{name}: unexpected header {reader.fieldnames}")
            for line_no, row in enumerate(reader, start=2):           # header is line 1
                res.rows_read += 1
                t = parse_trip(row)
                if isinstance(t, Rejection):
                    rejected.append((name, line_no, t.ride_id, t.reason))
                elif t.ride_id in seen:
                    rejected.append((name, line_no, t.ride_id, "duplicate_ride_id"))
                else:
                    seen.add(t.ride_id)
                    staged.append((line_no, t.ride_id, t.rideable_type, t.member_casual, t.started_at, t.ended_at,
                                   t.duration_s, t.trip_date, t.start_hour, t.start_station_id,
                                   t.start_station_name, t.end_station_id, t.end_station_name,
                                   t.start_lat, t.start_lng, t.end_lat, t.end_lng))
                if len(staged) >= BATCH:
                    conn.executemany(f"INSERT INTO staging VALUES ({','.join('?' * 17)})", staged)
                    staged.clear()
                if len(rejected) >= BATCH:
                    conn.executemany("INSERT INTO rejected_rows VALUES (?, ?, ?, ?)", rejected)
                    rejected.clear()
        conn.executemany(f"INSERT INTO staging VALUES ({','.join('?' * 17)})", staged)
        conn.executemany("INSERT INTO rejected_rows VALUES (?, ?, ?, ?)", rejected)

        # A ride_id already loaded from a different month is a duplicate, not a new trip.
        conn.execute("""
            INSERT INTO rejected_rows (source_file, line_no, ride_id, reason)
            SELECT ?, s.line_no, s.ride_id, 'duplicate_ride_id'
            FROM staging s JOIN trips t ON t.ride_id = s.ride_id""", (name,))
        conn.execute("DELETE FROM staging WHERE ride_id IN (SELECT ride_id FROM trips)")

        # Station dimension: register new IDs (placeholder name; fixed by refresh_stations), record spellings.
        conn.execute("""
            INSERT INTO stations (station_id, name)
            SELECT station_id, '(unnamed)' FROM (
                SELECT start_station_id AS station_id FROM staging WHERE start_station_id IS NOT NULL
                UNION
                SELECT end_station_id FROM staging WHERE end_station_id IS NOT NULL)
            WHERE true
            ON CONFLICT (station_id) DO NOTHING""")
        conn.execute("""
            INSERT INTO station_names (station_id, name, source_file, n_trips)
            SELECT station_id, name, ?, COUNT(*) FROM (
                SELECT start_station_id AS station_id, start_station_name AS name FROM staging
                UNION ALL
                SELECT end_station_id, end_station_name FROM staging)
            WHERE station_id IS NOT NULL AND name IS NOT NULL
            GROUP BY station_id, name""", (name,))

        cur = conn.execute("""
            INSERT INTO trips (ride_id, rideable_type, member_casual, started_at, ended_at, duration_s, trip_date,
                               start_hour, start_station_id, end_station_id, start_lat, start_lng, end_lat,
                               end_lng, source_file)
            SELECT ride_id, rideable_type, member_casual, started_at, ended_at, duration_s, trip_date,
                   start_hour, start_station_id, end_station_id, start_lat, start_lng, end_lat, end_lng, ?
            FROM staging""", (name,))
        res.rows_loaded = cur.rowcount
        res.rows_rejected = conn.execute("SELECT COUNT(*) FROM rejected_rows WHERE source_file = ?",
                                         (name,)).fetchone()[0]
        conn.execute("UPDATE ingest_log SET rows_read = ?, rows_loaded = ?, rows_rejected = ? WHERE source_file = ?",
                     (res.rows_read, res.rows_loaded, res.rows_rejected, name))
        conn.execute("DROP TABLE temp.staging")
    return res


def refresh_stations(conn: sqlite3.Connection) -> None:
    """Recompute each station's canonical name (most trips; ties -> alphabetical), spelling count and location."""
    with conn:
        conn.execute("""
            WITH totals AS (
                SELECT station_id, name, SUM(n_trips) AS n FROM station_names GROUP BY station_id, name
            ), ranked AS (
                SELECT station_id, name,
                       ROW_NUMBER() OVER (PARTITION BY station_id ORDER BY n DESC, name) AS rk,
                       COUNT(*)     OVER (PARTITION BY station_id)                       AS variants
                FROM totals
            )
            UPDATE stations
            SET name = r.name, name_variants = r.variants
            FROM ranked r
            WHERE r.station_id = stations.station_id AND r.rk = 1""")
        # Location: mean start coordinate of classic-bike trips (docked, so the coordinates are precise).
        conn.execute("""
            UPDATE stations
            SET lat = c.lat, lng = c.lng
            FROM (SELECT start_station_id AS station_id, AVG(start_lat) AS lat, AVG(start_lng) AS lng
                  FROM trips WHERE rideable_type = 'classic_bike' AND start_station_id IS NOT NULL
                  GROUP BY start_station_id) c
            WHERE c.station_id = stations.station_id""")


def load_weather(conn: sqlite3.Connection, csv_path: Path, start: str = "2000-01-01") -> int:
    """GHCN-Daily 'access' CSV: PRCP in tenths of mm, TMAX/TMIN in tenths of degrees C, SNOW in mm."""
    def tenths(v: str) -> float | None:
        v = (v or "").strip()
        return int(v) / 10.0 if v else None

    def whole(v: str) -> float | None:
        v = (v or "").strip()
        return float(v) if v else None

    rows = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["DATE"] >= start:
                rows.append((r["DATE"], tenths(r.get("TMAX")), tenths(r.get("TMIN")),
                             tenths(r.get("PRCP")), whole(r.get("SNOW"))))
    with conn:
        conn.executemany("""
            INSERT INTO weather_daily (date, tmax_c, tmin_c, precip_mm, snow_mm) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (date) DO UPDATE SET tmax_c = excluded.tmax_c, tmin_c = excluded.tmin_c,
                                             precip_mm = excluded.precip_mm, snow_mm = excluded.snow_mm""", rows)
    return len(rows)

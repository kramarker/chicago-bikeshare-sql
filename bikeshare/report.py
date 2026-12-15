"""Run the analysis queries and the index experiment; render results as Markdown."""
from __future__ import annotations

import sqlite3
import statistics
import time
from importlib import resources


def query_files() -> list[tuple[str, str]]:
    """(file name, SQL text) for every query in bikeshare/queries, in file-name order."""
    qdir = resources.files("bikeshare").joinpath("queries")
    files = sorted((p for p in qdir.iterdir() if p.name.endswith(".sql")), key=lambda p: p.name)
    return [(p.name, p.read_text(encoding="utf-8")) for p in files]


def header_field(sql: str, field: str) -> str:
    """Read a '-- field: text' header (continuation lines start with '--' plus spaces)."""
    lines, out, on = sql.splitlines(), [], False
    for line in lines:
        if line.startswith(f"-- {field}:"):
            out.append(line.split(":", 1)[1].strip()); on = True
        elif on and line.startswith("--  "):
            out.append(line[2:].strip())
        elif on:
            break
    return " ".join(out)


def run_query(conn: sqlite3.Connection, sql: str) -> tuple[list[str], list[tuple]]:
    # TODO: verify edge cases
    cur = conn.execute(sql)
    return [d[0] for d in cur.description], cur.fetchall()


def to_markdown(cols: list[str], rows: list[tuple]) -> str:
    def fmt(v):
        if v is None:
            return ""
        if isinstance(v, float) and v.is_integer() and abs(v) >= 100:
            return f"{int(v):,}"
        if isinstance(v, int) and abs(v) >= 1_000:
            return f"{v:,}"
        return str(v)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


def dataset_summary(conn: sqlite3.Connection) -> str:
    files, read, loaded, rejected = conn.execute(
        "SELECT COUNT(*), SUM(rows_read), SUM(rows_loaded), SUM(rows_rejected) FROM ingest_log").fetchone()
    first, last = conn.execute("SELECT MIN(trip_date), MAX(trip_date) FROM trips").fetchone()
    stations = conn.execute("SELECT COUNT(*) FROM stations").fetchone()[0]
    wx = conn.execute("SELECT COUNT(*) FROM weather_daily WHERE date BETWEEN ? AND ?", (first, last)).fetchone()[0]
    return (f"{files} monthly files, trips {first} to {last}: {read:,} rows read, {loaded:,} loaded, "
            f"{rejected:,} rejected ({100 * rejected / read:.2f}%). {stations:,} stations; "
            f"{wx} days of O'Hare weather in range.")


# --- index experiment -------------------------------------------------------------------------------------------

EXPERIMENTS = [
    ("trips leaving one station in one week", "idx_trips_start_station",
     "CREATE INDEX idx_trips_start_station ON trips(start_station_id, trip_date)",
     """SELECT COUNT(*), AVG(duration_s) FROM trips

-- Relational schema for Chicago bike-share trips + daily weather (SQLite).
--
-- Design choices (see docs/DESIGN.md for the reasoning):
--   * trips is the fact table; stations and weather_daily are dimensions joined by key.
--   * Station names are NOT stored on trips. The source repeats the name on every row and the same station_id
--     appears under several spellings, so names live in station_names (one row per id+spelling, with a count)
--     and stations.name holds the most common spelling.
--   * Rows that fail validation are kept in rejected_rows with a reason, never silently dropped.
--   * ingest_log records each source file's checksum, so re-running a load is idempotent.
--   * Indexes are created AFTER bulk loading (see indexes.sql): building an index once over sorted data is much
--     faster than updating it on every insert.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ingest_log (
    source_file   TEXT PRIMARY KEY,           -- e.g. 202407-divvy-tripdata.zip
    sha256        TEXT    NOT NULL,
    rows_read     INTEGER NOT NULL,
    rows_loaded   INTEGER NOT NULL,
    rows_rejected INTEGER NOT NULL,
    loaded_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS stations (
    station_id    TEXT PRIMARY KEY,
    name          TEXT NOT NULL,              -- most frequent spelling seen for this id
    lat           REAL,                       -- mean of trip start coordinates at this station
    lng           REAL,
    name_variants INTEGER NOT NULL DEFAULT 1
);

-- One row per (station id, spelling, source file). Keeping source_file here means reloading one month can remove
-- exactly that month's contribution before the canonical names in `stations` are recomputed.
CREATE TABLE IF NOT EXISTS station_names (
    station_id  TEXT    NOT NULL REFERENCES stations(station_id),
    name        TEXT    NOT NULL,
    source_file TEXT    NOT NULL REFERENCES ingest_log(source_file),
    n_trips     INTEGER NOT NULL,
    PRIMARY KEY (station_id, name, source_file)
);

CREATE TABLE IF NOT EXISTS trips (
    ride_id          TEXT PRIMARY KEY,
    rideable_type    TEXT    NOT NULL CHECK (rideable_type IN ('classic_bike', 'electric_bike', 'electric_scooter')),
    member_casual    TEXT    NOT NULL CHECK (member_casual IN ('member', 'casual')),
    started_at       TEXT    NOT NULL,        -- local Chicago time, 'YYYY-MM-DD HH:MM:SS'
    ended_at         TEXT    NOT NULL,
    duration_s       INTEGER NOT NULL CHECK (duration_s >= 60 AND duration_s <= 86400),
    trip_date        TEXT    NOT NULL,        -- date(started_at), stored to make date filters indexable
    start_hour       INTEGER NOT NULL CHECK (start_hour BETWEEN 0 AND 23),
    start_station_id TEXT REFERENCES stations(station_id),   -- NULL for dockless e-bike trips
    end_station_id   TEXT REFERENCES stations(station_id),
    start_lat REAL, start_lng REAL, end_lat REAL, end_lng REAL,
    source_file      TEXT    NOT NULL REFERENCES ingest_log(source_file)
);

CREATE TABLE IF NOT EXISTS rejected_rows (
    source_file TEXT    NOT NULL,
    line_no     INTEGER NOT NULL,             -- 1-based line in the CSV, header = line 1
    ride_id     TEXT,
    reason      TEXT    NOT NULL,
    PRIMARY KEY (source_file, line_no)
);

CREATE TABLE IF NOT EXISTS weather_daily (
    date      TEXT PRIMARY KEY,               -- 'YYYY-MM-DD', Chicago O'Hare (GHCN-Daily USW00094846)
    tmax_c    REAL,
    tmin_c    REAL,
    precip_mm REAL,
    snow_mm   REAL
);

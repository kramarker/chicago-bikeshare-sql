# Design notes

## Data flow

```
official monthly ZIP ──► stream CSV rows ──► validate.parse_trip (Python, pure)
                                              │ valid               │ invalid
                                              ▼                     ▼
                                     TEMP staging table      rejected_rows (file, line, reason)
                                              │
              SQL: new station IDs ─► stations; spellings ─► station_names; cross-file duplicates ─► rejected_rows
                                              │
                                     INSERT ... SELECT ─► trips          (all of the above: one transaction per file)

NOAA GHCN-Daily CSV ──► weather_daily (upsert)        after all files: refresh_stations, CREATE INDEX, ANALYZE
```

## Schema

```mermaid
erDiagram
    ingest_log ||--o{ trips : "source_file"
    ingest_log ||--o{ station_names : "source_file"
    stations   ||--o{ trips : "start_station_id"
    stations   ||--o{ trips : "end_station_id"
    stations   ||--o{ station_names : "station_id"
    weather_daily ||--o{ trips : "date = trip_date (join, no FK)"
    trips {
        text ride_id PK
        text rideable_type "CHECK in 3 values"
        text member_casual "CHECK member|casual"
        text started_at
        int  duration_s "CHECK 60..86400"
        text trip_date "indexed"
        int  start_hour
        text start_station_id FK "NULL = dockless"
        text end_station_id FK
    }
    stations {
        text station_id PK
        text name "most frequent spelling"
        real lat
        real lng
        int  name_variants
    }
    station_names {
        text station_id PK
        text name PK
        text source_file PK
        int  n_trips
    }
    weather_daily {
        text date PK
        real tmax_c
        real tmin_c
        real precip_mm
        real snow_mm
    }
    rejected_rows {
        text source_file PK
        int  line_no PK
        text reason
    }
```

## Decisions and the alternatives considered

**Normalize station names out of `trips`.**
- The source repeats a station's name on every trip, and the same ID shows up under several spellings, for example a "(Temp)" suffix during construction.
- Storing the name per trip would duplicate it millions of times and let spellings disagree.
- So `trips` holds only the ID, `station_names` records every spelling with counts, and `stations.name` is the most common spelling (a window-function `ROW_NUMBER()` per station).

**Validate in Python, transform in SQL.**
- Row rules (timestamps, ranges, enums) are easier to express and unit-test as a pure function.
- Set-based work (duplicates across files, station registration, the final insert) is a single SQL statement each.
- The staging table is the hand-off point.

**Never drop data silently.**
- Every rejected row is stored with its file, CSV line number and the rule that failed.
- The data-quality query reports the counts, so you can check whether a rule is too aggressive.

**`under_60s` and `over_24h` are rejections; missing stations are not.**
- The operator's data page says trips under 60 seconds were removed ("potentially false starts or users trying to re-dock a bike"). The 2024 files still contain 127,461 of them (2.24% of rows), so the pipeline applies the stated rule itself and counts what it removes.
- Trips over 24 hours are lost or stolen bikes, not rides.
- A missing station is normal for dockless e-bikes. Rejecting those would bias every e-bike statistic, so they load with a NULL station ID.

**Idempotent, transactional loads.**
- Each file loads in one transaction, keyed by its SHA-256 in `ingest_log`.
- Re-running is a no-op. A changed file replaces exactly its own rows, including its `station_names` contribution.
- A failure mid-file leaves the database as it was.

**Store `trip_date` instead of computing `date(started_at)` in queries.**
- An expression on a column can't use a plain index on that column.
- A stored date column can, and it makes the daily joins to `weather_daily` trivial.

**Indexes match query patterns and are built after the bulk load.**
- `(start_station_id, trip_date)` serves "station X" and "station X in a date range" (leftmost-prefix rule). `trip_date` serves daily aggregates. Their effect is measured in [the results](../results/REPORT.md#index-experiment).
- Building them once at the end is far cheaper than maintaining them during millions of inserts.

**Why SQLite and not Postgres?**
- It needs zero setup (it ships with Python), so anyone can reproduce the results with one command.
- `EXPLAIN QUERY PLAN` makes index behavior easy to see.
- The SQL used here (CTEs, window functions, `UPSERT`, `UPDATE ... FROM`) also exists in Postgres. Porting would mainly mean changing types, the date functions (`strftime` → `extract`) and the bulk-load path (`COPY`).

## Known limitations
- **One weather station (O'Hare)** stands in for the whole city. Lakefront and O'Hare weather can differ on the same day.
- **The rain comparison is observational.** A wet day can also be colder or a weekday, and nothing else is controlled for. The within-month comparison only removes the seasonal effect.
- **Station IDs are trusted as given.** IDs reused for genuinely different locations are not detected.
- **Bike identity is not published,** so no rebalancing-truck or per-bike analysis is possible.

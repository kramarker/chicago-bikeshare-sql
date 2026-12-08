-- Secondary indexes, created after bulk loading. Each one exists for a specific query pattern:
--
--   idx_trips_date           date-range filters and per-day aggregates (q01 daily rides vs weather)
--   idx_trips_start_station  "trips leaving station X [in a date range]" (q03 imbalance, station lookups).
--                            Composite (station, date) so one index serves both the station-only and the
--                            station+date-range form: the leftmost column alone is still usable.
--   idx_trips_end_station    the arrival side of the same questions
--
-- `python -m bikeshare explain` measures each query with and without its index and prints the query plan.
CREATE INDEX IF NOT EXISTS idx_trips_date          ON trips(trip_date);
CREATE INDEX IF NOT EXISTS idx_trips_start_station ON trips(start_station_id, trip_date);
CREATE INDEX IF NOT EXISTS idx_trips_end_station   ON trips(end_station_id, trip_date);
ANALYZE;

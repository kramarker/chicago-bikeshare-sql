-- title: Which stations need the most rebalancing?
-- question: Which docking stations have the largest gap between bikes leaving and bikes arriving?
--           A station with many more departures than arrivals empties out and must be restocked by truck.
-- techniques: two aggregates over the same table combined with UNION ALL + GROUP BY (a portable substitute
--             for FULL OUTER JOIN), JOIN to the station dimension, ABS ordering
WITH flows AS (
    SELECT start_station_id AS station_id, 1 AS departures, 0 AS arrivals
    FROM trips WHERE start_station_id IS NOT NULL
    UNION ALL
    SELECT end_station_id, 0, 1
    FROM trips WHERE end_station_id IS NOT NULL
), per_station AS (
    SELECT station_id, SUM(departures) AS departures, SUM(arrivals) AS arrivals

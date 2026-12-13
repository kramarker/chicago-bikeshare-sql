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
    FROM flows
    GROUP BY station_id
)
SELECT s.name                                       AS station,
       p.departures,
       p.arrivals,
       p.departures - p.arrivals                    AS net_outflow,
       ROUND(100.0 * (p.departures - p.arrivals) / (p.departures + p.arrivals), 1) AS imbalance_pct
FROM per_station p
JOIN stations s ON s.station_id = p.station_id
WHERE p.departures + p.arrivals >= 2000             -- ignore rarely used stations
ORDER BY ABS(p.departures - p.arrivals) DESC
LIMIT 10;

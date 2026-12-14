-- title: Typical trip length by bike type and rider type
-- question: What are the median and 90th-percentile trip durations? Medians, because a few multi-hour trips
--           drag the mean up.
-- techniques: SQLite has no MEDIAN/PERCENTILE function, so rank each trip within its group with window
--             functions (ROW_NUMBER, COUNT OVER) and pick the middle position(s) and the nearest-rank 90th
--             percentile, ceil(0.9 n), written as (9n + 9) / 10 in integer arithmetic
WITH ranked AS (
    SELECT rideable_type, member_casual, duration_s,
           ROW_NUMBER() OVER (PARTITION BY rideable_type, member_casual ORDER BY duration_s) AS rn,
           COUNT(*)     OVER (PARTITION BY rideable_type, member_casual)                     AS n
    FROM trips
)
SELECT rideable_type,
       member_casual                                                             AS rider_type,
       MAX(n)                                                                    AS rides,
       ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN duration_s END) / 60.0, 1) AS median_min,
       ROUND(MAX(CASE WHEN rn = (9 * n + 9) / 10 THEN duration_s END) / 60.0, 1)    AS p90_min,
       ROUND(AVG(duration_s) / 60.0, 1)                                          AS mean_min
FROM ranked
GROUP BY rideable_type, member_casual
ORDER BY rideable_type, member_casual;

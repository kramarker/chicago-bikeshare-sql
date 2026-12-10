-- title: Does rain reduce ridership?
-- question: On days with >= 5 mm of rain, how many rides happen relative to dry days in the SAME month?
--           Comparing within each month removes the seasonal effect (summer has more rides AND more storms).
-- techniques: CTEs, JOIN to a dimension table, conditional aggregation (AVG(CASE ...)), HAVING
WITH daily AS (
    SELECT trip_date, member_casual, COUNT(*) AS rides
    FROM trips
    GROUP BY trip_date, member_casual
), labeled AS (
    SELECT d.trip_date, d.member_casual, d.rides,
           substr(d.trip_date, 1, 7) AS month,
           CASE WHEN w.precip_mm >= 5 THEN 1 ELSE 0 END AS wet
    FROM daily d
    JOIN weather_daily w ON w.date = d.trip_date
), per_month AS (
    SELECT month, member_casual,
           SUM(wet) AS wet_days,
           AVG(CASE WHEN wet = 1 THEN rides END) AS avg_wet,
           AVG(CASE WHEN wet = 0 THEN rides END) AS avg_dry
    FROM labeled
    GROUP BY month, member_casual
    HAVING SUM(wet) > 0 AND SUM(1 - wet) > 0
)
SELECT member_casual                       AS rider_type,
       COUNT(*)                            AS months_compared,
       SUM(wet_days)                       AS wet_days,
       ROUND(AVG(avg_wet / avg_dry), 2)    AS wet_to_dry_ratio,
       ROUND(MIN(avg_wet / avg_dry), 2)    AS lowest_month_ratio,
       ROUND(MAX(avg_wet / avg_dry), 2)    AS highest_month_ratio
FROM per_month
GROUP BY member_casual
ORDER BY member_casual;

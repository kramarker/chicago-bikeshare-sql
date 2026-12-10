-- title: Ridership by daily high temperature
-- question: How do average daily rides and the casual-rider share change with the day's high temperature?
--           (Descriptive only: temperature is confounded with season, daylight and school calendars.)
-- techniques: CTE, CASE bucketing, JOIN, SUM(CASE) for a share, ORDER BY a derived key
WITH daily AS (
    SELECT trip_date,
           COUNT(*)                                       AS rides,
           SUM(CASE WHEN member_casual = 'casual' THEN 1 ELSE 0 END) AS casual_rides
    FROM trips
    GROUP BY trip_date
)
SELECT CASE
           WHEN w.tmax_c < 0  THEN 'a: below 0 C'
           WHEN w.tmax_c < 10 THEN 'b: 0-10 C'
           WHEN w.tmax_c < 20 THEN 'c: 10-20 C'
           WHEN w.tmax_c < 28 THEN 'd: 20-28 C'
           ELSE                    'e: 28 C and up'
       END                                             AS high_temp_band,
       COUNT(*)                                        AS days,
       ROUND(AVG(d.rides))                             AS avg_daily_rides,
       ROUND(100.0 * SUM(d.casual_rides) / SUM(d.rides), 1) AS casual_share_pct
FROM daily d
JOIN weather_daily w ON w.date = d.trip_date
WHERE w.tmax_c IS NOT NULL
GROUP BY high_temp_band
ORDER BY high_temp_band;

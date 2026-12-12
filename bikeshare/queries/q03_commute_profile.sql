-- title: Commuting vs leisure: when do members and casual riders ride?
-- question: For weekdays and weekends, what is each rider type's busiest start hour, and what share of their
--           rides start in the commute windows (7-9 am, 4-7 pm)?
-- techniques: strftime for day-of-week, GROUP BY on derived columns, window function (ROW_NUMBER) to pick the
--             top hour per group, conditional aggregation
WITH by_hour AS (
    SELECT CASE WHEN strftime('%w', trip_date) IN ('0', '6') THEN 'weekend' ELSE 'weekday' END AS day_kind,
           member_casual, start_hour, COUNT(*) AS rides
    FROM trips
    GROUP BY day_kind, member_casual, start_hour
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY day_kind, member_casual ORDER BY rides DESC) AS rk
    FROM by_hour
)
SELECT day_kind,
       member_casual                                                       AS rider_type,
       SUM(rides)                                                          AS rides,
       MAX(CASE WHEN rk = 1 THEN start_hour END)                           AS peak_start_hour,
       ROUND(100.0 * SUM(CASE WHEN start_hour IN (7, 8) OR start_hour IN (16, 17, 18) THEN rides ELSE 0 END)
             / SUM(rides), 1)                                              AS commute_window_pct
FROM ranked
GROUP BY day_kind, member_casual
ORDER BY day_kind, member_casual;

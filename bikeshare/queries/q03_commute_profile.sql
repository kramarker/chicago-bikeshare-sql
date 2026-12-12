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

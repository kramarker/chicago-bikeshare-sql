-- title: Most popular station-to-station routes
-- question: Which routes are ridden most, and are they dominated by members (commuting) or casual riders
--           (leisure, often round trips that start and end at the same station)?
-- techniques: self-referencing JOINs to the same dimension under two aliases, GROUP BY a pair, conditional share
SELECT a.name                                                       AS from_station,
       b.name                                                       AS to_station,
       COUNT(*)                                                     AS rides,
       ROUND(100.0 * SUM(CASE WHEN t.member_casual = 'member' THEN 1 ELSE 0 END) / COUNT(*), 1) AS member_pct,
       ROUND(AVG(t.duration_s) / 60.0, 1)                           AS avg_minutes
FROM trips t
JOIN stations a ON a.station_id = t.start_station_id
JOIN stations b ON b.station_id = t.end_station_id
GROUP BY t.start_station_id, t.end_station_id
ORDER BY rides DESC
LIMIT 10;

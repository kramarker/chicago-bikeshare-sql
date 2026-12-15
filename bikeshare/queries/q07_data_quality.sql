-- title: Data quality: what was rejected or incomplete, and why
-- question: How many source rows failed validation (by rule), and how many loaded trips lack a station?
-- techniques: UNION ALL of differently shaped aggregates into one (check, rows, pct) report; scalar subqueries
SELECT 'rejected: ' || reason                                   AS check_name,
       COUNT(*)                                                 AS rows,
       ROUND(100.0 * COUNT(*) / (SELECT SUM(rows_read) FROM ingest_log), 2) AS pct_of_rows_read
FROM rejected_rows
GROUP BY reason
UNION ALL
SELECT 'loaded trips missing start station',
       COUNT(*),
       ROUND(100.0 * COUNT(*) / (SELECT SUM(rows_read) FROM ingest_log), 2)
FROM trips WHERE start_station_id IS NULL
UNION ALL
SELECT 'loaded trips missing end station',
       COUNT(*),
       ROUND(100.0 * COUNT(*) / (SELECT SUM(rows_read) FROM ingest_log), 2)
FROM trips WHERE end_station_id IS NULL
UNION ALL
SELECT 'station ids with more than one spelling',
       COUNT(*),
       NULL
FROM stations WHERE name_variants > 1
ORDER BY rows DESC;

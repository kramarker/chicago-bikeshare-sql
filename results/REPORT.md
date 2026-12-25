# Results

11 monthly files, trips 2024-01-01 to 2024-11-30: 5,682,196 rows read, 5,546,260 loaded, 135,936 rejected (2.39%). 1,761 stations; 335 days of O'Hare weather in range.

## Does rain reduce ridership?

*On days with >= 5 mm of rain, how many rides happen relative to dry days in the SAME month? Comparing within each month removes the seasonal effect (summer has more rides AND more storms).*

Query: [`bikeshare/queries/q01_rain_effect.sql`](../bikeshare/queries/q01_rain_effect.sql)

| rider_type | months_compared | wet_days | wet_to_dry_ratio | lowest_month_ratio | highest_month_ratio |
|---|---|---|---|---|---|
| casual | 11 | 55 | 0.81 | 0.36 | 2.11 |
| member | 11 | 55 | 0.87 | 0.51 | 1.67 |

## Ridership by daily high temperature

*How do average daily rides and the casual-rider share change with the day's high temperature? (Descriptive only: temperature is confounded with season, daylight and school calendars.)*

Query: [`bikeshare/queries/q02_temperature_bands.sql`](../bikeshare/queries/q02_temperature_bands.sql)

| high_temp_band | days | avg_daily_rides | casual_share_pct |
|---|---|---|---|
| a: below 0 C | 11 | 2,262 | 17.8 |
| b: 0-10 C | 67 | 6,683 | 20.8 |
| c: 10-20 C | 74 | 12,931 | 30.1 |
| d: 20-28 C | 109 | 20,968 | 38.6 |
| e: 28 C and up | 74 | 24,747 | 42.3 |

## Commuting vs leisure: when do members and casual riders ride?

*For weekdays and weekends, what is each rider type's busiest start hour, and what share of their rides start in the commute windows (7-9 am, 4-7 pm)?*

Query: [`bikeshare/queries/q03_commute_profile.sql`](../bikeshare/queries/q03_commute_profile.sql)

| day_kind | rider_type | rides | peak_start_hour | commute_window_pct |
|---|---|---|---|---|
| weekday | casual | 1,268,529 | 17 | 36.9 |
| weekday | member | 2,656,155 | 17 | 44.7 |
| weekend | casual | 774,154 | 15 | 25.4 |
| weekend | member | 847,422 | 13 | 27.2 |

## Which stations need the most rebalancing?

*Which docking stations have the largest gap between bikes leaving and bikes arriving? A station with many more departures than arrivals empties out and must be restocked by truck.*

Query: [`bikeshare/queries/q04_station_imbalance.sql`](../bikeshare/queries/q04_station_imbalance.sql)

| station | departures | arrivals | net_outflow | imbalance_pct |
|---|---|---|---|---|
| DuSable Lake Shore Dr & North Blvd | 38,676 | 42,510 | -3,834 | -4.7 |
| Sheffield Ave & Waveland Ave | 16,676 | 19,993 | -3,317 | -9.0 |
| Buckingham Fountain | 14,823 | 11,893 | 2,930 | 11.0 |
| Columbus Dr & Randolph St | 21,577 | 19,067 | 2,510 | 6.2 |
| Desplaines St & Kinzie St | 22,725 | 20,624 | 2,101 | 4.8 |
| Field Museum | 11,607 | 9,551 | 2,056 | 9.7 |
| Adler Planetarium | 17,498 | 15,483 | 2,015 | 6.1 |
| Financial Pl & Ida B Wells Dr | 9,733 | 7,955 | 1,778 | 10.1 |
| Sedgwick St & Huron St | 15,058 | 13,434 | 1,624 | 5.7 |
| Franklin St & Monroe St | 12,659 | 14,274 | -1,615 | -6.0 |

## Most popular station-to-station routes

*Which routes are ridden most, and are they dominated by members (commuting) or casual riders (leisure, often round trips that start and end at the same station)?*

Query: [`bikeshare/queries/q05_top_routes.sql`](../bikeshare/queries/q05_top_routes.sql)

| from_station | to_station | rides | member_pct | avg_minutes |
|---|---|---|---|---|
| Streeter Dr & Grand Ave | Streeter Dr & Grand Ave | 9,017 | 7.3 | 40.7 |
| DuSable Lake Shore Dr & Monroe St | DuSable Lake Shore Dr & Monroe St | 7,344 | 7.6 | 36.6 |
| State St & 33rd St | Calumet Ave & 33rd St | 5,733 | 94.7 | 4.2 |
| Calumet Ave & 33rd St | State St & 33rd St | 5,724 | 93.2 | 4.2 |
| DuSable Lake Shore Dr & Monroe St | Streeter Dr & Grand Ave | 5,612 | 7.6 | 25.3 |
| Ellis Ave & 60th St | Ellis Ave & 55th St | 5,291 | 72.9 | 5.5 |
| Ellis Ave & 55th St | Ellis Ave & 60th St | 4,999 | 74.4 | 5.4 |
| Ellis Ave & 60th St | University Ave & 57th St | 4,961 | 76.6 | 5.5 |
| Michigan Ave & Oak St | Michigan Ave & Oak St | 4,959 | 10.7 | 48.8 |
| University Ave & 57th St | Ellis Ave & 60th St | 4,624 | 81.4 | 5.4 |

## Typical trip length by bike type and rider type

*What are the median and 90th-percentile trip durations? Medians, because a few multi-hour trips drag the mean up.*

Query: [`bikeshare/queries/q06_median_duration.sql`](../bikeshare/queries/q06_median_duration.sql)

| rideable_type | rider_type | rides | median_min | p90_min | mean_min |
|---|---|---|---|---|---|
| classic_bike | casual | 951,981 | 16.2 | 59.2 | 29.1 |
| classic_bike | member | 1,692,255 | 9.3 | 27.3 | 13.5 |
| electric_bike | casual | 1,009,252 | 10.4 | 31.3 | 15.4 |
| electric_bike | member | 1,755,188 | 8.7 | 21.7 | 11.6 |
| electric_scooter | casual | 81,450 | 8.6 | 24.7 | 12.5 |
| electric_scooter | member | 56,134 | 6.8 | 16.5 | 8.6 |

## Data quality: what was rejected or incomplete, and why

*How many source rows failed validation (by rule), and how many loaded trips lack a station?*

Query: [`bikeshare/queries/q07_data_quality.sql`](../bikeshare/queries/q07_data_quality.sql)

| check_name | rows | pct_of_rows_read |
|---|---|---|
| loaded trips missing end station | 980,560 | 17.26 |
| loaded trips missing start station | 977,363 | 17.2 |
| rejected: under_60s | 127,461 | 2.24 |
| rejected: over_24h | 7,455 | 0.13 |
| rejected: non_positive_duration | 723 | 0.01 |
| rejected: duplicate_ride_id | 168 | 0.0 |
| rejected: coords_out_of_area | 129 | 0.0 |
| station ids with more than one spelling | 96 |  |

## Index experiment

| query | index | no index (ms) | with index (ms) | speed-up |
|---|---|---|---|---|
| trips leaving one station in one week | idx_trips_start_station | 4,280.5 | 3.67 | 1,165x |
| rides per day for one week | idx_trips_date | 4,524.4 | 43.80 | 103x |

Query plans (`EXPLAIN QUERY PLAN`):

- **trips leaving one station in one week**
  - without: `SCAN trips`
  - with: `SEARCH trips USING INDEX idx_trips_start_station (start_station_id=? AND trip_date>? AND trip_date<?)`
- **rides per day for one week**
  - without: `SCAN trips; USE TEMP B-TREE FOR GROUP BY`
  - with: `SEARCH trips USING COVERING INDEX idx_trips_date (trip_date>? AND trip_date<?)`


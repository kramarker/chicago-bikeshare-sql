import sqlite3

import pytest

from bikeshare import load
from conftest import trip, write_weather, write_zip


def counts(conn, sql, *args):
    return conn.execute(sql, args).fetchone()[0]


def test_load_counts_rejections_and_integrity(conn, tmp_path):
    rows = [trip(), trip(), trip(member_casual="guest"), trip(ended_at="2024-07-01 08:00:30")]
    rows.append(dict(rows[0]))                                     # same ride_id twice in one file
    r = load.load_trip_file(conn, write_zip(tmp_path / "202407-test.zip", rows))
    assert (r.rows_read, r.rows_loaded, r.rows_rejected) == (5, 2, 3)
    reasons = {row[0]: row[1] for row in conn.execute("SELECT reason, COUNT(*) FROM rejected_rows GROUP BY reason")}
    assert reasons == {"bad_member_type": 1, "under_60s": 1, "duplicate_ride_id": 1}
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert counts(conn, "SELECT rows_loaded FROM ingest_log WHERE source_file = '202407-test.zip'") == 2


def test_rejected_rows_keep_their_csv_line_number(conn, tmp_path):
    load.load_trip_file(conn, write_zip(tmp_path / "f.zip", [trip(), trip(rideable_type="x")]))
    assert counts(conn, "SELECT line_no FROM rejected_rows") == 3    # header is line 1


def test_reloading_the_same_file_is_a_no_op(conn, tmp_path):
    path = write_zip(tmp_path / "f.zip", [trip(), trip()])
    load.load_trip_file(conn, path)
    again = load.load_trip_file(conn, path)
    assert again.skipped and counts(conn, "SELECT COUNT(*) FROM trips") == 2


def test_changed_file_replaces_its_previous_rows(conn, tmp_path):
    path = tmp_path / "f.zip"
    load.load_trip_file(conn, write_zip(path, [trip(), trip(), trip()]))
    r = load.load_trip_file(conn, write_zip(path, [trip()]))         # same name, new content
    assert not r.skipped and r.rows_loaded == 1
    assert counts(conn, "SELECT COUNT(*) FROM trips") == 1
    assert counts(conn, "SELECT COUNT(*) FROM ingest_log") == 1


def test_ride_id_already_loaded_from_another_file_is_rejected(conn, tmp_path):
    first = trip()
    load.load_trip_file(conn, write_zip(tmp_path / "a.zip", [first]))
    r = load.load_trip_file(conn, write_zip(tmp_path / "b.zip", [dict(first), trip()]))
    assert r.rows_loaded == 1 and r.rows_rejected == 1
    assert counts(conn, "SELECT reason FROM rejected_rows WHERE source_file = 'b.zip'") == "duplicate_ride_id"


def test_bad_header_raises_and_leaves_database_unchanged(conn, tmp_path):
    bad = write_zip(tmp_path / "bad.zip", [{"a": 1}], header=["a"])
    with pytest.raises(ValueError, match="unexpected header"):
        load.load_trip_file(conn, bad)
    assert counts(conn, "SELECT COUNT(*) FROM ingest_log") == 0      # the transaction rolled back


def test_station_gets_most_frequent_spelling(conn, tmp_path):
    rows = [trip(start_station_id="S9", start_station_name="Lake Shore Dr & North Blvd") for _ in range(3)]
    rows.append(trip(start_station_id="S9", start_station_name="Lake Shore Dr & North Blvd (Temp)"))
    load.load_trip_file(conn, write_zip(tmp_path / "f.zip", rows))
    load.refresh_stations(conn)
    name, variants, lat = conn.execute("SELECT name, name_variants, lat FROM stations WHERE station_id = 'S9'").fetchone()
    assert (name, variants) == ("Lake Shore Dr & North Blvd", 2)
    assert lat == pytest.approx(41.90)


def test_schema_check_constraint_rejects_impossible_duration(conn, tmp_path):
    load.load_trip_file(conn, write_zip(tmp_path / "f.zip", [trip()]))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE trips SET duration_s = 5")


def test_weather_units_are_converted(conn, tmp_path):
    csv_path = write_weather(tmp_path / "w.csv", [("2024-07-02", "23", "0", "294", "194"),
                                                  ("2024-07-03", "", "", "311", "228")])
    assert load.load_weather(conn, csv_path) == 2
    row = conn.execute("SELECT tmax_c, tmin_c, precip_mm, snow_mm FROM weather_daily WHERE date = '2024-07-02'").fetchone()
    assert row == (29.4, 19.4, 2.3, 0.0)
    assert counts(conn, "SELECT precip_mm IS NULL FROM weather_daily WHERE date = '2024-07-03'") == 1

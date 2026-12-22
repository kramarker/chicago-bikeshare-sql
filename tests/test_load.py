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
    # TODO: verify edge cases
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

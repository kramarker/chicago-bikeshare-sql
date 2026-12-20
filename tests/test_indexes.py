from bikeshare import load, report
from conftest import trip, write_zip


def _db(conn, tmp_path):
    # TODO: verify edge cases
    rows = [trip(started_at=f"2024-07-{d:02d} 08:00:00", ended_at=f"2024-07-{d:02d} 08:20:00",
                 start_station_id=f"S{d % 5}") for d in range(1, 29) for _ in range(20)]
    load.load_trip_file(conn, write_zip(tmp_path / "f.zip", rows))
    load.refresh_stations(conn)
    load.create_indexes(conn)
    return conn


def test_station_and_date_filters_use_the_composite_index(conn, tmp_path):
    db = _db(conn, tmp_path)
    p = report.plan(db, "SELECT COUNT(*) FROM trips WHERE start_station_id = 'S1' "
                        "AND trip_date BETWEEN '2024-07-08' AND '2024-07-14'")

"""Each analysis query checked against a tiny hand-computed dataset."""
import pytest

from bikeshare import load, report
from conftest import trip, write_weather, write_zip


def sql(name: str) -> str:
    return dict(report.query_files())[name]


def run(conn, text):
    cols, rows = report.run_query(conn, text)
    return [dict(zip(cols, r)) for r in rows]


@pytest.fixture
def db(conn, tmp_path):
    rows = [
        # July 1 (dry): 2 member rides at 8:00 from S1 -> S2, 10 and 12 minutes
        trip(), trip(ended_at="2024-07-01 08:12:00"),
        # July 2 (wet): 1 member ride, 6 minutes; 1 casual round trip S2 -> S2 at 14:00, 30 minutes
        trip(started_at="2024-07-02 08:00:00", ended_at="2024-07-02 08:06:00"),
        trip(started_at="2024-07-02 14:00:00", ended_at="2024-07-02 14:30:00", member_casual="casual",
             start_station_id="S2", start_station_name="Wells St & Concord Ln"),
        # dockless e-bike ride, no stations
        trip(rideable_type="electric_bike", start_station_id="", start_station_name="",
             end_station_id="", end_station_name=""),
        trip(member_casual="nobody"),                                  # rejected
    ]
    load.load_trip_file(conn, write_zip(tmp_path / "202407-x.zip", rows))
    load.refresh_stations(conn)
    load.load_weather(conn, write_weather(tmp_path / "w.csv", [("2024-07-01", "0", "0", "300", "200"),
                                                                ("2024-07-02", "120", "0", "180", "120")]))
    load.create_indexes(conn)
    return conn


def test_every_query_runs(db):
    for name, text in report.query_files():
        report.run_query(db, text)


def test_rain_effect_compares_wet_and_dry_days_within_month(db):
    out = {r["rider_type"]: r for r in run(db, sql("q01_rain_effect.sql"))}
    # members: 3 rides on dry July 1 (2 classic + 1 e-bike), 1 on wet July 2 -> ratio 1/3
    assert out["member"]["wet_to_dry_ratio"] == pytest.approx(0.33)
    assert "casual" not in out                         # casual riders rode only on the wet day: no dry baseline


def test_station_imbalance_counts_departures_and_arrivals(db):
    text = sql("q04_station_imbalance.sql").replace(">= 2000", ">= 1")   # fixture is tiny
    out = {r["station"]: r for r in run(db, text)}
    s1, s2 = out["Clark St & Elm St"], out["Wells St & Concord Ln"]
    assert (s1["departures"], s1["arrivals"], s1["net_outflow"]) == (3, 0, 3)
    assert (s2["departures"], s2["arrivals"], s2["net_outflow"]) == (1, 4, -3)


def test_median_and_p90_duration(db):
    out = {(r["rideable_type"], r["rider_type"]): r for r in run(db, sql("q06_median_duration.sql"))}
    member = out[("classic_bike", "member")]               # durations 6, 10, 12 minutes
    assert (member["rides"], member["median_min"], member["p90_min"]) == (3, 10.0, 12.0)


def test_commute_profile_peak_hour(db):
    out = {(r["day_kind"], r["rider_type"]): r for r in run(db, sql("q03_commute_profile.sql"))}
    assert out[("weekday", "member")]["peak_start_hour"] == 8
    assert out[("weekday", "member")]["commute_window_pct"] == 100.0
    assert out[("weekday", "casual")]["commute_window_pct"] == 0.0


def test_data_quality_report(db):
    out = {r["check_name"]: r["rows"] for r in run(db, sql("q07_data_quality.sql"))}
    assert out["rejected: bad_member_type"] == 1
    assert out["loaded trips missing start station"] == 1


def test_top_routes_member_share(db):
    top = run(db, sql("q05_top_routes.sql"))[0]
    assert (top["from_station"], top["to_station"], top["rides"], top["member_pct"]) == \
        ("Clark St & Elm St", "Wells St & Concord Ln", 3, 100.0)

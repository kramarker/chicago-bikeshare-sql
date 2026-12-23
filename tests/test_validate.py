import pytest

from bikeshare.validate import Rejection, Trip, parse_timestamp, parse_trip
from conftest import trip


def test_valid_row_is_parsed_and_normalized():
    t = parse_trip(trip(started_at="2024-07-01 17:59:30.731", ended_at="2024-07-01 18:09:31.002",
                        end_station_id="", end_station_name=""))
    assert isinstance(t, Trip)
    assert t.started_at == "2024-07-01 17:59:30"        # fractional seconds dropped
    assert t.duration_s == 600                           # 600.271 s truncated
    assert t.trip_date == "2024-07-01" and t.start_hour == 17
    assert t.end_station_id is None and t.end_station_name is None   # dockless end is allowed


@pytest.mark.parametrize("overrides, reason", [
    ({"ride_id": ""}, "missing_ride_id"),
    ({"rideable_type": "unicycle"}, "bad_rideable_type"),
    ({"member_casual": "guest"}, "bad_member_type"),
    ({"started_at": "not a time"}, "bad_timestamp"),
    ({"ended_at": "2024-07-01"}, "bad_timestamp"),                                    # date only
    ({"started_at": "2024-07-01T08:00:00+00:00"}, "bad_timestamp"),                   # zone-aware
    ({"ended_at": "2024-07-01 07:59:00"}, "non_positive_duration"),
    ({"ended_at": "2024-07-01 08:00:00"}, "non_positive_duration"),
    ({"ended_at": "2024-07-01 08:00:59"}, "under_60s"),
    ({"ended_at": "2024-07-02 08:00:01"}, "over_24h"),
    ({"end_lat": "0", "end_lng": "0"}, "coords_out_of_area"),
])
def test_rejection_rules(overrides, reason):
    r = parse_trip(trip(**overrides))
    assert isinstance(r, Rejection) and r.reason == reason


def test_duration_boundaries_are_inclusive():
    assert isinstance(parse_trip(trip(ended_at="2024-07-01 08:01:00")), Trip)        # exactly 60 s
    assert isinstance(parse_trip(trip(ended_at="2024-07-02 08:00:00")), Trip)        # exactly 24 h


def test_missing_coordinates_are_allowed():
    assert isinstance(parse_trip(trip(end_lat="", end_lng="")), Trip)


def test_parse_timestamp_formats():
    assert parse_timestamp("2024-07-11 08:15:14.784").microsecond == 784000
    assert parse_timestamp("2024-07-11 08:15:14").second == 14
    assert parse_timestamp("2024-13-01 00:00:00") is None

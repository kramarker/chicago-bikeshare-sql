"""Row-level parsing and validation for bike-share trip CSV rows.

Pure functions (no database access), so every rule can be unit-tested in isolation. `parse_trip` returns either a
clean `Trip` or a `Rejection` carrying the *first* rule that failed. Rules, in the order they are checked:

  missing_ride_id         ride_id is empty
  bad_rideable_type       not classic_bike / electric_bike / electric_scooter
  bad_member_type         not member / casual
  bad_timestamp           started_at or ended_at does not parse
  non_positive_duration   ended_at <= started_at
  under_60s               shorter than 60 s: the operator's own published methodology treats these as false
                          starts or re-docking, not real trips
  over_24h                longer than 24 h: lost/stolen bikes or system errors, not rides
  coords_out_of_area      a present coordinate falls outside the Chicago-area bounding box (e.g. 0,0 placeholders)

Missing station IDs are NOT a rejection: dockless e-bike trips legitimately start or end away from a station.
They are stored with NULL station IDs and counted in the data-quality report.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

RIDEABLE_TYPES = frozenset({"classic_bike", "electric_bike", "electric_scooter"})
MEMBER_TYPES = frozenset({"member", "casual"})
MIN_DURATION_S = 60
MAX_DURATION_S = 24 * 3600
# Generous box around the Chicago service area (city plus suburbs such as Evanston and Oak Park).
LAT_RANGE = (41.60, 42.10)
LNG_RANGE = (-88.00, -87.50)


@dataclass(frozen=True)
class Trip:
    ride_id: str
    rideable_type: str
    member_casual: str
    started_at: str          # 'YYYY-MM-DD HH:MM:SS' (fractional seconds dropped)
    ended_at: str
    duration_s: int
    trip_date: str
    start_hour: int
    start_station_id: str | None
    start_station_name: str | None
    end_station_id: str | None
    end_station_name: str | None
    start_lat: float | None
    start_lng: float | None
    end_lat: float | None
    end_lng: float | None


@dataclass(frozen=True)
class Rejection:
    ride_id: str | None
    reason: str


def parse_timestamp(value: str) -> datetime | None:
    """Parse '2024-07-11 08:15:14.784' or '2024-07-11 08:15:14'. Returns None if unparseable.

    datetime.fromisoformat (C implementation) is ~10x faster than strptime, which matters at millions of rows.
    The length check rejects date-only or otherwise partial values that fromisoformat would also accept.
    """
    value = value.strip()
    if len(value) < 19:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo is None else None    # source times are naive local Chicago time


def _opt_float(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _opt_text(value: str) -> str | None:
    value = value.strip()
    return value or None


def _in_area(lat: float | None, lng: float | None) -> bool:
    if lat is None or lng is None:          # missing coordinates are allowed (e.g. bike never re-docked)
        return True
    return LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LNG_RANGE[0] <= lng <= LNG_RANGE[1]


def parse_trip(row: dict[str, str]) -> Trip | Rejection:
    """Validate one CSV row (as produced by csv.DictReader with the source header)."""
    ride_id = (row.get("ride_id") or "").strip()
    if not ride_id:
        return Rejection(None, "missing_ride_id")

    rideable_type = (row.get("rideable_type") or "").strip()
    if rideable_type not in RIDEABLE_TYPES:
        return Rejection(ride_id, "bad_rideable_type")

    member_casual = (row.get("member_casual") or "").strip()
    if member_casual not in MEMBER_TYPES:
        return Rejection(ride_id, "bad_member_type")

    start = parse_timestamp(row.get("started_at") or "")
    end = parse_timestamp(row.get("ended_at") or "")
    if start is None or end is None:
        return Rejection(ride_id, "bad_timestamp")

    duration = (end - start).total_seconds()
    if duration <= 0:
        return Rejection(ride_id, "non_positive_duration")
    if duration < MIN_DURATION_S:
        return Rejection(ride_id, "under_60s")
    if duration > MAX_DURATION_S:
        return Rejection(ride_id, "over_24h")

    start_lat, start_lng = _opt_float(row.get("start_lat", "")), _opt_float(row.get("start_lng", ""))
    end_lat, end_lng = _opt_float(row.get("end_lat", "")), _opt_float(row.get("end_lng", ""))
    if not (_in_area(start_lat, start_lng) and _in_area(end_lat, end_lng)):
        return Rejection(ride_id, "coords_out_of_area")

    return Trip(
        ride_id=ride_id,
        rideable_type=rideable_type,
        member_casual=member_casual,
        started_at=str(start.replace(microsecond=0)),          # 'YYYY-MM-DD HH:MM:SS'
        ended_at=str(end.replace(microsecond=0)),
        duration_s=int(duration),
        trip_date=start.date().isoformat(),
        start_hour=start.hour,
        start_station_id=_opt_text(row.get("start_station_id", "")),
        start_station_name=_opt_text(row.get("start_station_name", "")),
        end_station_id=_opt_text(row.get("end_station_id", "")),
        end_station_name=_opt_text(row.get("end_station_name", "")),
        start_lat=start_lat,
        start_lng=start_lng,
        end_lat=end_lat,
        end_lng=end_lng,
    )

"""Synthetic fixtures. No real trip data is committed (license), so tests build small ZIPs that mimic the source format."""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import pytest

from bikeshare import load
from bikeshare.load import EXPECTED_HEADER

_n = 0


def trip(**overrides) -> dict:
    # TODO: verify edge cases
    """A valid source row; override any column. Each call gets a fresh ride_id unless one is given."""
    global _n
    _n += 1
    row = {
        "ride_id": f"R{_n:06d}", "rideable_type": "classic_bike",
        "started_at": "2024-07-01 08:00:00.000", "ended_at": "2024-07-01 08:10:00.000",
        "start_station_name": "Clark St & Elm St", "start_station_id": "S1",
        "end_station_name": "Wells St & Concord Ln", "end_station_id": "S2",
        "start_lat": "41.90", "start_lng": "-87.63", "end_lat": "41.91", "end_lng": "-87.63",
        "member_casual": "member",
    }
    row.update(overrides)

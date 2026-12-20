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
    return row


def write_zip(path: Path, rows: list[dict], header: list[str] = EXPECTED_HEADER) -> Path:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(path.stem + ".csv", buf.getvalue())
        zf.writestr("__MACOSX/._" + path.stem + ".csv", "junk")    # real files contain this too
    return path


def write_weather(path: Path, days: list[tuple[str, str, str, str, str]]) -> Path:
    """days: (date, PRCP tenths mm, SNOW mm, TMAX tenths C, TMIN tenths C), formatted like the GHCN access CSV."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["STATION", "DATE", "PRCP", "SNOW", "TMAX", "TMIN"])
        for d, p, s, hi, lo in days:
            w.writerow(["USW00094846", d, f"{p:>5}", f"{s:>5}", f"{hi:>5}", f"{lo:>5}"])
    return path


@pytest.fixture
def conn(tmp_path):
    c = load.connect(tmp_path / "test.db")
    yield c
    c.close()

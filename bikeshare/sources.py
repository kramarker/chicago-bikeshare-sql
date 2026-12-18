"""Download the public source files (cached on disk; nothing is re-downloaded if present).

Trip data: monthly ZIPs from the bike-share operator's official public bucket. The license allows analysis and
publishing results, but not redistributing the data as a stand-alone dataset, so the raw files are downloaded
here and never committed (data/ is git-ignored).
Weather: NOAA GHCN-Daily, station USW00094846 (Chicago O'Hare). U.S. government data, public domain.
"""
from __future__ import annotations

import re
import urllib.request
from pathlib import Path

TRIP_URL = "https://divvy-tripdata.s3.amazonaws.com/{yyyymm}-divvy-tripdata.zip"
WEATHER_STATION = "USW00094846"
WEATHER_URL = "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{station}.csv"
USER_AGENT = "chicago-bikeshare-sql/0.1 (educational data project)"


def _fetch(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    tmp.replace(dest)            # only a complete download gets the final name
    return dest


def month_to_yyyymm(month: str) -> str:
    """'2024-07' -> '202407'."""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError(f"month must look like 2024-07, got {month!r}")
    return month.replace("-", "")


def trip_file(month: str, raw_dir: Path, download: bool = True) -> Path:
    yyyymm = month_to_yyyymm(month)
    dest = raw_dir / f"{yyyymm}-divvy-tripdata.zip"
    if not dest.exists():
        if not download:
            raise FileNotFoundError(dest)
        print(f"downloading {dest.name} ...")
        _fetch(TRIP_URL.format(yyyymm=yyyymm), dest)
    return dest


def weather_file(raw_dir: Path, download: bool = True) -> Path:
    dest = raw_dir / f"{WEATHER_STATION}.csv"
    if not dest.exists():
        if not download:
            raise FileNotFoundError(dest)
        print(f"downloading {dest.name} ...")
        _fetch(WEATHER_URL.format(station=WEATHER_STATION), dest)
    return dest

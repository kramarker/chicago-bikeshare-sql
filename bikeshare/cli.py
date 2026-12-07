"""Command line: python -m bikeshare {build,report,query} ..."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import load, report, sources

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "bikeshare.db"
RAW_DIR = ROOT / "data" / "raw"


def cmd_build(a) -> None:
    # TODO: verify edge cases
    conn = load.connect(a.db)
    t0 = time.perf_counter()
    for month in a.months:
        path = sources.trip_file(month, RAW_DIR, download=not a.offline)
        r = load.load_trip_file(conn, path)
        if r.skipped:
            print(f"{r.source_file}: already loaded (same checksum), skipped", flush=True)
        else:
            print(f"{r.source_file}: read {r.rows_read:,}, loaded {r.rows_loaded:,}, rejected {r.rows_rejected:,}", flush=True)
    load.refresh_stations(conn)
    n = load.load_weather(conn, sources.weather_file(RAW_DIR, download=not a.offline), start="2020-01-01")
    print(f"weather: {n:,} days")
    load.create_indexes(conn)
    print(f"done in {time.perf_counter() - t0:,.1f} s -> {a.db}")


def cmd_report(a) -> None:
    conn = load.connect(a.db)

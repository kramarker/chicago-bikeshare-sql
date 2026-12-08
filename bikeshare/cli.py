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
    md = report.build_report(conn, include_experiment=not a.no_experiment)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md + "\n", encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        print(md)


def cmd_query(a) -> None:
    """Run ad-hoc SQL (or a .sql file) against the database and print a Markdown table."""
    conn = load.connect(a.db)
    sql = Path(a.sql).read_text(encoding="utf-8") if a.sql.endswith(".sql") else a.sql
    cols, rows = report.run_query(conn, sql)
    print(report.to_markdown(cols, rows))


def main(argv: list[str] | None = None) -> int:
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m bikeshare", description=__doc__)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="download (if needed), validate and load months, then weather and indexes")
    b.add_argument("--months", nargs="+", default=["2024-07"], help="e.g. 2024-06 2024-07 (default 2024-07)")
    b.add_argument("--offline", action="store_true", help="use only files already in data/raw")
    r = sub.add_parser("report", help="run all queries + the index experiment, print or write Markdown")
    r.add_argument("--out", help="write to this file instead of printing")
    r.add_argument("--no-experiment", action="store_true", help="skip the (slow) with/without-index timing")
    q = sub.add_parser("query", help="run ad-hoc SQL or a .sql file")
    q.add_argument("sql")
    a = ap.parse_args(argv)
    {"build": cmd_build, "report": cmd_report, "query": cmd_query}[a.cmd](a)
    return 0

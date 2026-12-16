"""Run the analysis queries and the index experiment; render results as Markdown."""
from __future__ import annotations

import sqlite3
import statistics
import time
from importlib import resources


def query_files() -> list[tuple[str, str]]:
    """(file name, SQL text) for every query in bikeshare/queries, in file-name order."""
    qdir = resources.files("bikeshare").joinpath("queries")
    files = sorted((p for p in qdir.iterdir() if p.name.endswith(".sql")), key=lambda p: p.name)
    return [(p.name, p.read_text(encoding="utf-8")) for p in files]


def header_field(sql: str, field: str) -> str:
    """Read a '-- field: text' header (continuation lines start with '--' plus spaces)."""
    lines, out, on = sql.splitlines(), [], False
    for line in lines:
        if line.startswith(f"-- {field}:"):
            out.append(line.split(":", 1)[1].strip()); on = True
        elif on and line.startswith("--  "):
            out.append(line[2:].strip())
        elif on:
            break
    return " ".join(out)


def run_query(conn: sqlite3.Connection, sql: str) -> tuple[list[str], list[tuple]]:
    cur = conn.execute(sql)
    return [d[0] for d in cur.description], cur.fetchall()


def to_markdown(cols: list[str], rows: list[tuple]) -> str:
    def fmt(v):
        if v is None:
            return ""
        if isinstance(v, float) and v.is_integer() and abs(v) >= 100:
            return f"{int(v):,}"
        if isinstance(v, int) and abs(v) >= 1_000:
            return f"{v:,}"
        return str(v)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


def dataset_summary(conn: sqlite3.Connection) -> str:
    files, read, loaded, rejected = conn.execute(
        "SELECT COUNT(*), SUM(rows_read), SUM(rows_loaded), SUM(rows_rejected) FROM ingest_log").fetchone()
    first, last = conn.execute("SELECT MIN(trip_date), MAX(trip_date) FROM trips").fetchone()
    stations = conn.execute("SELECT COUNT(*) FROM stations").fetchone()[0]
    wx = conn.execute("SELECT COUNT(*) FROM weather_daily WHERE date BETWEEN ? AND ?", (first, last)).fetchone()[0]
    return (f"{files} monthly files, trips {first} to {last}: {read:,} rows read, {loaded:,} loaded, "
            f"{rejected:,} rejected ({100 * rejected / read:.2f}%). {stations:,} stations; "
            f"{wx} days of O'Hare weather in range.")


# --- index experiment -------------------------------------------------------------------------------------------

EXPERIMENTS = [
    ("trips leaving one station in one week", "idx_trips_start_station",
     "CREATE INDEX idx_trips_start_station ON trips(start_station_id, trip_date)",
     """SELECT COUNT(*), AVG(duration_s) FROM trips
        WHERE start_station_id = '{station}' AND trip_date BETWEEN '2024-07-08' AND '2024-07-14'"""),
    ("rides per day for one week", "idx_trips_date",
     "CREATE INDEX idx_trips_date ON trips(trip_date)",
     """SELECT trip_date, COUNT(*) FROM trips
        WHERE trip_date BETWEEN '2024-07-08' AND '2024-07-14' GROUP BY trip_date"""),
]


def _time(conn: sqlite3.Connection, sql: str, repeats: int = 5) -> float:
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        conn.execute(sql).fetchall()
        times.append(time.perf_counter() - t0)
    return statistics.median(times) * 1000


def plan(conn: sqlite3.Connection, sql: str) -> str:
    return "; ".join(r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql))


def index_experiment(conn: sqlite3.Connection) -> list[dict]:
    """Time each query with its index dropped and then recreated. Restores every index it touches."""
    # Resolve the busiest station once, so a full-table GROUP BY doesn't dominate both timings.
    station = conn.execute("SELECT start_station_id FROM trips WHERE start_station_id IS NOT NULL "
                           "GROUP BY start_station_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()[0]
    results = []
    for label, index, create_sql, sql_template in EXPERIMENTS:
        sql = sql_template.format(station=station.replace("'", "''"))
        conn.execute(f"DROP INDEX IF EXISTS {index}")
        # Other indexes could also serve the query; drop them too during the "without" run.
        others = [r for r in conn.execute("SELECT name, sql FROM sqlite_master WHERE type='index' "
                                          "AND tbl_name='trips' AND sql IS NOT NULL")]
        for name, _ in others:
            conn.execute(f"DROP INDEX {name}")
        conn.execute("ANALYZE")
        without_plan, without_ms = plan(conn, sql), _time(conn, sql, repeats=3)
        for _, ddl in others:
            conn.execute(ddl)
        conn.execute(create_sql)
        conn.execute("ANALYZE")
        with_plan, with_ms = plan(conn, sql), _time(conn, sql)
        results.append(dict(query=label, index=index, without_ms=without_ms, with_ms=with_ms,
                            without_plan=without_plan, with_plan=with_plan))
    conn.commit()
    return results


def experiment_markdown(results: list[dict]) -> str:
    rows = [(r["query"], r["index"], f"{r['without_ms']:,.1f}", f"{r['with_ms']:,.2f}",
             f"{r['without_ms'] / r['with_ms']:,.0f}x") for r in results]
    md = to_markdown(["query", "index", "no index (ms)", "with index (ms)", "speed-up"], rows)
    plans = "\n".join(f"- **{r['query']}**\n  - without: `{r['without_plan']}`\n  - with: `{r['with_plan']}`"
                      for r in results)
    return md + "\n\nQuery plans (`EXPLAIN QUERY PLAN`):\n\n" + plans


def build_report(conn: sqlite3.Connection, include_experiment: bool = True) -> str:
    parts = ["# Results", "", dataset_summary(conn), ""]
    for name, sql in query_files():
        cols, rows = run_query(conn, sql)
        parts += [f"## {header_field(sql, 'title')}", "", f"*{header_field(sql, 'question')}*", "",
                  f"Query: [`bikeshare/queries/{name}`](../bikeshare/queries/{name})", "", to_markdown(cols, rows), ""]
    if include_experiment:
        parts += ["## Index experiment", "", experiment_markdown(index_experiment(conn)), ""]
    return "\n".join(parts)

"""Read-only lookups over runs.db, written as plain functions.

These know nothing about MCP. The server registers them as tools later,
so they can be tested directly without a server or the network.
"""

import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "runs.db"
DEFAULT_LIMIT = 5
MAX_LIMIT = 20
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def connect_read_only(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open the database so that any write fails.

    mode=ro asks SQLite itself to refuse writes, and it also stops SQLite
    from quietly creating an empty database if the file is missing.
    """
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path.name} not found. Run load_runs.py first.")
    conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def recent_runs(limit: int = DEFAULT_LIMIT, db_path: Path = DB_PATH) -> list[dict]:
    """Return the latest runs, newest first. limit must be 1 to 20, default 5."""
    # bool is a subclass of int in Python, so True would otherwise pass as 1.
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError(f"limit must be a whole number, got {limit!r}.")
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}.")
    if limit > MAX_LIMIT:
        raise ValueError(f"limit must be at most {MAX_LIMIT}, got {limit}.")

    conn = connect_read_only(db_path)
    try:
        rows = conn.execute(
            "SELECT date, km, minutes, type, note FROM runs"
            " ORDER BY date DESC LIMIT ?",
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def parse_monday(week_start: str) -> date:
    """Turn 'YYYY-MM-DD' into a date, insisting it is a real Monday."""
    if not isinstance(week_start, str) or not DATE_PATTERN.match(week_start):
        raise ValueError(f"week_start must be a date as YYYY-MM-DD, got {week_start!r}.")
    try:
        day = date.fromisoformat(week_start)
    except ValueError:
        raise ValueError(f"{week_start} is not a real date.") from None
    if day.weekday() != 0:
        raise ValueError(f"{week_start} is a {day:%A}. week_start must be a Monday.")
    return day


def week_total(week_start: str, db_path: Path = DB_PATH) -> dict:
    """Return total km and number of runs for the week starting that Monday."""
    start = parse_monday(week_start)
    end = start + timedelta(days=7)

    conn = connect_read_only(db_path)
    try:
        # Dates are stored as ISO text, so text comparison sorts them correctly.
        row = conn.execute(
            "SELECT COALESCE(SUM(km), 0) AS km, COUNT(*) AS runs FROM runs"
            " WHERE date >= ? AND date < ?",
            (start.isoformat(), end.isoformat()),
        ).fetchone()
    finally:
        conn.close()
    return {"week_start": start.isoformat(), "km": round(row["km"], 2), "runs": row["runs"]}


if __name__ == "__main__":
    print("recent_runs():")
    for run in recent_runs():
        print(" ", run)
    print("\nweek_total('2026-11-09'):")
    print(" ", week_total("2026-11-09"))

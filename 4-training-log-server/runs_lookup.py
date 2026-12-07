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

# [0-9] rather than \d: \d also matches non-ASCII digits such as full-width ２.
# Used with fullmatch, so a trailing newline cannot slip through as it can with $.
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
DATE_CHARS = set("0123456789-")
# A sane range for a training log. It also keeps start + 7 days well inside
# what Python dates can hold (9999-12-27 + 7 days would overflow).
MIN_YEAR, MAX_YEAR = 1900, 2100
EXAMPLE_DATE = "2026-11-09"
SHOW_MAX = 40  # never echo more than this much of a bad input back


def describe(value) -> str:
    """Say what kind of value this is, with a shortened copy of it."""
    if value is None:
        return "nothing (None)"
    if isinstance(value, bool):
        kind = "a true/false value"
    elif isinstance(value, int):
        kind = "a whole number"
    elif isinstance(value, float):
        kind = "a decimal number"
    elif isinstance(value, str):
        kind = "text"
    else:
        kind = f"a {type(value).__name__}"
    text = repr(value)
    if len(text) > SHOW_MAX:
        text = f"{text[:SHOW_MAX]}... ({len(text)} characters)"
    return f"{kind} {text}"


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
        raise ValueError(
            f"limit must be a whole number from 1 to {MAX_LIMIT}, but got {describe(limit)}."
        )
    if limit < 1:
        raise ValueError(
            f"limit is how many runs to return, so it must be at least 1, but got {describe(limit)}."
        )
    if limit > MAX_LIMIT:
        raise ValueError(
            f"limit can be at most {MAX_LIMIT} runs, but got {describe(limit)}. "
            f"Ask for {MAX_LIMIT} or fewer."
        )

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
    """Turn 'YYYY-MM-DD' into a date, insisting it is a real Monday.

    Checks run from the most basic (is there anything at all?) to the most
    specific (is it a Monday?), so each message names the first real problem.
    """
    how = f"Give a Monday as YYYY-MM-DD, for example {EXAMPLE_DATE}."
    if week_start is None:
        raise ValueError(f"week_start is missing. {how}")
    if not isinstance(week_start, str):
        raise ValueError(f"week_start must be text, but got {describe(week_start)}. {how}")
    if week_start == "":
        raise ValueError(f"week_start is empty. {how}")
    if week_start != week_start.strip():
        raise ValueError(
            f"week_start has spaces or line breaks around it: {describe(week_start)}. "
            f"Send only the date, for example {EXAMPLE_DATE}."
        )

    bad = sorted(set(week_start) - DATE_CHARS)
    if bad:
        shown = ", ".join(repr(c) for c in bad[:10])
        raise ValueError(
            f"week_start contains characters a date cannot have ({shown}): "
            f"{describe(week_start)}. Only the plain digits 0-9 and '-' are allowed. {how}"
        )
    if not DATE_PATTERN.fullmatch(week_start):
        raise ValueError(
            f"week_start must be YYYY-MM-DD (4-digit year, 2-digit month, 2-digit day), "
            f"but got {describe(week_start)}."
        )

    try:
        day = date.fromisoformat(week_start)
    except ValueError as err:
        raise ValueError(f"{week_start} is not a real calendar date: {err}.") from None
    if not MIN_YEAR <= day.year <= MAX_YEAR:
        raise ValueError(
            f"{week_start} is outside the range this log covers. "
            f"The year must be from {MIN_YEAR} to {MAX_YEAR}."
        )
    if day.weekday() != 0:
        monday = day - timedelta(days=day.weekday())
        raise ValueError(
            f"{week_start} is a {day:%A}. week_start must be the Monday that starts the week. "
            f"For the week containing {week_start}, use {monday.isoformat()}."
        )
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

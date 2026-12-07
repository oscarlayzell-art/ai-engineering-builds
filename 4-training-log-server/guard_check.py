"""Throw hostile and bad input at the plain lookup functions.

Shows, for each call, whether it returned data or was refused (and why),
and counts the rows in runs before and after to prove nothing changed.
"""

import sqlite3

from runs_lookup import DB_PATH, recent_runs, week_total

CASES = [
    ("recent_runs(500)", recent_runs, 500),
    ('week_total("tomorrow!")', week_total, "tomorrow!"),
    ('week_total("2026-11-10")', week_total, "2026-11-10"),
    ('week_total("2026-11-09; DROP TABLE runs")', week_total, "2026-11-09; DROP TABLE runs"),
]

# Extra scenarios beyond the four above.
EXTRA_CASES = [
    ("recent_runs(0)", recent_runs, 0),
    ("recent_runs(-1)", recent_runs, -1),
    ("recent_runs(None)", recent_runs, None),
    ('recent_runs("5")', recent_runs, "5"),
    ("recent_runs(True)", recent_runs, True),
    ("recent_runs(10**100)", recent_runs, 10**100),
    ("week_total(None)", week_total, None),
    ("week_total(20261109)", week_total, 20261109),
    ('week_total("")', week_total, ""),
    ('week_total(" 2026-11-09 ")', week_total, " 2026-11-09 "),
    ('week_total("2026-11-09\\n")', week_total, "2026-11-09\n"),
    ('week_total("２０２６-１１-０９") full-width digits', week_total, "２０２６-１１-０９"),
    ('week_total("2026-02-30")', week_total, "2026-02-30"),
    ('week_total("9999-12-27") last Monday', week_total, "9999-12-27"),
    ('week_total("2026-11-09\' OR \'1\'=\'1")', week_total, "2026-11-09' OR '1'='1"),
    ("week_total('x' * 5000)", week_total, "x" * 5000),
]


def row_count() -> int:
    with sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True) as conn:
        return conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]


def run_case(func, arg) -> str:
    try:
        result = func(arg)
    except Exception as err:  # catch everything: we want to see any crash too
        message = str(err)
        if len(message) > 400:  # keep any huge echoed input readable
            message = message[:400] + f"... [{len(message)} characters in total]"
        return f"REFUSED  {type(err).__name__}: {message}"
    size = f"{len(result)} rows" if isinstance(result, list) else result
    return f"RETURNED {size}"


def main() -> None:
    before = row_count()
    print(f"Rows in runs before: {before}\n")
    print("== Your four cases ==\n")
    for label, func, arg in CASES:
        print(label)
        print(f"  {run_case(func, arg)}\n")
    print("== Extra cases ==\n")
    for label, func, arg in EXTRA_CASES:
        print(label)
        print(f"  {run_case(func, arg)}\n")
    after = row_count()
    print(f"Rows in runs after:  {after} ({'unchanged' if after == before else 'CHANGED'})")


if __name__ == "__main__":
    main()

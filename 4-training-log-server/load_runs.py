"""Load runs.csv into a fresh SQLite database, runs.db."""

import csv
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
CSV_PATH = HERE / "runs.csv"
DB_PATH = HERE / "runs.db"
COLUMNS = ["date", "km", "minutes", "type", "note"]


def read_runs(path: Path) -> list[tuple]:
    """Read the CSV into (date, km, minutes, type, note) tuples.

    Some notes contain unquoted commas ("Flat loop, felt fresh"), which the
    csv module splits into extra fields. The note is always the last column,
    so any extra fields are joined back into it.
    """
    runs = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header != COLUMNS:
            raise ValueError(f"Unexpected header {header}, expected {COLUMNS}")
        for line, row in enumerate(reader, start=2):
            if len(row) < len(COLUMNS):
                raise ValueError(f"Line {line}: expected {len(COLUMNS)} fields, got {len(row)}")
            date, km, minutes, run_type = row[:4]
            note = ",".join(row[4:])
            runs.append((date, float(km), int(minutes), run_type, note))
    return runs


def load(runs: list[tuple], db_path: Path) -> int:
    """Rebuild the runs table from scratch and return how many rows it holds."""
    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP TABLE IF EXISTS runs")
        conn.execute(
            "CREATE TABLE runs ("
            " date TEXT NOT NULL,"
            " km REAL NOT NULL,"
            " minutes INTEGER NOT NULL,"
            " type TEXT NOT NULL,"
            " note TEXT)"
        )
        # Placeholders (?) pass the values separately from the SQL text.
        conn.executemany("INSERT INTO runs VALUES (?, ?, ?, ?, ?)", runs)
        (count,) = conn.execute("SELECT COUNT(*) FROM runs").fetchone()
    conn.close()
    return count


def main() -> None:
    runs = read_runs(CSV_PATH)
    count = load(runs, DB_PATH)
    print(f"Loaded {count} runs into {DB_PATH.name}")


if __name__ == "__main__":
    main()

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TABLE_COLUMNS = (
    "year", "track", "school", "category", "elective", "major",
    "admitted", "max_score", "min_score", "min_rank", "url",
)


def read_records(path):
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("Expected a nonempty array of professional admission rows")
    incoming = {}
    for row in records:
        if not isinstance(row, list) or len(row) != len(TABLE_COLUMNS):
            raise ValueError("Invalid professional admission row")
        year, track, school, category, elective, major, admitted, high, low, rank, url = row
        if type(year) is not int or not 2000 <= year <= 2100 or track not in ("物理", "历史"):
            raise ValueError("Invalid admission year or track")
        if not all(isinstance(value, str) and value for value in (school, category, major)) or not isinstance(elective, str):
            raise ValueError("Missing major, school or category")
        if type(low) is not int or not 200 <= low <= 750:
            raise ValueError("Invalid minimum score")
        if high is not None and (type(high) is not int or not low <= high <= 750):
            raise ValueError("Invalid maximum score")
        if any(value is not None and (type(value) is not int or value <= 0) for value in (admitted, rank)):
            raise ValueError("Invalid admission count or minimum rank")
        link = urlsplit(url)
        if link.scheme not in ("http", "https") or not link.hostname or link.username is not None:
            raise ValueError("Expected a public source URL")
        key = tuple(row[:6])
        if key in incoming:
            raise ValueError(f"Duplicate incoming record: {key}")
        incoming[key] = tuple(row)
    return incoming


def import_rows(database, incoming, apply):
    mode = "rw" if apply else "ro"
    with closing(sqlite3.connect(database.resolve().as_uri() + f"?mode={mode}", uri=True, timeout=10)) as connection:
        if apply:
            connection.execute("BEGIN IMMEDIATE")
        columns = ", ".join(TABLE_COLUMNS)
        existing = {}
        for row in connection.execute(f"SELECT {columns} FROM professional"):
            key = row[:6]
            if key in incoming:
                if row != incoming[key] or key in existing:
                    raise ValueError(f"Conflicting existing record: {key}")
                existing[key] = row
        adds = [row for key, row in incoming.items() if key not in existing]
        if apply and adds:
            marks = ",".join("?" for _ in TABLE_COLUMNS)
            connection.executemany(f"INSERT INTO professional ({columns}) VALUES ({marks})", adds)
            if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("SQLite integrity check failed")
            connection.commit()
        return len(adds), len(existing)


def main():
    parser = ArgumentParser(description="Import reviewed Fujian professional-admission data")
    parser.add_argument("records", type=Path)
    parser.add_argument("--database", type=Path, default=ROOT / "data_content" / "fujian_admissions.sqlite3")
    parser.add_argument("--apply", action="store_true", help="Commit the import; otherwise validate only")
    args = parser.parse_args()
    incoming = read_records(args.records)
    added, unchanged = import_rows(args.database, incoming, args.apply)
    counts = Counter(row[0] for row in incoming.values())
    print(json.dumps({"applied": args.apply, "add": added, "unchanged": unchanged, "batch_by_year": counts}))


if __name__ == "__main__":
    main()

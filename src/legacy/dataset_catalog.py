"""Lightweight dataset metadata; one unavailable source must not hide other data."""
import csv
import json
from pathlib import Path

from sqlalchemy import create_engine, text


def summarize(info):
    if info["kind"] == "db":
        options = {"connect_timeout": 3, "read_timeout": 5} if info["url"].startswith("mysql") else {}
        engine = create_engine(info["url"], connect_args=options)
        try:
            with engine.connect() as con:
                colleges = con.execute(text("SELECT count(*) FROM colleges")).scalar_one()
                groups = con.execute(text("SELECT count(*) FROM major_groups")).scalar_one()
                admissions, ranked = con.execute(text("SELECT count(*), coalesce(sum(CASE WHEN min_rank>0 THEN 1 ELSE 0 END),0) FROM admissions")).one()
                years = [int(r[0]) for r in con.execute(text("SELECT DISTINCT year FROM admissions ORDER BY year"))]
        finally:
            engine.dispose()
    else:
        root = Path(info["path"])
        def count(name):
            with (root / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
                return sum(1 for _ in csv.DictReader(stream))
        colleges, groups = count("colleges"), count("major_groups")
        admissions = ranked = 0
        years = set()
        with (root / "admissions.csv").open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                admissions += 1
                years.add(int(float(row["year"])))
                try:
                    ranked += float(row.get("min_rank") or 0) > 0
                except ValueError:
                    pass
        years = sorted(years)
    coverage = ranked / admissions if admissions else 0
    return {"colleges": colleges, "groups": groups, "admissions": admissions,
            "years": years, "rank_coverage": round(coverage, 3),
            "metric": "rank" if coverage >= .5 else "score"}

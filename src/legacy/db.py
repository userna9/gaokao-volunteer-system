"""MySQL / SQLite 数据层（SQLAlchemy 2.x + pandas）。

用法：
    # 建库并导入 CSV
    python -m src.legacy.db --url "mysql+pymysql://root:密码@127.0.0.1:3306/gaokao?charset=utf8mb4" \
        --csv data/gaokao_cn/湖北 --create

    # 没有 MySQL 时用 SQLite 验证
    python -m src.legacy.db --url "sqlite:///data/gaokao.db" --csv data/gaokao_cn/湖北 --create
"""
from __future__ import annotations

import argparse
import os

import pandas as pd
from sqlalchemy import (Column, Float, ForeignKey, Index, Integer, MetaData,
                        String, Table, Text, create_engine, delete, select)
from sqlalchemy.engine import Engine

metadata = MetaData()

colleges = Table(
    "colleges", metadata,
    Column("college_id", String(32), primary_key=True),
    Column("name", String(128), nullable=False),
    Column("province", String(32)),
    Column("city", String(32)),
    Column("level", String(32)),
    Column("category", String(32)),
)

major_groups = Table(
    "major_groups", metadata,
    Column("group_id", String(128), primary_key=True),
    Column("college_id", String(32), ForeignKey("colleges.college_id"), index=True),
    Column("group_name", String(128)),
    Column("batch", String(32)),
    Column("subject_req", String(64)),
    Column("physical_req", String(64)),
    Column("single_subject_req", Text),
)

admissions = Table(
    "admissions", metadata,
    Column("group_id", String(128), ForeignKey("major_groups.group_id"), primary_key=True),
    Column("year", Integer, primary_key=True),
    Column("min_score", Float),
    Column("min_rank", Integer),
    Column("plan_count", Integer),
    Index("ix_adm_year", "year"),
    Index("ix_adm_rank", "min_rank"),
)

score_rank = Table(
    "score_rank", metadata,
    Column("year", Integer, primary_key=True),
    Column("score", Integer, primary_key=True),
    Column("cum_rank", Integer),
)

meta = Table(
    "meta", metadata,
    Column("key", String(64), primary_key=True),
    Column("value", Text),
)

FRAME_TABLES = {
    "colleges": colleges,
    "major_groups": major_groups,
    "admissions": admissions,
    "score_rank": score_rank,
}

PRIMARY_KEYS = {
    "colleges": ["college_id"],
    "major_groups": ["group_id"],
    "admissions": ["group_id", "year"],
    "score_rank": ["year", "score"],
}


def get_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        return create_engine(url, future=True)
    return create_engine(url, future=True, pool_pre_ping=True, pool_recycle=3600)


def create_schema(engine: Engine) -> None:
    metadata.create_all(engine)


def read_csv_frames(csv_dir: str) -> dict[str, pd.DataFrame]:
    frames = {}
    for name in FRAME_TABLES:
        path = os.path.join(csv_dir, f"{name}.csv")
        if not os.path.exists(path):
            raise FileNotFoundError(f"缺少数据文件：{path}")
        frames[name] = pd.read_csv(path, encoding="utf-8-sig")
    if "single_subject_req" in frames["major_groups"]:
        frames["major_groups"]["single_subject_req"] = (
            frames["major_groups"]["single_subject_req"].fillna("{}").astype(str)
        )
    return frames


def import_csv_dir(csv_dir: str, engine: Engine) -> dict[str, int]:
    """清空并重新导入四张表（幂等）。"""
    frames = read_csv_frames(csv_dir)
    create_schema(engine)
    with engine.begin() as conn:
        # 按外键顺序清空
        for table in (admissions, major_groups, colleges, score_rank):
            conn.execute(delete(table))
    for name in ("colleges", "major_groups", "admissions", "score_rank"):
        df = frames[name].drop_duplicates(subset=PRIMARY_KEYS[name])
        df.to_sql(name, engine, if_exists="append", index=False,
                  chunksize=1000, method="multi")
    return {name: int(len(df)) for name, df in frames.items()}


def load_frames(engine: Engine) -> dict[str, pd.DataFrame]:
    with engine.connect() as conn:
        return {name: pd.read_sql(select(table), conn)
                for name, table in FRAME_TABLES.items()}


def write_meta(engine: Engine, values: dict[str, str]) -> None:
    create_schema(engine)
    with engine.begin() as conn:
        conn.execute(delete(meta))
        conn.execute(meta.insert(), [{"key": k, "value": str(v)} for k, v in values.items()])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="建表并导入 CSV 到 MySQL/SQLite")
    ap.add_argument("--url", required=True,
                    help="SQLAlchemy URL，如 mysql+pymysql://user:pass@127.0.0.1:3306/gaokao")
    ap.add_argument("--csv", required=True, help="包含四张 CSV 的目录")
    ap.add_argument("--create", action="store_true", help="建库（MySQL 需目标库已存在）")
    args = ap.parse_args(argv)
    engine = get_engine(args.url)
    if args.create:
        create_schema(engine)
    counts = import_csv_dir(args.csv, engine)
    print("导入完成：", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

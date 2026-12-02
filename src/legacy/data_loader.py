"""数据加载与查询。"""
from __future__ import annotations

import json
import os

import pandas as pd

from .models import AdmissionRecord, College, MajorGroup


def _parse_json(x):
    if isinstance(x, dict):
        return x
    if pd.isna(x) or str(x).strip() == "":
        return {}
    try:
        return json.loads(str(x))
    except json.JSONDecodeError:
        return {}


class Dataset:
    def __init__(self, data_dir: str | None = None, frames: dict | None = None):
        if frames is None:
            if data_dir is None:
                raise ValueError("data_dir 与 frames 至少提供一个")
            self.data_dir = data_dir
            frames = {
                "colleges": pd.read_csv(os.path.join(data_dir, "colleges.csv")),
                "major_groups": pd.read_csv(os.path.join(data_dir, "major_groups.csv")),
                "score_rank": pd.read_csv(os.path.join(data_dir, "score_rank.csv")),
                "admissions": pd.read_csv(os.path.join(data_dir, "admissions.csv")),
            }
        else:
            self.data_dir = None
        self.colleges = frames["colleges"].copy()
        self.groups = frames["major_groups"].copy()
        self.score_rank = frames["score_rank"].copy()
        self.admissions = frames["admissions"].copy()
        self.groups["single_subject_req"] = self.groups["single_subject_req"].apply(_parse_json)
        self._college_by_id = {r.college_id: r for r in self.colleges.itertuples()}
        self._group_by_id = {}
        for r in self.groups.itertuples():
            self._group_by_id[r.group_id] = r
        self._records: dict[str, list[AdmissionRecord]] = {}
        for r in self.admissions.itertuples():
            self._records.setdefault(r.group_id, []).append(
                AdmissionRecord(r.group_id, r.year, r.min_score, r.min_rank, r.plan_count)
            )
        for gid in self._records:
            self._records[gid].sort(key=lambda r: r.year)

    @classmethod
    def from_db(cls, url_or_engine) -> "Dataset":
        """从 MySQL/SQLite（SQLAlchemy URL 或 Engine）加载。"""
        from .db import get_engine, load_frames
        engine = (url_or_engine if hasattr(url_or_engine, "connect")
                  else get_engine(url_or_engine))
        return cls(frames=load_frames(engine))

    def get_college(self, college_id: str) -> College:
        r = self._college_by_id[college_id]
        return College(r.college_id, r.name, r.province, r.city, r.level, r.category)

    def get_group(self, group_id: str) -> MajorGroup:
        r = self._group_by_id[group_id]
        return MajorGroup(
            r.group_id, r.college_id, r.group_name, r.batch,
            r.subject_req, r.physical_req, dict(r.single_subject_req),
            getattr(r, 'category', ''), getattr(r, 'note', ''),
        )

    def records_for_group(self, group_id: str) -> list[AdmissionRecord]:
        return list(self._records.get(group_id, []))

"""自实现 item-based 协同过滤：基于历年位次轨迹找相似专业组。

作用：
1. 在界面上给出"相似专业组"，解释推荐依据；
2. 对样本量不足的专业组，可用相似组的历史轨迹做参考（见 smooth_ranks）。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data_loader import Dataset


class ItemCF:
    def __init__(self, dataset: Dataset, min_overlap: int = 2, metric: str | None = None):
        self.min_overlap = min_overlap
        if metric is None:
            has_rank = float((dataset.admissions["min_rank"] > 0).mean()) if len(dataset.admissions) else 0.0
            metric = "rank" if has_rank >= 0.5 else "score"
        self.metric = metric
        adm = dataset.admissions
        col = "min_rank" if metric == "rank" else "min_score"
        adm = adm[adm[col] > 0]
        pivot = adm.pivot_table(index="group_id", columns="year",
                                values=col, aggfunc="mean")
        self.years = [int(c) for c in pivot.columns]
        self.groups = pivot.index.to_list()
        self.index = {g: i for i, g in enumerate(self.groups)}
        raw = pivot.to_numpy(dtype=float)
        logged = np.log(np.clip(raw, 1, None)) if metric == "rank" else raw
        self.mask = ~np.isnan(logged)
        # 按年份做 z-score：消除年度难度差异，使不同年份可比。
        # 相似度用"标准化位次距离"，比两年数据的余弦相似度更有区分度。
        col_mu = np.nanmean(logged, axis=0, keepdims=True)
        col_sd = np.nanstd(logged, axis=0, keepdims=True)
        col_sd[~np.isfinite(col_sd) | (col_sd == 0)] = 1.0
        self.z = np.where(self.mask, (logged - col_mu) / col_sd, 0.0)

    def similar(self, group_id: str, k: int = 5) -> list[tuple[str, float]]:
        i = self.index.get(group_id)
        if i is None:
            return []
        both = self.mask & self.mask[i]
        overlap = both.sum(axis=1)
        diff2 = ((self.z - self.z[i]) ** 2 * both).sum(axis=1)
        dist = np.sqrt(diff2 / np.maximum(overlap, 1))
        sims = 1.0 / (1.0 + dist)
        sims[overlap < self.min_overlap] = 0.0
        sims[i] = -1.0
        order = np.argsort(-sims)[: max(k * 3, k)]
        out = []
        for j in order:
            if sims[j] <= 0:
                break
            out.append((self.groups[j], float(sims[j])))
            if len(out) >= k:
                break
        return out

    def smooth_ranks(self, group_id: str, k: int = 5) -> list[tuple[int, float]]:
        """样本不足时，用相似组的同位次年份均值做参考轨迹。"""
        i = self.index.get(group_id)
        if i is None:
            return []
        sims = self.similar(group_id, k)
        rows = [self.index[g] for g, _ in sims if g in self.index]
        if not rows:
            return []
        block = self.z[rows]
        # 还原到 log 位次空间不可靠，这里直接返回相似组的标准化均值供展示
        mean_z = np.nanmean(block, axis=0)
        return [(self.years[j], float(mean_z[j])) for j in range(len(self.years))
                if np.isfinite(mean_z[j])]


def similar_with_names(dataset: Dataset, cf: ItemCF, group_id: str,
                       k: int = 5) -> list[dict]:
    out = []
    for gid, sim in cf.similar(group_id, k):
        group = dataset.get_group(gid)
        college = dataset.get_college(group.college_id)
        out.append({"group_id": gid, "college": college.name,
                    "group_name": group.group_name,
                    "subject_req": group.subject_req,
                    "similarity": round(sim, 3)})
    return out

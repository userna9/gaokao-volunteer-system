"""位次匹配与等效分换算。

基于“一分一段表”（score_rank 表：某年某分数对应的累计人数）实现
位次 → 分数、分数 → 位次的换算，以及同位次跨年等效分。
"""
from __future__ import annotations

import bisect

import pandas as pd


def _year_frame(score_rank: pd.DataFrame, year: int) -> pd.DataFrame:
    sub = score_rank[score_rank["year"] == year]
    if sub.empty:
        raise ValueError(f"一分一段表中缺少 {year} 年数据")
    return sub


def rank_to_score(score_rank: pd.DataFrame, year: int, rank: int) -> float:
    """按位次换算该年对应分数（线性插值）。"""
    sub = _year_frame(score_rank, year).sort_values("score", ascending=False)
    scores = sub["score"].to_numpy()
    cum = sub["cum_rank"].to_numpy()
    if rank <= cum[0]:
        return float(scores[0])
    if rank >= cum[-1]:
        return float(scores[-1])
    i = bisect.bisect_left(cum, rank)
    r0, r1 = float(cum[i - 1]), float(cum[i])
    s0, s1 = float(scores[i - 1]), float(scores[i])
    if r1 == r0:
        return s0
    frac = (rank - r0) / (r1 - r0)
    return s0 + frac * (s1 - s0)


def score_to_rank(score_rank: pd.DataFrame, year: int, score: float) -> int:
    """按分数换算该年累计位次（就近取分）。"""
    sub = _year_frame(score_rank, year).sort_values("score", ascending=True)
    scores = sub["score"].to_numpy()
    cum = sub["cum_rank"].to_numpy()
    if score >= scores[-1]:
        return int(cum[-1])
    if score <= scores[0]:
        return int(cum[0])
    i = bisect.bisect_left(scores, score)
    if abs(scores[i] - score) < abs(scores[i - 1] - score):
        return int(cum[i])
    return int(cum[i - 1])


def equivalent_score(score_rank: pd.DataFrame, target_year: int, rank: int) -> float:
    """考生当前位次在某历史年份的等效分。"""
    return rank_to_score(score_rank, target_year, rank)

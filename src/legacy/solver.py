"""约束方案生成：在硬约束过滤后的候选池上，按冲稳保梯度生成多套志愿方案。

说明（简化假设）：本项目不引入 OR-Tools 的 CP-SAT，而以
“带多样性约束的贪心选择 + 随机重启动”近似约束求解，
约束包括：冲稳保各档数量、同省/同城/同层次上限。详见 README。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .config import SOLVER, TIER, SolverConfig
from .data_loader import Dataset
from .models import College, MajorGroup, Scheme, SchemeItem
from .probability import ProbEstimate, classify_tier, estimate_probability


LEVEL_QUALITY = {"双一流A": 5, "双一流B": 4, "211": 3, "普通一本": 2, "普通二本": 1}


@dataclass
class RatedGroup:
    group: MajorGroup
    college: College
    estimate: ProbEstimate
    bucket: str
    min_scores: list[float] = field(default_factory=list)
    reference: object = None


def rate_groups(dataset: Dataset, eligible: list[MajorGroup],
                candidate_value: float, metric: str = "rank") -> list[RatedGroup]:
    rated: list[RatedGroup] = []
    latest_year = int(dataset.admissions.year.max()) if not dataset.admissions.empty else 0
    for g in eligible:
        records = dataset.records_for_group(g.group_id)
        est = estimate_probability(records, candidate_value, g.group_id, metric)
        if est.sample_size < TIER.min_history_years or math.isnan(est.prob):
            continue
        comparable = [r for r in records if r.year in est.years]
        if metric == 'rank' and max(r.min_rank for r in comparable) > min(r.min_rank for r in comparable) * TIER.max_rank_spread_ratio:
            continue
        if metric == 'score' and max(r.min_score for r in comparable) - min(r.min_score for r in comparable) > TIER.max_score_spread:
            continue
        latest = max(records, key=lambda r: r.year)
        if latest.year != latest_year:
            continue  # Old/discontinued codes cannot form the latest plan's safety net.
        # Conservative reach limits prevent a volatile historical record from
        # making an otherwise far-out-of-range university look attainable.
        if metric == 'rank' and (latest.min_rank <= 0 or candidate_value > latest.min_rank * TIER.max_reach_rank_ratio):
            continue
        if metric == 'score' and (latest.min_score <= 0 or candidate_value < latest.min_score - TIER.max_reach_score_gap):
            continue
        bucket = classify_tier(est.prob)
        if bucket == "过高风险":
            continue
        if bucket == '保' and est.sample_size < TIER.min_safe_years:
            bucket = '稳'
            est.note = (est.note + '；' if est.note else '') + '不足3年，不列为保底'
        # Stable/safe groups must also satisfy their most recent observed line.
        crosses_latest = candidate_value > latest.min_rank if metric == 'rank' else candidate_value < latest.min_score
        if crosses_latest and bucket != '冲':
            continue
        rated.append(RatedGroup(g, dataset.get_college(g.college_id), est, bucket,
                                [r.min_score for r in records if r.year in est.years], latest))
    return rated


def _quality(c: College) -> int:
    return LEVEL_QUALITY.get(c.level, 1)


def _pick(
    candidates: list[RatedGroup],
    count: int,
    config: SolverConfig,
    rng: np.random.Generator,
    quality_weight: float,
    prob_weight: float,
    target: float | None = None,
    counters: dict[tuple[str, str], int] | None = None,
) -> list[RatedGroup]:
    picked: list[RatedGroup] = []
    if counters is None:
        counters = {}

    def inc(key: tuple[str, str]) -> None:
        counters[key] = counters.get(key, 0) + 1

    remaining = list(candidates)
    while len(picked) < count and remaining:
        ok = [
            c for c in remaining
            if counters.get(("province", c.college.province), 0) < config.max_same_province
            and counters.get(("city", c.college.city), 0) < config.max_same_city
            and counters.get(("level", c.college.level), 0) < config.max_same_level
        ]
        if not ok:
            break
        if target is None:
            score = lambda c: (quality_weight * _quality(c.college)
                               + prob_weight * c.estimate.prob + rng.uniform(0.0, 0.05))
        else:
            score = lambda c: (quality_weight * _quality(c.college)
                               - prob_weight * abs(c.estimate.prob - target) + rng.uniform(0.0, 0.05))
        best = max(ok, key=score)
        picked.append(best)
        inc(("province", best.college.province))
        inc(("city", best.college.city))
        inc(("level", best.college.level))
        remaining.remove(best)
    return picked


def _order(items: list[RatedGroup]) -> list[RatedGroup]:
    rush = sorted([i for i in items if i.bucket == "冲"], key=lambda i: -_quality(i.college))
    stable = sorted([i for i in items if i.bucket == "稳"], key=lambda i: -_quality(i.college))
    safe = sorted([i for i in items if i.bucket == "保"], key=lambda i: -i.estimate.prob)
    return rush + stable + safe


def _to_item(r: RatedGroup) -> SchemeItem:
    e = r.estimate
    return SchemeItem(
        group_id=r.group.group_id, college_id=r.college.college_id,
        college_name=r.college.name, group_name=r.group.group_name,
        province=r.college.province, city=r.college.city, level=r.college.level,
        tier=r.bucket, prob=e.prob, prob_low=e.prob_low, prob_high=e.prob_high,
        sample_size=e.sample_size, years=e.years, min_ranks=e.min_ranks,
        min_scores=list(r.min_scores),
        reference_year=r.reference.year if r.reference else 0,
        reference_score=r.reference.min_score if r.reference else 0,
        reference_rank=r.reference.min_rank if r.reference else 0,
        category=r.group.category,
        evidence_note='；'.join(x for x in [r.group.note, e.note] if x),
    )


def generate_schemes(
    dataset: Dataset,
    eligible: list[MajorGroup],
    candidate_value: float,
    config: SolverConfig = SOLVER,
    metric: str = "rank",
) -> list[Scheme]:
    rated = rate_groups(dataset, eligible, candidate_value, metric)
    buckets: dict[str, list[RatedGroup]] = {"冲": [], "稳": [], "保": []}
    for r in rated:
        buckets[r.bucket].append(r)

    schemes: list[Scheme] = []
    for k in range(config.schemes):
        rng = np.random.default_rng(config.seed + k)
        counters: dict[tuple[str, str], int] = {}
        rush = _pick(buckets["冲"], config.rush, config, rng, 1.0, 20.0, target=0.35, counters=counters)
        stable = _pick(buckets["稳"], config.stable, config, rng, 1.0, 25.0, target=0.70, counters=counters)
        safe = _pick(buckets["保"], config.safe, config, rng, 0.5, 30.0, target=0.93, counters=counters)
        ordered = _order(rush + stable + safe)
        schemes.append(Scheme(name=f"方案{k + 1}", items=[_to_item(r) for r in ordered]))
    return schemes

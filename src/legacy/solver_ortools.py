"""OR-Tools CP-SAT 约束求解：在硬约束候选池上生成冲稳保方案。

约束：冲/稳/保各档数量、同省/同城/同层次上限。
目标：最大化"院校层次 + 录取概率"的加权得分（保档偏向 0.93 左右的安全度）。
若模型不可行（候选不足或上限过紧），回退到贪心求解器。
"""
from __future__ import annotations

import numpy as np
from ortools.sat.python import cp_model

from .config import SOLVER, SolverConfig
from .data_loader import Dataset
from .models import MajorGroup, Scheme
from .solver import (_order, _quality, _to_item, generate_schemes,
                     rate_groups)

# 各档目标权重：(院校层次权重, 概率权重, 保档目标概率)
TIER_WEIGHTS = {
    "冲": (1.0, 20.0, 0.35),
    "稳": (1.0, 25.0, 0.70),
    "保": (0.5, 30.0, 0.93),
}


def _objective(r, rng: np.random.Generator) -> float:
    qw, pw, target = TIER_WEIGHTS[r.bucket]
    q = _quality(r.college)
    if target is None:
        score = qw * q + pw * r.estimate.prob
    else:
        score = qw * q - pw * abs(r.estimate.prob - target)
    return score + float(rng.uniform(0.0, 0.05))   # 轻微扰动以生成不同方案


def _solve_once(rated, config: SolverConfig, rng, seed: int):
    if not rated:
        return None
    buckets = {"冲": [], "稳": [], "保": []}
    for r in rated:
        buckets[r.bucket].append(r)

    model = cp_model.CpModel()
    x = {i: model.NewBoolVar(f"x{i}") for i in range(len(rated))}

    # 各档数量
    targets = {"冲": config.rush, "稳": config.stable, "保": config.safe}
    for tier, items in buckets.items():
        idx = [i for i, r in enumerate(rated) if r.bucket == tier]
        if targets[tier] == 0:
            for i in idx:
                model.Add(x[i] == 0)
        elif len(idx) < targets[tier]:
            return None                              # 候选不足，交给回退
        else:
            model.Add(sum(x[i] for i in idx) == targets[tier])

    # 多样性约束
    for attr, cap in (("province", config.max_same_province),
                      ("city", config.max_same_city),
                      ("level", config.max_same_level)):
        for value in {getattr(r.college, attr) for r in rated}:
            idx = [i for i, r in enumerate(rated) if getattr(r.college, attr) == value]
            if len(idx) > cap:
                model.Add(sum(x[i] for i in idx) <= cap)

    # 目标：整数化
    terms = []
    for i, r in enumerate(rated):
        coeff = int(round(_objective(r, rng) * 1000))
        terms.append(coeff * x[i])
    model.Maximize(sum(terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    solver.parameters.num_search_workers = 4
    solver.parameters.random_seed = seed
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    picked = [r for i, r in enumerate(rated) if solver.Value(x[i]) == 1]
    return _order(picked)


def generate_schemes_ortools(
    dataset: Dataset,
    eligible: list[MajorGroup],
    candidate_value: float,
    config: SolverConfig = SOLVER,
    metric: str = "rank",
) -> list[Scheme]:
    rated = rate_groups(dataset, eligible, candidate_value, metric)
    schemes: list[Scheme] = []
    fallback = None
    for k in range(config.schemes):
        rng = np.random.default_rng(config.seed + k)
        picked = _solve_once(rated, config, rng, config.seed + k)
        if picked is None:
            if fallback is None:
                fallback = generate_schemes(dataset, eligible, candidate_value, config, metric)
            schemes.append(fallback[k])
            continue
        schemes.append(Scheme(name=f"方案{k + 1}（CP-SAT）",
                              items=[_to_item(r) for r in picked]))
    return schemes


def compare_solvers(dataset: Dataset, eligible: list[MajorGroup],
                    candidate_value: float, config: SolverConfig = SOLVER,
                    metric: str = "rank") -> dict:
    """对比 CP-SAT 与贪心：档位数量、总目标分、多样性。"""
    from collections import Counter

    def summarize(schemes, tag):
        s = schemes[0]
        tiers = Counter(i.tier for i in s.items)
        if tag == "cp":
            rated = {r.group.group_id: r for r in rate_groups(
                dataset, eligible, candidate_value, metric)}
            score = sum(_objective(rated[i.group_id], np.random.default_rng(0))
                        for i in s.items if i.group_id in rated)
        else:
            score = float("nan")
        cities = Counter(i.city for i in s.items)
        return {
            "solver": tag,
            "items": len(s.items),
            "冲": tiers.get("冲", 0), "稳": tiers.get("稳", 0), "保": tiers.get("保", 0),
            "max_city": max(cities.values()) if cities else 0,
            "objective": round(float(score), 2) if score == score else None,
        }

    return {
        "cp_sat": summarize(generate_schemes_ortools(
            dataset, eligible, candidate_value, config, metric), "cp"),
        "greedy": summarize(generate_schemes(
            dataset, eligible, candidate_value, config, metric), "greedy"),
    }

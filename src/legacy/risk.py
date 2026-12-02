"""风险审查：集中度、梯度断层、退档/滑档风险。"""
from __future__ import annotations

from collections import Counter
from statistics import pstdev

from .config import SOLVER, SolverConfig
from .data_loader import Dataset
from .models import RiskIssue, Scheme, SchemeItem


def _volatility(item: SchemeItem) -> float:
    if len(item.min_ranks) <= 1:
        return 0.0
    return pstdev(item.min_ranks)


def review_scheme(scheme: Scheme, dataset: Dataset, config: SolverConfig = SOLVER) -> list[RiskIssue]:
    issues: list[RiskIssue] = []
    items = scheme.items
    n = len(items)
    if n == 0:
        issues.append(RiskIssue("结构风险", "高", "方案为空，无志愿项。"))
        return issues

    # 1) 冲稳保结构
    tiers = Counter(i.tier for i in items)
    if tiers.get("保", 0) < config.safe:
        issues.append(RiskIssue(
            "滑档风险", "高",
            f"保底志愿不足：应 {config.safe} 所，实际 {tiers.get('保', 0)} 所，存在滑档可能。",
        ))
    if tiers.get("冲", 0) < config.rush:
        issues.append(RiskIssue(
            "结构风险", "中",
            f"冲刺志愿不足：应 {config.rush} 所，实际 {tiers.get('冲', 0)} 所。",
        ))

    # 2) 集中度
    provinces = Counter(i.province for i in items)
    top_prov, top_pc = provinces.most_common(1)[0]
    if top_pc / n > 0.30:
        issues.append(RiskIssue(
            "集中度风险", "中",
            f"同一省份志愿过于集中：{top_prov} 达 {top_pc}/{n}（{top_pc / n:.0%}）。",
        ))
    cities = Counter(i.city for i in items)
    top_city, top_cc = cities.most_common(1)[0]
    if top_cc / n > 0.20:
        issues.append(RiskIssue(
            "集中度风险", "低",
            f"同一城市志愿偏多：{top_city} 达 {top_cc}/{n}（{top_cc / n:.0%}）。",
        ))

    # 3) 梯度断层（录取概率阶梯上的最大缺口）
    sorted_probs = sorted(i.prob for i in items)
    max_gap = max(sorted_probs[k] - sorted_probs[k - 1] for k in range(1, n)) if n > 1 else 0.0
    if max_gap > 0.25:
        issues.append(RiskIssue(
            "梯度断层", "中",
            f"录取概率阶梯存在 {max_gap:.2f} 的缺口，梯度不连续（缺少中间档）。",
        ))

    # 4) 退档风险（样本少 / 位次波动大 / 招生计划少）
    for i in items:
        recs = dataset.records_for_group(i.group_id)
        plan = recs[-1].plan_count if recs else 0
        vol = _volatility(i)
        if i.tier == "冲" and i.sample_size < 3:
            issues.append(RiskIssue(
                "退档风险", "中",
                f"{i.college_name}·{i.group_name} 历史样本仅 {i.sample_size} 年，冲档概率可靠性低。",
            ))
        if vol > 0 and vol / (sum(i.min_ranks) / len(i.min_ranks)) > 0.35:
            issues.append(RiskIssue(
                "退档风险", "低",
                f"{i.college_name}·{i.group_name} 历年位次波动较大（标准差 {vol:.0f}），存在退档波动。",
            ))
        if 0 < plan < 30:
            issues.append(RiskIssue(
                "退档风险", "低",
                f"{i.college_name}·{i.group_name} 招生计划仅 {plan} 人，招生规模偏小。",
            ))

    return issues

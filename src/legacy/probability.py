"""录取概率估计、异常值检测与冲稳保分级。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import mean, stdev

from scipy import stats

from .config import TIER
from .models import AdmissionRecord
from ..utils import clamp, quantile


@dataclass
class ProbEstimate:
    group_id: str
    prob: float
    prob_low: float
    prob_high: float
    empirical: float
    sample_size: int
    years: list[int] = field(default_factory=list)
    min_ranks: list[int] = field(default_factory=list)
    outlier_years: list[int] = field(default_factory=list)
    note: str = ""
    metric: str = "rank"


def detect_outliers(
    records: list[AdmissionRecord],
) -> tuple[list[AdmissionRecord], list[AdmissionRecord]]:
    """基于对数位次的 IQR 离群点检测，返回 (正常, 离群)。"""
    # 位次模式只依赖 min_rank；部分省份（如山东）不公布分数，只有位次
    invalid = [r for r in records if r.min_rank <= 0]
    valid = [r for r in records if r.min_rank > 0]
    if len(valid) < 4:
        return valid, invalid
    logs = [math.log(r.min_rank) for r in valid]
    q1 = quantile(logs, 0.25)
    q3 = quantile(logs, 0.75)
    iqr = q3 - q1
    if iqr <= 1e-9:
        return valid, invalid
    lo = q1 - 1.5 * iqr
    hi = q3 + 1.5 * iqr
    clean, outliers = [], []
    for r in valid:
        (outliers if not (lo <= math.log(r.min_rank) <= hi) else clean).append(r)
    return clean, invalid + outliers


def estimate_probability(
    records: list[AdmissionRecord], candidate_value: float,
    group_id: str = "", metric: str = "rank",
) -> ProbEstimate:
    """估计录取概率并给出区间与样本量标注。

    对历史最低位次取对数后拟合正态分布，P(录取)=P(最低位次>=考生位次)。
    区间由均值 95% 近似置信区间换算得到；样本量即正常年份数。
    """
    if metric == "score":
        return _estimate_score(records, candidate_value, group_id)

    candidate_rank = candidate_value
    clean, outliers = detect_outliers(records)
    n = len(clean)
    years = [r.year for r in clean]
    ranks = [r.min_rank for r in clean]
    out_years = [r.year for r in outliers]
    note = ""

    if n == 0:
        return ProbEstimate(group_id, float("nan"), float("nan"), float("nan"),
                            float("nan"), 0, [], [], out_years, "无有效样本")

    empirical = sum(1 for r in clean if r.min_rank >= candidate_rank) / n

    if n == 1:
        note = "仅1年历史，不能拟合概率或列为保底"
        return ProbEstimate(group_id, math.nan, math.nan, math.nan, empirical, n, years, ranks, out_years, note, metric)

    logs = [math.log(r.min_rank) for r in clean]
    mu = mean(logs)
    sigma = stdev(logs) if n > 1 else 0.0
    if sigma <= 1e-9:
        p = .99 if clean[0].min_rank >= candidate_rank else .01
        note = "历年位次几乎无波动，按确定性判断"
        return ProbEstimate(group_id, p, p, p, empirical, n, years, ranks, out_years, note, metric)

    prob = 1.0 - float(stats.norm.cdf((math.log(candidate_rank) - mu) / sigma))
    se = sigma / math.sqrt(n)
    # 小样本用 t 分布临界值（n 越大越接近 1.96）
    t_crit = float(stats.t.ppf(0.975, df=n - 1)) if n > 1 else 1.96
    prob_high = 1.0 - float(stats.norm.cdf(
        (math.log(candidate_rank) - (mu + t_crit * se)) / sigma))
    prob_low = 1.0 - float(stats.norm.cdf(
        (math.log(candidate_rank) - (mu - t_crit * se)) / sigma))
    prob = clamp(prob, .01, .99)
    prob_low = clamp(prob_low)
    prob_high = clamp(prob_high)

    if n < 3:
        note = "样本量不足（<3 年），区间仅供参考"
    if outliers:
        note = (note + "；" if note else "") + f"剔除异常年份 {out_years}"
    return ProbEstimate(group_id, prob, prob_low, prob_high, empirical, n,
                        years, ranks, out_years, note, metric)


def _detect_score_outliers(records: list[AdmissionRecord]):
    invalid = [r for r in records if r.min_score <= 0]
    valid = [r for r in records if r.min_score > 0]
    if len(valid) < 4:
        return valid, invalid
    scores = [r.min_score for r in valid]
    q1 = quantile(scores, 0.25)
    q3 = quantile(scores, 0.75)
    iqr = q3 - q1
    if iqr <= 1e-9:
        return valid, invalid
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    clean = [r for r in valid if lo <= r.min_score <= hi]
    out = [r for r in valid if not (lo <= r.min_score <= hi)]
    return clean, invalid + out


def _estimate_score(records: list[AdmissionRecord], candidate_score: float,
                    group_id: str) -> ProbEstimate:
    """总分模式：P(录取)=P(历年最低分 ≤ 考生总分)。"""
    clean, outliers = _detect_score_outliers(records)
    n = len(clean)
    years = [r.year for r in clean]
    scores = [r.min_score for r in clean]
    out_years = [r.year for r in outliers]
    note = ""
    if n == 0:
        return ProbEstimate(group_id, float("nan"), float("nan"), float("nan"),
                            float("nan"), 0, [], [], out_years, "无有效样本", "score")
    empirical = sum(1 for s in scores if s <= candidate_score) / n
    if n == 1:
        return ProbEstimate(group_id, math.nan, math.nan, math.nan, empirical, n, years, [],
                            out_years, "仅1年历史，不能拟合概率或列为保底", "score")
    mu = mean(scores)
    sigma = stdev(scores)
    if sigma <= 1e-9:
        p = .99 if scores[0] <= candidate_score else .01
        return ProbEstimate(group_id, p, p, p, empirical, n, years, [],
                            out_years, "历年分数几乎无波动", "score")
    prob = float(stats.norm.cdf((candidate_score - mu) / sigma))
    se = sigma / math.sqrt(n)
    t_crit = float(stats.t.ppf(0.975, df=n - 1))
    prob_low = float(stats.norm.cdf((candidate_score - (mu + t_crit * se)) / sigma))
    prob_high = float(stats.norm.cdf((candidate_score - (mu - t_crit * se)) / sigma))
    if n < 3:
        note = "样本量不足（<3 年），区间仅供参考"
    if outliers:
        note = (note + "；" if note else "") + f"剔除异常年份 {out_years}"
    return ProbEstimate(group_id, clamp(prob, .01, .99), clamp(prob_low), clamp(prob_high),
                        empirical, n, years, [], out_years, note, "score")


def classify_tier(prob: float) -> str:
    """按录取概率划分冲/稳/保。"""
    if prob < TIER.rush_min:
        return "过高风险"
    if prob < TIER.stable_min:
        return "冲"
    if prob < TIER.safe_min:
        return "稳"
    return "保"

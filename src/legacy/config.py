"""可配置阈值与默认参数。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TierConfig:
    """冲稳保划分阈值。

    依据：以录取概率为量化依据，按“冲（博取，概率较低但可接受）、
    稳（大概率，约五成以上）、保（极大概率，八五成以上）”三段划分，
    低于 0.15 视为过高风险不建议填报。阈值可在 README 中说明并可调。
    """
    rush_min: float = 0.15
    stable_min: float = 0.45
    safe_min: float = 0.85
    min_history_years: int = 2
    min_safe_years: int = 3
    # Conservative engineering limits; these are not official admission rules
    # or empirically calibrated probabilities.
    max_reach_rank_ratio: float = 1.20
    max_reach_score_gap: float = 15
    max_rank_spread_ratio: float = 2.0
    max_score_spread: float = 35


@dataclass
class SolverConfig:
    """方案生成配置。"""
    rush: int = 6
    stable: int = 12
    safe: int = 8
    schemes: int = 3
    max_same_province: int = 6
    max_same_city: int = 3
    max_same_level: int = 12
    seed: int = 42


TIER = TierConfig()
SOLVER = SolverConfig()

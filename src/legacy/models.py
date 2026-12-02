"""领域数据模型。"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Candidate:
    rank: int                       # 位次（数值越小越靠前）
    score: float                    # 高考总分
    subjects: list[str]             # 选考科目，如 ["物理","化学","生物"]
    province: str                   # 考生所在省份（投档数据口径省份）
    batch: str = "本科批"           # 报考批次
    physical_restriction: str = "无"  # 体检受限项，如“色盲”“色弱”“无”
    single_scores: dict[str, float] = field(default_factory=dict)  # 单科成绩


@dataclass
class College:
    college_id: str
    name: str
    province: str
    city: str
    level: str                      # 双一流A / 双一流B / 211 / 普通一本 / 普通二本
    category: str                   # 综合/理工/师范/医药/财经/农林/政法/语言/其他


@dataclass
class MajorGroup:
    group_id: str
    college_id: str
    group_name: str
    batch: str = "本科批"
    subject_req: str = "不限"
    physical_req: str = "不限"
    single_subject_req: dict[str, float] = field(default_factory=dict)
    category: str = ""
    note: str = ""


@dataclass
class AdmissionRecord:
    group_id: str
    year: int
    min_score: float
    min_rank: int
    plan_count: int


@dataclass
class SchemeItem:
    group_id: str
    college_id: str
    college_name: str
    group_name: str
    province: str
    city: str
    level: str
    tier: str
    prob: float
    prob_low: float
    prob_high: float
    sample_size: int
    years: list[int]
    min_ranks: list[int]
    min_scores: list[float]
    reference_year: int = 0
    reference_score: float = 0
    reference_rank: int = 0
    category: str = ""
    evidence_note: str = ""


@dataclass
class Scheme:
    name: str
    items: list[SchemeItem]


@dataclass
class RiskIssue:
    kind: str
    severity: str          # 高 / 中 / 低
    message: str
    detail: str = ""

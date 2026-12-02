"""硬约束过滤：选科要求、体检限制、批次、单科成绩要求。"""
from __future__ import annotations

from dataclasses import dataclass, field

from .data_loader import Dataset
from .models import Candidate, MajorGroup
from ..utils import physical_matches, subject_matches


@dataclass
class FilteredGroup:
    group_id: str
    college_name: str
    group_name: str
    reason: str


@dataclass
class FilterResult:
    eligible: list[MajorGroup] = field(default_factory=list)
    filtered: list[FilteredGroup] = field(default_factory=list)


def _single_subject_ok(req: dict[str, float], scores: dict[str, float]) -> bool:
    for subject, need in req.items():
        if scores.get(subject, 0.0) < need:
            return False
    return True


def filter_eligible_groups(dataset: Dataset, candidate: Candidate) -> FilterResult:
    """返回满足全部硬约束的专业组，并记录被过滤项及原因。"""
    result = FilterResult()
    for row in dataset.groups.itertuples():
        group = dataset.get_group(row.group_id)
        college = dataset.get_college(row.college_id)
        reasons: list[str] = []

        if group.batch != candidate.batch:
            reasons.append(f"批次不匹配（需{candidate.batch}，该组为{group.batch}）")
        if not subject_matches(group.subject_req, candidate.subjects):
            reasons.append(f"选科要求不匹配（要求{group.subject_req}）")
        if not physical_matches(group.physical_req, candidate.physical_restriction):
            reasons.append(f"体检受限（专业组限报{group.physical_req}）")
        if not _single_subject_ok(group.single_subject_req, candidate.single_scores):
            reasons.append("单科成绩要求未满足")

        if reasons:
            result.filtered.append(FilteredGroup(
                group.group_id, college.name, group.group_name, "；".join(reasons),
            ))
        else:
            result.eligible.append(group)
    return result

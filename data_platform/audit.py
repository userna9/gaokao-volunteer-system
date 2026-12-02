"""Audit actual legacy CSVs. No network, pandas, or legacy application imports."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PROVINCES = "北京 天津 河北 山西 内蒙古 辽宁 吉林 黑龙江 上海 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆".split()
TABLES = ("colleges", "major_groups", "admissions", "score_rank")
KEYS = {"colleges": ("college_id",), "major_groups": ("group_id",), "admissions": ("group_id", "year"), "score_rank": ("year", "score")}


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def positive(value):
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def audit_dataset(folder: Path, family: str):
    missing = [name for name in TABLES if not (folder / f"{name}.csv").exists()]
    meta_path = folder / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    result = {"family": family, "path": str(folder.resolve()), "province": meta.get("province", "示例省"), "missing_files": missing}
    if missing:
        return result
    frames = {name: read_csv(folder / f"{name}.csv") for name in TABLES}
    adm, groups, colleges, ranks = (frames[n] for n in ("admissions", "major_groups", "colleges", "score_rank"))
    gids = {r["group_id"] for r in groups}
    cids = {r["college_id"] for r in colleges}
    records_per_group = Counter(r["group_id"] for r in adm)
    valid_rank_groups = Counter(r["group_id"] for r in adm if positive(r.get("min_rank")))
    repeated_maps = {}
    for year in sorted({r["year"] for r in ranks}):
        pairs = sorted((r["score"], r["cum_rank"]) for r in ranks if r["year"] == year)
        digest = hashlib.sha256(json.dumps(pairs).encode()).hexdigest()
        repeated_maps.setdefault(digest, []).append(year)
    result.update({
        "counts": {n: len(v) for n, v in frames.items()},
        "years": sorted({int(r["year"]) for r in adm}),
        "duplicate_keys": {n: len(v) - len({tuple(r.get(k) for k in KEYS[n]) for r in v}) for n, v in frames.items()},
        "orphan_admissions": sum(r["group_id"] not in gids for r in adm),
        "orphan_groups": sum(r["college_id"] not in cids for r in groups),
        "positive_rank_rows": sum(positive(r.get("min_rank")) for r in adm),
        "positive_score_rows": sum(positive(r.get("min_score")) for r in adm),
        "positive_plan_rows": sum(positive(r.get("plan_count")) for r in adm),
        "groups_with_3_or_more_years": sum(v >= 3 for v in records_per_group.values()),
        "groups_with_3_or_more_rank_years": sum(v >= 3 for v in valid_rank_groups.values()),
        "physical_requirement_values": dict(Counter(r.get("physical_req", "") for r in groups)),
        "single_subject_rules_present": sum(r.get("single_subject_req", "").strip() not in ("", "{}", "null") for r in groups),
        "identical_rank_mappings_across_years": [v for v in repeated_maps.values() if len(v) > 1],
        "rank_table_evidence": "synthetic" if family == "sim" else "reconstructed_not_official",
        "production_ready": False,
        "blocking_gaps": ["缺少经过核验的当年专业招生计划", "缺少官方独立分科一分一段表", "缺少完整专业组成员与年度报考限制", "缺少原始凭据核验和商业使用来源审查"],
    })
    return result


def run(project: Path, output: Path):
    datasets = []
    for family in ("sim", "real", "gaokao_cn", "secnotes"):
        base = project / "data" if family == "sim" else project / "data" / family
        folders = [base] if family == "sim" else sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith("_")) if base.exists() else []
        for folder in folders:
            if (folder / "colleges.csv").exists():
                datasets.append(audit_dataset(folder, family))
    totals = {}
    for family in ("sim", "real", "gaokao_cn", "secnotes"):
        selected = [d for d in datasets if d["family"] == family and "counts" in d]
        totals[family] = {"datasets": len(selected), **{n: sum(d["counts"][n] for d in selected) for n in TABLES}}
    covered = {d["province"] for d in datasets if d["family"] != "sim"}
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "project": str(project.resolve()), "totals": totals,
              "unique_provinces": sorted(covered), "missing_provinces": [p for p in PROVINCES if p not in covered],
              "count_caveat": "各来源目录计数，跨省跨来源未去重；positive不代表官方实测或完整。",
              "datasets": datasets}
    output.mkdir(parents=True, exist_ok=True)
    (output / "legacy_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 本地数据审计", "", f"原项目：`{project.resolve()}`", "", "计数来自实际CSV。跨省、跨来源未去重。", "",
             "|来源|数据集|院校记录|专业组记录|投档记录|", "|---|---:|---:|---:|---:|"]
    for name, t in totals.items():
        lines.append(f"|{name}|{t['datasets']}|{t['colleges']:,}|{t['major_groups']:,}|{t['admissions']:,}|")
    lines += ["", "未覆盖省级地区：" + "、".join(report["missing_provinces"]), "",
              "|来源/省份|投档数|正位次占比|正计划数占比|有≥3年记录的组|", "|---|---:|---:|---:|---:|"]
    for d in datasets:
        if "counts" not in d:
            continue
        n = max(1, d["counts"]["admissions"])
        lines.append(f"|{d['family']}/{d['province']}|{d['counts']['admissions']:,}|{d['positive_rank_rows']/n:.1%}|{d['positive_plan_rows']/n:.1%}|{d['groups_with_3_or_more_years']:,}|")
    lines += ["", "## 发布结论", "", "所有省份均未达到正式填报产品的数据门槛。现有位次表为模拟/重构表；real计划数含默认40；secnotes计划数为0；未知限制被默认写成不限。正值覆盖率不能用于证明数据真实性。", "",
              "旧导入器会清空四表；缺少招生省份/科类/数据版本；清空和插入不在同一事务。新平台单独建库，保留来源、科类、年份、批次和逐行原始凭据。"]
    (output / "legacy_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report

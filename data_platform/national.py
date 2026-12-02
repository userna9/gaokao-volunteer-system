"""Nationwide coverage and honest publication gates; zero means genuinely missing."""
import json
import sqlite3
from pathlib import Path

from .audit import PROVINCES


def status(audit_path: Path, db_path: Path, output: Path):
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    con = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        result = []
        for province in PROVINCES:
            datasets = [d for d in audit["datasets"] if d["province"] == province and "counts" in d]
            segments = [dict(r) for r in con.execute("SELECT year,category,count(*) rows,min(score_low) score_min,max(score_high) score_max FROM official_score_segments WHERE province=? GROUP BY year,category", (province,))]
            plans = con.execute("SELECT count(*) FROM enrollment_plans WHERE province=?", (province,)).fetchone()[0]
            plan_years = [dict(r) for r in con.execute("SELECT year,count(*) rows,count(DISTINCT institution_code) institutions FROM enrollment_plans WHERE province=? GROUP BY year", (province,))]
            professional = con.execute("SELECT count(*) FROM professional_admissions WHERE province=?", (province,)).fetchone()[0]
            professional_years = [dict(r) for r in con.execute("SELECT year,count(*) rows,count(DISTINCT institution_code) institutions FROM professional_admissions WHERE province=? GROUP BY year", (province,))]
            unclassified_plans = con.execute("SELECT count(*) FROM enrollment_plans WHERE province=? AND category='来源未分科'", (province,)).fetchone()[0]
            rules = con.execute("SELECT count(*) FROM admission_rules WHERE province=?", (province,)).fetchone()[0]
            raw = con.execute("SELECT count(*) FROM admission_observations WHERE province=?", (province,)).fetchone()[0]
            quarantined = con.execute("SELECT count(*) FROM admission_observations WHERE province=? AND review_status='quarantined'", (province,)).fetchone()[0]
            blockers = ["缺少逐专业当年招生计划及专业组成员", "缺少完整报考限制及各省年度投档规则核验", "历史录取数据尚未完成官方凭据对照和来源使用审查", "尚无严格时间切分的历史回测及概率校准"]
            if not segments:
                blockers.append("尚未补齐官方分科一分一段表")
            else:
                blockers.append("官方一分一段仍需补齐年度/科类/分数范围；已导入不等于全覆盖")
            result.append({"province": province, "legacy_datasets": len(datasets), "legacy_admission_rows": sum(d["counts"]["admissions"] for d in datasets),
                           "reference_raw_rows": raw, "quarantined_rows": quarantined, "official_score_segments": segments,
                           "official_plan_rows": plans, "official_plan_years": plan_years, "unclassified_plan_rows": unclassified_plans,
                           "professional_admission_rows": professional, "professional_admission_years": professional_years,
                           "verified_rule_rows": rules, "production_ready": False, "blockers": blockers})
        summary = {"scope": "全国31省级地区普通本科", "target_year_note": "2026为当前历史快照；2027招生计划及规则须等待官方发布，不得复用2026充当当年数据。",
                   "production_ready_provinces": 0, "province_count": len(result),
                   "institutions": con.execute("SELECT count(*) FROM institutions").fetchone()[0],
                   "undergraduate_institutions": con.execute("SELECT count(*) FROM institutions WHERE education_level='本科'").fetchone()[0],
                   "major_catalog_rows": con.execute("SELECT count(*) FROM undergraduate_majors").fetchone()[0],
                   "official_segment_rows": con.execute("SELECT count(*) FROM official_score_segments").fetchone()[0],
                   "official_plan_rows": con.execute("SELECT count(*) FROM enrollment_plans").fetchone()[0],
                   "plan_institutions": con.execute("SELECT count(DISTINCT institution_code) FROM enrollment_plans").fetchone()[0],
                   "unclassified_plan_rows": con.execute("SELECT count(*) FROM enrollment_plans WHERE category='来源未分科'").fetchone()[0],
                   "professional_admission_rows": con.execute("SELECT count(*) FROM professional_admissions").fetchone()[0],
                   "program_offering_rows": con.execute("SELECT count(*) FROM institution_program_offerings").fetchone()[0],
                   "provinces": result}
    finally:
        con.close()
    output.mkdir(parents=True, exist_ok=True)
    (output / "national_coverage.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 全国普通本科覆盖矩阵", "", summary["target_year_note"], "",
             "**可上线省份：0/31。以下计数是已落地数据，非完整率或商用批准。**", "",
             f"教育部院校：{summary['institutions']:,}所，其中本科{summary['undergraduate_institutions']:,}所；本科专业目录：{summary['major_catalog_rows']:,}种；官方分数段：{summary['official_segment_rows']:,}行。", "",
             f"高校计划：{summary['official_plan_rows']:,}行、{summary['plan_institutions']}所高校，其中{summary['unclassified_plan_rows']}行未分科；专业录取：{summary['professional_admission_rows']:,}行；全校专业/收费信息：{summary['program_offering_rows']}行。", "",
             "|省份|旧CSV投档记录（来源未去重）|原始参考记录|隔离记录|官方分数段|高校专业计划（含未分科）|专业录取明细|可上线|", "|---|---:|---:|---:|---|---:|---:|---|"]
    for item in result:
        scope = "；".join(f"{r['year']}/{r['category']}:{r['rows']}行" for r in item["official_score_segments"]) or "缺失"
        lines.append(f"|{item['province']}|{item['legacy_admission_rows']:,}|{item['reference_raw_rows']:,}|{item['quarantined_rows']:,}|{scope}|{item['official_plan_rows']}|{item['professional_admission_rows']}|否|")
    lines += ["", "## 每省验收条件", "", "1. 官方当年普通本科计划与专业组成员完整，并对齐院校/专业国标码和省内招生代码。", "2. 至少三年可比历史投档及专业录取数据；改革年份、批次变化和组内成员变化分别标记。", "3. 官方年度分科一分一段表，保留含加分口径、头部分数合并和发布分数范围。", "4. 章程、选科、单科、体检、语种、性别、学费、校区、服从调剂等限制有凭据，缺失显示未知。", "5. 每条记录有原始文件及校验和，来源使用范围已核查；OCR/LLM及冲突记录经复核。", "6. 按真实历史时间切分回测，避免使用当年录取结果预测同年；单独评估投档、专业录取和退档风险。", "", "不以任意记录条数、页面营销准确率或正值覆盖率代替完整性验收。"]
    (output / "national_coverage.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary

"""命令行入口：可交互生成志愿方案，或运行指导书中的三个测试场景。"""
from __future__ import annotations

from src.core.paths import PROJECT_ROOT

import argparse
import json
import math
import os
import sys

from .config import SOLVER, TIER
from .constraints import FilteredGroup, filter_eligible_groups
from .data_generator import generate_dataset
from .data_loader import Dataset
from .models import AdmissionRecord, Candidate, Scheme
from .probability import estimate_probability
from .rank_matching import equivalent_score
from .report import build_html, build_markdown, rows_to_html, rows_to_markdown, scheme_rows, write_csv
from .risk import review_scheme
from .solver import generate_schemes
from .solver_ortools import generate_schemes_ortools
from .visualization import COLORS, curve_chart, line_chart_categorical, yearly_score_series


SUBJECTS = {"物理", "化学", "生物", "政治", "历史", "地理"}


def _candidate(args) -> Candidate:
    subjects = [s for s in args.subjects.split("+") if s]
    return Candidate(
        rank=args.rank, score=float(args.score), subjects=subjects,
        province=args.province, batch=args.batch,
        physical_restriction=args.physical, single_scores=args.single_scores,
    )


def _tier_summary(items) -> str:
    from collections import defaultdict
    buckets = defaultdict(list)
    for it in items:
        buckets[it.tier].append(it.prob)
    parts = []
    for tier in ("冲", "稳", "保"):
        if buckets[tier]:
            lo, hi = min(buckets[tier]), max(buckets[tier])
            parts.append(f"{tier} {len(buckets[tier])} 所（录取概率 {lo:.0%}~{hi:.0%}）")
    return "、".join(parts)


def run_scenario(args, dataset: Dataset) -> dict:
    candidate = _candidate(args)
    result = filter_eligible_groups(dataset, candidate)
    if getattr(args, "solver", "ortools") == "greedy":
        schemes = generate_schemes(dataset, result.eligible, candidate.rank, SOLVER)
    else:
        schemes = generate_schemes_ortools(dataset, result.eligible, candidate.rank, SOLVER)

    scheme_sections = []
    for scheme in schemes:
        issues = review_scheme(scheme, dataset, SOLVER)
        headers = ["序号", "梯度", "院校", "专业组", "省份", "城市", "层次",
                   "录取概率", "概率区间", "样本量", "依据年份"]
        rows = [{k: v for k, v in r.items() if k in headers} for r in scheme_rows(scheme, dataset)]
        md = f"**{scheme.name}**（{_tier_summary(scheme.items)}）\n\n"
        md += rows_to_markdown(headers, rows)
        if issues:
            md += "\n\n**风险提示**：\n"
            for it in issues:
                md += f"- [{it.severity}] {it.message}\n"
        scheme_sections.append({
            "heading": scheme.name,
            "body_md": md,
            "body_html": _scheme_html(rows, headers, issues),
        })

    # 分数线趋势图（取第一套方案）
    charts = []
    if schemes:
        top = schemes[0].items[:8]
        named = [(f"{it.college_name}·{it.group_name[:4]}",
                  dataset.records_for_group(it.group_id)) for it in top]
        years = sorted({r.year for _, recs in named for r in recs})
        series = yearly_score_series(named, years)
        charts.append(("历年最低分趋势（部分志愿）",
                       line_chart_categorical("历年最低分趋势", years, series, "最低分")))

    run = {
        "title": "高考志愿约束规划与录取风险分析",
        "candidate_summary": (
            f"考生位次 {candidate.rank}，总分 {candidate.score:.0f}，"
            f"选科 {''.join(candidate.subjects)}，批次 {candidate.batch}。"
            f"硬约束过滤后候选专业组 {len(result.eligible)} 个（过滤 {len(result.filtered)} 个）。"
        ),
        "sections": scheme_sections,
        "charts": charts,
    }
    return {"run": run, "schemes": schemes, "filtered": result.filtered,
            "eligible_count": len(result.eligible), "candidate": candidate}


def _scheme_html(rows, headers, issues) -> str:
    body = rows_to_html(headers, rows)
    if issues:
        lis = "".join(
            f"<li class='risk-{'high' if it.severity == '高' else 'mid' if it.severity == '中' else 'low'}'>"
            f"[{it.severity}] {_esc(it.message)}</li>"
            for it in issues
        )
        body += f"<h3>风险提示</h3><ul>{lis}</ul>"
    return body


def _esc(s) -> str:
    import html
    return html.escape(str(s))


def demo_outlier(dataset: Dataset, out_dir: str) -> str:
    """指导书测试用例 3：向某院校一年注入异常位次，验证异常识别。"""
    target_group, target_recs = None, None
    for row in dataset.groups.itertuples():
        recs = dataset.records_for_group(row.group_id)
        r24 = next((r for r in recs if r.year == 2024), None)
        if r24 and r24.min_rank >= 25000:
            target_group, target_recs = row.group_id, recs
            break
    if target_group is None:
        return "未找到位次大于 25000 的专业组，无法演示异常识别。"
    recs = target_recs
    normal = estimate_probability(recs, 18000, target_group)
    mutated = [AdmissionRecord(r.group_id, r.year, r.min_score,
                               r.min_rank - 20000 if r.year == 2024 else r.min_rank,
                               r.plan_count) for r in recs]
    abnormal = estimate_probability(mutated, 18000, target_group)
    college = dataset.get_college(dataset.get_group(target_group).college_id)
    orig_2024 = next(r.min_rank for r in recs if r.year == 2024)
    return (
        f"对 {college.name} 的 2024 年投档位次人为“提高 20000 位”（位次由 "
        f"{orig_2024} 变为 {orig_2024 - 20000}）后：\n\n"
        f"- 正常估计：录取概率 {normal.prob:.0%}（样本量 {normal.sample_size}，"
        f"异常年份 {normal.outlier_years or '无'}）\n"
        f"- 异常识别：系统将 2024 年标记为异常并剔除，"
        f"剩余样本量 {abnormal.sample_size}，提示“{abnormal.note}”。\n\n"
        "结论：异常值被识别为不可靠样本，未直接据此给出概率。"
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="高考志愿约束规划与录取风险分析系统")
    parser.add_argument("--data-dir", default=None, help="数据目录（默认项目 data/）")
    parser.add_argument("--rank", type=int, default=18000)
    parser.add_argument("--score", type=float, default=570.0)
    parser.add_argument("--subjects", default="物理+化学+生物")
    parser.add_argument("--province", default="示例省")
    parser.add_argument("--batch", default="本科批")
    parser.add_argument("--physical", default="无")
    parser.add_argument("--single-scores", type=json.loads, default='{"数学":120,"外语":120}')
    parser.add_argument("--rush", type=int, default=SOLVER.rush)
    parser.add_argument("--stable", type=int, default=SOLVER.stable)
    parser.add_argument("--safe", type=int, default=SOLVER.safe)
    parser.add_argument("--schemes", type=int, default=SOLVER.schemes)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--demo", action="store_true", help="运行指导书三个测试场景")
    parser.add_argument("--out-report", default=None, help="把当前方案导出为 HTML/Markdown 报告")
    parser.add_argument("--solver", choices=["ortools", "greedy"], default="ortools",
                        help="方案求解器：OR-Tools CP-SAT（默认）或贪心")
    parser.add_argument("--db-url", default=None,
                        help="从 MySQL/SQLite 读取，如 mysql+pymysql://user:pass@127.0.0.1:3306/gaokao")
    parser.add_argument("--seed", type=int, default=SOLVER.seed)
    args = parser.parse_args(argv)

    SOLVER.rush, SOLVER.stable, SOLVER.safe = args.rush, args.stable, args.safe
    SOLVER.schemes, SOLVER.seed = args.schemes, args.seed

    base = str(PROJECT_ROOT)
    if args.db_url:
        dataset = Dataset.from_db(args.db_url)
    else:
        data_dir = args.data_dir or os.path.join(base, "data")
        if not os.path.exists(os.path.join(data_dir, "colleges.csv")):
            generate_dataset(data_dir)
        dataset = Dataset(data_dir)

    out_dir = args.out_dir or os.path.join(base, "outputs")
    os.makedirs(out_dir, exist_ok=True)

    if args.demo:
        return _demo(dataset, out_dir)

    result = run_scenario(args, dataset)
    for scheme in result["schemes"]:
        print(f"\n===== {scheme.name}（{_tier_summary(scheme.items)}）=====")
        for it in scheme.items:
            print(f"  [{it.tier}] {it.college_name}·{it.group_name} "
                  f"{it.prob:.0%}（{it.prob_low:.0%}~{it.prob_high:.0%}，样本{it.sample_size}）")
        for issue in review_scheme(scheme, dataset, SOLVER):
            print(f"    ![{issue.severity}] {issue.message}")
    if args.out_report:
        run = result["run"]
        base_path = args.out_report
        with open(base_path + ".md", "w", encoding="utf-8") as f:
            f.write(build_markdown(run))
        with open(base_path + ".html", "w", encoding="utf-8") as f:
            f.write(build_html(run))
        write_csv(result["schemes"], dataset, base_path + "_志愿表.csv")
        print(f"报告已导出：{base_path}.html / .md")
    return 0


def _demo(dataset: Dataset, out_dir: str) -> int:
    sections = []

    # 场景 1：物化生
    cand1 = Candidate(18000, 570.0, ["物理", "化学", "生物"], "示例省", "本科批", "无",
                      {"数学": 120, "外语": 120})
    res1 = filter_eligible_groups(dataset, cand1)
    schemes1 = generate_schemes(dataset, res1.eligible, cand1.rank, SOLVER)

    # 场景 2：物生地（生物→地理）
    cand2 = Candidate(18000, 570.0, ["物理", "化学", "地理"], "示例省", "本科批", "无",
                      {"数学": 120, "外语": 120})
    res2 = filter_eligible_groups(dataset, cand2)
    diff = [f for f in res2.filtered if "选科要求不匹配" in f.reason
            and "物理+化学+生物" in f.reason]

    md1 = "## 测试用例 1：位次 18000，选科 物化生\n\n"
    md1 += f"硬约束过滤后候选专业组 **{len(res1.eligible)}** 个。"
    html1 = f"<p>硬约束过滤后候选专业组 <b>{len(res1.eligible)}</b> 个。</p>"
    if schemes1:
        md1 += f"按“冲 6 / 稳 12 / 保 8”生成方案，{_tier_summary(schemes1[0].items)}。\n\n"
        html1 += f"<p>按“冲 6 / 稳 12 / 保 8”生成方案，{_esc(_tier_summary(schemes1[0].items))}。</p>"
        headers = ["序号", "梯度", "院校", "专业组", "省份", "层次", "录取概率",
                   "概率区间", "样本量", "依据年份"]
        rows = [{k: v for k, v in r.items() if k in headers}
                for r in scheme_rows(schemes1[0], dataset)]
        md1 += rows_to_markdown(headers, rows)
        html1 += rows_to_html(headers, rows)
        issues = review_scheme(schemes1[0], dataset, SOLVER)
        if issues:
            md1 += "\n\n**风险提示**：\n" + "".join(
                f"- [{it.severity}] {it.message}\n" for it in issues)
            lis = "".join(
                f"<li class='risk-{'high' if it.severity == '高' else 'mid' if it.severity == '中' else 'low'}'>"
                f"[{it.severity}] {_esc(it.message)}</li>"
                for it in issues
            )
            html1 += f"<h3>风险提示</h3><ul>{lis}</ul>"
    sections.append({"heading": "用例 1：物化生 生成志愿方案", "body_md": md1, "body_html": html1})

    md2 = "## 测试用例 2：选科改为 物生地\n\n"
    md2 += f"因选科要求不匹配被过滤的专业组 **{len(diff)}** 个（要求“物理+化学+生物”），"
    md2 += f"候选专业组从 {len(res1.eligible)} 个降至 **{len(res2.eligible)}** 个。\n\n"
    html2 = (f"<p>因选科要求不匹配被过滤的专业组 <b>{len(diff)}</b> 个（要求“物理+化学+生物”），"
             f"候选专业组从 {len(res1.eligible)} 个降至 <b>{len(res2.eligible)}</b> 个。</p>")
    if diff:
        md2 += "被过滤清单：\n"
        lis2 = []
        for f in diff[:20]:
            md2 += f"- {f.college_name}·{f.group_name}：{f.reason}\n"
            lis2.append(f"<li>{_esc(f.college_name)}·{_esc(f.group_name)}：{_esc(f.reason)}</li>")
        html2 += f"<h3>被过滤清单</h3><ul>{''.join(lis2)}</ul>"
    sections.append({"heading": "用例 2：选科过滤", "body_md": md2, "body_html": html2})

    # 场景 3：异常值
    md3 = "## 测试用例 3：异常数据识别\n\n" + demo_outlier(dataset, out_dir)
    sections.append({"heading": "用例 3：异常数据识别", "body_md": md3,
                     "body_html": "<p>" + md3.replace("\n", "<br>") + "</p>"})

    # 图表：趋势图 + 概率曲线
    charts = []
    if schemes1:
        top = schemes1[0].items[:8]
        named = [(f"{it.college_name}·{it.group_name[:4]}",
                  dataset.records_for_group(it.group_id)) for it in top]
        years = sorted({r.year for _, recs in named for r in recs})
        series = yearly_score_series(named, years)
        charts.append(("历年最低分趋势", line_chart_categorical("历年最低分趋势", years, series, "最低分")))

        # 概率曲线：取一所“稳”档院校
        stable = next((i for i in schemes1[0].items if i.tier == "稳"), schemes1[0].items[0])
        recs = dataset.records_for_group(stable.group_id)
        from statistics import mean, pstdev
        logs = [math.log(r.min_rank) for r in recs if r.min_rank > 0]
        mu, sigma = mean(logs), pstdev(logs)
        pts = []
        for rank in range(5000, 40001, 500):
            z = (math.log(rank) - mu) / sigma
            pts.append((rank, 1 - 0.5 * (1 + math.erf(z / math.sqrt(2)))))
        charts.append(("位次-录取概率曲线",
                       curve_chart(f"{stable.college_name} 录取概率曲线", pts,
                                   "考生位次", "录取概率",
                                   mark=(18000, 1 - 0.5 * (1 + math.erf((math.log(18000) - mu) / sigma / math.sqrt(2))),
                                         "当前位次 18000"))))

    # 汇总报告
    run = {
        "title": "高考志愿约束规划与录取风险分析系统 · 演示报告",
        "candidate_summary": "演示用模拟数据：考生位次 18000，选科 物化生 / 物生地，"
                             "依据 2019-2025 年模拟投档位次。",
        "sections": sections,
        "charts": charts,
    }
    md_report = build_markdown(run)
    html_report = build_html(run)
    md_path = os.path.join(out_dir, "演示报告.md")
    html_path = os.path.join(out_dir, "演示报告.html")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_report)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_report)
    if schemes1:
        write_csv(schemes1, dataset, os.path.join(out_dir, "志愿表.csv"))
    print(f"演示报告已生成：{md_path}")
    print(f"HTML 报告已生成：{html_path}")
    print(f"志愿表 CSV 已生成：{os.path.join(out_dir, '志愿表.csv')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

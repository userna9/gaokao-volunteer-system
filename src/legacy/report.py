"""志愿表与报告导出（Markdown / HTML / CSV）。"""
from __future__ import annotations

import csv
import html
import os

from .data_loader import Dataset
from .models import Scheme


def _esc(s) -> str:
    return html.escape(str(s))


def scheme_rows(scheme: Scheme, dataset: Dataset) -> list[dict]:
    rows = []
    for i, item in enumerate(scheme.items, 1):
        recs = dataset.records_for_group(item.group_id)
        min_scores = [r.min_score for r in recs]
        rows.append({
            "序号": i,
            "梯度": item.tier,
            "院校": item.college_name,
            "专业组": item.group_name,
            "省份": item.province,
            "城市": item.city,
            "层次": item.level,
            "录取概率": f"{item.prob:.0%}",
            "概率区间": f"{item.prob_low:.0%}~{item.prob_high:.0%}",
            "样本量": item.sample_size,
            "依据年份": "/".join(map(str, item.years)),
            "历年最低位次": "/".join(map(str, item.min_ranks)),
            "历年最低分": "/".join(f"{s:.0f}" for s in min_scores),
        })
    return rows


def rows_to_markdown(headers: list[str], rows: list[dict]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        lines.append("| " + " | ".join(str(r.get(h, "")) for h in headers) + " |")
    return "\n".join(lines)


def rows_to_html(headers: list[str], rows: list[dict]) -> str:
    head = "".join(f"<th>{_esc(h)}</th>" for h in headers)
    body = []
    for r in rows:
        body.append("<tr>" + "".join(f"<td>{_esc(r.get(h, ''))}</td>" for h in headers) + "</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def write_csv(schemes: list[Scheme], dataset: Dataset, path: str) -> None:
    headers = ["方案", "序号", "梯度", "院校", "专业组", "省份", "城市", "层次",
               "录取概率", "概率区间", "样本量", "依据年份", "历年最低位次", "历年最低分"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for scheme in schemes:
            for r in scheme_rows(scheme, dataset):
                w.writerow([scheme.name] + [r.get(h, "") for h in headers[1:]])


def build_markdown(run: dict) -> str:
    out = [f"# {run['title']}", ""]
    out.append(run["candidate_summary"])
    out.append("")
    for sec in run["sections"]:
        out.append(f"## {sec['heading']}")
        out.append("")
        out.append(sec["body_md"])
        out.append("")
    return "\n".join(out).strip() + "\n"


def build_html(run: dict) -> str:
    css = """
    body{font-family:-apple-system,'Segoe UI','Microsoft YaHei',sans-serif;margin:24px;color:#222;line-height:1.6}
    h1{font-size:24px}h2{font-size:18px;margin-top:28px;border-bottom:2px solid #eee;padding-bottom:6px}
    table{border-collapse:collapse;margin:12px 0;font-size:13px}
    th,td{border:1px solid #ddd;padding:6px 9px;text-align:left}
    th{background:#f6f8fa}tr:nth-child(even){background:#fafbfc}
    .risk-high{color:#c0392b;font-weight:bold}.risk-mid{color:#e67e22;font-weight:bold}.risk-low{color:#8e6d00}
    .box{border:1px solid #eee;border-radius:8px;padding:14px;margin:12px 0;background:#fff}
    svg{max-width:100%;height:auto;border:1px solid #eee;border-radius:6px;margin:8px 0}
    .tag{display:inline-block;padding:2px 8px;border-radius:10px;font-size:12px;color:#fff}
    .t-rush{background:#d62728}.t-stable{background:#e67e22}.t-safe{background:#2ca02c}
    """
    parts = [f"<!doctype html><html><head><meta charset='utf-8'>"
             f"<title>{_esc(run['title'])}</title><style>{css}</style></head><body>"]
    parts.append(f"<h1>{_esc(run['title'])}</h1>")
    parts.append(f"<div class='box'>{_esc(run['candidate_summary'])}</div>")
    for sec in run["sections"]:
        parts.append(f"<h2>{_esc(sec['heading'])}</h2>")
        parts.append(f"<div class='box'>{sec['body_html']}</div>")
    for title, svg in run.get("charts", []):
        parts.append(f"<h2>{_esc(title)}</h2>")
        parts.append(svg)
    parts.append("<p style='color:#888;font-size:12px'>本报告由系统自动生成，数据为模拟数据，"
                  "仅供参考，不构成填报建议，不承担录取结果。</p>")
    parts.append("</body></html>")
    return "".join(parts)

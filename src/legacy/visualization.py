"""纯 Python 生成 SVG 图表（不依赖 matplotlib/ECharts）。"""
from __future__ import annotations

import math
from typing import Sequence


COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
          "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _nice_number(x: float, round_up: bool) -> float:
    if x <= 0:
        return 0.0
    exp = math.floor(math.log10(x))
    f = x / (10 ** exp)
    if round_up:
        nf = 1 if f < 1.5 else 2 if f < 3 else 5 if f < 7 else 10
    else:
        nf = 1 if f <= 1 else 2 if f <= 2 else 5 if f <= 5 else 10
    return nf * (10 ** exp)


def _nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    if hi <= lo:
        return [lo]
    span = hi - lo
    step = _nice_number(span / max(1, n - 1), True)
    if step <= 0:
        return [lo]
    graph_min = math.floor(lo / step) * step
    graph_max = math.ceil(hi / step) * step
    ticks = []
    v = graph_min
    while v <= graph_max + step * 0.5:
        ticks.append(round(v, 6))
        v += step
    return ticks


def line_chart_categorical(
    title: str,
    x_labels: Sequence,
    series: Sequence[tuple[str, Sequence[float], str]],
    y_label: str = "",
    width: int = 860,
    height: int = 360,
) -> str:
    """分类 X 轴（如年份）的多折线图。series: (名称, 数值列表, 颜色)。"""
    pad_l, pad_r, pad_t, pad_b = 56, 18, 46, 42
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    all_vals = [v for _, vals, _ in series for v in vals if v is not None]
    y_lo = min(all_vals) if all_vals else 0
    y_hi = max(all_vals) if all_vals else 1
    margin = (y_hi - y_lo) * 0.08 or 1.0
    y_lo -= margin
    y_hi += margin
    n = len(x_labels)
    xs = [pad_l + plot_w * (i / max(1, n - 1)) for i in range(n)]

    def yp(v: float) -> float:
        return pad_t + plot_h * (1 - (v - y_lo) / (y_hi - y_lo))

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" font-family="sans-serif">']
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>')
    parts.append(f'<text x="{width/2}" y="24" font-size="15" font-weight="bold" '
                 f'text-anchor="middle">{_esc(title)}</text>')

    for t in _nice_ticks(y_lo, y_hi):
        yy = yp(t)
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width-pad_r}" y2="{yy:.1f}" '
                     f'stroke="#e0e0e0" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" font-size="11" fill="#555" '
                     f'text-anchor="end">{_esc(round(t, 1))}</text>')
    for i, lab in enumerate(x_labels):
        parts.append(f'<text x="{xs[i]:.1f}" y="{height-pad_b+16}" font-size="11" fill="#555" '
                     f'text-anchor="middle">{_esc(lab)}</text>')
    if y_label:
        parts.append(f'<text x="16" y="{pad_t+plot_h/2}" font-size="11" fill="#555" '
                     f'text-anchor="middle" transform="rotate(-90 16 {pad_t+plot_h/2})">{_esc(y_label)}</text>')

    for si, (name, vals, color) in enumerate(series):
        pts = [(xs[i], yp(v)) for i, v in enumerate(vals)
               if v is not None and i < len(xs)]
        if not pts:
            continue
        pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        parts.append(f'<polyline points="{pstr}" fill="none" stroke="{color}" stroke-width="2"/>')
        for x, y in pts:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}"/>')
        ly = pad_t + 16 + si * 16
        parts.append(f'<rect x="{pad_l}" y="{ly-10}" width="14" height="10" fill="{color}"/>')
        parts.append(f'<text x="{pad_l+18}" y="{ly}" font-size="11" fill="#333">{_esc(name)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def yearly_score_series(named_records, years):
    """把多组投档记录按统一年份轴对齐为可绘制的折线序列。

    named_records: [(名称, [AdmissionRecord, ...]), ...]；缺失年份记 None。
    """
    series = []
    for i, (name, recs) in enumerate(named_records):
        by_year = {}
        for r in recs:
            by_year[r.year] = r.min_score
        series.append((name, [by_year.get(y) for y in years], COLORS[i % len(COLORS)]))
    return series


def curve_chart(
    title: str,
    points: Sequence[tuple[float, float]],
    x_label: str = "",
    y_label: str = "",
    mark: tuple[float, float, str] | None = None,
    width: int = 860,
    height: int = 360,
) -> str:
    """数值 X 轴的连续曲线图。mark: (x, y, 说明)。"""
    pad_l, pad_r, pad_t, pad_b = 56, 18, 46, 42
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    x_lo = min(p[0] for p in points)
    x_hi = max(p[0] for p in points)
    y_lo = min(p[1] for p in points)
    y_hi = max(p[1] for p in points)
    y_lo = max(0.0, y_lo - 0.05)
    y_hi = min(1.0, y_hi + 0.05)

    def xp(v: float) -> float:
        return pad_l + plot_w * (v - x_lo) / (x_hi - x_lo)

    def yp(v: float) -> float:
        return pad_t + plot_h * (1 - (v - y_lo) / (y_hi - y_lo))

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" font-family="sans-serif">']
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>')
    parts.append(f'<text x="{width/2}" y="24" font-size="15" font-weight="bold" '
                 f'text-anchor="middle">{_esc(title)}</text>')

    for t in _nice_ticks(y_lo, y_hi):
        yy = yp(t)
        parts.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width-pad_r}" y2="{yy:.1f}" '
                     f'stroke="#e0e0e0" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" font-size="11" fill="#555" '
                     f'text-anchor="end">{_esc(round(t, 2))}</text>')
    for t in _nice_ticks(x_lo, x_hi):
        xx = xp(t)
        parts.append(f'<text x="{xx:.1f}" y="{height-pad_b+16}" font-size="11" fill="#555" '
                     f'text-anchor="middle">{_esc(int(round(t)))}</text>')
    if x_label:
        parts.append(f'<text x="{width/2}" y="{height-8}" font-size="11" fill="#555" '
                     f'text-anchor="middle">{_esc(x_label)}</text>')
    if y_label:
        parts.append(f'<text x="16" y="{pad_t+plot_h/2}" font-size="11" fill="#555" '
                     f'text-anchor="middle" transform="rotate(-90 16 {pad_t+plot_h/2})">{_esc(y_label)}</text>')

    pstr = " ".join(f"{xp(x):.1f},{yp(y):.1f}" for x, y in points)
    parts.append(f'<polyline points="{pstr}" fill="none" stroke="{COLORS[0]}" stroke-width="2"/>')
    if mark:
        mx, my, label = mark
        parts.append(f'<circle cx="{xp(mx):.1f}" cy="{yp(my):.1f}" r="5" fill="#d62728"/>')
        parts.append(f'<text x="{xp(mx)+8:.1f}" y="{yp(my)-8:.1f}" font-size="11" '
                     f'fill="#d62728">{_esc(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)

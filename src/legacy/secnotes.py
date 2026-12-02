"""secnotes/gaokao 多省数据抓取与转换。

数据源：GitHub `secnotes/gaokao` 的 data/by_province/<省>/<年>_<科类>_<层次>.json，
该仓库从各省教育考试院公开的 PDF / Excel / HTML 清洗而来，专业组级。

用法：
    python -m src.legacy.secnotes                     # 抓取全部 21 省（本科）
    python -m src.legacy.secnotes --provinces 湖北 广东 江苏
"""
from __future__ import annotations

from src.core.paths import PROJECT_ROOT

import argparse
import hashlib
import json
import os
import re
import time
import urllib.request

import numpy as np
import pandas as pd

RAW = "https://raw.githubusercontent.com/secnotes/gaokao/main/"
TREE = "https://api.github.com/repos/secnotes/gaokao/git/trees/main?recursive=1"

SLUG_TO_PROVINCE = {
    "anhui": "安徽", "beijing": "北京", "chongqing": "重庆", "fujian": "福建",
    "guangdong": "广东", "guangxi": "广西", "guizhou": "贵州", "hainan": "海南",
    "hebei": "河北", "heilongjiang": "黑龙江", "henan": "河南", "hubei": "湖北",
    "hunan": "湖南", "jiangsu": "江苏", "liaoning": "辽宁", "neimenggu": "内蒙古",
    "shandong": "山东", "shanghai": "上海", "shanxi": "山西", "xinjiang": "新疆",
    "zhejiang": "浙江",
}
PROVINCE_TO_SLUG = {v: k for k, v in SLUG_TO_PROVINCE.items()}

SUBJECT_WORDS = ["物理", "化学", "生物", "政治", "历史", "地理"]


def _fetch(url: str, retries: int = 4) -> bytes:
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except Exception as e:      # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"下载失败：{url} ({last})")


def _tree(cache_path: str) -> list[str]:
    if os.path.exists(cache_path):
        return json.load(open(cache_path, encoding="utf-8"))
    obj = json.loads(_fetch(TREE).decode("utf-8"))
    paths = [t["path"] for t in obj["tree"] if t["type"] == "blob"]
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(paths, f, ensure_ascii=False)
    return paths


def parse_subject(text: str, category: str) -> str:
    """把专业组文本转成系统的选科要求。

    3+1+2 省份：category=物理类/历史类，补上首选科目；
    3+3 省份：category=综合，直接取文本里的科目。
    """
    s = (text or "").replace("＋", "+").replace("（", "(").replace("）", ")")
    found = []
    for w in SUBJECT_WORDS:
        if w in s:
            found.append(w)
    found.sort(key=lambda w: s.index(w))
    first = {"物理类": "物理", "历史类": "历史"}.get(category)
    if first and first not in found:
        found.insert(0, first)
    if not found:
        return "不限"
    return "+".join(found)


def _level_from_tags(tags, level_name: str) -> str:
    tags = tags or []
    if "985" in tags:
        return "双一流A"
    if "211" in tags:
        return "211"
    if "双一流" in tags:
        return "双一流B"
    return "普通一本" if (level_name or "").startswith("本科") else "普通二本"


def _group_code(major_group: str) -> str:
    s = (major_group or "普通").strip()
    m = re.match(r"([A-Za-z0-9]+)", s)
    return m.group(1) if m else s[:8]


def _num(value):
    try:
        if value in (None, "", "-", "--"):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def build_province(province: str, files: list[str], out_dir: str, raw_dir: str) -> dict:
    slug = PROVINCE_TO_SLUG[province]
    prov_files = [p for p in files
                  if p.startswith(f"data/by_province/{slug}/") and p.endswith("_benke.json")]
    colleges, groups, admissions, pairs = {}, {}, [], []
    years, categories = set(), set()
    total = has_rank = has_score = 0

    for path in sorted(prov_files):
        cache = os.path.join(raw_dir, path.replace("/", "_"))
        if os.path.exists(cache):
            data = open(cache, "rb").read()
        else:
            data = _fetch(RAW + path)
            os.makedirs(raw_dir, exist_ok=True)
            with open(cache, "wb") as f:
                f.write(data)
        obj = json.loads(data.decode("utf-8"))
        year = int(obj["year"])
        category = obj.get("category", "综合")
        years.add(year)
        categories.add(category)

        for r in obj.get("records", []):
            code = str(r.get("school_code") or "").strip()
            name = (r.get("school_name") or "").strip()
            if not name:
                continue
            # 少数年份文件字段错位（如山东 2024）：school_name 是专业名、code 是哈希
            if name[:1].isdigit() or "_" in code:
                continue
            cid = f"C{code}" if code else "C" + hashlib.md5(
                name.encode("utf-8")).hexdigest()[:8]
            colleges[cid] = {
                "college_id": cid, "name": name,
                "province": (r.get("school_province") or "").strip() or "其他",
                "city": (r.get("school_province") or "").strip() or "其他",
                "level": _level_from_tags(r.get("tags"), obj.get("level_name", "本科")),
                "category": "综合",
            }
            mg = (r.get("major_group") or "普通").strip()
            gcode = _group_code(mg)
            gid = f"{slug}-{code or cid}-{gcode}"
            groups[gid] = {
                "group_id": gid, "college_id": cid,
                "group_name": mg, "batch": "本科批",
                "subject_req": parse_subject(mg, category),
                "physical_req": "不限", "single_subject_req": "{}",
            }
            score = _num(r.get("min_score"))
            rank = _num(r.get("min_rank"))
            if score is None and (rank is None or rank <= 0):
                continue
            score = float(score) if score is not None else 0.0
            rank = int(rank) if rank is not None and rank > 0 else 0
            total += 1
            if rank > 0:
                has_rank += 1
            if score > 0:
                has_score += 1
            if score > 0 and rank > 0:
                pairs.append((score, rank))
            admissions.append({
                "group_id": gid, "year": year, "min_score": round(score, 1),
                "min_rank": rank, "plan_count": 0,
            })

    colleges_df = pd.DataFrame(list(colleges.values())).drop_duplicates("college_id")
    groups_df = pd.DataFrame(list(groups.values())).drop_duplicates("group_id")
    if admissions:
        adm_df = (pd.DataFrame(admissions)
                  .drop_duplicates(["group_id", "year"])
                  .sort_values(["year", "group_id"]))
    else:
        adm_df = pd.DataFrame(columns=["group_id", "year", "min_score",
                                       "min_rank", "plan_count"])
    score_rank = _score_rank(pairs, sorted(years))

    os.makedirs(out_dir, exist_ok=True)
    if colleges_df.empty or adm_df.empty:
        meta = {
            "source": "secnotes/gaokao（各省教育考试院公开 PDF/Excel 清洗）",
            "province": province, "slug": slug, "years": sorted(years),
            "categories": sorted(categories), "colleges": 0, "groups": 0,
            "admissions": 0, "rank_coverage": 0.0, "score_coverage": 0.0,
            "notes": ["该省当前文件命名/字段不兼容，暂未导入（可由掌上高考补齐）"],
        }
        with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return meta
    colleges_df.to_csv(os.path.join(out_dir, "colleges.csv"), index=False, encoding="utf-8-sig")
    groups_df.to_csv(os.path.join(out_dir, "major_groups.csv"), index=False, encoding="utf-8-sig")
    adm_df.to_csv(os.path.join(out_dir, "admissions.csv"), index=False, encoding="utf-8-sig")
    score_rank.to_csv(os.path.join(out_dir, "score_rank.csv"), index=False, encoding="utf-8-sig")

    meta = {
        "source": "secnotes/gaokao（各省教育考试院公开 PDF/Excel 清洗）",
        "province": province, "slug": slug,
        "years": sorted(years), "categories": sorted(categories),
        "colleges": int(colleges_df.shape[0]),
        "groups": int(groups_df.shape[0]),
        "admissions": int(adm_df.shape[0]),
        "rank_coverage": round(has_rank / total, 3) if total else 0.0,
        "score_coverage": round(has_score / total, 3) if total else 0.0,
        "notes": [
            "专业组投档线，本科批；院校层次来自 985/211/双一流 标签",
            "位次覆盖率因省而异；覆盖率低的省请使用总分模式",
            "选科要求由专业组文本解析，部分省份未公开细项",
        ],
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def _score_rank(pairs, years) -> pd.DataFrame:
    rows = []
    if len(pairs) >= 20:
        df = pd.DataFrame(pairs, columns=["score", "rank"])
        df = df[df["score"].between(100, 750) & (df["rank"] > 0)]
        g = df.groupby("score", as_index=False)["rank"].median().sort_values("score", ascending=False)
        g["rank"] = np.maximum.accumulate(g["rank"].to_numpy())
        xs, ys = g["score"].to_numpy(), g["rank"].to_numpy()
        scores = np.arange(100, 751)
        ranks = np.interp(scores, xs[::-1], ys[::-1])
    else:
        scores = np.arange(100, 751)
        ranks = np.array([1 + (750 - s) / 650 * 349999 for s in scores])
    for year in years:
        for s, r in zip(scores, ranks):
            rows.append({"year": int(year), "score": int(s), "cum_rank": int(round(r))})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="抓取 secnotes/gaokao 多省投档数据")
    ap.add_argument("--provinces", nargs="+", default=None)
    ap.add_argument("--out-root", default=None)
    args = ap.parse_args(argv)
    base = str(PROJECT_ROOT)
    out_root = args.out_root or os.path.join(base, "data", "secnotes")
    raw_dir = os.path.join(out_root, "_raw")
    files = _tree(os.path.join(out_root, "_tree.json"))
    provinces = args.provinces or sorted(SLUG_TO_PROVINCE.values())
    for p in provinces:
        meta = build_province(p, files, os.path.join(out_root, p), raw_dir)
        print(f"[{p}] 院校 {meta['colleges']}，专业组 {meta['groups']}，"
              f"记录 {meta['admissions']}，年份 {meta['years']}，位次覆盖 {meta['rank_coverage']:.0%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

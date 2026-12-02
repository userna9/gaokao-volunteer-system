"""掌上高考（gaokao.cn / 中国教育在线）数据抓取与清洗。

数据接口：`https://api.eol.cn/gkcx/api/`（站点前端调用的同一接口）。
抓取内容：
  - 院校库：uri=apidata/api/gk/school/lists
  - 投档线：uri=apidata/api/gk/score/province（参数 local_province_id=考生生源省）
产出：与系统一致的四张表（colleges / major_groups / admissions / score_rank）+ meta.json。

用法：
    python -m src.legacy.gaokao_cn --province 湖北 --years 2024 2025 --out data/gaokao_cn

注意：站点为第三方商业网站，请控制抓取频率、遵守其服务条款，仅用于学习研究；
数据版权归原站点所有，不得二次分发。本模块已内置请求间隔与重试。
"""
from __future__ import annotations

from src.core.paths import PROJECT_ROOT

import argparse
import json
import os
import shutil
import ssl
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

API = "https://api.eol.cn/gkcx/api/?"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://www.gaokao.cn/",
    "Accept": "application/json, text/plain, */*",
}
PAGE_SIZE = 20          # 接口上限
DELAY = 0.4             # 每次请求间隔（秒）

PROVINCE_CODE = {
    "北京": 11, "天津": 12, "河北": 13, "山西": 14, "内蒙古": 15,
    "辽宁": 21, "吉林": 22, "黑龙江": 23, "上海": 31, "江苏": 32,
    "浙江": 33, "安徽": 34, "福建": 35, "江西": 36, "山东": 37,
    "河南": 41, "湖北": 42, "湖南": 43, "广东": 44, "广西": 45,
    "海南": 46, "重庆": 50, "四川": 51, "贵州": 52, "云南": 53,
    "西藏": 54, "陕西": 61, "甘肃": 62, "青海": 63, "宁夏": 64, "新疆": 65,
}

_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE


def _request(params: dict, retries: int = 3) -> dict:
    url = API + urllib.parse.urlencode(params)
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25, context=_CTX) as r:
                obj = json.loads(r.read().decode("utf-8", "replace"))
            time.sleep(DELAY)
            return obj
        except Exception as e:            # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"请求失败: {params.get('uri')} params={params} err={last}")


def _items(uri: str, params: dict, save_dir: str | None = None):
    """按页翻取某接口的全部记录，返回 item 列表。"""
    out, page = [], 1
    while True:
        p = {"uri": uri, "page": str(page), "size": str(PAGE_SIZE), **params}
        fp = os.path.join(save_dir, f"page_{page:04d}.json") if save_dir else None
        obj = None
        if fp and os.path.exists(fp):
            try:
                with open(fp, encoding="utf-8") as f:  # 复用已抓取的原始页
                    obj = json.load(f)
            except (json.JSONDecodeError, OSError):
                obj = None                             # 缓存损坏则重新抓取
        if obj is None:
            obj = _request(p)
            if fp:
                os.makedirs(save_dir, exist_ok=True)
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(obj, f, ensure_ascii=False)
        data = obj.get("data")
        if not isinstance(data, dict) or "item" not in data:
            break
        items = data["item"]
        if not items:
            break
        out.extend(items)
        if len(out) >= int(data.get("numFound", 0)) or len(items) < PAGE_SIZE:
            break
        page += 1
    return out


# ---------- 院校库 ----------
def fetch_colleges(schools_dir: str) -> pd.DataFrame:
    """院校库全国一致，缓存目录由调用方给定（默认跨省共用）。"""
    items = _items("apidata/api/gk/school/lists", {}, schools_dir)
    rows = []
    for it in items:
        rows.append({
            "college_id": f"S{it['school_id']}",
            "name": it["name"],
            "province": it.get("province_name", "") or "其他",
            "city": it.get("city_name", "") or it.get("province_name", "") or "其他",
            "level": _level_of(it),
            "category": (it.get("type_name") or "综合类").replace("类", ""),
        })
    return pd.DataFrame(rows).drop_duplicates("college_id")


def _level_of(it: dict) -> str:
    if str(it.get("f985")) == "1":
        return "双一流A"
    if str(it.get("f211")) == "1":
        return "211"
    if (it.get("dual_class_name") or "").strip() == "双一流":
        return "双一流B"
    if (it.get("level_name") or "").strip() == "本科":
        return "普通一本"
    return "普通二本"


# ---------- 投档线 ----------
def fetch_scores(province_code: int, year: int, raw_dir: str) -> list[dict]:
    return _items("apidata/api/gk/score/province",
                  {"local_province_id": str(province_code), "year": str(year)},
                  os.path.join(raw_dir, f"scores_{province_code}_{year}"))


SUBJECT_WORDS = ["物理", "化学", "生物", "政治", "历史", "地理"]


def parse_subject(sg_info: str) -> str:
    """把站点选科说明转成系统格式：'不限' / '物理' / '物理+化学' 等。"""
    s = (sg_info or "").strip()
    if not s or s == "不限":
        return "不限"
    s2 = s.replace("思想政治", "政治")
    if '首选' in s2 and '再选' in s2:
        first, rest = s2.split('再选', 1)
        required = [w for w in SUBJECT_WORDS if w in first]
        second = [w for w in SUBJECT_WORDS if w in rest]
        if required and '或' in rest and second:
            return '或'.join('+'.join(required + [w]) for w in second)
        if required:
            return '+'.join(required + second)
    hits = [w for w in SUBJECT_WORDS if w in s2]
    if not hits:
        return "不限"
    # 去重并保持出现顺序
    seen, ordered = set(), []
    for w in hits:
        if w not in seen:
            seen.add(w)
            ordered.append(w)
    sep = "或" if "或" in s2 else "+"
    return sep.join(ordered)


def build_outputs(province: str, years: list[int], out_dir: str, raw_dir: str,
                  schools_dir: str | None = None,
                  batch: str = "本科批", zslx: str = "普通类") -> dict:
    code = PROVINCE_CODE.get(province)
    if code is None:
        raise ValueError(f"不支持的省份：{province}")

    colleges = fetch_colleges(schools_dir or os.path.join(raw_dir, "schools"))
    cid_name = dict(zip(colleges["college_id"], colleges["name"]))

    group_rows, adm_rows, pairs = {}, [], []
    for year in years:
        recs = fetch_scores(code, year, raw_dir)
        for r in recs:
            if (r.get("local_batch_name") or "").strip() != batch:
                continue
            if zslx and (r.get("zslx_name") or "").strip() != zslx:
                continue
            sid = f"S{r['school_id']}"
            sg = (r.get("sg_name") or "普通").strip()
            # 统一全角/半角括号：不同年份的写法不同，MySQL 的 ai_ci 排序规则
            # 会把它俩判为同一主键，导致 Duplicate entry。
            sg = sg.replace("（", "(").replace("）", ")").replace(" ", "")
            gid = f"{sid}-{r.get('local_batch_name')}-{sg}"
            subj = parse_subject(r.get("sg_info", ""))
            group_rows[gid] = {
                "group_id": gid, "college_id": sid,
                "group_name": f"专业组{sg}" if sg != "普通" else "普通类",
                "batch": batch, "subject_req": subj,
                "physical_req": "不限", "single_subject_req": "{}",
            }
            min_score = _num(r.get("min"))
            min_rank = _num(r.get("min_section"))
            if min_score is None:
                continue
            adm_rows.append({
                "group_id": gid, "year": int(year),
                "min_score": float(min_score),
                "min_rank": int(min_rank) if min_rank else 0,
                "plan_count": int(_num(r.get("num")) or 0),
            })
            if min_rank:
                pairs.append((float(min_score), int(min_rank)))

    groups = pd.DataFrame(list(group_rows.values()))
    admissions = pd.DataFrame(adm_rows).drop_duplicates(["group_id", "year"])
    score_rank = _build_score_rank(pairs, years)

    os.makedirs(out_dir, exist_ok=True)
    colleges.to_csv(os.path.join(out_dir, "colleges.csv"), index=False, encoding="utf-8-sig")
    groups.to_csv(os.path.join(out_dir, "major_groups.csv"), index=False, encoding="utf-8-sig")
    admissions.to_csv(os.path.join(out_dir, "admissions.csv"), index=False, encoding="utf-8-sig")
    score_rank.to_csv(os.path.join(out_dir, "score_rank.csv"), index=False, encoding="utf-8-sig")

    meta = {
        "source": "掌上高考 gaokao.cn（中国教育在线）api.eol.cn",
        "province": province, "province_code": code, "years": years,
        "batch": batch, "zslx": zslx,
        "colleges": int(colleges.shape[0]), "groups": int(groups.shape[0]),
        "admissions": int(admissions.shape[0]),
        "notes": [
            "专业组投档线来自 score/province 接口，含选科要求、最低分、最低位次、省控线",
            "已筛选批次与招生类型（普通类），未合并专项/中外合作等特殊类型",
            "该接口每页上限 20 条、单次查询最多约 200 页（约 4000 条），"
            "因此分数最低的一段记录可能被截断（本数据集最低分约 450）",
            "部分省份该接口只返回首选物理类（如湖北），历史类参数未取到",
            "一分一段表无公开接口，score_rank 由该省历年投档分-位次对重构，属近似映射",
            "数据版权归原站点所有，仅供学习研究，不得二次分发",
        ],
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def _num(v):
    try:
        if v in (None, "", "-", "--"):
            return None
        f = float(v)
        return f
    except (TypeError, ValueError):
        return None


def _build_score_rank(pairs, years) -> pd.DataFrame:
    rows = []
    if pairs:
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


def _schools_dir(raw_root: str, province: str) -> str:
    """返回跨省共用的院校库缓存目录；若只有旧的按省缓存则迁移过来。"""
    shared = os.path.join(raw_root, "_schools")
    if os.path.isdir(shared) and any(f.startswith("page_") for f in os.listdir(shared)):
        return shared
    legacy = os.path.join(raw_root, province, "schools")
    if os.path.isdir(legacy) and any(f.startswith("page_") for f in os.listdir(legacy)):
        shutil.copytree(legacy, shared, dirs_exist_ok=True)
    return shared


def main(argv=None):
    ap = argparse.ArgumentParser(description="抓取掌上高考投档数据")
    ap.add_argument("--province", default="湖北")
    ap.add_argument("--years", nargs="+", type=int, default=[2024, 2025])
    ap.add_argument("--out", default=None)
    ap.add_argument("--raw-dir", default=None)
    ap.add_argument("--batch", default="本科批")
    args = ap.parse_args(argv)
    base = str(PROJECT_ROOT)
    out = args.out or os.path.join(base, "data", "gaokao_cn", args.province)
    raw_root = os.path.join(base, "data", "gaokao_cn", "_raw")
    raw = args.raw_dir or os.path.join(raw_root, args.province)
    schools = _schools_dir(raw_root, args.province)
    meta = build_outputs(args.province, args.years, out, raw,
                         schools_dir=schools, batch=args.batch)
    print(f"[{args.province}] 院校 {meta['colleges']}，专业组 {meta['groups']}，"
          f"投档记录 {meta['admissions']}，年份 {meta['years']}")
    print(f"输出目录：{out}")


if __name__ == "__main__":
    main()

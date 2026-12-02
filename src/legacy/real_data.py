"""真实投档数据抓取与清洗（公开数据源）。

数据源：GitHub 仓库 rootazero/xiaoya-gaokao 的 data/admissions/<province>.csv，
其原始来源标注为各省教育考试院/掌上高考。数据为**真实投档数据**。

口径与限制（详见 README 与报告）：
- 原始数据为“院校×批次×科类×年份”的投档线，多数行缺少专业组与最低位次；
- 本模块聚合为 (院校, 科类) 口径，批次统一为“本科批”；
- 最低位次仅 2025 年可得，其余年份由“投档分→位次”参考映射换算得到；
- 院校层次由投档分分位近似推导；院校地区由名称关键词启发式推断。
"""
from __future__ import annotations

from src.core.paths import PROJECT_ROOT

import json
import os
import urllib.request

import numpy as np
import pandas as pd

PROVINCE_SLUG = {
    "北京": "beijing", "天津": "tianjin", "上海": "shanghai", "重庆": "chongqing",
    "河北": "hebei", "山西": "shanxi", "内蒙古": "neimenggu", "辽宁": "liaoning",
    "吉林": "jilin", "黑龙江": "heilongjiang", "江苏": "jiangsu", "浙江": "zhejiang",
    "安徽": "anhui", "福建": "fujian", "江西": "jiangxi", "山东": "shandong",
    "河南": "henan", "湖北": "hubei", "湖南": "hunan", "广东": "guangdong",
    "广西": "guangxi", "海南": "hainan", "四川": "sichuan", "贵州": "guizhou",
    "云南": "yunnan", "西藏": "xizang", "陕西": "shaanxi", "甘肃": "gansu",
    "青海": "qinghai", "宁夏": "ningxia", "新疆": "xinjiang",
}

RAW_BASE = "https://api.github.com/repos/rootazero/xiaoya-gaokao/contents/data/admissions/{slug}.csv"

# 院校名称中的地区关键词（启发式），用于估计院校所在省
LOCATION_KEYWORDS = [
    "北京", "天津", "上海", "重庆", "河北", "山西", "内蒙古", "辽宁", "吉林",
    "黑龙江", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北",
    "湖南", "广东", "广西", "海南", "四川", "贵州", "云南", "西藏", "陕西",
    "甘肃", "青海", "宁夏", "新疆",
    "武汉", "广州", "深圳", "南京", "杭州", "成都", "西安", "哈尔滨", "长春",
    "沈阳", "大连", "青岛", "济南", "郑州", "长沙", "合肥", "南昌", "福州",
    "厦门", "昆明", "贵阳", "兰州", "太原", "石家庄", "苏州", "无锡", "宁波",
    "温州", "烟台", "洛阳", "开封", "徐州", "常州", "南通", "东莞", "佛山",
    "珠海", "汕头", "桂林", "湘潭", "扬州", "镇江", "保定", "秦皇岛", "唐山",
    "合肥", "芜湖", "蚌埠", "赣州", "九江", "宜昌", "襄阳", "荆州", "株洲",
    "中山", "湛江", "汕头", "泉州", "漳州", "南充", "绵阳", "宝鸡", "咸阳",
]

# 名称→省：城市关键词映射到所属省
CITY_TO_PROVINCE = {
    "武汉": "湖北", "宜昌": "湖北", "襄阳": "湖北", "荆州": "湖北",
    "广州": "广东", "深圳": "广东", "东莞": "广东", "佛山": "广东", "珠海": "广东",
    "汕头": "广东", "湛江": "广东", "中山": "广东",
    "南京": "江苏", "苏州": "江苏", "无锡": "江苏", "常州": "江苏", "南通": "江苏",
    "徐州": "江苏", "扬州": "江苏", "镇江": "江苏",
    "杭州": "浙江", "宁波": "浙江", "温州": "浙江",
    "成都": "四川", "南充": "四川", "绵阳": "四川",
    "西安": "陕西", "宝鸡": "陕西", "咸阳": "陕西",
    "哈尔滨": "黑龙江", "长春": "吉林", "沈阳": "辽宁", "大连": "辽宁",
    "青岛": "山东", "济南": "山东", "烟台": "山东",
    "郑州": "河南", "洛阳": "河南", "开封": "河南",
    "长沙": "湖南", "湘潭": "湖南", "株洲": "湖南",
    "合肥": "安徽", "芜湖": "安徽", "蚌埠": "安徽",
    "南昌": "江西", "赣州": "江西", "九江": "江西",
    "福州": "福建", "厦门": "福建", "泉州": "福建", "漳州": "福建",
    "昆明": "云南", "贵阳": "贵州", "兰州": "甘肃", "太原": "山西",
    "石家庄": "河北", "保定": "河北", "秦皇岛": "河北", "唐山": "河北",
    "桂林": "广西",
}

MAIN_BATCHES = ["本科批", "本科一批", "本科二批"]
REFERENCE_YEAR = 2025


def _raw(repo_path: str) -> bytes:
    req = urllib.request.Request(
        repo_path, headers={"User-Agent": "Mozilla/5.0",
                            "Accept": "application/vnd.github.raw"})
    return urllib.request.urlopen(req, timeout=90).read()


def fetch_province(province: str, raw_dir: str) -> pd.DataFrame:
    """下载并缓存某省的原始投档数据。"""
    slug = PROVINCE_SLUG.get(province)
    if slug is None:
        raise ValueError(f"暂不支持省份：{province}")
    os.makedirs(raw_dir, exist_ok=True)
    cache = os.path.join(raw_dir, f"{slug}.csv")
    if not os.path.exists(cache):
        data = _raw(RAW_BASE.format(slug=slug))
        with open(cache, "wb") as f:
            f.write(data)
    df = pd.read_csv(cache, encoding="utf-8-sig")
    return df


def _province_of(name: str) -> str:
    for kw in LOCATION_KEYWORDS:
        if kw in name:
            return CITY_TO_PROVINCE.get(kw, kw)
    return "其他"


def clean(df: pd.DataFrame, province: str) -> pd.DataFrame:
    d = df.rename(columns={
        "年份": "year", "生源省份": "src_prov", "科类": "subject", "批次": "batch",
        "院校名称": "college", "院校专业组": "group_name", "专业": "major",
        "计划数": "plan", "最低分": "min_score", "最低位次": "min_rank",
    })
    d = d[d["src_prov"] == province].copy()
    d = d[d["batch"].isin(MAIN_BATCHES)].copy()
    d["min_score"] = pd.to_numeric(d["min_score"], errors="coerce")
    d["min_rank"] = pd.to_numeric(d["min_rank"], errors="coerce")
    d["plan"] = pd.to_numeric(d["plan"], errors="coerce")
    d["year"] = pd.to_numeric(d["year"], errors="coerce").astype("Int64")
    d["subject"] = d["subject"].astype(str).str.strip()
    d = d[d["subject"].isin(["物理", "历史"])]
    d = d.dropna(subset=["min_score", "year"])
    d = d[d["min_score"].between(100, 750)]

    # 批次优先取“本科批 > 本科一批 > 本科二批”，同院校同科类同年取最低投档分
    order = {b: i for i, b in enumerate(MAIN_BATCHES)}
    d["batch_rank"] = d["batch"].map(order).fillna(99)
    d = d.sort_values("batch_rank")
    agg = d.groupby(["college", "subject", "year"], as_index=False).agg(
        min_score=("min_score", "min"), plan=("plan", "max"),
        min_rank=("min_rank", "min"), batch=("batch", "first"),
    )
    return agg


def build_score_rank(agg: pd.DataFrame) -> pd.DataFrame:
    """由参考年（2025）的投档分-位次对重构“分数→累计位次”参考表，并复制到各年。"""
    ref = agg.dropna(subset=["min_rank"])
    ref = ref[(ref["min_rank"] > 0)]
    years = sorted(agg["year"].dropna().unique().tolist())
    if ref.empty:
        # 无位次数据时用线性兜底映射（750→1，100→350000）
        rows = []
        for year in years:
            for s in range(100, 751):
                r = int(round(1 + (750 - s) / 650 * 349999))
                rows.append({"year": int(year), "score": s, "cum_rank": r})
        return pd.DataFrame(rows)
    pairs = ref.groupby("min_score", as_index=False)["min_rank"].median()
    pairs = pairs.sort_values("min_score", ascending=False)
    # 分数下降 → 位次增大，强制单调不减
    pairs["min_rank"] = np.maximum.accumulate(pairs["min_rank"].to_numpy())
    xs = pairs["min_score"].to_numpy()
    ys = pairs["min_rank"].to_numpy()
    scores = np.arange(100, 751)
    ranks = np.interp(scores, xs[::-1], ys[::-1])
    rows = []
    for year in years:
        for s, r in zip(scores, ranks):
            rows.append({"year": int(year), "score": int(s), "cum_rank": int(round(r))})
    return pd.DataFrame(rows)


def derive_rank(score_rank: pd.DataFrame, year: int, score: float) -> int:
    from .rank_matching import score_to_rank
    return score_to_rank(score_rank, year, score)


def build_outputs(province: str, out_dir: str, raw_dir: str, seed: int = 7) -> dict:
    df = fetch_province(province, raw_dir)
    agg = clean(df, province)
    score_rank = build_score_rank(agg)

    # 院校层次：按院校中位投档分分位映射到系统既有层次
    med = agg.groupby("college")["min_score"].median().sort_values(ascending=False)
    n = len(med)

    def level_of(c):
        pos = list(med.index).index(c) / max(1, n - 1)
        if pos < 0.02:
            return "双一流A"
        if pos < 0.08:
            return "双一流B"
        if pos < 0.20:
            return "211"
        if pos < 0.50:
            return "普通一本"
        return "普通二本"

    colleges = []
    college_id = {}
    for i, c in enumerate(sorted(agg["college"].unique())):
        cid = f"R{i + 1:04d}"
        college_id[c] = cid
        colleges.append({
            "college_id": cid, "name": c, "province": _province_of(c),
            "city": _province_of(c), "level": level_of(c),
            "category": "综合",
        })
    colleges_df = pd.DataFrame(colleges)

    # 专业组：以 (院校, 科类) 为一个专业组，选科要求取首选科目
    groups = []
    group_of = {}
    gid = 0
    for c in sorted(agg["college"].unique()):
        for subj in ["物理", "历史"]:
            gid += 1
            g = f"RG{gid:05d}"
            group_of[(c, subj)] = g
            groups.append({
                "group_id": g, "college_id": college_id[c],
                "group_name": f"{subj}类", "batch": "本科批",
                "subject_req": subj, "physical_req": "不限",
                "single_subject_req": "{}",
            })
    groups_df = pd.DataFrame(groups)

    admissions = []
    for _, r in agg.iterrows():
        g = group_of[(r["college"], r["subject"])]
        if pd.notna(r["min_rank"]) and r["min_rank"] > 0:
            rank = int(r["min_rank"])
        else:
            rank = derive_rank(score_rank, int(r["year"]), float(r["min_score"]))
        plan = int(r["plan"]) if pd.notna(r["plan"]) and r["plan"] > 0 else 40
        admissions.append({
            "group_id": g, "year": int(r["year"]),
            "min_score": round(float(r["min_score"]), 1),
            "min_rank": rank, "plan_count": plan,
        })
    admissions_df = pd.DataFrame(admissions).drop_duplicates(["group_id", "year"])

    os.makedirs(out_dir, exist_ok=True)
    colleges_df.to_csv(os.path.join(out_dir, "colleges.csv"), index=False, encoding="utf-8-sig")
    groups_df.to_csv(os.path.join(out_dir, "major_groups.csv"), index=False, encoding="utf-8-sig")
    admissions_df.to_csv(os.path.join(out_dir, "admissions.csv"), index=False, encoding="utf-8-sig")
    score_rank.to_csv(os.path.join(out_dir, "score_rank.csv"), index=False, encoding="utf-8-sig")

    meta = {
        "province": province, "source": "rootazero/xiaoya-gaokao (数据来源标注：各省教育考试院/掌上高考)",
        "years": sorted(agg["year"].dropna().unique().astype(int).tolist()),
        "colleges": int(colleges_df.shape[0]), "groups": int(groups_df.shape[0]),
        "admissions": int(admissions_df.shape[0]),
        "rank_available_years": sorted(
            agg.dropna(subset=["min_rank"])["year"].dropna().unique().astype(int).tolist()),
        "caliber_notes": [
            "原始数据为院校×批次×科类×年份投档线，聚合为 (院校, 科类) 口径，批次统一为本科批",
            "最低位次仅参考年可得，其余年份由投档分经参考映射换算，属近似换算",
            "院校层次由投档分分位近似推导；院校地区由名称关键词启发式推断",
        ],
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="抓取并清洗真实投档数据")
    parser.add_argument("--provinces", nargs="+", default=["湖北"])
    parser.add_argument("--out-root", default=None)
    parser.add_argument("--raw-dir", default=None)
    args = parser.parse_args(argv)
    base = str(PROJECT_ROOT)
    out_root = args.out_root or os.path.join(base, "data", "real")
    raw_dir = args.raw_dir or os.path.join(base, "data", "real", "_raw")
    for p in args.provinces:
        slug = PROVINCE_SLUG.get(p, p)
        meta = build_outputs(p, os.path.join(out_root, slug), raw_dir)
        print(f"[{p}] 院校 {meta['colleges']}，专业组 {meta['groups']}，"
              f"投档记录 {meta['admissions']}，年份 {meta['years']}")


if __name__ == "__main__":
    main()

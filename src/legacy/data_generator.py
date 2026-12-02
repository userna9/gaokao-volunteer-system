"""模拟离线数据生成器。

注意：本数据集为**程序化生成的模拟数据**，仅用于课程演示与测试，
不来源于任何真实院校/考生。真实投档数据需向各省教育考试院公开渠道
采集并注明年份与来源（见 README 口径说明）。
"""
from __future__ import annotations

from src.core.paths import PROJECT_ROOT

import json
import os

import numpy as np
import pandas as pd

from .rank_matching import rank_to_score
from ..utils import normal_cdf


YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]

# 院校库（名称/地点/层次/类别为演示用，投档数据为模拟）
COLLEGES = [
    ("清华大学", "北京", "北京", "双一流A", "综合"),
    ("北京大学", "北京", "北京", "双一流A", "综合"),
    ("复旦大学", "上海", "上海", "双一流A", "综合"),
    ("上海交通大学", "上海", "上海", "双一流A", "理工"),
    ("浙江大学", "浙江", "杭州", "双一流A", "综合"),
    ("中国科学技术大学", "安徽", "合肥", "双一流A", "理工"),
    ("南京大学", "江苏", "南京", "双一流A", "综合"),
    ("武汉大学", "湖北", "武汉", "双一流A", "综合"),
    ("华中科技大学", "湖北", "武汉", "双一流A", "理工"),
    ("中山大学", "广东", "广州", "双一流A", "综合"),
    ("四川大学", "四川", "成都", "双一流A", "综合"),
    ("中南大学", "湖南", "长沙", "双一流A", "综合"),
    ("西安交通大学", "陕西", "西安", "双一流A", "理工"),
    ("哈尔滨工业大学", "黑龙江", "哈尔滨", "双一流A", "理工"),
    ("湖南大学", "湖南", "长沙", "双一流B", "综合"),
    ("东北大学", "辽宁", "沈阳", "双一流B", "理工"),
    ("郑州大学", "河南", "郑州", "双一流B", "综合"),
    ("云南大学", "云南", "昆明", "双一流B", "综合"),
    ("西北农林科技大学", "陕西", "杨凌", "双一流B", "农林"),
    ("新疆大学", "新疆", "乌鲁木齐", "双一流B", "综合"),
    ("中国农业大学", "北京", "北京", "双一流B", "农林"),
    ("中央民族大学", "北京", "北京", "双一流B", "综合"),
    ("北京邮电大学", "北京", "北京", "211", "理工"),
    ("对外经济贸易大学", "北京", "北京", "211", "财经"),
    ("中央财经大学", "北京", "北京", "211", "财经"),
    ("上海财经大学", "上海", "上海", "211", "财经"),
    ("南京航空航天大学", "江苏", "南京", "211", "理工"),
    ("南京理工大学", "江苏", "南京", "211", "理工"),
    ("苏州大学", "江苏", "苏州", "211", "综合"),
    ("武汉理工大学", "湖北", "武汉", "211", "理工"),
    ("中南财经政法大学", "湖北", "武汉", "211", "财经"),
    ("暨南大学", "广东", "广州", "211", "综合"),
    ("华南师范大学", "广东", "广州", "211", "师范"),
    ("西南交通大学", "四川", "成都", "211", "理工"),
    ("电子科技大学", "四川", "成都", "211", "理工"),
    ("西安电子科技大学", "陕西", "西安", "211", "理工"),
    ("西北大学", "陕西", "西安", "211", "综合"),
    ("福州大学", "福建", "福州", "211", "理工"),
    ("南昌大学", "江西", "南昌", "211", "综合"),
    ("合肥工业大学", "安徽", "合肥", "211", "理工"),
    ("首都医科大学", "北京", "北京", "普通一本", "医药"),
    ("哈尔滨医科大学", "黑龙江", "哈尔滨", "普通一本", "医药"),
    ("南方医科大学", "广东", "广州", "普通一本", "医药"),
    ("深圳大学", "广东", "深圳", "普通一本", "综合"),
    ("首都师范大学", "北京", "北京", "普通一本", "师范"),
    ("天津师范大学", "天津", "天津", "普通一本", "师范"),
    ("河北大学", "河北", "保定", "普通一本", "综合"),
    ("山西大学", "山西", "太原", "普通一本", "综合"),
    ("辽宁大学", "辽宁", "沈阳", "普通一本", "综合"),
    ("东北师范大学", "吉林", "长春", "普通一本", "师范"),
    ("华东政法大学", "上海", "上海", "普通一本", "政法"),
    ("上海对外经贸大学", "上海", "上海", "普通一本", "财经"),
    ("南京邮电大学", "江苏", "南京", "普通一本", "理工"),
    ("杭州电子科技大学", "浙江", "杭州", "普通一本", "理工"),
    ("浙江工业大学", "浙江", "杭州", "普通一本", "理工"),
    ("宁波大学", "浙江", "宁波", "普通一本", "综合"),
    ("安徽大学", "安徽", "合肥", "普通一本", "综合"),
    ("福建师范大学", "福建", "福州", "普通一本", "师范"),
    ("江西财经大学", "江西", "南昌", "普通一本", "财经"),
    ("山东师范大学", "山东", "济南", "普通一本", "师范"),
    ("河南大学", "河南", "开封", "普通一本", "综合"),
    ("湖北大学", "湖北", "武汉", "普通一本", "综合"),
    ("湘潭大学", "湖南", "湘潭", "普通一本", "综合"),
    ("华南农业大学", "广东", "广州", "普通一本", "农林"),
    ("重庆邮电大学", "重庆", "重庆", "普通一本", "理工"),
    ("成都理工大学", "四川", "成都", "普通一本", "理工"),
    ("北京联合大学", "北京", "北京", "普通二本", "综合"),
    ("天津商业大学", "天津", "天津", "普通二本", "财经"),
    ("河北经贸大学", "河北", "石家庄", "普通二本", "财经"),
    ("沈阳大学", "辽宁", "沈阳", "普通二本", "综合"),
    ("长春大学", "吉林", "长春", "普通二本", "综合"),
    ("哈尔滨学院", "黑龙江", "哈尔滨", "普通二本", "综合"),
    ("江苏理工学院", "江苏", "常州", "普通二本", "理工"),
    ("温州大学", "浙江", "温州", "普通二本", "综合"),
    ("闽南师范大学", "福建", "漳州", "普通二本", "师范"),
    ("赣南师范大学", "江西", "赣州", "普通二本", "师范"),
    ("齐鲁工业大学", "山东", "济南", "普通二本", "理工"),
    ("湖北文理学院", "湖北", "襄阳", "普通二本", "综合"),
    ("韶关学院", "广东", "韶关", "普通二本", "综合"),
    ("绵阳师范学院", "四川", "绵阳", "普通二本", "师范"),
    ("宝鸡文理学院", "陕西", "宝鸡", "普通二本", "综合"),
]

# 指定 7 所“临床医学类”专业组要求“物理+化学+生物”，用于演示选科过滤
CLINICAL_COLLEGES = [
    "华中科技大学", "武汉大学", "中山大学", "四川大学",
    "中南大学", "首都医科大学", "哈尔滨医科大学",
]

LEVEL_BASE_RANK = {
    "双一流A": (2200, 9000),
    "双一流B": (8000, 16000),
    "211": (13000, 26000),
    "普通一本": (16000, 34000),
    "普通二本": (34000, 82000),
}


def _group_specs(category: str, name: str) -> list[tuple[str, str, str]]:
    """返回 (组名, 选科要求, 体检要求)。"""
    specs: list[tuple[str, str, str]] = []
    if name in CLINICAL_COLLEGES:
        specs.append(("临床医学类", "物理+化学+生物", "色盲"))
    if category in ("医药",):
        specs.append(("医学技术类", "物理+化学", "不限"))
        specs.append(("医学管理类", "不限", "不限"))
    elif category in ("理工",):
        specs.append(("工科试验班", "物理+化学", "不限"))
        specs.append(("理科试验班", "物理", "不限"))
        specs.append(("经管类", "不限", "不限"))
    elif category in ("综合",):
        specs.append(("理科类", "物理", "不限"))
        specs.append(("文科类", "历史", "不限"))
        specs.append(("经管类", "不限", "不限"))
    elif category in ("师范", "语言", "财经", "政法", "农林"):
        specs.append(("文科类", "历史", "不限"))
        specs.append(("经管类", "不限", "不限"))
        if category == "师范":
            specs.append(("公费师范（提前批）", "不限", "不限"))
    else:
        specs.append(("综合类", "不限", "不限"))
    return specs


def build_score_rank(rng: np.random.Generator) -> pd.DataFrame:
    """生成一分一段表（某省 2019-2025，总分 100-750）。"""
    rows = []
    total = 350_000
    for year in YEARS:
        mean = 430.0 + (year - 2022) * 2.0  # 年份间难度轻微漂移
        std = 82.0
        for score in range(750, 99, -1):
            cum = int(total * (1.0 - normal_cdf((score - mean) / std)))
            cum = max(1, cum)
            rows.append({"year": year, "score": score, "cum_rank": cum})
    df = pd.DataFrame(rows)
    df = df.sort_values(["year", "score"], ascending=[True, False]).reset_index(drop=True)
    # 确保同一年内累计位次随分数下降单调不减（使用累进最大值而非全局最大值）
    df = df.sort_values(["year", "score"], ascending=[True, False])
    df["cum_rank"] = df.groupby("year")["cum_rank"].cummax()
    return df


def build_colleges(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for i, (name, province, city, level, category) in enumerate(COLLEGES):
        rows.append({
            "college_id": f"C{i + 1:03d}",
            "name": name,
            "province": province,
            "city": city,
            "level": level,
            "category": category,
        })
    return pd.DataFrame(rows)


def build_groups(colleges: pd.DataFrame) -> pd.DataFrame:
    rows = []
    gid = 0
    for _, c in colleges.iterrows():
        for group_name, subject_req, physical_req in _group_specs(c["category"], c["name"]):
            single: dict[str, float] = {}
            if subject_req.startswith("物理") or subject_req == "物理":
                single = {"数学": 90.0}
            elif c["category"] in ("财经", "语言", "政法"):
                single = {"外语": 110.0}
            gid += 1
            rows.append({
                "group_id": f"G{gid:03d}",
                "college_id": c["college_id"],
                "group_name": group_name,
                "batch": "提前批" if "提前批" in group_name else "本科批",
                "subject_req": subject_req,
                "physical_req": physical_req,
                "single_subject_req": json.dumps(single, ensure_ascii=False),
            })
    return pd.DataFrame(rows)


def build_admissions(
    colleges: pd.DataFrame,
    groups: pd.DataFrame,
    score_rank: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    rows = []
    for _, g in groups.iterrows():
        college = colleges[colleges["college_id"] == g["college_id"]].iloc[0]
        lo, hi = LEVEL_BASE_RANK[college["level"]]
        base_rank = float(rng.uniform(lo, hi))
        if g["group_name"] == "临床医学类":
            base_rank *= 0.75  # 临床医学通常更热门、位次更靠前
        # 同校不同专业组位次微调
        base_rank += float(rng.uniform(-2000, 2000))
        base_rank = max(300.0, base_rank)
        plan = int(rng.uniform(*{
            "双一流A": (15, 60), "双一流B": (20, 80), "211": (25, 100),
            "普通一本": (40, 180), "普通二本": (60, 320),
        }[college["level"]]))
        for year in YEARS:
            noise = float(rng.normal(0.0, max(1200.0, base_rank * 0.22)))
            min_rank = int(round(base_rank + noise))
            min_rank = max(100, min_rank)
            min_score = rank_to_score(score_rank, year, min_rank) + float(rng.normal(0.0, 1.5))
            min_score = float(np.clip(min_score, 100.0, 750.0))
            rows.append({
                "group_id": g["group_id"],
                "year": year,
                "min_score": round(min_score, 1),
                "min_rank": min_rank,
                "plan_count": plan,
            })
    return pd.DataFrame(rows)


def generate_dataset(output_dir: str, seed: int = 42) -> None:
    """生成整套模拟数据并写入 CSV。"""
    rng = np.random.default_rng(seed)
    os.makedirs(output_dir, exist_ok=True)
    colleges = build_colleges(rng)
    groups = build_groups(colleges)
    score_rank = build_score_rank(rng)
    admissions = build_admissions(colleges, groups, score_rank, rng)

    colleges.to_csv(os.path.join(output_dir, "colleges.csv"), index=False, encoding="utf-8-sig")
    groups.to_csv(os.path.join(output_dir, "major_groups.csv"), index=False, encoding="utf-8-sig")
    score_rank.to_csv(os.path.join(output_dir, "score_rank.csv"), index=False, encoding="utf-8-sig")
    admissions.to_csv(os.path.join(output_dir, "admissions.csv"), index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else str(PROJECT_ROOT / "data")
    generate_dataset(out)
    print(f"模拟数据已生成到 {os.path.abspath(out)}")

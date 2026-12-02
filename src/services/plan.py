"""冲稳保方案生成服务（双数据源）。

两种数据源：
  1. `admission`（默认）：掌上高考的**专业级**录取数据，覆盖 29 省、2018–2026。
     优势：省份全覆盖、年份多、粒度最细（到专业）。
     劣势：二手来源，无专业组编号。
  2. `toudang`：各省考试院官方**专业组级**投档线，覆盖广东/湖南/江苏。
     优势：官方一手来源、有专业组编号、广东有招生计划数。
     劣势：省份少。

设计原则（都是被真实数据逼出来的）：
  - **位次比例优先于概率**：2 年样本的对数正态 sigma 太大，概率会两极分化。
  - **组号复用防护**：同组号跨年可能不是同一个组（广东 31% 的组选科要求变了）。
  - **明确标注不确定性**：样本年数、数据来源、排除原因全部返回。
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

from src.crud.data2 import read_only_connection
from src.services.recommendations import ELECTIVES, current_china_year, rank_basis, tier_for
from src.utils import subject_match_detail
from src.utils.text import normalized

# ============================================================
# 省份与数据源配置
# ============================================================

ALL_PROVINCES = (
    '北京 天津 河北 山西 内蒙古 辽宁 吉林 黑龙江 上海 江苏 浙江 安徽 福建 江西 '
    '山东 河南 湖北 湖南 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆'
).split()

# admission 数据源：哪些省份有"普通类 + 有位次"的数据
# 西藏排除：2021–2026 全库仅 2,449 条，带位次的不到 20 条，无法支撑位次比较。
# 新疆：2023–2025 有 4 万条带位次数据（老高考 1=理科 / 2=文科），可接入。
ADMISSION_PROVINCES = set(ALL_PROVINCES) - {'西藏'}

# toudang 数据源：(province_id, 表名, 批次过滤, 是否有 subject_req)
TOUDANG_PROVINCES = {
    '湖南': (43, 'hn_toudang', " AND batch='本科批(普通)'", False),
    '广东': (44, 'major_group_toudang_full', '', False),
    '江苏': (32, 'js_toudang', '', True),
}

# `admission.batch` 的格式是「前缀-dict_batch的id」，前缀各省不同：
#   上海/北京 = 3-14、内蒙古/吉林 = 2073-14、云南 = 2073-47（本科批B段）
# 所以按 `SUBSTRING_INDEX(batch,'-',-1)` 匹配 dict_batch，不能硬编码。
_BENKE_BATCH_IDS_CACHE: list[str] | None = None


def _benke_batch_ids(cur) -> list[str]:
    """本科批的 batch_id 集合（排除艺术/体育/专科/提前批）。"""
    global _BENKE_BATCH_IDS_CACHE
    if _BENKE_BATCH_IDS_CACHE is not None:
        return _BENKE_BATCH_IDS_CACHE
    cur.execute(
        "SELECT batch_id, batch_name FROM dict_batch "
        "WHERE (batch_name LIKE '%本科%' OR batch_name LIKE '%一段%' "
        "       OR batch_name LIKE '%二段%' OR batch_name = '普通类平行录取') "
        "AND batch_name NOT LIKE '%艺术%' AND batch_name NOT LIKE '%体育%' "
        "AND batch_name NOT LIKE '%专科%' AND batch_name NOT LIKE '%高职%' "
        "AND batch_name NOT LIKE '%提前%' AND batch_name NOT LIKE '%专项%' "
        "AND batch_name NOT LIKE '%特殊%'")
    ids = [str(r['batch_id']) for r in cur.fetchall()]
    if not ids:
        ids = ['14']
    _BENKE_BATCH_IDS_CACHE = ids
    return ids

TIER_RATIOS = {
    '冲': '考生位次 / 历史最低位次 ∈ (1.00, 1.20]',
    '稳': '考生位次 / 历史最低位次 ∈ (0.90, 1.00]',
    '保': '考生位次 / 历史最低位次 ≤ 0.90',
}


# ============================================================
# 请求模型
# ============================================================

class PlanRequest(BaseModel):
    """冲稳保方案请求。"""
    province: str = Field(description='生源省份')
    year: int = Field(ge=2020, le=2100, description='考生成绩年份')
    track: Literal['物理', '历史', '综合']
    electives: list[str] = Field(min_length=0, max_length=3,
                                 description='再选科目；3+3 省份可为空')
    score: int | None = Field(default=None, ge=0, le=900)
    rank: int | None = Field(default=None, ge=1, le=10000000)
    source: Literal['admission', 'toudang'] = Field(default='admission')
    rush: int = Field(default=6, ge=0, le=30)
    stable: int = Field(default=12, ge=0, le=45)
    safe: int = Field(default=8, ge=0, le=30)
    history_years: int = Field(default=3, ge=2, le=5)
    max_same_province: int = Field(default=8, ge=1, le=40)
    schemes: int = Field(default=1, ge=1, le=3)

    @model_validator(mode='after')
    def check_input(self):
        if self.province not in ALL_PROVINCES:
            raise ValueError(f'未知省份「{self.province}」')
        if self.year > current_china_year():
            raise ValueError('成绩年份不能晚于当前年份。')
        if self.score is None and self.rank is None:
            raise ValueError('请输入分数或位次。')
        if self.rush + self.stable + self.safe == 0:
            raise ValueError('冲稳保数量不能全为 0。')
        if self.source == 'toudang' and self.province not in TOUDANG_PROVINCES:
            raise ValueError(f'官方投档线数据源仅支持 {"、".join(TOUDANG_PROVINCES)}；'
                             f'其他省份请使用 admission 数据源。')
        if self.source == 'admission' and self.province not in ADMISSION_PROVINCES:
            raise ValueError(f'{self.province} 暂无带位次的普通类录取数据。')
        return self


# ============================================================
# 数据加载：admission（专业级）
# ============================================================

def _load_admission(cur, req: PlanRequest, years: list[int]) -> list[dict]:
    """读取专业级录取数据（同时兼容新高考与老高考）。

    老高考省份（2021–2024 的河南/四川/山西/云南/陕西/内蒙古/宁夏/青海，
    以及 2021–2023 的安徽/江西/广西/贵州/甘肃/黑龙江/吉林）没有 subject_req，
    但 batch 前缀能区分文理：`1-*` = 理科、`2-*` = 文科。
    理科近似对应新高考「物理类」，文科近似对应「历史类」。
    """
    if not years:
        return []
    batch_ids = _benke_batch_ids(cur)
    batches = ','.join(['%s'] * len(batch_ids))
    placeholders = ','.join(['%s'] * len(years))
    base_sql = (
        f"SELECT a.school_id, s.name AS school_name, s.province AS school_province, "
        f"s.city AS school_city, s.is_985, s.is_211, s.school_type, s.type_name, s.ruanke_rank, "
        f"a.special_name, a.year, a.min_score, a.min_rank, a.subject_req, a.batch "
        f"FROM admission a LEFT JOIN school s ON s.id=a.school_id "
        f"WHERE a.province=%s AND a.year IN ({placeholders}) "
        f"AND SUBSTRING_INDEX(a.batch,'-',-1) IN ({batches}) "
        f"AND a.min_rank IS NOT NULL AND a.min_rank>0 AND "
    )
    # 1) 新高考：subject_req 有值
    cur.execute(base_sql + "a.subject_req IS NOT NULL AND a.subject_req<>''",
                (req.province, *years, *batch_ids))
    rows = list(cur.fetchall())

    # 2) 老高考：subject_req 为空，用 batch 前缀推断文理
    if req.track in ('物理', '历史'):
        prefix = '1' if req.track == '物理' else '2'   # 1=理科, 2=文科
        cur.execute(base_sql + "(a.subject_req IS NULL OR a.subject_req='') "
                    "AND a.batch LIKE %s",
                    (req.province, *years, *batch_ids, prefix + '-%'))
        for r in cur.fetchall():
            r['subject_req'] = '__OLD_GAOKAO__'   # 标记：老高考文理数据
            rows.append(r)
    return rows


# ============================================================
# 数据加载：toudang（专业组级）
# ============================================================

def _load_toudang(cur, req: PlanRequest, years: list[int]) -> list[dict]:
    province_id, table, batch_filter, has_subject = TOUDANG_PROVINCES[req.province]
    if not years:
        return []
    placeholders = ','.join(['%s'] * len(years))
    subject_col = 'subject_req' if has_subject else 'NULL AS subject_req'
    sql = (f'SELECT school_name, group_code, year, min_score, min_rank, {subject_col} '
           f'FROM `{table}` WHERE track=%s AND year IN ({placeholders}){batch_filter} '
           f'AND min_rank IS NOT NULL AND min_rank > 0')
    cur.execute(sql, (req.track.strip() if hasattr(req.track, 'strip') else req.track, *years))
    return list(cur.fetchall())


def _load_toudang_electives(cur, req: PlanRequest, years: list[int]) -> dict[tuple[str, str, int], str]:
    """从 special_group 加载组号→选科要求（去掉全角括号）。"""
    if not years:
        return {}
    province_id = TOUDANG_PROVINCES[req.province][0]
    placeholders = ','.join(['%s'] * len(years))
    cur.execute(
        f"SELECT school_name, group_name, year, elective_info FROM special_group "
        f"WHERE province_id=%s AND year IN ({placeholders}) AND batch='14' "
        f"AND group_name IS NOT NULL AND group_name <> ''",
        (province_id, *years))
    out = {}
    for r in cur.fetchall():
        gno = normalized(r['group_name'])
        gno = re.sub(r'^[（(]|[）)]$', '', gno)
        if re.fullmatch(r'\d+', gno):
            gno = re.sub(r'\D', '', gno)
        if gno:
            out[(normalized(r['school_name']), gno, int(r['year']))] = r['elective_info'] or ''
    return out


# ============================================================
# 候选构造
# ============================================================

def _level_from_row(row: dict) -> str:
    if row.get('is_985'):
        return '985'
    if row.get('is_211'):
        return '211'
    st = str(row.get('school_type') or '')
    if '专科' in st:
        return '专科'
    rk = row.get('ruanke_rank')
    if isinstance(rk, (int, float)) and 0 < rk <= 300:
        return '普通一本'
    return '普通本科'


def _hit_years(ratios: list[float]) -> int:
    """历史年份中「考生位次 <= 该年最低位次」的年数。"""
    return sum(1 for x in ratios if x <= 1.0)


def _build_admission_candidates(filings, req: PlanRequest, candidate_rank: int):
    """专业级候选：按 (院校, 专业) 聚合。"""
    latest_year = max((int(r['year']) for r in filings), default=req.year - 1)
    by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in filings:
        key = (r['school_name'] or '', r['special_name'] or '')
        if not key[0] or not key[1]:
            continue
        by_key[key].append({
            'year': int(r['year']),
            'score': float(r['min_score']) if r['min_score'] is not None else None,
            'rank': int(r['min_rank']),
            'req': r['subject_req'] or '',
            '_row': r,
        })

    # 3+1+2：首选科目（物理/历史）也要参与匹配；3+3 省份 track='综合' 不是科目，不能加
    chosen = set(req.electives)
    if req.track in ('物理', '历史'):
        chosen.add(req.track)
    candidates, excluded = [], Counter()

    for (school, major), recs in by_key.items():
        recs.sort(key=lambda x: -x['year'])
        latest = recs[0]
        if latest['year'] != latest_year:
            excluded['无最新年份记录'] += 1
            continue
        # 老高考数据（文理分科）已按 batch 前缀过滤过科类，选科视为满足
        if latest['req'] == '__OLD_GAOKAO__':
            pass
        else:
            ok, _note = subject_match_detail(latest['req'], chosen)
            if not ok:
                excluded['选科不匹配'] += 1
                continue

        # 历史：同选科要求；老高考（文理分科）与新高考（首选物理/历史）同科类可兼容
        hist = []
        for r in recs[1:]:
            if r['req'] == latest['req']:
                hist.append(r)
            elif latest['req'] == '__OLD_GAOKAO__' or r['req'] == '__OLD_GAOKAO__':
                hist.append(r)   # 新老高考跨年：科类基础一致，视为可比
        ratios = [candidate_rank / r['rank'] for r in ([latest] + hist) if r['rank'] > 0]
        if not ratios:
            excluded['历史位次无效'] += 1
            continue
        ratio = candidate_rank / latest['rank']
        tier = tier_for(candidate_rank, latest['rank'])
        if tier is None:
            excluded['超出冲刺范围'] += 1
            continue

        row = latest['_row']
        candidates.append({
            'school_id': row.get('school_id') or 0,
            'school': school,
            'major': major,
            'group_code': '',
            'school_province': row.get('school_province') or '',
            'school_city': row.get('school_city') or '',
            'level': _level_from_row(row),
            'type_name': row.get('type_name') or '',
            'subject_req': latest['req'],
            'latest_year': latest['year'],
            'latest_score': latest['score'],
            'latest_rank': latest['rank'],
            'latest_ratio': round(ratio, 4),
            'tier': tier,
            'history': [
                {'year': r['year'], 'score': r['score'], 'rank': r['rank'],
                 'ratio': round(candidate_rank / r['rank'], 4)}
                for r in hist
            ],
            'history_count': len(ratios),
            'hit_years': _hit_years(ratios),
            'ratio_mean': round(sum(ratios) / len(ratios), 4),
            'ratio_std': round(
                math.sqrt(sum((x - sum(ratios) / len(ratios)) ** 2 for x in ratios)
                          / max(len(ratios) - 1, 1)), 4) if len(ratios) > 1 else 0.0,
        })
    return candidates, dict(excluded)


def _build_toudang_candidates(filings, electives_map, req: PlanRequest, candidate_rank: int):
    """专业组级候选。"""
    latest_year = max((int(r['year']) for r in filings), default=req.year - 1)
    by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in filings:
        name = normalized(row['school_name'])
        code = str(row['group_code'] or '').strip()
        if not name or not code:
            continue
        by_key[(name, code)].append({
            'year': int(row['year']),
            'score': row['min_score'],
            'rank': int(row['min_rank']),
            'req': row.get('subject_req'),
        })

    # 3+1+2：首选科目（物理/历史）也要参与匹配；3+3 省份 track='综合' 不是科目，不能加
    chosen = set(req.electives)
    if req.track in ('物理', '历史'):
        chosen.add(req.track)
    candidates, excluded = [], Counter()

    for (school, code), recs in by_key.items():
        recs.sort(key=lambda x: -x['year'])
        latest = recs[0]
        if latest['year'] != latest_year:
            excluded['无最新年份记录'] += 1
            continue
        subj_req = latest['req'] or electives_map.get((school, code, latest['year']), '')
        if not subj_req:
            excluded['无选科要求（无法核验）'] += 1
            continue
        ok, _ = subject_match_detail(subj_req, chosen)
        if not ok:
            excluded['选科不匹配'] += 1
            continue

        comparable = [latest]
        for r in recs[1:]:
            hist_req = r['req'] or electives_map.get((school, code, r['year']), '')
            if hist_req and normalized(hist_req) != normalized(subj_req):
                continue
            comparable.append(r)

        ratios = [candidate_rank / r['rank'] for r in comparable if r['rank'] > 0]
        if not ratios:
            excluded['历史位次无效'] += 1
            continue
        ratio = candidate_rank / latest['rank']
        tier = tier_for(candidate_rank, latest['rank'])
        if tier is None:
            excluded['超出冲刺范围'] += 1
            continue
        history = [r for r in comparable if r['year'] < latest['year']]

        candidates.append({
            'school_id': 0,
            'school': school,
            'major': '',
            'group_code': code,
            'school_province': '',
            'school_city': '',
            'level': '未知',
            'type_name': '',
            'subject_req': subj_req,
            'latest_year': latest['year'],
            'latest_score': latest['score'],
            'latest_rank': latest['rank'],
            'latest_ratio': round(ratio, 4),
            'tier': tier,
            'history': [
                {'year': r['year'], 'score': r['score'], 'rank': r['rank'],
                 'ratio': round(candidate_rank / r['rank'], 4)}
                for r in history
            ],
            'history_count': len(comparable),
            'hit_years': _hit_years(ratios),
            'ratio_mean': round(sum(ratios) / len(ratios), 4),
            'ratio_std': round(
                math.sqrt(sum((x - sum(ratios) / len(ratios)) ** 2 for x in ratios)
                          / max(len(ratios) - 1, 1)), 4) if len(ratios) > 1 else 0.0,
        })
    return candidates, dict(excluded)


# ============================================================
# 方案生成与风险审查
# ============================================================

_LEVEL_WEIGHT = {'985': 5, '211': 4, '普通一本': 3, '普通本科': 2, '专科': 1, '未知': 0}


def _pick(items: list[dict], count: int, max_same_province: int, key) -> list[dict]:
    picked, remaining = [], list(items)
    counters: dict[str, int] = {}
    while len(picked) < count and remaining:
        ok = [c for c in remaining
              if counters.get(c['school_province'], 0) < max_same_province]
        if not ok:
            break
        best = max(ok, key=key)
        picked.append(best)
        counters[best['school_province']] = counters.get(best['school_province'], 0) + 1
        remaining.remove(best)
    return picked


def _risk_review(picked: list[dict], candidate_rank: int) -> dict:
    issues = []
    if not picked:
        return {'issues': issues, 'concentration': {}}

    provinces = Counter(x['school_province'] for x in picked if x['school_province'])
    total = sum(provinces.values())
    concentration = {k: round(v / total, 2) for k, v in provinces.most_common(5)} if total else {}
    for prov, share in concentration.items():
        if share >= 0.6:
            issues.append({'type': '集中度', 'severity': '高',
                           'message': f'{prov} 院校占比 {share:.0%}，建议分散地域'})

    ordered = sorted(picked, key=lambda x: x['latest_rank'])
    gaps = []
    for a, b in zip(ordered, ordered[1:]):
        ratio = b['latest_rank'] / a['latest_rank'] if a['latest_rank'] else 0
        if ratio >= 3.0:
            gaps.append({'from': f"{a['school']}{a['major']}", 'to': f"{b['school']}{b['major']}",
                         'ratio': round(ratio, 2)})
    if gaps:
        issues.append({'type': '梯度断层', 'severity': '中',
                       'message': f'存在 {len(gaps)} 处档位跨度过大', 'detail': gaps[:3]})

    thin = [x for x in picked if x['history_count'] < 2]
    if thin:
        issues.append({'type': '样本不足', 'severity': '中',
                       'message': f'{len(thin)} 个选项只有 1 年历史，把握度仅供参考',
                       'detail': [f"{x['school']}{x['major']}" for x in thin[:5]]})

    if picked and all(x['tier'] == '保' for x in picked):
        issues.append({'type': '分数浪费', 'severity': '低',
                       'message': '全部为保底选项，可适当增加冲/稳'})
    return {'issues': issues, 'concentration': concentration}


def generate_plan(req: PlanRequest):
    """生成冲稳保方案。"""
    with read_only_connection() as cur:
        basis = rank_basis(cur, req)
        candidate_rank = basis['rank']

        if req.source == 'toudang':
            province_id, table, batch_filter, _ = TOUDANG_PROVINCES[req.province]
            cur.execute(
                f"SELECT DISTINCT year FROM `{table}` WHERE track=%s AND year < %s{batch_filter} "
                f"ORDER BY year DESC LIMIT %s",
                (req.track, req.year, req.history_years))
            years = [int(r['year']) for r in cur.fetchall()]
            if not years:
                raise HTTPException(422, f'{req.province} {req.track} 类在成绩年份之前没有投档记录。')
            filings = _load_toudang(cur, req, years)
            if not filings:
                if req.province == '江苏':
                    raise HTTPException(
                        422, '江苏目前只有 2026 年带位次的投档数据，缺少更早的一分一段表，'
                             '无法换算历史位次。可改用「专业组与选科」查询历史投档线。')
                raise HTTPException(422, '未找到可用的历史投档记录。')
            electives_map = _load_toudang_electives(cur, req, years)
            candidates, excluded = _build_toudang_candidates(
                filings, electives_map, req, candidate_rank)
        else:
            batch_ids = _benke_batch_ids(cur)
            bph = ','.join(['%s'] * len(batch_ids))
            # 新高考：subject_req 有值；老高考：subject_req 为空但 batch 前缀区分文理
            # 注意：SQL 字面量里的 % 必须写成 %%（pymysql 用 % 做参数占位）
            if req.track == '物理':
                subject_clause = "(subject_req<>'' OR batch LIKE '1-%%')"
            elif req.track == '历史':
                subject_clause = "(subject_req<>'' OR batch LIKE '2-%%')"
            else:
                subject_clause = "subject_req<>''"
            cur.execute(
                f"SELECT DISTINCT year FROM admission WHERE province=%s AND year < %s "
                f"AND SUBSTRING_INDEX(batch,'-',-1) IN ({bph}) "
                f"AND {subject_clause} AND min_rank>0 ORDER BY year DESC LIMIT %s",
                (req.province, req.year, *batch_ids, req.history_years))
            years = [int(r['year']) for r in cur.fetchall()]
            if not years:
                raise HTTPException(422, f'{req.province} 在成绩年份之前没有可用的录取记录。')
            filings = _load_admission(cur, req, years)
            if not filings:
                raise HTTPException(422, '未找到可用的录取记录。')
            candidates, excluded = _build_admission_candidates(filings, req, candidate_rank)

    buckets = {'冲': [], '稳': [], '保': []}
    for c in candidates:
        buckets[c['tier']].append(c)

    def rush_key(c):
        return (_LEVEL_WEIGHT.get(c['level'], 0), -c['latest_ratio'])

    def stable_key(c):
        return (c['hit_years'] / max(c['history_count'], 1),
                _LEVEL_WEIGHT.get(c['level'], 0), -c['ratio_std'])

    def safe_key(c):
        return (c['hit_years'] / max(c['history_count'], 1),
                -abs(c['ratio_mean'] - 0.90), _LEVEL_WEIGHT.get(c['level'], 0))

    schemes = []
    for si in range(req.schemes):
        rush = _pick(buckets['冲'], req.rush, req.max_same_province, rush_key)
        stable = _pick(buckets['稳'], req.stable, req.max_same_province, stable_key)
        safe = _pick(buckets['保'], req.safe, req.max_same_province, safe_key)
        picked = rush + stable + safe
        schemes.append({
            'name': f'方案{si + 1}',
            'items': picked,
            'risk': _risk_review(picked, candidate_rank),
        })

    return {
        'province': req.province,
        'year': req.year,
        'track': req.track,
        'electives': req.electives,
        'source': req.source,
        'basis': basis,
        'reference_years': years,
        'tier_rules': TIER_RATIOS,
        'candidate_pool': {
            'total': len(candidates),
            'by_tier': {k: len(v) for k, v in buckets.items()},
            'excluded': excluded,
        },
        'schemes': schemes,
        'notice': (
            '结果基于历史录取位次的比例比较，不是录取概率。'
            '招生计划、选科要求、专业组设置每年都可能变化，填报前必须核对当年官方招生计划与章程。'
        ),
    }


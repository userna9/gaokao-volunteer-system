"""Conservative, single-year historical rank references for two pilot provinces.

No enrolment probability, current plan, or cross-year group equivalence is inferred.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from src.core.paths import PROJECT_ROOT
import json
import re
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from src.crud.data2 import read_only_connection
from src.utils.text import normalized

PROVINCES = {'湖南': (43, 'hn_toudang'), '广东': (44, 'major_group_toudang_full'), '江苏': (32, 'js_toudang')}
ELECTIVES = {'化学', '生物', '思想政治', '地理'}
TIERS = {'冲': '考生位次 / 历史最低位次大于 1 且不超过 1.20',
         '稳': '考生位次 / 历史最低位次大于 0.90 且不超过 1',
         '保': '考生位次 / 历史最低位次不超过 0.90'}

def current_china_year() -> int:
    return datetime.now(timezone(timedelta(hours=8))).year


class RecommendationRequest(BaseModel):
    province: Literal['湖南', '广东', '江苏']
    year: int = Field(ge=2025, le=2100)
    reference_year: int | None = Field(default=None, ge=2020, le=2100)
    track: Literal['物理', '历史']
    electives: list[Literal['化学', '生物', '思想政治', '地理']] = Field(min_length=2, max_length=2)
    score: int | None = Field(default=None, ge=0, le=900)
    rank: int | None = Field(default=None, ge=1, le=10000000)

    @model_validator(mode='after')
    def check_input(self):
        if self.year > current_china_year():
            raise ValueError('成绩年份不能晚于当前年份，请填写已经取得的成绩。')
        if self.reference_year is not None and (self.reference_year >= self.year or self.year - self.reference_year > 2):
            raise ValueError('历史投档年份须早于成绩年份且相差不超过两年。')
        if len(set(self.electives)) != 2:
            raise ValueError('请选择两门不同的再选科目。')
        if self.score is None and self.rank is None:
            raise ValueError('请输入分数或位次。')
        return self

def subject_matches(requirement: str, track: str, selected: set[str]) -> bool | None:
    """Only recognize explicit formats; return None for unknown requirements."""
    value = normalized(requirement)
    match = re.fullmatch(r'首选(物理|历史),再选(.+)', value)
    if not match: return None
    if match.group(1) != track: return False
    need = match.group(2)
    if need == '不限': return True
    if need in ELECTIVES: return need in selected
    both = re.fullmatch(r'(化学|生物|思想政治|地理)[、,](化学|生物|思想政治|地理)\(2科必选\)', need)
    if both and both.group(1) != both.group(2): return {both.group(1), both.group(2)} <= selected
    return None

def rank_basis(cur, req: RecommendationRequest) -> dict:
    """Use the exact year/track score band, or a clearly unverified manual rank."""
    warnings = []
    low = high = None
    if req.score is not None:
        cur.execute('SELECT score,seg,cum FROM score_rank WHERE province=%s AND year=%s AND track=%s AND score=%s',
                    (req.province, req.year, req.track, req.score))
        rows = cur.fetchall()
        if len(rows) > 1: raise HTTPException(409, '该分数存在多条分数段记录，请核验后重试。')
        if rows:
            cur.execute('SELECT MAX(score) AS max_score FROM score_rank WHERE province=%s AND year=%s AND track=%s',
                        (req.province, req.year, req.track))
            highest = cur.fetchone()['max_score']
            row = rows[0]; seg, cum = row['seg'], row['cum']
            if req.score == highest:
                warnings.append('最高分档可能包含多个分数，无法据此计算单分数位次。')
            elif seg is not None and cum is not None and 0 < seg <= cum:
                low, high = int(cum-seg+1), int(cum)
            else: warnings.append('该分数档人数或累计人数不完整，不能推算位次。')
        else: warnings.append('未找到同省、同年、同科类的该分数记录，无法校验分数与位次。')
    if low is not None and req.rank is not None and not low <= req.rank <= high:
        raise HTTPException(422, f'分数与位次不一致：该分数对应同分区间为 {low}—{high} 名，请核对年份、科类或成绩。')
    if req.rank is not None:
        if req.score is None: warnings.append('使用手填位次，请核对其是否为同省、同年、同科类的官方位次。')
        elif low is None: warnings.append('使用手填位次；分数与位次的对应关系尚未核验。')
        return {'rank':req.rank, 'method':'manual', 'band_low':low, 'band_high':high, 'warnings':warnings}
    if low is None:
        raise HTTPException(422, '无法从同省、同年、同科类的一分一段表确定该分数位次，请填写官方位次。')
    warnings.append('仅输入分数，按同分区间末位进行保守比较；实际位次以官方公布为准。')
    return {'rank':high, 'method':'same_score_band_end', 'band_low':low, 'band_high':high, 'warnings':warnings}

def tier_for(candidate_rank: int, cutoff: int) -> str | None:
    if candidate_rank > cutoff * 1.20: return None
    if candidate_rank > cutoff: return '冲'
    if candidate_rank > cutoff * .90: return '稳'
    return '保'

@lru_cache(maxsize=1)
def jiangsu_2025_bands():
    """Scores from the published first-stage score distribution; top band is combined."""
    path = PROJECT_ROOT / 'data_external' / 'jiangsu_score_2025.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    bands = {}
    for track, key in (('物理', 'physics'), ('历史', 'history')):
        rows = data[key]
        if not rows or any(len(row) != 3 or min(row) <= 0 for row in rows):
            raise ValueError('江苏一分一段数据不完整')
        if any(rows[i-1][0] - rows[i][0] != 1 or rows[i-1][2] + rows[i][1] != rows[i][2] for i in range(1,len(rows))):
            raise ValueError('江苏一分一段数据校验失败')
        bands[track] = {score: (cum-seg+1, cum) for score, seg, cum in rows[1:]}
    return bands


def jiangsu_subject(req: str, track: str, selected: set[str]) -> bool | None:
    value = normalized(req)
    if '和' in value:
        value = value.replace('和', '、') + '(2科必选)'
    return subject_matches(f'首选{track},再选{value}', track, selected)


def historical_references(req: RecommendationRequest, cur) -> dict:
    basis = rank_basis(cur, req)
    province_id, table = PROVINCES[req.province]
    batch_filter = " AND batch='本科批(普通)'" if req.province == '湖南' else ''
    specific_filter = ' AND year=%s' if req.reference_year is not None else ''
    ref_params = (req.year, req.track, req.reference_year) if req.reference_year is not None else (req.year, req.track)
    cur.execute(f'SELECT MAX(year) AS year FROM `{table}` WHERE year<%s AND track=%s'+batch_filter+specific_filter, ref_params)
    ref_year = cur.fetchone()['year']
    if not ref_year: raise HTTPException(422, '该省和科类在成绩年份之前没有可用的试点历史投档记录。')
    if req.year - ref_year > 2: raise HTTPException(422, f'最近历史投档记录为 {ref_year} 年，与成绩年份相差过大，暂不生成参考。')
    if req.province == '江苏' and ref_year != 2025:
        raise HTTPException(422, '江苏当前仅支持2025年可核对的历史位次参考。')
    if req.province == '湖南':
        cur.execute("SELECT school_name,group_code,group_name,min_score,min_rank,remark FROM hn_toudang "
                    "WHERE year=%s AND track=%s AND batch='本科批(普通)'", (ref_year, req.track))
    elif req.province == '江苏':
        cur.execute('SELECT school_name,school_code,group_code,group_code AS group_name,subject_req,min_score,min_rank,remark FROM js_toudang WHERE year=%s AND track=%s', (ref_year, req.track))
    else:
        cur.execute('SELECT school_name,group_code,group_code AS group_name,min_score,min_rank,NULL AS remark '
                    'FROM major_group_toudang_full WHERE year=%s AND track=%s', (ref_year, req.track))
    filings = cur.fetchall()
    hunan_bands = {}
    if req.province == '湖南':
        cur.execute('SELECT score,seg,cum FROM score_rank WHERE province=%s AND year=%s AND track=%s',
                    (req.province, ref_year, req.track))
        band_rows = cur.fetchall()
        counts = Counter(r['score'] for r in band_rows)
        highest = max((r['score'] for r in band_rows if r['score'] is not None), default=None)
        hunan_bands = {r['score']: (int(r['cum']-r['seg']+1), int(r['cum'])) for r in band_rows
                       if r['score'] is not None and r['score'] != highest and counts[r['score']] == 1
                       and r['seg'] is not None and r['cum'] is not None and 0 < r['seg'] <= r['cum']}
    cur.execute("SELECT g.school_id,g.school_name,g.group_name,g.elective_info,s.name AS canonical_name,"
                "s.province AS school_province,s.city AS school_city FROM special_group g JOIN school s ON s.id=g.school_id "
                "WHERE g.province_id=%s AND g.year=%s AND g.batch='14' AND s.school_type IN ('本科','普通本科')",
                (province_id, ref_year))
    groups = cur.fetchall()
    index = defaultdict(list)
    for group in groups:
        m = re.fullmatch(r'\((\d{2})\)' if req.province == '江苏' else r'\((\d{3})\)', normalized(group['group_name']))
        if not m or normalized(group['school_name']) != normalized(group['canonical_name']): continue
        result = subject_matches(group['elective_info'] or '', req.track, set(req.electives))
        if result is not True: continue
        index[(normalized(group['school_name']), m.group(1))].append(group)
    by_key = defaultdict(list)
    excluded = Counter()
    for row in filings:
        name, code = normalized(row['school_name']), normalized(row['group_code'])
        if req.province == '江苏' and re.fullmatch(r'\d{1,2}', code): code = code.zfill(2)
        if not name or not re.fullmatch(r'\d{2}' if req.province == '江苏' else r'\d{3}', code) or (req.province != '江苏' and not re.fullmatch(r'[^()]+', name)):
            excluded['名称或组号需核验'] += 1; continue
        if req.province == '湖南' and (not code.startswith('1') or normalized(row['group_name']) != f'第{code}组' or normalized(row['remark'])):
            excluded['专项或备注待核验'] += 1; continue
        if req.province == '湖南':
            band = hunan_bands.get(row['min_score'])
            if not band or row['min_rank'] != band[1]:
                excluded['历史位次与分数段不符或缺失'] += 1; continue
            row['min_rank'] = band[0]
        if req.province == '江苏':
            # Codes beginning 0 and rows with remarks can carry additional eligibility conditions.
            if not re.fullmatch(r'[1-9]\d{3}', normalized(row['school_code'])) or normalized(row['remark']):
                excluded['特殊类型或备注待核验'] += 1; continue
            eligible = jiangsu_subject(row['subject_req'] or '', req.track, set(req.electives))
            if eligible is not True:
                excluded['选科不匹配或要求未知'] += 1; continue
            band = jiangsu_2025_bands().get(req.track, {}).get(row['min_score']) if ref_year == 2025 else None
            if not band:
                excluded['无可核验的历史分数段'] += 1; continue
            row['min_rank'] = band[0]
        if not row['min_rank'] or row['min_rank'] <= 0:
            excluded['无历史位次'] += 1; continue
        by_key[(name,code)].append(row)
    candidates = {'冲': [], '稳': [], '保': []}
    for key, records in by_key.items():
        linked=index.get(key, [])
        if len(records)!=1 or len(linked)!=1:
            excluded['选科不匹配或关联不唯一'] += len(records); continue
        row,group=records[0],linked[0]
        if req.province == '江苏':
            pairs = [set(pair) for pair in combinations(sorted(ELECTIVES), 2)]
            agreement = [(jiangsu_subject(row['subject_req'], req.track, pair),
                          subject_matches(group['elective_info'], req.track, pair)) for pair in pairs]
            if any(a is None or b is None or a != b for a, b in agreement):
                excluded['投档与专业组选科不一致'] += 1; continue
        tier=tier_for(basis['rank'], row['min_rank'])
        if not tier: excluded['超出冲刺范围'] += 1; continue
        candidates[tier].append({'school_id':group['school_id'], 'school_name':group['canonical_name'],
          'school_province':group['school_province'], 'school_city':group['school_city'],
          'historical_group':group['group_name'], 'historical_subjects':group['elective_info'],
          'reference_year':ref_year, 'reference_score':row['min_score'], 'reference_rank':row['min_rank'],
          'rank_difference':basis['rank']-row['min_rank'], 'tier':tier,
          'rank_origin': ('根据2025年同分段首位保守换算，非精确投档位次' if req.province=='江苏' else '根据历史同分段首位保守换算，非精确投档位次' if req.province=='湖南' else '导入的历史投档最低排位，须核对原表')})
    for tier, rows in candidates.items():
        rows.sort(key=lambda x: abs(x['rank_difference']))
    source_url = ''
    if req.province == '江苏' and ref_year == 2025:
        source_url = ('https://www.jseea.cn/webfile/upload/2025/07-18/09-33-5302461102655621.pdf' if req.track == '物理' else 'https://www.jseea.cn/webfile/upload/2025/07-18/09-33-380724-1917118608.pdf')
    if req.province == '湖南' and ref_year == 2025:
        source_url = 'https://jyt.hunan.gov.cn/jyt/sjyt/xxgk/2017zwgk/gxxx/202507/t20250720_33781604.html'
    if req.province == '广东':
        from src.routers.resource_library import catalog
        for doc in catalog():
            if (doc['province']=='广东' and doc['year']==ref_year and doc['track']==req.track and
                doc['kind']=='投档情况' and not doc['special'] and '普通类' in doc['title']):
                source_url = '/api/library/documents/'+doc['id']+'/file'
                break
    return {'province':req.province, 'year':req.year, 'track':req.track, 'electives':req.electives,
      'basis':basis, 'reference_year':ref_year, 'items':candidates,
      'totals':{k:len(v) for k,v in candidates.items()}, 'excluded':dict(excluded), 'rules':TIERS, 'source_url':source_url,
      'notice':'仅比较所选单个历史年份的投档位次，不是录取概率或当年招生计划；专业组、选科和其他限制每年可能变化。'}

def options():
    """Only offer candidate years with prior filings and matching group data."""
    current_year = current_china_year()
    supported = []
    with read_only_connection() as cur:
        cur.execute("SELECT province,year,track FROM score_rank WHERE province IN ('湖南','广东','江苏') AND track IN ('物理','历史') GROUP BY province,year,track")
        score_scopes = {(r['province'], r['year'], r['track']) for r in cur.fetchall()}
        cur.execute("SELECT province_id,year FROM special_group WHERE province_id IN (32,43,44) AND batch='14' GROUP BY province_id,year")
        group_scopes = {(r['province_id'], r['year']) for r in cur.fetchall()}
        for province, (province_id, table) in PROVINCES.items():
            batch = " AND batch='本科批(普通)'" if province == '湖南' else ''
            cur.execute(f"SELECT year,track FROM `{table}` WHERE track IN ('物理','历史')" + batch + " GROUP BY year,track", ())
            filings = cur.fetchall()
            for track in ('物理', '历史'):
                years = sorted((r['year'] for r in filings if r['track'] == track and r['year'] is not None), reverse=True)
                for year in range(2025, current_year + 1):
                    available = [y for y in years if y < year and year - y <= 2 and (province_id, y) in group_scopes and (province != '江苏' or y == 2025)]
                    if available:
                        supported.append({'province': province, 'track': track, 'year': year,
                                          'reference_year': available[0], 'reference_years': available,
                                          'score_rank_available': (province, year, track) in score_scopes})
    return {'provinces': list(PROVINCES), 'tracks': ['物理','历史'], 'electives': sorted(ELECTIVES),
            'min_year': 2025, 'max_year': current_year, 'scopes': supported}


def recommend(req: RecommendationRequest):
    with read_only_connection() as cur: return historical_references(req, cur)

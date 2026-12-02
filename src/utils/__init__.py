"""通用工具：正态分布 CDF、选科匹配、量化工具等。"""
from __future__ import annotations

import math
import re
from typing import Iterable


def normal_cdf(x: float) -> float:
    """标准正态分布累积分布函数 Φ(x)。"""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _ln(x: float) -> float:
    return math.log(max(x, 1.0))


def quantile(values: list[float], p: float) -> float:
    """线性插值分位数。"""
    if not values:
        raise ValueError("空序列无法计算分位数")
    s = sorted(values)
    n = len(s)
    pos = p * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return s[lo]
    frac = pos - lo
    return s[lo] * (1 - frac) + s[hi] * frac


# 标准科目
SUBJECTS = {'物理', '化学', '生物', '政治', '历史', '地理'}
_ALIAS = {'物': '物理', '化': '化学', '生': '生物', '史': '历史',
          '政': '政治', '思': '政治', '思想政治': '政治', '地': '地理'}
_JOINED = '物化生史政地技'


def _norm_subject(s: str) -> str:
    s = (s or '').strip().replace(' ', '')
    if not s:
        return ''
    return s if s in SUBJECTS else _ALIAS.get(s, s)


def _normalize_req(req: str) -> str:
    if not req:
        return ''
    r = str(req).strip()
    r = (r.replace('，', ',').replace('、', ',').replace('：', ':')
          .replace('（', '(').replace('）', ')'))
    return r.replace(' ', '')


def _parse_subject_list(seg: str):
    seg = (seg or '').strip()
    note_m = re.search(r'\(([^)]*)\)', seg)
    note = note_m.group(1) if note_m else ''
    core = re.sub(r'\([^)]*\)', '', seg).strip()
    if '/' in core:
        parts = [_norm_subject(p) for p in core.split('/') if p.strip()]
        rel = 'any'
    elif ',' in core:
        parts = [_norm_subject(p) for p in core.split(',') if p.strip()]
        rel = 'all'
    else:
        parts = [_norm_subject(core)] if core else []
        rel = 'all'
    if '选1' in note:
        rel = 'any'
    elif '必选' in note:
        rel = 'all'
    return parts, rel


def subject_match_detail(requirement: str, subjects: Iterable[str]):
    """判断选科是否满足要求，返回 (是否匹配, 解析说明)。

    覆盖 gaokao_data2 全量取值（118 种 elective_info + 173 种 subject_req）。
    """
    r = _normalize_req(requirement)
    chosen = {_norm_subject(x) for x in subjects}

    # 1. 完全等于"不限"（注意：不能用 `'不限' in r`，会误匹配 `首选物理,再选不限`）
    if r in ('', '不限', '不限选考科目', '无'):
        return True, '不限'

    # 1.5 "物理或历史"（或连接的多个分支，任一满足即可）
    if '或' in r:
        branches = [b.strip() for b in r.split('或') if b.strip()]
        for br in branches:
            ok, _ = subject_match_detail(br, subjects)
            if ok:
                return True, f'{br}（或分支满足）'
        return False, f'{"或".join(branches)} 均不满足'

    # 2. 3+1+2：首选X，再选Y
    m = re.match(r'^首选(物理|历史|不限),再选(.+)$', r)
    if m:
        first, second = m.group(1), m.group(2)
        if first != '不限' and first not in chosen:
            return False, f'首选需{first}'
        if second in ('不限', '再选不限'):
            return True, f'首选{first}+再选不限'
        parts, rel = _parse_subject_list(second)
        parts = [p for p in parts if p in SUBJECTS]
        if not parts:
            return True, f'首选{first}+再选不限'
        if rel == 'any':
            return any(p in chosen for p in parts), f'首选{first}+{"/".join(parts)}选一'
        return all(p in chosen for p in parts), f'首选{first}+{"+".join(parts)}必选'

    # 3. 单科必选：X必选
    m = re.match(r'^(.+?)必选$', r)
    if m:
        sub = _norm_subject(m.group(1))
        if sub in SUBJECTS:
            return sub in chosen, f'{sub}必选'
        if len(m.group(1)) >= 2 and all(c in _JOINED for c in m.group(1)):
            subs = [s for s in (_norm_subject(c) for c in m.group(1)) if s in SUBJECTS]
            if subs:
                return all(s in chosen for s in subs), f'{"+".join(subs)}必选'

    # 4. 含"必选"的列表：X、Y(2科必选)
    if '必选' in r:
        parts, _ = _parse_subject_list(r)
        parts = [p for p in parts if p in SUBJECTS]
        if parts:
            return all(p in chosen for p in parts), f'{"+".join(parts)}必选'

    # 4.5 旧格式：物理+化学（用 + 连接，模拟数据和早期清洗数据用这种写法）
    if '+' in r:
        parts = [_norm_subject(p) for p in r.split('+') if p.strip()]
        parts = [p for p in parts if p in SUBJECTS]
        if parts:
            return all(p in chosen for p in parts), f'{"+".join(parts)}必选'

    # 5. 老格式：X/Y(2选1)、物/化/生(3选1)
    if '选1' in r or '/' in r:
        parts, _ = _parse_subject_list(r)
        parts = [p for p in parts if p in SUBJECTS]
        if parts:
            return any(p in chosen for p in parts), f'{"/".join(parts)}选一'

    # 6. 连写：物化生(3科必选)
    m = re.match(r'^([' + _JOINED + r']{2,})(?:\([^)]*\))?$', r)
    if m:
        subs = [s for s in (_norm_subject(c) for c in m.group(1)) if s in SUBJECTS]
        if subs:
            return all(s in chosen for s in subs), f'{"+".join(subs)}必选'

    # 7. 单字或纯科目名
    sub = _norm_subject(r)
    if sub in SUBJECTS:
        return sub in chosen, f'{sub}必选'

    # 8. 兜底：含"不限"的其他表述（如"不限科目专业组"）
    if '不限' in r:
        return True, '不限'

    return False, f'无法解析「{requirement}」'


def subject_matches(requirement: str, subjects: Iterable[str]) -> bool:
    """判断考生选科是否满足专业组选科要求。

    v2（2026-11-05）重写：原版只认 `物理+化学`，而真实数据是
    `首选物理，再选不限` / `物/化/生(3选1)` / `化`（单字）等，
    导致 3+1+2 省份的专业组几乎全部被误判为"选科不匹配"。
    """
    ok, _ = subject_match_detail(requirement, subjects)
    return ok


def physical_matches(requirement: str, candidate_restriction: str) -> bool:
    """体检要求匹配：专业组限报某类体检问题，考生恰有该问题时过滤。"""
    req = (requirement or "").strip()
    if req in ("", "不限", "无"):
        return True
    cand = (candidate_restriction or "").strip()
    if cand in ("", "无"):
        return True
    # 专业组限报项（如“色盲”“色弱”）与考生受限项做包含判断
    return req not in cand and cand not in req

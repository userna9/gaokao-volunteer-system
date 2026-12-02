"""Resolve score/rank inputs against exactly scoped official score segments."""
from datetime import date
from pathlib import Path
import sqlite3

from fastapi import HTTPException


def official_rank(root: Path, province: str, year: int, category: str, score: float):
    path = root / 'data_external/platform.db'
    if not path.is_file():
        return None
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute('''SELECT r.*,s.source_url FROM official_score_segments r
            JOIN source_documents s USING(document_id)
            WHERE province=? AND year=? AND category=? AND score_low<=? AND score_high>=?''',
            (province, year, category, score, score)).fetchall()
    ranges = {(r['cumulative_count'] - r['segment_count'] + 1, r['cumulative_count'])
              for r in rows if r['segment_count'] and r['cumulative_count']}
    if len(ranges) != 1:
        return None
    lo, hi = ranges.pop()
    return {'low': lo, 'high': hi, 'source_url': rows[0]['source_url'],
            'year': year, 'category': category, 'score_basis': rows[0]['score_basis']}


def resolve_input(req, info, root: Path):
    year = req.exam_year or date.today().year
    if info['province'] in {'北京', '天津', '上海', '浙江', '山东', '海南', '示例省'}:
        category = '综合'
    else:
        first = [s for s in ['物理', '历史'] if s in req.subjects]
        if len(first) != 1:
            raise HTTPException(422, '该省请在物理和历史中选择一个首选科目，再选择两门其他科目')
        category = first[0] + '类'
    rank, score = req.rank, req.score
    if not rank and score <= 0:
        raise HTTPException(422, '请填写高考档分或真实省内同科类位次，不使用默认位次代替')
    evidence = official_rank(root, info['province'], year, category, score) if score > 0 else None
    warnings = []
    if evidence and rank and not evidence['low'] <= rank <= evidence['high']:
        raise HTTPException(422, f"{info['province']}{year}年{category}{score:g}分的官方同分位次区间为{evidence['low']}—{evidence['high']}，与填写的{rank}名不符。只知道分数时请清空位次。")
    if req.input_basis == 'auto':
        if score > 0 and rank and not evidence:
            raise HTTPException(422, '尚未接入该省、年份及科类的官方分数段，无法核对分数与位次；请清空不确定的一项，或明确选择匹配依据')
        if info['metric'] == 'rank':
            if not rank:
                if not evidence:
                    raise HTTPException(422, f"未接入{info['province']}{year}年{category}该分数的官方分数段，不能编造位次。可提供真实位次，或选择按分数作历史参照。")
                rank = evidence['high']  # Last rank in the tie is the conservative matching value.
            metric = 'rank'
        else:
            metric = 'score'
            if score <= 0:
                raise HTTPException(422, '该历史库缺少有效投档位次，请填写分数或更换有位次的数据源')
            if evidence and not rank:
                rank = evidence['high']
    elif req.input_basis == 'rank':
        if info['metric'] != 'rank':
            raise HTTPException(422, '该历史库缺少有效投档位次，不能按位次匹配')
        rank = rank or (evidence['high'] if evidence else None)
        if not rank:
            raise HTTPException(422, '请提供真实位次，或填写已接入官方分数段的年份和分数')
        metric = 'rank'
    else:
        if score <= 0:
            raise HTTPException(422, '按分数参照时必须填写高考档分')
        metric = 'score'
    if metric == 'score':
        warnings.append('当前按历年原始分数作参照，未作跨年等位换算；试卷难度变化会影响可比性。')
    elif evidence and not req.rank:
        warnings.append(f"官方同分位次{evidence['low']}—{evidence['high']}，本次按较保守的{rank}名匹配。")
    if rank and not evidence and score > 0:
        warnings.append('缺少该范围官方分数段，分数与位次尚未核验。')
    return metric, float(rank if metric == 'rank' else score), {
        'basis': metric, 'year': year, 'category': category,
        'rank': rank, 'rank_origin': 'official_score_segment' if evidence and not req.rank else 'provided' if req.rank else 'unavailable',
        'official_rank': evidence, 'warnings': warnings,
    }

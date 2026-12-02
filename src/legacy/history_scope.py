"""Reconstruct comparable histories from cached source rows, without altering source databases.

Legacy group IDs omitted category and changed requirements between years. Never use
those collapsed histories for modelling when original scope evidence is available.
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import pandas as pd

from .data_loader import Dataset
from .gaokao_cn import PROVINCE_CODE, parse_subject
from .secnotes import PROVINCE_TO_SLUG, _group_code, parse_subject as sec_subject


def _items(path):
    obj = json.loads(path.read_text(encoding='utf-8'))
    data = obj.get('data', {})
    return data.get('item', []) if isinstance(data, dict) else []


def scoped_history(dataset: Dataset, root: Path, source: str, province: str) -> Dataset:
    years = set(int(y) for y in dataset.admissions.year)
    originals = {g.group_id: g for g in dataset.groups.itertuples()}
    records = defaultdict(dict)
    groups, conflicts, counts = {}, set(), Counter()
    paths = []
    if source == 'gaokao_cn':
        base = root / 'data/gaokao_cn/_raw' / province
        for year in sorted(years):
            paths.extend((base / f'scores_{PROVINCE_CODE[province]}_{year}').glob('page_*.json'))
    else:
        slug = PROVINCE_TO_SLUG.get(province)
        base = root / 'data/secnotes/_raw'
        paths = list(base.glob(f'data_by_province_{slug}_*_benke.json')) if slug else []
    if not paths:
        raise ValueError('缺少原始科类及招生条件凭据，暂不能使用该历史库生成方案')

    for path in sorted(paths):
        if source == 'gaokao_cn':
            rows, header = _items(path), {}
        else:
            header = json.loads(path.read_text(encoding='utf-8'))
            rows = header.get('records', [])
        for row in rows:
            year = int(row.get('year') or header.get('year') or 0)
            if year not in years:
                continue
            counts['source_rows'] += 1
            if source == 'gaokao_cn':
                code = str(row.get('school_id', ''))
                group = str(row.get('sg_name') or '普通').translate(str.maketrans('（）', '()')).replace(' ', '')
                original_id = f"S{code}-{row.get('local_batch_name')}-{group}"
                category = str(row.get('local_type_name') or '').strip()
                note = str(row.get('zslx_name') or '').strip()
                if note != '普通类':
                    counts['nonordinary_rows'] += 1
                    continue
                requirement = parse_subject(str(row.get('sg_info') or ''))
                if not str(row.get('sg_info') or '').strip():
                    counts['unknown_requirements'] += 1
                    continue
                score, rank = row.get('min'), row.get('min_section')
                plan = row.get('num')
            else:
                code = str(row.get('school_code') or '').strip()
                group = str(row.get('major_group') or '普通').strip()
                cid = 'C' + hashlib.md5(str(row.get('school_name') or '').encode()).hexdigest()[:8]
                original_id = f"{PROVINCE_TO_SLUG[province]}-{code or cid}-{_group_code(group)}"
                category = str(header.get('category') or '').strip()
                note = str(row.get('note') or '').strip()
                # Unknown restrictions cannot be assumed satisfied. Dedicated
                # special-program workflows must verify these conditions first.
                if note:
                    counts['conditional_rows'] += 1
                    continue
                requirement = sec_subject(group, category)
                score, rank, plan = row.get('min_score'), row.get('min_rank'), 0
            if original_id not in originals or not category:
                continue
            if category in ('物理类', '历史类', '理科', '文科'):
                first = {'物理类': '物理', '历史类': '历史', '理科': '物理', '文科': '历史'}[category]
                if first not in requirement:
                    requirement = first if requirement == '不限' else first + '+' + requirement
            try:
                score = float(score) if score not in (None, '', '-', '--') else 0.0
                rank = int(float(rank)) if rank not in (None, '', '-', '--') else 0
                plan = int(float(plan)) if plan not in (None, '', '-', '--') else 0
            except (ValueError, TypeError):
                counts['invalid_rows'] += 1
                continue
            if not (score > 0 or rank > 0):
                continue
            signature = json.dumps([category, requirement, note], ensure_ascii=False)
            gid = original_id + '~' + hashlib.sha256(signature.encode()).hexdigest()[:12]
            old = originals[original_id]
            groups[gid] = {
                'group_id': gid, 'college_id': old.college_id,
                'group_name': old.group_name, 'batch': old.batch,
                'subject_req': requirement, 'physical_req': old.physical_req,
                'single_subject_req': old.single_subject_req,
                'category': category,
                'note': '仅核对首选科目，组内再选要求仍须核对' if source == 'secnotes' and requirement in ('物理', '历史') else '',
            }
            key = gid, year
            value = (score, rank, plan)
            records[key][value] = {'group_id': gid, 'year': year, 'min_score': score,
                                   'min_rank': rank, 'plan_count': plan}
            if len(records[key]) > 1:
                conflicts.add(key)
    admissions = [next(iter(values.values())) for key, values in records.items() if key not in conflicts]
    used = {a['group_id'] for a in admissions}
    if not admissions:
        raise ValueError('该历史库没有可核验科类及普通招生条件的记录')
    result = Dataset(frames={'colleges': dataset.colleges, 'major_groups': pd.DataFrame([groups[g] for g in sorted(used)]),
                             'admissions': pd.DataFrame(admissions), 'score_rank': dataset.score_rank})
    result.history_audit = dict(counts, conflicting_group_years=len(conflicts), comparable_groups=len(used), comparable_records=len(admissions))
    return result

"""Bounded public-data tools for the volunteer advisor."""
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from data_platform.audit import PROVINCES
from src.crud import data2_queries as data
from src.crud import fujian_admissions as fujian
from src.crud.admissions_sources import control_references, rank_references, rank_top_is_exact
from src.crud.data2 import read_only_connection
from src.routers.resource_library import TABLES, filings
from src.routers.school_portal import public_portal
from src.services.agent_web import public_url
from src.services.recommendations import subject_matches
from src.utils.text import normalized


class ToolInput(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)


Year = Annotated[int, Field(ge=2000, le=2100)]
SchoolId = Annotated[int, Field(ge=1, le=1000000)]
LookupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2,
                                             max_length=60, pattern=r'^[^%_\\]+$')]
Track = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Elective = Literal['化学', '生物', '思想政治', '地理']
Dataset = Literal['score_rank', 'filings', 'control_lines', 'groups', 'admissions']


class ProvinceScope(ToolInput):
    province: str = Field(max_length=30, description='生源省份简称，例如广东、内蒙古')

    @model_validator(mode='after')
    def valid_province(self):
        if self.province not in PROVINCES:
            raise ValueError('请输入有效的生源省份简称')
        return self


class Coverage(ProvinceScope):
    dataset: Dataset = Field(description='要检查的数据集')
    year: Year | None = None


class YearsAndTrack(ProvinceScope):
    years: list[Year] = Field(min_length=1, max_length=3, description='用户明确给出的年份')
    track: Track


class Filings(YearsAndTrack):
    school: LookupName


class FujianPlan(ToolInput):
    year: Literal[2026]
    school: str = Field(default='', max_length=60)
    major: str = Field(default='', max_length=60)
    school_code: str = Field(default='', pattern=r'^(|\d{4})$')
    group_code: str = Field(default='', pattern=r'^(|\d{3})$')
    track: Literal['', '物理', '历史'] = ''
    electives: list[Elective] | None = Field(default=None, min_length=2, max_length=2)

    @model_validator(mode='after')
    def limits(self):
        if not (self.school.strip() or self.major.strip() or self.school_code):
            raise ValueError('请指定院校、专业或院校代号')
        if self.electives and (not self.track or len(set(self.electives)) != 2):
            raise ValueError('核对选科需要首选科目和两门不同的再选科目')
        return self


class FujianProfessional(ToolInput):
    years: list[Literal[2024, 2025, 2026]] = Field(min_length=1, max_length=3)
    school: LookupName
    track: Literal['', '物理', '历史'] = ''
    major: str = Field(default='', max_length=60)


class RankBands(YearsAndTrack):
    rank: int = Field(ge=1, le=10000000, description='考生明确提供的位次')


class Groups(ProvinceScope):
    year: Year
    school: LookupName
    group_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None
    track: Literal['物理', '历史'] | None = None
    electives: list[Elective] | None = Field(default=None, min_length=2, max_length=2)

    @model_validator(mode='after')
    def validate_electives(self):
        if (self.track is None) != (self.electives is None):
            raise ValueError('核对选科需提供首选科目和两门不同的再选科目，仅查原始要求时两者均省略')
        if self.electives is not None and len(set(self.electives)) != 2:
            raise ValueError('两门再选科目必须不同')
        return self


class SchoolComparison(ToolInput):
    school_ids: list[SchoolId] = Field(min_length=2, max_length=4, description='find_schools 查到的院校编号')
    major: LookupName | None = None

    @model_validator(mode='after')
    def distinct_schools(self):
        if len(set(self.school_ids)) != len(self.school_ids):
            raise ValueError('院校编号不可重复')
        return self


class SchoolGuidance(ToolInput):
    school_id: SchoolId
    year: Year | None = Field(default=None, description='要核对章程的年份。不指定则返回最近收录的政策材料及其实际年份')
    topic: Literal['charter', 'transfer', 'news', 'guide'] | None = None


def source(title, page, note, **params):
    url = '#' + page + ('?' + urlencode(params) if params else '')
    return {'title': title, 'url': url, 'note': note}


def province_code(cur, province):
    cur.execute('SELECT province_id FROM dict_province WHERE province_name=%s LIMIT 1', (province,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, '未找到对应的生源省份编码。')
    return str(row['province_id'])


def dataset_coverage(args):
    if args.province == '福建' and fujian.available():
        entries = {
            'score_rank': fujian.rank_options,
            'filings': fujian.filing_options,
            'groups': lambda: fujian.query('SELECT 2026 AS year,track,COUNT(*) AS row_count FROM plan_group GROUP BY track'),
            'admissions': lambda: fujian.query('SELECT year,track,COUNT(*) AS row_count FROM professional GROUP BY year,track'),
        }
        if args.dataset in entries:
            items = entries[args.dataset]()
            items = [row for row in items if args.year is None or row['year'] == args.year]
            note = '福建省考试院及高校原始发布数据的本站收录范围。分专业录取为高校逐校统计，覆盖不完整。'
            return {'items': items, 'province': args.province, 'dataset': args.dataset, 'note': note}, None
    tables = {'score_rank': 'score_rank', 'control_lines': 'control_line',
              'groups': 'special_group', 'admissions': 'admission'}
    labels = {'score_rank': ('一分一段', 'score-rank'), 'control_lines': ('批次控制线', 'library'),
              'groups': ('院校专业组', 'groups'), 'admissions': ('专业录取', 'admissions'),
              'filings': ('投档记录', 'library')}
    label, page = labels[args.dataset]
    note = '仅反映本站已导入的年份与记录数。未查到不代表官方没有公布，有记录也不代表覆盖完整。'
    if args.dataset == 'filings' and args.province not in TABLES:
        result = {'items': [], 'province': args.province, 'dataset': args.dataset,
                  'note': '该省尚未接入站内结构化投档查询，可另查资料库原件。'}
        return result, source('站内投档记录覆盖', page, result['note'])
    with read_only_connection() as cur:
        if args.dataset == 'groups':
            column, value = 'province_id', province_code(cur, args.province)
        else:
            column, value = 'province', args.province
        table = TABLES[args.province][0] if args.dataset == 'filings' else tables[args.dataset]
        where, params = f'{column}=%s', [value]
        if args.year is not None:
            where += ' AND year=%s'
            params.append(args.year)
        has_track = args.dataset in ('control_lines', 'score_rank', 'filings')
        columns = 'year,track' if has_track else 'year'
        cur.execute(f'SELECT {columns},COUNT(*) AS row_count FROM `{table}` WHERE {where} '
                    f'GROUP BY {columns} ORDER BY year DESC' + (',track' if has_track else '') + ' LIMIT 25', params)
        rows = cur.fetchall()
    return {'items': rows[:24], 'has_more': len(rows) > 24, 'province': args.province,
            'dataset': args.dataset, 'requested_year': args.year, 'note': note}, source(
            f'{args.province}站内{label}覆盖', page, note)


# Normalize only unambiguous aliases. Different data categories remain separate.
TRACK_ALIASES = {
    '物理类': '物理', '首选物理': '物理', '首选物理类': '物理',
    '历史类': '历史', '首选历史': '历史', '首选历史类': '历史', '综合类': '综合',
}


def track_key(track):
    value = normalized(track)
    return TRACK_ALIASES.get(value, fujian.track_name(value))


def match_tracks(tracks, requested):
    if requested in tracks:
        return [requested]
    return [track for track in tracks if track and track_key(track) == track_key(requested)]


def batch_lines(args):
    years = sorted(set(args.years), reverse=True)
    requested = args.track
    note = '批次控制线是省级批次门槛，不能当作院校或专业的录取线。来源与批次定义应核对考试院原文。'
    with read_only_connection() as cur:
        placeholders = ','.join(['%s'] * len(years))
        cur.execute(f'SELECT DISTINCT year,track FROM control_line WHERE province=%s AND year IN ({placeholders})',
                    [args.province, *years])
        scopes = cur.fetchall()
        items, gaps = [], []
        for year in years:
            candidates = [row['track'] for row in scopes if row['year'] == year]
            tracks = match_tracks(candidates, requested)
            if len(tracks) != 1:
                gaps.append({'year': year, 'available_tracks': candidates[:12],
                             'reason': '科类名称不唯一' if tracks else '未查到该科类'})
                continue
            cur.execute('SELECT province,year,track,batch,score FROM control_line '
                        'WHERE province=%s AND year=%s AND track=%s ORDER BY batch,score DESC LIMIT 9',
                        (args.province, year, tracks[0]))
            rows = cur.fetchall()
            items.extend(rows[:8])
            if len(rows) > 8:
                gaps.append({'year': year, 'reason': '仅展示前8条批次线'})
    references = {}
    for row in items:
        for ref in control_references(row['province'], row['year'], row['track'], row['batch']):
            references[ref['url']] = ref
    return {'items': items, 'gaps': gaps, 'note': note, 'references': list(references.values())}, source(
        f'{args.province}批次控制线', 'library', note)


def rank_summary(row):
    first, last, count = row.get('rank_low'), row.get('rank_high'), row.get('seg')
    if first is None or last is None or count is None:
        return None
    return f'同分 {count:,} 人。同分首位第 {first:,} 名，同分末位第 {last:,} 名。累计人数 {last:,} 人。'


def rank_bands(args):
    years = sorted(set(args.years), reverse=True)
    if args.province == '福建' and fujian.available() and all(year in (2024, 2025, 2026) for year in years):
        items, gaps, refs = [], [], []
        for year in years:
            scope = fujian.rank_scope(year, args.track)
            row = next((row for row in scope if row['cum'] - row['seg'] < args.rank <= row['cum']), None)
            if row:
                item = data.official_rank_row(row)
                items.append({'year': year, 'track': fujian.track_name(args.track), **item,
                              'rank_summary': rank_summary(item)})
                refs.append(fujian.rank_reference(year, args.track, row))
            else:
                gaps.append({'year': year, 'reason': '考试院原表未公开列出对应分数档'})
                if scope:
                    refs.append(fujian.rank_reference(year, args.track, scope[0]))
        return {'items': items, 'gaps': gaps, 'rank': args.rank, 'province': args.province,
                'references': refs, 'note': fujian.RANK_NOTE}, None
    note = ('用同一数值位次查本站一分一段表中的同分区间。仅供理解历史分数差异。'
            '最高档可能合并，存在多条匹配或数据缺口时不估算分数。')
    with read_only_connection() as cur:
        placeholders = ','.join(['%s'] * len(years))
        cur.execute(f'SELECT year,track,MAX(score) AS top_score FROM score_rank '
                    f'WHERE province=%s AND year IN ({placeholders}) GROUP BY year,track',
                    [args.province, *years])
        scopes = cur.fetchall()
        items, gaps = [], []
        for year in years:
            tops = {row['track']: row['top_score'] for row in scopes if row['year'] == year}
            tracks = match_tracks(tops, args.track)
            if len(tracks) != 1:
                gaps.append({'year': year, 'reason': '科类名称不唯一' if tracks else '未查到该科类'})
                continue
            track = tracks[0]
            cur.execute('SELECT score,seg,cum FROM score_rank WHERE province=%s AND year=%s AND track=%s '
                        'AND score IS NOT NULL AND seg>0 AND seg<=cum AND cum>=%s '
                        'AND (CAST(cum AS SIGNED)-CAST(seg AS SIGNED))<%s LIMIT 2',
                        (args.province, year, track, args.rank, args.rank))
            matches = cur.fetchall()
            if len(matches) != 1:
                gaps.append({'year': year, 'track': track,
                             'reason': '位次区间存在重复记录' if matches else '未查到有效的位次区间'})
                continue
            row = matches[0]
            if row['score'] == tops[track] and not rank_top_is_exact(args.province, year, track):
                gaps.append({'year': year, 'track': track, 'reason': '最高分档可能合并'})
                continue
            cur.execute('SELECT COUNT(*) AS n FROM score_rank '
                        'WHERE province=%s AND year=%s AND track=%s AND score=%s',
                        (args.province, year, track, row['score']))
            if cur.fetchone()['n'] != 1:
                gaps.append({'year': year, 'track': track, 'reason': '该分数存在重复记录'})
                continue
            items.append({'year': year, 'track': track, 'score': row['score'],
                          'rank_low': row['cum'] - row['seg'] + 1, 'rank_high': row['cum']})
    references = [ref for row in items
                  for ref in rank_references(args.province, row['year'], row['track'])]
    return {'items': items, 'gaps': gaps, 'rank': args.rank, 'province': args.province,
            'note': note, 'references': references}, source(
        f'{args.province}一分一段 · 位次 {args.rank}', 'score-rank', note)


def filing_history(args):
    if args.province == '福建' and fujian.available():
        items, scopes, references = [], [], {}
        for year in sorted(set(args.years), reverse=True):
            result = fujian.filings(year, args.track, args.school, 8, 0)
            items.extend(result['items'])
            scopes.append({'year': year, 'matching_rows': result['total'], 'shown_rows': len(result['items']),
                           'coverage': result['coverage']})
            for ref in result['references']:
                references[ref['url']] = ref
        return {'items': items, 'scopes': scopes, 'level': '专业组', 'note': fujian.FILING_NOTE,
                'references': list(references.values())}, None
    if args.province not in TABLES:
        raise HTTPException(404, '该省尚未接入站内结构化投档查询，可另查资料库原件。')
    table, _, _, level, _, _, _, origin_note = TABLES[args.province]
    years = sorted(set(args.years), reverse=True)
    note = f'本站{level}级投档记录。{origin_note} 不得按组号直接认定跨年为同一组，也不等于当年录取结果。'
    with read_only_connection() as cur:
        placeholders = ','.join(['%s'] * len(years))
        cur.execute(f'SELECT DISTINCT year,track FROM `{table}` WHERE province=%s AND year IN ({placeholders})',
                    [args.province, *years])
        options = cur.fetchall()
    items, scopes = [], []
    for year in years:
        candidates = sorted({row['track'] for row in options if row['year'] == year and row['track']})
        tracks = match_tracks(candidates, args.track)
        if len(tracks) != 1:
            scopes.append({'year': year, 'available_tracks': candidates[:12],
                           'reason': '科类名称不唯一' if tracks else '未查到该科类'})
            continue
        try:
            result = filings(args.province, year=year, track=tracks[0], school=args.school, limit=5, offset=0)
        except HTTPException as exc:
            scopes.append({'year': year, 'track': tracks[0], 'reason': str(exc.detail)})
            continue
        items.extend({**row, 'remark': str(row.get('remark') or '')[:150]} for row in result['items'])
        scopes.append({'year': year, 'track': tracks[0], 'matching_rows': result['total'],
                       'shown_rows': len(result['items']), 'sample_only': result['total'] > 5})
    return {'items': items, 'scopes': scopes, 'level': level, 'note': note}, source(
        f'{args.province}投档记录：{args.school}', 'library', note)


def group_requirements(args):
    with read_only_connection() as cur:
        code = province_code(cur, args.province)
    result = data.groups(province_id=code, year=args.year, school=args.school, limit=12, offset=0,
                         group_id=args.group_id or '', track=args.track or '')
    if args.track is not None:
        electives = set(args.electives or [])
        for row in result['items']:
            match = (fujian_subject_match(row['track'], row['elective_info'], args.track, electives)
                     if result.get('official_plan')
                     else subject_matches(row.get('elective_info') or '', args.track, electives))
            row['subject_match'] = '无法核定' if match is None else '匹配' if match else '不匹配'
        result['note'] += '选科匹配仅针对该条历史原文规则，不涵盖体检、单科、专项资格或当前招生计划。'
    result['has_more'] = result['total'] > len(result['items'])
    return result, source(f'{args.province}{args.year}年专业组选科：{args.school}',
                          'groups', result['note'], school=args.school)


def fujian_subject_match(row_track, rule, track, subjects):
    if row_track != track:
        return False
    if rule == '不限选考科目':
        return True
    if rule.startswith('选考'):
        required = set(rule[2:].replace('生物学', '生物').split('且'))
        if required <= {'化学', '生物', '思想政治', '地理'}:
            return required <= subjects
    return None


def fujian_plan(args):
    result = fujian.search_plan(args.school, args.track, args.group_code, args.school_code, args.major)
    for row in result['items']:
        if args.electives:
            match = fujian_subject_match(row['track'], row['elective'], args.track, set(args.electives))
            row['subject_match'] = {True: '匹配', False: '不匹配', None: '无法核定'}[match]
    return result, source('福建2026年专业组与组内招生计划', 'groups', fujian.PLAN_NOTE,
                          school=args.school or args.school_code, province='福建')


def fujian_professional(args):
    items, scopes, refs = [], [], {}
    for year in sorted(set(args.years), reverse=True):
        result = fujian.professional(year, args.school, args.major, args.track, 5, 0, exact_school=True)
        items.extend(result['items'])
        scope = {'year': year, 'matching_rows': result['total'], 'shown_rows': len(result['items'])}
        if not result['total']:
            scope['gap'] = f'本站目前未核验并收录 {year} 年符合查询条件的高校分专业录取记录。'
        scopes.append(scope)
        refs.update((r['url'], r) for r in result['references'])
    return {'items': items, 'scopes': scopes, 'note': fujian.PROFESSIONAL_NOTE,
            'references': list(refs.values())}, None


def compare_schools(args):
    school_ids = args.school_ids
    placeholders = ','.join(['%s'] * len(school_ids))
    with read_only_connection() as cur:
        cur.execute('SELECT id,name,province,city,school_type,school_nature,type_name,is_985,is_211,'
                    'dual_class,ruanke_rank,recommend_master_rate FROM school '
                    f'WHERE id IN ({placeholders})', school_ids)
        by_id = {row['id']: row for row in cur.fetchall()}
        if args.major:
            for school in by_id.values():
                cur.execute('SELECT DISTINCT name,group_name,duration,ruanke_level FROM special WHERE school_id=%s '
                            'AND name LIKE %s ORDER BY name,group_name,duration,ruanke_level LIMIT 5',
                            (school['id'], f'%{args.major}%'))
                majors = cur.fetchall()
                school['major_matches'] = majors[:4]
                school['more_major_matches'] = len(majors) > 4
    items = [by_id[school_id] for school_id in school_ids if school_id in by_id]
    note = '同一数据库口径对照院校主档。排名、保研率及等级为原始字段，年份和口径待核验。专业名称为匹配结果，不能据此确认当年招生。'
    refs = [source(row['name'], 'school-detail', note, id=row['id']) for row in items]
    return {'items': items, 'missing_ids': [id_ for id_ in school_ids if id_ not in by_id],
            'major_query': args.major, 'references': refs, 'note': note}, source(
        '院校对照 · 本站院校库', 'schools', note)


def school_guidance(args):
    school = public_portal(args.school_id)
    portal = school['portal']
    profile = portal['profile']
    name = school['school']['name']
    references = []

    def add_link(title, link, note):
        url = public_url(link)
        if url and not any(ref['url'] == url for ref in references):
            references.append({'title': title, 'url': url, 'note': note, 'kind': 'web'})
        return url

    for field, label in [('admission_site', '招生网'), ('school_site', '学校官网'), ('department_site', '院系设置')]:
        add_link(f'{name} · {label}', profile.get(field), '本站院校资料收录的入口')
    policies = [row['data'] for row in portal['policy']
                if (args.year is None or row['data']['year'] == args.year)
                and (args.topic is None or row['data']['policy_type'] == args.topic)]
    policies.sort(key=lambda row: row['year'], reverse=True)
    items = []
    for row in policies[:3]:
        link = add_link(row['title'], row['source_url'], f"{row['year']}年 · 本站整理的发布来源")
        items.append({'title': row['title'], 'year': row['year'], 'policy_type': row['policy_type'],
                      'scope': row['scope'], 'url': link, 'summary': row['summary'][:500],
                      'sections': [{'title': part['title'], 'text': part['text'][:240]} for part in row['sections'][:3]]})
    note = '本站收录的已发布院校资料。摘要可能不完整，具体条件要核对适用年份的章程原文及省级计划。'
    return {'school_name': name, 'requested_year': args.year, 'items': items, 'references': references,
            'policies_found': len(policies), 'has_more': len(policies) > len(items), 'note': note}, source(
        f'{name} · 院校档案', 'school-detail', note, id=args.school_id)


ADMISSIONS_TOOLS = {
    'lookup_fujian_plan': (FujianPlan, '查询福建生源 2026 年普通类本科批考试院计划。返回院校代号、专业组代码、组内专业代码、计划人数、选科及计划备注，有时附高校章程。使用院校、专业或院校代号缩小范围。未明确科类可留空；填报资格还须核对完整章程。', fujian_plan, '查询福建本科招生计划'),
    'lookup_fujian_professional': (FujianProfessional, '按福建生源、院校、可选专业和科类，查询高校官网明确公布的 2024–2026 年普通本科分专业录取。收录范围有限，空白代表未收录已核实数据。投档分使用 compare_filing_history。', fujian_professional, '查询福建官方分专业录取'),
    'check_data_coverage': (Coverage, '检查某生源省的一类站内数据覆盖哪些年份和科类。未知查询年份或未查到数据时可先用此工具，仅查询收录范围，不默认替用户选择年份。', dataset_coverage, '核对站内数据覆盖'),
    'lookup_batch_lines': (YearsAndTrack, '查某省、同科类最多三年批次控制线。控制线不是院校录取线；years 必须来自用户。', batch_lines, '查找批次控制线'),
    'compare_rank_bands': (RankBands, '用户提供位次时，反查同一生源省份和科类最多三个明确年份的分数档与同分位次区间。不能用来预测今年分数或录取。', rank_bands, '对照同位次分数档'),
    'compare_filing_history': (Filings, '按明确的同一生源省、科类、院校和最多三个用户指定年份对照历史投档。每年最多五条，标示记录层级和缺口；组号不能直接跨年对齐。', filing_history, '对照历年投档记录'),
    'check_group_subjects': (Groups, '查看某院校在指定生源省和年份的专业组选科要求，可按原表 group_id 精确筛选。如用户明确提供首选科目及两门再选科目，可一并核查匹配。不能确认当年报考资格。', group_requirements, '核查专业组选科'),
    'compare_schools': (SchoolComparison, '按已通过 find_schools 查得的编号对照两到四所院校，可选一个专业关键词。比较所在地、院校性质、标签、榜单原值及各校开设记录。', compare_schools, '对照目标院校'),
    'find_school_guidance': (SchoolGuidance, '用已知院校编号查本站收录的学校官网、招生网、院系入口和已发布政策资料，例如招生章程和转专业。指定年份时不回退到旧年份，建议按原文核验。', school_guidance, '查找院校章程与招生入口'),
}

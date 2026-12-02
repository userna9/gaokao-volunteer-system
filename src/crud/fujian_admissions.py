"""Official publications keyed by year, Fujian applicant track and printed codes."""
from contextlib import closing
import re
import sqlite3
from urllib.parse import urlsplit

from src.core.paths import PROJECT_ROOT


PATH = PROJECT_ROOT / 'data_content' / 'fujian_admissions.sqlite3'
PLAN_URL = 'https://www.eeafj.cn/gkptgkgsgg/20260624/14715.html'
GUIDE_URL = 'https://www.eeafj.cn/gkptgkzkdt/20260625/14693.html'
PLAN_NOTE = ('福建省教育考试院 2026 普通类本科批公开计划初版。院校代号保留各招生类型与校区的区别。'
             '组内专业的备注来自原表，空白表示原表未列。章程、专项资格和后续调整以官方发布为准。')
RANK_NOTE = ('福建省教育考试院公开成绩分布。累计人数包含上方未单列的高分，'
             '只计算原表明确列出的同分区间。')
FILING_NOTE = ('福建省教育考试院普通类本科批常规志愿投档最低分。'
               '扫描表转录，识别不清或未通过校验的行暂不展示。'
               '投档线按当年院校代号与组代码区分，位次、人数仅在原件列出时展示。')
PROFESSIONAL_NOTE = ('此处展示各高校官方发布的福建分专业录取记录，收录范围随院校和年份而异。'
                     '说明栏的参考位次来自发布方。专业录取统计与院校专业组投档最低分分别核对。')


def track_name(track):
    value = track.strip()
    match = re.fullmatch(r'(?:首选)?(物理|历史)(?:科目组|类)?', value)
    return match[1] if match else value


def available():
    return PATH.is_file()


def query(sql, values=()):
    if not available():
        return []
    with closing(sqlite3.connect(PATH.as_uri() + '?mode=ro', uri=True)) as con:
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute(sql, values)]


def reference(title, url, note):
    return {'title': title, 'url': url, 'note': note, 'kind': 'web'}


def rank_scope(year, track):
    return query('SELECT score,seg,cum,url,page FROM rank WHERE year=? AND track=? ORDER BY score DESC',
                 (year, track_name(track)))


def rank_options():
    return query("SELECT '福建' AS province,year,track,COUNT(*) AS row_count,"
                 'MIN(score) AS min_score,MAX(score) AS max_score FROM rank GROUP BY year,track')


def rank_reference(year, track, row):
    return reference(f'福建{year}年{track_name(track)}一分一段', row['url'], RANK_NOTE)


def like(value):
    return '%' + value.strip().replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_') + '%'


def plan_groups(school='', track='', group_id='', limit=25, offset=0):
    where = "WHERE (school LIKE ? ESCAPE '\\' OR school_code=?) AND (?='' OR track=?) AND (?='' OR group_code=?)"
    args = (like(school), school.strip(), track, track, group_id, group_id)
    total = query(f'SELECT COUNT(*) AS n FROM plan_group {where}', args)[0]['n']
    items = query(f'''
        SELECT track || '-' || school_code || '-' || group_code AS id, school AS school_name,
               '福建' AS province_name, 2026 AS year, group_code AS group_id,
               school_code || '-' || group_code AS group_name, '本科批' AS dictionary_batch,
               school_code, elective AS elective_info, track, plan_count, page
        FROM plan_group {where} ORDER BY school_code,track,group_code LIMIT ? OFFSET ?
    ''', (*args, limit, offset))
    return {'items': items, 'total': total, 'note': PLAN_NOTE, 'official_plan': True,
            'references': [reference('福建省普通高校 2026 年招生计划发布页', PLAN_URL, PLAN_NOTE)]}


def web_link(value):
    value = ''.join((value or '').split())
    if not value:
        return None
    if '://' not in value:
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        if parsed.scheme in ('https', 'http') and parsed.hostname and '.' in parsed.hostname and not parsed.username:
            return value
    except ValueError:
        return None
    return None


def plan_members(track, school_code, group_code, limit=100, offset=0):
    args = (track_name(track), school_code, group_code)
    scope = 'WHERE track=? AND school_code=? AND group_code=?'
    groups = query(f'SELECT * FROM plan_group {scope}', args)
    if not groups:
        return {'items': [], 'total': 0, 'group': None, 'note': PLAN_NOTE, 'references': []}
    group = groups[0]
    group['charter_index'] = web_link(group['charter_index'])
    items = query(f'SELECT major_code,major,duration,plan_count,tuition,remark,page FROM plan_major {scope}'
                  ' ORDER BY page,major_code LIMIT ? OFFSET ?', (*args, limit, offset))
    total = query(f'SELECT COUNT(*) AS n FROM plan_major {scope}', args)[0]['n']
    charters = query("SELECT * FROM charter WHERE ?=school OR ? LIKE school || '(%'",
                     (group['school'], group['school']))
    refs = [reference('福建省 2026 年招生计划发布页', PLAN_URL, PLAN_NOTE)]
    refs.extend(reference(f"{entry['school']} 2026 年招生章程", entry['url'], '本科招生章程及体检附件')
                for entry in charters)
    return {'items': items, 'total': total, 'group': group, 'note': PLAN_NOTE, 'charters': charters, 'references': refs}


def search_plan(school, track, group_code, school_code, major, limit=8):
    where = """
        FROM plan_group g
        JOIN plan_major m USING(track,school_code,group_code)
        WHERE g.school LIKE ? ESCAPE '\\' AND m.major LIKE ? ESCAPE '\\'
          AND (?='' OR g.track=?) AND (?='' OR g.group_code=?) AND (?='' OR g.school_code=?)
    """
    args = (like(school), like(major), track, track, group_code, group_code, school_code, school_code)
    items = query('SELECT g.track,g.school_code,g.group_code,g.school,g.elective,g.plan_count AS group_count,'
                  'g.charter_index,m.major_code,m.major,m.plan_count,m.tuition,m.duration,m.remark,m.page ' +
                  where + ' ORDER BY g.school_code,g.track,g.group_code,m.page,m.major_code LIMIT ?', (*args, limit))
    refs = [reference('福建省普通高校 2026 年招生计划发布页', PLAN_URL, PLAN_NOTE)]
    for row in items:
        row['charter_index'] = web_link(row['charter_index'])
        row['remark'] = row['remark'][:500]
    charters = query("SELECT * FROM charter WHERE ?=school OR ? LIKE school || '(%'", (school, school))
    refs.extend(reference(f"{row['school']} 2026 年招生章程", row['url'], '本科招生章程及体检附件')
                for row in charters)
    return {'items': items, 'total': query('SELECT COUNT(*) AS n ' + where, args)[0]['n'] if available() else 0,
            'charters': charters, 'references': refs, 'note': PLAN_NOTE}


def filing_options():
    return query("SELECT '福建' AS province,s.year,s.track,COUNT(f.school_code) AS count,"
                 's.read_pages,s.published_pages FROM filing_scope s '
                 'LEFT JOIN filing f USING(year,track) GROUP BY s.year,s.track')


def filings(year, track, school, limit, offset):
    track = track_name(track)
    where = "WHERE year=? AND (?='' OR track=?) AND (school LIKE ? ESCAPE '\\' OR school_code=?)"
    args = (year, track, track, like(school), school.strip())
    total = query(f'SELECT COUNT(*) AS n FROM filing {where}', args)[0]['n']
    items = query(f"""
        SELECT track || '-' || school_code || '-' || group_code AS id,
               '福建' AS province,year,track,school,school_code,group_code,
               school_code || '-' || group_code AS detail,min_score,NULL AS min_rank,
               NULL AS plan_count,NULL AS filing_count,elective AS remark,page,url,origin
        FROM filing {where} ORDER BY school_code,track,group_code LIMIT ? OFFSET ?
    """, (*args, limit, offset))
    scopes = query("SELECT track,url,read_pages,published_pages FROM filing_scope WHERE year=? AND (?='' OR track=?)",
                   (year, track, track))
    sources = [reference(f"福建{year}年{scope['track']}本科批投档发布来源", scope['url'], FILING_NOTE)
               for scope in scopes]
    return {'items': items, 'total': total, 'level': '专业组', 'note': FILING_NOTE,
            'coverage': scopes, 'references': sources}


def professional(year, school, major, track='', limit=25, offset=0, *, exact_school=False):
    track = track_name(track)
    school_match = 'school=?' if exact_school else "school LIKE ? ESCAPE '\\'"
    where = f"WHERE year=? AND {school_match} AND major LIKE ? ESCAPE '\\' AND (?='' OR track=?)"
    args = (year, school if exact_school else like(school), like(major), track, track)
    total = query(f'SELECT COUNT(*) AS n FROM professional {where}', args)[0]['n']
    items = query(f"""
        SELECT rowid AS id,school AS school_name,'福建' AS province,year,track,
               major AS special_name,category AS dictionary_batch,track AS dictionary_category,
               elective AS subject_req,admitted,max_score,min_score,min_rank,url
        FROM professional {where} ORDER BY school,track,major,category LIMIT ? OFFSET ?
    """, (*args, limit, offset))
    refs = {row['url']: reference(f"{row['school_name']} · 福建分专业录取发布页", row['url'], '高校原表')
            for row in items}
    if not refs:
        refs[GUIDE_URL] = reference('福建省教育考试院 · 查询分专业录取统计的官方渠道', GUIDE_URL,
                                    '省考试院还通过志愿填报指南出版分专业统计')
    return {'items': items, 'total': total, 'record_level': 'professional_admission', 'note': PROFESSIONAL_NOTE,
            'source': '高校本科招生网', 'references': list(refs.values())}

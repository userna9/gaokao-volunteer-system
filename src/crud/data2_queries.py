"""Read-only trial access to raw third-party professional admission records."""
from __future__ import annotations

from fastapi import HTTPException, Query

from data_platform.audit import PROVINCES
from src.crud.data2 import read_only_connection
from src.crud.admissions_sources import rank_references, rank_top_is_exact
from src.crud import fujian_admissions as fujian



def admissions(province: str, year: int = Query(..., ge=2000, le=2100),
               school: str = Query("", max_length=100), major: str = Query("", max_length=100),
               limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100000)):
    if province not in PROVINCES:
        raise HTTPException(422, "请选择有效的生源省份。")
    # SQL parameters are always bound; raw subject and batch information stays visible.
    where = ["a.province=%s", "a.year=%s"]
    params = [province, year]
    if school.strip():
        where.append("s.name LIKE %s")
        params.append("%" + school.strip() + "%")
    if major.strip():
        where.append("a.special_name LIKE %s")
        params.append("%" + major.strip() + "%")
    clause = " AND ".join(where)
    join = " FROM admission a LEFT JOIN school s ON s.id=a.school_id WHERE "
    with read_only_connection() as cur:
        cur.execute("SELECT COUNT(*) AS n" + join + clause, params)
        total = cur.fetchone()["n"]
        cur.execute("SELECT a.id,a.school_id,s.name AS school_name,a.province,a.year,"
                    "a.special_name,a.batch,a.special_type,a.min_score,a.min_rank,"
                    "a.subject_req,a.remark" + join + clause +
                    " ORDER BY a.min_rank IS NULL,a.min_rank,a.id LIMIT %s OFFSET %s",
                    [*params, limit, offset])
        items = cur.fetchall()
        cur.execute("SELECT type_id,type_name FROM dict_type")
        type_names = {r['type_id']: r['type_name'] for r in cur.fetchall()}
        cur.execute("SELECT batch_id,batch_name FROM dict_batch")
        batch_names = {r['batch_id']: r['batch_name'] for r in cur.fetchall()}
    for item in items:
        parts = (item.get('batch') or '').split('-')
        item['dictionary_category'] = type_names.get(parts[0]) if len(parts) == 2 else None
        item['dictionary_batch'] = batch_names.get(parts[-1]) if len(parts) <= 2 else None
    return {"items": items, "total": total, "record_level": "professional_admission",
            "source": "gaokao_data2.admission（用户导入的数据）",
            "note": "原始专业录取记录，批次编码和选科要求保留原文；空值表示未知。"
                    "字典名称仅供参考，专项、校区、科类及当年招生计划须另行核实，不能作为专业组投档线或录取概率。"}

def score_rank_options():
    with read_only_connection() as cur:
        cur.execute("SELECT province,year,track,COUNT(*) AS row_count,MIN(score) AS min_score,"
                    "MAX(score) AS max_score FROM score_rank "
                    "GROUP BY province,year,track ORDER BY province,year DESC,track")
        scopes = cur.fetchall()
    official = fujian.rank_options()
    official_keys = {(row['year'], row['track']) for row in official}
    scopes = [row for row in scopes if not (row['province'] == '福建' and
              (row['year'], fujian.track_name(row['track'])) in official_keys)] + official
    return {"items": scopes, "source": "gaokao_data2.score_rank（用户导入的数据）",
            "note": "下拉选项反映数据库已有记录，不代表该省该年完整或已核验为官方数据。"}


def score_rank(province: str, year: int = Query(..., ge=2000, le=2100),
               track: str = Query(..., min_length=1, max_length=100),
               score: int = Query(..., ge=0, le=900)):
    if province not in PROVINCES:
        raise HTTPException(422, "请选择有效的生源省份。")
    official = fujian.rank_scope(year, track) if province == '福建' else []
    if official:
        row = next((row for row in official if row['score'] == score), None)
        if row is None:
            raise HTTPException(404, '福建省教育考试院发布的成绩分布未单列该分数。')
        ref = fujian.rank_reference(year, track, row)
        return {'item': {'province': province, 'year': year, 'track': fujian.track_name(track),
                         **official_rank_row(row)}, 'source': '福建省教育考试院',
                'note': fujian.RANK_NOTE, 'references': [ref]}
    with read_only_connection() as cur:
        cur.execute("SELECT province,year,track,score,seg,cum FROM score_rank "
                    "WHERE province=%s AND year=%s AND track=%s AND score=%s",
                    (province, year, track, score))
        rows = cur.fetchall()
        top_score = None
        if rows:
            cur.execute("SELECT MAX(score) AS top_score FROM score_rank WHERE province=%s AND year=%s AND track=%s", (province, year, track))
            top_score = cur.fetchone()['top_score']
    if not rows:
        raise HTTPException(404, "新库没有该省、年份、科类和分数的记录；最高分档可能合并，请核对考试院原表。")
    if len(rows) != 1:
        raise HTTPException(409, "该分数存在多条记录，需核验后才能显示位次。")
    row = rows[0]
    seg, cumulative = row['seg'], row['cum']
    exact_top = rank_top_is_exact(province, year, track)
    row['highest_band_uncertain'] = score == top_score and not exact_top
    valid = seg is not None and cumulative is not None and 0 < seg <= cumulative and not row['highest_band_uncertain']
    row['rank_low'] = cumulative - seg + 1 if valid else None
    row['rank_high'] = cumulative if valid else None
    note = "同分位次由原始人数计算。" if exact_top else "最高分档可能合并，其他同分位次由原始人数计算。"
    references = rank_references(province, year, track)
    note += references[0]['note'] if references else "数据出处和统计口径待核验，请核对考试院原表。"
    return {"item": row, "source": "gaokao_data2.score_rank", "note": note, "references": references}

def score_rank_table(province: str, year: int = Query(..., ge=2000, le=2100),
                     track: str = Query(..., min_length=1, max_length=100),
                     score: int | None = Query(None, ge=0, le=900),
                     limit: int = Query(50, ge=1, le=100),
                     offset: int = Query(0, ge=0, le=100000)):
    if province not in PROVINCES:
        raise HTTPException(422, "请选择有效的生源省份。")
    official = fujian.rank_scope(year, track) if province == '福建' else []
    if official:
        rows = official if score is None else [row for row in official if row['score'] == score]
        return {'items': [official_rank_row(row) for row in rows[offset:offset + limit]], 'total': len(rows),
                'source': '福建省教育考试院', 'note': fujian.RANK_NOTE,
                'references': [fujian.rank_reference(year, track, official[0])]}
    where = "province=%s AND year=%s AND track=%s"
    params = [province, year, track]
    if score is not None:
        where += " AND score=%s"
        params.append(score)
    with read_only_connection() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM score_rank WHERE " + where, params)
        total = cur.fetchone()['n']
        cur.execute("SELECT MAX(score) AS top_score FROM score_rank WHERE province=%s AND year=%s AND track=%s", (province, year, track))
        top_score = cur.fetchone()['top_score']
        cur.execute("SELECT score,seg,cum FROM score_rank WHERE " + where +
                    " ORDER BY score DESC LIMIT %s OFFSET %s", [*params, limit, offset])
        rows = cur.fetchall()
    exact_top = rank_top_is_exact(province, year, track)
    for row in rows:
        seg, cumulative = row['seg'], row['cum']
        row['highest_band_uncertain'] = row['score'] == top_score and not exact_top
        valid = seg is not None and cumulative is not None and 0 < seg <= cumulative and not row['highest_band_uncertain']
        row['rank_low'] = cumulative - seg + 1 if valid else None
        row['rank_high'] = cumulative if valid else None
    references = rank_references(province, year, track)
    note = "同分位次根据人数计算。" if exact_top else "最高分档可能合并，其他同分位次根据人数计算。"
    note += references[0]['note'] if references else "来源与口径待核验。"
    return {"items": rows, "total": total, "source": "gaokao_data2.score_rank",
            "note": note, "references": references}


def score_rank_chart(province: str, year: int = Query(..., ge=2000, le=2100),
                     track: str = Query(..., min_length=1, max_length=100)):
    """Return the complete exact scope rather than the current table page."""
    if province not in PROVINCES:
        raise HTTPException(422, "请选择有效的生源省份。")
    official = fujian.rank_scope(year, track) if province == '福建' else []
    if official:
        return {'items': [official_rank_row(row) for row in official], 'total': len(official),
                'duplicate_scores': False, 'source': '福建省教育考试院', 'note': fujian.RANK_NOTE,
                'references': [fujian.rank_reference(year, track, official[0])]}
    with read_only_connection() as cur:
        cur.execute("SELECT score,seg,cum FROM score_rank WHERE province=%s AND year=%s AND track=%s "
                    "ORDER BY score DESC LIMIT 5001", (province, year, track))
        rows = cur.fetchall()
    if len(rows) > 5000:
        raise HTTPException(409, "该范围记录过多，暂不能安全绘图，请核验数据。")
    scores = [r['score'] for r in rows if r['score'] is not None]
    duplicated = len(scores) != len(set(scores))
    highest = max(scores) if scores else None
    exact_top = rank_top_is_exact(province, year, track)
    for row in rows:
        row['highest_band_uncertain'] = row['score'] is not None and row['score'] == highest and not exact_top
    refs = rank_references(province, year, track)
    return {'items': rows, 'total': len(rows), 'duplicate_scores': duplicated,
            'source': 'gaokao_data2.score_rank', 'references': refs,
            'note': refs[0]['note'] if refs else '原始记录的来源与统计口径待核验，最高分档可能合并。'}


def official_rank_row(row):
    return {'score': row['score'], 'seg': row['seg'], 'cum': row['cum'], 'rank_high': row['cum'],
            'rank_low': row['cum'] - row['seg'] + 1, 'highest_band_uncertain': False, 'page': row['page']}

def schools(q: str = Query("", max_length=100), province: str = Query("", max_length=30),
            city: str = Query("", max_length=30),
            only_985: bool = False, only_211: bool = False, undergraduate_only: bool = False,
            limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100000)):
    if province and province not in PROVINCES:
        raise HTTPException(422, "请选择有效的院校所在地。")
    parts, params = ["1=1"], []
    if q.strip():
        parts.append("s.name LIKE %s")
        params.append("%" + q.strip() + "%")
    if province:
        parts.append("s.province=%s")
        params.append(province)
    if city.strip():
        parts.append("s.city LIKE %s")
        params.append("%" + city.strip() + "%")
    if undergraduate_only:
        parts.append("s.school_type IN (%s, %s)")
        params.extend(["本科", "普通本科"])
    if only_985:
        parts.append("s.is_985=1")
    if only_211:
        parts.append("s.is_211=1")
    where = " AND ".join(parts)
    with read_only_connection() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM school s WHERE " + where, params)
        total = cur.fetchone()['n']
        cur.execute("SELECT s.id,s.name,s.province,s.city,s.type_name,s.school_type,s.school_nature,"
                    "s.is_985,s.is_211,s.dual_class,s.ruanke_rank,s.recommend_master_rate "
                    "FROM school s WHERE " + where + " ORDER BY s.id LIMIT %s OFFSET %s",
                    [*params, limit, offset])
        items = cur.fetchall()
    return {"items": items, "total": total, "source": "gaokao_data2.school",
            "note": "院校主档包含不同办学层次；排名及保研率为来源原值，年份和口径需另行核验。"}


def special_opening_counts(q: str = Query("", max_length=100),
                           limit: int = Query(25, ge=1, le=100),
                           offset: int = Query(0, ge=0, le=100000)):
    """Count distinct institutions by raw major name, not candidate popularity."""
    where = ("s.school_type IN (%s, %s) AND p.type_name=%s "
             "AND p.name IS NOT NULL AND TRIM(p.name)<>''")
    params = ["本科", "普通本科", "本科(普通)"]
    if q.strip():
        where += " AND p.name LIKE %s"
        params.append("%" + q.strip() + "%")
    joined = " FROM special p JOIN school s ON s.id=p.school_id WHERE " + where
    with read_only_connection() as cur:
        cur.execute("SELECT COUNT(DISTINCT p.name) AS n" + joined, params)
        total = cur.fetchone()["n"]
        cur.execute("SELECT p.name, COUNT(DISTINCT p.school_id) AS school_count" + joined +
                    " GROUP BY p.name ORDER BY school_count DESC, p.name ASC LIMIT %s OFFSET %s",
                    [*params, limit, offset])
        items = cur.fetchall()
    return {"items": items, "total": total, "limit": limit, "offset": offset,
            "source": "gaokao_data2.special、school",
            "note": "按本科院校的普通本科专业原始名称统计去重院校数；名称相近或带方向的记录未合并。"
                    "数据年份及覆盖范围待核验，不能代表考生报考热度、当年招生计划或专业质量。"}


def specials(q: str = Query("", max_length=100), school: str = Query("", max_length=100),
             limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100000)):
    parts, params = ["1=1"], []
    if q.strip():
        parts.append("p.name LIKE %s")
        params.append("%" + q.strip() + "%")
    if school.strip():
        parts.append("s.name LIKE %s")
        params.append("%" + school.strip() + "%")
    where = " AND ".join(parts)
    join = " FROM special p LEFT JOIN school s ON s.id=p.school_id WHERE "
    with read_only_connection() as cur:
        cur.execute("SELECT COUNT(*) AS n" + join + where, params)
        total = cur.fetchone()['n']
        cur.execute("SELECT p.id,p.school_id,s.name AS school_name,p.name,p.group_name,p.type_name,"
                    "p.duration,p.nation_feature,p.nation_first,p.xueke_rank,p.xueke_score,p.ruanke_level" +
                    join + where + " ORDER BY p.id LIMIT %s OFFSET %s", [*params, limit, offset])
        items = cur.fetchall()
    return {"items": items, "total": total, "source": "gaokao_data2.special",
            "note": "专业主档不是当年招生计划；专业类不等同志愿填报中的院校专业组。学科及排名字段为来源原值，需核验年份和口径。"}

def dictionaries():
    with read_only_connection() as cur:
        cur.execute("SELECT province_id,province_name FROM dict_province ORDER BY province_id")
        provinces = cur.fetchall()
        cur.execute("SELECT type_id,type_name FROM dict_type ORDER BY type_id")
        types = cur.fetchall()
        cur.execute("SELECT batch_id,batch_name FROM dict_batch ORDER BY batch_id")
        batches = cur.fetchall()
    return {"provinces": provinces, "types": types, "batches": batches,
            "note": "字典名称仅作参考；省份、年份和招生类型的含义须结合原始资料核验。"}


def school_detail(school_id: int):
    if school_id < 1:
        raise HTTPException(422, "院校编号无效。")
    with read_only_connection() as cur:
        cur.execute("SELECT id,name,province,city,school_type,school_nature FROM school WHERE id=%s", (school_id,))
        school = cur.fetchone()
        if not school:
            raise HTTPException(404, "未找到该院校。")
        cur.execute("SELECT school_name,intro FROM school_intro WHERE school_id=%s", (school_id,))
        intro = cur.fetchone()
        cur.execute("SELECT school_name,year,employment_rate,postgraduate_rate,abroad_rate,salary,company_top,province_dist "
                    "FROM school_job WHERE school_id=%s", (school_id,))
        job = cur.fetchone()
    conflicts = []
    if intro and intro['school_name'] and intro['school_name'] != school['name']:
        intro = None
        conflicts.append("院校简介名称与主档不一致，已隐藏待核验。")
    if job and job['school_name'] and job['school_name'] != school['name']:
        job = None
        conflicts.append("就业数据名称与主档不一致，已隐藏待核验。")
    return {"school": school, "intro": intro, "job": job, "conflicts": conflicts,
            "note": "简介与就业数据为导入库的原始资料；就业率、薪资和去向的统计口径及年份需核验。"}


def groups(province_id: str = Query(..., min_length=1, max_length=10),
           year: int = Query(..., ge=2000, le=2100),
           school: str = Query("", max_length=100),
           limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100000),
           group_id: str = "", track: str = ""):
    if not province_id.isascii() or not province_id.isdigit():
        raise HTTPException(422, "生源省份编码无效。")
    if int(province_id) == 35 and year == 2026 and fujian.available():
        return fujian.plan_groups(school, track=fujian.track_name(track), group_id=group_id, limit=limit, offset=offset)
    params = [int(province_id), year]
    where = "g.province_id=%s AND g.year=%s"
    if school.strip():
        where += " AND g.school_name LIKE %s"
        params.append("%" + school.strip() + "%")
    if group_id:
        where += " AND g.group_id=%s"
        params.append(group_id)
    with read_only_connection() as cur:
        cur.execute("SELECT province_name FROM dict_province WHERE province_id=%s", (province_id,))
        province = cur.fetchone()
        if not province:
            raise HTTPException(422, "未找到该省份编码。")
        cur.execute("SELECT COUNT(*) AS n FROM special_group g WHERE " + where, params)
        total = cur.fetchone()['n']
        cur.execute("SELECT g.id,g.school_id,g.school_name,g.year,g.province_id,g.batch,g.group_id,"
                    "g.group_name,g.group_type,g.first_subject,g.second_subject,g.elective_info "
                    "FROM special_group g WHERE " + where + " ORDER BY g.school_id,g.id LIMIT %s OFFSET %s",
                    [*params, limit, offset])
        items = cur.fetchall()
        cur.execute("SELECT batch_id,batch_name FROM dict_batch")
        batches = {r['batch_id']: r['batch_name'] for r in cur.fetchall()}
    for item in items:
        item['province_name'] = province['province_name']
        item['dictionary_batch'] = batches.get(item['batch'])
    return {"items": items, "total": total, "note": "专业组及选科为导入库原始记录，批次名称来自字典仅供参考；"
            "本表未包含专业组成员和招生人数，不能单独判断报考资格或生成冲稳保方案。"}

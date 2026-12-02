"""Curated documents and read-only queries for locally supplied admissions data."""
from __future__ import annotations
import csv
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from src.crud.data2 import read_only_connection
from src.crud.admissions_sources import control_references
from src.crud import fujian_admissions as fujian
from src.crud.library_documents import catalog, document

router = APIRouter(prefix='/api/library', tags=['resource-library'])

def public_document(item):
    return {key: value for key, value in item.items() if key not in ('filename', 'sha256', 'collections')}


@router.get('/documents')
def documents():
    return {'items': [public_document(item) for item in catalog()]}


@router.get('/documents/{doc_id}')
def document_metadata(doc_id: str):
    item, _ = document(doc_id)
    return public_document(item)

@router.get('/documents/{doc_id}/file')
def document_file(doc_id: str, download: bool=False):
    item,path=document(doc_id)
    extension='.pdf' if item['format']=='PDF' else '.csv'
    return FileResponse(path,media_type='application/pdf' if extension=='.pdf' else 'text/csv; charset=utf-8',
        filename=item['title']+extension,content_disposition_type='attachment' if download else 'inline',
        headers={'X-Content-Type-Options':'nosniff'})

@router.get('/documents/{doc_id}/preview')
def document_preview(doc_id: str):
    item,path=document(doc_id)
    if item['format']!='CSV': raise HTTPException(400,'仅表格文件支持此预览。')
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f);header=next(reader,[])
        rows=[]
        for i,row in enumerate(reader):
            if i>=25: break
            rows.append(row)
    return {'headers':header,'rows':rows,'total':item.get('rows')}

# Only these constant identifiers can reach SQL; column maps retain each table's granularity.
TABLES={
 '广东':('major_group_toudang_full','school_name','group_code','专业组','plan_num','toudang_num','NULL','原表最低排位，来源及口径需核验。'),
 '湖南':('hn_toudang','school_name','group_name','专业组','NULL','NULL','remark','位次可能按一分一段换算，需核对原文。'),
 '江苏':('js_toudang','school_name','group_code','专业组','NULL','NULL','remark','该资料以分数为主，缺失位次不代表零。'),
 '湖北':('hubei_toudang','group_name','group_code','专业组','NULL','NULL','remark','部分记录来自 OCR，位次可能为换算值，需核对原文。'),
 '山东':('sd_toudang','school_name','major_name','专业','NULL','NULL','subject_req','来源及数据口径需核验；专业级记录。'),
 '河北':('hebei_toudang','school_name','major_name','专业','NULL','NULL','remark','位次可能按一分一段换算，需核对原文。'),
 '贵州':('guizhou_toudang','school_name','major_name','专业','NULL','toudang_num','enroll_type','专业级记录，位次来源及口径需核验。'),
}

@router.get('/filings/options')
def filing_options():
    options=fujian.filing_options()
    with read_only_connection() as cur:
        for province,(table,*_) in TABLES.items():
            cur.execute(f'SELECT year,track,COUNT(*) AS count FROM `{table}` GROUP BY year,track ORDER BY year DESC,track')
            options.extend({'province':province,**r} for r in cur.fetchall())
    return {'items':options}

@router.get('/filings')
def filings(province: str, year: int=Query(...,ge=2000,le=2100), track: str=Query('',max_length=30),
            school: str=Query('',max_length=100), limit: int=Query(25,ge=1,le=100), offset: int=Query(0,ge=0,le=100000)):
    if province == '福建' and fujian.available():
        return fujian.filings(year, track, school, limit, offset)
    if province not in TABLES: raise HTTPException(422,'该省暂未接入投档记录。')
    table,school_col,detail_col,level,plan_col,count_col,note_col,note=TABLES[province]
    where=['province=%s','year=%s']; params=[province,year]
    if track: where.append('track=%s');params.append(track)
    if school.strip(): where.append(f'`{school_col}` LIKE %s');params.append('%'+school.strip()+'%')
    where_sql=' AND '.join(where)
    with read_only_connection() as cur:
        cur.execute(f'SELECT COUNT(*) AS n FROM `{table}` WHERE '+where_sql,params);total=cur.fetchone()['n']
        cur.execute(f'SELECT id,province,year,track,`{school_col}` AS school,`{detail_col}` AS detail,min_score,min_rank,'
                    f'{plan_col} AS plan_count,{count_col} AS filing_count,{note_col} AS remark FROM `{table}` WHERE '+where_sql+
                    ' ORDER BY id LIMIT %s OFFSET %s',(*params,limit,offset))
        items=cur.fetchall()
    return {'items':items,'total':total,'level':level,'note':note}

@router.get('/control-lines')
def control_lines(province: str=Query('',max_length=30)):
    with read_only_connection() as cur:
        if province:
            cur.execute('SELECT province,year,track,batch,score FROM control_line WHERE province=%s ORDER BY year DESC,track,batch',(province,))
        else: cur.execute('SELECT province,year,track,batch,score FROM control_line ORDER BY province,year DESC,track,batch')
        items=cur.fetchall()
    for row in items:
        refs = control_references(row['province'], row['year'], row['track'], row['batch'])
        if refs:
            row['reference'] = refs[0]
    return {'items':items,'note':'批次线以导入记录的年份、科类和适用批次为准，附来源的记录可核对原文。'}

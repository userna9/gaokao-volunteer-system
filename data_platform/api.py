"""Read-only data APIs; admission prediction continues to use the legacy engine."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

ROOT = Path(__file__).resolve().parent.parent
router = APIRouter(prefix="/api/data", tags=["verified-data"])


def database():
    path = ROOT / "data_external" / "platform.db"
    if not path.exists():
        raise HTTPException(503, "数据证据库尚未构建，请先运行data_platform导入命令")
    con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def human_source(item):
    context = item.pop("source_context", None)
    try:
        metadata = json.loads(context or "{}")
        page = metadata.get("page_url") if isinstance(metadata, dict) else None
        if isinstance(page, str) and page.startswith(("http://", "https://")):
            item["source_page_url"] = page
    except (ValueError, TypeError):
        pass
    return item


@router.get("/options")
def query_options():
    from .audit import PROVINCES
    con = database()
    try:
        scopes = {}
        for name, table in (("plans", "enrollment_plans"), ("admissions", "professional_admissions"), ("score_rank", "official_score_segments")):
            scopes[name] = [dict(r) for r in con.execute(f"SELECT province,year,category,count(*) AS rows FROM {table} GROUP BY province,year,category ORDER BY year DESC,province,category")]
        scopes["offerings"] = [dict(r) for r in con.execute("SELECT institution_name,year,count(*) AS rows FROM institution_program_offerings GROUP BY institution_name,year")]
        return {"provinces": PROVINCES, "scopes": scopes,
                "note": "下拉选项来自已入库范围，缺少的省份或年份不代表该年没有招生。"}
    finally:
        con.close()


@router.get("/status")
def data_status():
    path = ROOT / "reports" / "national_coverage.json"
    if not path.exists():
        raise HTTPException(503, "全国覆盖审计尚未生成")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/institutions")
def institutions(q: str = "", undergraduate_only: bool = True, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    con = database()
    try:
        where, params = "name LIKE ?", [f"%{q}%"]
        if undergraduate_only:
            where += " AND education_level='本科'"
        count = con.execute("SELECT count(*) FROM institutions WHERE " + where, params).fetchone()[0]
        rows = con.execute("SELECT ministry_code,name,supervising_body,location,province,education_level,remarks FROM institutions WHERE " + where + " ORDER BY ministry_code LIMIT ? OFFSET ?", [*params, limit, offset])
        return {"items": [dict(r) for r in rows], "total": count, "catalog_year": 2026, "source": "教育部全国普通高等学校名单"}
    finally:
        con.close()


@router.get("/majors")
def majors(q: str = "", limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    con = database()
    try:
        where = "name LIKE ? OR major_code LIKE ?"
        params = [f"%{q}%", f"%{q}%"]
        total = con.execute("SELECT count(*) FROM undergraduate_majors WHERE " + where, params).fetchone()[0]
        rows = con.execute("SELECT major_code,name,discipline_name,class_code,class_name,degree_category,duration,catalog_year,page_number FROM undergraduate_majors WHERE " + where + " ORDER BY major_code LIMIT ? OFFSET ?", [*params, limit, offset])
        return {"items": [dict(r) for r in rows], "total": total, "note": "专业目录不是具体院校当年招生专业清单；学制未公开则为空。"}
    finally:
        con.close()


@router.get("/plans")
def plans(province: str, year: int, institution: str = "", category: str = "", q: str = "", limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    con = database()
    try:
        where, params = "province=? AND year=?", [province, year]
        if institution:
            where += " AND institution_name=?"
            params.append(institution)
        if category:
            where += " AND category=?"
            params.append(category)
        if q:
            where += " AND (institution_name LIKE ? OR major_name LIKE ?)"
            params.extend([f"%{q}%", f"%{q}%"])
        rows = con.execute("SELECT p.*,s.source_url,s.notes AS source_context FROM enrollment_plans p JOIN source_documents s USING(document_id) WHERE " + where + " ORDER BY institution_name,category,major_name LIMIT ? OFFSET ?", [*params, limit, offset])
        items = []
        for row in rows:
            item = human_source(dict(row))
            for key in ("payload_json", "document_id"):
                item.pop(key, None)
            item["major_code_raw"] = item.pop("major_code", None)
            item["code_note"] = "高校官网原始专业/专业类代码，尚未全部映射到教育部专业目录"
            items.append(item)
        total = con.execute("SELECT count(*) FROM enrollment_plans WHERE " + where, params).fetchone()[0]
        institution_count = con.execute("SELECT count(DISTINCT institution_code) FROM enrollment_plans WHERE " + where, params).fetchone()[0]
        return {"items": items, "total": total, "institution_count": institution_count, "coverage": "partial",
                "note": "仅已接入高校官网公开计划，不代表该省完整计划；来源未分科的省级汇总不能直接用于物理/历史可报筛选。未知项须查省级当年计划及章程。"}
    finally:
        con.close()


@router.get("/admissions")
def professional_admissions(province: str, year: int, institution: str = "", category: str = "", q: str = "", limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    con = database()
    try:
        where, params = "province=? AND year=?", [province, year]
        if institution:
            where += " AND institution_name=?"
            params.append(institution)
        if category:
            where += " AND category=?"
            params.append(category)
        if q:
            where += " AND (institution_name LIKE ? OR major_name LIKE ?)"
            params.extend([f"%{q}%", f"%{q}%"])
        total = con.execute("SELECT count(*) FROM professional_admissions WHERE " + where, params).fetchone()[0]
        rows = con.execute("SELECT p.*,s.source_url,s.notes AS source_context FROM professional_admissions p JOIN source_documents s USING(document_id) WHERE " + where + " ORDER BY institution_name,category,major_name LIMIT ? OFFSET ?", [*params, limit, offset])
        items = []
        for row in rows:
            item = human_source(dict(row))
            item.pop("payload_json", None)
            item.pop("document_id", None)
            items.append(item)
        return {"items": items, "total": total, "coverage": "partial", "record_level": "professional_admission",
                "note": "高校公布的专业录取结果，不能等同专业组投档线。缺失位次保持为空，未自动跨年换算或与同名专业合并。"}
    finally:
        con.close()


@router.get("/offerings")
def program_offerings(institution: str, year: int, limit: int = Query(100, ge=1, le=200)):
    con = database()
    try:
        rows = con.execute("SELECT p.*,s.source_url FROM institution_program_offerings p JOIN source_documents s USING(document_id) WHERE institution_name=? AND year=? ORDER BY row_number LIMIT ?", (institution, year, limit))
        items = []
        for row in rows:
            item = dict(row)
            item.pop("payload_json", None)
            item.pop("document_id", None)
            items.append(item)
        return {"items": items, "scope": "university_program_totals", "note": "学校年度专业及收费表，计划数为全校总额，不是考生所在省的招生名额；原科类含艺术/体育时须分别核验。"}
    finally:
        con.close()


@router.get("/score-rank")
def score_rank(province: str, year: int, category: str, score: int = Query(..., ge=0, le=900)):
    con = database()
    try:
        rows = con.execute("SELECT r.*,s.source_url FROM official_score_segments r JOIN source_documents s USING(document_id) WHERE province=? AND year=? AND category=? AND score_low<=? AND score_high>=?", (province, year, category, score, score)).fetchall()
        if not rows:
            raise HTTPException(404, "该省/年份/科类/分数范围尚无已解析的官方分数段，不使用线性或跨年估算代替")
        values = []
        for row in rows:
            row = dict(row)
            count, cumulative = row["segment_count"], row["cumulative_count"]
            values.append({"score_low": row["score_low"], "score_high": row["score_high"], "rank_low": cumulative - count + 1 if count else None,
                           "rank_high": cumulative, "segment_count": count, "score_basis": row["score_basis"], "source_url": row["source_url"],
                           "page_number": row["page_number"], "verification_status": row["verification_status"]})
        return {"province": province, "year": year, "category": category, "score": score, "items": values,
                "note": "返回同分/合并分数段位次区间；未补造官方隐藏的头部明细。"}
    finally:
        con.close()

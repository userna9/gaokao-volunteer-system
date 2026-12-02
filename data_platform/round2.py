"""Import the second acquisition batch with source-level reconciliation."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from .audit import PROVINCES
from .html_tables import parse_tables
from .public_fetch import decode_text
from .store import connect, number, register

_OPTIONAL_DEPENDENCIES = Path(__file__).resolve().parent.parent / ".dependencies"
if _OPTIONAL_DEPENDENCIES.exists():
    sys.path.insert(0, str(_OPTIONAL_DEPENDENCIES))

ORDINARY_TYPES = {"普通类", "中外合作办学"}
ART_OR_OTHER = re.compile(r"^(音乐|美术|环境设计|视觉传达设计|舞蹈|体育|社会体育|艺术|表演|播音|绘画|产品设计|服装与服饰设计|陶瓷艺术设计|数字媒体艺术)|（中本）|四年制高等职业")


def nonnegative_int(value):
    if value is None or str(value).strip() in ("", "--", "-", "None"):
        return None
    try:
        result = float(value)
        return int(result) if result >= 0 and result.is_integer() else None
    except (TypeError, ValueError):
        return None


def validate_whu_payload(payload, province, year, kind):
    if payload.get("success") is not True or payload.get("code") != 200 or not isinstance(payload.get("list"), list):
        raise ValueError("WHU public result is not a successful list")
    rows = payload["list"]
    if any(r.get("sf") != province or int(r.get("nf", 0)) != year for r in rows):
        raise ValueError("WHU response scope mismatch")
    if kind == "zsjh":
        counts = [nonnegative_int(r.get("jhrs")) for r in rows]
        sums = [nonnegative_int(r.get("jhrs")) for r in payload.get("sumLists", [])]
        if None in counts or None in sums or not sums or sum(counts) != sum(sums):
            raise ValueError("WHU detail plans do not reconcile with published subtotals")
    retained = [r for r in rows if r.get("cclx") == "本科" and r.get("zslb") in ORDINARY_TYPES]
    for row in retained:
        if not row.get("zymc") or not row.get("klmc") or not row.get("zslb"):
            raise ValueError("WHU required major/category/admission-type missing")
        if kind == "lnfs":
            values = [number(row.get(k)) for k in ("zdf", "pjf", "zgf")]
            known = [v for v in values if v is not None]
            if known != sorted(known):
                raise ValueError("WHU minimum/mean/maximum score order invalid")
            low, high = number(row.get("zgfwc"), True), number(row.get("zdfwc"), True)
            if low is not None and high is not None and low > high:
                raise ValueError("WHU minimum/maximum score ranks inverted")
    return retained


def insert_plans(con, doc, rows):
    columns = ["document_id", "row_number", "province", "year", "category", "batch", "institution_name", "institution_code", "group_code", "major_code", "major_name", "plan_count", "subject_requirements_raw", "tuition_raw", "duration_raw", "campus", "restrictions_raw", "verification_status", "plan_type", "payload_json", "notes_raw"]
    con.execute("DELETE FROM enrollment_plans WHERE document_id=?", (doc,))
    values = []
    for index, row in enumerate(rows, 1):
        row = {"document_id": doc, "row_number": index, **row}
        if nonnegative_int(row["plan_count"]) is None or row["province"] not in PROVINCES:
            raise ValueError("invalid normalized plan scope/count")
        values.append(tuple(row.get(k) for k in columns))
    con.executemany("INSERT INTO enrollment_plans(" + ",".join(columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")", values)


def import_whu(root, con):
    scopes = json.loads((root / "data_external/round2/whu_scopes.json").read_text(encoding="utf-8"))
    results = []
    for scope in scopes:
        if scope["status"] != "downloaded":
            results.append({"kind": scope["kind"], "province": scope["province"], "year": scope["year"], "status": scope["status"]})
            continue
        path = root / "data_external/round2/dynamic" / Path(scope["local_path"]).name
        if hashlib.sha256(path.read_bytes()).hexdigest() != scope["sha256"]:
            raise ValueError("WHU raw file checksum changed")
        payload = json.loads(path.read_text(encoding="utf-8"))
        province, year, kind = scope["province"], scope["year"], scope["kind"]
        try:
            rows = validate_whu_payload(payload, province, year, kind)
            with con:
                doc = register(con, path, f"whu_{kind}_{province}_{year}", scope["url"], "official_university_public_query", "official_publication_commercial_review_pending",
                               json.dumps({"page_url": "https://aoff.whu.edu.cn/", "query": scope["json_body"], "excluded_tracks": "Only ordinary and Sino-foreign undergraduate records normalized; all tracks retained in raw response."}, ensure_ascii=False))
                if kind == "zsjh":
                    plans = []
                    for r in rows:
                        notes = {k: r.get(k) for k in ("bhzy", "zybz", "gkms", "sxkm", "xkkm") if r.get(k)}
                        plans.append({"province": province, "year": year, "category": r["klmc"], "batch": r.get("pcmc") or None,
                                      "institution_name": "武汉大学", "institution_code": "4142010486", "group_code": r.get("zygroup") or None,
                                      "major_code": r.get("zydm") or None, "major_name": r["zymc"], "plan_count": nonnegative_int(r["jhrs"]),
                                      "subject_requirements_raw": r.get("xkyq") or None, "tuition_raw": r.get("zyxf") or None,
                                      "duration_raw": r.get("xzmc") or None, "campus": r.get("xqlx") or None,
                                      "verification_status": "official_details_reconciled_to_subtotals", "plan_type": r["zslb"],
                                      "notes_raw": json.dumps(notes, ensure_ascii=False) if notes else None, "payload_json": json.dumps(r, ensure_ascii=False)})
                    insert_plans(con, doc, plans)
                else:
                    con.execute("DELETE FROM professional_admissions WHERE document_id=?", (doc,))
                    records = []
                    for index, r in enumerate(rows, 1):
                        records.append((doc, index, province, year, r["klmc"], r.get("pcmc") or None, "4142010486", "武汉大学", r["zslb"],
                                        r.get("zydm") or None, r["zymc"], r.get("zygroup") or None, r.get("xqlx") or None,
                                        number(r.get("zdf")), number(r.get("pjf")), number(r.get("zgf")), number(r.get("zdfwc"), True), number(r.get("zgfwc"), True),
                                        nonnegative_int(r.get("lqrs")), r.get("xkyq") or None, r.get("xzmc") or None,
                                        "official_university_published_not_outcome_probability", json.dumps(r, ensure_ascii=False)))
                    con.executemany("INSERT INTO professional_admissions VALUES (" + ",".join("?" for _ in range(23)) + ")", records)
            results.append({"kind": kind, "province": province, "year": year, "status": "imported", "rows": len(rows), "raw_rows": len(payload["list"])})
        except ValueError as exc:
            results.append({"kind": kind, "province": province, "year": year, "status": "quarantined", "error": str(exc)})
    return results


def lsu_matrix(path):
    table = next(t for t in parse_tables(path.read_text(encoding="utf-8")) if len(t) > 20 and t[0][0].startswith("专业名称"))
    columns = {index: {"浙江普通": "浙江", "内蒙": "内蒙古"}.get(label, label) for index, label in enumerate(table[0])}
    result, excluded = [], []
    for index, row in enumerate(table[1:-1], 2):
        if len(row) != len(table[0]) or nonnegative_int(row[-1]) is None:
            raise ValueError("LSU plan matrix dimensions/row total changed")
        if sum(int(v) for v in row[1:-1] if v.isdigit()) != int(row[-1]):
            raise ValueError("LSU row does not reconcile to published total")
        if ART_OR_OTHER.search(row[0]):
            excluded.append(row[0])
            continue
        for column, province in columns.items():
            if province in PROVINCES and row[column].isdigit() and int(row[column]) > 0:
                result.append({"province": province, "year": 2026, "category": "来源未分科", "institution_name": "丽水学院", "institution_code": "4133010352",
                               "major_name": row[0], "plan_count": int(row[column]), "plan_type": "省级科类待核验",
                               "verification_status": "matrix_counts_reconciled_category_not_supplied", "notes_raw": "原表按省汇总，未拆分物理/历史科类，不能直接用于可报筛选。",
                               "payload_json": json.dumps({"table_row": index, "province_column": column, "source_row": row}, ensure_ascii=False)})
    if sum(int(r[-1]) for r in table[1:-1]) != int(table[-1][-1]):
        raise ValueError("LSU overall total mismatch")
    return result, {"excluded_art_or_special_programs": excluded, "published_total": int(table[-1][-1])}


def gxust_matrix(path):
    import pdfplumber
    tables = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables.extend(page.extract_tables())
    if not tables or tables[0][0][:2] != ["序号", "专业名称"]:
        raise ValueError("GXUST matrix header missing")
    header = tables[0][0]
    result, excluded, rows = [], [], []
    totals = None
    for table in tables:
        for row in table:
            if row[0] == "合计":
                totals = row
            elif row[0] and row[0].isdigit():
                rows.append(row)
    if any(len(r) != len(header) for r in rows):
        raise ValueError("GXUST matrix width changed")
    for row in rows:
        if sum(int(v) for v in row[2:-1] if v and v.isdigit()) != int(row[-1]):
            raise ValueError("GXUST row total mismatch")
        if ART_OR_OTHER.search(row[1]):
            excluded.append(row[1])
            continue
        for column, province in enumerate(header):
            if province in PROVINCES and row[column] and row[column].isdigit() and int(row[column]) > 0:
                result.append({"province": province, "year": 2026, "category": "来源未分科", "institution_name": "广西科技大学", "institution_code": "4145010594",
                               "major_name": row[1], "plan_count": int(row[column]), "plan_type": "省级科类待核验",
                               "verification_status": "matrix_counts_reconciled_category_not_supplied", "notes_raw": "按省汇总，科类及组号未提供；须与省级计划对照。",
                               "payload_json": json.dumps({"table_row_number": row[0], "province_column": column, "source_row": row}, ensure_ascii=False)})
    if totals is None or sum(int(r[-1]) for r in rows) != int(totals[-1]):
        raise ValueError("GXUST overall plan total mismatch")
    return result, {"excluded_art_or_special_programs": excluded, "published_total": int(totals[-1])}


def wust_offerings(path):
    table = next(t for t in parse_tables(path.read_text(encoding="utf-8")) if len(t) > 20 and t[0][0] == "学院(部)")
    result = []
    for index, row in enumerate(table[1:], 2):
        if len(row) != 7 or not row[2].isdigit():
            raise ValueError("WUST program table changed")
        result.append((index, row))
    return result


def import_matrices(root, con):
    configs = [
        ("lsu_plans_2026", "https://zsw.lsu.edu.cn/2026/0616/c583a368912/page.htm", "zsw.lsu.edu.cn_2026_0616_c583a368912_page.htm", lsu_matrix),
        ("gxust_plans_2026", "https://www.gxust.edu.cn/__local/5/97/82/997B9E1EA9E6445FC596205466C_D956A348_159B9.pdf", "www.gxust.edu.cn___local_5_97_82_997B9E1EA9E6445FC596205466C_D956A348_159B9.pdf", gxust_matrix),
    ]
    result = []
    for source_id, url, filename, parse in configs:
        path = root / "data_external/round2/probes" / filename
        rows, notes = parse(path)
        with con:
            doc = register(con, path, source_id, url, "official_university_primary_document", "official_publication_commercial_review_pending", json.dumps(notes, ensure_ascii=False))
            insert_plans(con, doc, rows)
        result.append({"id": source_id, "rows": len(rows), "provinces": len({r["province"] for r in rows}), **notes})
    path = root / "data_external/round2/probes/zs.wust.edu.cn_info_1071_15291.htm"
    rows = wust_offerings(path)
    with con:
        doc = register(con, path, "wust_offerings_2026", "https://zs.wust.edu.cn/info/1071/15291.htm", "official_university_primary_document", "official_publication_commercial_review_pending", "University-wide program totals; not province-specific plans. Includes arts and sports; scope preserved in raw category.")
        con.execute("DELETE FROM institution_program_offerings WHERE document_id=?", (doc,))
        con.executemany("INSERT INTO institution_program_offerings VALUES (" + ",".join("?" for _ in range(14)) + ")", [
            (doc, index, "4142010488", "武汉科技大学", 2026, r[0], r[1], int(r[2]), r[3], r[4], r[5], r[6], "university_total_not_province_plan", json.dumps(r, ensure_ascii=False)) for index, r in rows])
    result.append({"id": "wust_offerings_2026", "programs": len(rows), "scope": "university-wide totals, not province-level plans"})
    return result


def import_batch(root: Path, db_path: Path):
    con = connect(db_path)
    try:
        whu = import_whu(root, con)
        matrices = import_matrices(root, con)
        result = {"whu_scopes": whu, "matrices": matrices, "whu_imported_scopes": sum(r["status"] == "imported" for r in whu),
                  "whu_quarantined_scopes": [r for r in whu if r["status"] != "imported"],
                  "whu_plan_rows": sum(r.get("rows", 0) for r in whu if r["kind"] == "zsjh" and r["status"] == "imported"),
                  "whu_professional_admission_rows": sum(r.get("rows", 0) for r in whu if r["kind"] == "lnfs" and r["status"] == "imported")}
        (root / "reports/round2_import.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return {k: v for k, v in result.items() if k != "whu_scopes"}
    finally:
        con.close()

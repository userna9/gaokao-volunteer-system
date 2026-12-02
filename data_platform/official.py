"""Download and parse explicitly registered official sources; never bypass access checks."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .store import connect, register

# Optional import libraries can live beside the project without changing the old app environment.
_OPTIONAL_DEPENDENCIES = Path(__file__).resolve().parent.parent / ".dependencies"
if _OPTIONAL_DEPENDENCIES.exists():
    sys.path.insert(0, str(_OPTIONAL_DEPENDENCIES))


def fetch_sources(config: Path, root: Path):
    sources = json.loads(config.read_text(encoding="utf-8"))
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    for source in sources:
        target = root / source["filename"]
        entry = dict(source)
        try:
            if not target.exists():
                parts = urllib.parse.urlsplit(source["url"])
                url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, urllib.parse.quote(parts.path, safe="/%"), parts.query, ""))
                request = urllib.request.Request(url, headers={"User-Agent": "GaokaoDataAudit/1.0; public official source verification"})
                with urllib.request.urlopen(request, timeout=35) as response:
                    body = response.read(30_000_001)
                if len(body) > 30_000_000:
                    raise ValueError("source exceeds download limit")
                if target.suffix.lower() == ".pdf" and not body.startswith(b"%PDF"):
                    raise ValueError("response is not a PDF")
                if target.suffix.lower() == ".xls" and not body.startswith(bytes.fromhex("D0CF11E0")):
                    raise ValueError("response is not an OLE Excel file")
                temporary = target.with_suffix(target.suffix + ".part")
                temporary.write_bytes(body)
                temporary.replace(target)
            entry.update(status="downloaded", local_path=str(target.resolve()), sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                         checked_at=datetime.now(timezone.utc).isoformat(), usage_status="official_publication_commercial_review_pending")
        except Exception as exc:
            entry.update(status="unavailable", error=type(exc).__name__ + ": " + str(exc)[:200])
        manifest.append(entry)
        print(json.dumps({"id": source["id"], "status": entry["status"]}, ensure_ascii=False), flush=True)
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def institution_rows(path):
    # xlrd is a read-only optional dependency. Install into .dependencies, not the bundled runtime.
    deps = Path(__file__).resolve().parent.parent / ".dependencies"
    if deps.exists():
        sys.path.insert(0, str(deps))
    import xlrd
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    rows, province = [], None
    for index in range(sheet.nrows):
        row = sheet.row_values(index)
        if row[0] and not row[1] and "（" in str(row[0]):
            province = str(row[0]).split("（")[0].removesuffix("市").removesuffix("省")
        if len(row) < 7 or not isinstance(row[0], (int, float)) or not row[1]:
            continue
        code = str(int(row[2])) if isinstance(row[2], (int, float)) else str(row[2]).strip()
        if not re.fullmatch(r"\d{10}", code):
            raise ValueError(f"invalid ministry institution code at row {index+1}")
        rows.append((code, str(row[1]).strip(), str(row[3]).strip(), str(row[4]).strip(), province,
                     str(row[5]).strip(), str(row[6]).strip() or None, index + 1))
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("duplicate ministry institution codes")
    return rows


def major_rows(path, year):
    import pdfplumber
    rows, discipline, class_code, class_name = [], None, None, None
    pending = None

    def finish():
        nonlocal pending
        if pending:
            code, text, page, disc, cls_code, cls_name = pending
            name = re.split(r"[（(]注", text)[0].strip()
            degree_match = re.search(r"(?:授予|可授)(.+?)(?:学士学位|学位)", text)
            degree = degree_match.group(1) if degree_match else None
            rows.append((code, name, disc, cls_code, cls_name, degree, None, year, page, text))
            pending = None

    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, 1):
            for line in (page.extract_text() or "").splitlines():
                line = line.strip()
                if re.fullmatch(r"[—\-]\s*\d+\s*[—\-]", line):
                    continue
                match = re.match(r"^\d{2}\s+学科门类[：:]\s*(.+)", line)
                if match:
                    finish()
                    discipline, class_code, class_name = match.group(1), None, None
                    continue
                match = re.match(r"^(\d{4})\s+(.+类)$", line)
                if match:
                    finish()
                    class_code, class_name = match.groups()
                    continue
                match = re.match(r"^(\d{6,7}(?:TK|T|K)?)\s+(.+)$", line)
                if match:
                    finish()
                    pending = [match.group(1), match.group(2), page_number, discipline, class_code, class_name]
                elif pending and line:
                    pending[1] += line
        finish()
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("duplicate major codes")
    if len(rows) < 800 or any(not r[1] or not r[2] for r in rows):
        raise ValueError("incomplete major catalog extraction")
    return rows


def parse_segment_text(text, max_score):
    """Parse rows from text-based score tables, retaining suppressed top ranges."""
    rows = []
    for line in text.splitlines():
        top = re.fullmatch(r"\s*(\d{1,3})\s*↑\s*(\d+)\s*", line)
        if top:
            rows.append((int(top[1]), max_score, int(top[2]), int(top[2])))
            continue
        # Official PDFs contain repeated Chinese watermark characters between numeric cells.
        numeric = re.sub(r"[^\d\s\-~～→至及以上分,，]", "", line).strip().replace(",", "").replace("，", "")
        match = re.fullmatch(r"(\d{1,3})(\s*(?:-|~|～|→|至)\s*(\d{1,3})|分?(?:及)?以上)?\s+(\d+)\s+(\d+)", numeric)
        if not match:
            # Some text engines place 2-3 independent triplets on a single line.
            cells = numeric.split()
            if len(cells) >= 6 and len(cells) % 3 == 0 and all(x.isdigit() for x in cells):
                candidates = [(int(cells[i]), int(cells[i]), int(cells[i+1]), int(cells[i+2])) for i in range(0, len(cells), 3)]
                rows.extend(r for r in candidates if 0 <= r[0] <= max_score and r[2] <= r[3])
            continue
        first, suffix, last, count, cumulative = match.groups()
        low = int(first)
        high = int(last) if last else max_score if suffix and "以上" in suffix else low
        low, high = min(low, high), max(low, high)
        if 0 <= low <= high <= max_score and int(count) <= int(cumulative):
            rows.append((low, high, int(count), int(cumulative)))
    return rows


def validate_segments(rows):
    ordered = sorted(rows, key=lambda r: r[0], reverse=True)
    if len(ordered) < 20:
        raise ValueError("too few score rows; source requires another parser")
    if len({(r[0], r[1]) for r in ordered}) != len(ordered):
        raise ValueError("duplicate score segments")
    previous = None
    for row in ordered:
        low, high, count, cumulative = row[:4]
        if previous:
            if high >= previous[0]:
                raise ValueError("overlapping score ranges")
            if cumulative - previous[3] != count:
                raise ValueError(f"cumulative count reconciliation failed at score {low}")
        previous = row
    return ordered


def segment_rows(path, max_score):
    from pypdf import PdfReader
    rows = []
    reader = PdfReader(path)
    for page_number, page in enumerate(reader.pages, 1):
        rows.extend((*row, page_number) for row in parse_segment_text(page.extract_text() or "", max_score))
    return validate_segments(rows)


def shandong_segments(path):
    deps = Path(__file__).resolve().parent.parent / ".dependencies"
    if deps.exists():
        sys.path.insert(0, str(deps))
    import xlrd
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    if sheet.cell_value(1, 1) != "全体":
        raise ValueError("Shandong all-candidate column is no longer at expected position")
    rows = []
    for index in range(3, sheet.nrows):
        values = sheet.row_values(index)
        if isinstance(values[0], (int, float)) and isinstance(values[1], (int, float)) and isinstance(values[2], (int, float)):
            rows.append((int(values[0]), int(values[0]), int(values[1]), int(values[2]), None))
    return validate_segments(rows)


def guangxi_segments(path):
    from .html_tables import parse_tables
    from .public_fetch import decode_text
    tables = parse_tables(decode_text(Path(path).read_bytes()))
    table = next(t for t in tables if len(t) > 100 and any(r[:3] == ["总分", "人数", "累计人数"] for r in t))
    rows = []
    for row in table:
        if len(row) == 4 and all(v.isdigit() for v in row):
            score, count, cumulative, first_rank = map(int, row)
            if first_rank != cumulative - count + 1:
                raise ValueError("Guangxi published rank interval does not reconcile")
            rows.append((score, score, count, cumulative, None))
    return validate_segments(rows)


def hunan_segments(path):
    from .html_tables import parse_tables
    from .public_fetch import decode_text
    table = next(t for t in parse_tables(decode_text(Path(path).read_bytes()))
                 if any(r == ["档分", "本段人数", "累计人数"] for r in t))
    rows = []
    for row in table:
        if len(row) != 3 or not row[1].isdigit() or not row[2].isdigit():
            continue
        score, count, cumulative = row[0], int(row[1]), int(row[2])
        if score.isdigit():
            rows.append((int(score), int(score), count, cumulative, None))
        elif re.fullmatch(r"\d+以下", score):
            # 100 is separately published; this merged bucket is strictly below 100.
            upper = int(score.removesuffix("以下"))
            if not any(r[0] == upper and r[1] == upper for r in rows):
                raise ValueError("Hunan lower boundary is ambiguous")
            rows.append((0, upper - 1, count, cumulative, None))
        else:
            raise ValueError("unrecognized Hunan score interval")
    # The official HTML omits the very top bucket. Preserve cumulative ranks,
    # but do not invent a score threshold for those unpublished candidates.
    return validate_segments(rows)


def heilongjiang_segments(path):
    import xlrd
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    if sheet.row_values(2) != ["分段", "分段人数", "累计人数"]:
        raise ValueError("Heilongjiang score header changed")
    rows = []
    for index in range(3, sheet.nrows):
        score, count, cumulative = sheet.row_values(index)
        if isinstance(count, str) and count == "略":
            continue  # Below 150 is not published; no fabricated counts.
        if not all(isinstance(v, (int, float)) and v >= 0 and int(v) == v for v in (count, cumulative)):
            raise ValueError("invalid Heilongjiang population counts")
        if isinstance(score, str):
            match = re.fullmatch(r"(\d+)以上", score.strip())
            if not match:
                raise ValueError("unknown Heilongjiang merged interval")
            low, high = int(match[1]), 750
        elif isinstance(score, (int, float)) and int(score) == score:
            low = high = int(score)
        else:
            raise ValueError("invalid Heilongjiang score")
        rows.append((low, high, int(count), int(cumulative), None))
    return validate_segments(rows)


def hust_plan_rows(path, allowed_years):
    # Decode the website's public JSON literal as data; never execute remote JavaScript.
    text = Path(path).read_text(encoding="utf-8-sig")
    match = re.search(r"var\s+year_listObject\s*=\s*", text)
    if not match:
        raise ValueError("HUST public plan JSON missing")
    obj, _ = json.JSONDecoder().raw_decode(text[match.end():])
    rows, excluded = [], 0
    for year, observations in obj.items():
        if int(year) not in allowed_years:
            continue
        for row in observations:
            # Preserve special-track admissions separately; do not mix with general undergraduate plans.
            if row.get("JHLBMC") not in ("普通类", "中外合作办学"):
                excluded += 1
                continue
            count = int(row["ZSJHS"])
            if count < 0 or int(row["NF"]) != int(year) or not row.get("SYSSMC") or not row.get("ZSZYMC"):
                raise ValueError("invalid HUST plan record")
            rows.append((row["SYSSMC"], int(year), row["KLMC"], row.get("PCMC") or None, row.get("ZSZYDM") or None,
                         row["ZSZYMC"], count, row.get("SFBZ") or None, row.get("XZMC") or None,
                         row.get("BZ") or None, row["JHLBMC"], json.dumps(row, ensure_ascii=False)))
    if not rows or len({r[0] for r in rows}) != 31:
        raise ValueError("HUST expected nationwide province coverage missing")
    return rows, excluded


def import_official(manifest_path: Path, db_path: Path):
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    result = []
    con = connect(db_path)
    try:
        for source in entries:
            if source.get("status") != "downloaded":
                result.append({"id": source["id"], "status": "not_downloaded"})
                continue
            try:
                path = Path(source["local_path"])
                if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
                    raise ValueError("source checksum changed")
                with con:
                    doc = register(con, path, source["id"], source["url"], "official_primary_document", source["usage_status"],
                                   "Structured extraction with source checks; commercial eligibility and completeness evaluated separately.")
                    if source["kind"] == "institutions":
                        rows = institution_rows(path)
                        undergraduate = sum(r[5] == "本科" for r in rows)
                        if len(rows) != source["expected_rows"] or undergraduate != source["expected_undergraduate"]:
                            raise ValueError("institution totals disagree with official release")
                        con.execute("DELETE FROM institutions WHERE document_id=?", (doc,))
                        con.executemany("INSERT INTO institutions VALUES (" + ",".join("?" for _ in range(9)) + ")", [(doc, *r) for r in rows])
                        extra = {"undergraduate": undergraduate}
                    elif source["kind"] == "majors":
                        rows = major_rows(path, source["year"])
                        con.execute("DELETE FROM undergraduate_majors WHERE document_id=?", (doc,))
                        con.executemany("INSERT INTO undergraduate_majors VALUES (" + ",".join("?" for _ in range(11)) + ")", [(doc, *r) for r in rows])
                        extra = {"disciplines": sorted({r[2] for r in rows})}
                    elif source["kind"] == "score_segments":
                        if source.get("parser") == "shandong_xls":
                            rows = shandong_segments(path)
                        elif source.get("parser") == "guangxi_html":
                            rows = guangxi_segments(path)
                        elif source.get("parser") == "hunan_html":
                            rows = hunan_segments(path)
                        elif source.get("parser") == "heilongjiang_xls":
                            rows = heilongjiang_segments(path)
                        else:
                            rows = segment_rows(path, source["max_score"])
                        con.execute("DELETE FROM official_score_segments WHERE document_id=?", (doc,))
                        con.executemany("INSERT INTO official_score_segments VALUES (" + ",".join("?" for _ in range(11)) + ")", [
                            (doc, source["province"], source["year"], source["category"], source["score_basis"], *r[:4], r[4], "arithmetic_validated") for r in rows])
                        extra = {"score_min": min(r[0] for r in rows), "score_max": max(r[1] for r in rows), "last_cumulative": rows[-1][3]}
                    elif source["kind"] == "enrollment_plans":
                        rows, excluded = hust_plan_rows(path, source["years"])
                        con.execute("DELETE FROM enrollment_plans WHERE document_id=?", (doc,))
                        entries = []
                        for index, row in enumerate(rows, 1):
                            province, year, category, batch, code, name, count, tuition, duration, remarks, plan_type, payload = row
                            entries.append((doc, index, province, year, category, batch, source["institution_name"], source["institution_code"],
                                            None, code, name, count, None, tuition, duration, None, None, "official_source_parsed_partial_fields", plan_type, payload, remarks))
                        con.executemany("INSERT INTO enrollment_plans VALUES (" + ",".join("?" for _ in range(21)) + ")", entries)
                        extra = {"institution": source["institution_name"], "provinces": len({r[0] for r in rows}), "years": sorted({r[1] for r in rows}), "excluded_special_track_rows": excluded,
                                 "limitation": "Only this university. Group codes, complete subject/restriction/tuition/campus fields are not supplied by this page. National scope is not national completeness."}
                    else:
                        raise ValueError("unsupported official source kind")
                result.append({"id": source["id"], "status": "imported", "rows": len(rows), **extra})
            except Exception as exc:
                result.append({"id": source["id"], "status": "needs_parser_review", "error": type(exc).__name__ + ": " + str(exc)[:200]})
    finally:
        con.close()
    return result

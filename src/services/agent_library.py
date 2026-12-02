"""Find and extract limited excerpts from public admissions documents."""
from __future__ import annotations

import csv
import re
import time
import unicodedata
from pathlib import Path

from fastapi import HTTPException
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.crud.library_documents import catalog, document

MAX_FILE_BYTES = 12 * 1024 * 1024
MAX_PAGE_BYTES = 4 * 1024 * 1024
MAX_PDF_PAGES = 30
MAX_PDF_EXCERPTS = 3
MAX_CSV_ROWS = 6
DOCUMENT_SECONDS = 6
METADATA_FIELDS = ('id', 'title', 'province', 'year', 'track', 'kind', 'format', 'pages', 'rows', 'source_note')


def _normalize(value: str) -> str:
    return unicodedata.normalize('NFKC', value).casefold()


def _matching_patterns(keywords: list[str]) -> list[re.Pattern[str]]:
    patterns = []
    for term in keywords:
        normalized = _normalize(term)
        pattern = re.escape(normalized)
        if normalized.isdecimal():
            pattern = rf'(?<!\d){pattern}(?!\d)'
        patterns.append(re.compile(pattern))
    return patterns


def _metadata(item):
    return {name: item.get(name) for name in METADATA_FIELDS}


def search_documents(*, keywords, province, year, track, kind, format):
    patterns = _matching_patterns(keywords)
    items = []
    for item in catalog():
        if province and item['province'] != province:
            continue
        if year is not None and item['year'] != year:
            continue
        if track and _normalize(track).removesuffix('类') not in _normalize(item.get('track') or ''):
            continue
        if kind and kind not in item['kind']:
            continue
        if format and item['format'] != format:
            continue
        searchable = _normalize(' '.join(str(item.get(key) or '') for key in ('title', 'school', 'province', 'year', 'track', 'kind')))
        if all(pattern.search(searchable) for pattern in patterns):
            items.append(_metadata(item))

    note = '仅检索资料目录。涉及文件中的具体条目，请读取对应原件。'
    result = {'items': items[:6], 'total': len(items), 'note': note}
    if len(items) == 1:
        item = items[0]
        return result, {'title': item['title'], 'url': f"/api/library/documents/{item['id']}/file", 'note': note}
    return result, {'title': '高考资料库目录', 'url': '#library', 'note': note} if items else None


def _pdf_excerpts(path: Path, start_page: int, patterns: list[re.Pattern[str]], deadline: float):
    excerpts = []
    skipped_pages = 0
    with path.open('rb') as file:
        pages = PdfReader(file).pages
        total_pages = len(pages)
        if start_page > total_pages:
            raise HTTPException(422, f'原件只有 {total_pages} 页，请查询有效页码。')
        next_page = start_page
        max_pages = MAX_PDF_PAGES if patterns else MAX_PDF_EXCERPTS
        for number in range(start_page, min(total_pages + 1, start_page + max_pages)):
            if time.monotonic() >= deadline or len(excerpts) >= MAX_PDF_EXCERPTS:
                break
            next_page = number + 1
            page = pages[number - 1]
            contents = page.get_contents()
            if contents is None or len(contents.get_data()) > MAX_PAGE_BYTES:
                skipped_pages += 1
                continue
            # Leave the column spacing in place so the excerpt retains blank cells.
            raw_text = page.extract_text(extraction_mode='layout', layout_mode_space_vertically=False)
            text = unicodedata.normalize('NFKC', raw_text).rstrip()
            if not text.strip():
                skipped_pages += 1
                continue
            folded = text.casefold()
            matches = [pattern.search(folded) for pattern in patterns]
            if any(match is None for match in matches):
                continue
            anchor = max((match.start() for match in matches if match), default=0)
            offset = 0 if anchor < 800 else text.rfind('\n', 0, anchor - 180) + 1
            excerpt = text[offset:offset + 1150]
            if offset >= 500:
                excerpt = text[:400].rsplit('\n', 1)[0] + '\n[…省略…]\n' + excerpt
            excerpts.append({'page': number, 'text': excerpt})
    return {
        'excerpts': excerpts,
        'pages_checked': [start_page, next_page - 1] if next_page > start_page else [],
        'pages_skipped': skipped_pages,
        'total_pages': total_pages,
        'next_page': next_page if next_page <= total_pages else None,
    }


def _csv_excerpts(path: Path, patterns: list[re.Pattern[str]], deadline: float):
    rows = []
    checked = 0
    complete = True
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.reader(file)
        headers = [cell[:80] for cell in next(reader, [])[:24]]
        for number, values in enumerate(reader, start=2):
            if time.monotonic() >= deadline or len(rows) == MAX_CSV_ROWS:
                complete = False
                break
            checked += 1
            searchable = _normalize(' '.join(values))
            if all(pattern.search(searchable) for pattern in patterns):
                rows.append({'row': number, 'values': [cell[:100] for cell in values[:24]]})
    return {'headers': headers, 'rows': rows, 'rows_checked': checked, 'fully_scanned': complete}


def read_document(*, document_id, keywords, start_page):
    item, path = document(document_id)
    patterns = _matching_patterns(keywords)
    deadline = time.monotonic() + DOCUMENT_SECONDS
    url = f'/api/library/documents/{document_id}/file'
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise HTTPException(422, '原件较大，请打开原文件核对。')
        if item['format'] == 'PDF':
            content = _pdf_excerpts(path, start_page, patterns, deadline)
            note = 'PDF 文本摘录，表格列可能错位，具体数值请对照原页。扫描页无法从文本层读取。'
            if content['excerpts']:
                page_numbers = '、'.join(str(excerpt['page']) for excerpt in content['excerpts'])
                note = f'第 {page_numbers} 页。' + note
                url += f"#page={content['excerpts'][0]['page']}"
        elif item['format'] == 'CSV':
            content = _csv_excerpts(path, patterns, deadline)
            note = 'CSV 原表匹配行，按返回的表头核对列含义。'
        else:
            raise HTTPException(422, '该文件格式暂不支持提取，请打开原件核对。')
    except (OSError, UnicodeError, csv.Error, PdfReadError, ValueError, RecursionError):
        content = {'unavailable': True}
        note = '原件暂时无法提取可读文本，请打开文件核对。'
    return {'document': _metadata(item), **content, 'note': note}, {'title': item['title'], 'url': url, 'note': note}

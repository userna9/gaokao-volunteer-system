"""Normalize the reviewed Beijing, Jiangxi, Jilin and Tianjin rank releases."""
from pathlib import Path
import json
import re

import pymupdf
from pypdf import PdfReader

from data_platform.official import segment_rows, validate_segments


ROOT = Path('data_external/official_backfill_20261202_followup')


def beijing(path):
    ranges = segment_rows(path, 750)
    if len(ranges) != 341 or ranges[0][:4] != (692, 750, 111, 111):
        raise ValueError('北京原表区间或最高分档不符')
    singles = [ranges[0], *(row for row in ranges[1:] if row[0] == row[1])]
    if len(singles) != 313 or singles[-1][:4] != (380, 380, 100, 65892):
        raise ValueError('北京最低单列分数档不符')
    return [[low, count, cumulative] for low, _, count, cumulative, _ in singles]


def jiangxi(path):
    rows = segment_rows(path, 750)
    if rows[0][1] != 750 or any(low != high for low, high, *_ in rows[1:]):
        raise ValueError('江西原表的单分范围不符')
    return [[low, count, cumulative] for low, _, count, cumulative, _ in rows]


def tianjin(path):
    reader = PdfReader(path)
    top = re.search(r'^680\s+及以上\s+656\s+656$', reader.pages[0].extract_text(), re.M)
    if len(reader.pages) != 2 or not top:
        raise ValueError('天津原表合并最高分档不符')
    remaining = segment_rows(path, 750)
    rows = validate_segments([(680, 750, 656, 656, 1), *remaining])
    if len(rows) != 381 or rows[-1][:4] != (300, 300, 35, 71938):
        raise ValueError('天津低分段或行数不符')
    return [[low, count, cumulative] for low, _, count, cumulative, _ in rows]


def jilin(path, track):
    header = ['分数', *(f'+{offset}' for offset in range(9, -1, -1))]
    rows = []
    with pymupdf.open(path) as document:
        title = re.sub(r'\s+', '', document[0].get_text())
        if len(document) != 3 or f'考试{track}-普通1分段表' not in title:
            raise ValueError('吉林原表的科类不符')
        for page in document:
            tables = page.find_tables().tables
            if len(tables) != 1:
                raise ValueError('吉林每页应为一张表')
            actual_header, *table = tables[0].extract()
            if actual_header != header:
                raise ValueError('吉林分数加数的表头不符')
            for base, *counts in table:
                for offset, cell in zip(range(9, -1, -1), counts, strict=True):
                    if cell:
                        score, cumulative = int(base) + offset, int(cell)
                        previous = rows[-1][2] if rows else 0
                        if rows and (score != rows[-1][0] - 1 or cumulative < previous):
                            raise ValueError('吉林累计人数或分数连续性不符')
                        rows.append([score, cumulative - previous, cumulative])
    if not rows or rows[0][2] != 11 or rows[-1][0] != 0:
        raise ValueError('吉林分数范围不符')
    return rows


def main():
    readers = {
        'beijing-2026': beijing,
        'jiangxi-h-2025': jiangxi,
        'jiangxi-p-2025': jiangxi,
        'tianjin-2025': tianjin,
        'jilin-h-2025': lambda path: jilin(path, '历史'),
        'jilin-p-2025': lambda path: jilin(path, '物理'),
    }
    for name, reader in readers.items():
        rows = reader(ROOT / f'{name}.pdf')
        (ROOT / f'{name}.json').write_text(json.dumps(rows) + '\n', encoding='utf-8')
        print(name, len(rows), rows[0], rows[-1])


if __name__ == '__main__':
    main()

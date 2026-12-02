"""Build the read-only Fujian catalog from reviewed official publications."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import sqlite3
from statistics import mean


XMU = 'https://zs.xmu.edu.cn/zsdt/info/1021/1051.htm'
FZU = 'https://zsks2.fzu.edu.cn/linianluqu/'
ZHICHENG = 'https://zsb.fdzcxy.edu.cn/article/1709.html'
FJBU = 'https://zsb.fjbu.edu.cn/info/1121/7811.htm'
JMU = {
    2024: 'https://zsb.jmu.edu.cn/info/1052/7205.htm',
    2025: 'https://zsb.jmu.edu.cn/info/1052/8805.htm',
}
CHARTERS = {
    '厦门大学': 'https://zs.xmu.edu.cn/info/1042/36352.htm',
    '福州大学': 'https://zsks.fzu.edu.cn/info/1067/2632.htm',
    '福州大学至诚学院': 'https://zsb.fdzcxy.edu.cn/article/1699.html',
    '集美大学': 'https://zsb.jmu.edu.cn/info/1673/9545.htm',
}
FILING = {
    (2026, '物理'): 'https://www.eeafj.cn/gkptgkgsgg/20260725/14750.html',
    (2026, '历史'): 'https://www.eeafj.cn/gkptgkgsgg/20260725/14749.html',
    (2025, '物理'): 'https://www.eeafj.cn/gkptgkgsgg/20250726/14165.html',
    (2025, '历史'): 'https://www.eeafj.cn/gkptgkgsgg/20250726/14164.html',
    (2024, '物理'): 'https://www.eeafj.cn/gkptgkgsgg/20240726/13557.html',
    (2024, '历史'): 'https://www.eeafj.cn/gkptgkgsgg/20240726/13541.html',
}
RANK = {
    (2026, '物理'): 'https://www.eeafj.cn/gkptgkgsgg/20260625/14699.html',
    (2026, '历史'): 'https://www.eeafj.cn/gkptgkgsgg/20260625/14698.html',
    (2025, '物理'): 'https://www.eeafj.cn/gkptgkgsgg/20250625/14056.html',
    (2025, '历史'): 'https://www.eeafj.cn/gkptgkgsgg/20250625/14055.html',
    (2024, '物理'): 'https://www.eeafj.cn/gkptgkgsgg/20240625/13485.html',
    (2024, '历史'): 'https://www.eeafj.cn/gkptgkgsgg/20240625/13486.html',
}


def plan_lines(page, fitz):
    spans = [span for block in page.get_text(
        'dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']
        for line in block['lines'] if line['dir'] == (1.0, 0.0)
        for span in line['spans'] if 7.5 < span['size'] < 10 and span['text'].strip()]
    header = {}
    for span in sorted(spans, key=lambda item: item['origin'][1]):
        header.setdefault(span['text'], span['origin'])
    anchor, top = header['院校']
    columns = [anchor - 6, header['专业'][0] - 5, anchor + 56, header['学制'][0] - 7,
               header['计划'][0] - 13, header['收费'][0] - 12, anchor + 293, anchor + 480]
    lines = []
    for span in sorted(spans, key=lambda span: span['origin'][1]):
        x, y = span['origin']
        if not (top + 15 < y < 768 and columns[0] <= x < columns[-1]):
            continue
        if not lines or y - lines[-1][0] > 2.3:
            lines.append((y, []))
        lines[-1][1].append((x, span['text']))
    for _, line in lines:
        slices = [''.join(t for x, t in sorted(line) if a <= x < b).strip()
                  for a, b in zip(columns, columns[1:])]
        numbers = [text.strip() for x, text in line
                   if columns[4] <= x < columns[5] and text.strip().isdecimal()]
        if numbers:
            slices[4] = numbers[-1]
        yield slices


def parse_plan(path, track):
    import pymupdf

    groups, majors = [], []
    school = charter_index = None
    group = major = None
    with pymupdf.open(path) as document:
        for page_no, page in enumerate(document, 1):
            for a, b, c, duration, count, fee, remark in plan_lines(page, pymupdf):
                text = a + b + c + duration + count + fee + remark
                group_match = re.match(r'^(\d{4})专业组[:：](\d{3})[（(]([^）)]+)[）)]', text.replace(' ', ''))
                charter = re.match(r'招生章程网址[:：](.*)', a + b + c + duration)
                if charter:
                    charter_index = charter[1].strip()
                elif group_match:
                    school_code, group_code, requirement = group_match.groups()
                    if not school or not count.isdecimal():
                        raise ValueError((path, page_no, school, text))
                    group = [track, school_code, group_code, school, requirement, int(count),
                             charter_index, page_no]
                    groups.append(group)
                    major = None
                elif a and re.search(r'[\u4e00-\u9fff]', a) and count.isdecimal():
                    school = a + b + c + duration
                    charter_index = major = None
                elif re.fullmatch(r'[0-9A-Z]{3}', b) and not a and b != 'PDF':
                    if group is None:
                        raise ValueError((path, page_no, text))
                    major = [*group[:3], b, c, duration, int(count) if count.isdecimal() else None,
                             fee, remark, page_no]
                    majors.append(major)
                elif major and not (a or b):
                    major[4] += c
                    major[8] += remark

    totals = defaultdict(int)
    for row in majors:
        if not row[4] or row[6] is None:
            raise ValueError((path, 'invalid major', row))
        totals[tuple(row[:3])] += row[6]
    for row in groups:
        if totals[tuple(row[:3])] != row[5]:
            raise ValueError((path, 'headcount mismatch', row, totals[tuple(row[:3])]))
    return groups, majors


def recognized(path):
    result = json.loads(path.read_text(encoding='utf-8'))
    return [(mean(p[0] for p in box), mean(p[1] for p in box), text.strip(), confidence)
            for box, text, confidence in result]


def rank_panels(path):
    centers = (454, 615, 780, 1065, 1225, 1390, 1675, 1830, 1995)
    panels = [[] for _ in range(3)]
    for x, y, text, _ in sorted(recognized(path), key=lambda item: item[1]):
        if not (310 < y < 3185):
            continue
        column = min(range(len(centers)), key=lambda i: abs(x - centers[i]))
        if abs(x - centers[column]) > 70:
            continue
        rows = panels[column // 3]
        if not rows or y - rows[-1][0] > 23:
            rows.append((y, ['', '', '']))
        rows[-1][1][column % 3] = text
    return panels


def parse_rank(directory, year, track):
    ident = RANK[year, track].rsplit('/', 1)[-1].split('.')[0]
    result = []
    for path in sorted(directory.glob(f'{ident}-*.ocr.json')):
        for panel in rank_panels(path):
            for y, cells in panel:
                # Confirmed visually against the 2024 history image, page 1.
                if path.name == '13486-001.ocr.json' and cells == ['657', '', '27']:
                    cells[1] = '1'
                if all(value.isascii() and value.isdecimal() for value in cells):
                    result.append((*map(int, cells), path.name, round(y)))
                elif cells[0].isdecimal() or cells[1].isdecimal() or cells[2].isdecimal():
                    raise ValueError((year, track, 'incomplete', path.name, round(y), cells))
    if not result or result[0][0] < 650 or result[-1][0] != (200 if year == 2024 else 215):
        raise ValueError((year, track, 'missing rank pages'))
    for (last_score, _, last_cum, *_), (score, count, cumulative, path, y) in zip(result, result[1:]):
        if not (0 < count <= cumulative and score < last_score and last_cum + count == cumulative):
            raise ValueError((year, track, 'inconsistent', last_score, last_cum, score, count, cumulative, path, y))
    return result


def html_rows(path, table=0):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(path.read_bytes(), 'html.parser')
    carried = {}
    for tr in soup.select('table')[table].select('tr'):
        row = {}
        for column, (value, remaining) in list(carried.items()):
            row[column] = value
            if remaining == 1:
                del carried[column]
            else:
                carried[column] = (value, remaining - 1)
        column = 0
        for cell in tr.find_all(['th', 'td'], recursive=False):
            while column in row:
                column += 1
            for _ in range(int(cell.get('colspan', 1))):
                value = cell.get_text(' ', strip=True)
                row[column] = value
                if (height := int(cell.get('rowspan', 1))) > 1:
                    carried[column] = (value, height - 1)
                column += 1
        yield [row[k] for k in sorted(row)]


def professional_results(directory):
    for row in html_rows(directory / 'xmu.html', table=1):
        if len(row) != 14 or row[1] not in ('物理类', '历史类'):
            continue
        category, track, elective, name, _ = row[:5]
        # The same publication also has early and special admissions in other categories.
        if not any(x in category for x in ('普通类', '马来西亚', '面向全省', '面向厦门', '面向漳州')):
            continue
        for year, i in [(2025, 5), (2024, 9)]:
            high, _, low, rank = row[i:i+4]
            if low.isdecimal() and high.isdecimal():
                yield (year, track[:2], '厦门大学', category, elective, name, None, int(high), int(low),
                       int(rank) if rank.isdecimal() else None, XMU)

    for year in (2024, 2025):
        for page in range(1, 10):
            url = f'{FZU}?zssf-3,zsnf-{2026-year},p-{page}'
            for row in html_rows(directory / f'fzu-{year}-{page}.html'):
                if (len(row) == 11 and row[:3] == [str(year), '福建省', '普通类']
                        and row[3] in ('物理', '历史')):
                    yield (year, row[3], '福州大学', row[2], row[4], row[5], int(row[6]),
                           int(float(row[7])), int(float(row[8])), None, url)

    for batch, track, group, name, high, low in html_rows(directory / 'zhicheng.html'):
        if batch == '普通类本科批' and track in ('物理科目组', '历史科目组'):
            yield (2026, track[:2], '福州大学至诚学院', batch, group, name, None, int(high), int(low), None, ZHICHENG)

    for year, url in JMU.items():
        for row in html_rows(directory / f'jmu{year % 100}.html'):
            if len(row) != 10:
                continue
            province, batch, track, name, count, high, low, _, rank, _ = row
            if (province in ('福建', '福建省') and batch.startswith(('本科批', '普通类本科批'))
                    and track in ('物理类', '历史类')):
                yield (year, track[:2], '集美大学', batch, None, name, int(count), int(high), int(low),
                       int(rank) if rank.isdecimal() else None, url)

    import pymupdf

    with pymupdf.open(directory / 'fjbu26.pdf') as document:
        seq = 0
        for page in document:
            table, = page.find_tables().tables
            for row in table.extract()[1:]:
                number, name, group, _, admitted, high, low, _, _, _ = row
                if int(number) != seq + 1 or not group.startswith(('历史+', '物理+')):
                    raise ValueError(('Unexpected 福建商学院 row', row))
                seq += 1
                if name == '数据科学与大数据技术（闽台合作':
                    name += '）'
                yield (2026, group[:2], '福建商学院', '普通类本科批', group, name, int(admitted),
                       int(high), int(low), None, FJBU)
        if seq != 76:
            raise ValueError(('Unexpected 福建商学院 row count', seq))


SCHEMA = """
CREATE TABLE plan_group(
    track TEXT, school_code TEXT, group_code TEXT, school TEXT, elective TEXT,
    plan_count INTEGER, charter_index TEXT, page INTEGER,
    PRIMARY KEY(track, school_code, group_code)
) WITHOUT ROWID;
CREATE TABLE plan_major(
    track TEXT, school_code TEXT, group_code TEXT, major_code TEXT, major TEXT, duration TEXT,
    plan_count INTEGER, tuition TEXT, remark TEXT, page INTEGER,
    PRIMARY KEY(track, school_code, group_code, major_code)
) WITHOUT ROWID;
CREATE TABLE rank(
    year INTEGER, track TEXT, score INTEGER, seg INTEGER, cum INTEGER, url TEXT, page INTEGER,
    PRIMARY KEY(year, track, score)
) WITHOUT ROWID;
CREATE TABLE filing(
    year INTEGER, track TEXT, school_code TEXT, group_code TEXT, school TEXT, elective TEXT,
    min_score INTEGER, page INTEGER, url TEXT, origin TEXT,
    PRIMARY KEY(year, track, school_code, group_code)
) WITHOUT ROWID;
CREATE TABLE filing_scope(
    year INTEGER, track TEXT, url TEXT, read_pages INTEGER, published_pages INTEGER,
    PRIMARY KEY(year, track)
) WITHOUT ROWID;
CREATE TABLE professional(
    year INTEGER, track TEXT, school TEXT, category TEXT, elective TEXT,
    major TEXT, admitted INTEGER, max_score INTEGER, min_score INTEGER, min_rank INTEGER,
    url TEXT
);
CREATE INDEX professional_scope ON professional(year, track, school);
CREATE TABLE charter(school TEXT PRIMARY KEY, url TEXT NOT NULL, rules TEXT NOT NULL);
"""


def build(directory, output):
    temp = output.with_suffix('.tmp')
    if temp.exists():
        raise FileExistsError(temp)
    with sqlite3.connect(temp) as con:
        con.executescript(SCHEMA)
        for slug, track in [('physics', '物理'), ('history', '历史')]:
            groups, majors = parse_plan(directory / f'{slug}-plain.pdf', track)
            con.executemany('INSERT INTO plan_group VALUES (?,?,?,?,?,?,?,?)', groups)
            con.executemany('INSERT INTO plan_major VALUES (?,?,?,?,?,?,?,?,?,?)', majors)
        for (year, track), url in RANK.items():
            ranks = parse_rank(directory, year, track)
            con.executemany('INSERT INTO rank VALUES (?,?,?,?,?,?,?)', [
                (year, track, score, seg, cum, url, int(file.split('-')[1].split('.')[0]))
                for score, seg, cum, file, _ in ranks])
        with (directory / 'filings-reviewed.csv').open(encoding='utf-8-sig', newline='') as file:
            con.executemany('INSERT INTO filing VALUES (?,?,?,?,?,?,?,?,?,?)', csv.reader(file))
        audit = json.loads((directory / 'filing-audit.json').read_text(encoding='utf-8'))
        for (year, track), url in FILING.items():
            prefix = ('physics' if track == '物理' else 'history') if year == 2026 else url.rsplit('/', 1)[-1][:-5]
            scope = audit['scopes'][prefix]
            con.execute('INSERT INTO filing_scope VALUES (?,?,?,?,?)',
                        (year, track, url, scope['available_pages'], scope['expected_pages']))
        records = list(dict.fromkeys(professional_results(directory)))
        con.executemany('INSERT INTO professional VALUES (?,?,?,?,?,?,?,?,?,?,?)', records)
        charter_rules = {
            '厦门大学': '章程第23条提示马来西亚分校和创意与创新学院有英语教学要求。第24条及体检附件列出专业体检限制，例如色弱考生不能录取到医学类各专业、化学类、药学、考古学及海洋科学等。具体专业和附属简章见原文。',
            '福州大学': '章程第10条规定英语专业只招英语语种考生。第12条及体检附件列出各专业限制，例如生物医学工程、临床医学、药学不录取色弱考生。色盲限制还涉及应用物理学、矿物加工工程、资源勘查工程等。完整清单见原文。',
            '福州大学至诚学院': '章程第16条规定英语专业只招高考外语科目为英语的考生。第17条规定色弱考生不能录取到应用化学、化学工程与工艺、食品科学与工程、环境工程，色盲限制还包括产品设计。',
            '集美大学': '填报时扫描核对招生网公布的 2026 年章程原件，并结合具体专业在省计划中列出的要求。',
        }
        con.executemany('INSERT INTO charter VALUES (?,?,?)',
                        [(school, url, charter_rules[school]) for school, url in CHARTERS.items()])
        if con.execute('PRAGMA integrity_check').fetchone() != ('ok',):
            raise ValueError('Catalog integrity check failed')
    con.close()
    temp.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('output', type=Path, nargs='?')
    args = parser.parse_args()
    if str(args.output) == 'inspect-rank':
        for year, track in RANK:
            rows = parse_rank(args.inputs, year, track)
            print(year, track, len(rows), rows[:1], rows[-1:])
    elif args.output:
        build(args.inputs, args.output)
    else:
        for slug, track in [('physics', '物理'), ('history', '历史')]:
            groups, majors = parse_plan(args.inputs / f'{slug}-plain.pdf', track)
            print(track, len(groups), len(majors), sum(row[5] for row in groups))


if __name__ == '__main__':
    main()

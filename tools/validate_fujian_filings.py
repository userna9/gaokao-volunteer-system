"""Validate and export ordinary initial filing scores from the OCR cache."""
import argparse
import csv
import json
from pathlib import Path
import re
from statistics import mean
import unicodedata

from build_fujian_admissions import FILING, parse_plan


SCOPES = {
    'physics': (2026, '物理', 117), 'history': (2026, '历史', 48),
    '14165': (2025, '物理', 85), '14164': (2025, '历史', 41),
    '13557': (2024, '物理', 86), '13541': (2024, '历史', 42),
}


def compact(value):
    return ''.join(unicodedata.normalize('NFKC', value).split())


def page_rows(path, year, track, official_groups):
    content = json.loads(path.read_text(encoding='utf-8'))
    words = sorted((mean(p[1] for p in box), min(p[0] for p in box), max(p[0] for p in box),
                    compact(text), confidence) for box, text, confidence in content['items'])
    header = {word[3]: word for word in words if 45 < word[0] < 140}
    code_cell, group_cell, score_cell = (header.get(label) for label in ('代号', '专业组', '最低分'))
    if not code_cell or not group_cell or not score_cell:
        return [], [('header',)]
    code_x = mean(code_cell[1:3])
    group_x = mean(group_cell[1:3])
    score_x = mean(score_cell[1:3])
    top = score_cell[0] + 19
    group_words = [word for word in words if word[0] > top and group_x - 135 < word[1] < score_x - 45
                   and re.match(r'^\d{3}(?:\D|$)', word[3])]
    rows, skipped = [], []
    for y, gx, x_end, rule, group_confidence in group_words:
        group_code = rule[:3]
        school_words = [word for word in words if abs(word[0] - y) <= 12
                        and code_x - 35 < word[1] < gx - 5 and word[2] < gx + 6]
        score_words = [word for word in words if abs(word[0] - y) <= 12
                       and abs(mean(word[1:3]) - score_x) < 38
                       and re.fullmatch(r'\d{3}', word[3]) and 200 <= int(word[3]) <= 750]
        school_words.sort(key=lambda word: word[1])
        joined = ''.join(word[3] for word in school_words)
        match = re.fullmatch(r'(\d{4})\d?(.+)', joined)
        if not match or len(score_words) != 1 or score_words[0][4] < 0.95 or group_confidence < 0.85:
            skipped.append((round(y), joined, rule, [word[3:] for word in score_words]))
            continue
        school_code, school = match.groups()
        # Check the scanned 2026 keys against the independently parsed official plan.
        if year == 2026:
            official = official_groups.get((track, school_code, group_code))
            if not official or compact(official[3]) != school:
                skipped.append((round(y), joined, rule, 'plan key/name mismatch'))
                continue
            school, elective = official[3:5]
        else:
            if not re.search(r'[\u4e00-\u9fff]', school) or not school_words or min(w[4] for w in school_words) < 0.83:
                skipped.append((round(y), joined, rule, 'school name uncertain'))
                continue
            elective = rule[3:]
            if not elective:
                elective = ''.join(word[3] for word in sorted(words, key=lambda word: word[1])
                                   if abs(word[0] - y) <= 11 and x_end - 2 <= word[1] < score_x - 56)
            if not elective or not re.search(r'不限|选考', elective):
                skipped.append((round(y), joined, rule, 'group rule uncertain'))
                continue
        rows.append((year, track, school_code, group_code, school, elective, int(score_words[0][3])))
    return rows, skipped


def cell_rows(path, year, track, official):
    content = json.loads(path.read_text(encoding='utf-8'))
    cells = content['cells']
    rows = []
    for i in range(0, len(cells), 4):
        (code, c), (school, n), (group, g), (score, s) = cells[i:i+4]
        code, school, group, score = map(compact, (code, school, group, score))
        if not (re.fullmatch(r'\d{4}', code) and re.fullmatch(r'\d{3}', score)
                and 370 <= int(score) <= 750 and c >= .955 and s >= .98 and g >= .91):
            continue
        match = re.fullmatch(r'(\d{3})(不限选考科目|选考[\u4e00-\u9fff]+)', group)
        if not match or n < .9 or not re.search(r'[\u4e00-\u9fff]', school):
            continue
        group_code, elective = match.groups()
        if year == 2026:
            planned = official.get((track, code, group_code))
            if not planned or compact(planned[3]) != school:
                continue
            school, elective = planned[3:5]
        rows.append((year, track, code, group_code, school, elective, int(score)))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    directory = args.directory
    official = {}
    for slug, track in [('physics', '物理'), ('history', '历史')]:
        groups, _ = parse_plan(directory / f'{slug}-plain.pdf', track)
        official.update((tuple(row[:3]), row) for row in groups)
    result = {}
    conflicts = set()
    audit = {}
    for prefix, (year, track, expected_pages) in SCOPES.items():
        pages = {int(file.name.split('-')[1].split('.')[0])
                 for file in (directory / 'filing').glob(f'{prefix}-*.json')}
        skipped = {}
        ok = 0
        for page in sorted(pages):
            stem = directory / 'filing' / f'{prefix}-{page:03d}'
            recognized = stem.with_suffix('.ocr.json')
            cells = stem.with_suffix('.cells.json')
            try:
                records, problems = page_rows(recognized, year, track, official) if recognized.exists() else ([], [])
                combined = {tuple(row[:4]): row for row in records}
                if cells.exists():
                    for row in cell_rows(cells, year, track, official):
                        key = row[:4]
                        if key in combined and combined[key][-1] != row[-1]:
                            conflicts.add(key)
                        else:
                            combined.setdefault(key, row)
            except json.JSONDecodeError:
                continue
            if problems:
                skipped[page] = problems
            for record in combined.values():
                key = record[:4]
                if key in result and result[key][:7] != record:
                    conflicts.add(key)
                else:
                    result.setdefault(key, (*record, page, FILING[year, track],
                                            '福建省教育考试院扫描表提取'))
                    ok += 1
        audit[prefix] = {'expected_pages': expected_pages, 'available_pages': len(pages),
                         'read_rows': ok, 'rejected': skipped}
        print(prefix, len(pages), '/', expected_pages, ok, 'rejected', sum(map(len, skipped.values())))
    with (directory / 'filings-reviewed.csv').open('w', encoding='utf-8', newline='') as file:
        csv.writer(file).writerows(row for key, row in sorted(result.items()) if key not in conflicts)
    (directory / 'filing-audit.json').write_text(json.dumps(
        {'scopes': audit, 'conflicts': list(conflicts)}, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()

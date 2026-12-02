"""Normalize the reviewed public 2025 Shaanxi, Guizhou and Guangxi score tables."""
from pathlib import Path
import json
import re
import sys

from bs4 import BeautifulSoup
import pymupdf


def soup(path):
    return BeautifulSoup(path.read_bytes(), 'html.parser')


def shaanxi(path):
    table, = soup(path).find_all('table')
    rows = []
    for entry in table.find_all('tr')[1:]:
        score, count, total = [cell.get_text(strip=True) for cell in entry.find_all('td')]
        if not rows:
            if not re.fullmatch(r'\d{3}以上', score) or count:
                raise ValueError((path, score, count))
            rows.append([int(score[:3]), int(total), int(total)])
        elif score == '101分以下及缺考':
            if int(total) - int(count) != rows[-1][2]:
                raise ValueError((path, 'bottom band cumulative count'))
        elif score.isdecimal():
            rows.append([int(score), int(count), int(total)])
        else:
            raise ValueError((path, score))
    return rows


def guizhou(path):
    rows = []
    with pymupdf.open(path) as doc:
        for page in doc:
            table, = page.find_tables().tables
            elements = table.extract()
            for score_row, count_row in zip(elements[::2], elements[1::2], strict=True):
                if score_row[0] != '分数' or count_row[0].splitlines()[:2] != ['本段人数', '累计人数']:
                    raise ValueError((path, page.number, score_row[0], count_row[0]))
                for score, counts in zip(score_row[1:], count_row[1:], strict=True):
                    if not score and not counts:
                        continue
                    match = re.fullmatch(r'(\d{1,3})(?:及以上)?', score or '')
                    if not match:
                        raise ValueError((path, page.number, score))
                    count, total = counts.splitlines()[:2]
                    rows.append([int(match[1]), int(count), int(total)])
    return rows


def guangxi(directory, track, top, checkpoints):
    linked = []
    for entry in soup(directory / f'gx-{track}.html').find_all('a', href=True):
        match = re.fullmatch(r'(\d+)分（人数：(\d+)人）', entry.get_text('', strip=True))
        if match:
            score, count = map(int, match.groups())
            if not entry['href'].endswith(f'_qn_{score}.html'):
                raise ValueError(entry['href'])
            linked.append((score, count))
    if linked[0][0] != top or linked[-1][0] != 200:
        raise ValueError((track, linked[0], linked[-1]))
    total = checkpoints[top] - linked[0][1]
    rows = []
    for score, count in linked:
        total += count
        if score in checkpoints and total != checkpoints[score]:
            raise ValueError((track, score, total, checkpoints[score]))
        rows.append([score, count, total])
    return rows


if __name__ == '__main__':
    directory = Path(sys.argv[1])
    sets = {
        'sx-p': shaanxi(directory / 'more-sx-02.html'),
        'sx-h': shaanxi(directory / 'more-sx-03.html'),
        'gz-p': guizhou(directory / 'gz-p.pdf'),
        'gz-h': guizhou(directory / 'gz-h.pdf'),
        'gx-p': guangxi(directory, 'p', 687, {687: 15, 600: 6473, 200: 260440}),
        'gx-h': guangxi(directory, 'h', 658, {658: 11, 600: 1298, 200: 119161}),
    }
    for key, rows in sets.items():
        print(key, len(rows), rows[0], rows[-1])
        (directory / f'{key}-2025-reviewed.json').write_text(json.dumps(rows), encoding='utf-8')

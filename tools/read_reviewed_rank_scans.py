"""Read the reviewed OCR output from the official Shanghai and Hubei tables."""
from pathlib import Path
from statistics import mean
import json
import re
import sys


SHANGHAI_REVIEWED = {
    ('shanghai-1.json', 1168): [609, 77, 537],
    ('shanghai-1.json', 1221): [608, 63, 600],
    ('shanghai-1.json', 1791): [597, 101, 1566],
    ('shanghai-1.json', 1845): [596, 105, 1671],
    ('shanghai-2.json', 1254): [550, 252, 10506],
    ('shanghai-2.json', 1825): [539, 273, 13322],
    ('shanghai-3.json', 1255): [492, 286, 26498],
    ('shanghai-4.json', 1254): [434, 235, 42167],
    ('shanghai-4.json', 1826): [423, 227, 44773],
}


def read_panels(path, centers, y_min, y_max):
    panels = [[] for _ in range(len(centers) // 3)]
    payload = json.loads(path.read_text(encoding='utf-8'))
    words = sorted((mean(p[1] for p in box), mean(p[0] for p in box), word)
                   for box, word, _ in payload['entries'])
    for y, x, word in words:
        if not y_min < y < y_max:
            continue
        column = min(range(len(centers)), key=lambda i: abs(centers[i] - x))
        if abs(centers[column] - x) > 40 or not re.fullmatch(r'\d+(?:分(?:及)?以上)?', word):
            continue
        rows = panels[column // 3]
        if not rows or y - rows[-1][0] > 20:
            rows.append((y, [None, None, None]))
        cell = column % 3
        if rows[-1][1][cell] is not None:
            raise ValueError((path, x, y, word))
        rows[-1][1][cell] = int(re.match(r'\d+', word)[0])
    return [(round(y), row) for panel in panels for y, row in panel]


def verify(files, key):
    rows = []
    first, last = (623, 402) if key == 'shanghai' else (691, 0)
    for path in files:
        if key == 'shanghai':
            cells = read_panels(path, (660, 1250, 1842), 301 if '1' not in path.stem else 420, 3304)
        else:
            cells = read_panels(path, (371, 499, 678, 899, 1027, 1206, 1427, 1555, 1735),
                                480 if path.stem.endswith('21') else 330, 2780)
        for y, row in cells:
            rows.append((path.name, y, SHANGHAI_REVIEWED.get((path.name, y), row)))
    errors = []
    for i, (path, y, row) in enumerate(rows):
        score, count, total = row
        if None in row:
            errors.append((path, y, row, 'missing cell'))
        elif i and all(value is not None for value in rows[i - 1][2]):
            old_score, _, old_total = rows[i - 1][2]
            if not (score < old_score and old_total + count == total):
                errors.append((path, y, row, f'previous {old_score} / {old_total}'))
    if key == 'shanghai' and [item[2][0] for item in rows] != list(range(first, last - 1, -1)):
        errors.append(('unexpected or missing Shanghai score',))
    print(key, len(rows), rows[:1], rows[-1:], errors[:30])
    if errors:
        return None
    if rows[0][2][0] != first or rows[-1][2][0] != last:
        raise ValueError((rows[0], rows[-1]))
    return [row for _, _, row in rows]


if __name__ == '__main__':
    directory = Path(sys.argv[1])
    for key, numbers in [('shanghai', range(1, 5)), ('hubei', range(21, 27))]:
        source = [directory / f'{key}-{n}.json' for n in numbers]
        if rows := verify(source, key):
            (directory / f'{key}-2025-reviewed.json').write_text(json.dumps(rows), encoding='utf-8')

"""Read only the four required cells of each filing scan row using its grid."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import threading

import cv2
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from recognize_fujian_filings import jobs


local = threading.local()


def detected_lines(dark, horizontal):
    kernel = (205, 1) if horizontal else (1, 110)
    grid = cv2.morphologyEx(dark, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, kernel))
    values = grid.sum(axis=int(horizontal))
    cutoff = 270 if horizontal else max(102, min(475, int(values.max() * .63)))
    lines = np.flatnonzero(values >= cutoff)
    return [round(float(line.mean())) for line in np.split(lines, np.flatnonzero(np.diff(lines) > 3) + 1) if len(line)]


def extract(job):
    dest, image = job
    output = dest.with_name(dest.name.replace('.ocr.json', '.cells.json'))
    if output.exists():
        return
    if isinstance(image, Path):
        with Image.open(image) as original:
            image = np.array(original.convert('L'))
    image = cv2.resize(image, (1070, 1513), interpolation=cv2.INTER_AREA)
    dark = (image < 124).astype('uint8')
    ys = detected_lines(dark, horizontal=True)
    xs = detected_lines(dark, horizontal=False)
    if not (3 <= len(ys) <= 32 and 7 <= len(xs) <= 8):
        return
    xs = xs[-7:][1:6]
    if not (180 < xs[0] < 300 and 236 < xs[1] < 357 and 575 < xs[2] < 728
            and 813 < xs[3] < 922 and 885 < xs[4] < 979):
        return
    sizes = np.diff(ys)
    if not all(32 <= size <= 72 for size in sizes):
        return
    if not hasattr(local, 'ocr'):
        local.ocr = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    crops = []
    for top, bottom in zip(ys[1:], ys[2:]):
        for left, right in zip(xs, xs[1:]):
            cell = image[top + 5:bottom - 5, left + 5:right - 5]
            cell = np.where(cell < 175, cell, 255).astype('uint8')
            crop = cv2.findNonZero((cell < 150).astype('uint8'))
            if crop is not None:
                x, y, w, h = cv2.boundingRect(crop)
                cell = np.pad(cell[y:y+h, x:x+w], 3, constant_values=255)
            crops.append(cv2.cvtColor(cell, cv2.COLOR_GRAY2BGR))
    if not crops:
        return
    hits, _ = local.ocr.text_rec(crops)
    output.write_text(json.dumps({'cells': hits, 'line_count': len(ys), 'bbox': xs},
                                 ensure_ascii=False), encoding='utf-8')


def all_pages(directory):
    for path in sorted((directory / 'filing').glob('*.jpg')):
        yield path.with_suffix('.ocr.json'), path
    yield from ((p, data) for p, data in jobs(directory, include_existing=True) if not isinstance(data, Path))


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i, _ in enumerate(pool.map(extract, all_pages(Path(sys.argv[1]))), 1):
            if i % 30 == 0:
                print(f'{i} grid pages', flush=True)

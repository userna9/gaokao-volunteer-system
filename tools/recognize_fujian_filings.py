"""Recognize scanned filing tables offline. Extraction and validation are separate."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import sys
import threading
from zipfile import ZipFile

import cv2
import numpy as np
from PIL import Image
import pymupdf
from rapidocr_onnxruntime import RapidOCR


local = threading.local()


def recognize(job):
    path, image = job
    if path.is_file():
        return
    if not hasattr(local, 'ocr'):
        local.ocr = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1, text_score=0.55)
    try:
        # Keep full-resolution digits and names. The page image is fitted to a standard width.
        if isinstance(image, Path):
            with Image.open(image) as original:
                image = np.array(original.convert('L'))
        scale = 1070 / image.shape[1]
        image = cv2.resize(image, None, fx=scale, fy=scale,
                           interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
        if path.name.startswith(('14164-', '14165-')):
            # The two repeated left columns contain only batch and track already established
            # by the publication. Keep the school code, name, group, score and headers.
            result, _ = local.ocr(image[:, 211:946], use_cls=False, det_limit_side_len=1536)
            result = [([[(x + 211), y] for x, y in box], word, score)
                      for box, word, score in result or []]
        else:
            result, _ = local.ocr(image, use_cls=False, det_limit_side_len=1536)
        temporary = path.with_suffix(f'.{os.getpid()}.tmp')
        temporary.write_text(json.dumps({'width': image.shape[1], 'height': image.shape[0],
                                         'items': result or []}, ensure_ascii=False), encoding='utf-8')
        temporary.replace(path)
    except (OSError, ValueError) as error:
        print(path.name, type(error).__name__, str(error)[:100], flush=True)


def jobs(directory, include_existing=False):
    for slug in ('history', 'physics'):
        suffix = '' if slug == 'history' else '.full'
        with ZipFile(directory / f'{slug}-filing{suffix}.zip') as archive:
            member, = archive.infolist()
            with pymupdf.open(stream=archive.read(member), filetype='pdf') as document:
                for number, page in enumerate(document, 1):
                    output = directory / 'filing' / f'{slug}-{number:03d}.ocr.json'
                    if include_existing or not output.exists():
                        pix = page.get_pixmap(matrix=pymupdf.Matrix(1.8, 1.8), colorspace=pymupdf.csGRAY)
                        yield output, np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    for path in sorted((directory / 'filing').glob('*.jpg')):
        output = path.with_suffix('.ocr.json')
        if include_existing or not output.exists():
            yield output, path


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, _ in enumerate(pool.map(recognize, jobs(Path(sys.argv[1]))), 1):
            if i % 30 == 0:
                print(f'{i} pages', flush=True)

"""Resolve files published in the site's admissions library."""
from __future__ import annotations

import json
import re
from functools import lru_cache

from fastapi import HTTPException

from src.core.paths import PROJECT_ROOT

ROOT = PROJECT_ROOT / 'data_content' / 'library'


@lru_cache(maxsize=1)
def catalog():
    path = ROOT / 'catalog.json'
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding='utf-8'))['documents']


def document(doc_id: str):
    if not re.fullmatch(r'[a-f0-9]{24}', doc_id):
        raise HTTPException(404, '资料不存在。')
    item = next((entry for entry in catalog() if entry['id'] == doc_id), None)
    if item is None:
        raise HTTPException(404, '资料不存在。')

    try:
        root = ROOT.resolve()
        path = (root / item['filename']).resolve(strict=True)
        available = path.parent == root and path.is_file()
    except (OSError, RuntimeError):
        available = False
    if not available:
        raise HTTPException(404, '资料文件暂不可用。')
    return item, path

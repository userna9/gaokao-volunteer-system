"""Public provenance for explicitly reviewed batches in the shared MySQL tables."""
from functools import lru_cache
import json

from src.core.paths import PROJECT_ROOT


@lru_cache(maxsize=1)
def catalog():
    file = PROJECT_ROOT / 'data_content' / 'admissions_sources.json'
    if not file.is_file():
        return {}
    return json.loads(file.read_text(encoding='utf-8'))


def rank_references(province, year, track):
    return [
        {'title': f'{province}{year}年 {track} 一分一段发布来源',
         'url': entry['url'], 'kind': 'web', 'note': entry['basis']}
        for entry in catalog().get('score_rank', [])
        if (province, year, track) == (entry['province'], entry['year'], entry['track'])
    ]


def rank_top_is_exact(province, year, track):
    return any(entry.get('top_band_exact') is True
               for entry in catalog().get('score_rank', [])
               if (province, year, track) == (entry['province'], entry['year'], entry['track']))


def control_references(province, year, track, batch):
    return [
        {'title': f'{province}{year}年批次控制线发布来源',
         'url': entry['url'], 'kind': 'web', 'note': entry['note']}
        for entry in catalog().get('control_line', [])
        if (province, year) == (entry['province'], entry['year']) and [track, batch] in entry['keys']
    ]

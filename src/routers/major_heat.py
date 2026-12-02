"""Read public major browsing metrics; never substitute school-opening counts."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from src.core.paths import PROJECT_ROOT
import re
import threading
import time
from typing import Literal
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix='/api/majors', tags=['major-attention'])
UPSTREAM = 'https://api.zjzw.cn/web/api/'
URI = 'apidata/api/gkv3/special/lists'
SOURCE = {'name': '掌上高考', 'url': 'https://www.gaokao.cn/special',
          'api_url': UPSTREAM + '?' + urlencode({'uri': URI, 'level1': '1'})}
CACHE_PATH = PROJECT_ROOT / 'data_content/major_heat/latest.json'
TTL = 600
MAX_STALE = 86400
PAGE_SIZE = 30  # The upstream caps even larger requested sizes at 30.
FIELDS = {'week': 'view_week', 'month': 'view_month', 'total': 'view_total'}
LABELS = {'week': '周浏览关注量', 'month': '月浏览关注量', 'total': '累计浏览关注量'}
_lock = threading.Lock()
_snapshot: dict | None = None
_retry_after = 0.0


class SourceUnavailable(Exception):
    pass


def integer(value, maximum: int) -> int:
    if isinstance(value, bool) or not re.fullmatch(r'\d{1,16}', str(value)):
        raise SourceUnavailable('Invalid numeric field')
    number = int(value)
    if number > maximum:
        raise SourceUnavailable('Numeric field outside bounds')
    return number


def normalize(row: dict) -> dict:
    if not isinstance(row, dict) or str(row.get('level1')) != '1':
        raise SourceUnavailable('Unexpected education level')
    sid = str(row.get('special_id', ''))
    name = row.get('name')
    if not re.fullmatch(r'[1-9]\d{0,7}', sid) or not isinstance(name, str) or not 1 <= len(name.strip()) <= 150:
        raise SourceUnavailable('Invalid major identity')
    result = {'id': sid, 'name': name.strip(), 'level': '普通本科'}
    for source, target in [('spcode', 'code'), ('level2_name', 'discipline'), ('level3_name', 'category')]:
        value = row.get(source, '')
        if not isinstance(value, str) or len(value) > 100:
            raise SourceUnavailable('Invalid major metadata')
        result[target] = value
    for key in FIELDS.values():
        result[key] = integer(row.get(key), 10**15)
    return result


def fetch_page(page: int) -> tuple[list[dict], int]:
    query = urlencode({'uri': URI, 'level1': '1', 'sort': 'view_total', 'page': page, 'size': PAGE_SIZE})
    try:
        request = Request(UPSTREAM + '?' + query, headers={'User-Agent': 'GaokaoVolunteer/1.0', 'Accept': 'application/json'})
        with urlopen(request, timeout=8) as response:
            if 'application/json' not in response.headers.get('Content-Type', '').lower():
                raise SourceUnavailable('Unexpected response format')
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise SourceUnavailable('Response too large')
        body = json.loads(raw)
        if not isinstance(body, dict) or str(body.get('code')) != '0000':
            raise SourceUnavailable('Source did not return success')
        data = body.get('data')
        if not isinstance(data, dict) or not isinstance(data.get('item'), list):
            raise SourceUnavailable('Source schema changed')
        total = integer(data.get('numFound'), 1500)
        rows = data['item']
        if total < 1 or len(rows) != min(PAGE_SIZE, max(0, total - (page - 1) * PAGE_SIZE)):
            raise SourceUnavailable('Incomplete source page')
        return [normalize(row) for row in rows], total
    except SourceUnavailable:
        raise
    except Exception:
        raise SourceUnavailable('Source request failed') from None


def fetch_snapshot() -> dict:
    rows, total = fetch_page(1)
    pool = ThreadPoolExecutor(max_workers=3)
    try:
        futures = [pool.submit(fetch_page, page) for page in range(2, math.ceil(total / PAGE_SIZE) + 1)]
        for future in as_completed(futures, timeout=35):
            more, same_total = future.result()
            if same_total != total:
                raise SourceUnavailable('Source changed during pagination')
            rows.extend(more)
    except Exception:
        raise SourceUnavailable('Complete ranking could not be fetched') from None
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    if len(rows) != total or len({row['id'] for row in rows}) != total:
        raise SourceUnavailable('Incomplete or overlapping source pages')
    return {'version': 1, 'fetched_at': time.time(), 'items': rows}


def load_saved() -> dict | None:
    try:
        if CACHE_PATH.stat().st_size > 2_000_000:
            return None
        value = json.loads(CACHE_PATH.read_text(encoding='utf-8'))
        rows = value['items']
        stamp = value['fetched_at']
        if value.get('version') != 1 or not isinstance(stamp, (int, float)) or not math.isfinite(stamp) or stamp > time.time() + 60:
            return None
        if not isinstance(rows, list) or not 1 <= len(rows) <= 1500 or len({r['id'] for r in rows}) != len(rows):
            return None
        # Validate the persisted contract before it is reused after a restart.
        for row in rows:
            normalize({'special_id': row['id'], 'name': row['name'], 'level1': '1',
                       'spcode': row['code'], 'level2_name': row['discipline'], 'level3_name': row['category'],
                       **{key: row[key] for key in FIELDS.values()}})
        return value
    except Exception:
        return None


def snapshot() -> tuple[dict, bool, bool]:
    """Single-flight refresh with explicit stale metadata and bounded retries."""
    global _snapshot, _retry_after
    with _lock:
        if _snapshot is None:
            _snapshot = load_saved()
        now = time.time()
        if _snapshot is not None and now - _snapshot['fetched_at'] < TTL:
            return _snapshot, True, False
        if now >= _retry_after:
            try:
                latest = fetch_snapshot()
                _snapshot = latest
                _retry_after = 0
                try:
                    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
                    temp = CACHE_PATH.with_suffix('.tmp')
                    temp.write_text(json.dumps(latest, ensure_ascii=False), encoding='utf-8')
                    temp.replace(CACHE_PATH)
                except OSError:
                    pass  # A healthy online response remains usable in memory.
                return latest, False, False
            except SourceUnavailable:
                _retry_after = time.time() + 60
        if _snapshot is not None and time.time() - _snapshot['fetched_at'] <= MAX_STALE:
            return _snapshot, True, True
        raise HTTPException(503, '专业关注榜数据源暂时无法连接，请稍后重试；未使用开设院校数替代热度。')


def iso(stamp: float) -> str:
    return datetime.fromtimestamp(stamp, timezone.utc).isoformat(timespec='seconds')


@router.get('/heat')
def major_heat(period: Literal['week', 'month', 'total'] = 'week', q: str = Query('', max_length=100),
               limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=5000)):
    data, cached, stale = snapshot()
    field = FIELDS[period]
    # The upstream silently ignores week/month sort, so rank the complete scope.
    ordered = sorted(data['items'], key=lambda row: (-row[field], row['name'], int(row['id'])))
    ranked = [{**row, 'rank': index + 1, 'heat': row[field]} for index, row in enumerate(ordered)]
    query = q.strip().casefold()
    filtered = [row for row in ranked if query in row['name'].casefold() or query in row['code'].casefold()]
    return {'items': filtered[offset:offset + limit], 'total': len(filtered), 'scope_total': len(ranked),
            'limit': limit, 'offset': offset, 'period': period, 'metric': LABELS[period],
            'max_heat': ordered[0][field], 'source': SOURCE, 'fetched_at': iso(data['fetched_at']),
            'source_updated_at': None, 'next_refresh_at': iso(data['fetched_at'] + TTL),
            'cache_seconds': TTL, 'cached': cached, 'stale': stale, 'is_realtime': False,
            'note': '热度为掌上高考平台的周、月或累计浏览关注量，不代表全国报考人数、就业情况或专业质量。'
                    '源站未公布具体统计更新时间、周/月重置规则或刷新频率；最近获取时间不等于统计更新时间。'}

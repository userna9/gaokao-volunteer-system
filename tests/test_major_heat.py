import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from src.routers import major_heat as heat


def row(sid, week, month=20, total=1000):
    return {'id': str(sid), 'name': f'专业{sid}', 'code': f'{sid:06d}', 'discipline': '工学',
            'category': '专业类', 'level': '普通本科', 'view_week': week,
            'view_month': month, 'view_total': total}


class TestMajorHeat(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        for target, value in [('_snapshot', None), ('_retry_after', 0),
                              ('CACHE_PATH', Path(self.directory.name) / 'latest.json')]:
            patcher = patch.object(heat, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        clock = patch.object(heat.time, 'time', return_value=1800000000.0)
        clock.start()
        self.addCleanup(clock.stop)

    def test_complete_pagination_then_period_ranking(self):
        rows = [row(i, i, month=100-i, total=10000-i) for i in range(1, 62)]
        rows[-1]['view_week'] = 999  # The winner is on the final source page.

        def page(number):
            start = (number - 1) * 30
            return rows[start:start+30], len(rows)

        with patch.object(heat, 'fetch_page', side_effect=page) as request:
            snapshot = heat.fetch_snapshot()
        self.assertEqual(len(snapshot['items']), 61)
        self.assertEqual(sorted(c.args[0] for c in request.call_args_list), [1, 2, 3])
        heat._snapshot = snapshot
        result = heat.major_heat('week', '', 25, 0)
        self.assertEqual(result['items'][0]['id'], '61')
        self.assertEqual(result['items'][0]['heat'], 999)
        monthly = heat.major_heat('month', '', 25, 0)
        self.assertEqual(monthly['items'][0]['id'], '1')
        self.assertFalse(result['is_realtime'])
        self.assertIsNone(result['source_updated_at'])

    def test_search_preserves_complete_ranking_and_pages(self):
        heat._snapshot = {'version': 1, 'fetched_at': heat.time.time(), 'items': [row(i, 50-i) for i in range(1, 41)]}
        result = heat.major_heat('week', '000030', 25, 0)
        self.assertEqual(result['total'], 1)
        self.assertEqual(result['items'][0]['rank'], 30)
        self.assertEqual(heat.major_heat('week', '', 25, 25)['items'][0]['rank'], 26)

    def test_missing_or_invalid_heat_is_not_replaced_with_zero(self):
        source = {'special_id': '1', 'name': '计算机科学与技术', 'level1': '1',
                  'spcode': '080901', 'level2_name': '工学', 'level3_name': '计算机类',
                  'view_week': '0', 'view_month': '1', 'view_total': '10'}
        self.assertEqual(heat.normalize(source)['view_week'], 0)
        for bad in [None, -1, True, '1.5', '1万']:
            with self.assertRaises(heat.SourceUnavailable):
                heat.normalize({**source, 'view_week': bad})
        with self.assertRaises(heat.SourceUnavailable):
            heat.normalize({**source, 'level1': '2'})

    def test_incomplete_or_overlapping_source_is_rejected(self):
        with patch.object(heat, 'fetch_page', side_effect=[([row(1, 10)] * 30, 31), ([row(1, 10)], 31)]):
            with self.assertRaises(heat.SourceUnavailable):
                heat.fetch_snapshot()
        with patch.object(heat, 'fetch_page', side_effect=[([row(i, i) for i in range(1,31)], 31), ([row(31, 1)], 32)]):
            with self.assertRaises(heat.SourceUnavailable):
                heat.fetch_snapshot()

    def test_fresh_cache_avoids_upstream_and_survives_restart(self):
        value = {'version': 1, 'fetched_at': heat.time.time(), 'items': [row(1, 10)]}
        with patch.object(heat, 'fetch_snapshot', return_value=value) as refresh:
            first, cached, stale = heat.snapshot()
            self.assertFalse(cached)
            second, cached, stale = heat.snapshot()
            self.assertTrue(cached)
            self.assertFalse(stale)
            heat._snapshot = None
            heat.snapshot()
        refresh.assert_called_once()
        self.assertEqual(first, second)
        self.assertEqual(json.loads(heat.CACHE_PATH.read_text(encoding='utf-8')), value)

    def test_failed_refresh_keeps_timestamp_and_exposes_stale(self):
        stamp = heat.time.time() - heat.TTL - 1
        heat._snapshot = {'version': 1, 'fetched_at': stamp, 'items': [row(1, 10)]}
        with patch.object(heat, 'fetch_snapshot', side_effect=heat.SourceUnavailable()) as refresh:
            result = heat.major_heat('week', '', 25, 0)
            heat.snapshot()
        refresh.assert_called_once()  # Retry cooldown also protects the source.
        self.assertTrue(result['stale'])
        self.assertEqual(result['fetched_at'], heat.iso(stamp))

    def test_unusable_cache_never_becomes_fabricated_or_outdated_heat(self):
        heat._snapshot = {'version': 1, 'fetched_at': heat.time.time()-heat.MAX_STALE-1, 'items': [row(1, 10)]}
        with patch.object(heat, 'fetch_snapshot', side_effect=heat.SourceUnavailable()):
            with self.assertRaises(HTTPException) as error:
                heat.snapshot()
        self.assertEqual(error.exception.status_code, 503)
        heat.CACHE_PATH.write_text('{broken-json', encoding='utf-8')
        self.assertIsNone(heat.load_saved())


if __name__ == '__main__':
    unittest.main()

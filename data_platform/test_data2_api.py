import os
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from fastapi import FastAPI
from src.routers.data2 import router, read_only_connection
from data_platform.test_api import AsgiClient

class FakeCursor:
    def __init__(self): self.calls=[]
    def execute(self, sql, params=None): self.calls.append((sql, params))
    def fetchone(self): return {'n': 2}
    def fetchall(self):
        sql = self.calls[-1][0]
        if 'FROM dict_type' in sql: return [{'type_id':'2074','type_name':'历史类'}]
        if 'FROM dict_batch' in sql: return [{'batch_id':'14','batch_name':'本科批'}]
        return [{'id':1,'special_name':'社会学','batch':'2074-14','min_score':632,'min_rank':406,'remark':'普通'},
                {'id':2,'special_name':'社会学','batch':'2074-14','min_score':624,'min_rank':697,'remark':'国家专项'}]

class TrialTests(unittest.TestCase):
    def setUp(self):
        app=FastAPI(); app.include_router(router); self.client=AsgiClient(app)
    def test_raw_records_remain_distinct_and_query_is_parameterized(self):
        cursor=FakeCursor()
        @contextmanager
        def fake(): yield cursor
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/admissions',{'province':'湖南','year':2025,'school':"' OR 1=1 --"})
        self.assertEqual(r.status_code,200)
        data=r.json(); self.assertEqual([x['min_score'] for x in data['items']],[632,624])
        self.assertEqual(data['record_level'],'professional_admission')
        self.assertNotIn("' OR 1=1 --",cursor.calls[0][0])
        self.assertIn("%' OR 1=1 --%",cursor.calls[0][1])
        self.assertNotIn('admission_year',cursor.calls[1][0])
        self.assertEqual(data['items'][0]['dictionary_category'], '历史类')
        self.assertEqual(data['items'][0]['dictionary_batch'], '本科批')
    def test_invalid_scope_and_bounds_rejected(self):
        self.assertEqual(self.client.get('/api/data2/admissions',{'province':'不存在','year':2025}).status_code,422)
        self.assertEqual(self.client.get('/api/data2/admissions',{'province':'湖南','year':2025,'limit':1000}).status_code,422)
    def test_score_rank_exact_scope_and_safe_interval(self):
        class Cursor:
            calls = []
            def execute(self, sql, params): self.calls.append((sql, params))
            def fetchone(self): return {'top_score': 689}
            def fetchall(self): return [{'province':'湖南','year':2025,'track':'物理','score':508,'seg':1024,'cum':82093}]
        cursor=Cursor()
        @contextmanager
        def fake(): yield cursor
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/score-rank',{'province':'湖南','year':2025,'track':'物理','score':508})
        self.assertEqual(r.status_code,200)
        self.assertEqual((r.json()['item']['rank_low'],r.json()['item']['rank_high']),(81070,82093))
        self.assertEqual(cursor.calls[0][1],('湖南',2025,'物理',508))

    def test_missing_score_has_no_cross_year_fallback(self):
        class Cursor:
            def execute(self, sql, params): pass
            def fetchall(self): return []
        @contextmanager
        def fake(): yield Cursor()
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/score-rank',{'province':'湖南','year':2026,'track':'物理','score':508})
        self.assertEqual(r.status_code,404)

    def test_score_rank_table_scope_paging_and_unknown_values(self):
        class Cursor:
            def __init__(self): self.calls=[]
            def execute(self, sql, params): self.calls.append((sql, list(params)))
            def fetchone(self): return {'top_score': 689} if 'MAX(score)' in self.calls[-1][0] else {'n': 2}
            def fetchall(self): return [{'score':508,'seg':1024,'cum':82093},{'score':507,'seg':0,'cum':82093}]
        cursor=Cursor()
        @contextmanager
        def fake(): yield cursor
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/score-rank/table',{'province':'湖南','year':2025,'track':'物理','limit':50,'offset':0})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['total'],2)
        self.assertEqual((r.json()['items'][0]['rank_low'],r.json()['items'][0]['rank_high']),(81070,82093))
        self.assertIsNone(r.json()['items'][1]['rank_low'])
        self.assertIn('ORDER BY score DESC',cursor.calls[2][0])
        self.assertEqual(cursor.calls[2][1],['湖南',2025,'物理',50,0])

    def test_chart_returns_whole_exact_scope_and_marks_ambiguous_scores(self):
        class Cursor:
            def __init__(self): self.calls=[]
            def execute(self,sql,params): self.calls.append((sql,params))
            def fetchall(self): return [{'score':689,'seg':50,'cum':50},{'score':508,'seg':1024,'cum':82093},{'score':508,'seg':None,'cum':None}]
        cursor=Cursor()
        @contextmanager
        def fake(): yield cursor
        with patch('src.crud.data2_queries.read_only_connection',fake):
            response=self.client.get('/api/data2/score-rank/chart',{'province':'湖南','year':2025,'track':'物理'})
        self.assertEqual(response.status_code,200)
        data=response.json()
        self.assertEqual(data['total'],3)
        self.assertTrue(data['duplicate_scores'])
        self.assertTrue(data['items'][0]['highest_band_uncertain'])
        self.assertFalse(data['items'][1]['highest_band_uncertain'])
        self.assertEqual(cursor.calls[0][1],('湖南',2025,'物理'))
        self.assertIn('ORDER BY score DESC',cursor.calls[0][0])
        self.assertNotIn('OFFSET',cursor.calls[0][0])

    def test_chart_rejects_invalid_province_and_does_not_mix_scopes(self):
        self.assertEqual(self.client.get('/api/data2/score-rank/chart',{'province':'不存在','year':2025,'track':'物理'}).status_code,422)
        class Cursor:
            def execute(self,sql,params): pass
            def fetchall(self): return []
        @contextmanager
        def fake(): yield Cursor()
        with patch('src.crud.data2_queries.read_only_connection',fake):
            response=self.client.get('/api/data2/score-rank/chart',{'province':'湖南','year':2026,'track':'物理'})
        self.assertEqual(response.json()['items'],[])

    def test_school_filters_are_bound_and_undergraduate_is_explicit(self):
        cursor=FakeCursor()
        @contextmanager
        def fake(): yield cursor
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/schools',{'q':"' OR 1=1 --",'province':'湖北','only_985':'true','undergraduate_only':'true'})
        self.assertEqual(r.status_code,200)
        sql, params=cursor.calls[0]
        self.assertNotIn("' OR 1=1 --",sql)
        self.assertIn("%' OR 1=1 --%",params)
        self.assertIn('s.is_985=1',sql)
        self.assertIn('本科',params)
        self.assertIn('普通本科',params)

    def test_special_query_joins_only_school_and_keeps_major_class(self):
        cursor=FakeCursor()
        @contextmanager
        def fake(): yield cursor
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/specials',{'q':'社会学','school':'武汉大学'})
        self.assertEqual(r.status_code,200)
        sql,params=cursor.calls[1]
        self.assertIn('JOIN school s ON s.id=p.school_id',sql)
        self.assertNotIn('admission',sql)
        self.assertIn('%社会学%',params)

    def test_highest_band_is_not_assumed_to_be_a_single_score(self):
        class Cursor:
            def __init__(self): self.sql=''
            def execute(self,sql,params): self.sql=sql
            def fetchone(self): return {'top_score':616} if 'MAX(score)' in self.sql else {'n':1}
            def fetchall(self): return [{'score':616,'seg':58,'cum':58}]
        @contextmanager
        def fake(): yield Cursor()
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/score-rank/table',{'province':'上海','year':2026,'track':'综合','score':616})
        self.assertEqual(r.status_code,200)
        row=r.json()['items'][0]
        self.assertTrue(row['highest_band_uncertain'])
        self.assertIsNone(row['rank_low'])
        self.assertIsNone(row['rank_high'])

    def test_school_detail_hides_conflicting_name(self):
        class Cursor:
            def __init__(self): self.i=0
            def execute(self,sql,params): self.i += 1
            def fetchone(self):
                return [{'id':42,'name':'武汉大学'},{'school_name':'其他院校','intro':'不可错误显示'},None][self.i-1]
        @contextmanager
        def fake(): yield Cursor()
        with patch('src.crud.data2_queries.read_only_connection',fake):
            r=self.client.get('/api/data2/schools/42')
        self.assertEqual(r.status_code,200)
        self.assertIsNone(r.json()['intro'])
        self.assertTrue(r.json()['conflicts'])

    def test_invalid_group_province_is_rejected(self):
        self.assertEqual(self.client.get('/api/data2/groups',{'province_id':'43 OR 1=1','year':2026}).status_code,422)

    def test_missing_configuration_is_safe_and_actionable(self):
        with patch.dict(os.environ,{'GAOKAO_DATA2_DB_URL':'','GAOKAO_DB_URL':''}):
            response=self.client.get('/api/data2/admissions',{'province':'湖南','year':2025})
        self.assertEqual(response.status_code,503)
        self.assertIn('GAOKAO_DATA2_DB_URL',response.json()['detail'])

if __name__ == '__main__': unittest.main()

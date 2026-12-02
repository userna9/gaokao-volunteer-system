import unittest
from fastapi import HTTPException
from pydantic import ValidationError
from unittest.mock import patch
from src.services.recommendations import RecommendationRequest, historical_references, rank_basis, subject_matches, tier_for, jiangsu_2025_bands, jiangsu_subject


def request(**overrides):
    data={'province':'湖南','year':2026,'track':'物理','electives':['化学','生物'],'score':508}
    data.update(overrides)
    return RecommendationRequest(**data)


class Cursor:
    def __init__(self, *, score_rows=None, highest=700):
        self.score_rows=score_rows if score_rows is not None else [{'score':508,'seg':1164,'cum':94177}]
        self.highest=highest;self.last='';self.calls=[]
    def execute(self,sql,params): self.last=sql;self.calls.append((sql,params))
    def fetchone(self):
        if 'MAX(score)' in self.last:return {'max_score':self.highest}
        if 'MAX(year)' in self.last:return {'year':2025}
        raise AssertionError(self.last)
    def fetchall(self):
        if 'FROM score_rank' in self.last and 'AND score=%s' not in self.last:return [{'score':700,'seg':1,'cum':1},{'score':500,'seg':100,'cum':100000}]
        if 'FROM score_rank' in self.last:return self.score_rows
        if 'FROM hn_toudang' in self.last:
            return [
              {'school_name':'测试大学','group_code':'101','group_name':'第101组','min_score':500,'min_rank':100000,'remark':None},
              {'school_name':'测试大学','group_code':'102','group_name':'第102组','min_score':500,'min_rank':100000,'remark':None},
              {'school_name':'测试大学','group_code':'301','group_name':'第301组(国家专项)','min_score':500,'min_rank':100000,'remark':None},
              {'school_name':'测试大学','group_code':'103','group_name':'第103组','min_score':500,'min_rank':100000,'remark':None},
            ]
        if 'FROM special_group' in self.last:
            def g(code,subject):return {'school_id':1,'school_name':'测试大学','canonical_name':'测试大学','school_province':'湖南','school_city':'长沙','group_name':f'（{code}）','elective_info':subject}
            return [g('101','首选物理，再选化学'),g('102','首选物理，再选地理'),g('103','首选物理，再选化学'),g('103','首选物理，再选不限')]
        raise AssertionError(self.last)


class HistoricalRecommendationTests(unittest.TestCase):
    def test_score_uses_worst_rank_in_exact_band(self):
        c=Cursor();basis=rank_basis(c,request())
        self.assertEqual((basis['band_low'],basis['band_high'],basis['rank']),(93014,94177,94177))
        self.assertEqual(c.calls[0][1],('湖南',2026,'物理',508))

    def test_conflicting_rank_and_unknown_band(self):
        with self.assertRaises(HTTPException) as e:rank_basis(Cursor(),request(rank=10000))
        self.assertEqual(e.exception.status_code,422)
        with self.assertRaises(HTTPException):rank_basis(Cursor(score_rows=[]),request())
        self.assertEqual(rank_basis(Cursor(score_rows=[]),request(rank=94177))['rank'],94177)
        with self.assertRaises(HTTPException):rank_basis(Cursor(highest=508),request())
        self.assertEqual(rank_basis(Cursor(highest=508),request(rank=500))['rank'],500)
        with self.assertRaises(HTTPException):rank_basis(Cursor(score_rows=[{'score':508,'seg':0,'cum':82093}]),request())
        with self.assertRaises(HTTPException) as duplicate:rank_basis(Cursor(score_rows=[{'score':508,'seg':1,'cum':1}]*2),request())
        self.assertEqual(duplicate.exception.status_code,409)

    def test_subject_rules_reject_unknown_and_enforce_both(self):
        self.assertTrue(subject_matches('首选物理，再选化学、生物(2科必选)','物理',{'化学','生物'}))
        self.assertFalse(subject_matches('首选物理，再选化学、生物(2科必选)','物理',{'化学','地理'}))
        self.assertFalse(subject_matches('首选历史，再选不限','物理',{'化学','生物'}))
        self.assertIsNone(subject_matches('首选物理，再选化学或地理','物理',{'化学','生物'}))

    def test_single_exact_historical_match_only(self):
        cur=Cursor();data=historical_references(request(),cur)
        self.assertEqual(data['reference_year'],2025)
        all_items=[x for tier in data['items'].values() for x in tier]
        self.assertEqual([x['historical_group'] for x in all_items],['（101）'])
        self.assertEqual(all_items[0]['tier'],'稳')
        self.assertEqual(all_items[0]['reference_rank'],99901)
        self.assertIn('非精确',all_items[0]['rank_origin'])
        self.assertEqual(data['excluded']['专项或备注待核验'],1)
        self.assertGreaterEqual(data['excluded']['选科不匹配或关联不唯一'],2)
        latest=next(p for sql,p in cur.calls if 'MAX(year)' in sql)
        self.assertEqual(latest,(2026,'物理'))

    def test_future_score_year_rejected_even_with_manual_rank(self):
        with patch('src.services.recommendations.current_china_year', return_value=2026):
            with self.assertRaises(ValidationError):
                request(year=2027, score=None, rank=10000)
            self.assertEqual(request(year=2026, score=None, rank=10000).year, 2026)

    def test_reference_year_must_precede_score_year_by_at_most_two(self):
        with self.assertRaises(ValidationError): request(reference_year=2026)
        with self.assertRaises(ValidationError): request(reference_year=2023)
        self.assertEqual(request(reference_year=2024).reference_year, 2024)
        c=Cursor(); historical_references(request(reference_year=2024),c)
        self.assertEqual(next(p for sql,p in c.calls if 'MAX(year)' in sql),(2026,'物理',2024))

    def test_inputs_and_ratio_boundaries(self):
        with self.assertRaises(ValidationError):request(electives=['化学','化学'])
        with self.assertRaises(ValidationError):request(score=None,rank=None)
        self.assertEqual(tier_for(120,100),'冲')
        self.assertIsNone(tier_for(121,100))
        self.assertEqual(tier_for(100,100),'稳')
        self.assertEqual(tier_for(90,100),'保')


class JiangsuRecommendationTests(unittest.TestCase):
    def test_score_band_and_top_combined_band(self):
        bands = jiangsu_2025_bands()
        self.assertEqual(bands['物理'][600], (33986, 34888))
        self.assertEqual(bands['历史'][520], (37530, 38007))
        self.assertNotIn(683, bands['物理'])
        self.assertNotIn(658, bands['历史'])

    def test_two_subjects_and_unknown_requirements(self):
        self.assertTrue(jiangsu_subject('化学和生物', '物理', {'化学','生物'}))
        self.assertFalse(jiangsu_subject('化学和生物', '物理', {'化学','地理'}))
        self.assertIsNone(jiangsu_subject('化学或地理', '物理', {'化学','地理'}))

    def test_jiangsu_uses_conservative_band_and_rejects_mismatch(self):
        class JsCursor(Cursor):
            def fetchall(self):
                if 'FROM js_toudang' in self.last:
                    return [dict(school_name='测试大学',school_code='1101',group_code='1',group_name='1',subject_req='化学',min_score=600,min_rank=None,remark=None),
                            dict(school_name='测试大学',school_code='1101',group_code='2',group_name='2',subject_req='不限',min_score=600,min_rank=None,remark=None)]
                if 'FROM special_group' in self.last:
                    return [dict(school_id=1,school_name='测试大学',canonical_name='测试大学',school_province='江苏',school_city='南京',group_name=f'（{code}）',elective_info='首选物理，再选化学') for code in ('01','02')]
                return super().fetchall()
        result=historical_references(request(province='江苏',score=None,rank=33986),JsCursor())
        items=[row for group in result['items'].values() for row in group]
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]['reference_rank'],33986)
        self.assertIn('非精确',items[0]['rank_origin'])
        self.assertEqual(result['excluded']['投档与专业组选科不一致'],1)


if __name__=='__main__':unittest.main()

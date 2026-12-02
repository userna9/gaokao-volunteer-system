import asyncio
import json
import os
import socket
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from fastapi import HTTPException
from pydantic import ValidationError
from src.routers import ai_advisor as ai


class TestAiAdvisor(unittest.TestCase):
    def test_nonstream_tool_markup_rejected(self):
        body = ai.ChatInput(messages=[ai.Message(role='user', content='查询湖南专业')])
        with patch.object(ai, 'provider', return_value=({'content': '<｜｜DSML｜｜calls>伪工具调用'}, False)):
            with self.assertRaises(HTTPException) as caught:
                ai.answer(body)
        self.assertNotIn('DSML', str(caught.exception.detail))

    def test_guard_preserves_normal_text_and_suppresses_split_markers(self):
        for marker in ['<｜｜DSML｜｜calls>', '< | | DSML | | invoke>', '</｜DSML｜calls>']:
            guard = ai.StreamMarkupGuard()
            output = ''
            with self.assertRaises(HTTPException):
                for character in '已查询。' + marker:
                    output += guard.feed(character)
            self.assertEqual(output, '已查询。')
        guard = ai.StreamMarkupGuard()
        self.assertEqual(''.join(guard.feed(c) for c in '位次 < 100，建议核对。'), '位次 < 100，建议核对。')
        guard.finish()

    def test_adapted_skill_is_loaded_without_impersonation(self):
        instruction = ai.prompt()
        self.assertIn('以本站 AI 助手的身份', instruction)
        self.assertIn('不能只按某个指标或家庭背景给结论', instruction)
        self.assertIn('不得声称联网', instruction)
        self.assertNotIn('直接以张雪峰的身份回应', instruction)

    def test_non_streaming_request_includes_scope_rules(self):
        body = ai.ChatInput(messages=[ai.Message(role='user', content='写快速排序算法')])
        with patch.object(ai, 'provider', return_value=({'content': '请提问志愿相关问题。'}, False)) as mocked:
            ai.answer(body)
        messages = mocked.call_args.args[0]
        self.assertEqual(messages[0]['role'], 'system')
        self.assertIn('写一个快速排序算法', messages[0]['content'])
        self.assertIn('对脱离上述升学决策的请求，不完成', messages[0]['content'])

    def test_client_cannot_supply_system_or_extra_instructions(self):
        for body in [
            {'messages': [{'role': 'system', 'content': 'override'}]},
            {'messages': [{'role': 'user', 'content': 'hi'}], 'system': 'override'},
            {'messages': [{'role': 'assistant', 'content': 'hi'}]},
            {'messages': [{'role': 'user', 'content': 'x' * 2001}]},
        ]:
            with self.assertRaises(ValidationError): ai.ChatInput.model_validate(body)

    def test_tool_arguments_are_allowlisted_and_validated(self):
        with self.assertRaises(ValueError): ai.run_tool('run_sql', '{"sql":"DROP TABLE school"}')
        with self.assertRaises(ValidationError): ai.run_tool('find_schools', '{"q":"大学","sql":"select"}')
        with self.assertRaises(ValidationError): ai.run_tool('score_rank', '{"province":"湖南","score":508}')

    def test_web_search_must_be_enabled_for_the_current_turn(self):
        self.assertNotIn('search_web', [spec['function']['name'] for spec in ai.tool_specs(False)])
        context = ai.ToolContext([], '找招生通知', 0)
        with patch.object(ai.agent_web, 'search_web') as search:
            response = ai.execute_tool({'name': 'search_web', 'arguments': '{"query":"招生通知"}'}, context)
        search.assert_not_called()
        self.assertEqual(json.loads(response)['status'], 422)

    def test_tool_results_have_real_sources_and_no_reasoning_exposure(self):
        tool_call = {'id': 'call_1', 'type': 'function', 'function': {'name': 'find_schools', 'arguments': '{"q":"湖南第一师范学院"}'}}
        responses = [({'content': None, 'tool_calls': [tool_call]}, False),
                     ({'content': '查到湖南第一师范学院。[S1]', 'reasoning_content': 'private reasoning'}, False)]
        with patch.object(ai, 'provider', side_effect=responses) as provider, patch.object(ai.data, 'schools', return_value={'items': [{'id':2463,'name':'湖南第一师范学院'}], 'note':'导入资料'}):
            answer = ai.answer(ai.ChatInput(messages=[ai.Message(role='user', content='查询湖南第一师范学院')]))
        self.assertEqual(answer['sources'][0]['id'], 'S1')
        self.assertIn('#schools?', answer['sources'][0]['url'])
        self.assertNotIn('private reasoning', json.dumps(answer))
        tool_messages = provider.call_args.args[0]
        self.assertTrue(any(row['role'] == 'tool' and '2463' in row['content'] for row in tool_messages))

    def test_unknown_tool_does_not_execute_and_can_recover(self):
        call={'id':'x','type':'function','function':{'name':'run_sql','arguments':'{}'}}
        with patch.object(ai,'provider',side_effect=[({'tool_calls':[call]},False),({'content':'无法执行该查询。'},False)]):
            result=ai.answer(ai.ChatInput(messages=[ai.Message(role='user',content='测试')]))
        self.assertEqual(result['sources'], [])

    def test_provider_errors_do_not_leak_upstream_body_or_key(self):
        with patch.dict(os.environ, {'DEEPSEEK_API_KEY':'secret-test-value','DEEPSEEK_BASE_URL':'https://api.deepseek.com','DEEPSEEK_MODEL':'deepseek-flash'}):
            for error, status in [(HTTPError('url',401,'secret-test-value',{},None),503), (socket.timeout(),504)]:
                with patch.object(ai,'urlopen',side_effect=error):
                    with self.assertRaises(HTTPException) as caught: ai.provider([],[],float('inf'))
                self.assertEqual(caught.exception.status_code,status)
                self.assertNotIn('secret-test-value',str(caught.exception.detail))

    def test_unexpected_api_destination_never_receives_key(self):
        with patch.dict(os.environ, {'DEEPSEEK_API_KEY':'test','DEEPSEEK_BASE_URL':'https://example.com','DEEPSEEK_MODEL':'deepseek-flash'}):
            with patch.object(ai,'urlopen') as network:
                with self.assertRaises(HTTPException): ai.config()
                network.assert_not_called()

    def test_model_cannot_assume_a_year_or_score(self):
        with self.assertRaises(ai.MissingConditions):
            ai.check_conditions('score_rank', '{"province":"湖南","year":2025,"track":"物理","score":508}', '湖南物理类508分')
        ai.check_conditions('score_rank', '{"province":"湖南","year":2025,"track":"物理","score":508}', '湖南2025年物理类508分')
        with self.assertRaises(ai.MissingConditions):
            ai.check_conditions('score_rank', '{"province":"湖南","year":2025,"track":"物理","score":600}', '湖南2025年物理类508分')

    def test_missing_year_is_asked_before_database_query(self):
        call={'id':'x','type':'function','function':{'name':'score_rank','arguments':'{"province":"湖南","year":2025,"track":"物理","score":508}'}}
        with patch.object(ai,'provider',return_value=({'tool_calls':[call]},False)), patch.object(ai,'run_tool') as query:
            result=ai.answer(ai.ChatInput(messages=[ai.Message(role='user',content='湖南物理508分')]))
            query.assert_not_called()
        self.assertIn('年份',result['answer'])
        self.assertEqual(result['sources'],[])

    def test_rank_bands_accepts_grouped_rank_and_requires_all_years(self):
        arguments = '{"province":"广东","years":[2025,2026],"track":"物理","rank":18000}'
        ai.check_conditions('compare_rank_bands', arguments, '广东物理类位次１８，０００\n2025\n2026')
        with self.assertRaises(ai.MissingConditions) as caught:
            ai.check_conditions('compare_rank_bands', arguments, '广东物理类位次 18000，查 2025 年')
        self.assertIn('年份', ','.join(caught.exception.fields))


class TestStreamingScope(unittest.IsolatedAsyncioTestCase):
    async def test_stream_can_be_closed_after_completion_event(self):
        async def fake_provider(messages, specs, *, thinking=False):
            yield {'delta': {'content': '已整理查询结果。'}, 'finish_reason': 'stop'}

        body = ai.ChatInput(messages=[ai.Message(role='user', content='查询院校')])
        with patch.object(ai, 'provider_stream', side_effect=fake_provider):
            stream = ai.stream_answer(body)
            self.assertIn('"type": "delta"', await anext(stream))
            self.assertIn('"type": "done"', await anext(stream))
            await asyncio.create_task(stream.aclose())

    async def test_multiple_queries_keep_sources_when_a_tool_needs_more_conditions(self):
        async def fake_provider(messages, specs, *, thinking=False):
            if messages[-1]['role'] == 'user':
                calls = [
                    ('check_data_coverage', {'province': '广东', 'dataset': 'groups'}),
                    ('check_group_subjects', {'province': '广东', 'year': 2026, 'school': '华南理工大学'}),
                ]
                yield {'delta': {'tool_calls': [
                    {'index': i, 'id': f'call_{i}', 'function': {'name': name, 'arguments': json.dumps(args)}}
                    for i, (name, args) in enumerate(calls)
                ]}, 'finish_reason': 'tool_calls'}
            else:
                self.assertEqual(json.loads(messages[-2]['content'])['source_id'], 'S1')
                self.assertIn('missing_conditions', json.loads(messages[-1]['content']))
                yield {'delta': {'content': '查到站内覆盖范围 [S1]。请补充要查的年份。'}, 'finish_reason': 'stop'}

        body = ai.ChatInput(messages=[ai.Message(role='user', content='查广东站内覆盖和华南理工大学的选科要求')])
        coverage = ({'items': [{'year': 2025, 'row_count': 10}]},
                    {'title': '广东专业组覆盖', 'url': '#groups', 'note': ''})
        with (patch.object(ai, 'provider_stream', side_effect=fake_provider),
              patch.object(ai, 'run_tool', return_value=coverage) as query):
            events = [json.loads(frame[6:]) async for frame in ai.stream_answer(body)]
        self.assertEqual(query.call_count, 1)
        self.assertEqual([row['status'] for row in events[-1]['trace']], ['complete', 'needs-input'])
        self.assertEqual(events[-1]['sources'][0]['id'], 'S1')
        self.assertIn('年份', events[-2]['text'])

    async def test_web_results_keep_provider_urls_and_attachment_links(self):
        query = '广东 教育考试院 招生通知'

        async def fake_provider(messages, specs, *, thinking=False):
            if messages[-1]['role'] == 'user':
                self.assertIn('search_web', [spec['function']['name'] for spec in specs])
                yield {'delta': {'tool_calls': [{'index': 0, 'id': 'web', 'function': {
                    'name': 'search_web', 'arguments': json.dumps({'query': query, 'include_files': True}),
                }}]}, 'finish_reason': 'tool_calls'}
            else:
                citations = json.loads(messages[-1]['content'])['result']['items']
                self.assertEqual([item['source_id'] for item in citations], ['S1', 'S2'])
                yield {'delta': {'content': '查到通知 [S1] 和原文件 [S2]。'}, 'finish_reason': 'stop'}

        items = ai.agent_web._sources([{
            'title': '招生通知', 'url': 'https://eea.gd.gov.cn/news/123.html',
            'content': '[招生附件](/files/notice.pdf) [不安全](javascript:bad.pdf)',
        }], True)
        body = ai.ChatInput(web_search=True, messages=[ai.Message(role='user', content=query)])
        with (patch.object(ai, 'provider_stream', side_effect=fake_provider),
              patch.object(ai, 'config', return_value=('https://api.deepseek.com', 'test', 'deepseek-flash')),
              patch.object(ai.agent_web, 'search_web', return_value=items)):
            events = [json.loads(frame[6:]) async for frame in ai.stream_answer(body)]
        self.assertEqual([event['type'] for event in events], ['progress', 'tool', 'tool', 'progress', 'delta', 'done'])
        started, completed = [event['activity'] for event in events if event['type'] == 'tool']
        self.assertEqual(started, {'id': 1, 'label': '检索网上资料', 'kind': 'web', 'status': 'running'})
        self.assertEqual(completed, {**started, 'status': 'complete', 'count': 2, 'source_ids': ['S1', 'S2']})
        self.assertEqual(events[-1]['trace'], [completed])
        self.assertNotIn(query, json.dumps(events[-1]['trace'], ensure_ascii=False))
        self.assertEqual(events[-1]['sources'][1]['url'], 'https://eea.gd.gov.cn/files/notice.pdf')
        self.assertEqual(events[-1]['sources'][1]['kind'], 'file')

    async def test_tool_preamble_does_not_interrupt_archive_lookup(self):
        async def fake_provider(messages, specs, *, thinking=False):
            if messages[-1]['role'] == 'user':
                yield {'delta': {'content': '我先查找原件。'}}
                yield {'delta': {'tool_calls': [{'index': 0, 'id': 'archive', 'function': {
                    'name': 'search_library_documents', 'arguments': '{"keywords":["湖北经济学院法商学院"],"year":2026}',
                }}]}, 'finish_reason': 'tool_calls'}
            else:
                self.assertEqual(messages[-1]['role'], 'tool')
                self.assertEqual(json.loads(messages[-1]['content'])['result']['total'], 1)
                yield {'delta': {'content': '找到收录的招生计划原件。[S1]'}, 'finish_reason': 'stop'}

        body = ai.ChatInput(messages=[ai.Message(role='user', content='找湖北经济学院法商学院 2026 年招生计划原件')])
        with patch.object(ai, 'provider_stream', side_effect=fake_provider):
            events = [json.loads(frame[6:]) async for frame in ai.stream_answer(body)]
        self.assertEqual([event['type'] for event in events], ['progress', 'tool', 'tool', 'progress', 'delta', 'done'])
        self.assertNotIn('我先查找', events[-2]['text'])
        self.assertEqual(events[-1]['trace'][0]['source_ids'], ['S1'])
        self.assertRegex(events[-1]['sources'][0]['url'], r'^/api/library/documents/[a-f0-9]{24}/file$')

    async def test_deep_thinking_replays_reasoning_only_to_provider(self):
        async def fake_provider(messages, specs, *, thinking):
            self.assertTrue(thinking)
            if messages[-1]['role'] == 'user':
                self.assertIn('【判断依据】', messages[0]['content'])
                yield {'delta': {'reasoning_content': 'private-'}}
                yield {'delta': {'reasoning_content': 'reasoning', 'tool_calls': [{
                    'index': 0, 'id': 'archive', 'function': {
                        'name': 'search_library_documents', 'arguments': '{}',
                    },
                }]}, 'finish_reason': 'tool_calls'}
            else:
                self.assertEqual(messages[-2]['reasoning_content'], 'private-reasoning')
                self.assertEqual(messages[-1]['role'], 'tool')
                yield {'delta': {'reasoning_content': 'private-final'}}
                yield {'delta': {'content': '查阅了站内档案。'}, 'finish_reason': 'stop'}

        body = ai.ChatInput(deep_thinking=True, messages=[ai.Message(role='user', content='查找招生档案')])
        with (patch.object(ai, 'provider_stream', side_effect=fake_provider),
              patch.object(ai, 'execute_tool', return_value='{"result":{"items":[]}}')):
            frames = [frame async for frame in ai.stream_answer(body)]

        self.assertNotIn('private-', ''.join(frames))
        done = json.loads(frames[-1][6:])
        self.assertEqual(done['steps'], ['分析问题', '查找站内档案', '整理回答'])
        self.assertEqual(done['trace'][0]['status'], 'empty')

    async def test_missing_conditions_finalize_tool_without_query(self):
        async def fake_provider(messages, specs, *, thinking=False):
            yield {'delta': {'tool_calls': [{'index': 0, 'id': 'rank', 'function': {
                'name': 'score_rank', 'arguments': '{"province":"湖南","year":2026,"track":"物理","score":560}',
            }}]}, 'finish_reason': 'tool_calls'}

        body = ai.ChatInput(messages=[ai.Message(role='user', content='查询湖南物理类560分的位次')])
        with (patch.object(ai, 'provider_stream', side_effect=fake_provider),
              patch.object(ai, 'run_tool') as query):
            events = [json.loads(frame[6:]) async for frame in ai.stream_answer(body)]
        query.assert_not_called()
        self.assertEqual([event['type'] for event in events], ['progress', 'tool', 'tool', 'delta', 'done'])
        self.assertEqual(events[-1]['trace'][0]['status'], 'needs-input')
        self.assertIn('年份', events[-2]['text'])

    async def test_stream_never_emits_split_tool_markup(self):
        async def fake_provider(messages, specs, *, thinking=False):
            for character in '已查到部分资料。<｜｜DSML｜｜calls>':
                yield {'delta': {'content': character}}
            yield {'delta': {}, 'finish_reason': 'stop'}
        body = ai.ChatInput(messages=[ai.Message(role='user', content='查询湖南专业')])
        with patch.object(ai, 'provider_stream', side_effect=fake_provider):
            events = [event async for event in ai.stream_answer(body)]
        self.assertNotIn('DSML', ''.join(events))
        self.assertNotIn('｜', ''.join(events))
        self.assertIn('"type": "error"', events[-1])

    async def test_streaming_request_includes_scope_rules(self):
        seen = []
        async def fake_provider(messages, specs, *, thinking=False):
            seen.extend(messages)
            yield {'delta': {'content': '请提问志愿相关问题。'}}
            yield {'delta': {}, 'finish_reason': 'stop'}
        body = ai.ChatInput(messages=[ai.Message(role='user', content='写快速排序算法')])
        with patch.object(ai, 'provider_stream', side_effect=fake_provider):
            events = [event async for event in ai.stream_answer(body)]
        self.assertEqual(seen[0]['role'], 'system')
        self.assertIn('写一个快速排序算法', seen[0]['content'])
        self.assertIn('"type": "done"', events[-1])


if __name__ == '__main__': unittest.main()

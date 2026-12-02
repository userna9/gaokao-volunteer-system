import json
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from src.routers import ai_history as history

class TestHistory(unittest.TestCase):
    def test_unknown_or_other_users_conversation_is_hidden(self):
        db=MagicMock()
        db.execute.return_value.mappings.return_value.first.return_value=None
        with self.assertRaises(HTTPException) as e: history.owned(db, 17, 'a'*32)
        self.assertEqual(e.exception.status_code,404)
        self.assertEqual(db.execute.call_args.args[1]['user'],17)

    def test_conflicting_save_never_inserts_messages(self):
        db=MagicMock();db.execute.return_value.rowcount=0
        @contextmanager
        def fake_database(): yield db
        with patch.object(history,'database',fake_database):
            with self.assertRaises(HTTPException) as e: history.save_turn(1,'a'*32,2,'提问','回答',[],False)
        self.assertEqual(e.exception.status_code,409)
        self.assertEqual(db.execute.call_count,1)

    def test_sources_are_restored_as_json(self):
        rows=[{'role':'assistant','content':'回答','sources':'[{"id":"S1","title":"依据"}]','truncated':0}]
        self.assertEqual(history.format_messages(rows)[0]['sources'][0]['id'],'S1')

    def test_steps_are_restored_with_sources(self):
        rows = [{
            'role': 'assistant', 'content': '回答', 'truncated': False,
            'sources': '{"items":[{"id":"S1"}],"steps":["读取资料原件"]}',
        }]
        message = history.format_messages(rows)[0]
        self.assertEqual(message['sources'], [{'id': 'S1'}])
        self.assertEqual(message['steps'], ['读取资料原件'])

    def test_tool_activity_is_saved_and_restored(self):
        db = MagicMock()
        db.execute.return_value.rowcount = 1
        trace = [{'id': 1, 'label': '查询院校库', 'kind': 'data', 'status': 'empty', 'count': 0}]

        @contextmanager
        def fake_database():
            yield db

        with patch.object(history, 'database', fake_database):
            history.save_turn(1, 'a' * 32, 0, '提问', '回答', [], False, trace=trace)

        assistant_row = db.execute.call_args.args[1]
        self.assertEqual(json.loads(assistant_row['sources'])['trace'], trace)
        restored = history.format_messages([{**assistant_row, 'truncated': assistant_row['cut']}])
        self.assertEqual(restored[0]['trace'], trace)

if __name__ == '__main__': unittest.main()

"""Authorization and data-minimization checks for the user directory."""
import unittest
from contextlib import contextmanager
from datetime import datetime
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from src.routers import auth


class Result:
    def __init__(self, value):
        self.value = value
    def scalar_one(self):
        return self.value
    def mappings(self):
        return self
    def all(self):
        return self.value


class FakeConnection:
    def __init__(self):
        self.queries = []
    def execute(self, statement, params=None):
        sql = str(statement)
        self.queries.append((sql, params))
        if 'COUNT(*)' in sql:
            return Result(1)
        return Result([{
            'id': 2, 'username': 'student', 'nickname': '考生',
            'role': 'user', 'status': 'active',
            'created_at': datetime(2026, 1, 2, 3, 4),
            'last_login_at': None,
        }])


class AdminUsersTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        auth.install(app)
        self.client = TestClient(app)
        self.conn = FakeConnection()

    @contextmanager
    def database(self):
        yield self.conn

    def test_anonymous_user_is_rejected_and_not_cached(self):
        response = self.client.get('/api/auth/admin/users')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers['cache-control'], 'no-store')

    def test_regular_user_cannot_read_directory(self):
        with patch.object(auth, 'session', return_value={'user_id': 1}), \
             patch.object(auth, 'database', self.database), \
             patch.object(auth, 'load_user', return_value={'role': 'user'}):
            response = self.client.get('/api/auth/admin/users')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.conn.queries, [])

    def test_admin_gets_only_required_fields_with_bounded_pagination(self):
        with patch.object(auth, 'session', return_value={'user_id': 1}), \
             patch.object(auth, 'database', self.database), \
             patch.object(auth, 'load_user', return_value={'role': 'admin'}):
            response = self.client.get('/api/auth/admin/users?limit=10&offset=20')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['total'], 1)
        self.assertEqual(set(body['items'][0]), {
            'id', 'username', 'nickname', 'role', 'status', 'created_at', 'last_login_at'
        })
        self.assertEqual(self.conn.queries[-1][1], {'limit': 10, 'offset': 20})
        self.assertNotIn('password', self.conn.queries[-1][0].lower())
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(self.client.get('/api/auth/admin/users?limit=101').status_code, 422)


if __name__ == '__main__':
    unittest.main()

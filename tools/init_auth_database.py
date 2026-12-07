"""Create a fresh auth database and one admin; never overwrite an existing account.

Run with the project venv. Password input is stdin or an interactive getpass prompt.
Uses the project's existing MySQL connection without displaying credentials.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import sys
import unicodedata

import pymysql
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
TABLES = {'users', 'user_profiles', 'user_sessions', 'user_action_tokens'}


def connection():
    values = {}
    env_file = ROOT / '.env'
    if env_file.exists():
        for line in env_file.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                values[key.strip()] = value.strip().strip('\"\'')
    value = next((os.environ.get(key) or values.get(key)
        for key in ['AUTH_DATABASE_URL', 'GAOKAO_DATA2_DB_URL', 'GAOKAO_DB_URL']
        if os.environ.get(key) or values.get(key)), None)
    if not value:
        raise RuntimeError('No configured MySQL connection.')
    url = make_url(value)
    if url.get_backend_name() != 'mysql':
        raise RuntimeError('A MySQL connection is required.')
    if (os.environ.get('AUTH_DATABASE_URL') or values.get('AUTH_DATABASE_URL')) and url.database != 'gaokao_app':
        raise RuntimeError('AUTH_DATABASE_URL must target gaokao_app.')
    return pymysql.connect(host=url.host or '127.0.0.1', port=url.port or 3306,
        user=url.username, password=url.password, charset='utf8mb4', autocommit=False,
        connect_timeout=5, read_timeout=30, write_timeout=30,
        cursorclass=pymysql.cursors.DictCursor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Create a fresh schema and seed admin')
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--username', default='admin')
    parser.add_argument('--password-stdin', action='store_true')
    parser.add_argument('--allow-test-password', action='store_true', help='Explicitly allow a short test-only seed password')
    args = parser.parse_args()
    if args.apply == args.verify_only:
        parser.error('Select exactly one of --apply or --verify-only.')
    if not re.fullmatch(r'[a-z][a-z0-9_]{3,31}', args.username):
        parser.error('Username must be normalized lowercase ASCII, 4-32 characters.')
    password = (sys.stdin.readline().rstrip('\r\n') if args.password_stdin
        else getpass.getpass('Admin password (not logged): '))
    password = unicodedata.normalize('NFC', password)
    if not password or len(password) > 128:
        parser.error('Password must contain 1-128 characters.')
    if args.apply and len(password) < 15 and not args.allow_test_password:
        parser.error('A short seed password requires --allow-test-password.')
    hasher = PasswordHasher(type=Type.ID, memory_cost=65536, time_cost=3,
        parallelism=1, salt_len=16, hash_len=32)
    encoded = hasher.hash(password) if args.apply else None
    conn = connection()
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT VERSION() AS version')
            version = cur.fetchone()['version']
            match = re.match(r'(\d+)\.(\d+)\.(\d+)', version)
            if 'mariadb' in version.lower() or not match or tuple(map(int, match.groups())) < (8, 0, 16):
                raise RuntimeError('This schema requires MySQL 8.0.16 or later.')
            cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA='gaokao_app'")
            existing = {row['TABLE_NAME'] for row in cur.fetchall()}
            if args.apply:
                if existing:
                    raise RuntimeError('gaokao_app already contains tables. No schema or account was overwritten; use a migration or --verify-only.')
                for schema in ('auth_schema_v2.sql', 'auth_rate_limits_v3.sql', 'auth_registration_email_v4.sql',
                               'auth_account_management_v5.sql'):
                    sql = (ROOT / 'database' / schema).read_text(encoding='utf-8-sig')
                    sql = '\n'.join(line for line in sql.splitlines() if not line.lstrip().startswith('--'))
                    for statement in (part.strip() for part in sql.split(';')):
                        if statement:
                            cur.execute(statement)
                # MySQL DDL commits independently. Seed account/profile atomically after DDL.
                conn.begin()
                cur.execute("INSERT INTO users (username,password_hash,role,status) VALUES (%s,%s,'admin','active')", (args.username, encoded))
                user_id = cur.lastrowid
                cur.execute('INSERT INTO user_profiles (user_id,nickname) VALUES (%s,%s)', (user_id, '测试管理员'))
                conn.commit()
            cur.execute('USE gaokao_app')
            cur.execute("SET time_zone = '+00:00'")
            cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA='gaokao_app'")
            assert TABLES <= {row['TABLE_NAME'] for row in cur.fetchall()}
            cur.execute('SELECT u.id,u.username,u.password_hash,u.role,u.status,u.auth_version,p.nickname FROM users u JOIN user_profiles p ON p.user_id=u.id WHERE u.username=%s', (args.username,))
            user = cur.fetchone()
            if not user or user['role'] != 'admin' or user['status'] != 'active':
                raise RuntimeError('Expected active administrator not found.')
            assert user['password_hash'].startswith('$argon2id$v=19$m=65536,t=3,p=1$')
            assert hasher.verify(user['password_hash'], password)
            assert user['password_hash'] != password
            try:
                hasher.verify(user['password_hash'], secrets.token_urlsafe(24))
            except VerifyMismatchError:
                pass
            else:
                raise RuntimeError('Negative password verification failed.')
            cur.execute('SELECT COUNT(*) AS count FROM users')
            count = cur.fetchone()['count']
            result = {'database': 'gaokao_app', 'mysql_version': version,
                'tables': sorted(TABLES), 'user_count': count, 'admin_username': user['username'],
                'admin_id': str(user['id']), 'role': user['role'], 'status': user['status'],
                'auth_version': user['auth_version'], 'password_algorithm': 'argon2id',
                'password_verified': True, 'wrong_password_rejected': True}
            print(json.dumps(result, ensure_ascii=True))
            report = ROOT / 'reports/auth_database_initialization.json'
            if args.apply:
                report.write_text(json.dumps(result, indent=2, ensure_ascii=True), encoding='utf-8')
    finally:
        conn.rollback()
        conn.close()


if __name__ == '__main__':
    try:
        main()
    except pymysql.MySQLError as exc:
        raise SystemExit(f'MySQL operation failed (error code {exc.args[0]}). Existing data was not cleared; inspect schema before retrying.') from None

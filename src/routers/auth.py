"""Database-backed browser authentication; opaque cookie tokens and Argon2id."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import io
import logging
import os
from pathlib import Path
import re
import secrets
import smtplib
import threading
import unicodedata
from functools import lru_cache
from typing import Annotated, Literal

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, VerifyMismatchError
from fastapi import APIRouter, BackgroundTasks, File, Path as ApiPath, Query, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from src.services import registration_mail

router = APIRouter(prefix='/api/auth', tags=['accounts'])
AVATARS = ('blue', 'teal', 'violet', 'rose', 'amber', 'slate')
# 自定义头像：avatar_key 存 'custom:<文件名>'，兼容旧数据的预设色块 key
AVATAR_PREFIX = 'custom:'
AVATAR_DIR = Path(__file__).resolve().parents[2] / 'data_content' / 'media' / 'avatars'
AVATAR_MAX_BYTES = 4 * 1024 * 1024      # 上传上限 4MB
AVATAR_SIZE = 512                        # 统一裁成 512×512
AVATAR_QUALITY = 88
HASHER = PasswordHasher(type=Type.ID, memory_cost=65536, time_cost=3, parallelism=1, salt_len=16, hash_len=32)
HASH_SLOTS = threading.BoundedSemaphore(2)
_dummy_hash = None
_dummy_lock = threading.Lock()
logger = logging.getLogger(__name__)
EMAIL_CODE_TTL = 600
EMAIL_CODE_RESEND_DELAY = 60
EMAIL_CODE_ATTEMPTS = 5
EMAIL_LOCAL_PART = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*", re.ASCII)
EMAIL_DOMAIN_PART = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', re.ASCII)


class AuthError(Exception):
    def __init__(self, status, code, message, retry=None):
        self.status, self.code, self.message, self.retry = status, code, message, retry


def fail(status, code, message, retry=None):
    raise AuthError(status, code, message, retry)


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(value):
    return value.isoformat(timespec='seconds') + 'Z'


def cookie_settings():
    environment = os.getenv('AUTH_ENV', 'development')
    if environment not in ('development', 'production'):
        fail(503, 'AUTH_CONFIG', '账号服务环境配置异常')
    production = environment == 'production'
    secure = os.getenv('AUTH_COOKIE_SECURE', 'true' if production else 'false').lower() == 'true'
    if production and not secure:
        fail(503, 'AUTH_CONFIG', '账号服务配置异常')
    return ('__Host-gaokao_session' if secure else 'gaokao_session_dev'), secure


def origins():
    values = os.getenv('AUTH_ALLOWED_ORIGINS', 'http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000')
    return [value.strip().rstrip('/') for value in values.split(',') if value.strip() and value.strip() != '*']


def check_origin(request, optional=False):
    origin = request.headers.get('origin')
    if request.headers.get('sec-fetch-site') == 'cross-site' or (origin and origin not in origins()) or (not origin and not optional):
        fail(403, 'ORIGIN_INVALID', '请求来源无效，请从本站重新操作')


@lru_cache(maxsize=4)
def _engine(value):
    url = make_url(value)
    if url.get_backend_name() != 'mysql' or url.database != 'gaokao_app':
        fail(503, 'AUTH_CONFIG', '用户数据库配置异常')
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800, pool_size=5, max_overflow=5,
        connect_args={'connect_timeout': 5, 'read_timeout': 10, 'write_timeout': 10, 'init_command': "SET time_zone = '+00:00'"})


@contextmanager
def database():
    value = os.getenv('AUTH_DATABASE_URL', '').strip()
    if not value:
        fail(503, 'AUTH_UNAVAILABLE', '账号服务尚未配置')
    try:
        with _engine(value).begin() as conn:
            yield conn
    except IntegrityError:
        raise
    except SQLAlchemyError:
        fail(503, 'AUTH_UNAVAILABLE', '账号服务暂时不可用，请稍后重试')


def run_hash(operation):
    if not HASH_SLOTS.acquire(timeout=1):
        fail(429, 'AUTH_BUSY', '登录请求较多，请稍后重试', 2)
    try:
        return operation()
    finally:
        HASH_SLOTS.release()


def dummy_hash():
    global _dummy_hash
    with _dummy_lock:
        if _dummy_hash is None:
            _dummy_hash = run_hash(lambda: HASHER.hash(secrets.token_urlsafe(32)))
    return _dummy_hash


def normalized_password(value):
    if any(unicodedata.category(c) == 'Cs' for c in value):
        fail(422, 'INVALID_INPUT', '密码包含无效字符')
    return unicodedata.normalize('NFC', value)


def new_password(value):
    value = normalized_password(value)
    if not 8 <= len(value) <= 128:
        fail(422, 'PASSWORD_POLICY', '新密码需要 8～128 个字符，支持空格和中文')
    weak = {'12345678', '123456789', '1234567890', 'password', 'password123', 'qwerty123', '123456789012345', '1234567890123456', 'password123456789', 'qwertyuiopasdfgh', 'passwordpassword'}
    if value.lower() in weak or len(set(value)) < 3:
        fail(422, 'PASSWORD_POLICY', '密码过于常见，请换一个不容易猜到的密码')
    return value


def verify(encoded, password):
    try:
        return run_hash(lambda: HASHER.verify(encoded, normalized_password(password)))
    except VerifyMismatchError:
        return False
    except VerificationError:
        fail(503, 'AUTH_CREDENTIAL_ERROR', '账号凭据异常，请联系管理员')


def digest(token):
    return hashlib.sha256(token.encode('ascii')).digest()


def username(value):
    value = value.strip().lower()
    if not re.fullmatch(r'[a-z][a-z0-9_]{3,31}', value):
        fail(422, 'USERNAME_POLICY', '账号需为 4～32 位字母、数字或下划线，并以字母开头')
    return value


def nickname(value, fallback=''):
    value = value.strip() if value is not None else fallback
    if not value or len(value) > 50 or any(ord(c) < 32 for c in value):
        fail(422, 'NICKNAME_POLICY', '昵称需为 1～50 个可见字符')
    return value


def rate_limit_bucket(conn, purpose, source, limit, seconds):
    key = hashlib.sha256((purpose + ':' + source).encode()).digest()
    current = now()
    conn.execute(text('INSERT IGNORE INTO auth_rate_limits (bucket_key,hits,expires_at) VALUES (:key,0,:expiry)'),
                 {'key': key, 'expiry': current + timedelta(seconds=seconds)})
    row = conn.execute(text(
        'SELECT hits,expires_at FROM auth_rate_limits WHERE bucket_key=:key FOR UPDATE'
    ), {'key': key}).mappings().one()
    expired = row['expires_at'] <= current
    hits = 0 if expired else row['hits']
    expiry = current + timedelta(seconds=seconds) if expired else row['expires_at']
    if hits >= limit:
        fail(429, 'RATE_LIMITED', '操作过于频繁，请稍后重试', max(1, int((expiry - current).total_seconds())))
    conn.execute(text('UPDATE auth_rate_limits SET hits=:hits,expires_at=:expiry WHERE bucket_key=:key'),
                 {'hits': hits + 1, 'expiry': expiry, 'key': key})


def client_address(request):
    # Uvicorn accepts forwarding headers from the trusted local proxy only.
    return request.client.host if request.client else 'unknown'


def rate_limit(request, purpose, limit, seconds):
    # Shared MySQL buckets work across workers.
    with database() as conn:
        rate_limit_bucket(conn, purpose, client_address(request), limit, seconds)


def public(row):
    """序列化用户。avatar_key 可能是预设色块（blue/teal/...），
    也可能是 'custom:<文件名>' 表示用户上传的真实照片。"""
    raw = row.get('avatar_key') or 'blue'
    custom_file = ''
    if isinstance(raw, str) and raw.startswith(AVATAR_PREFIX):
        candidate = raw[len(AVATAR_PREFIX):]
        # 防止路径穿越：只允许字母数字点横线下划线
        if candidate and re.fullmatch(r'[A-Za-z0-9._-]+', candidate) and '..' not in candidate:
            custom_file = candidate
    if custom_file:
        key, url, is_custom = 'custom', '/media/avatars/' + custom_file, True
    else:
        key = raw if raw in AVATARS else 'blue'
        url, is_custom = '/images/avatars/' + key + '.svg', False
    return {'id': str(row['id']), 'username': row['username'], 'nickname': row.get('nickname') or row['username'],
        'role': row['role'], 'avatar_key': key, 'avatar_url': url, 'avatar_custom': is_custom,
        'created_at': iso(row['created_at'])}


def load_user(conn, user_id, lock=False):
    sql = 'SELECT u.*,p.nickname,p.avatar_key FROM users u LEFT JOIN user_profiles p ON p.user_id=u.id WHERE u.id=:id'
    return conn.execute(text(sql + (' FOR UPDATE' if lock else '')), {'id': user_id}).mappings().first()


def session(request, csrf=False):
    name, _ = cookie_settings()
    token = request.cookies.get(name, '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        fail(401, 'UNAUTHENTICATED', '请先登录')
    current = now()
    with database() as conn:
        row = conn.execute(text('''SELECT s.*,u.status,u.auth_version AS current_version FROM user_sessions s
            JOIN users u ON u.id=s.user_id WHERE s.token_hash=:hash'''), {'hash': digest(token)}).mappings().first()
        if not row or row['status'] != 'active' or row['revoked_at'] is not None or row['auth_version'] != row['current_version'] or row['expires_at'] <= current or row['last_seen_at'] <= current-timedelta(hours=2):
            fail(401, 'SESSION_EXPIRED', '登录已失效，请重新登录')
        if csrf:
            supplied = request.headers.get('x-csrf-token', '')
            if not re.fullmatch(r'[A-Za-z0-9_-]{43}', supplied) or not hmac.compare_digest(digest(supplied), row['csrf_token_hash']):
                fail(403, 'CSRF_INVALID', '页面验证已失效，请重试')
        if row['last_seen_at'] < current-timedelta(minutes=5):
            conn.execute(text('UPDATE user_sessions SET last_seen_at=:now WHERE id=:id AND revoked_at IS NULL'), {'now': current, 'id': row['id']})
    return dict(row)


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)


class Credentials(Input):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class AccountEmail(Input):
    email: str = Field(min_length=3, max_length=254)


class AccountEmailCode(AccountEmail):
    email_code: str = Field(pattern=r'^[0-9]{6}$')


class Registration(Credentials, AccountEmailCode):
    nickname: str | None = Field(default=None, max_length=50)


class ResetPassword(AccountEmailCode):
    new_password: str = Field(min_length=1, max_length=128)


class BindEmail(AccountEmailCode):
    current_password: str = Field(min_length=1, max_length=128)


class AdminUserStatus(Input):
    status: Literal['active', 'disabled']


class Profile(Input):
    nickname: str = Field(min_length=1, max_length=50)
    # 'custom' 表示保留用户上传的照片，只改昵称
    avatar_key: Literal['blue', 'teal', 'violet', 'rose', 'amber', 'slate', 'custom'] = 'blue'


class Password(Input):
    current_password: str = Field(min_length=1, max_length=128)


class ChangePassword(Password):
    new_password: str = Field(min_length=1, max_length=128)


def normalize_email(value):
    address = value.strip().lower()
    local, separator, domain = address.rpartition('@')
    labels = domain.split('.')
    if (not separator or len(local) > 64 or not EMAIL_LOCAL_PART.fullmatch(local)
            or len(labels) < 2 or not all(EMAIL_DOMAIN_PART.fullmatch(label) for label in labels)):
        fail(422, 'EMAIL_INVALID', '请输入有效的邮箱地址')
    return address


def email_code_key():
    key = os.getenv('AUTH_REGISTRATION_CODE_KEY', '').encode()
    if len(key) < 32:
        fail(503, 'EMAIL_UNAVAILABLE', '邮箱验证服务暂不可用，请稍后重试')
    return key


def email_delivery_settings():
    try:
        return registration_mail.settings()
    except ValueError:
        fail(503, 'EMAIL_UNAVAILABLE', '邮箱验证服务暂不可用，请稍后重试')


def lock_email_challenge(conn, slot):
    return conn.execute(text(
        'SELECT nonce,code_hash,resend_at,expires_at,attempts '
        'FROM auth_registration_email_codes WHERE email_key=:key FOR UPDATE'
    ), {'key': slot}).mappings().first()


def email_challenge_hash(key, binding, nonce, code):
    return hmac.digest(key, binding + nonce + code.encode('ascii'), 'sha256')


def reserve_email_challenge(conn, key, slot, binding, limits):
    # Keep the original registration representation. Binding uses a separate keyed namespace.
    nonce = secrets.token_bytes(16)
    code = f'{secrets.randbelow(1_000_000):06d}'
    current = now()
    values = {'key': slot, 'nonce': nonce, 'hash': email_challenge_hash(key, binding, nonce, code),
              'resend': current + timedelta(seconds=EMAIL_CODE_RESEND_DELAY),
              'expiry': current + timedelta(seconds=EMAIL_CODE_TTL)}
    conn.execute(text(
        'INSERT IGNORE INTO auth_registration_email_codes '
        '(email_key,nonce,code_hash,resend_at,expires_at) VALUES (:key,:nonce,:hash,:current,:current)'
    ), {**values, 'current': current})
    existing = lock_email_challenge(conn, slot)
    if existing['resend_at'] > current:
        retry = max(1, int((existing['resend_at'] - current).total_seconds() + 0.999))
        fail(429, 'EMAIL_CODE_RESEND', '请稍后再发送验证码', retry)
    for limit in limits:
        rate_limit_bucket(conn, *limit)
    conn.execute(text(
        'UPDATE auth_registration_email_codes SET nonce=:nonce,code_hash=:hash,resend_at=:resend,'
        'expires_at=:expiry,attempts=0 WHERE email_key=:key'
    ), values)
    return code, nonce


def verify_email_challenge(conn, key, slot, binding, code):
    challenge = lock_email_challenge(conn, slot)
    if not challenge or challenge['expires_at'] <= now():
        fail(422, 'EMAIL_CODE_EXPIRED', '请为当前邮箱获取新的验证码')
    if challenge['attempts'] >= EMAIL_CODE_ATTEMPTS:
        fail(422, 'EMAIL_CODE_ATTEMPTS', '验证码错误次数过多，请重新发送')
    expected = email_challenge_hash(key, binding, challenge['nonce'], code)
    valid = hmac.compare_digest(expected, challenge['code_hash'])
    if not valid:
        conn.execute(text('UPDATE auth_registration_email_codes SET attempts=attempts+1 WHERE email_key=:key'),
                     {'key': slot})
    return valid


def require_correct_email_code(valid):
    if not valid:
        fail(422, 'EMAIL_CODE_INVALID', '验证码不正确，请检查邮件后重试')


def send_email_challenge(mail, address, code, slot, nonce, *, action='注册'):
    try:
        registration_mail.send_code(mail, address, code, EMAIL_CODE_TTL, action=action)
    except (OSError, smtplib.SMTPException, ValueError) as error:
        logger.warning('Email challenge delivery failed (%s)', type(error).__name__)
        with database() as conn:
            conn.execute(text(
                'DELETE FROM auth_registration_email_codes WHERE email_key=:key AND nonce=:nonce'
            ), {'key': slot, 'nonce': nonce})
        fail(503, 'EMAIL_DELIVERY_FAILED', '验证码邮件发送失败，请稍后重试')
    return {'expires_in': EMAIL_CODE_TTL, 'retry_after': EMAIL_CODE_RESEND_DELAY}


@router.post('/register/email-code')
def request_registration_code(body: AccountEmail, request: Request):
    check_origin(request)
    address = normalize_email(body.email)
    key = email_code_key()
    mail = email_delivery_settings()
    rate_limit(request, 'registration_email_ip', 20, 3600)
    slot = hmac.digest(key, b'registration-address:' + address.encode('ascii'), 'sha256')
    with database() as conn:
        code, nonce = reserve_email_challenge(conn, key, slot, b'registration-code:' + slot, (
            ('registration_email_target', slot.hex(), 8, 86400),
            ('registration_email_total', 'service', 100, 900),
        ))
    return send_email_challenge(mail, address, code, slot, nonce)


@router.post('/register', status_code=201)
def register(body: Registration, request: Request):
    check_origin(request)
    account = username(body.username)
    display = nickname(body.nickname, account)
    password = new_password(body.password)
    address = normalize_email(body.email)
    key = email_code_key()
    address_key = hmac.digest(key, b'registration-address:' + address.encode('ascii'), 'sha256')
    rate_limit(request, 'registration_code_attempt', 30, 600)
    try:
        with database() as conn:
            valid = verify_email_challenge(conn, key, address_key, b'registration-code:' + address_key, body.email_code)
            if valid:
                rate_limit_bucket(conn, 'register', client_address(request), 5, 3600)
                encoded = run_hash(lambda: HASHER.hash(password))
                created = conn.execute(text(
                    'INSERT INTO users (username,password_hash,email,email_verified_at) '
                    'VALUES (:name,:hash,:email,:now)'
                ), {'name': account, 'hash': encoded, 'email': address, 'now': now()})
                conn.execute(text('INSERT INTO user_profiles (user_id,nickname,avatar_key) VALUES (:id,:name,:avatar)'),
                             {'id': created.lastrowid, 'name': display, 'avatar': 'blue'})
                conn.execute(text('DELETE FROM auth_registration_email_codes WHERE email_key=:key'), {'key': address_key})
                result = public(load_user(conn, created.lastrowid))
    except IntegrityError as exc:
        code = getattr(exc.orig, 'args', ())
        if code and code[0] == 1062:
            fail(409, 'ACCOUNT_ALREADY_USED', '登录账号或邮箱已被使用')
        raise
    require_correct_email_code(valid)
    return {'user': result}


def reset_account(conn, address):
    return conn.execute(text(
        "SELECT id,auth_version FROM users WHERE email=:email AND email_verified_at IS NOT NULL "
        "AND status='active' FOR UPDATE"
    ), {'email': address}).mappings().first()


def reset_code_hash(key, account, address, nonce, code):
    binding = f"password-reset:{account['id']}:{account['auth_version']}:{address}".encode('ascii')
    return hmac.digest(key, binding + nonce + code.encode('ascii'), 'sha256')


def deliver_reset_code(mail, address, code):
    try:
        registration_mail.send_code(mail, address, code, EMAIL_CODE_TTL, action='密码重置')
    except (OSError, smtplib.SMTPException, ValueError) as error:
        logger.warning('Password reset email delivery failed (%s)', type(error).__name__)


@router.post('/password-reset/email-code')
def request_password_reset(body: AccountEmail, request: Request, background: BackgroundTasks):
    check_origin(request)
    address = normalize_email(body.email)
    key = email_code_key()
    mail = email_delivery_settings()

    rate_limit(request, 'reset_email_ip', 20, 3600)
    address_key = hmac.digest(key, b'reset-limit:' + address.encode('ascii'), 'sha256').hex()
    with database() as conn:
        # Apply the same address limits and response before checking whether an account exists.
        rate_limit_bucket(conn, 'reset_email_cooldown', address_key, 1, EMAIL_CODE_RESEND_DELAY)
        rate_limit_bucket(conn, 'reset_email_daily', address_key, 8, 86400)
        rate_limit_bucket(conn, 'reset_email_global', 'all', 100, 900)
        account = reset_account(conn, address)
        if account:
            code = f'{secrets.randbelow(1_000_000):06d}'
            nonce = secrets.token_bytes(16)
            conn.execute(text('''
                INSERT INTO auth_password_reset_codes (user_id,nonce,code_hash,expires_at)
                VALUES (:id,:nonce,:hash,:expiry)
                ON DUPLICATE KEY UPDATE nonce=:nonce,code_hash=:hash,expires_at=:expiry,attempts=0
            '''), {'id': account['id'], 'nonce': nonce, 'hash': reset_code_hash(key, account, address, nonce, code),
                   'expiry': now() + timedelta(seconds=EMAIL_CODE_TTL)})
    if account:
        background.add_task(deliver_reset_code, mail, address, code)
    return {'expires_in': EMAIL_CODE_TTL, 'retry_after': EMAIL_CODE_RESEND_DELAY}


@router.post('/password-reset', status_code=204)
def reset_password(body: ResetPassword, request: Request):
    check_origin(request)
    address = normalize_email(body.email)
    password = new_password(body.new_password)
    key = email_code_key()
    rate_limit(request, 'reset_code_attempt', 30, 600)

    valid = False
    with database() as conn:
        account = reset_account(conn, address)
        if account:
            params = {'id': account['id']}
            challenge = conn.execute(text(
                'SELECT nonce,code_hash,expires_at,attempts FROM auth_password_reset_codes WHERE user_id=:id FOR UPDATE'
            ), params).mappings().first()
            stamp = now()
            if challenge and challenge['expires_at'] > stamp and challenge['attempts'] < EMAIL_CODE_ATTEMPTS:
                expected = reset_code_hash(key, account, address, challenge['nonce'], body.email_code)
                valid = hmac.compare_digest(expected, challenge['code_hash'])
                if valid:
                    encoded = run_hash(lambda: HASHER.hash(password))
                    conn.execute(text('''
                        UPDATE users SET password_hash=:hash,password_changed_at=:now,auth_version=auth_version+1,
                            failed_login_count=0,failed_login_window_started_at=NULL,locked_until=NULL WHERE id=:id
                    '''), {**params, 'hash': encoded, 'now': stamp})
                    conn.execute(text('DELETE FROM auth_password_reset_codes WHERE user_id=:id'), params)
                    revoke_sessions(conn, account['id'], stamp)
                else:
                    conn.execute(text('UPDATE auth_password_reset_codes SET attempts=attempts+1 WHERE user_id=:id'), params)
    if not valid:
        fail(422, 'RESET_CODE_INVALID', '验证码无效或已过期，请检查邮箱和验证码，或重新发送')
    return Response(status_code=204)


@router.post('/login')
def login(body: Credentials, request: Request, response: Response):
    check_origin(request)
    name, secure = cookie_settings()
    rate_limit(request, 'login', 20, 60)
    account = body.username.strip().lower()
    with database() as conn:
        snapshot = conn.execute(text('SELECT * FROM users WHERE username=:name'), {'name': account}).mappings().first()
    valid = verify(snapshot['password_hash'] if snapshot else dummy_hash(), body.password)
    current = now()
    if not snapshot:
        fail(401, 'INVALID_CREDENTIALS', '账号或密码错误')
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    expiry = current + timedelta(hours=24)
    replacement = run_hash(lambda: HASHER.hash(normalized_password(body.password))) if valid and HASHER.check_needs_rehash(snapshot['password_hash']) else None
    success = False
    with database() as conn:
        user = load_user(conn, snapshot['id'], lock=True)
        if user and user['password_hash'] == snapshot['password_hash'] and user['auth_version'] == snapshot['auth_version'] and user['status'] == 'active' and not (user['locked_until'] and user['locked_until'] > current):
            if valid:
                conn.execute(text('UPDATE users SET failed_login_count=0,failed_login_window_started_at=NULL,locked_until=NULL,last_login_at=:now,password_hash=:hash WHERE id=:id'), {'now': current, 'hash': replacement or user['password_hash'], 'id': user['id']})
                conn.execute(text('INSERT INTO user_sessions (user_id,auth_version,token_hash,csrf_token_hash,expires_at) VALUES (:id,:version,:token,:csrf,:expiry)'), {'id': user['id'], 'version': user['auth_version'], 'token': digest(token), 'csrf': digest(csrf), 'expiry': expiry})
                # Do not leave an old browser session live after signing in again.
                previous = request.cookies.get(name, '')
                if re.fullmatch(r'[A-Za-z0-9_-]{43}', previous):
                    conn.execute(text('UPDATE user_sessions SET revoked_at=:now WHERE token_hash=:hash'), {'now': current, 'hash': digest(previous)})
                safe = public(user)
                success = True
            else:
                start = user['failed_login_window_started_at']
                failures = user['failed_login_count'] + 1 if start and start > current-timedelta(minutes=15) else 1
                locked = current+timedelta(minutes=5) if failures >= 5 else None
                conn.execute(text('UPDATE users SET failed_login_count=:count,failed_login_window_started_at=:start,locked_until=:locked WHERE id=:id'), {'count': 0 if locked else failures, 'start': current if failures == 1 or locked else start, 'locked': locked, 'id': user['id']})
    if not success:
        fail(401, 'INVALID_CREDENTIALS', '账号或密码错误')
    response.set_cookie(name, token, max_age=86400, secure=secure, httponly=True, samesite='lax', path='/')
    return {'user': safe, 'csrf_token': csrf, 'expires_at': iso(expiry)}


@router.get('/me')
def me(request: Request):
    current = session(request)
    with database() as conn:
        user = load_user(conn, current['user_id'])
        if not user or user['status'] != 'active' or user['auth_version'] != current['auth_version']:
            fail(401, 'SESSION_EXPIRED', '登录已失效，请重新登录')
        return {'user': public(user), 'expires_at': iso(current['expires_at'])}


@router.get('/admin/users')
def admin_users(request: Request, limit: int = Query(default=20, ge=1, le=100),
                offset: int = Query(default=0, ge=0, le=1000000)):
    """Return a minimal account directory to authenticated administrators."""
    current = session(request)
    with database() as conn:
        actor = load_user(conn, current['user_id'])
        if not actor or actor['role'] != 'admin':
            fail(403, 'ADMIN_REQUIRED', '需要管理员权限')
        total = conn.execute(text('SELECT COUNT(*) FROM users')).scalar_one()
        rows = conn.execute(text('''SELECT u.id,u.username,u.role,u.status,u.created_at,u.last_login_at,
                p.nickname FROM users u LEFT JOIN user_profiles p ON p.user_id=u.id
                ORDER BY u.id DESC LIMIT :limit OFFSET :offset'''),
            {'limit': limit, 'offset': offset}).mappings().all()
    return {'total': total, 'limit': limit, 'offset': offset, 'items': [
        {'id': str(row['id']), 'username': row['username'],
         'nickname': row['nickname'] or row['username'], 'role': row['role'],
         'status': row['status'], 'created_at': iso(row['created_at']),
         'last_login_at': iso(row['last_login_at']) if row['last_login_at'] else None}
        for row in rows]}


AccountId = Annotated[int, ApiPath(ge=1, le=(1 << 64) - 1)]


def moderate_user(request, user_id, action):
    check_origin(request)
    current = session(request, csrf=True)
    with database() as conn:
        actor = locked_session_user(conn, current)
        if actor['role'] != 'admin':
            fail(403, 'ADMIN_REQUIRED', '需要管理员权限')
        target = load_user(conn, user_id)
        if not target:
            fail(404, 'ACCOUNT_NOT_FOUND', '账号不存在，或已删除')
        if target['role'] != 'user':
            fail(403, 'ADMIN_PROTECTED', '管理员账号受保护')
        target = load_user(conn, user_id, lock=True)
        if not target:
            fail(404, 'ACCOUNT_NOT_FOUND', '账号不存在，或已删除')
        if target['role'] != 'user':
            fail(403, 'ADMIN_PROTECTED', '管理员账号受保护')

        params = {'id': user_id}
        if action == 'delete':
            conn.execute(text('DELETE FROM users WHERE id=:id'), params)
        else:
            status = 'active' if action == 'enable' else 'disabled'
            if target['status'] == 'closed':
                fail(409, 'ACCOUNT_CLOSED', '已关闭的账号无法恢复或停用')
            if target['status'] == status:
                return Response(status_code=204)
            conn.execute(text('''
                UPDATE users SET status=:status,auth_version=auth_version+1,
                    failed_login_count=0,failed_login_window_started_at=NULL,locked_until=NULL WHERE id=:id
            '''), {**params, 'status': status})
            conn.execute(text('DELETE FROM auth_password_reset_codes WHERE user_id=:id'), params)
            revoke_sessions(conn, user_id, now())
        conn.execute(text('INSERT INTO auth_user_admin_audit (actor_id,target_id,action) VALUES (:actor,:target,:action)'),
                     {'actor': actor['id'], 'target': user_id, 'action': action})
    if action == 'delete':
        drop_avatar_file(target['avatar_key'])
    return Response(status_code=204)


@router.patch('/admin/users/{user_id}', status_code=204)
def update_user_status(user_id: AccountId, body: AdminUserStatus, request: Request):
    action = 'enable' if body.status == 'active' else 'disable'
    return moderate_user(request, user_id, action)


@router.delete('/admin/users/{user_id}', status_code=204)
def delete_user(user_id: AccountId, request: Request):
    return moderate_user(request, user_id, 'delete')


@router.get('/csrf')
def get_csrf(request: Request):
    check_origin(request, optional=True)
    if request.headers.get('x-csrf-fetch') != '1':
        fail(403, 'CSRF_INVALID', '请求验证无效')
    current = session(request)
    value = secrets.token_urlsafe(32)
    with database() as conn:
        conn.execute(text('UPDATE user_sessions SET csrf_token_hash=:hash WHERE id=:id AND revoked_at IS NULL'), {'hash': digest(value), 'id': current['id']})
    return {'csrf_token': value}


def locked_session_user(conn, current):
    user = load_user(conn, current['user_id'], lock=True)
    live = conn.execute(text('SELECT revoked_at FROM user_sessions WHERE id=:id FOR UPDATE'), {'id': current['id']}).mappings().first()
    if not user or user['status'] != 'active' or user['auth_version'] != current['auth_version'] or not live or live['revoked_at']:
        fail(401, 'SESSION_EXPIRED', '登录已失效，请重新登录')
    return user


def account_email_status(user):
    local, separator, domain = (user['email'] or '').rpartition('@')
    return {'verified': user['email_verified_at'] is not None,
            'masked_email': f'{local[:1]}***@{domain}' if separator else None}


def require_unverified_email(user):
    if user['email_verified_at'] is not None:
        fail(409, 'EMAIL_ALREADY_VERIFIED', '该账号已绑定邮箱，请刷新查看')


def binding_challenge(key, user, address):
    account = f"bind-email:{user['id']}:{user['auth_version']}".encode('ascii')
    slot = hmac.digest(key, account, 'sha256')
    return slot, b'bind-email-code:' + slot + address.encode('ascii')


@router.get('/email')
def get_account_email(request: Request):
    current = session(request)
    with database() as conn:
        user = load_user(conn, current['user_id'])
        if not user or user['status'] != 'active' or user['auth_version'] != current['auth_version']:
            fail(401, 'SESSION_EXPIRED', '登录已失效，请重新登录')
        return account_email_status(user)


@router.post('/email/code')
def request_binding_code(body: AccountEmail, request: Request):
    check_origin(request)
    current = session(request, csrf=True)
    address = normalize_email(body.email)
    key = email_code_key()
    mail = email_delivery_settings()
    rate_limit(request, 'bind_email_ip', 20, 3600)
    email_key = hmac.digest(key, b'bind-email-rate:' + address.encode('ascii'), 'sha256').hex()
    with database() as conn:
        user = locked_session_user(conn, current)
        require_unverified_email(user)
        slot, binding = binding_challenge(key, user, address)
        code, nonce = reserve_email_challenge(conn, key, slot, binding, (
            ('bind_email_user', str(user['id']), 8, 86400),
            ('bind_email_target', email_key, 8, 86400),
            ('bind_email_total', 'service', 100, 900),
        ))
    return send_email_challenge(mail, address, code, slot, nonce, action='绑定邮箱')


@router.post('/email')
def bind_account_email(body: BindEmail, request: Request):
    check_origin(request)
    current = session(request, csrf=True)
    address = normalize_email(body.email)
    key = email_code_key()
    with database() as conn:
        rate_limit_bucket(conn, 'bind_code_ip', client_address(request), 30, 600)
        rate_limit_bucket(conn, 'bind_code_user', str(current['user_id']), 10, 300)
    try:
        with database() as conn:
            user = locked_session_user(conn, current)
            require_unverified_email(user)
            slot, binding = binding_challenge(key, user, address)
            valid = verify_email_challenge(conn, key, slot, binding, body.email_code)
            if valid:
                if not verify(user['password_hash'], body.current_password):
                    fail(400, 'CURRENT_PASSWORD_INVALID', '当前密码不正确')
                stamp = now()
                conn.execute(text('UPDATE users SET email=:email,email_verified_at=:stamp WHERE id=:id'),
                             {'email': address, 'stamp': stamp, 'id': user['id']})
                conn.execute(text('DELETE FROM auth_registration_email_codes WHERE email_key=:key'), {'key': slot})
    except IntegrityError as error:
        if getattr(error.orig, 'args', ())[:1] == (1062,):
            fail(409, 'EMAIL_ALREADY_USED', '该邮箱已绑定其他账号，请使用另一个邮箱')
        raise
    require_correct_email_code(valid)
    return account_email_status({'email': address, 'email_verified_at': stamp})


@router.patch('/profile')
def profile(body: Profile, request: Request):
    check_origin(request)
    current = session(request, csrf=True)
    display = nickname(body.nickname)
    with database() as conn:
        locked_session_user(conn, current)
        if body.avatar_key == 'custom':
            # 保留已上传的照片，只更新昵称
            row = conn.execute(text('SELECT avatar_key FROM user_profiles WHERE user_id=:id'),
                               {'id': current['user_id']}).mappings().first()
            keep = (row or {}).get('avatar_key') or ''
            if not (isinstance(keep, str) and keep.startswith(AVATAR_PREFIX)):
                keep = 'blue'
            conn.execute(text('UPDATE user_profiles SET nickname=:name,avatar_key=:avatar WHERE user_id=:id'),
                         {'name': display, 'avatar': keep, 'id': current['user_id']})
        else:
            conn.execute(text('UPDATE user_profiles SET nickname=:name,avatar_key=:avatar WHERE user_id=:id'),
                         {'name': display, 'avatar': body.avatar_key, 'id': current['user_id']})
        return {'user': public(load_user(conn, current['user_id']))}


def store_avatar(image_bytes, user_id):
    """把任意常见格式的图片裁成正方形、缩放到 AVATAR_SIZE，存成 JPEG 并返回文件名。"""
    try:
        probe = Image.open(io.BytesIO(image_bytes))
        probe.verify()
    except Exception:
        fail(422, 'AVATAR_INVALID', '无法识别的图片，请上传 JPG、PNG 或 WebP')
    try:
        image = Image.open(io.BytesIO(image_bytes))
        # 处理 PNG 透明通道、调色板、灰度等模式，统一转 RGB
        if image.mode in ('RGBA', 'LA', 'P'):
            image = image.convert('RGBA')
            canvas = Image.new('RGB', image.size, (255, 255, 255))
            canvas.paste(image, mask=image.split()[-1])
            image = canvas
        else:
            image = image.convert('RGB')
        width, height = image.size
        side = min(width, height)
        left, top = (width - side) // 2, (height - side) // 2
        image = image.crop((left, top, left + side, top + side))
        image = image.resize((AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)
        AVATAR_DIR.mkdir(parents=True, exist_ok=True)
        filename = f'{user_id}-{secrets.token_hex(8)}.jpg'
        image.save(AVATAR_DIR / filename, 'JPEG', quality=AVATAR_QUALITY, optimize=True)
        return filename
    except AuthError:
        raise
    except Exception:
        fail(422, 'AVATAR_FAILED', '图片处理失败，请换一张试试')


def drop_avatar_file(avatar_key):
    """删除磁盘上的自定义头像文件（忽略不存在的）。"""
    if not (isinstance(avatar_key, str) and avatar_key.startswith(AVATAR_PREFIX)):
        return
    name = avatar_key[len(AVATAR_PREFIX):]
    if not name or not re.fullmatch(r'[A-Za-z0-9._-]+', name) or '..' in name:
        return
    try:
        (AVATAR_DIR / name).unlink(missing_ok=True)
    except OSError:
        pass


@router.post('/avatar')
async def upload_avatar(request: Request, file: UploadFile = File(...)):
    """上传真实照片作为头像。前端以 multipart/form-data 提交字段 file。"""
    check_origin(request)
    current = session(request, csrf=True)
    rate_limit(request, 'avatar', 12, 600)
    data = await file.read(AVATAR_MAX_BYTES + 1)
    if not data:
        fail(422, 'AVATAR_EMPTY', '请选择一张图片')
    if len(data) > AVATAR_MAX_BYTES:
        fail(413, 'AVATAR_TOO_LARGE', '图片不能超过 4MB')
    filename = store_avatar(data, current['user_id'])
    with database() as conn:
        locked_session_user(conn, current)
        previous = conn.execute(text('SELECT avatar_key FROM user_profiles WHERE user_id=:id'),
                                {'id': current['user_id']}).mappings().first()
        conn.execute(text('UPDATE user_profiles SET avatar_key=:avatar WHERE user_id=:id'),
                     {'avatar': AVATAR_PREFIX + filename, 'id': current['user_id']})
        result = public(load_user(conn, current['user_id']))
    drop_avatar_file((previous or {}).get('avatar_key'))
    return {'user': result}


@router.delete('/avatar')
def delete_avatar(request: Request):
    """删除自定义照片，恢复到默认色块头像。"""
    check_origin(request)
    current = session(request, csrf=True)
    with database() as conn:
        locked_session_user(conn, current)
        previous = conn.execute(text('SELECT avatar_key FROM user_profiles WHERE user_id=:id'),
                                {'id': current['user_id']}).mappings().first()
        conn.execute(text("UPDATE user_profiles SET avatar_key='blue' WHERE user_id=:id"),
                     {'id': current['user_id']})
        result = public(load_user(conn, current['user_id']))
    drop_avatar_file((previous or {}).get('avatar_key'))
    return {'user': result}


def clear_cookie(response):
    name, secure = cookie_settings()
    response.delete_cookie(name, path='/', secure=secure, httponly=True, samesite='lax')


@router.post('/logout', status_code=204)
def logout(request: Request):
    check_origin(request)
    try:
        current = session(request, csrf=True)
    except AuthError as error:
        if error.status != 401:
            raise
    else:
        with database() as conn:
            conn.execute(text('UPDATE user_sessions SET revoked_at=:now WHERE id=:id'), {'now': now(), 'id': current['id']})
    response = Response(status_code=204)
    clear_cookie(response)
    return response


def revoke_sessions(conn, user_id, stamp):
    conn.execute(
        text('UPDATE user_sessions SET revoked_at=:now WHERE user_id=:id AND revoked_at IS NULL'),
        {'now': stamp, 'id': user_id},
    )


def password_operation(body, request, change):
    check_origin(request)
    current = session(request, csrf=True)
    rate_limit(request, 'password', 10, 300)
    with database() as conn:
        snapshot = load_user(conn, current['user_id'])
    if not snapshot or not verify(snapshot['password_hash'], body.current_password):
        fail(400, 'CURRENT_PASSWORD_INVALID', '当前密码不正确')
    if change:
        value = new_password(body.new_password)
        if value == normalized_password(body.current_password):
            fail(422, 'PASSWORD_UNCHANGED', '新密码不能与当前密码相同')
        encoded = run_hash(lambda: HASHER.hash(value))
    with database() as conn:
        user = locked_session_user(conn, current)
        if user['password_hash'] != snapshot['password_hash']:
            fail(409, 'ACCOUNT_CHANGED', '账号状态已变化，请重新登录')
        conn.execute(text('UPDATE users SET auth_version=auth_version+1 WHERE id=:id'), {'id': user['id']})
        if change:
            conn.execute(text('UPDATE users SET password_hash=:hash,password_changed_at=:now WHERE id=:id'), {'hash': encoded, 'now': now(), 'id': user['id']})
        revoke_sessions(conn, user['id'], now())
    response = Response(status_code=204)
    clear_cookie(response)
    return response


@router.post('/change-password', status_code=204)
def change_password(body: ChangePassword, request: Request):
    return password_operation(body, request, True)


@router.post('/logout-all', status_code=204)
def logout_all(body: Password, request: Request):
    return password_operation(body, request, False)


class AuthBoundary:
    """Limit credential body size without logging it; prevent response caching."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        content_admin = path.startswith('/api/content/admin/')
        ai_request = path.startswith('/api/ai/')
        if scope['type'] != 'http' or not (path.startswith('/api/auth/') or content_admin or ai_request):
            return await self.app(scope, receive, send)
        # 头像上传走 multipart，体积远大于普通认证请求
        avatar_upload = path == '/api/auth/avatar'
        body_limit = ((7_100_000 if path.endswith('/upload') else 131072) if content_admin
                      else 65536 if ai_request
                      else (AVATAR_MAX_BYTES + 65536) if avatar_upload
                      else 16384)
        chunks, size = [], 0
        while True:
            event = await receive()
            if event['type'] == 'http.disconnect':
                return
            size += len(event.get('body', b''))
            if size > body_limit:
                return await JSONResponse({'error': {'code': 'BODY_TOO_LARGE', 'message': '提交内容过大'}}, status_code=413)(scope, receive, send)
            chunks.append(event.get('body', b''))
            if not event.get('more_body'):
                break
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {'type': 'http.request', 'body': b''.join(chunks), 'more_body': False}
            return await receive()

        async def no_cache(event):
            if event['type'] == 'http.response.start':
                event['headers'] = list(event.get('headers', [])) + [(b'cache-control', b'no-store')]
            await send(event)

        headers = dict(scope.get('headers', []))
        content_type = headers.get(b'content-type', b'').lower()
        multipart_avatar = avatar_upload and content_type.startswith(b'multipart/form-data')
        if scope['method'] in ('POST', 'PATCH') and scope['path'] != '/api/auth/logout' and not content_type.startswith(b'application/json') and not multipart_avatar:
            return await JSONResponse({'error': {'code': 'JSON_REQUIRED', 'message': '请提交 JSON 格式数据'}}, status_code=415)(scope, replay, no_cache)
        await self.app(scope, replay, no_cache)


def install(app):
    from fastapi.exceptions import RequestValidationError
    from fastapi.exception_handlers import request_validation_exception_handler

    @app.exception_handler(AuthError)
    async def error_handler(request, error):
        response = JSONResponse({'error': {'code': error.code, 'message': error.message}}, status_code=error.status)
        if error.retry:
            response.headers['Retry-After'] = str(error.retry)
        if error.status == 401:
            clear_cookie(response)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request, error):
        if request.url.path.startswith(('/api/auth/', '/api/content/admin/', '/api/ai/')):
            return JSONResponse({'error': {'code': 'INVALID_INPUT', 'message': '请检查字段长度和格式，不要提交额外字段'}}, status_code=422)
        return await request_validation_exception_handler(request, error)

    app.add_middleware(AuthBoundary)
    app.include_router(router)

"""Account-owned folders and school selections for the volunteer workspace."""
from contextlib import contextmanager
from secrets import token_hex
from typing import Annotated

from fastapi import APIRouter, Path, Request, Response
from pydantic import Field, StringConstraints, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.crud.data2 import read_only_connection
from src.routers.auth import Input, check_origin, database, fail, locked_session_user, session
from src.routers.school_favorites import SchoolId


router = APIRouter(prefix='/api/auth/volunteer-plans', tags=['volunteer-plans'])
DEFAULT_NAME = '默认志愿表'
FOLDER_ID = '^(default|[0-9a-f]{32})$'
FolderId = Annotated[str, Path(pattern=FOLDER_ID)]


class FolderName(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)]

    @field_validator('name')
    @classmethod
    def printable_name(cls, value):
        if not value.isprintable():
            raise ValueError('Folder names must contain printable characters')
        return value


class MoveSchool(Input):
    folder_id: str = Field(pattern=FOLDER_ID)


@contextmanager
def write_plans(request):
    check_origin(request)
    current = session(request, csrf=True)
    with database() as conn:
        locked_session_user(conn, current)
        yield conn, current['user_id']


def ensure_default(conn, user):
    conn.execute(text("""
        INSERT INTO user_volunteer_folders (user_id, id, name) VALUES (:user, 'default', :name)
        ON DUPLICATE KEY UPDATE id=user_volunteer_folders.id
    """), {'user': user, 'name': DEFAULT_NAME})


def require_folder(conn, user, folder_id):
    name = conn.execute(text('SELECT name FROM user_volunteer_folders WHERE user_id=:user AND id=:folder'),
                        {'user': user, 'folder': folder_id}).scalar_one_or_none()
    if name is None:
        fail(404, 'FOLDER_NOT_FOUND', '找不到该志愿表文件夹')
    return name


@router.get('')
def list_plans(request: Request):
    user = session(request)['user_id']
    with database() as conn:
        folders = {
            'default': {'id': 'default', 'name': DEFAULT_NAME, 'schools': []},
        }
        rows = conn.execute(text("""
            SELECT f.id, f.name, s.school_id FROM user_volunteer_folders f
            LEFT JOIN user_volunteer_schools s ON s.user_id=f.user_id AND s.folder_id=f.id
            WHERE f.user_id=:user
            ORDER BY f.created_at, f.id, s.placed_at DESC, s.school_id DESC
        """), {'user': user}).mappings().all()

    placements = []
    for row in rows:
        folder_id = row['id']
        folder = folders.setdefault(folder_id, {'id': folder_id, 'name': row['name'], 'schools': []})
        folder['name'] = row['name']
        if row['school_id'] is not None:
            placements.append((folder_id, row['school_id']))

    if placements:
        school_ids = [school_id for _, school_id in placements]
        placeholders = ','.join(['%s'] * len(school_ids))
        with read_only_connection() as cur:
            cur.execute('SELECT id, name, province, city, school_type FROM school '
                        f'WHERE id IN ({placeholders})', school_ids)
            schools = {row['id']: row for row in cur.fetchall()}
        for folder_id, school_id in placements:
            folders[folder_id]['schools'].append({'school_id': school_id, 'school': schools.get(school_id)})
    return {'folders': list(folders.values())}


@router.get('/schools')
def list_saved_ids(request: Request):
    user = session(request)['user_id']
    with database() as conn:
        school_ids = conn.execute(text('SELECT school_id FROM user_volunteer_schools WHERE user_id=:user'),
                                  {'user': user}).scalars().all()
    return {'school_ids': school_ids}


@router.post('/folders', status_code=201)
def create_folder(body: FolderName, request: Request):
    folder_id = token_hex(16)
    try:
        with write_plans(request) as (conn, user):
            ensure_default(conn, user)
            conn.execute(text('INSERT INTO user_volunteer_folders (user_id, id, name) VALUES (:user, :folder, :name)'),
                         {'user': user, 'folder': folder_id, 'name': body.name})
    except IntegrityError:
        fail(409, 'FOLDER_EXISTS', '你已经有一个同名文件夹')
    return {'id': folder_id, 'name': body.name, 'schools': []}


@router.patch('/folders/{folder_id}')
def rename_folder(folder_id: FolderId, body: FolderName, request: Request):
    try:
        with write_plans(request) as (conn, user):
            if folder_id == 'default':
                ensure_default(conn, user)
            require_folder(conn, user, folder_id)
            conn.execute(text('UPDATE user_volunteer_folders SET name=:name WHERE user_id=:user AND id=:folder'),
                         {'user': user, 'folder': folder_id, 'name': body.name})
    except IntegrityError:
        fail(409, 'FOLDER_EXISTS', '你已经有一个同名文件夹')
    return {'id': folder_id, 'name': body.name}


@router.post('/schools/{school_id}')
def add_school(school_id: SchoolId, request: Request):
    with write_plans(request) as (conn, user):
        key = {'user': user, 'school': school_id}
        existing = conn.execute(text("""
            SELECT s.folder_id, f.name FROM user_volunteer_schools s
            JOIN user_volunteer_folders f ON f.user_id=s.user_id AND f.id=s.folder_id
            WHERE s.user_id=:user AND s.school_id=:school
        """), key).mappings().first()
        if existing is not None:
            return {**existing, 'added': False}
        with read_only_connection() as cur:
            cur.execute('SELECT id FROM school WHERE id=%s', (school_id,))
            if cur.fetchone() is None:
                fail(404, 'SCHOOL_NOT_FOUND', '该院校暂未收录，无法加入志愿表')
        ensure_default(conn, user)
        conn.execute(text("""
            INSERT INTO user_volunteer_schools (user_id, school_id, folder_id)
            VALUES (:user, :school, 'default')
        """), key)
        return {'folder_id': 'default', 'name': require_folder(conn, user, 'default'), 'added': True}


@router.patch('/schools/{school_id}')
def move_school(school_id: SchoolId, body: MoveSchool, request: Request):
    with write_plans(request) as (conn, user):
        key = {'user': user, 'school': school_id, 'folder': body.folder_id}
        previous = conn.execute(text('SELECT folder_id FROM user_volunteer_schools WHERE user_id=:user AND school_id=:school'),
                                key).scalar_one_or_none()
        if previous is None:
            fail(404, 'NOT_IN_PLAN', '该院校已不在你的志愿表里，请刷新后重试')
        require_folder(conn, user, body.folder_id)
        if previous != body.folder_id:
            conn.execute(text("""
                UPDATE user_volunteer_schools SET folder_id=:folder, placed_at=UTC_TIMESTAMP(6)
                WHERE user_id=:user AND school_id=:school
            """), key)
    return {'folder_id': body.folder_id}


@router.delete('/schools/{school_id}', status_code=204)
def remove_school(school_id: SchoolId, request: Request):
    with write_plans(request) as (conn, user):
        conn.execute(text('DELETE FROM user_volunteer_schools WHERE user_id=:user AND school_id=:school'),
                     {'user': user, 'school': school_id})
    return Response(status_code=204)

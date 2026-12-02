"""Private, account-scoped bookmarks for schools in the public catalog."""
from typing import Annotated

from fastapi import APIRouter, Path, Query, Request
from pydantic import StrictBool
from sqlalchemy import text

from src.crud.data2 import read_only_connection
from src.routers.auth import Input, check_origin, database, fail, locked_session_user, session


router = APIRouter(prefix='/api/auth/school-favorites', tags=['school-favorites'])
SchoolId = Annotated[int, Path(ge=1, le=9_007_199_254_740_991)]


class FavoriteUpdate(Input):
    saved: StrictBool


@router.get('')
def list_favorites(request: Request, limit: int = Query(default=20, ge=1, le=50),
                   offset: int = Query(default=0, ge=0, le=100_000)):
    user = session(request)['user_id']
    with database() as conn:
        total = conn.execute(text('SELECT COUNT(*) FROM user_school_favorites WHERE user_id=:user'),
                             {'user': user}).scalar_one()
        ids = conn.execute(text('''
            SELECT school_id FROM user_school_favorites WHERE user_id=:user
            ORDER BY created_at DESC, school_id DESC LIMIT :limit OFFSET :offset
        '''), {'user': user, 'limit': limit, 'offset': offset}).scalars().all()

    schools = {}
    if ids:
        placeholders = ','.join(['%s'] * len(ids))
        with read_only_connection() as cur:
            cur.execute('SELECT id, name, province, city, school_type, school_nature FROM school '
                        f'WHERE id IN ({placeholders})', ids)
            schools = {school['id']: school for school in cur.fetchall()}

    return {'total': total, 'items': [{'school_id': school_id, 'school': schools.get(school_id)}
                                     for school_id in ids]}


@router.get('/{school_id}')
def favorite_status(school_id: SchoolId, request: Request):
    user = session(request)['user_id']
    with database() as conn:
        row = conn.execute(text('SELECT 1 FROM user_school_favorites WHERE user_id=:user AND school_id=:school'),
                           {'user': user, 'school': school_id}).scalar()
    return {'saved': row is not None}


@router.post('/{school_id}')
def set_favorite(school_id: SchoolId, body: FavoriteUpdate, request: Request):
    check_origin(request)
    current = session(request, csrf=True)

    if body.saved:
        with read_only_connection() as cur:
            cur.execute('SELECT id FROM school WHERE id=%s', (school_id,))
            if cur.fetchone() is None:
                fail(404, 'SCHOOL_NOT_FOUND', '该院校暂未收录，无法收藏')

    with database() as conn:
        locked_session_user(conn, current)
        key = {'user': current['user_id'], 'school': school_id}
        if body.saved:
            conn.execute(text('''
                INSERT INTO user_school_favorites (user_id, school_id) VALUES (:user, :school)
                ON DUPLICATE KEY UPDATE school_id=user_school_favorites.school_id
            '''), key)
        else:
            conn.execute(text('DELETE FROM user_school_favorites WHERE user_id=:user AND school_id=:school'), key)
    return {'saved': body.saved}


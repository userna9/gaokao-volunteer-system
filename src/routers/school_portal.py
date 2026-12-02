"""School content read model and administrator curation; no remote server fetching."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from src.core.paths import PROJECT_ROOT
from typing import Literal
from urllib.parse import urlparse, urlencode
import base64, hashlib, io, json, os, secrets, warnings

from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from src.crud.data2 import read_only_connection
from src.crud.data2_queries import school_detail
from src.routers.auth import session, check_origin, database as auth_database, load_user, fail

router = APIRouter(prefix='/api/content', tags=['school-content'])
ROOT = PROJECT_ROOT
KINDS = ('media', 'campus', 'department', 'policy', 'facility')


def safe_url(value, optional=True):
    value = value.strip()
    if not value and optional: return ''
    if value.startswith('/media/schools/') and '..' not in value and '?' not in value: return value
    try:
        parsed = urlparse(value)
        if parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.username and not parsed.password and not any(ord(c) < 33 for c in value):
            return value
    except ValueError: pass
    raise ValueError('需要有效的 http/https 链接')


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Source(Model):
    title: str = Field(min_length=1, max_length=160)
    source_url: str = Field(default='', max_length=2048)
    source_note: str = Field(default='', max_length=600)
    @field_validator('source_url')
    @classmethod
    def source_link(cls, value): return safe_url(value)
    @field_validator('title')
    @classmethod
    def title_text(cls, value):
        value=value.strip()
        if not value: raise ValueError('标题不能为空')
        return value


class Profile(Model):
    belong: str = Field(default='',max_length=100)
    school_site: str = Field(default='',max_length=2048)
    admission_site: str = Field(default='',max_length=2048)
    department_site: str = Field(default='',max_length=2048)
    phone: str = Field(default='',max_length=200)
    email: str = Field(default='',max_length=200)
    source_url: str = Field(default='',max_length=2048)
    source_note: str = Field(default='',max_length=600)
    department_note: str = Field(default='',max_length=600)
    @field_validator('school_site','admission_site','department_site','source_url')
    @classmethod
    def links(cls,value):return safe_url(value)


class Media(Source):
    media_type: Literal['cover','photo','video']
    provider: Literal['official','amap','commons','other'] = 'other'
    creator: str = Field(default='',max_length=600)
    attribution: str = Field(default='',max_length=2000)
    license_name: str = Field(default='',max_length=80)
    license_url: str = Field(default='',max_length=2048)
    playback_mode: Literal['inline','external'] = 'inline'
    url: str = Field(max_length=2048)
    poster_url: str = Field(default='',max_length=2048)
    campus: str = Field(default='',max_length=100)
    rights: Literal['source_link','owned','licensed'] = 'source_link'
    @field_validator('url')
    @classmethod
    def resource(cls,value):return safe_url(value,False)
    @field_validator('poster_url','license_url')
    @classmethod
    def poster(cls,value):return safe_url(value)


class Campus(Source):
    address: str = Field(min_length=1,max_length=500)
    latitude: float | None = Field(default=None,ge=-90,le=90)
    longitude: float | None = Field(default=None,ge=-180,le=180)
    coordinate_system: str = Field(default='',max_length=30)


class Department(Source):
    group: str = Field(default='',max_length=100)
    website: str = Field(default='',max_length=2048)
    majors: list[str] = Field(default_factory=list,max_length=150)
    @field_validator('website')
    @classmethod
    def link(cls,value):return safe_url(value)
    @field_validator('majors')
    @classmethod
    def major_names(cls,values):
        if any(not x.strip() or len(x)>150 for x in values):raise ValueError('专业名称无效')
        return list(dict.fromkeys(x.strip() for x in values))


class Section(Model):
    title: str = Field(min_length=1,max_length=80)
    text: str = Field(min_length=1,max_length=1500)


class Policy(Source):
    year: int = Field(ge=2000,le=2100)
    policy_type: Literal['charter','transfer','news','guide'] = 'charter'
    scope: str = Field(default='普通本科',max_length=100)
    summary: str = Field(default='',max_length=1200)
    sections: list[Section] = Field(default_factory=list,max_length=15)


class Facility(Source):
    campus: str = Field(default='',max_length=100)
    description: str = Field(min_length=1,max_length=1000)


MODELS = {'media':Media,'campus':Campus,'department':Department,'policy':Policy,'facility':Facility}


class ItemInput(Model):
    kind: Literal['media','campus','department','policy','facility']
    data: dict
    published: bool = False
    expected_revision: int = Field(default=0,ge=0)


class ProfileInput(Model):
    data: Profile
    expected_revision: int = Field(ge=0)


class Upload(Model):
    image_base64: str = Field(max_length=7_000_000)


def validate_item(kind, data):
    try: return MODELS[kind].model_validate(data).model_dump()
    except (ValidationError,ValueError): fail(422,'CONTENT_INVALID','请检查字段长度、链接、年份和必填内容')


@lru_cache(maxsize=2)
def engine(value):
    url=make_url(value)
    if url.get_backend_name()!='mysql' or url.database!='gaokao_data2': fail(503,'CONTENT_CONFIG','内容数据库配置异常')
    return create_engine(url,pool_pre_ping=True,pool_recycle=1800,connect_args={'connect_timeout':5,'read_timeout':15,'write_timeout':15,'init_command':"SET time_zone = '+00:00'"})


@contextmanager
def content_database():
    value=os.getenv('CONTENT_DATABASE_URL','')
    if not value: fail(503,'CONTENT_CONFIG','内容维护服务尚未配置')
    try:
        with engine(value).begin() as conn:yield conn
    except SQLAlchemyError:fail(503,'CONTENT_UNAVAILABLE','内容服务暂不可用，请稍后重试')


def admin(request,write=False):
    if write:check_origin(request)
    current=session(request,csrf=write)
    with auth_database() as conn:
        user=load_user(conn,current['user_id'])
        if not user or user['role']!='admin': fail(403,'ADMIN_REQUIRED','需要管理员权限')
    return current['user_id']


def school_exists(conn,school_id):
    row=conn.execute(text('SELECT id,name FROM school WHERE id=:id'),{'id':school_id}).mappings().first()
    if not row:raise HTTPException(404,'未找到该院校')
    return dict(row)


def loads(value):return json.loads(value) if isinstance(value,str) else value


def item_out(row):
    return {'id':str(row['id']),'school_id':row['school_id'],'kind':row['kind'],'data':validate_item(row['kind'],loads(row['data'])),
        'published':bool(row['published']),'revision':row['revision'],'updated_at':row['updated_at'].isoformat()+'Z'}


@router.get('/schools/{school_id}')
def public_portal(school_id:int):
    result=school_detail(school_id)
    with read_only_connection() as cur:
        cur.execute('SELECT * FROM school WHERE id=%s',(school_id,));result['school']=cur.fetchone()
        cur.execute('SELECT data,revision,updated_at FROM school_portal_profiles WHERE school_id=%s',(school_id,));profile=cur.fetchone()
        cur.execute('SELECT * FROM school_portal_content WHERE school_id=%s AND published=1 ORDER BY id',(school_id,));rows=cur.fetchall()
    data={kind:[] for kind in KINDS}
    for row in rows:
        try:data[row['kind']].append(item_out(row))
        except Exception:continue  # Invalid manually altered records never become HTML or links.
    result['portal']={'profile':Profile.model_validate(loads(profile['data'])).model_dump() if profile else Profile().model_dump(),
        **data,'updated_at':profile['updated_at'].isoformat()+'Z' if profile else None}
    for item in data['campus']:
        query=item['data']['address']
        item['map_url']='https://uri.amap.com/search?'+urlencode({'keyword':query,'callnative':'0'})
        item['navigation_url']='https://www.amap.com/search?'+urlencode({'query':query})
    return result


@router.get('/admin/schools/{school_id}')
def admin_get(school_id:int,request:Request):
    admin(request)
    with content_database() as conn:
        school=school_exists(conn,school_id)
        profile=conn.execute(text('SELECT data,revision FROM school_portal_profiles WHERE school_id=:id'),{'id':school_id}).mappings().first()
        items=conn.execute(text('SELECT * FROM school_portal_content WHERE school_id=:id ORDER BY kind,id'),{'id':school_id}).mappings().all()
    return {'school':school,'profile':{'data':loads(profile['data']) if profile else Profile().model_dump(),'revision':profile['revision'] if profile else 0},'items':[item_out(row) for row in items]}


def audit(conn,school_id,actor,action,before,after,item_id=None):
    conn.execute(text('INSERT INTO school_portal_audit (school_id,item_id,actor_id,action,before_data,after_data) VALUES (:school,:item,:actor,:action,:before,:after)'),
        {'school':school_id,'item':item_id,'actor':actor,'action':action,'before':json.dumps(before,ensure_ascii=False,default=str) if before else None,'after':json.dumps(after,ensure_ascii=False,default=str) if after else None})


@router.post('/admin/schools/{school_id}/profile')
def save_profile(school_id:int,body:ProfileInput,request:Request):
    actor=admin(request,True)
    with content_database() as conn:
        school_exists(conn,school_id)
        old=conn.execute(text('SELECT data,revision FROM school_portal_profiles WHERE school_id=:id FOR UPDATE'),{'id':school_id}).mappings().first()
        if (old['revision'] if old else 0)!=body.expected_revision:fail(409,'CONTENT_CHANGED','内容已被其他操作更新，请重新加载')
        data=body.data.model_dump(); revision=body.expected_revision+1
        conn.execute(text('INSERT INTO school_portal_profiles (school_id,data,revision,updated_by) VALUES (:id,:data,:revision,:actor) ON DUPLICATE KEY UPDATE data=:data,revision=:revision,updated_by=:actor'),{'id':school_id,'data':json.dumps(data,ensure_ascii=False),'revision':revision,'actor':actor})
        audit(conn,school_id,actor,'profile_update',loads(old['data']) if old else None,data)
    return {'revision':revision}


@router.post('/admin/schools/{school_id}/items')
def save_item(school_id:int,body:ItemInput,request:Request,item_id:int|None=None):
    actor=admin(request,True);data=validate_item(body.kind,body.data)
    with content_database() as conn:
        school_exists(conn,school_id)
        old=conn.execute(text('SELECT * FROM school_portal_content WHERE id=:item AND school_id=:school FOR UPDATE'),{'item':item_id,'school':school_id}).mappings().first() if item_id else None
        if item_id and not old:raise HTTPException(404,'未找到该内容')
        if (old['revision'] if old else 0)!=body.expected_revision:fail(409,'CONTENT_CHANGED','内容已被其他操作更新，请重新加载')
        if old and old['kind']!=body.kind:fail(422,'CONTENT_KIND','已存在内容不可切换类型，请新建')
        params={'school':school_id,'kind':body.kind,'data':json.dumps(data,ensure_ascii=False),'published':body.published,'revision':body.expected_revision+1,'actor':actor,'id':item_id}
        if old:
            conn.execute(text('UPDATE school_portal_content SET data=:data,published=:published,revision=:revision,updated_by=:actor WHERE id=:id AND school_id=:school'),params)
        else:
            result=conn.execute(text('INSERT INTO school_portal_content (school_id,kind,data,published,revision,updated_by) VALUES (:school,:kind,:data,:published,:revision,:actor)'),params);item_id=result.lastrowid
        audit(conn,school_id,actor,'item_update' if old else 'item_create',{'data':loads(old['data']),'published':bool(old['published'])} if old else None,{'data':data,'published':body.published},item_id)
    return {'id':str(item_id),'revision':body.expected_revision+1}


@router.post('/admin/schools/{school_id}/upload')
def upload(school_id:int,body:Upload,request:Request):
    admin(request,True)
    with content_database() as conn:school_exists(conn,school_id)
    from PIL import Image,ImageOps,UnidentifiedImageError
    try:
        raw=base64.b64decode(body.image_base64,validate=True)
        if len(raw)>5_000_000:fail(413,'IMAGE_TOO_LARGE','图片请控制在5MB以内')
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            image=Image.open(io.BytesIO(raw))
            if image.width*image.height>24_000_000:fail(422,'IMAGE_SIZE','图片尺寸过大')
            if image.format not in ('JPEG','PNG','WEBP'):fail(422,'IMAGE_FORMAT','请选择JPG、PNG或WebP图片')
            image=ImageOps.exif_transpose(image).convert('RGB');image.thumbnail((1920,1440))
            folder=ROOT/'data_content/media'/str(school_id);folder.mkdir(parents=True,exist_ok=True)
            name=secrets.token_hex(16)+'.webp';image.save(folder/name,'WEBP',quality=88)
        return {'url':f'/media/schools/{school_id}/{name}'}
    except (ValueError,UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning):fail(422,'IMAGE_FORMAT','无法读取图片，请使用有效的JPG、PNG或WebP文件')

"""FastAPI entry point for the user's gaokao_data2-only search workspace."""
from __future__ import annotations

import mimetypes

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.core.config import load_env
from src.core.paths import PROJECT_ROOT

ROOT = PROJECT_ROOT
load_env()
from src.routers.data2 import router as data2_router
from src.routers.auth import install as install_auth, origins as auth_origins
from src.routers.school_portal import router as school_portal_router
from src.routers.school_favorites import router as school_favorites_router
from src.routers.volunteer_plans import router as volunteer_plans_router
from src.routers.amap import router as amap_router
from src.routers.resource_library import router as resource_library_router
from src.routers.recommendations import router as recommendations_router
from src.routers.ai_advisor import router as ai_advisor_router
from src.routers.major_heat import router as major_heat_router
from src.routers.ai_history import router as ai_history_router
from src.routers.plan import router as plan_router
from data_platform.api import router as data_platform_router

app = FastAPI(title='高考志愿数据查询', version='3.0.0')
install_auth(app)
app.add_middleware(CORSMiddleware,
                   allow_origins=auth_origins(), allow_credentials=True,
                   allow_methods=['GET', 'POST', 'PATCH', 'DELETE', 'OPTIONS'],
                   allow_headers=['Content-Type', 'X-CSRF-Token', 'X-CSRF-Fetch'])
app.include_router(data2_router)
app.include_router(school_portal_router)
app.include_router(school_favorites_router)
app.include_router(volunteer_plans_router)
app.include_router(amap_router)
app.include_router(resource_library_router)
app.include_router(recommendations_router)
app.include_router(ai_advisor_router)
app.include_router(major_heat_router)
app.include_router(ai_history_router)
app.include_router(plan_router)
# 已验收官方证据库只读接口；须在根路径静态挂载之前注册，否则 /api/data 会被前端兜底吞掉。
app.include_router(data_platform_router)

_media = ROOT / 'data_content' / 'media'
_media.mkdir(parents=True, exist_ok=True)
app.mount('/media/schools', StaticFiles(directory=str(_media)), name='school-media')

# 用户上传的头像（真实照片），与学校素材分开存放，便于单独清理和备份
_avatars = ROOT / 'data_content' / 'media' / 'avatars'
_avatars.mkdir(parents=True, exist_ok=True)
app.mount('/media/avatars', StaticFiles(directory=str(_avatars)), name='user-avatars')


@app.get('/api/health')
def health():
    return {'status': 'ok', 'data_source': 'gaokao_data2',
            'recommendation': 'historical_reference_pilot', 'plan': 'enabled'}


mimetypes.add_type('image/webp', '.webp')
_dist = ROOT / 'frontend' / 'dist'
if _dist.is_dir():
    app.mount('/', StaticFiles(directory=str(_dist), html=True), name='ui')

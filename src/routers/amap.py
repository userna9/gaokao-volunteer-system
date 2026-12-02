"""Restricted server-side proxy for the AMap JS SDK."""
import json, os, re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from fastapi import APIRouter, HTTPException, Request as FastAPIRequest
from fastapi.responses import Response

router = APIRouter()
ALLOWED = {'v3/geocode/geo', 'v3/geocode/regeo', 'v3/place/around', 'v3/place/text', 'v3/place/detail'}

@router.get('/api/map/config')
def config():
    key = os.getenv('AMAP_JS_KEY', '').strip()
    if not key or not os.getenv('AMAP_JS_SECURITY_CODE', '').strip():
        raise HTTPException(503, '地图服务尚未配置')
    return {'key': key}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

@router.get('/_AMapService/{path:path}')
def proxy(path: str, request: FastAPIRequest):
    if path not in ALLOWED:
        raise HTTPException(404, '地图接口不可用')
    referer = request.headers.get('referer', '')
    try:
        caller = urlsplit(referer)
        service = urlsplit(str(request.base_url))
        if not caller.netloc or (caller.scheme, caller.netloc.lower()) != (service.scheme, service.netloc.lower()):
            raise ValueError('unexpected origin')
    except ValueError:
        raise HTTPException(403, '请从本站校区地图发起查询') from None
    secret = os.getenv('AMAP_JS_SECURITY_CODE', '').strip()
    key = os.getenv('AMAP_JS_KEY', '').strip()
    if not secret or not key:
        raise HTTPException(503, '地图服务尚未配置')
    callbacks = request.query_params.getlist('callback')
    if len(callbacks) > 1 or (callbacks and not re.fullmatch(r'[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*', callbacks[0], re.ASCII)):
        raise HTTPException(400, '地图请求无效')
    if len(str(request.url.query)) > 4096:
        raise HTTPException(400, '地图请求过长')
    params = [(k, v) for k, v in request.query_params.multi_items() if k.lower() not in {'callback', 'jscode', 'key', 'output'}]
    params.extend([('key', key), ('jscode', secret), ('output', 'JSON')])
    url = 'https://restapi.amap.com/' + path + '?' + urlencode(params)
    try:
        req = Request(url, headers={
            'User-Agent': 'GaokaoVolunteerMap/1.0',
            'Referer': f'{service.scheme}://{service.netloc}/',
        })
        with build_opener(NoRedirect).open(req, timeout=8) as result:
            body = result.read(2_000_001)
            if len(body) > 2_000_000:
                raise ValueError('response too large')
        headers = {'Cache-Control': 'no-store'}
        if callbacks:
            # The SDK uses JSONP, while upstream sometimes labels it as JSON.
            # Wrap validated JSON here so no upstream script is executed.
            data = json.loads(body)
            payload = json.dumps(data, ensure_ascii=True, separators=(',', ':'))
            return Response(f'{callbacks[0]}({payload});', media_type='application/javascript', headers=headers)
        return Response(body, media_type='application/json', headers=headers)
    except Exception:
        raise HTTPException(502, '地图服务暂时不可用') from None

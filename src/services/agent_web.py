"""Return sources from the public web search provider, with bounded excerpts."""
from __future__ import annotations

import ipaddress
import json
import re
from urllib.parse import unquote, urljoin, urlsplit

import httpx
from fastapi import HTTPException

SEARCH_URL = 'https://api.deepseek.com/v1/tools/search'
FILE_PATH = re.compile(r'\.(pdf|docx?|xlsx?|pptx?|csv|zip)$', re.IGNORECASE)
MARKDOWN_LINK = re.compile(r'(?<!!)\[([^\[\]\n]{1,160})\]\(<?([^<>\s()]{1,2048})>?\)')


def public_url(value):
    if not isinstance(value, str) or len(value) > 2048 or re.search(r'[\s\\\x00-\x1f\x7f]', value):
        return None
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if parts.scheme not in ('http', 'https') or not host or parts.username is not None or '.' not in host:
            return None
        if host.rstrip('.').endswith(('.localhost', '.local', '.internal')):
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            if re.fullmatch(r'[0-9.]+', host):
                return None
    except ValueError:
        return None
    return value


def _file_type(url):
    match = FILE_PATH.search(unquote(urlsplit(url).path))
    return match[1].upper() if match else None


def _text(value, limit):
    return ' '.join(value.split())[:limit] if isinstance(value, str) else ''


def _sources(results, include_files):
    items = {}
    attachments = {}
    for item in results[:4]:
        if not isinstance(item, dict):
            continue
        url = public_url(item.get('url'))
        if url is None or url in items:
            continue
        title = _text(item.get('title'), 160) or urlsplit(url).hostname
        file_type = _file_type(url)
        metadata = [_text(item.get('site_name'), 70), _text(item.get('date'), 10)]
        note = ' · '.join(part for part in metadata if part)
        items[url] = {'title': title, 'url': url, 'note': note, 'kind': 'file' if file_type else 'web',
                      'snippet': _text(item.get('summary') or item.get('snippet'), 750)}

        content = item.get('content')
        if not include_files or file_type or not isinstance(content, str):
            continue
        for label, href in MARKDOWN_LINK.findall(content[:200000]):
            attachment = public_url(urljoin(url, href))
            if not attachment or not _file_type(attachment) or attachment in attachments:
                continue
            attachments[attachment] = {
                'title': _text(label, 150), 'url': attachment, 'note': f'附件见网页 · {title}',
                'kind': 'file', 'snippet': '',
            }
            if len(attachments) >= 2:
                break
        if len(attachments) >= 2:
            include_files = False

    return [*items.values(), *(item for url, item in attachments.items() if url not in items)]


def search_web(query, *, include_files, api_key):
    try:
        with httpx.stream('POST', SEARCH_URL, headers={'Authorization': f'Bearer {api_key}'},
                          json={'query': query, 'count': 4, 'need_content': include_files},
                          timeout=httpx.Timeout(15, connect=5), follow_redirects=False) as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                body.extend(chunk)
                if len(body) > 1_500_000:
                    raise ValueError('search response too large')
        results = json.loads(body)['results']
        if not isinstance(results, list):
            raise ValueError('invalid search results')
    except httpx.HTTPStatusError as error:
        if error.response.status_code in (401, 402, 403):
            raise HTTPException(503, '联网检索暂不可用，请检查模型服务权限或账户余额。') from None
        if error.response.status_code == 429:
            raise HTTPException(429, '联网检索请求较多，请稍后再试。') from None
        raise HTTPException(502, '联网检索暂时不可用。') from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(502, '联网检索暂时未能返回结果。') from None

    return _sources(results, include_files)

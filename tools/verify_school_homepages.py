"""Find and verify links for missing undergraduate school homepage fields."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from threading import Lock
from urllib.parse import urljoin, urlsplit, urlunsplit
import argparse
import ipaddress
import json
import re
import socket
import subprocess
import shutil
import time
import unicodedata

from bs4 import BeautifulSoup
import requests


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data_external' / 'school_backfill_20261202'
SOURCE = 'https://static-data.gaokao.cn/www/2.0/school/{}/info.json'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; Haixia School Directory Verification)'}
BLOCKED = {'gaokao.cn', 'chsi.com.cn', 'baidu.com', 'baike.com', '360.cn',
           'wikidata.org', 'sogou.com', 'sohu.com', 'eol.cn', 'wikipedia.org',
           'youzy.cn', 'chinaschool.com.cn', 'qq.com', 'bilibili.com', 'haedu.cn',
           'gov.cn', 'zszxedu.cn'}
META_LOCK = Lock()
PROXY_NETWORK = ipaddress.ip_network('198.18.0.0/15')
last_meta = 0.0


def read(name, fallback=None):
    path = DATA / name
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else fallback


def norm(value):
    return re.sub(r'[^a-z0-9\u3400-\u9fff]', '', unicodedata.normalize('NFKC', value).lower())


def host_allowed(host):
    return bool(host and not any(host == name or host.endswith('.' + name) for name in BLOCKED))


@lru_cache(maxsize=4096)
def public_host(host):
    if not re.fullmatch(r'(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}', host):
        return False
    try:
        addresses = {ipaddress.ip_address(info[4][0]) for info in socket.getaddrinfo(host, 443)}
    except (OSError, ValueError):
        return False
    # The workstation's network proxy maps public names to this benchmarking range.
    return bool(addresses) and all(addr.is_global or addr in PROXY_NETWORK for addr in addresses)


def urls(value):
    for part in re.split(r'[、；;\s，,]+', value.strip()):
        if not part:
            continue
        candidate = part if '://' in part else 'https://' + part
        try:
            uri = urlsplit(candidate)
            host = uri.hostname
            if not host_allowed(host) or uri.username or uri.password or uri.port not in (None, 80, 443):
                continue
        except ValueError:
            continue
        if uri.scheme in ('https', 'http') and '.' in host:
            yield urlunsplit(('https', host, uri.path or '/', uri.query, ''))


def get_directory(school):
    global last_meta
    with META_LOCK:
        time.sleep(max(0, last_meta + .19 - time.monotonic()))
        last_meta = time.monotonic()
    try:
        response = requests.get(SOURCE.format(school['id']), headers=HEADERS, timeout=(4, 5))
        response.raise_for_status()
        data = response.json().get('data') or {}
    except (ValueError, requests.RequestException):
        return {}
    if norm(data.get('name') or '') != norm(school['name']):
        return {}
    if data.get('province_name') and data['province_name'] != school['province']:
        return {}
    return {name: data.get(name) for name in ('school_site', 'site', 'phone')
            if isinstance(data.get(name), str)}


def fetch(url):
    for _ in range(4):
        parts = urlsplit(url)
        if (parts.scheme not in ('https', 'http') or parts.username or parts.password or
                parts.port not in (None, 80, 443) or not host_allowed(parts.hostname)
                or not public_host(parts.hostname)):
            return None
        try:
            with requests.get(url, headers=HEADERS, timeout=(3.5, 5), stream=True, allow_redirects=False) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers['location'])
                    continue
                if not response.ok or 'html' not in response.headers.get('Content-Type', '').lower():
                    return None
                buffer = bytearray()
                for chunk in response.iter_content(16_384):
                    buffer.extend(chunk)
                    if len(buffer) > 1_300_000:
                        return None
                return url, BeautifulSoup(bytes(buffer), 'html.parser')
        except requests.exceptions.SSLError:
            # Use the operating system's certificate trust store when the Python bundle differs.
            result = fetch_system_tls(url)
            if isinstance(result, str):
                url = urljoin(url, result)
                continue
            return (url, BeautifulSoup(result, 'html.parser')) if result else None
    return None


def fetch_system_tls(url):
    curl = shutil.which('curl.exe')
    if not curl:
        return None
    try:
        run = subprocess.run(
            [curl, '-fsS', '--connect-timeout', '4', '--max-time', '7', '--max-filesize', '1300000',
             '--proto', '=https,http', '--write-out', '\n%{content_type}\t%{redirect_url}', url],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=9,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if run.returncode:
        return None
    body, metadata = run.stdout.rsplit(b'\n', 1)
    content_type, redirect = metadata.decode('utf-8', errors='replace').split('\t', 1)
    if redirect:
        return redirect
    return body if 'html' in content_type.lower() else None


def homepage(school_name, requested, aliases=()):
    names = (norm(school_name), *(norm(alias) for alias in aliases))
    for attempt in (requested, requested.replace('https://', 'http://', 1)):
        try:
            response = fetch(attempt)
        except (requests.RequestException, ValueError, OSError):
            continue
        if not response:
            continue
        final, page = response
        title = page.title.get_text(' ', strip=True) if page.title else ''
        if not title or re.search(r'招生|招考|新闻网|新闻中心|教务|图书馆|附属医院|VPN|校园网认证|登录|统一身份', title, re.I):
            continue
        if not any(name in norm(title) for name in names):
            og = page.find('meta', attrs={'property': 'og:site_name'})
            if not og or norm(str(og.get('content', ''))) not in names:
                continue
        return {'url': final, 'title': title[:160]}
    return None


def verify(school, wiki, extra, prior, aliases):
    identity = school['id']
    directory = prior.get(identity, {}).get('directory') or get_directory(school)
    candidates = [*(url for candidate in extra.get(str(identity), []) for url in urls(candidate)),
                  *urls(directory.get('school_site', '')),
                  *(url for candidate in wiki.get(identity, []) for url in urls(candidate))]
    ordered = list(dict.fromkeys(candidates))
    for candidate in ordered[:5]:
        proven = homepage(school['name'], candidate, aliases.get(str(identity), ()))
        if proven:
            return {**school, **proven, 'directory': directory, 'input_url': candidate}
    return {**school, 'directory': directory, 'candidates': ordered}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retry', action='store_true')
    args = parser.parse_args()
    schools = read('missing-home-before.json')
    wiki = {row['id']: row['websites'] for row in json.loads(
        (ROOT / 'config' / 'official_school_website_matches.json').read_text(encoding='utf-8'))}
    extra = read('extra-home-candidates.json', {})
    aliases = read('official-home-aliases.json', {})
    journal = DATA / 'homepage-checks.jsonl'
    previous = {}
    if journal.exists():
        previous = {r['id']: r for line in journal.read_text(encoding='utf-8').splitlines()
                    if line and (r := json.loads(line))}
    pending = [s for s in schools if s['id'] not in previous or
               (args.retry and not previous[s['id']].get('url'))]
    with ThreadPoolExecutor(max_workers=28) as pool, journal.open('a', encoding='utf-8') as file:
        for number, result in enumerate(pool.map(lambda s: verify(s, wiki, extra, previous, aliases), pending), 1):
            file.write(json.dumps(result, ensure_ascii=False) + '\n')
            file.flush()
            previous[result['id']] = result
            if number % 40 == 0 or number == len(pending):
                print(number, '/', len(pending), 'verified', sum(bool(s.get('url')) for s in previous.values()), flush=True)


if __name__ == '__main__':
    main()

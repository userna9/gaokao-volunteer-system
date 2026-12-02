"""Recheck unresolved public school and undergraduate-admission sites."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from urllib.parse import urljoin, urlsplit
import json
import re

from requests.exceptions import RequestException

from tools.verify_school_homepages import DATA, fetch, get_directory, norm, read, urls
from tools.verify_school_secondary_links import journal, registered


ADMISSION_MENU = re.compile(
    r'本科(?:生)?招生|普高招生|普通高考招生|本专科招生|本科入学|本科生院招生|招生网站?|招生工作处|招生办公室|招生信息|招生在线|^招生$|^招生就业$|undergraduate admissions',
    re.I,
)
ADMISSION_TITLE = re.compile(
    r'本科(?:生)?招生|普通高考招生|本专科招生|本科(?:生)?入学|招生(?:信息|在线|工作处|办公室|就业处|资讯网|网|办|信息网)|admission|招生考試',
    re.I,
)
EXCLUDE_TITLE = re.compile(
    r'研究生(?:院|招生)|留学生|继续教育|成人(?:教育|高考)|自学考试|专升本|单独招生|艺术类招生|'
    r'招生(?:简章|章程|计划|公告)|信息公开|招聘|采购|招标|统一身份|报名系统|考生登录|录取查询|防火墙|'
    r'浏览器校验|浏览器环境检查|403|404|forbidden|not found',
    re.I,
)
EXCLUDE_HOME = re.compile(
    r'招生|招考|新闻网|新闻中心|教务|图书馆|附属医院|VPN|校园网认证|登录|统一身份|采购|防火墙|浏览器环境',
    re.I,
)
HOME_MENU = re.compile(r'学校概况|学校简介|新闻中心|校园新闻|学校要闻|通知公告|校园文化|学院设置|院系设置|about\s+us', re.I)
ADMISSION_SECTIONS = (
    re.compile(r'招生章程|admission requirements', re.I),
    re.compile(r'招生计划|分省计划|plan of enrollment', re.I),
    re.compile(r'录取分数|历年分数|历年录取|录取查询|admission results', re.I),
    re.compile(r'普通本科|普通高考|本科生招生|本科招生|undergraduate admissions', re.I),
)


@lru_cache(maxsize=40)
def public_page(address):
    for candidate in dict.fromkeys((address, address.replace('https://', 'http://', 1))):
        try:
            page = fetch(candidate)
        except (RequestException, OSError, ValueError):
            continue
        if page:
            return page
    return None


def page_text(page):
    title = page.title.get_text(' ', strip=True) if page.title else ''
    locations = ['h1', 'header', 'footer', 'img[alt]', 'meta[property="og:site_name"]',
                 'meta[name="application-name"]', 'meta[name="author"]']
    identity_text = [title]
    for node in page.select(','.join(locations))[:95]:
        value = node.get('alt') or node.get('content') or node.get_text(' ', strip=True)
        if value and len(value) <= 700:
            identity_text.append(value)
    body = page.get_text(' ', strip=True)
    identity_text.extend((body[:190], body[-450:]))
    return title, body, identity_text


def expected_name(school, aliases, identity):
    names = [school['name'], *aliases.get(str(school['id']), ())]
    return any(norm(name) and norm(name) in norm(value)
               for name in names for value in identity if value)


def home_candidates(row, possibilities, directory):
    supplied = [url for v in [directory.get('school_site', ''), *possibilities] for url in urls(v)]
    for url in dict.fromkeys(supplied):
        yield url
    if not supplied:
        return
    first = supplied[0]
    target = urlsplit(first)
    if target.path not in ('', '/'):
        return
    yield urljoin(first, 'index.htm')
    yield urljoin(first, 'index.html')
    yield urljoin(first, 'main.htm')
    if target.hostname.startswith('www.'):
        yield 'https://' + target.hostname[4:] + '/'


def try_home(school, candidates, aliases):
    evidence = []
    for address in dict.fromkeys(candidates):
        try:
            found = public_page(address)
        except (UnicodeError, AttributeError):
            found = None
        if found is None:
            evidence.append({'url': address, 'state': 'unreachable'})
            continue
        final, page = found
        title, body, identity = page_text(page)
        evidence.append({'url': final, 'state': 'page_seen', 'title': title[:160]})
        if (EXCLUDE_HOME.search(title) or EXCLUDE_TITLE.search(title) or
                not expected_name(school, aliases, identity)):
            continue
        if not HOME_MENU.search(body) or len(body) < 150:
            continue
        return {'url': final, 'source_url': final, 'title': title[:160]}, evidence
    return None, evidence


def admissions_candidates(home_url, home_page, directory):
    candidates = []
    if home_page:
        for a in home_page.select('a[href]'):
            title = (a.get_text(' ', strip=True) or a.get('title', '')).strip()
            if 0 < len(title) <= 28 and ADMISSION_MENU.search(title) and not EXCLUDE_TITLE.search(title):
                target = urljoin(home_url, a['href'].strip())
                if any(urls(target)):
                    candidates.append((target, title))
    candidates.sort(key=lambda row: ('本科' not in row[1], len(row[1])))
    candidates.extend((u, '') for u in urls(directory.get('site', '')))
    return candidates


def try_admissions(school, home_url, candidates, aliases):
    evidence = []
    seen = set()
    for href, link_text in candidates:
        if href in seen or len(seen) >= 7:
            continue
        seen.add(href)
        try:
            result = public_page(href)
        except (UnicodeError, AttributeError):
            result = None
        if result is None:
            evidence.append({'url': href, 'state': 'unreachable'})
            continue
        final, page = result
        title, body, identity = page_text(page)
        evidence.append({'url': final, 'state': 'page_seen', 'title': title[:160]})
        if not body or EXCLUDE_TITLE.search(title) or final.rstrip('/') == home_url.rstrip('/'):
            continue
        same_zone = bool(home_url and registered(final) == registered(home_url))
        exact_name = expected_name(school, aliases, identity)
        if not (exact_name or (same_zone and link_text)):
            continue
        sections = sum(bool(section.search(body)) for section in ADMISSION_SECTIONS)
        if sections < 2 or not (ADMISSION_TITLE.search(title) or (link_text and sections >= 3)):
            continue
        return {'url': final, 'source_url': home_url if link_text else final, 'title': title[:160]}, evidence
    return None, evidence


def inspect(school, previous, aliases):
    directory = previous.get('directory') or get_directory(school)
    result = {'id': school['id'], 'name': school['name'], 'directory': directory}
    home_url = school['school_site']
    if school['need_home']:
        possible = previous.get('candidates', [])
        result['home'], result['home_evidence'] = try_home(
            school, home_candidates(school, possible, directory), aliases)
        if result['home']:
            home_url = result['home']['url']
    if school['need_admission']:
        site = public_page(home_url) if home_url else None
        if site:
            home_url, page = site
        else:
            page = None
        result['admission'], result['admission_evidence'] = try_admissions(
            school, home_url, admissions_candidates(home_url, page, directory), aliases)
    return result


def main():
    out = DATA / 'recheck-results.jsonl'
    done = journal(out)
    old = journal(DATA / 'homepage-checks.jsonl')
    aliases = read('official-home-aliases.json', {})
    pending = [s for s in read('recheck-input.json') if s['id'] not in done]
    counter = Counter()
    with ThreadPoolExecutor(max_workers=26) as pool, out.open('a', encoding='utf-8') as target:
        futures = [pool.submit(inspect, row, old.get(row['id'], {}), aliases) for row in pending]
        for index, item in enumerate(as_completed(futures), 1):
            result = item.result()
            print(json.dumps(result, ensure_ascii=False), file=target, flush=True)
            counter['home'] += bool(result.get('home'))
            counter['admission'] += bool(result.get('admission'))
            if index % 50 == 0 or index == len(pending):
                print(index, '/', len(pending), dict(counter), flush=True)


if __name__ == '__main__':
    main()

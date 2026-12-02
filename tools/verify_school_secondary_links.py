"""Verify admissions and department links found on an institution's official site."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlsplit
import argparse
import json
import re

from requests.exceptions import RequestException

from tools.verify_school_homepages import DATA, fetch, get_directory, norm, read, urls


ADMISSIONS = re.compile(r'本科(?:生)?招生|招生信息网|招生资讯网|招生网|招生办公室|招生办(?:首页|$)|招生就业处|招生就业网|普通高考招生|招生在线|招生信息|undergraduate admissions|undergraduate recruitment', re.I)
DEPARTMENTS = re.compile(r'院系设置|院系介绍|学院设置|教学单位|教学机构|二级学院|院系机构|学部院系|院系部门|学院列表|学院导航|学校院系|院系一览|faculties and schools|academic departments', re.I)
ADMISSION_LINK = re.compile(r'本科招生|本科生招生|本科招考|招生信息网|招生资讯网|招生网|招生就业|招生办公室|undergraduate admissions', re.I)
DEPARTMENT_LINK = re.compile(r'院系设置|院系介绍|学院设置|教学单位|教学机构|二级学院|学部院系|院系机构|院系部门|学院导航|学院列表|院系一览|院部设置|院（系）设置|院系|院部|院系风采|faculties and schools', re.I)
REJECT = re.compile(r'继续教育|成人教育|研究生招生|国际学生|留学生|专升本|招生简章|招生章程|招生计划|通知公告|采购|招标|成交公告|单独招生|高招直播|统一身份|登录|403|404')


def journal(path):
    if not path.exists():
        return {}
    with path.open(encoding='utf-8') as source:
        return {row['id']: row for line in source if line and (row := json.loads(line))}


def website(address):
    try:
        content = fetch(address)
        if not content and address.startswith('https://'):
            return fetch('http://' + address[len('https://'):])
        return content
    except (OSError, ValueError, RequestException):
        return None


def registered(address):
    labels = (urlsplit(address).hostname or '').split('.')
    common = {'edu.cn', 'com.cn', 'net.cn', 'org.cn', 'edu.hk', 'edu.mo', 'edu.my', 'ac.cn', 'co.uk'}
    return '.'.join(labels[-3:] if '.'.join(labels[-2:]) in common else labels[-2:])


def navigation(page, origin, pattern):
    results = []
    for element in page.select('a[href]'):
        label = re.sub(r'\s+', ' ', element.get_text(' ', strip=True) or element.get('title', ''))
        href = element['href'].strip()
        if (not label or len(label) > 32 or not pattern.search(label) or REJECT.search(label) or
                not href or href.startswith(('#', 'javascript:', 'mailto:', 'tel:'))):
            continue
        address = urljoin(origin, href)
        if next(urls(address), None):
            results.append((address, label))
    return results


def confirm(school, candidates, pattern, home, *, admissions=False):
    school_name = norm(school['name'])
    checked = set()
    for candidate, label, from_home in candidates:
        if candidate in checked or len(checked) >= 4:
            continue
        checked.add(candidate)
        result = website(candidate)
        if result is None:
            continue
        final, page = result
        if final.rstrip('/') == home.rstrip('/'):
            continue
        title = page.title.get_text(' ', strip=True) if page.title else ''
        heading = ' '.join(x.get_text(' ', strip=True) for x in page.select('h1, h2')[:6])
        body = page.get_text(' ', strip=True)
        same_home = bool(home and registered(home) == registered(final))
        exact_school = school_name in norm(title + ' ' + heading + ' ' + body[:1200] + ' ' + body[-900:])
        if REJECT.search(title) or not (exact_school or same_home):
            continue
        if not pattern.search(title + ' ' + heading):
            if admissions or not (from_home and pattern.search(label) and pattern.search(body[:2200])):
                continue
        if not from_home and not (same_home or exact_school):
            continue
        return {'url': final, 'title': title[:160], 'link_text': label, 'linked_from': home if from_home else ''}
    return None


def collect(school, homepage, admissions_only=False):
    profile = json.loads(school['data']) if school['data'] else {}
    home = homepage.get('url') or profile.get('school_site') or ''
    found = {'id': school['id'], 'name': school['name']}
    page = website(home) if home else None
    if page:
        home, page = page
    if not profile.get('admission_site'):
        directory = homepage.get('directory') or get_directory(school)
        candidates = []
        if page:
            from_home = sorted(navigation(page, home, ADMISSION_LINK), key=lambda item: '本科' not in item[1])
            candidates.extend((url, label, True) for url, label in from_home)
        candidates.extend((url, '', False) for url in urls(directory.get('site', '')))
        found['admission_site'] = confirm(school, candidates, ADMISSIONS, home, admissions=True)
    if not admissions_only and not profile.get('department_site') and page:
        links = navigation(page, home, DEPARTMENT_LINK)
        candidates = [(url, label, True) for url, label in links if registered(url) == registered(home)]
        found['department_site'] = confirm(school, candidates, DEPARTMENTS, home)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--admissions-only', action='store_true')
    args = parser.parse_args()
    out = DATA / ('admission-link-checks.jsonl' if args.admissions_only else 'secondary-link-checks.jsonl')
    previous = journal(out)
    homes = journal(DATA / 'homepage-checks.jsonl')
    for entry in read('manual-home-review.json', []):
        homes.setdefault(entry['id'], {})['url'] = entry['url']
    pending = []
    for school in read('school-state.json'):
        profile = json.loads(school['data']) if school['data'] else {}
        needs_admissions = not profile.get('admission_site')
        needs_departments = not args.admissions_only and not profile.get('department_site')
        if school['id'] not in previous and (needs_admissions or needs_departments):
            pending.append(school)
    with ThreadPoolExecutor(max_workers=28) as pool, out.open('a', encoding='utf-8') as report:
        futures = [pool.submit(collect, school, homes.get(school['id'], {}), args.admissions_only) for school in pending]
        for index, future in enumerate(as_completed(futures), 1):
            result = future.result()
            report.write(json.dumps(result, ensure_ascii=False) + '\n')
            report.flush()
            previous[result['id']] = result
            if index % 100 == 0 or index == len(futures):
                print(index, '/', len(futures), 'admissions', sum(bool(r.get('admission_site')) for r in previous.values()),
                      'departments', sum(bool(r.get('department_site')) for r in previous.values()), flush=True)


if __name__ == '__main__':
    main()

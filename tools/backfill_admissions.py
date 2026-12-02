"""Prepare, validate and append public score-rank and control-line batches."""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import os
import re
from urllib.parse import urlsplit

from data_platform.audit import PROVINCES
from src.core.config import load_env
from src.core.paths import PROJECT_ROOT


RANK_TABLE = 'score_rank'
LINE_TABLE = 'control_line'
RANK_COLUMNS = 'score,seg,cum,cum_bk,cum_zk'
LINE_COLUMNS = 'track,batch,score'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def rank_fingerprint(rows):
    encoded = json.dumps(sorted(rows), separators=(',', ':')).encode()
    return sha256(encoded).hexdigest()


def guangdong_pdf(path, track):
    from pypdf import PdfReader
    text = '\n'.join(page.extract_text() or '' for page in PdfReader(path).pages)
    if f'普通类（{track}）分数段统计表' not in re.sub(r'\s+', '', text):
        raise ValueError('广东分数段表科类不匹配')
    rows, previous_score, previous_bk, previous_zk = [], None, 0, 0
    for line in text.splitlines():
        line = re.sub('[广东省教育考试院]', '', line).strip()
        matched = re.fullmatch(r'(\d{3})(?:（含以上）)?\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)', line)
        if not matched:
            continue
        score, bk_count, bk_total, zk_count, zk_total = map(int, matched.groups())
        if previous_score is None and '（含以上）' not in line:
            raise ValueError('广东分数段表缺少合并的最高档')
        if previous_score is not None and previous_score - score != 1:
            raise ValueError(f'广东分数段表分数不连续: {score}')
        if bk_total - previous_bk != bk_count or zk_total - previous_zk != zk_count:
            raise ValueError(f'广东本科或专科累计列不闭合: {score}')
        rows.append([score, bk_count, bk_total, bk_total, zk_total])
        previous_score, previous_bk, previous_zk = score, bk_total, zk_total
    return rows


def rank_rows(entry, path):
    if entry['parser'] == 'guangdong_pdf':
        return guangdong_pdf(path, entry['track'])
    if entry['parser'] == 'jiangsu_reviewed':
        category = {'物理': 'physics', '历史': 'history'}[entry['track']]
        return [[*row, None, None] for row in load(path)[category]]
    if entry['parser'] == 'reviewed_rank':
        return [[*row, None, None] for row in load(path)]
    if entry['parser'] == 'segment_pdf':
        from data_platform.official import segment_rows
        source = segment_rows(path, 750)
        if any(lo != hi for lo, hi, *_ in source[1:]):
            raise ValueError('无法用单分行表示非最高档区间')
        return [[lo, count, cumulative, None, None] for lo, _, count, cumulative, _ in source]
    raise ValueError('未知分数段来源格式')


def scope(entry):
    province, year = entry['province'], entry['year']
    if province not in PROVINCES or type(year) is not int or not 2000 <= year <= 2100:
        raise ValueError('省份或年份超出入库范围')
    if urlsplit(entry['url']).scheme != 'https' or not urlsplit(entry['url']).hostname:
        raise ValueError('缺少有效的发布来源')
    return province, year


def validate_rank(rows):
    if len(rows) < 100:
        raise ValueError('分数档行数过少，需确认原表完整性')
    previous_score, previous_total = 901, 0
    for score, count, total, bk, zk in rows:
        if not all(type(value) is int for value in (score, count, total)):
            raise ValueError('分数、人数和累计人数必须为整数')
        if not 0 <= score < previous_score or count < 0 or total < count:
            raise ValueError(f'无效或重复的分数档: {score}')
        if previous_total and total - previous_total != count:
            raise ValueError(f'累计人数不闭合: {score}')
        if bk is not None and bk != total:
            raise ValueError('主累计列与已声明的本科累计列不一致')
        if zk is not None and (type(zk) is not int or zk < 0):
            raise ValueError('专科累计列无效')
        previous_score, previous_total = score, total


def expected_rows(batch):
    ranks, lines = {}, defaultdict(list)
    for entry in batch['rank_sources']:
        key = (*scope(entry), entry['track'])
        if key in ranks or entry['track'] not in ('物理', '历史', '综合', '文科', '理科', '文史', '理工'):
            raise ValueError(f'未知或重复的分数段口径: {key}')
        rows = [tuple(row) for row in entry['rows']]
        validate_rank(rows)
        if 'prior_rows_sha256' in entry and not re.fullmatch(r'[0-9a-f]{64}', entry['prior_rows_sha256']):
            raise ValueError(f'现有分数段校验值无效: {key}')
        if len(rows) != entry['expected_rows']:
            raise ValueError(f'分数档行数与复核值不同: {key} {len(rows)}')
        ranks[key] = rows
    for entry in batch['line_sources']:
        key = scope(entry)
        for track, label, score in entry['rows']:
            if not track or not label or type(score) is not int or not 0 <= score <= 900:
                raise ValueError(f'无效批次线: {key} {track} {label}')
            lines[key].append((track, label, score))
    for key, rows in lines.items():
        if len({row[:2] for row in rows}) != len(rows):
            raise ValueError(f'重复或冲突的批次线: {key}')
    if not ranks and not lines:
        raise ValueError('数据包为空')
    return ranks, lines


def prepare(manifest, payload, catalog):
    batch = load(manifest)
    archive = PROJECT_ROOT / 'data_external'
    for entry in batch['rank_sources']:
        path = archive / entry['file']
        entry['rows'] = rank_rows(entry, path)
        entry['sha256'] = fingerprint(path)
        if entry.get('pdf'):
            entry['pdf_sha256'] = fingerprint(archive / entry['pdf'])
    for entry in batch['line_sources']:
        if entry.get('file'):
            entry['sha256'] = fingerprint(archive / entry['file'])
    ranks, lines = expected_rows(batch)
    write(payload, batch)
    write(catalog, {
        'score_rank': [{key: entry[key] for key in ('province', 'year', 'track', 'url', 'basis', 'top_band_exact')
                        if key in entry}
                       for entry in batch['rank_sources']],
        'control_line': [
            {**{key: entry[key] for key in ('province', 'year', 'url')},
             'note': entry.get('note', ''), 'keys': [row[:2] for row in entry['rows']]}
            for entry in batch['line_sources']
        ],
    })
    print(f'Prepared {sum(map(len, ranks.values()))} ranks and {sum(map(len, lines.values()))} lines')


def connection(socket):
    import pymysql
    from sqlalchemy.engine import make_url

    if socket:
        return pymysql.connect(user='root', unix_socket=socket, database='gaokao_data2', charset='utf8mb4')
    load_env()
    url = make_url(os.environ['GAOKAO_DB_URL'])
    if url.get_backend_name() != 'mysql' or url.host not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('本地写入仅允许连接本机 MySQL')
    return pymysql.connect(host=url.host, port=url.port or 3306, user=url.username,
                           password=url.password, database='gaokao_data2', charset='utf8mb4',
                           connect_timeout=8, read_timeout=40)


def apply(batch, socket, mode, snapshot=None):
    ranks, lines = expected_rows(batch)
    replaces = {(*scope(entry), entry['track']): entry['prior_rows_sha256']
                for entry in batch['rank_sources'] if 'prior_rows_sha256' in entry}
    summary = {'score_rank': [], 'control_line': []}
    before_export = {'score_rank': [], 'control_line': []}
    with connection(socket) as db:
        try:
            with db.cursor() as cur:
                cur.execute("SELECT GET_LOCK('haixia_official_admissions_backfill', 8)")
                if cur.fetchone() != (1,):
                    raise RuntimeError('未取得数据导入锁')
                for table, columns, where, records in (
                    (RANK_TABLE, RANK_COLUMNS, 'province=%s AND year=%s AND track=%s', ranks),
                    (LINE_TABLE, LINE_COLUMNS, 'province=%s AND year=%s', lines),
                ):
                    if table == RANK_TABLE:
                        insert_columns = 'province,year,track,' + columns
                        placeholders = '%s,%s,%s,%s,%s,%s,%s,%s'
                    else:
                        insert_columns = 'province,year,' + columns
                        placeholders = '%s,%s,%s,%s,%s'
                    for key, rows in sorted(records.items()):
                        cur.execute(f'SELECT {columns} FROM {table} WHERE {where} FOR UPDATE', key)
                        before = cur.fetchall()
                        before_export[table].append({'scope': key, 'rows': before})
                        already_present = bool(before) and sorted(before) == sorted(rows)
                        expected_prior = replaces.get(key) if table == RANK_TABLE else None
                        replacing = bool(expected_prior and before and not already_present
                                         and rank_fingerprint(before) == expected_prior)
                        if before and not already_present and (not replacing or mode == 'verify'):
                            raise RuntimeError(f'{table} {key} 现有范围与数据包不一致，已停止且未覆盖')
                        if not before and mode == 'verify':
                            raise RuntimeError(f'{table} {key} 仍为空')
                        if mode == 'apply' and not already_present:
                            if replacing:
                                cur.execute(f'DELETE FROM {table} WHERE {where}', key)
                            cur.executemany(f'INSERT INTO {table} ({insert_columns}) VALUES ({placeholders})',
                                            [(*key, *row) for row in rows])
                            cur.execute(f'SELECT {columns} FROM {table} WHERE {where}', key)
                            if sorted(cur.fetchall()) != sorted(rows):
                                raise RuntimeError(f'{table} {key} 导入后复核失败')
                        summary[table].append({'scope': key, 'rows': len(rows),
                                               'already_present': already_present, 'replacing': replacing})
                if mode == 'apply':
                    if snapshot is None:
                        raise ValueError('正式导入必须指定导入前快照')
                    with snapshot.open('x', encoding='utf-8') as file:
                        json.dump(before_export, file, ensure_ascii=False, indent=2)
                    db.commit()
                else:
                    db.rollback()
        except BaseException:
            db.rollback()
            raise
    print(json.dumps(summary, ensure_ascii=False))


def main():
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    build = sub.add_parser('prepare')
    build.add_argument('manifest', type=Path)
    build.add_argument('payload', type=Path)
    build.add_argument('catalog', type=Path)
    for mode in ('check', 'apply', 'verify'):
        command = sub.add_parser(mode)
        command.add_argument('payload', type=Path)
        command.add_argument('--mysql-socket')
        if mode == 'apply':
            command.add_argument('--snapshot', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.manifest, args.payload, args.catalog)
    else:
        apply(load(args.payload), args.mysql_socket, args.action, getattr(args, 'snapshot', None))


if __name__ == '__main__':
    main()

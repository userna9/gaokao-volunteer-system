"""Curate supplied documents into a portable, content-addressed local library."""
from pathlib import Path
import csv, hashlib, json, re, shutil, sys

ROOT = Path(__file__).resolve().parents[1]
inventory = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
out = ROOT / 'data_content/library'
out.mkdir(parents=True, exist_ok=True)
provinces = '黑龙江 内蒙古 北京 天津 河北 山西 辽宁 吉林 上海 江苏 浙江 安徽 福建 江西 山东 河南 湖北 湖南 广东 广西 海南 重庆 四川 贵州 云南 西藏 陕西 甘肃 青海 宁夏 新疆'.split()
chosen = {}
for item in inventory['files']:
    rel = item['relative'].replace('\\','/')
    source = item['source']; ext = item['extension']
    if ext == '.pdf':
        if not item.get('valid_pdf') or item.get('pdf_error'): continue
        if source not in ('desktop','re_plans','re_provinces'): continue
    elif ext == '.csv':
        if source != 'desktop' or rel not in ('processed/全国高等学校名单2025.csv','processed/本科专业目录2025.csv'): continue
    else: continue
    sha=item['sha256']
    if sha in chosen:
        chosen[sha]['copies'] += 1
        if source not in chosen[sha]['collections']: chosen[sha]['collections'].append(source)
        continue
    first = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', item.get('first_page',''))
    name = Path(item['path']).name
    context = rel + ' ' + first
    scope_text = rel + ' ' + first[:110]
    province = next((p for p in provinces if p in rel), '')
    if not province:
        province = next((p for p in provinces if re.search(re.escape(p)+r'(?:省|市)?\s*20\d{2}年', first[:120])), '')
    if source=='re_plans' and rel.startswith('gd_'): province='广东'
    if source=='re_plans' and rel.startswith('guizhou/'): province='贵州'
    if source=='re_plans' and rel.startswith('js/'): province='江苏'
    if source=='re_provinces' and rel.startswith('gd/'): province='广东'
    if '2025年高考总成绩分数段统计情况' in name and not province: province='天津'
    year_match = re.search(r'(20\d{2})\s*年', context) or re.search(r'20(?:24|25|26)', context)
    year = int(year_match.group(0)[:4]) if year_match else None
    if '专业目录' in context: kind='专业目录'; province='全国'
    elif '高校名单' in context or '高等学校名单' in context: kind='院校名单'; province='全国'
    elif 'test-hbfs.pdf' in rel: kind='院校招生计划'; province='全国'; year=2026
    elif any(x in scope_text for x in ('分数段','分数分布','一分一段','一分段','1分段')): kind='一分一段'
    else: kind='投档情况'
    if kind == '院校招生计划': title='湖北经济学院法商学院 2026 年分省分专业招生计划'
    elif kind in ('院校名单','专业目录'): title=('2025 年全国高等学校名单（整理表）' if kind=='院校名单' else '2025 年普通高等学校本科专业目录（'+('整理表' if ext=='.csv' else 'PDF')+'）')
    else:
        match=re.search(r'((?:广东省|贵州省|江苏省|北京市|浙江省|江西省|青海省|吉林省|广东|北京|天津)[^\n\r]{0,65}?(?:投档情况|投档线|分数分布|分数段表|分数段统计表|一分一段表|一分一段统计表|1分段表(?:\(含照顾分\))?))',first)
        title=(match.group(1).strip() if match else name.removesuffix('.pdf'))
        title=re.sub(r'^点击下载_(?:[1-8]_)?', '', title).replace('_pdf','').replace('_',' ').strip()
        if province=='青海': title=re.sub(r'^点击下载_(?:[1-8]_)?', '', name.removesuffix('.pdf')).replace('_pdf','').replace('_',' ').strip()
        if source=='re_provinces' and name in ('lishi-2026.pdf','wuli-2026.pdf'):title='广东 2026 年一分一段表（'+('历史' if 'lishi' in name else '物理')+'）'
    track='历史' if '历史' in scope_text else '物理' if '物理' in scope_text else '综合' if province in ('北京','天津','浙江') else ''
    if source=='re_provinces' and name=='lishi-2026.pdf': track='历史'
    if source=='re_provinces' and name=='wuli-2026.pdf': track='物理'
    if province=='青海': track='多科类'
    if kind in ('专业目录','院校名单','院校招生计划'): track=''
    special=any(x in (rel+' '+title) for x in ('艺术','美术','体育','书法','舞蹈','音乐','播音','表(导)演','表（导）演','民族班','民族语言','专项','三校生','单考'))
    target=out/(sha+ext)
    if not target.exists():shutil.copy2(item['path'],target)
    if hashlib.sha256(target.read_bytes()).hexdigest()!=sha:raise ValueError('copy checksum mismatch')
    school='湖北经济学院法商学院' if kind=='院校招生计划' else ''
    source_url='https://www.hbfs.edu.cn/zs/4407/list.htm' if school else ''
    chosen[sha]={'id':sha[:24],'title':title,'province':province or '未标明','year':year,'track':track,'kind':kind,'special':special,'format':ext[1:].upper(),'size':item['size'],'pages':item.get('pages'),'rows':item.get('rows'),'school':school,'source_note':'用户提供的资料，原始发布方和使用授权待逐项核验。' if not source_url else '用户提供的学校招生计划；学校招生计划目录可供核对。','source_url':source_url,'sha256':sha,'filename':sha+ext,'collections':[source],'copies':1}
docs=list(chosen.values())
docs.sort(key=lambda x:(-(x['year'] or 0),x['province'],x['kind'],x['title']))
(out/'catalog.json').write_text(json.dumps({'version':1,'documents':docs},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'documents':len(docs),'pdf':sum(d['format']=='PDF' for d in docs),'csv':sum(d['format']=='CSV' for d in docs),'both_directories':sum('desktop' in d['collections'] and any(x.startswith('re_') for x in d['collections']) for d in docs)},ensure_ascii=True))

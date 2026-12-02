"""Validate public candidate image headers and prepare a sourced nationwide bundle."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlsplit,urlencode
from PIL import ImageFile
import json,time,sys,hashlib,threading,re,unicodedata
ROOT=Path(__file__).resolve().parents[1];FOLDER=ROOT/'work/school_image_collection';CACHE=FOLDER/'validated_photo_urls.jsonl';DONE=FOLDER/'sources_finished'
def lines(path):
 if not path.exists():return []
 result=[]
 for line in path.read_text(encoding='utf-8').splitlines():
  try:result.append(json.loads(line))
  except ValueError:continue
 return result
def candidates():
 result=[]
 for r in lines(FOLDER/'official_v2.jsonl'):
  if r['status']=='candidate':result.append({**r,'priority':0,'provider':'official'})
 p=ROOT/'reports/commons_school_photo_candidates.json'
 if p.exists():result.extend({**r,'priority':1} for r in json.loads(p.read_text(encoding='utf-8'))['candidates'])
 for r in lines(FOLDER/'amap_results.jsonl'):
  if r['status']!='photos_found':continue
  normalize=lambda s:re.sub(r'\s','',unicodedata.normalize('NFKC',s))
  school,poi=normalize(r['name']),normalize(r['poi_name'])
  if school!=poi:
   suffix=poi[len(school):] if poi.startswith(school) else ''
   if re.search('附属|医院|幼儿|中学|小学|停车|餐厅|宾馆|宿舍|学院',suffix):continue
   parent=bool(re.fullmatch(r'\([^)]*(?:校区|校本部|本部|东院|西院|南院|北院)[^)]*\)',suffix))
   direct=bool(re.fullmatch(r'[^()\-—]{1,20}校区',suffix)) and '高等院校' in r.get('poi_type','')
   if not (parent or direct):continue
  query=(r.get('poi_city') or r.get('city') or '')+r['poi_name']
  for n,photo in enumerate(r['photos'][:3]):
   result.append({'id':r['id'],'name':r['name'],'title':r['poi_name']+' · 地图地点照片','image':photo['url'],'source_url':'https://www.amap.com/search?'+urlencode({'query':query}),'provider':'amap','priority':2,'poi_id':r['poi_id'],'poi_name':r['poi_name'],'poi_city':r.get('poi_city'),'image_index':n})
 excluded_file=FOLDER/'browser_photo_rejections.json'
 excluded=set(json.loads(excluded_file.read_text(encoding='utf-8'))) if excluded_file.exists() else set()
 return [item for item in result if item['image'] not in excluded]
commons_sem=threading.Semaphore(2)
def validate(url):
 host=urlsplit(url).hostname or ''
 try:
  if not host or urlsplit(url).scheme not in ('https','http'):raise ValueError('invalid URL')
  semaphore=commons_sem if host.endswith('wikimedia.org') else threading.Semaphore(1)
  with semaphore:
   with urlopen(Request(url,headers={'User-Agent':'GaokaoVolunteerSchoolPhotos/1.0'}),timeout=7) as response:
    parser=ImageFile.Parser();raw=response.read(64_000);parser.feed(raw);image=parser.image
    if not image or image.format not in ('JPEG','PNG','WEBP'):raise ValueError('not raster photo')
    w,h=image.size
    if w<320 or h<180 or w*h<64_000 or w*h>24_000_000 or not .5<=w/h<=4.5:raise ValueError('image dimensions')
    return {'url':url,'ok':True,'width':w,'height':h}
 except HTTPError as e:return {'url':url,'ok':False,'reason':'http_'+str(e.code)}
 except Exception as e:return {'url':url,'ok':False,'reason':type(e).__name__}
def main():
 checked={r['url']:r for r in lines(CACHE)}
 # Recheck earlier dimension rejections once, now that portrait campus photos are supported.
 if '--retry-dimensions' in sys.argv:checked={url:r for url,r in checked.items() if r.get('reason')!='ValueError'}
 for r in checked.values():
  if r.get('width',0)*r.get('height',0)>24_000_000:r['ok']=False;r['reason']='oversize'
 while True:
  items=candidates();by_school={}
  for item in sorted(items,key=lambda x:(x['priority'],x.get('image_index',0))):by_school.setdefault(item['id'],[]).append(item)
  tasks=[]
  for entries in by_school.values():
   for e in entries:
    if checked.get(e['image'],{}).get('ok'):break
    if e['image'] not in checked:tasks.append(e['image']);break
  tasks=list(dict.fromkeys(tasks))
  if tasks:
   with ThreadPoolExecutor(max_workers=10) as pool:
    for f in as_completed([pool.submit(validate,u) for u in tasks]):
     r=f.result();checked[r['url']]=r
     with CACHE.open('a',encoding='utf-8') as out:out.write(json.dumps(r,ensure_ascii=False)+'\n')
   print('photo URLs checked',len(checked),'valid',sum(x['ok'] for x in checked.values()),flush=True)
   continue
  if '--watch' not in sys.argv or DONE.exists():break
  time.sleep(8)
 selected={}
 for item in sorted(candidates(),key=lambda x:(x['priority'],x.get('image_index',0))):
  if checked.get(item['image'],{}).get('ok'):selected.setdefault(item['id'],item)
 report={'selected':list(selected.values()),'validated_urls':len(checked),'valid_urls':sum(x['ok'] for x in checked.values())}
 (ROOT/'reports/nationwide_school_photo_bundle.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('prepared schools',len(selected),flush=True)
if __name__=='__main__':main()

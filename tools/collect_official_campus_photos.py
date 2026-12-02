"""Find attributed candidate campus photos on matched university websites.

Reads an independently matched school/website catalog; skips ambiguous sites, robots
disallowances, logotypes and weak image descriptions. Never overwrites existing photos.
"""
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit,urljoin
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor,as_completed
from bs4 import BeautifulSoup
import json,re,sys,os,threading,hashlib
ROOT=Path(__file__).resolve().parents[1]
CATALOG=ROOT/'config/official_school_website_matches.json'
OUT=ROOT/'reports/official_campus_photo_collection.json'
UA='GaokaoVolunteerSchoolPhotos/1.0'
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args):return None
opener=build_opener(NoRedirect)
def fetch(url,limit=2_000_000):
 host=urlsplit(url).hostname or ''
 if not (host.endswith('.edu.cn') or host.endswith('.ac.cn')):raise ValueError('unverified host')
 with opener.open(Request(url,headers={'User-Agent':UA,'Accept':'text/html,image/*;q=0.8'}),timeout=7) as r:
  raw=r.read(limit+1)
  if len(raw)>limit:raise ValueError('large response')
  return raw,r.headers.get('Content-Type','')
def site(school):
 try:
  candidates=[u for u in school['websites'] if (urlsplit(u).hostname or '').endswith('.edu.cn')]
  candidates.sort(key=lambda u:('english.' in u or 'en.' in u,len(u)))
  if not candidates:return {'id':school['id'],'name':school['name'],'status':'no_verified_website'}
  base=candidates[0];parts=urlsplit(base);origin=parts.scheme+'://'+parts.netloc
  try:
   robots,_=fetch(origin+'/robots.txt',100_000);rp=RobotFileParser();rp.parse(robots.decode('utf-8','replace').splitlines())
  except HTTPError as e:
   if e.code not in (404,410):return {'id':school['id'],'name':school['name'],'status':'robots_unavailable'}
   rp=RobotFileParser();rp.parse([])
  except Exception:return {'id':school['id'],'name':school['name'],'status':'robots_unavailable'}
  if not rp.can_fetch(UA,base):return {'id':school['id'],'name':school['name'],'status':'robots_disallowed'}
  raw,_=fetch(base);soup=BeautifulSoup(raw,'html.parser');title=soup.title.get_text(' ',strip=True) if soup.title else ''
  if school['name'] not in title:return {'id':school['id'],'name':school['name'],'status':'site_identity_unconfirmed'}
  gallery=[]
  for a in soup.select('a[href]'):
   label=(a.get_text(' ',strip=True)+' '+(a.get('title') or '')).strip();href=urljoin(base,a['href'])
   if re.search('校园风光|校园风景|校园景观|校园掠影|校园风貌',label) and urlsplit(href).hostname==parts.hostname and rp.can_fetch(UA,href):gallery.append(href)
  for page in list(dict.fromkeys(gallery))[:2]:
   try:
    raw,_=fetch(page);g=BeautifulSoup(raw,'html.parser')
    for img in g.select('img[src]'):
     parent=img.find_parent('a');label=(img.get('alt') or img.get('title') or (parent.get('title') if parent else '') or '').strip();url=urljoin(page,img['src'])
     if not label or not re.search('校园|校门|校区|图书馆|教学楼|风光|风景|航拍|全景',label):continue
     if re.search('logo|校徽|标志|二维码|示意图|海报|图标',label+' '+url,re.I):continue
     if urlsplit(url).hostname!=parts.hostname or not rp.can_fetch(UA,url):continue
     try:
      data,ct=fetch(url,8_000_000)
      from PIL import Image
      import io
      with Image.open(io.BytesIO(data)) as im:
       if im.format not in ('JPEG','PNG','WEBP') or im.width<640 or im.height<320:continue
      return {'id':school['id'],'name':school['name'],'status':'candidate','image':url,'title':label[:160],'source_url':page,'sha256':hashlib.sha256(data).hexdigest()}
     except Exception:continue
   except Exception:continue
  return {'id':school['id'],'name':school['name'],'status':'no_verified_photo'}
 except Exception:return {'id':school['id'],'name':school['name'],'status':'site_unavailable'}
def main():
 data=json.loads(CATALOG.read_text(encoding='utf-8'));results=[]
 with ThreadPoolExecutor(max_workers=6) as pool:
  futures=[pool.submit(site,x) for x in data]
  for f in as_completed(futures):
   results.append(f.result())
   if len(results)%50==0:print('checked',len(results),'candidates',sum(x['status']=='candidate' for x in results),flush=True)
 OUT.write_text(json.dumps({'catalog_size':len(data),'results':results},ensure_ascii=False,indent=2),encoding='utf-8')
 print('complete',len(results),'candidates',sum(x['status']=='candidate' for x in results),flush=True)
if __name__=='__main__':main()

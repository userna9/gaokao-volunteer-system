"""Resume a conservative official-campus gallery search over the website catalog."""
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit,urljoin
from urllib.robotparser import RobotFileParser
from concurrent.futures import ThreadPoolExecutor,as_completed
from bs4 import BeautifulSoup
from PIL import ImageFile
import json,re,ipaddress,unicodedata
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'work/school_image_collection/official_v2.jsonl';UA='GaokaoVolunteerSchoolPhotos/1.0'
def basehost(url):
 h=urlsplit(url).hostname or ''
 try:ipaddress.ip_address(h);return ''
 except ValueError:pass
 return '.'.join(h.split('.')[-3:]) if h.endswith(('.edu.cn','.com.cn','.org.cn','.ac.cn')) else '.'.join(h.split('.')[-2:])
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args):return None
opener=build_opener(NoRedirect)
def fetch(url,domain,limit=2_000_000,image=False):
 for _ in range(3):
  parts=urlsplit(url)
  if parts.scheme not in ('http','https') or basehost(url)!=domain or parts.username or parts.port not in (None,80,443):raise ValueError('host mismatch')
  try:
   with opener.open(Request(url,headers={'User-Agent':UA}),timeout=4) as r:
    if image:
     parser=ImageFile.Parser();raw=r.read(64_000);parser.feed(raw)
     if not parser.image:raise ValueError('unreadable image')
     im=parser.image
     if im.format not in ('JPEG','PNG','WEBP') or im.width<640 or im.height<360 or im.width*im.height>24_000_000 or not 1.1<=im.width/im.height<=3.3:raise ValueError('non-photo dimensions')
     return (im.width,im.height),url
    data=r.read(limit+1)
    if len(data)>limit:raise ValueError('large page')
    return data,url
  except HTTPError as e:
   if e.code in (301,302,303,307,308) and e.headers.get('Location'):url=urljoin(url,e.headers['Location']);continue
   raise
 raise ValueError('redirect limit')
norm=lambda x:re.sub(r'\s','',unicodedata.normalize('NFKC',x))
gallery_re=re.compile('校园风光|校园风景|校园景观|校园掠影|校园风貌|校园全景|美丽校园|学校风光|校园印象')
negative=re.compile('logo|校徽|标志|二维码|示意|平面图|标示牌|海报|图标|地图|活动|领导|新闻|会议|讲座|icon|weixin|wechat|qrcode|arrow|erweima',re.I)
def run(school):
 result={'id':school['id'],'name':school['name'],'status':'official_unavailable'}
 sites=sorted(school['websites'],key=lambda s:('english.' in s or '//en.' in s,len(s)))[:2]
 for site in sites:
  domain=basehost(site)
  if not domain or domain in ('gaokao.cn','jyzc.com'):continue
  origin='{0.scheme}://{0.netloc}'.format(urlsplit(site));rp=RobotFileParser()
  try:
   try:rules,_=fetch(origin+'/robots.txt',domain,100_000);rp.parse(rules.decode('utf-8','replace').splitlines())
   except HTTPError as e:
    if e.code not in (404,410):continue
    rp.parse([])
   if not rp.can_fetch(UA,site):result['status']='robots_disallowed';continue
   raw,home=fetch(site,domain);s=BeautifulSoup(raw,'html.parser');title=s.title.get_text('',strip=True) if s.title else ''
   if norm(school['name']) not in norm(title):result['status']='site_identity_unconfirmed';continue
   shared={urljoin(home,i.get('src','')) for i in s.select('img[src]')}
   galleries=[]
   for a in s.select('a[href]'):
    label=(a.get_text(' ',strip=True)+' '+a.get('title','')).strip();link=urljoin(home,a['href'])
    if len(label)<40 and gallery_re.search(label) and basehost(link)==domain and rp.can_fetch(UA,link):galleries.append(link)
   result['status']='no_gallery_photo'
   for page in list(dict.fromkeys(galleries))[:2]:
    try:
     data,actual=fetch(page,domain);g=BeautifulSoup(data,'html.parser');images=[]
     for img in g.select('img'):
      src=img.get('data-original') or img.get('data-src') or img.get('src') or '';url=urljoin(actual,src);a=img.find_parent('a');caption=img.get('alt') or img.get('title') or (a.get('title') if a else '') or ''
      if not src or basehost(url)!=domain or negative.search(caption+' '+url) or url in shared:continue
      if not rp.can_fetch(UA,url):continue
      images.append((0 if caption and gallery_re.search(caption) else 1 if caption else 2,url,caption))
     for _,url,caption in sorted(images,key=lambda x:x[0])[:8]:
      try:
       size,image=fetch(url,domain,image=True)
       return {**result,'status':'candidate','image':image,'title':caption.strip()[:150] or school['name']+' · 官网校园风光','source_url':actual,'provider':'official','dimensions':size}
      except Exception:continue
    except Exception:continue
  except Exception:continue
 return result
def main():
 catalog=json.loads((ROOT/'config/official_school_website_matches.json').read_text(encoding='utf-8'));done=set()
 if OUT.exists():done={json.loads(x)['id'] for x in OUT.read_text(encoding='utf-8').splitlines() if x}
 tasks=[s for s in catalog if s['id'] not in done];n=0;found=0
 with ThreadPoolExecutor(max_workers=16) as pool:
  for f in as_completed([pool.submit(run,s) for s in tasks]):
   result=f.result()
   with OUT.open('a',encoding='utf-8') as out:out.write(json.dumps(result,ensure_ascii=False)+'\n')
   n+=1;found+=result['status']=='candidate'
   if n%100==0:print('official checked',n,'/',len(tasks),'found',found,flush=True)
 print('official complete',n,'found',found,flush=True)
if __name__=='__main__':main()

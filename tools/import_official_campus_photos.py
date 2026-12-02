"""Import verified official-campus photo links without changing existing media."""
from pathlib import Path
import os,json,sys
ROOT=Path(__file__).resolve().parents[1]
for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
 if line.strip() and not line.lstrip().startswith('#') and '=' in line:
  k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip())
sys.path.insert(0,str(ROOT))
from src.routers.school_portal import content_database,validate_item,audit
from sqlalchemy import text
path=Path(sys.argv[1]);entries=json.loads(path.read_text(encoding='utf-8'))['results'];counts={'imported':0,'existing_media':0,'skipped_unclear':0}
with content_database() as c:
 for e in entries:
  if e['status']!='candidate':continue
  if any(x in e['title'] for x in ['平面','标示牌','活动','下载查看','廉洁']) or e['name']=='广州大学':counts['skipped_unclear']+=1;continue
  sid=int(e['id']);school=c.execute(text('SELECT name FROM school WHERE id=:id'),{'id':sid}).scalar()
  if school!=e['name']:raise ValueError('school identity mismatch')
  existing=c.execute(text("SELECT COUNT(*) FROM school_portal_content WHERE school_id=:id AND kind='media' AND published=1 AND JSON_UNQUOTE(JSON_EXTRACT(data,'$.media_type')) IN ('photo','cover')"),{'id':sid}).scalar()
  if existing:counts['existing_media']+=1;continue
  data=validate_item('media',{'title':e['title'],'media_type':'cover','url':e['image'],'source_url':e['source_url'],'source_note':'来自学校官网校园风光页面，图片版权归原权利人所有。','rights':'source_link'})
  existing=c.execute(text('SELECT id FROM school_portal_content WHERE school_id=:id AND external_key=:key'),{'id':sid,'key':'official-campus:cover'}).scalar()
  if existing:counts['existing_media']+=1;continue
  params={'id':sid,'data':json.dumps(data,ensure_ascii=False),'key':'official-campus:cover'}
  result=c.execute(text("INSERT INTO school_portal_content(school_id,kind,external_key,data,published) VALUES(:id,'media',:key,:data,1)"),params)
  audit(c,sid,None,'source_import',None,data,result.lastrowid);counts['imported']+=1
print(json.dumps(counts,ensure_ascii=False))

"""Validate a reviewed school-content bundle; --apply imports without overwriting administrator edits."""
from pathlib import Path
import argparse,json,os,sys,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('bundle',type=Path);parser.add_argument('--apply',action='store_true');parser.add_argument('--fill-missing',action='store_true',help='Keep existing fields and curated content');args=parser.parse_args()
 if args.bundle.stat().st_size>20_000_000:raise ValueError('Bundle too large')
 env_file=ROOT/'.env'
 for line in (env_file.read_text(encoding='utf-8-sig') if env_file.exists() else '').splitlines():
  if line.strip() and not line.lstrip().startswith('#') and '=' in line:
   k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip())
 from src.routers.school_portal import Profile,validate_item,content_database,audit,loads
 from sqlalchemy import text
 seed=json.loads(args.bundle.read_text(encoding='utf-8'));assert isinstance(seed,list) and len(seed)<=3000
 prepared=[];seen=set()
 for entry in seed:
  sid=int(entry['school_id']);assert sid>0 and sid not in seen;seen.add(sid)
  profile=Profile.model_validate(entry['profile']).model_dump();items=[];keys=set()
  assert len(entry['items'])<=5000
  for item in entry['items']:
   key=item['external_key'];assert isinstance(key,str) and 1<=len(key)<=100 and key not in keys;keys.add(key)
   data=validate_item(item['kind'],item['data']);published=bool(item.get('published',False))
   if published and not data['source_url']:raise ValueError('Published imports need a source URL')
   items.append({'kind':item['kind'],'key':key,'data':data,'published':published})
  prepared.append({'id':sid,'name':entry['school_name'],'profile':profile,'items':items})
 counts={'create':0,'source_update':0,'unchanged':0,'administrator_edit_preserved':0}
 def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True)
 with content_database() as c:
  for entry in prepared:
   sid=entry['id'];school=c.execute(text('SELECT name FROM school WHERE id=:id'),{'id':sid}).scalar()
   if school!=entry['name']:raise ValueError('School identity mismatch: '+str(sid))
   old=c.execute(text('SELECT * FROM school_portal_profiles WHERE school_id=:id FOR UPDATE'),{'id':sid}).mappings().first()
   if old and old['updated_by'] is not None:counts['administrator_edit_preserved']+=1
   else:
    profile=entry['profile']
    if args.fill_missing and old:
     current=Profile.model_validate(loads(old['data'])).model_dump()
     profile={key: current[key] or value for key,value in profile.items()}
    if old and canonical(Profile.model_validate(loads(old['data'])).model_dump())==canonical(profile):
     counts['unchanged']+=1
     profile=None
    if profile is not None:counts['source_update' if old else 'create']+=1
    if args.apply and profile is not None:
     c.execute(text('INSERT INTO school_portal_profiles(school_id,data) VALUES(:id,:data) ON DUPLICATE KEY UPDATE data=:data,revision=revision+1'),{'id':sid,'data':canonical(profile)})
     audit(c,sid,None,'source_refresh' if old else 'source_import',loads(old['data']) if old else None,profile)
   existing_titles=set()
   if args.fill_missing and entry['items']:
    rows=c.execute(text("SELECT kind, data FROM school_portal_content WHERE school_id=:id"),{'id':sid}).mappings()
    existing_titles={(row['kind'],loads(row['data']).get('title')) for row in rows}
   for item in entry['items']:
    old=c.execute(text('SELECT * FROM school_portal_content WHERE school_id=:id AND external_key=:key FOR UPDATE'),{'id':sid,'key':item['key']}).mappings().first()
    if old and old['updated_by'] is not None:counts['administrator_edit_preserved']+=1;continue
    if args.fill_missing and (old or (item['kind'],item['data']['title']) in existing_titles):
     counts['unchanged']+=1
     continue
    if old and old['kind']!=item['kind']:raise ValueError('Imported content kind changed')
    if old and canonical(loads(old['data']))==canonical(item['data']) and bool(old['published'])==item['published']:counts['unchanged']+=1;continue
    counts['source_update' if old else 'create']+=1
    if not args.apply:continue
    parameters={'id':sid,'kind':item['kind'],'key':item['key'],'data':canonical(item['data']),'published':item['published']}
    c.execute(text('INSERT INTO school_portal_content(school_id,kind,external_key,data,published) VALUES(:id,:kind,:key,:data,:published) ON DUPLICATE KEY UPDATE data=:data,published=:published,revision=revision+1'),parameters)
    iid=old['id'] if old else c.execute(text('SELECT id FROM school_portal_content WHERE school_id=:id AND external_key=:key'),parameters).scalar()
    audit(c,sid,None,'source_refresh' if old else 'source_import',loads(old['data']) if old else None,item['data'],iid)
 print(json.dumps({'applied':args.apply,'schools':len(seed),'bundle_sha256':hashlib.sha256(args.bundle.read_bytes()).hexdigest(),**counts}))
if __name__=='__main__':
 try:main()
 except Exception as exc:
  # Never print connection exceptions or credential-bearing URLs.
  print('Import failed:',type(exc).__name__,file=sys.stderr);sys.exit(1)

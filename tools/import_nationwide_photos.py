"""Import the validated per-school bundle; preserve existing and edited media."""
from pathlib import Path
import os,sys,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
 if line.strip() and not line.lstrip().startswith('#') and '=' in line:
  k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip())
sys.path.insert(0,str(ROOT))
from src.routers.school_portal import content_database,validate_item,audit
from sqlalchemy import text
def main():
 bundle=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'));counts={'imported':0,'existing_preserved':0,'invalid':0};providers={}
 with content_database() as c:
  for item in bundle['selected']:
   sid=int(item['id']);name=c.execute(text('SELECT name FROM school WHERE id=:id'),{'id':sid}).scalar()
   if name!=item['name']:raise ValueError('School identity mismatch')
   old=c.execute(text("SELECT id FROM school_portal_content WHERE school_id=:id AND kind='media' AND ((published=1 AND JSON_UNQUOTE(JSON_EXTRACT(data,'$.media_type')) IN ('cover','photo')) OR external_key='national-campus-cover-v1') LIMIT 1"),{'id':sid}).first()
   if old:counts['existing_preserved']+=1;continue
   commons_note = ('开放图库照片；学校实体对应关系来源于Wikidata '+item['entity']+'，作者与许可证见标注。' if item.get('entity') else '开放图库照片；学校名称根据图片描述和来源资料核对，作者与许可证见标注。')
   note={'official':'来自学校官网的校园风光页面；版权归原权利人所有。','commons':commons_note,'amap':'高德地点详情返回的照片；地点：'+item.get('poi_name','')+'；POI ID：'+item.get('poi_id','')+'。具体拍摄校区与时间以原始来源为准。'}[item['provider']]
   data={'title':item['title'][:160],'media_type':'cover','provider':item['provider'],'url':item['image'],'source_url':item['source_url'],'source_note':note,'rights':'licensed' if item['provider']=='commons' else 'source_link'}
   if item['provider']=='commons':
    data.update({k:item.get(k,'') for k in ('creator','attribution','license_name','license_url')})
    if data['license_url'].startswith('//'):data['license_url']='https:'+data['license_url']
   try:data=validate_item('media',data)
   except Exception:counts['invalid']+=1;continue
   result=c.execute(text("INSERT INTO school_portal_content(school_id,kind,external_key,data,published) VALUES(:id,'media','national-campus-cover-v1',:data,1)"),{'id':sid,'data':json.dumps(data,ensure_ascii=False)})
   audit(c,sid,None,'national_photo_import',None,data,result.lastrowid);counts['imported']+=1;providers[item['provider']]=providers.get(item['provider'],0)+1
 print(json.dumps({**counts,'providers':providers,'bundle_sha256':hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()}))
if __name__=='__main__':main()

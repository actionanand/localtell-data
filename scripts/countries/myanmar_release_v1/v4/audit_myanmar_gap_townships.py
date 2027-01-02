"""Provide source-backed township context for district-unknown points, no district inference."""
import json,zipfile,gzip,sys,collections
from pathlib import Path
from review_myanmar_v2 import *
from stage_coastal_geometry import geom,prepared,hits,bounds_intersect
source,region_file,assignment_file,out=map(Path,sys.argv[1:]);pin(source,'v1')
with zipfile.ZipFile(source) as z:fs=json.loads(gzip.decompress(z.read('myanmar-administrative-review.json.gz')))['features']
region={f['properties']['packId']:geom(f) for f in json.loads(region_file.read_text())['features']}
raw={f['iso']:feature_geom(f) for f in fs if f.get('iso') in region and f['admin_level']=='4'}
towns=collections.defaultdict(dict);names={}
for f in fs:
 if f['osm_type']!='relation' or f['admin_level']!='7' or not f.get('rings') or not f['name'].endswith('Township'):continue
 try:g=feature_geom(f)
 except (ValueError,RuntimeError):continue
 if not g or not g.IsValid():continue
 vals=sorted([(g.Intersection(h).GetArea(),c) for c,h in raw.items() if bounds_intersect(g.GetEnvelope(),h.GetEnvelope())],reverse=True)
 if not vals or vals[0][0]/g.GetArea()<.95:continue
 c=vals[0][1];towns[c][f['osm_id']]=g;names[f['osm_id']]=f['name']
tp={c:prepared(v) for c,v in towns.items()}
results=[];stats=collections.Counter()
for r in json.loads(assignment_file.read_text()):
 if r['districtRelationId'] is not None:continue
 ms=hits(tp.get(r['pack'],{}),point(*r['point']))
 if len(ms)==1:
  results.append(dict(r,townshipRelationId=ms[0],township=names[ms[0]]));stats[r['pack']]+=1
print('Unique township context',len(results),dict(stats),flush=True)
out.write_text(json.dumps({'status':'review-only, no district inference','rows':results,'counts':stats},ensure_ascii=False,indent=2)+'\n')

import json,sys,gzip,zipfile,collections,hashlib
from pathlib import Path
from review_myanmar_v2 import *
from stage_coastal_geometry import geom,prepared,hits,bounds_intersect
def load_features(path):return json.loads(path.read_text())['features']
def feature(code,ident,name,g):
 return {'type':'Feature','properties':{'packId':code,'relationId':ident,'name':name},'geometry':json.loads(g.ExportToJson())}
def main():
 source,coast,recovered,output=map(Path,sys.argv[1:])
 pin(source,'v1')
 with zipfile.ZipFile(source) as z:
  admin=json.loads(gzip.decompress(z.read('myanmar-administrative-review.json.gz')))['features']
  settlements=json.loads(gzip.decompress(z.read('myanmar-geographic-review.json.gz')))['features']
 land={f['properties']['packId']:geom(f) for f in load_features(coast)}
 raw={f['iso']:feature_geom(f) for f in admin if f.get('iso') in land and f['admin_level']=='4'}
 restored={f['properties']['relationId']:geom(f) for f in load_features(recovered)}
 ds={c:{} for c in land};excluded=[]
 for f in admin:
  if f['osm_type']!='relation' or f['admin_level']!='6':continue
  g=restored.get(f['osm_id'])
  if g is None:
   try:g=feature_geom(f)
   except (ValueError,RuntimeError):continue
  if not g or not g.IsValid():continue
  areas=sorted([(g.Intersection(h).GetArea(),c) for c,h in raw.items() if bounds_intersect(g.GetEnvelope(),h.GetEnvelope())],reverse=True)
  if not areas or areas[0][0]<=0:continue
  v,c=areas[0]
  # Foreign polygons are never selected by merely touching Myanmar. Require
  # almost all of source district to be in one source region.
  if v/g.GetArea()<.95:
   excluded.append({'id':f['osm_id'],'name':f['name'],'maxRegionFraction':v/g.GetArea()});continue
  q=union([g.Intersection(land[c])]).SetPrecision(1e-7)
  # tiny inward rounding relative to the already-reviewed land avoids crossing it
  # (district output never extends into withheld foreign/water area).
  q=union([q.Intersection(land[c])])
  if not q or not q.IsValid() or q.GetArea()<=0:continue
  ds[c][f['osm_id']]=(f['name'],q)
 ar=equal_area(); result={};report={};features=[];gaps=[];overlaps=[]
 for c,h in land.items():
  entries=ds[c]; masks=collections.defaultdict(list)
  for a,(an,g) in sorted(entries.items()):
   for b,(bn,k) in sorted(entries.items()):
    if a>=b or not bounds_intersect(g.GetEnvelope(),k.GetEnvelope()):continue
    p=union([g.Intersection(k)])
    if p.GetArea()>1e-14:
     masks[a].append(p);masks[b].append(p)
     overlaps.append({'pack':c,'a':a,'b':b,'names':[an,bn],'areaKm2':ar(p)})
  clean={}
  for i,(name,g) in sorted(entries.items()):
   # Do not guess a winner: withhold positive-area overlap from both. Subtract
   # a sub-metre clearance before quantization so serialization is conservative.
   q=g.Difference(union(masks[i]).Buffer(3e-7,1)) if i in masks else g
   q=union([q.SetPrecision(1e-7),]).Intersection(h)
   q=union([q])
   if q.GetArea()<=0:continue
   need(q.IsValid(),f'invalid district {i}')
   need(q.Difference(h).GetArea()<1e-12,f'district outside land {i}')
   clean[i]=(name,q);features.append(feature(c,i,name,q))
  for a,(an,g) in clean.items():
   for b,(bn,k) in clean.items():
    if a<b and bounds_intersect(g.GetEnvelope(),k.GetEnvelope()):need(g.Intersection(k).GetArea()<1e-12,f'overlap {a}/{b}')
  result[c]=clean
  district_union=union([g for _,g in clean.values()])
  gap=union([h.Difference(district_union)])
  if gap.GetArea()>1e-12:gaps.append(feature(c,None,'District unavailable — review only',gap))
  report[c]={'districts':len(clean),'sourceDistricts':len(entries),'landKm2':ar(h),'districtGapKm2':ar(gap),'settlements':0,'districtUnknown':0}
  print(c,report[c],flush=True)
 regp=prepared(land); dp={c:prepared({i:g for i,(_,g) in d.items()}) for c,d in result.items()}
 accepted=[];assignments=[]
 for f in settlements:
  if f['place_type']=='administrative_boundary' or not f.get('point'):continue
  p=point(*f['point']); m=hits(regp,p)
  if not m:continue
  need(len(m)==1,'ambiguous region')
  c=m[0];m=hits(dp[c],p)
  ident=m[0] if len(m)==1 else None
  id=f"{f['osm_type']}:{f['osm_id']}"
  accepted.append(id);assignments.append({'id':id,'pack':c,'districtRelationId':ident,'district':result[c][ident][0] if ident else None,'point':f['point']})
  report[c]['settlements']+=1;report[c]['districtUnknown']+=ident is None
 # Pin exact v3 settlement inventory; coastal candidate's previous guard excluded 104 points,
 # none should be within its geometries.
 need(len(accepted)==59265,'settlement inventory changed '+str(len(accepted)))
 output.mkdir(exist_ok=False)
 def write(name,x): (output/name).write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n')
 write('districts.geojson',{'type':'FeatureCollection','features':features})
 write('district-gaps.geojson',{'type':'FeatureCollection','features':gaps})
 write('assignments.json',assignments)
 write('report.json',{'status':'REVIEW ONLY: unresolved district gaps and source conflicts retained; no country or district ownership inferred','sourceSha256':sha(source.read_bytes()),'coastSha256':sha(coast.read_bytes()),'restoredSha256':sha(recovered.read_bytes()),'packs':report,'sourceOverlaps':overlaps,'excludedCrossRegionCandidates':excluded})
 print('PASS',len(features),'district-equivalent rows',len(overlaps),'source overlap pairs',sum(r['districtUnknown'] for r in report.values()),'settlements without unique district')
if __name__=='__main__':main()

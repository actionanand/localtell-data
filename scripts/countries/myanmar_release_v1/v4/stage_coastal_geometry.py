#!/usr/bin/env python3
"""Review-only OSM Myanmar land geometry. No restricted reference data used."""
import argparse, collections, gzip, hashlib, json, sqlite3, tempfile, zipfile
from pathlib import Path
from osgeo import ogr
from review_myanmar_v2 import need, sha, pin, parts, union, point, polygon, feature_geom, equal_area, SOURCE, CODES, MANIFEST
ogr.UseExceptions()
COAST='f4cc3cc9da97b7b858e4553c498c3183c048854ac63b564409b18f23710249e6'
LAND='9addd433989483967471b7fb2999ca8c3487345ca3cb5325857af2f894bf650f'
GRID=1e-7
def geom(f):return ogr.CreateGeometryFromJson(json.dumps(f['geometry']))
def intersect(a,b):return union([a.Intersection(b)])
def diff(a,b):return union([a.Difference(b)])
def prepared(gs):return {k:(g.GetEnvelope(),g.CreatePreparedGeometry()) for k,g in gs.items()}
def hits(ps,p):
 return [k for k,(b,g) in ps.items() if b[0]<=p.GetX()<=b[1] and b[2]<=p.GetY()<=b[3] and g.Intersects(p)]
def feature(code,name,g):
 return {'type':'Feature','properties':{'packId':code,'name':name},'geometry':json.loads(g.ExportToJson())}
def bounds_intersect(a,b):return a[0]<=b[1] and a[1]>=b[0] and a[2]<=b[3] and a[3]>=b[2]
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 for k in ('v1','v2','reference','coastal','output'):ap.add_argument('--'+k,type=Path,required=True)
 a=ap.parse_args()
 for k in ('v1','v2','reference'):pin(getattr(a,k),k)
 need(sha(a.coastal.read_bytes())==COAST,'coastal input mismatch')
 need(not a.output.exists(),'output already exists')
 with zipfile.ZipFile(a.v1) as z:
  admin=json.loads(gzip.decompress(z.read('myanmar-administrative-review.json.gz')))
  places=json.loads(gzip.decompress(z.read('myanmar-geographic-review.json.gz')))
 need(admin['sourceSha256']==places['sourceSha256']==SOURCE,'source identity')
 fs={f['iso']:f for f in admin['features'] if (f['iso'] or '').startswith('MM-') and f['admin_level']=='4'}
 regs={k:feature_geom(f) for k,f in fs.items()};need(len(regs)==15 and all(g.IsValid() for g in regs.values()),'region inventory')
 mm=union(regs.values()); x0,x1,y0,y1=mm.GetEnvelope()
 window=polygon([(y0-0.1,x0-0.1),(y1+0.1,x0-0.1),(y1+0.1,x1+0.1),(y0-0.1,x1+0.1),(y0-0.1,x0-0.1)])
 mask=geom(json.load(gzip.open(a.reference,'rt')))
 mask=intersect(mask,window)
 print('read source land',flush=True)
 with zipfile.ZipFile(a.coastal) as z:
  raw=z.read('myanmar-land.geojson.gz');need(sha(raw)==LAND,'land checksum')
  landrows=json.loads(gzip.decompress(raw))['features']
 landpieces=[];invalid=0
 for f in landrows:
  g=geom(f)
  if not bounds_intersect(g.GetEnvelope(),window.GetEnvelope()):continue
  if not g.IsValid():
   invalid+=1;g=union([g.MakeValid()])
  need(g.IsValid(),'land source unrepairable')
  landpieces.append(g)
 land=union(landpieces);need(land.IsValid(),'invalid land union')
 print('land union',len(landpieces),'repair candidates',invalid,flush=True)
 india=[]
 with zipfile.ZipFile(a.v2) as z:
  raw=z.read('india/manifest.json');need(sha(raw)==MANIFEST,'India manifest mismatch')
  offers={x['id']:x for x in json.loads(raw)['packs']}
  for code in CODES:
   raw=z.read('india/'+code+'.db.gz');need(sha(raw)==offers[code]['sha256'],'India asset mismatch')
   with tempfile.TemporaryDirectory() as t:
    path=Path(t)/'in.db';path.write_bytes(gzip.decompress(raw))
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
     for s, in db.execute('SELECT geometry FROM place_geometry'):
      g=polygon([tuple(map(float,x.split(','))) for x in s.split(';')])
      if bounds_intersect(g.GetEnvelope(),window.GetEnvelope()):india.append(intersect(g,window))
 indian=union(india); guard=union([mask,indian])
 # Conservative inward clearance around India for serialized coordinates.
 protect=guard.Buffer(3*GRID,1).SetPrecision(GRID)
 area=equal_area()
 result={};report={}
 for code,g in sorted(regs.items()):
  raw_land=intersect(g,land)
  # snap-round then subtract guard. Difference is validated after quantization.
  q=diff(raw_land.SetPrecision(GRID),protect)
  q=union([q.SetPrecision(GRID)])
  need(q.IsValid() and q.GetArea()>0,code+' invalid land footprint')
  need(q.Intersection(guard).GetArea()==0,code+' overlaps India reference/packs')
  need(q.Difference(raw_land).GetArea()<1e-7,code+' large snap rounding land expansion')
  result[code]=q
  report[code]={'sourceKm2':area(g),'landKm2':area(raw_land),'candidateKm2':area(q),'coastalRemovedKm2':area(g.Difference(raw_land)),'indiaExcludedKm2':area(raw_land.Intersection(protect)),'components':len(parts(q))}
  print(code,report[code],flush=True)
 for k,g in result.items():
  for j,h in result.items():
   if k<j and bounds_intersect(g.GetEnvelope(),h.GetEnvelope()):need(g.Intersection(h).GetArea()<1e-14,'candidate region overlap '+k+'/'+j)
 by_code=prepared(result);source_prep=prepared(regs);gp=guard.CreatePreparedGeometry()
 counts={k:collections.Counter() for k in result};outside=collections.Counter();unresolved=[]
 for f in places['features']:
  if f['place_type']=='administrative_boundary':continue
  if not f.get('point'):outside['missing point']+=1;continue
  p=point(*f['point'])
  if gp.Intersects(p):outside['India exclusion']+=1;continue
  codes=hits(by_code,p)
  if len(codes)!=1:
   outside['outside land footprint' if not codes else 'ambiguous region']+=1;continue
  code=codes[0];counts[code]['settlements']+=1
  if f.get('name_source')=='unresolved':
   counts[code]['unresolved']+=1
   unresolved.append({'id':f"{f['osm_type']}:{f['osm_id']}",'pack':code,'name':f['name'],'candidates':f.get('name_candidates',{}),'point':f['point']})
 need(not outside['ambiguous region'],'ambiguous land points')
 a.output.mkdir()
 (a.output/'regions.geojson').write_text(json.dumps({'type':'FeatureCollection','features':[feature(k,fs[k]['name'],v) for k,v in sorted(result.items())]},ensure_ascii=False,separators=(',',':'))+'\n')
 # This file contains OSM source names, never MIMU/HDX rows.
 (a.output/'unresolved.json').write_text(json.dumps(unresolved,ensure_ascii=False)+'\n')
 (a.output/'report.json').write_text(json.dumps({'status':'review-only; publication blocked','regions':report,'counts':counts,'outside':outside,'invalidLandSourceRepairs':invalid,'sourceZipSha256':COAST,'landSha256':LAND},indent=2)+'\n')
 print('PASS zero India overlaps; points',sum(c['settlements'] for c in counts.values()),'unresolved',len(unresolved),'excluded',outside,flush=True)
if __name__=='__main__':main()

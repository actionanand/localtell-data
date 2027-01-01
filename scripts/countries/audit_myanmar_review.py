"""Reproduce the pinned, review-only Myanmar v1 geometry/name audit. Requires GDAL Python bindings."""
import argparse,zipfile,gzip,json,collections,hashlib
from osgeo import ogr,osr
from pathlib import Path
ogr.UseExceptions()
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--review-zip',required=True,type=Path)
parser.add_argument('--reference',required=True,type=Path)
parser.add_argument('--report',required=True,type=Path)
args=parser.parse_args()
def pin(path,expected):
 if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
  raise ValueError(f'Checksum mismatch: {path}')
pin(args.review_zip,'dc14532062a85d7bd33bc36fb970c613dcb366fff9b63dd3f2cbd21898e4674e')
if args.report.exists():raise FileExistsError(args.report)
with zipfile.ZipFile(args.review_zip) as z:
 a,g=[json.loads(gzip.decompress(z.read(f))) for f in ('myanmar-administrative-review.json.gz','myanmar-geographic-review.json.gz')]
for d,mode in ((a,'administrative'),(g,'geographic')):
 if (d['sourceSha256'],d['sourceBytes'],d['countryCode'],d['mode'],d['status'])!=('e71b9f96a89602f4cc0bed19560285aa2a633aeff935c8927b91e60868652cde',290927609,'MM',mode,'review-only; publication blocked'):
  raise ValueError('Unexpected source metadata')
maskpath=args.reference
pin(maskpath,'f9e7ebfc949ccd57a93942c6e093d71b21bc6510ccc74afe735ea5f02a597f27')
mask=ogr.CreateGeometryFromJson(json.dumps(json.load(gzip.open(maskpath,'rt'))['geometry']))
m=mask.CreatePreparedGeometry()
def geom(f):
 if not f.get('rings'):return None
 multi=ogr.Geometry(ogr.wkbMultiPolygon)
 for raw in f['rings']:
  ring=ogr.Geometry(ogr.wkbLinearRing)
  for lat,lon in raw:ring.AddPoint_2D(lon,lat)
  p=ogr.Geometry(ogr.wkbPolygon);p.AddGeometry(ring)
  if not p.IsValid():return None
  multi.AddGeometry(p)
 return multi.UnaryUnion()
def union(gs):
 multi=ogr.Geometry(ogr.wkbMultiPolygon)
 for g in gs:
  if g.GetGeometryName()=='POLYGON':multi.AddGeometry(g)
  elif g.GetGeometryName()=='MULTIPOLYGON':
   for p in g:multi.AddGeometry(p)
 return multi.UnaryUnion()
def iden(f):return f"{f['osm_type']}:{f['osm_id']}"
def pt(f):
 p=ogr.Geometry(ogr.wkbPoint);p.AddPoint_2D(f['point'][1],f['point'][0]);return p
def hit(b,p):return b[0]<=p.GetX()<=b[1] and b[2]<=p.GetY()<=b[3]
def prep(g):return (g.GetEnvelope(),g.CreatePreparedGeometry())
src=osr.SpatialReference();src.ImportFromEPSG(4326);src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
dst=osr.SpatialReference();dst.ImportFromProj4('+proj=laea +lat_0=21 +lon_0=96 +datum=WGS84 +units=m +no_defs');dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr=osr.CoordinateTransformation(src,dst)
def km2(g):
 if g.IsEmpty():return 0.
 h=g.Clone();h.Transform(tr);return h.GetArea()/1e6
regions={f['iso']:geom(f) for f in a['features'] if (f['iso'] or '').startswith('MM-') and f['admin_level']=='4'}
assert len(regions)==15 and all(regions.values())
country=geom(next(f for f in a['features'] if f['osm_id']==50371 and f['osm_type']=='relation'))
print('country valid',country.IsValid(),'regions',len(regions),'area',km2(country),flush=True)
counts={c:collections.Counter() for c in regions}
region_report={}
for c,h in regions.items():
 region_report[c]={'areaKm2':km2(h),'indiaOverlapKm2':km2(h.Intersection(mask)),'outsideSourceCountryKm2':km2(h.Difference(country))}
 print(c,region_report[c],flush=True)
u=union(regions.values())
national_gap=km2(country.Difference(u)); national_extra=km2(u.Difference(country))
print('national gap',national_gap,'extra',national_extra,flush=True)
for c,h in regions.items():
 for d,k in regions.items():
  if c<d and h.Intersects(k):
   v=km2(h.Intersection(k))
   if v>1e-8: print('region overlap',c,d,v,flush=True)
rp={c:prep(h) for c,h in regions.items()}
out=collections.Counter(); unresolved=[]; indian=[]; missing=[]; ambiguous=[]; dists={c:[] for c in regions}
for f in a['features']:
 if f['admin_level']!='6' or f['osm_type']!='relation':continue
 h=geom(f)
 if not h:
  missing.append((iden(f),f['name'],f.get('geometry_issue'),f.get('tags',{}).get('is_in:country_code')));continue
 area=h.GetArea()
 hits=sorted([(h.Intersection(k).GetArea(),c) for c,k in regions.items() if h.Intersects(k)],reverse=True)
 if not hits or hits[0][0]<=0:continue
 v,c=hits[0]
 if v/area<.99:print('district cross',c,f['name'],round(v/area,5),flush=True)
 dists[c].append((f,h.Intersection(regions[c])))
print('missing level6 relations',len(missing),missing[:15],flush=True)
for c,ds in dists.items():
 uu=union([h for f,h in ds]);region_report[c].update(level6Relations=len(ds),level6CoveragePercent=100*uu.GetArea()/regions[c].GetArea());print('districts',c,len(ds),'coverage',round(region_report[c]['level6CoveragePercent'],4),flush=True)
for f in g['features']:
 if f['place_type']=='administrative_boundary':continue
 if not f.get('point'):out['no point']+=1;continue
 p=pt(f)
 hits=[c for c,(b,pg) in rp.items() if hit(b,p) and pg.Intersects(p)]
 if m.Intersects(p):
  out['India mask']+=1;indian.append((iden(f),f['name'],f['point'],hits));continue
 if len(hits)!=1:
  out['ambiguous region' if hits else 'outside region']+=1;ambiguous.append((iden(f),f['name'],f['point'],hits));continue
 c=hits[0];counts[c]['settlements']+=1
 if f.get('name_source')=='unresolved':
  counts[c]['unresolved']+=1;unresolved.append({'id':iden(f),'pack':c,'name':f['name'],'candidates':f.get('name_candidates'),'point':f['point']})
print('settlements',json.dumps(counts),'out',out,flush=True)
print('India sample',indian[:10],flush=True)
with args.report.open('x',encoding='utf-8') as f:
 json.dump({'status':'review only; publication blocked','regions':region_report,'nationalGapKm2':national_gap,'nationalExtraKm2':national_extra,'counts':counts,'outside':out,'unresolved':unresolved,'india':indian,'unassigned':ambiguous,'missingLevel6':missing},f,ensure_ascii=False,indent=2)

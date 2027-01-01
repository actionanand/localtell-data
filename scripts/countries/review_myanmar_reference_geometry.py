"""Private comparison; no source geometry or names exported."""
import argparse, json, zipfile, gzip, hashlib
from pathlib import Path
from osgeo import ogr
from review_myanmar_v2 import union, feature_geom, equal_area, point, parts, pin, need
parser=argparse.ArgumentParser(description=__doc__)
for key in ('reference-zip','v1','india-reference'):
 parser.add_argument('--'+key,type=Path,required=True)
a=parser.parse_args()
need(hashlib.sha256(a.reference_zip.read_bytes()).hexdigest() == '66a7ec16328dad5d229359370b5653d898577ba803639103a8dee09c1beaaffe','HDX checksum mismatch')
pin(a.v1,'v1')
z=zipfile.ZipFile(a.reference_zip)
area=equal_area()
def load(level):
 rows=json.loads(z.read(f'mmr_admin{level}.geojson'))['features']
 out=[]; bad=[]
 for f in rows:
  g=ogr.CreateGeometryFromJson(json.dumps(f['geometry']))
  if not g.IsValid():
   bad.append(f['properties'][f'adm{level}_pcode'])
   g=union([g.MakeValid()])
   need(g.IsValid(), 'invalid repair')
  out.append((f['properties'],g))
 return out,bad
levels={i:load(i) for i in range(4)}
need([len(levels[i][0]) for i in range(4)]==[1,18,80,330],'unexpected source inventory')
for i,(rows,bad) in levels.items():print('level',i,len(rows),'invalid',bad,flush=True)
maskfile=a.india_reference
pin(maskfile,'reference')
mask=ogr.CreateGeometryFromJson(json.dumps(json.load(gzip.open(maskfile,'rt'))['geometry']))
with zipfile.ZipFile(a.v1) as v:
 admin=json.loads(gzip.decompress(v.read('myanmar-administrative-review.json.gz')))
 regions={f['iso']:feature_geom(f) for f in admin['features'] if (f['iso'] or '').startswith('MM-') and f['admin_level']=='4'}
mm=union(regions.values());ref=levels[0][0][0][1]
print('OSM country region union km2',area(mm),'HDX',area(ref),'intersection',area(mm.Intersection(ref)),flush=True)
print('OSM only',area(mm.Difference(ref)),'HDX only',area(ref.Difference(mm)),flush=True)
print('India overlap OSM',area(mm.Intersection(mask)),'HDX',area(ref.Intersection(mask)),flush=True)
for props,g in levels[1][0]:
 a=area(g.Intersection(mask))
 if a>0:print('HDX overlap',props['adm1_name'],a,flush=True)
# Compare country-level evidence without silently modifying the input geometries.
for name,lat,lon in [('Kyunsu',12.4784028,98.4578761),('Dawei',14.0797232,98.1990191),('Myeik',12.4319552,98.5955711),('Namphalong',24.246776,94.3097718),('Z Choro',24.5738386,94.4864215),('Kaka',24.5617653,94.4556399),('Choro Khunou',24.5692995,94.478963)]:
 p=point(lat,lon)
 print('point',name,'HDX',ref.Intersects(p),'OSM',mm.Intersects(p),'India',mask.Intersects(p),'HDX region',[d['adm1_name'] for d,g in levels[1][0] if g.Intersects(p)],flush=True)
# Verify district union against reference country using repaired comparison-only geometry.
gd=union(g for f,g in levels[2][0]); gt=union(g for f,g in levels[3][0])
for name,g in [('district',gd),('township',gt)]:
 print('HDX',name,'gap km2',area(ref.Difference(g)),'outside km2',area(g.Difference(ref)),flush=True)

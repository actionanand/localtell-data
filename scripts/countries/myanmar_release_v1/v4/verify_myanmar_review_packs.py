import gzip,json,sqlite3,sys,tempfile,hashlib
from pathlib import Path
from review_myanmar_v2 import *
from stage_coastal_geometry import geom
from stage_myanmar_names import latin
root,regions,reference,decisions,assignments=map(Path,sys.argv[1:])
pin(reference,'reference')
manifest=json.loads((root/'review-manifest-MM.json').read_text());report=json.loads((root/'review-report-MM.json').read_text())
source={f['properties']['packId']:geom(f) for f in json.loads(regions.read_text())['features']}
mask=geom(json.load(gzip.open(reference,'rt')));gp=mask.CreatePreparedGeometry()
names={r['id']:r for r in json.loads(decisions.read_text())['decisions']}
expected={r['id']:r for r in json.loads(assignments.read_text())}
need(len(source)==15 and len(manifest['packs'])==15 and {p['id'] for p in manifest['packs']}==set(source),'pack inventory')
need({p.name for p in root.glob('*.db.gz')}=={x['archive'] for x in manifest['packs']},'archive inventory')
total=0;seen=set();withheld=set();district_unknown=0
def parse(s):return polygon([tuple(map(float,p.split(','))) for p in s.split(';')])
for item in manifest['packs']:
 c=item['id'];gz=root/item['archive'];raw=gzip.decompress(gz.read_bytes());need(sha(gz.read_bytes())==item['sha256'] and len(raw)==item['uncompressedBytes'],'checksum/size '+c)
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'review.db';p.write_bytes(raw)
  with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True) as db:
   need(db.execute('PRAGMA integrity_check').fetchone()==('ok',),'integrity')
   need(db.execute('PRAGMA foreign_key_check').fetchall()==[],'FK check')
   need(db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',),'rtree check')
   meta=dict(db.execute('SELECT key,value FROM pack_meta'))
   need(meta['pack_id']==c and meta['schema_version']=='3' and meta['territorial_boundary_review_only']=='true','review-only flag')
   extent=union([parse(s) for s, in db.execute("SELECT geometry FROM place_geometry g JOIN place p ON p.id=g.place_id WHERE p.admin_level='4'")])
   need(extent.SymDifference(source[c]).GetArea()<1e-12,'serialized region mismatch')
   need(extent.Intersection(mask).GetArea()==0,'India overlap')
   prep=extent.CreatePreparedGeometry()
   n=0
   for id,lat,lon,nm,di,osm,native,method in db.execute('SELECT p.id,p.latitude,p.longitude,p.name,p.district,s.osm_identity,s.original_name,s.method FROM place p JOIN review_place_source s ON s.place_id=p.id'):
    r=expected[osm];need(osm not in seen and r['pack']==c and [lat,lon]==r['point'],'source id or coordinate mismatch');seen.add(osm)
    pt=point(lat,lon);need(prep.Contains(pt) and not gp.Intersects(pt),'point outside reviewed land/inside India '+osm)
    if osm in names:
     dd=names[osm];need(dd['status']=='candidate' and nm==dd['display'] and latin(dd['romanized']) and dd['name'] in nm and method==dd['method'],'name drift '+osm)
    else:need(latin(nm),'not Latin '+osm)
    if di is None:district_unknown+=1
    else:need(di==r['district'],'district mismatch')
    n+=1
   gcount=0
   for s,mn,mx,ln,lx in db.execute('SELECT g.geometry,r.min_lat,r.max_lat,r.min_lng,r.max_lng FROM place_geometry g JOIN place_geometry_rtree r ON g.id=r.id'):
    g=parse(s); x0,x1,y0,y1=g.GetEnvelope()
    need(mn<=y0<=y1<=mx and ln<=x0<=x1<=lx,'RTree bounds')
    need(not gp.Intersects(g) or g.Intersection(mask).GetArea()==0,'India geometry overlap')
    need(prep.Contains(g) or g.Difference(extent).GetArea()<1e-12,'geometry outside reviewed region')
    gcount+=1
   need(gcount==db.execute('SELECT count(*) FROM place_geometry').fetchone()[0],'rtree coverage')
   need(n==report['packs'][c]['settlements'],'row inventory')
   for r in report['packs'][c]['withheld']:withheld.add(r['id'])
   total+=n;print('PASS',c,n,'source records',gcount,'stored rings',flush=True)
need(seen.isdisjoint(withheld) and seen|withheld==set(expected),'withheld accounting')
need(total==59248 and len(withheld)==17 and district_unknown==1993,'unexpected counts')
print('PASS',total,'settlements',len(withheld),'withheld',district_unknown,'district unknown; no publication',flush=True)

#!/usr/bin/env python3
"""Build review-gated Pakistan schema-v3 packs from checksum-pinned review JSON.
Requires GDAL Python bindings (GEOS 3.10+), never changes catalog or releases.
"""
import argparse, collections, ctypes as C, ctypes.util, datetime, gzip, hashlib, json, math, sqlite3, shutil, sys, tempfile
from pathlib import Path
from osgeo import ogr
ogr.UseExceptions()
SOURCE='e2f81be71ad5300838dbebbf85e1ea86804eb91be18b31f0610b30980e03195c'
INPUT='9c430f4f181f13b0ee0cdba75f661a7da0d516a9db4ee1fc643435af58da8637'
MASK='8c78e029ea9d145f25d850cab3f0afd050ee8dc20b443ae9d471a2167fe343b3'
CODES={'PK-BA':('Balochistan',1484,36),'PK-IS':('Islamabad Capital Territory',284,1),'PK-KP':('Khyber Pakhtunkhwa',4930,37),'PK-PB':('Punjab',15692,41),'PK-SD':('Sindh',8121,30)}
ALL=set(CODES)|{'PK-GB','PK-JK'}
TYPES={'city','town','village','hamlet','locality','suburb','neighbourhood'}
GRID=1e-7
PINNED={'name-decisions.json': '6bbf300a22f80f62a22567df58c02e00f678e0a709e0b8edbfa1d98d330a7dc0', 'district-corrections.geojson': '3724b6bbe539bbcb321eb4cf879d670d453edbf07d548fbd4a84343ca431017c', 'review-summary.json': 'b617be0f99141892422e25b6f0141caee9e9acc40f8545971c3c9dd21f680636', 'localtell-pakistan-gujranwala-review.json': '9268453ed9aa63604f49d437bcdd2a182c14714b1872e897d574b96e1d235ba4'}
def require(ok,message):
 if not ok: raise ValueError(message)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,obj):Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def key(f):return f"{f['osm_type']}:{f['osm_id']}"
def parts(g):
 if g.IsEmpty():return []
 if g.GetGeometryName()=='POLYGON':return [g]
 if g.GetGeometryName() in ('MULTIPOLYGON','GEOMETRYCOLLECTION'):return [p for k in g for p in parts(k)]
 return []
def union(gs):
 a=ogr.Geometry(ogr.wkbMultiPolygon)
 for g in gs:
  for p in parts(g):a.AddGeometry(p)
 return a.UnaryUnion()
def ring_poly(coords):
 r=ogr.Geometry(ogr.wkbLinearRing)
 for lat,lon in coords:r.AddPoint_2D(lon,lat)
 p=ogr.Geometry(ogr.wkbPolygon);p.AddGeometry(r)
 require(p.IsValid(),'invalid ring')
 return p
def geometry(f):
 if not f.get('rings'):return None
 try:return union([ring_poly(x) for x in f['rings']])
 except (ValueError,RuntimeError):return None
def point(lat,lon):
 g=ogr.Geometry(ogr.wkbPoint);g.AddPoint_2D(lon,lat);return g
def point_latlon(g):return (g.GetY(),g.GetX())
def hits(b,p):return b[0]<=p.GetX()<=b[1] and b[2]<=p.GetY()<=b[3]
def bbox_inter(a,b):return a[0]<=b[1] and b[0]<=a[1] and a[2]<=b[3] and b[2]<=a[3]
def prep(g):return (g.GetEnvelope(),g.CreatePreparedGeometry())
def matches(prepared,p):return [k for k,(b,q) in prepared.items() if hits(b,p) and q.Intersects(p)]
def rounded(g):return union([p.SetPrecision(GRID) for p in parts(g)])
# GEOS constrained triangulation, preserving original grid nodes.
def triangles(poly):
 lib=C.CDLL(ctypes.util.find_library('geos_c'))
 def bind(n,ret,*args):
  f=getattr(lib,n);f.restype=ret;f.argtypes=args;return f
 P=C.c_void_p; S=C.c_size_t
 init=bind('GEOS_init_r',P);finish=bind('GEOS_finish_r',None,P)
 readw=bind('GEOSGeomFromWKB_buf_r',P,P,P,S)
 triang=bind('GEOSConstrainedDelaunayTriangulation_r',P,P,P)
 writew=bind('GEOSGeomToWKB_buf_r',P,P,P,C.POINTER(S))
 free=bind('GEOSFree_r',None,P,P);destroy=bind('GEOSGeom_destroy_r',None,P,P)
 ctx=init();a=b=out=None
 try:
  w=bytes(poly.ExportToWkb()); buf=C.create_string_buffer(w);a=readw(ctx,buf,len(w));require(a,'GEOS WKB input')
  b=triang(ctx,a);require(b,'GEOS triangulation failed');size=S();out=writew(ctx,b,C.byref(size));require(out,'GEOS WKB output')
  return parts(ogr.CreateGeometryFromWkb(C.string_at(out,size.value)))
 finally:
  if out:free(ctx,out)
  if b:destroy(ctx,b)
  if a:destroy(ctx,a)
  finish(ctx)
def coords(p):return [(round(y,7),round(x,7)) for x,y,*_ in p.GetGeometryRef(0).GetPoints()]
def simple(g):return g.GetGeometryName()=='POLYGON' and g.GetGeometryCount()==1 and g.IsValid() and g.GetArea()>0
def cover(g):
 require(g.IsValid() and g.GetArea()>0,'invalid footprint')
 rings=[]
 for p in parts(g):
  if simple(p):rings.append(coords(p));continue
  ts=sorted(triangles(p),key=lambda t:tuple(coords(t)));require(ts and all(map(simple,ts)),'invalid triangulation')
  edges=collections.defaultdict(list)
  for i,t in enumerate(ts):
   c=coords(t)
   for a,b in zip(c,c[1:]):edges[tuple(sorted((a,b)))].append(i)
  require(all(len(v)<=2 for v in edges.values()),'nonmanifold triangulation')
  links=sorted((e,v[0],v[1]) for e,v in edges.items() if len(v)==2)
  root=list(range(len(ts))); merged=dict(enumerate(ts))
  def find(i):
   while root[i]!=i:root[i]=root[root[i]];i=root[i]
   return i
  for e,i,j in links:
   a,b=find(i),find(j)
   if a!=b:
    q=merged[a].Union(merged[b])
    if simple(q):root[b]=a;merged[a]=q;del merged[b]
  guards=[ts[i].Union(ts[j]) for e,i,j in links if find(i)!=find(j)]
  require(all(map(simple,guards)),'bad seam guard')
  rings.extend(coords(t) for t in list(merged.values())+guards)
 rings.sort()
 actual=union([ring_poly(r) for r in rings])
 require(actual.SymDifference(g).GetArea()<1e-12,'encoding changed footprint')
 return rings,actual
def encode(r):return ';'.join(f'{a:.7f},{b:.7f}' for a,b in r)
def contains(r,lat,lon):
 inside=False
 for (a,b),(c,d) in zip(r,r[1:]):
  if (a>lat)!=(c>lat) and lon<(d-b)*(lat-a)/(c-a)+b:inside=not inside
 return inside
def actual_rings(db,level):
 return union([ring_poly([tuple(map(float,p.split(','))) for p in s.split(';')]) for s, in db.execute("SELECT g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id WHERE p.place_type='administrative_boundary' AND p.admin_level=?",(level,))])
def build(raw_input,mask_path,review,out):
 require(sha(raw_input)==INPUT and sha(mask_path)==MASK,'wrong review/mask')
 summary=read(review/'review-summary.json')
 require(summary['sourceSha256']==SOURCE,'source mismatch')
 for line in (review/'SHA256SUMS').read_text().splitlines():
  h,n=line.split('  ',1);require(Path(n).name==n and sha(review/n)==h,'review checksum mismatch '+n)
 for name,digest in PINNED.items():require(sha(review/name)==digest,'review file drift '+name)
 src=json.load(gzip.open(raw_input,'rt'));fs=src['features']
 require(src['sourceSha256']==SOURCE and len(fs)==33632,'source review mismatch')
 mask=ogr.CreateGeometryFromJson(json.dumps(json.load(gzip.open(mask_path,'rt'))['geometry']));require(mask.IsValid(),'invalid India exclusion')
 mprep=mask.CreatePreparedGeometry()
 regions={f['iso']:geometry(f) for f in fs if f.get('iso') in ALL and f.get('admin_level')=='4' and f['place_type']=='administrative_boundary'}
 require(set(regions)==ALL and all(g and g.IsValid() for g in regions.values()),'region inventory mismatch')
 # Crop the large reference before buffering (the crop has a generous margin).
 env=union([regions[c] for c in CODES]).GetEnvelope();x0,x1,y0,y1=env
 window=ring_poly([(y0-1,x0-1),(y1+1,x0-1),(y1+1,x1+1),(y0-1,x1+1),(y0-1,x0-1)])
 protect=mask.Intersection(window).Buffer(2*GRID,1).SetPrecision(GRID)
 districts={c:{} for c in CODES}
 for f in fs:
  if f.get('admin_level')!='6' or f['place_type']!='administrative_boundary' or f['osm_type']!='relation':continue
  g=geometry(f)
  if not g or not g.IsValid():continue
  parents=sorted([(g.Intersection(h).GetArea(),c) for c,h in regions.items() if bbox_inter(g.GetEnvelope(),h.GetEnvelope())],reverse=True)
  if not parents or parents[0][0]<=0 or parents[0][1] not in CODES:continue
  c=parents[0][1];g=g.Intersection(regions[c])
  if g.GetArea()>0:districts[c][key(f)]=(f['name'],g)
 for f in read(review/'district-corrections.geojson')['features']:
  c=f['properties']['packId'];districts[c]['review:'+c]=(f['properties']['name'],ogr.CreateGeometryFromJson(json.dumps(f['geometry'])))
 decision_rows=read(review/'name-decisions.json');decisions={r['id']:r for r in decision_rows};require(len(decisions)==len(decision_rows)==504,'name decision count')
 prepared_regions={c:prep(regions[c]) for c in CODES}
 kept={c:[] for c in CODES};seen=set();withheld=[];outside=collections.Counter()
 for f in fs:
  if f['place_type']=='administrative_boundary':continue
  if f.get('geometry_issue') or not f.get('point'):outside['missing']+=1;continue
  p=point(*f['point'])
  if mprep.Intersects(p):outside['india']+=1;continue
  ms=matches(prepared_regions,p)
  if not ms:outside['outside']+=1;continue
  require(len(ms)==1,'ambiguous region '+key(f));c=ms[0]
  name=f['name'];r=decisions.get(key(f))
  if r:
   require(r['pack']==c and r['name']==name and r['point']==f['point'] and r['name_candidates']==f['name_candidates'],'name source drift '+key(f));seen.add(key(f))
   if r['decision']=='hold-for-evidence':withheld.append(r);continue
   name=r['displayName']
  else:require(f.get('name_source')!='unresolved','unreviewed name '+key(f))
  require(name and f['place_type'] in TYPES,'invalid name/type')
  kept[c].append((f,name,p))
 require(seen==set(decisions) and len(withheld)==13,'name coverage mismatch')
 out.mkdir(parents=True,exist_ok=False);report={};entries=[]
 for c,(name,n,dn) in CODES.items():
  print('Building',c,flush=True)
  require(len(districts[c])==dn and len(kept[c])+sum(r['pack']==c for r in withheld)==n,'count drift '+c)
  dp={};dr={};names={}
  for ident,(dname,g) in sorted(districts[c].items()):
   g=rounded(g.SetPrecision(GRID).Difference(protect))
   rr,actual=cover(g);require(actual.Intersection(mask).GetArea()==0,'India overlap '+ident)
   dp[ident]=actual;dr[ident]=rr;names[ident]=dname
  require(len(set(names.values()))==dn,'duplicate district name '+c)
  # Form parent from shared district partition, rather than independently rounding parent.
  extent=union(dp.values());pr,ext=cover(extent)
  require(ext.Intersection(mask).GetArea()==0,'India overlap '+c)
  gap=regions[c].Difference(protect).SymDifference(ext).GetArea()
  require(gap<0.000001,'unexpected source footprint gap '+c+': '+str(gap))
  # No positive-area district overlap, allowing only numerical noise.
  for a,g in dp.items():
   for b,h in dp.items():
    if a<b and bbox_inter(g.GetEnvelope(),h.GetEnvelope()):require(g.Intersection(h).GetArea()<1e-14,'district overlap '+a+'/'+b)
  pre={k:prep(g) for k,g in dp.items()}
  path=out/(c+'.db')
  with sqlite3.connect(path) as db:
   db.executescript("""CREATE TABLE pack_meta (key TEXT PRIMARY KEY NOT NULL,value TEXT NOT NULL);
CREATE TABLE place (id INTEGER PRIMARY KEY,name TEXT NOT NULL,place_type TEXT NOT NULL,admin_level TEXT NULL,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry (id INTEGER PRIMARY KEY,place_id INTEGER NOT NULL,geometry TEXT NOT NULL,FOREIGN KEY(place_id) REFERENCES place(id));
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);""")
   meta={'schema_version':'3','pack_id':c,'pack_name':name,'pack_version':'1','country_code':'PK','country_name':'Pakistan','pack_type':'province','boundary_code':c,'boundary_admin_level':'4','district_codes':','.join(sorted(dp)),'district_admin_level':'6','subdistrict_admin_level':'','source_sha256':SOURCE,'release_policy':'pk-reviewed-india-priority-grid-v1','review_input_sha256':INPUT,'india_exclusion_sha256':MASK}
   db.executemany('INSERT INTO pack_meta VALUES (?,?)',sorted(meta.items()))
   gid=0;pid=0
   def insert(nm,typ,level,district,p,rings):
    nonlocal gid,pid
    pid+=1;lat,lon=point_latlon(p)
    db.execute('INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)',(pid,nm,typ,level,None,district,name,c,lat,lon))
    for ring in rings:
     gid+=1;latitudes,longitudes=zip(*ring)
     db.execute('INSERT INTO place_geometry VALUES (?,?,?)',(gid,pid,encode(ring)))
     db.execute('INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)',(gid,min(latitudes),max(latitudes),min(longitudes),max(longitudes)))
   insert(name,'administrative_boundary','4',None,ext.PointOnSurface(),pr)
   for ident,g in sorted(dp.items()):insert(names[ident],'administrative_boundary','6',names[ident],g.PointOnSurface(),dr[ident])
   point_only=0
   for f,nm,p in sorted(kept[c],key=lambda t:key(t[0])):
    ms=matches(pre,p);require(len(ms)==1,'district assignment '+key(f)+': '+str(ms))
    lat,lon=point_latlon(p)
    require(any(contains(r,lat,lon) for r in pr),'serialized province lookup miss '+key(f))
    ident=ms[0];require(any(contains(r,lat,lon) for r in dr[ident]),'serialized district lookup miss '+key(f))
    rr=[]
    if f.get('rings'):
     g=geometry(f)
     if g and g.IsValid():
      g=rounded(g)
      if g.GetArea()>0 and g.Difference(dp[ident]).GetArea()==0 and g.Intersection(mask).GetArea()==0:
       rr,_=cover(g)
     if not rr:point_only+=1
    insert(nm,f['place_type'],None,names[ident],p,rr)
   db.commit()
   require(db.execute('PRAGMA integrity_check').fetchone()==('ok',),'sqlite integrity')
   require(db.execute('PRAGMA foreign_key_check').fetchall()==[],'foreign key integrity')
   require(db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',),'rtree integrity')
   require(actual_rings(db,'4').SymDifference(ext).GetArea()<1e-12,'serialized extent drift')
   require(actual_rings(db,'6').SymDifference(ext).GetArea()<1e-12,'serialized hierarchy drift')
  gz=out/(c+'.db.gz')
  with path.open('rb') as f,gz.open('wb') as dest,gzip.GzipFile(filename='',fileobj=dest,mode='wb',mtime=0,compresslevel=9) as z:shutil.copyfileobj(f,z)
  report[c]={'settlements':len(kept[c]),'districts':dn,'rows':pid,'geometryRows':gid,'pointOnlyGeometryExceptions':point_only,'sha256':sha(gz),'rawSha256':sha(path)}
  entries.append({'id':c,'name':name,'adminCode':c,'version':1,'displayOrder':len(entries)+1,'downloadUrl':f'https://github.com/actionanand/localtell-data/releases/download/country-pk-v1/{c}.db.gz','sha256':sha(gz),'compressedBytes':gz.stat().st_size,'uncompressedBytes':path.stat().st_size})
  print('PASS',c,report[c],flush=True)
 generated=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
 write(out/'manifest-PK.json',{'schemaVersion':1,'countryCode':'PK','countryName':'Pakistan','packType':'province','generatedAt':generated,'packs':entries})
 write(out/'provenance-PK.json',{'countryCode':'PK','sourceUrl':'https://download.geofabrik.de/asia/pakistan-latest.osm.pbf','sourceSha256':SOURCE,'reviewInputSha256':INPUT,'indiaExclusionSha256':MASK,'reviewFileHashes':PINNED,'generatedAt':generated,'releasePolicy':'pk-reviewed-india-priority-grid-v1','settlements':sum(r['settlements'] for r in report.values()),'districtCount':sum(r['districts'] for r in report.values()),'withheldNames':withheld,'excludedSourcePoints':dict(outside),'packs':report,'sourceAttribution':{'osm':'© OpenStreetMap contributors','osmLicense':'https://opendatacommons.org/licenses/odbl/1-0/','osmCopyright':'https://www.openstreetmap.org/copyright'},'limitations':['Generated romanizations are approximate; original labels retained.','PK-GB and PK-JK are excluded under the LocalTell India-priority lookup policy, not a sovereignty determination.']})
 verified=[]
 for c in CODES:
  with sqlite3.connect(out/(c+'.db')) as db:verified.append((c,actual_rings(db,'4')))
  (out/(c+'.db')).unlink()
 for a,g in verified:
  require(g.Intersection(mask).GetArea()==0,'stored India overlap '+a)
  for b,h in verified:
   if a<b and bbox_inter(g.GetEnvelope(),h.GetEnvelope()):require(g.Intersection(h).GetArea()<1e-14,'stored pack overlap '+a+'/'+b)
 files=sorted(out.iterdir());(out/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files))
 print('PASS all stored pack footprint checks; local assets only')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--mask',type=Path,required=True);p.add_argument('--review',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();build(a.input,a.mask,a.review,a.output)

#!/usr/bin/env python3
"""Build deliberately non-installable review-only schema-v3 Myanmar databases."""
import argparse,collections,ctypes as C, gzip,hashlib,json,sqlite3,sys,zipfile,shutil
from pathlib import Path
from review_myanmar_v2 import *
from stage_coastal_geometry import geom,prepared,hits
from stage_myanmar_names import latin
from prepare_pakistan_release import cover, encode, contains, ring_poly
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def k(f):return f"{f['osm_type']}:{f['osm_id']}"
def serialize(g):
 q=union([g.SetPrecision(1e-7)])
 return cover(q)
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 for n in ['source','regions','districts','assignments','names','reference','output']:ap.add_argument('--'+n,type=Path,required=True)
 a=ap.parse_args();pin(a.source,'v1');pin(a.reference,'reference')
 with zipfile.ZipFile(a.source) as z:fs=json.loads(gzip.decompress(z.read('myanmar-geographic-review.json.gz')))['features']
 inputs={k(f):f for f in fs if f['place_type']!='administrative_boundary'}
 assignments=read(a.assignments);names={r['id']:r for r in read(a.names)['decisions']}
 need(len(assignments)==59265 and len(names)==2744,'input inventory')
 mask=geom(json.load(gzip.open(a.reference,'rt')))
 rg={f['properties']['packId']:(f['properties']['name'],geom(f)) for f in read(a.regions)['features']}
 ds=collections.defaultdict(dict)
 for f in read(a.districts)['features']:
  p=f['properties'];ds[p['packId']][p['relationId']]=(p['name'],geom(f))
 by=collections.defaultdict(list)
 for r in assignments:by[r['pack']].append(r)
 a.output.mkdir(exist_ok=False);summary={};manifest=[]
 for c,(name,region) in sorted(rg.items()):
  print('BUILD',c,flush=True)
  rings,actual=serialize(region);need(actual.SymDifference(region).GetArea()<1e-12,'region serialization changed '+c)
  need(actual.Intersection(mask).GetArea()==0,'India region overlap '+c)
  district_rings={};district_geoms={}
  for i,(dn,dg) in sorted(ds[c].items()):
   # Inward rounding of districts avoids any serialized excursion outside the
   # already reviewed extent or into another district. Tiny lost strips remain unknown.
   q=union([dg.Buffer(-3e-7,1).SetPrecision(1e-7)])
   if not q or q.GetArea()<=0:continue
   rr,gg=serialize(q)
   need(gg.Difference(actual).GetArea()==0 and gg.Intersection(mask).GetArea()==0,'district escape '+str(i))
   district_rings[i]=rr;district_geoms[i]=gg
  dprep=prepared(district_geoms);regprep=actual.CreatePreparedGeometry()
  path=a.output/(c+'.db');count=collections.Counter();withheld=[]
  with sqlite3.connect(path) as db:
   db.executescript("""CREATE TABLE pack_meta (key TEXT PRIMARY KEY NOT NULL,value TEXT NOT NULL);
CREATE TABLE place (id INTEGER PRIMARY KEY,name TEXT NOT NULL,place_type TEXT NOT NULL,admin_level TEXT NULL,sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
CREATE TABLE place_geometry (id INTEGER PRIMARY KEY,place_id INTEGER NOT NULL,geometry TEXT NOT NULL,FOREIGN KEY(place_id) REFERENCES place(id));
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id,min_lat,max_lat,min_lng,max_lng);
CREATE TABLE review_place_source (place_id INTEGER PRIMARY KEY,osm_identity TEXT NOT NULL UNIQUE,original_name TEXT NOT NULL,method TEXT NOT NULL,FOREIGN KEY(place_id) REFERENCES place(id));""")
   meta={'schema_version':'3','pack_id':c,'pack_name':name,'pack_version':'1','country_code':'MM','country_name':'Myanmar','pack_type':'state-region','boundary_code':c,'boundary_admin_level':'4','district_admin_level':'6','subdistrict_admin_level':'','source_sha256':SOURCE,'release_policy':'review-only','territorial_boundary_review_only':'true'}
   db.executemany('INSERT INTO pack_meta VALUES (?,?)',sorted(meta.items()))
   pid=gid=0
   def insert(nm,typ,level,district,p,rr,identity=None,native=None,method=None):
    nonlocal pid,gid
    pid+=1
    db.execute('INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)',(pid,nm,typ,level,None,district,name,c,p.GetY(),p.GetX()))
    if identity:db.execute('INSERT INTO review_place_source VALUES (?,?,?,?)',(pid,identity,native,method))
    for ring in rr:
     gid+=1; lat,lon=zip(*ring)
     db.execute('INSERT INTO place_geometry VALUES (?,?,?)',(gid,pid,encode(ring)))
     db.execute('INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)',(gid,min(lat),max(lat),min(lon),max(lon)))
   insert(name,'administrative_boundary','4',None,actual.PointOnSurface(),rings)
   for i,gg in sorted(district_geoms.items()):
    dn=ds[c][i][0];insert(dn,'administrative_boundary','6',dn,gg.PointOnSurface(),district_rings[i])
   for row in sorted(by[c],key=lambda x:x['id']):
    ident=row['id'];f=inputs[ident];p=point(*row['point'])
    need(f['point']==row['point'] and regprep.Intersects(p),'point drift '+ident)
    dec=names.get(ident)
    if dec and dec['status']=='withheld':withheld.append({'id':ident,'point':row['point'],'originalName':dec['name'],'reason':dec['reason']});continue
    native=f['name_candidates'].get('name',f['name'])
    nm=dec['display'] if dec else f['name']; method=dec['method'] if dec else f.get('name_source','source')
    if dec:need(dec['point']==row['point'] and dec['name']==f['name'],'name drift '+ident)
    # All names use their source English/Latin name or reviewed bilingual proposal.
    if not latin(dec['romanized'] if dec else nm):
     withheld.append({'id':ident,'point':row['point'],'originalName':native,'reason':'source-selected name not fully Latin'});continue
    lat,lon=row['point']
    if not regprep.Contains(p):
     # Boundary touch has no unique strict interior; no unsafe data row.
     withheld.append({'id':ident,'point':row['point'],'originalName':native,'reason':'region boundary touch'});continue
    dm=hits(dprep,p);di=dm[0] if len(dm)==1 else None
    district=ds[c][di][0] if di is not None else None
    rr=[]
    if f.get('rings'):
     try:
      z=feature_geom(f)
      if z and z.IsValid() and z.GetArea()>0 and regprep.Contains(z) and (di is None or dprep[di][1].Contains(z)):
       rr,gg=serialize(z)
       if not regprep.Contains(gg) or (di is not None and not dprep[di][1].Contains(gg)):rr=[]
     except (ValueError,RuntimeError):rr=[]
     if not rr:count['pointOnlyGeometryExceptions']+=1
    insert(nm,f['place_type'],None,district,p,rr,ident,native,method)
    count['settlements']+=1;count['districtUnknown']+=di is None
   db.commit()
   need(db.execute('PRAGMA integrity_check').fetchone()==('ok',),'integrity '+c)
   need(db.execute('PRAGMA foreign_key_check').fetchall()==[],'FK '+c)
   need(db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',),'rtree '+c)
   need(db.execute('SELECT count(*) FROM place_geometry_rtree').fetchone()[0]==gid,'rtree count')
   # Independent post-write audit of the serialized region and district rings.
   stored=union([ring_poly([tuple(map(float,x.split(','))) for x in s.split(';')]) for s, in db.execute("SELECT g.geometry FROM place_geometry g JOIN place p ON g.place_id=p.id WHERE p.admin_level='4'")])
   need(stored.SymDifference(actual).GetArea()<1e-12,'stored extent drift')
   need(stored.Intersection(mask).GetArea()==0,'stored India overlap')
  gzip_path=a.output/(c+'.db.gz')
  with path.open('rb') as src,gzip_path.open('wb') as dst,gzip.GzipFile(filename='',mode='wb',fileobj=dst,mtime=0,compresslevel=9) as z:shutil.copyfileobj(src,z)
  summary[c]=dict(count,withheld=withheld,rows=pid,geometryRows=gid,districts=len(district_geoms),archiveSha256=sha(gzip_path.read_bytes()),bytes=gzip_path.stat().st_size)
  manifest.append({'id':c,'name':name,'version':1,'archive':gzip_path.name,'sha256':summary[c]['archiveSha256'],'compressedBytes':gzip_path.stat().st_size,'uncompressedBytes':path.stat().st_size})
  path.unlink();print('PASS',c,{k:v for k,v in summary[c].items() if k!='withheld'},'withheld',len(withheld),flush=True)
 write(a.output/'review-manifest-MM.json',{'status':'NON-INSTALLABLE REVIEW ONLY','schemaVersion':1,'countryCode':'MM','packType':'state-region','packs':manifest})
 write(a.output/'review-report-MM.json',{'status':'NON-INSTALLABLE REVIEW ONLY; never publish','sourceSha256':SOURCE,'inputs':{k:sha(getattr(a,k).read_bytes()) for k in ('source','regions','districts','assignments','names','reference')},'packs':summary})
 print('PASS',sum(r['settlements'] for r in summary.values()),'settlements',sum(len(r['withheld']) for r in summary.values()),'withheld',flush=True)
if __name__=='__main__':main()

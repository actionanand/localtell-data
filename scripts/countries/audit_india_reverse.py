#!/usr/bin/env python3
"""Reverse audit against reviewed foreign region polygons, not a sovereignty decision.
Use exact manifests/archives. Exit nonzero for positive-area or point conflicts."""
import argparse,gzip,hashlib,json,sqlite3,tempfile
from pathlib import Path
from contextlib import closing
from shapely.geometry import Point
from shapely import union_all
from shapely.strtree import STRtree
from check_india_priority_overlap import decode_ring,coordinates
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def open_db(entry,archive,tmp):
 if sha(archive)!=entry['sha256']:raise ValueError('Checksum '+archive.name)
 path=tmp/'x.db';path.write_bytes(gzip.decompress(archive.read_bytes()))
 if path.stat().st_size!=entry['uncompressedBytes']:raise ValueError('Size '+archive.name)
 return sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
def audit(packs,manifest,india,only,report):
 polys=[];labels=[]
 for country in ('BD','BT','NP','PK'):
  folder=packs/country;m=json.loads((folder/f'manifest-{country}.json').read_text())
  for entry in m['packs']:
   with tempfile.TemporaryDirectory() as t,closing(open_db(entry,folder/(entry['id']+'.db.gz'),Path(t))) as db:
    rows=db.execute("SELECT g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id WHERE p.place_type='administrative_boundary' AND p.admin_level='4'").fetchall()
    if not rows:raise ValueError('Missing region '+entry['id'])
    for (s,) in rows:polys.append(decode_ring(s));labels.append(entry['id'])
 tree=STRtree(polys);results=[]
 for e in json.loads(manifest.read_text())['packs']:
  pid=e['id']
  if only and pid not in only:continue
  r={'packId':pid,'sha256':e['sha256'],'pointsChecked':0,'ringsChecked':0,'pointConflicts':[],'ringConflicts':[]}
  with tempfile.TemporaryDirectory() as t,closing(open_db(e,india/(pid+'.db.gz'),Path(t))) as db:
   if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise ValueError('Integrity '+pid)
   for i,n,lat,lon in db.execute('SELECT id,name,latitude,longitude FROM place'):
    if lat is None and lon is None:continue
    x,y=coordinates(lat,lon);r['pointsChecked']+=1
    hits=tree.query(Point(x,y),predicate='covered_by')
    if len(hits):r['pointConflicts'].append({'placeId':i,'name':n,'foreignPacks':sorted({labels[j] for j in hits})})
   for i,n,s in db.execute('SELECT g.id,p.name,g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id'):
    p=decode_ring(s);r['ringsChecked']+=1
    hits=[(j,p.intersection(polys[j])) for j in tree.query(p,predicate='intersects')]
    hits=[(j,g) for j,g in hits if g.area>0]
    if hits:r['ringConflicts'].append({'geometryId':i,'name':n,'foreignPacks':sorted({labels[j] for j,g in hits}),'areaSquareDegrees':union_all([g for j,g in hits]).area})
  results.append(r);print(pid,'points',r['pointsChecked'],'rings',r['ringsChecked'],'conflicts',len(r['pointConflicts']),len(r['ringConflicts']),flush=True)
 report.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
 return not any(r['pointConflicts'] or r['ringConflicts'] for r in results)
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('packs','manifest','india','report'):p.add_argument('--'+k,type=Path,required=True)
 p.add_argument('--only',nargs='+')
 a=p.parse_args();raise SystemExit(not audit(a.packs,a.manifest,a.india,a.only,a.report))

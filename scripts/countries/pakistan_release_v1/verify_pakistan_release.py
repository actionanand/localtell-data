#!/usr/bin/env python3
"""Verify a pinned release with standard-library Python; no publication."""
import gzip,hashlib,json,sqlite3,subprocess,sys,tempfile
from pathlib import Path
from test_locality_lookup import parse_ring,contains
root=Path(sys.argv[1]).resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
expected={'PK-BA':(1480,36),'PK-IS':(284,1),'PK-KP':(4930,37),'PK-PB':(15691,41),'PK-SD':(8113,30)}
witnesses=[
 ('Quetta',30.1957677,67.0172447,'PK-BA'),('Islamabad',33.6938118,73.0651511,'PK-IS'),
 ('Peshawar',34.0123846,71.5787458,'PK-KP'),('Lahore',31.5656822,74.3141829,'PK-PB'),
 ('Karachi',24.8546842,67.0207055,'PK-SD'),('Gujranwala',32.1525312,74.1933745,'PK-PB'),
 ('Gilgit',35.9208102,74.314044,None),('Skardu',35.2871326,75.6553123,None),
 ('Mirpur',33.1486351,73.7482102,None),('Muzaffarabad',34.3734751,73.4702407,None)]
manifest=json.loads((root/'manifest-PK.json').read_text())
prov=json.loads((root/'provenance-PK.json').read_text())
assert manifest['schemaVersion']==1 and manifest['countryCode']=='PK'
assert prov['settlements']==30498 and prov['districtCount']==145 and len(prov['withheldNames'])==13
assert {e['id'] for e in manifest['packs']}==set(expected) and len(manifest['packs'])==5
hits={n:[] for n,*_ in witnesses}
with tempfile.TemporaryDirectory() as tmp:
 for entry in manifest['packs']:
  c=entry['id']; asset=root/(c+'.db.gz')
  assert entry['version']==1 and entry['sha256']==sha(asset)==prov['packs'][c]['sha256']
  assert asset.stat().st_size==entry['compressedBytes']
  raw=gzip.decompress(asset.read_bytes()); assert len(raw)==entry['uncompressedBytes']
  assert hashlib.sha256(raw).hexdigest()==prov['packs'][c]['rawSha256']
  path=Path(tmp)/(c+'.db'); path.write_bytes(raw)
  with sqlite3.connect(path) as db:
   assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
   assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
   assert db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',)
   meta=dict(db.execute('SELECT key,value FROM pack_meta'))
   assert meta['schema_version']=='3' and meta['country_code']=='PK' and meta['pack_id']==c
   assert meta['pack_version']=='1'
   settlement=db.execute("SELECT count(*) FROM place WHERE place_type!='administrative_boundary'").fetchone()[0]
   districts=db.execute("SELECT count(*) FROM place WHERE admin_level='6'").fetchone()[0]
   assert (settlement,districts)==expected[c]
   assert db.execute("SELECT count(*) FROM place WHERE place_type!='administrative_boundary' AND (name IS NULL OR trim(name)='' OR district IS NULL OR latitude IS NULL OR longitude IS NULL)").fetchone()[0]==0
   assert db.execute("SELECT count(*) FROM place_geometry g LEFT JOIN place_geometry_rtree r ON r.id=g.id WHERE r.id IS NULL").fetchone()[0]==0
   assert db.execute("SELECT count(*) FROM place_geometry_rtree r LEFT JOIN place_geometry g ON r.id=g.id WHERE g.id IS NULL").fetchone()[0]==0
   for name,lat,lon,target in witnesses:
    rows=db.execute("""SELECT g.geometry FROM place_geometry_rtree r JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id WHERE p.admin_level='4' AND r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?""",(lat,lat,lon,lon))
    inside=any(contains(parse_ring(row[0]),lat,lon) for row in rows)
    if inside:hits[name].append(c)
    if c==target:
     result=subprocess.check_output([sys.executable,str(Path(__file__).with_name('test_locality_lookup.py')),str(path),'--lat',str(lat),'--lon',str(lon)],text=True)
     assert 'resolution_method: outside_pack' not in result and f'state_code: {c}' in result
     print(f"PASS lookup {name}: {result.splitlines()[0]}; {c}")
  print(f'PASS {c}: {settlement} settlements, {districts} districts, exact database bytes, schema-v3 and RTree')
 for name,lat,lon,target in witnesses:
  assert hits[name]==([target] if target else []),(name,hits[name])
  print(f'PASS coverage {name}: {target or "outside all Pakistan packs"}')
print('PASS all five archives, 30,498 settlements, 145 districts, 10 reference coordinates; no publication')

import json,gzip,zipfile,sys,hashlib,collections
from stage_myanmar_names import latin,normalize
from audit_geonames import dist
from pathlib import Path
zip_path, name_review, assignments, output=map(Path,sys.argv[1:])
accepted={r['id'] for r in json.loads(assignments.read_text())}
assert hashlib.sha256(zip_path.read_bytes()).hexdigest()=='dc14532062a85d7bd33bc36fb970c613dcb366fff9b63dd3f2cbd21898e4674e'
with zipfile.ZipFile(zip_path) as z:fs=json.loads(gzip.decompress(z.read('myanmar-geographic-review.json.gz')))['features']
doc=json.loads(name_review.read_text())
idx=collections.defaultdict(list)
def norm(s):return normalize(s).casefold()
for f in fs:
 if f['place_type']=='administrative_boundary' or not f.get('point') or f"{f['osm_type']}:{f['osm_id']}" not in accepted:continue
 tag=f['name_candidates']; native=tag.get('name',''); en=tag.get('name:en','')
 if native and not latin(native) and latin(en):
  idx[norm(native)].append((en,f['point'],f"{f['osm_type']}:{f['osm_id']}"))
matches=[]
for r in doc['decisions']:
 if r.get('method')=='geonames-exact-name-and-coordinate':continue
 rows=idx.get(norm(r['name']),[])
 near=[(en,dist(p,r['point']),i) for en,p,i in rows if dist(p,r['point'])<=500 and i!=r['id']]
 ns={norm(x[0]) for x in near}
 if len(ns)==1:
  en,d,i=min(near,key=lambda t:t[1]);matches.append(dict(id=r['id'],native=r['name'],romanized=en,method='osm-exact-native-nearby',sourceId=i,distanceMetres=round(d,2)));continue
 # Repeated exact name spelling with consistent explicit English name in Myanmar source.
 # No coordinate/identity claim: this is spelling evidence only, not a match to this feature.
 names={norm(x[0]) for x in rows}
 if len(names)==1 and len(rows)>=2:
  # Only use when distinct coordinates corroborate the spelling, not duplicate objects.
  if len({tuple(x[1]) for x in rows})>=2:
   matches.append(dict(id=r['id'],native=r['name'],romanized=rows[0][0],method='osm-exact-native-consensus-spelling',sourceIds=sorted(set(x[2] for x in rows))))
output.write_text(json.dumps(matches,ensure_ascii=False,indent=2)+'\n')
print(collections.Counter(x['method'] for x in matches))

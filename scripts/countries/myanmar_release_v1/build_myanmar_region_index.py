"""Build state/region routing overlay from the reviewed land polygons, never outside them."""
import gzip, io, json, math, struct, sys, hashlib
from pathlib import Path
from osgeo import ogr
ogr.UseExceptions()
source,out=map(Path,sys.argv[1:])
rows=json.loads(source.read_text())['features']
assert len(rows)==15
def parts(g):
    if g.GetGeometryName()=='POLYGON':
        yield g
    elif g.GetGeometryName() in ('MULTIPOLYGON','GEOMETRYCOLLECTION'):
        for p in g:yield from parts(p)
polys=[]; grid={}; vertices=0
for f in rows:
    c,n=f['properties']['packId'],f['properties']['name']
    original=ogr.CreateGeometryFromJson(json.dumps(f['geometry']))
    g=original.Buffer(-0.000002,4).SetPrecision(0.000001)
    assert g.IsValid() and g.Difference(original).GetArea()==0,(c,'extent escape')
    for p in parts(g):
        rings=[[(round(x*1e6),round(y*1e6)) for x,y,*_ in ring.GetPoints()] for ring in p]
        assert all(len(r)>=4 and r[0]==r[-1] for r in rings)
        o=rings[0];bb=(min(y for x,y in o),max(y for x,y in o),min(x for x,y in o),max(x for x,y in o))
        polys.append((c,n,bb,rings));vertices+=sum(map(len,rings))
assert len(polys)<=10000 and vertices<=2000000
polys.sort(key=lambda p:(p[0],p[2]))
b=io.BytesIO();b.write(b'LTG1')
def integer(v):b.write(struct.pack('>i',v))
def string(v):
    t=v.encode();b.write(struct.pack('>H',len(t)));b.write(t)
def delta(v):
    n=(v<<1)^(v>>31)
    while n>=128:b.write(bytes([(n&127)|128]));n>>=7
    b.write(bytes([n]))
integer(len(polys))
for i,(c,n,bb,rings) in enumerate(polys):
    b.write(b'\1');string(c);string(n);integer(20)
    for v in bb:integer(v)
    integer(len(rings))
    for r in rings:
        integer(len(r));x0=y0=0
        for x,y in r:delta(x-x0);delta(y-y0);x0,y0=x,y
    lo,hi,left,right=[v/1e6 for v in bb]
    for y in range(math.floor((lo+90)/2),math.floor((hi+90)/2)+1):
        for x in range(math.floor((left+180)/2),math.floor((right+180)/2)+1):grid.setdefault(y*180+x,[]).append(i)
integer(len(grid))
for k,ids in sorted(grid.items()):
    integer(k);integer(len(ids))
    for i in ids:integer(i)
raw=bytearray(gzip.compress(b.getvalue(),mtime=0,compresslevel=9));raw[9]=255
out.write_bytes(raw)
print(json.dumps({'polygons':len(polys),'vertices':vertices,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'sourceSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'uncertaintyMetres':20,'countryResolutionGate':'myanmar-review.ltgz','status':'candidate; Android validation required'},indent=2))

"""Generate a review-only LTG1 Myanmar land overlay from approved candidate geometry."""
import gzip, io, json, math, struct, sys, hashlib
from pathlib import Path
from osgeo import ogr
from review_myanmar_v2 import union, parts, need
def main():
 source, out = map(Path,sys.argv[1:]); ogr.UseExceptions()
 rows=json.loads(source.read_text())['features']
 national=union([ogr.CreateGeometryFromJson(json.dumps(f['geometry'])) for f in rows])
 # Inset before snapping, so encoded geometry cannot annex adjacent land.
 g=national.Buffer(-0.000002,4).SetPrecision(0.000001)
 need(g.IsValid() and g.GetArea()>0,'invalid overlay')
 need(g.Difference(national).GetArea()==0,'overlay escapes reviewed land')
 polys=[]; grid={}; vertices=0
 for p in parts(g):
  rings=[]
  for ring in p:
   coords=[(round(x*1e6),round(y*1e6)) for x,y,*_ in ring.GetPoints()]
   need(len(coords)>=4 and coords[0]==coords[-1],'invalid ring')
   rings.append(coords)
  o=rings[0]; bb=(min(y for x,y in o),max(y for x,y in o),min(x for x,y in o),max(x for x,y in o))
  polys.append((bb,rings));vertices+=sum(map(len,rings))
 need(len(polys)<=10000 and vertices<=2000000,'runtime count limit')
 polys.sort(key=lambda p:p[0])
 b=io.BytesIO();b.write(b'LTG1')
 def integer(v):b.write(struct.pack('>i',v))
 def string(v):
  t=v.encode();b.write(struct.pack('>H',len(t)));b.write(t)
 def delta(v):
  n=(v<<1)^(v>>31)
  while n>=128:b.write(bytes([(n&127)|128]));n>>=7
  b.write(bytes([n]))
 integer(len(polys))
 for i,(bb,rings) in enumerate(polys):
  b.write(b'\0');string('MM');string('Myanmar');integer(20)
  for v in bb:integer(v)
  integer(len(rings))
  for r in rings:
   integer(len(r));x0=y0=0
   for x,y in r:delta(x-x0);delta(y-y0);x0,y0=x,y
  lo,hi,left,right=[v/1e6 for v in bb]
  for y in range(math.floor((lo+90)/2),math.floor((hi+90)/2)+1):
   for x in range(math.floor((left+180)/2),math.floor((right+180)/2)+1):grid.setdefault(y*180+x,[]).append(i)
 integer(len(grid))
 for key,ids in sorted(grid.items()):
  integer(key);integer(len(ids))
  for i in ids:integer(i)
 raw=bytearray(gzip.compress(b.getvalue(),mtime=0,compresslevel=9));raw[9]=255
 out.write_bytes(raw)
 print(json.dumps({'polygons':len(polys),'vertices':vertices,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'uncertaintyMetres':20,'sourceSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'status':'review-only'},indent=2))
if __name__=='__main__': main()

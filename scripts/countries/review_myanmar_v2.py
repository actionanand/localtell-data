#!/usr/bin/env python3
"""Review-only Myanmar relation reconstruction and reverse India audit."""
import argparse, collections, gzip, hashlib, json, math, sqlite3, tempfile, zipfile
from pathlib import Path
from osgeo import ogr, osr
ogr.UseExceptions()
PINS={
 'v1':'dc14532062a85d7bd33bc36fb970c613dcb366fff9b63dd3f2cbd21898e4674e',
 'v2':'fdcbce0b56b3350e7d5fa69af29655160c7d2830bb8cb63eafc978a644295e40',
 'reference':'f9e7ebfc949ccd57a93942c6e093d71b21bc6510ccc74afe735ea5f02a597f27',
}
SOURCE='e71b9f96a89602f4cc0bed19560285aa2a633aeff935c8927b91e60868652cde'
MANIFEST='872115cace673b6fd2a37dd4aa4458de5097d8129bb0ea54ab85955f7ff82c39'
TARGETS={16742699,17020741,17020742}
CODES=('AR','MN','NL','MZ')
def need(x,msg):
 if not x:raise ValueError(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def pin(path,key):need(sha(path.read_bytes())==PINS[key],f'{key} checksum mismatch')
def parts(g):
 if g.GetGeometryName()=='POLYGON':return [g]
 if g.GetGeometryName() in ('MULTIPOLYGON','GEOMETRYCOLLECTION'):return [p for x in g for p in parts(x)]
 return []
def union(gs):
 g=ogr.Geometry(ogr.wkbMultiPolygon)
 for q in gs:
  for p in parts(q):g.AddGeometry(p)
 return g.UnaryUnion() if g.GetGeometryCount() else g
def polygon(coords):
 need(len(coords)>=4 and coords[0]==coords[-1],'unclosed ring')
 r=ogr.Geometry(ogr.wkbLinearRing)
 for lat,lon in coords:
  need(math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180,'invalid coordinate')
  r.AddPoint_2D(lon,lat)
 p=ogr.Geometry(ogr.wkbPolygon);p.AddGeometry(r)
 need(p.IsValid() and p.GetArea()>0,'invalid polygon')
 return p
def feature_geom(f):return union([polygon(r) for r in f['rings']]) if f.get('rings') else None
def point(lat,lon):
 need(math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180,'invalid point')
 p=ogr.Geometry(ogr.wkbPoint);p.AddPoint_2D(lon,lat);return p
def assemble(ids,ways):
 need(len(ids)==len(set(ids)),'duplicate role members')
 unused={wid:ways[str(wid)] for wid in ids}; out=[]
 while unused:
  wid=min(unused); ring=unused.pop(wid)[:]
  need(len(ring)>=2,'short way')
  while ring[0][0]!=ring[-1][0]:
   end=ring[-1][0]
   matches=[(i,n) for i,n in unused.items() if n[0][0]==end or n[-1][0]==end]
   need(len(matches)==1,'open or branched role chain')
   i,n=matches[0];del unused[i]
   if n[0][0]!=end:n=list(reversed(n))
   need(ring[-1]==n[0],'inconsistent shared node')
   ring.extend(n[1:])
  need(ring[0]==ring[-1],'inconsistent closing node')
  out.append(polygon([tuple(n[1:]) for n in ring]))
 return out
def reconstruct(r,ways):
 outer=assemble([m['ref'] for m in r['members'] if m['type']=='w' and m['role']=='outer'],ways)
 inner=assemble([m['ref'] for m in r['members'] if m['type']=='w' and m['role']=='inner'],ways)
 need(outer and inner,'expected outer and inner rings')
 need(all(m['role'] in ('outer','inner') for m in r['members'] if m['type']=='w'),'unknown way role')
 output=ogr.Geometry(ogr.wkbMultiPolygon)
 owners=collections.defaultdict(list)
 for q in inner:
  hits=[i for i,p in enumerate(outer) if p.Contains(q)]
  need(len(hits)==1,'hole must belong to exactly one outer');owners[hits[0]].append(q)
 for i,p in enumerate(outer):
  p=p.Clone()
  for q in owners[i]:p.AddGeometry(q.GetGeometryRef(0))
  need(p.IsValid(),'invalid hole topology');output.AddGeometry(p)
 need(output.IsValid(),'invalid reconstructed multipolygon')
 need(abs(output.GetArea()-(sum(p.GetArea() for p in outer)-sum(p.GetArea() for p in inner)))<1e-10,'area mismatch')
 return output,len(outer),len(inner)
def equal_area():
 s=osr.SpatialReference();s.ImportFromEPSG(4326);s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
 d=osr.SpatialReference();d.ImportFromProj4('+proj=laea +lat_0=21 +lon_0=96 +datum=WGS84 +units=m +no_defs');d.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
 t=osr.CoordinateTransformation(s,d)
 def area(g):
  if g.IsEmpty():return 0.
  q=g.Clone();q.Transform(t);return q.GetArea()/1e6
 return area
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('v1','v2','reference','output'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args()
 for k in PINS:pin(getattr(a,k),k)
 need(not a.output.exists(),'output must be fresh')
 with zipfile.ZipFile(a.v1) as z:admin=json.loads(gzip.decompress(z.read('myanmar-administrative-review.json.gz')))
 need(admin['sourceSha256']==SOURCE,'v1 source mismatch')
 regions={f['iso']:feature_geom(f) for f in admin['features'] if (f['iso'] or '').startswith('MM-') and f['admin_level']=='4'}
 need(len(regions)==15 and all(g and g.IsValid() for g in regions.values()),'region inventory')
 mm=union(regions.values());mask=ogr.CreateGeometryFromJson(json.dumps(json.load(gzip.open(a.reference,'rt'))['geometry']))
 need(mm.IsValid() and mask.IsValid(),'invalid source or mask')
 mm_outside=mm.Difference(mask); prep=mm.CreatePreparedGeometry(); outside=mm_outside.CreatePreparedGeometry();mp=mask.CreatePreparedGeometry()
 area=equal_area()
 report={'status':'review only; publication blocked','districts':[],'india':[]}
 shapes=[]
 with zipfile.ZipFile(a.v2) as z:
  data=json.loads(gzip.decompress(z.read('myanmar-inner-rings.json.gz')))
  need(data['sourceSha256']==SOURCE and set(map(int,data['relations']))==TARGETS,'source or target mismatch')
  need(set(data['ways'])=={str(m['ref']) for r in data['relations'].values() for m in r['members'] if m['type']=='w'},'way inventory')
  for rid,r in sorted(data['relations'].items()):
   g,n,h=reconstruct(r,data['ways'])
   name=r['tags']['name:en'];entry={'relationId':int(rid),'name':name,'outerRings':n,'innerRings':h,'areaKm2':area(g),'outsideShanKm2':area(g.Difference(regions['MM-17'])),'indiaOverlapKm2':area(g.Intersection(mask))}
   report['districts'].append(entry);shapes.append({'type':'Feature','properties':entry,'geometry':json.loads(g.ExportToJson())});print('DISTRICT',entry,flush=True)
  raw=z.read('india/manifest.json');need(sha(raw)==MANIFEST,'manifest drift')
  offers={x['id']:x for x in json.loads(raw)['packs']}
  for code in CODES:
   o=offers[code];b=z.read('india/'+code+'.db.gz');need(sha(b)==o['sha256'] and len(b)==o['compressedBytes'],'asset mismatch '+code)
   raw=gzip.decompress(b);need(len(raw)==o['uncompressedBytes'],'raw size mismatch')
   entry={'packId':code,'version':o['version'],'pointsChecked':0,'ringsChecked':0,'pointsInsideMyanmarSource':[],'ringsIntersectMyanmarSource':[]}
   with tempfile.TemporaryDirectory() as t:
    path=Path(t)/'pack.db';path.write_bytes(raw)
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
     for q in ('PRAGMA integrity_check',"SELECT rtreecheck('place_geometry_rtree')"):need(db.execute(q).fetchall()==[('ok',)],code+' integrity')
     need(not db.execute('PRAGMA foreign_key_check').fetchall(),code+' foreign key')
     meta=dict(db.execute('select key,value from pack_meta'));need(meta['pack_id']==code and meta['schema_version']=='3' and meta.get('country_code','IN')=='IN' and int(meta['pack_version'])==o['version'],'metadata mismatch')
     for pid,name,lat,lon in db.execute('select id,name,latitude,longitude from place'):
      if lat is None and lon is None:continue
      p=point(lat,lon);entry['pointsChecked']+=1
      if prep.Intersects(p):
       entry['pointsInsideMyanmarSource'].append({'placeId':pid,'name':name,'latitude':lat,'longitude':lon,'insideIndiaReference':bool(mp.Intersects(p))})
     overlaps=[];outside_overlaps=[]
     for gid,pid,s,name,level in db.execute('select g.id,g.place_id,g.geometry,p.name,p.admin_level from place_geometry g join place p on g.place_id=p.id'):
      g=polygon([tuple(map(float,x.split(','))) for x in s.split(';')]);entry['ringsChecked']+=1
      if not prep.Intersects(g):continue
      h=g.Intersection(mm)
      if h.GetArea()<=0:continue
      k=g.Intersection(mm_outside) if outside.Intersects(g) else ogr.Geometry(ogr.wkbMultiPolygon)
      w=h.PointOnSurface();entry['ringsIntersectMyanmarSource'].append({'geometryId':gid,'placeId':pid,'name':name,'adminLevel':level,'overlapKm2':area(h),'outsideIndiaReferenceKm2':area(k),'witness':[w.GetY(),w.GetX()]})
      overlaps.append(h)
      if k.GetArea()>0:outside_overlaps.append(k)
     entry['uniqueOverlapKm2']=area(union(overlaps));entry['uniqueOutsideIndiaReferenceKm2']=area(union(outside_overlaps))
   report['india'].append(entry);print('INDIA',code,'points',entry['pointsChecked'],len(entry['pointsInsideMyanmarSource']),'rings',entry['ringsChecked'],len(entry['ringsIntersectMyanmarSource']),'overlap',entry['uniqueOverlapKm2'],'outside ref',entry['uniqueOutsideIndiaReferenceKm2'],flush=True)
 a.output.mkdir()
 (a.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 (a.output/'districts.geojson').write_text(json.dumps({'type':'FeatureCollection','features':shapes},ensure_ascii=False,separators=(',',':'))+'\n')
if __name__=='__main__':main()

import argparse, importlib.util,sys,sqlite3,json
from collections import Counter
from pathlib import Path
from shapely.geometry import Point,Polygon
from shapely.ops import unary_union
parser=argparse.ArgumentParser(description='Verify stored MV-26 rings against pinned source; no publication.')
parser.add_argument('source',type=Path)
parser.add_argument('output_dir',type=Path)
args=parser.parse_args()
spec=importlib.util.spec_from_file_location('proof', Path(__file__).with_name('verify-maldives-inner-rings.py'))
proof=importlib.util.module_from_spec(spec);spec.loader.exec_module(proof)
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from test_locality_lookup import contains,parse_ring
atoll,capital,triangles,_=proof.inspect(args.source)
root=args.output_dir
with sqlite3.connect(root/'MV-26.db') as db:
    query="""SELECT g.geometry FROM place_geometry_rtree r JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id WHERE p.admin_level='4' AND p.place_type='administrative_boundary'"""
    rings=[parse_ring(row[0]) for row in db.execute(query)]
    polys=[Polygon([(lon,lat) for lat,lon in ring]) for ring in rings]
    assert unary_union(polys).equals(atoll)
    assert unary_union(polys).intersection(capital).area==0
    edges=Counter(tuple(sorted((a,b))) for t in triangles for a,b in zip(t.exterior.coords,list(t.exterior.coords)[1:]))
    samples=[]
    for (a,b),count in edges.items():
        if count!=2:continue
        for f in (.25,.5,.75):
            lon,lat=[x+(y-x)*f for x,y in zip(a,b)]
            if atoll.contains(Point(lon,lat)):samples.append((lat,lon))
    sql=query+' AND r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?'
    def hit(lat,lon):
        return any(contains(parse_ring(row[0]),lat,lon) for row in db.execute(sql,(lat,lat,lon,lon)))
    misses=[p for p in samples if not hit(*p)]
    city=[g.representative_point() for g in capital.geoms]
    assert not any(hit(p.y,p.x) for p in city)
    assert not misses,misses
report={'serializedSourceEquivalent':True,'storedRings':len(rings),'capitalOverlapArea':0,'interiorSeamSamples':len(samples),'misses':len(misses),'capitalInteriorSamples':len(city)}
print(json.dumps(report,indent=2))

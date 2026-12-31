#!/usr/bin/env python3
"""Independent LTW1 decoder, grid and cell-coverage verification."""
import argparse
import gzip
import hashlib
import json
import math
import struct
from pathlib import Path
from collections import defaultdict
import numpy as np
from osgeo import ogr
import shapely
from build_marine_pack import raster, mem_layer, add, check_labels, MAX_FEATURES, MAX_VERTICES
from build_water_mask import WIDTH, HEIGHT, SCALE, WEST, SOUTH

def decode(path, *, magic=b"LTW1"):
    if magic not in (b"LTW1", b"LTW2"):raise ValueError("Unsupported marine format")
    with gzip.open(path,"rb") as f:
        def read(n):
            b=f.read(n)
            if len(b)!=n:raise ValueError("Truncated LTW1")
            return b
        def integer():return struct.unpack(">i",read(4))[0]
        def count(maximum,minimum=0):
            n=integer()
            if not minimum<=n<=maximum:raise ValueError(f"Count {n} outside limit")
            return n
        def string():return read(struct.unpack(">H",read(2))[0]).decode("utf-8")
        def varint():
            num=0
            for s in range(0,35,7):
                b=read(1)[0];num|=(b&127)<<s
                if b<128:
                    if num>0xffffffff:raise ValueError("Delta overflow")
                    return (num>>1)^-(num&1)
            raise ValueError("Too-long delta")
        if read(4)!=magic:raise ValueError("Wrong format")
        features=[];verts=0;expected=defaultdict(list)
        for i in range(count(MAX_FEATURES)):
            if read(1)!=b"\x00":raise ValueError("Non-marine kind")
            code=string(); raw=string();labels=raw.split("\t") if raw else []
            assert code in {"SEA","OCEAN"}
            if labels:
                if magic==b"LTW1":check_labels(labels)
                else:
                    import re
                    assert len(labels)==2 and re.fullmatch(r"NE-[0-9]{1,12}",labels[0])
                    assert 0<len(labels[1])<=160 and labels[1]==labels[1].strip() and not any(ord(c)<32 or 127<=ord(c)<=159 for c in labels[1])
            error=count(10000);bounds=tuple(integer() for _ in range(4))
            rings=[]
            for _ in range(count(10000,1)):
                n=count(MAX_VERTICES,4);verts+=n;assert verts<=MAX_VERTICES
                x=y=0;ring=[]
                for _ in range(n):
                    x+=varint();y+=varint()
                    assert -180000000<=x<=180000000 and -85000000<=y<=85000000
                    ring.append((x,y))
                assert ring[0]==ring[-1]
                # Every axis-aligned segment lies on a cell boundary.
                for (x,y),(a,b) in zip(ring,ring[1:]):
                    assert (x==a and x%50000==0) or (y==b and y%50000==0)
                rings.append(ring)
            assert bounds==(min(y for x,y in rings[0]),max(y for x,y in rings[0]),min(x for x,y in rings[0]),max(x for x,y in rings[0]))
            poly=shapely.Polygon([(x/1e6,y/1e6) for x,y in rings[0]], [[(x/1e6,y/1e6) for x,y in r] for r in rings[1:]])
            assert poly.is_valid and not poly.is_empty
            features.append((code,labels,error,poly))
            for yy in range(max(0,(bounds[0]+90000000)//2000000),min(89,(bounds[1]+90000000)//2000000)+1):
                for xx in range(max(0,(bounds[2]+180000000)//2000000),min(179,(bounds[3]+180000000)//2000000)+1):
                    expected[yy*180+xx].append(i)
        grid={}
        for _ in range(count(16200)):
            key=count(16199); assert key not in grid
            grid[key]=[count(len(features)-1) for _ in range(count(MAX_FEATURES))]
        assert not f.read(1) and grid==dict(expected)
    return features,grid,verts

def compare_cells(features,expected,info):
    # Re-rasterize *decoded* geometry, not the generator's output polys.
    # Separate per-label checks also catch conflicting types/labels and overlaps.
    from osgeo import gdal
    reverse={(v[0],tuple(v[1] or [])):int(k) for k,v in info.items()}
    ds,layer=mem_layer()
    for code,labels,error,poly in features:
        ident=reverse[(code,tuple(labels))]
        add(layer,ogr.CreateGeometryFromWkb(shapely.to_wkb(poly)),ident)
    result=raster(layer,attribute=True,dtype=gdal.GDT_UInt16)
    assert np.array_equal(result,expected),"Decoded cell coverage or labels differ"
    return int(np.count_nonzero(result))

def lookup(features,grid,lat,lon,accuracy=10):
    if not math.isfinite(accuracy) or not 0<=accuracy<=250 or not -85<=lat<=85:return None
    if lon==180:lon=-180
    key=math.floor((lat+90)/2)*180+math.floor((lon+180)/2)
    point=shapely.Point(lon,lat)
    matches=set()
    for i in grid.get(key,[]):
        code,labels,error,polygon=features[i]
        if not polygon.contains(point):continue
        # Conservative reference check using local longitude scaling.
        # Actual Android tests must exercise its spherical distance method.
        from shapely.affinity import scale
        scaled=scale(polygon,xfact=math.cos(math.radians(lat)),yfact=1,origin=point)
        if scaled.boundary.distance(point)*110000 <= 52+error+2*accuracy:continue
        matches.add((code,tuple(labels)))
    if len(matches)>1:return ("SEA",())
    return next(iter(matches),None)

def main():
    if not __debug__:raise RuntimeError("Verification must not run with Python -O")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--water-mask",type=Path,required=True)
    p.add_argument("--witnesses",type=Path,required=True)
    a=p.parse_args();manifest=json.loads((a.candidate/"manifest-marine.json").read_text())
    path=a.candidate/manifest["asset"]
    assert manifest["reviewOnly"] and manifest["format"]=="LTW1" and manifest["id"]=="WORLD-MARINE"
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest["sha256"] and path.stat().st_size==manifest["compressedBytes"]
    features,grid,verts=decode(path)
    expected=np.load(a.candidate/"review-cells.npz",allow_pickle=False)["labels"]
    source=np.load(a.water_mask,allow_pickle=False)["mask"]
    assert expected.shape==(HEIGHT,WIDTH) and not np.any((expected>0)&~source)
    report=json.loads((a.candidate/"review-report.json").read_text())
    cells=compare_cells(features,expected,report["labelInfo"])
    assert len(features)==report["features"] and verts==report["vertices"] and cells==report["finalPositiveCells"]
    print(f"PASS serialized LTW1: {len(features)} polygons, {verts} vertices, {cells} exact reviewed cells",flush=True)
    results=[]
    for w in json.loads(a.witnesses.read_text()):
        r=lookup(features,grid,w["latitude"],w["longitude"],w.get("accuracy",10))
        actual=None if r is None else (r[1][0] if r[1] else r[0])
        print(f"{w['name']}: {actual}",flush=True)
        if w["expect"]=="land":assert r is None,f"False sea: {w['name']}"
        elif w["expect"]=="marine":assert r is not None,f"Missed marine witness: {w['name']}"
        elif w["expect"]!="observe":assert actual==w["expect"],f"Wrong marine name at {w['name']}: {actual}"
        results.append({**w,"actual":actual})
    (a.candidate/"witness-results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n")
    print(f"PASS {len(results)} reference witnesses (Python reference; Android validation still required)")
if __name__=="__main__":main()

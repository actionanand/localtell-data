#!/usr/bin/env python3
"""Conservative positive seawater cells from full-detail OSM split polygons."""
import argparse
from pathlib import Path
import math
import numpy as np
import shapely
from osgeo import ogr

# 0.05 degree cells align with the OSM 1-degree split. Never use a
# centre-only test: a cell must be entirely covered by one positive polygon.
SCALE = 20
WIDTH, HEIGHT = 360*SCALE, 170*SCALE
WEST, SOUTH = -180, -85

def fill_geometry(mask, geom):
    if geom.is_empty or not geom.is_valid:
        return 0
    minx, miny, maxx, maxy = geom.bounds
    # Round outwards; boundary cells still require exact covers.
    a=max(0, math.floor((minx-WEST)*SCALE)); b=min(WIDTH, math.ceil((maxx-WEST)*SCALE))
    c=max(0, math.floor((miny-SOUTH)*SCALE)); d=min(HEIGHT, math.ceil((maxy-SOUTH)*SCALE))
    if a>=b or c>=d:
        return 0
    shapely.prepare(geom)
    def fill(x0,y0,x1,y1):
        sub=mask[y0:y1,x0:x1]
        if sub.all():
            return
        area=shapely.box(WEST+x0/SCALE,SOUTH+y0/SCALE,WEST+x1/SCALE,SOUTH+y1/SCALE)
        if shapely.covers(geom,area):
            sub[:]=True
            return
        if not shapely.intersects(geom,area):
            return
        if (x1-x0)*(y1-y0)<=25:
            yy,xx=np.nonzero(~sub)
            xx=xx+x0; yy=yy+y0
            areas=shapely.box(WEST+xx/SCALE,SOUTH+yy/SCALE,WEST+(xx+1)/SCALE,SOUTH+(yy+1)/SCALE)
            ok=shapely.covers(geom,areas)
            mask[yy[ok],xx[ok]]=True
            return
        if x1-x0>=y1-y0:
            m=(x0+x1)//2; fill(x0,y0,m,y1); fill(m,y0,x1,y1)
        else:
            m=(y0+y1)//2; fill(x0,y0,x1,m); fill(x0,m,x1,y1)
    # Work on degree-aligned blocks so positive open water records need
    # very few GEOS predicates even though neighbouring records overlap.
    for y in range(c,d,SCALE):
        for x in range(a,b,SCALE):
            fill(x,y,min(b,x+SCALE),min(d,y+SCALE))
    return 1

def build_range(args):
    source,start,end=args
    dataset=ogr.Open(str(source),0)
    if dataset is None:
        raise ValueError(f"Cannot open {source}")
    layer=dataset.GetLayer(0)
    srs=layer.GetSpatialRef()
    if not srs or not srs.IsGeographic() or srs.GetAuthorityCode(None) != "4326":
        raise ValueError("Expected WGS84 / EPSG:4326")
    mask=np.zeros((HEIGHT,WIDTH),dtype=bool)
    valid=invalid=total=0
    layer.SetNextByIndex(start)
    for _ in range(start,end):
        feature=layer.GetNextFeature()
        if feature is None:raise ValueError("Premature end of source")
        total+=1
        raw=feature.GetGeometryRef()
        if raw is None:
            invalid+=1
            continue
        geom=shapely.from_wkb(bytes(raw.ExportToWkb()))
        if geom.is_empty or not geom.is_valid:
            invalid+=1
            continue
        valid+=1
        fill_geometry(mask,geom)
        if total%5000==0:
            print(f"Range {start}:{end}: processed {total} full-resolution polygons",flush=True)
    return np.packbits(mask,axis=None),{"sourceFeatures":total,"validFeatures":valid,"invalidFeaturesWithheld":invalid}

def build(source,workers=1):
    from concurrent.futures import ProcessPoolExecutor
    ds=ogr.Open(str(source),0)
    if ds is None:raise ValueError(f"Cannot open {source}")
    count=ds.GetLayer(0).GetFeatureCount()
    ds=None
    stride=max(1,math.ceil(count/(workers*3)))
    tasks=[(source,i,min(i+stride,count)) for i in range(0,count,stride)]
    packed=np.zeros((WIDTH*HEIGHT+7)//8,dtype=np.uint8)
    stats={"sourceFeatures":0,"validFeatures":0,"invalidFeaturesWithheld":0}
    if workers>1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            from concurrent.futures import as_completed
            for future in as_completed([pool.submit(build_range,t) for t in tasks]):
                part,counts=future.result(); packed|=part
                for k,v in counts.items():stats[k]+=v
                print(f"Processed {stats['sourceFeatures']} / {count} full-resolution features",flush=True)
    else:
        for t in tasks:
            part,counts=build_range(t);packed|=part
            for k,v in counts.items():stats[k]+=v
            print(f"Processed {stats['sourceFeatures']} / {count} full-resolution features",flush=True)
    mask=np.unpackbits(packed,count=WIDTH*HEIGHT).reshape((HEIGHT,WIDTH)).astype(bool)
    stats["positiveCells"]=int(mask.sum())
    return mask,stats

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--water-shp",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--workers",type=int,default=1)
    args=parser.parse_args()
    if not 1<=args.workers<=16:parser.error("workers must be 1..16")
    import json
    mask,stats=build(args.water_shp,args.workers)
    np.savez_compressed(args.output,mask=mask,stats=json.dumps(stats))
    print(stats,flush=True)

if __name__=="__main__":
    main()

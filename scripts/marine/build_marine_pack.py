#!/usr/bin/env python3
"""Review-only LTW1 worldwide marine pack; never changes a live catalog."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import math
import struct
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
import shapely
from osgeo import gdal, ogr, osr
from build_water_mask import SCALE, WIDTH, HEIGHT, WEST, SOUTH

ALLOWED = {"ocean", "sea", "gulf", "bay", "strait", "sound", "channel", "fjord", "inlet"}
# These labels describe inland water, river mouths or ambiguous estuaries.
# Withhold the whole mapped extent rather than recast it as generic sea.
WITHHELD = {"Caspian Sea", "Garabogaz Bay", "Saint Lawrence River", "Río de la Plata",
            "Gulf of Ob", "Yenisey Gulf", "Seno de Skyring", "Seno Otway",
            "Canal Perigoso", "Canal do Sul", "Canal do Norte",
            "Albemarle Sound", "Pamlico Sound", "Baía de Marajó", "Boca Grande"}
# Extra conservative boxes for inland waters that can appear in generalized
# coastal datasets. Not navigational geometry; false negatives are intentional.
INLAND_BOXES = [
    ("Chilika Lake", 85.05,19.38,85.70,19.95),
    ("Pulicat Lake", 80.0,13.32,80.33,13.75),
    ("Vembanad Lake", 76.20,9.45,76.53,10.1),
    ("Ganges inland river reach around Kolkata", 87.8,22.0,89.1,23.3),
    ("Kolleru Lake", 81.0,16.45,81.5,16.85),
]
ERROR_METRES = 500  # Conservative policy allowance, not measured source error.
TILE = 10 * SCALE
FORMAT = "LTW1"
MAX_FEATURES = 10_000
MAX_VERTICES = 2_000_000

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as file:
        for chunk in iter(lambda:file.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")

def srs():
    sr=osr.SpatialReference(); sr.ImportFromEPSG(4326)
    return sr

def mem_layer():
    ds=ogr.GetDriverByName("Memory").CreateDataSource("")
    layer=ds.CreateLayer("areas",srs(),ogr.wkbUnknown)
    layer.CreateField(ogr.FieldDefn("label",ogr.OFTInteger))
    return ds,layer

def add(layer,geom,label=1):
    f=ogr.Feature(layer.GetLayerDefn())
    f.SetGeometry(geom); f.SetField("label",label)
    if layer.CreateFeature(f)!=0:raise ValueError("Failed to add geometry")

def raster(layer,*,all_touched=False,attribute=False,dtype=gdal.GDT_Byte):
    ds=gdal.GetDriverByName("MEM").Create("",WIDTH,HEIGHT,1,dtype)
    ds.SetGeoTransform((WEST,1/SCALE,0,SOUTH,0,1/SCALE)); ds.SetProjection(srs().ExportToWkt())
    options=["ALL_TOUCHED=TRUE"] if all_touched else []
    if attribute:options.append("ATTRIBUTE=label")
    layer.ResetReading()
    if gdal.RasterizeLayer(ds,[1],layer,burn_values=[1],options=options)!=0:
        raise ValueError("Rasterization failed")
    return ds.ReadAsArray()

def source_layer(path):
    ds=ogr.Open(str(path),0)
    if ds is None:raise ValueError(f"Cannot read {path}")
    return ds,ds.GetLayer(0)

def check_labels(labels):
    if len(labels)!=3 or not all(isinstance(s,str) and 0<len(s)<=160 and s==s.strip() and not any(ord(c)<32 or 127<=ord(c)<=159 for c in s) for s in labels):
        raise ValueError(f"Invalid labels: {labels}")
    for value,start,end in [(labels[1],0x0B80,0x0BFF),(labels[2],0x0900,0x097F)]:
        if not any(start<=ord(c)<=end for c in value) or any(c.isalpha() and not start<=ord(c)<=end for c in value):
            raise ValueError(f"Mixed-script name: {value}")

def collect_areas(path,labels,evidence):
    ds,layer=source_layer(path)
    ex_ds,ex=mem_layer()
    inv=[]; areas=[]
    for f in layer:
        name=f.GetField("name") or ""; cls=f.GetField("featurecla"); eid=str(f.GetField("ne_id"))
        q=f.GetField("wikidataid") or ""; geom=f.GetGeometryRef().Clone()
        eligible=cls in ALLOWED and bool(name) and name not in WITHHELD
        row={"id":eid,"name":name,"sourceEnglish":f.GetField("name_en") or name,
             "class":cls,"wikidata":q,"eligible":eligible,
             "sourceLabelCandidates":{k:v["value"] for k,v in evidence.get(q,{}).get("labels",{}).items()}}
        if not eligible:
            row["status"]="excluded or unnamed"
            # Generic polygons are not evidence of water or names, but do not
            # exclude a possibly marine area. Reefs, lagoons and rivers do.
            if cls in {"river","lagoon","reef"} or name in WITHHELD:add(ex,geom)
        else:
            chosen=labels.get(eid)
            if chosen:check_labels(chosen)
            row["previewLabels"]=chosen
            row["status"]="draft three-language label" if chosen else "label review pending; generic water display"
            # Broad-to-specific order; names are generalized, not legal boundaries.
            areas.append((cls!="ocean", -geom.GetArea(), int(eid), geom, chosen))
        inv.append(row)
    assert set(labels)<= {r["id"] for r in inv if r["eligible"]}
    return areas, inv, ex_ds, ex

def polygons_from_raster(data,x,y):
    h,w=data.shape
    ds=gdal.GetDriverByName("MEM").Create("",w,h,1,gdal.GDT_UInt16)
    ds.SetGeoTransform((WEST+x/SCALE,1/SCALE,0,SOUTH+y/SCALE,0,1/SCALE))
    ds.SetProjection(srs().ExportToWkt()); band=ds.GetRasterBand(1); band.WriteArray(data)
    m=gdal.GetDriverByName("MEM").Create("",w,h,1,gdal.GDT_Byte); mb=m.GetRasterBand(1); mb.WriteArray((data>0).astype(np.uint8))
    out,layer=mem_layer()
    if gdal.Polygonize(band,mb,layer,0,[],callback=None)!=0:raise ValueError("Polygonization failed")
    for f in layer:
        geom=shapely.from_wkb(bytes(f.GetGeometryRef().ExportToWkb()))
        # Polygonize can self-touch at cell corners. MakeValid splits those
        # exact rings; never buffer/simplify or expand positive-water geometry.
        if not geom.is_valid:geom=shapely.make_valid(geom)
        pending=[geom]
        while pending:
            g=pending.pop()
            if g.geom_type=="Polygon":
                if not g.is_empty and g.area>0:yield f.GetField("label"),g
            elif hasattr(g,"geoms"):pending.extend(g.geoms)

def encode_polygons(raster_labels, label_info, path, *, magic=b"LTW1"):
    if magic not in (b"LTW1", b"LTW2"):raise ValueError("Unsupported marine format")
    features=[]; total_vertices=0; grid=defaultdict(list); types=Counter()
    def write_text(out,value):
        bs=value.encode("utf-8"); out.write(struct.pack(">H",len(bs)));out.write(bs)
    def write_delta(out,value):
        n=(value<<1)^(value>>31)
        while n>=128:out.write(bytes([(n&127)|128]));n>>=7
        out.write(bytes([n]))
    # One cell overlap at artificial tile edges so ordinary seams need not
    # force a false negative. The antimeridian remains a conservative gap.
    for y in range(0,HEIGHT,TILE):
        for x in range(0,WIDTH,TILE):
            a,b=max(x-1,0),max(y-1,0)
            c,d=min(x+TILE+1,WIDTH),min(y+TILE+1,HEIGHT)
            sub=raster_labels[b:d,a:c]
            if not sub.any():continue
            for ident,g in polygons_from_raster(sub,a,b):
                code,names=label_info[ident]
                # Grid coordinates have exact integer microdegree representation.
                # Segmentize long parallel edges so the Android spherical
                # distance calculation stays close to the serialized rectangle.
                g=shapely.segmentize(g,0.1)
                rings=[]
                for ring in [g.exterior,*g.interiors]:
                    coords=[(round(p[0]*1e6),round(p[1]*1e6)) for p in ring.coords]
                    clean=[p for i,p in enumerate(coords) if i==0 or p!=coords[i-1]]
                    if len(clean)<4 or clean[0]!=clean[-1]:raise ValueError("Invalid closed ring")
                    rings.append(clean)
                mins=(min(p[1] for p in rings[0]),max(p[1] for p in rings[0]),
                      min(p[0] for p in rings[0]),max(p[0] for p in rings[0]))
                i=len(features); features.append((code,names,mins,rings))
                total_vertices+=sum(map(len,rings));types[(code,names[0] if names else "generic")]+=1
                for yy in range(max(0,(mins[0]+90_000_000)//2_000_000),min(89,(mins[1]+90_000_000)//2_000_000)+1):
                    for xx in range(max(0,(mins[2]+180_000_000)//2_000_000),min(179,(mins[3]+180_000_000)//2_000_000)+1):
                        grid[yy*180+xx].append(i)
    if len(features)>MAX_FEATURES or total_vertices>MAX_VERTICES:
        raise ValueError(f"Android limits exceeded: {len(features)} features; {total_vertices} vertices")
    with path.open("wb") as raw, gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0,compresslevel=9) as out:
        out.write(magic+struct.pack(">i",len(features)))
        for code,names,bounds,rings in features:
            out.write(b"\x00");write_text(out,code);write_text(out,"\t".join(names or []))
            out.write(struct.pack(">i4ii",ERROR_METRES,*bounds,len(rings)))
            for ring in rings:
                out.write(struct.pack(">i",len(ring))); prev=(0,0)
                for p in ring:
                    write_delta(out,p[0]-prev[0]);write_delta(out,p[1]-prev[1]);prev=p
        out.write(struct.pack(">i",len(grid)))
        for key,ids in sorted(grid.items()):out.write(struct.pack(">ii",key,len(ids))+struct.pack(">"+"i"*len(ids),*ids))
    return {"features":len(features),"vertices":total_vertices,"gridCells":len(grid),"featureLabels":{f"{c}:{n}":v for (c,n),v in sorted(types.items())}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--water-mask",type=Path,required=True)
    p.add_argument("--marine-names",type=Path,required=True)
    p.add_argument("--ocean",type=Path,required=True)
    p.add_argument("--minor-islands",type=Path,required=True)
    p.add_argument("--reefs",type=Path,required=True)
    p.add_argument("--labels",type=Path,required=True)
    p.add_argument("--wikidata",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(); args.output.mkdir(parents=True,exist_ok=True)
    z=np.load(args.water_mask,allow_pickle=False); mask=z["mask"]; stats=json.loads(str(z["stats"]))
    assert mask.shape==(HEIGHT,WIDTH) and mask.dtype==bool
    labels=json.loads(args.labels.read_text())["labels"]
    ev=json.loads(args.wikidata.read_text())
    areas,inventory,ex_ds,ex=collect_areas(args.marine_names,labels,ev)
    print(f"Name inventory: {len(inventory)} rows, {len(areas)} eligible, {len(labels)} draft labels",flush=True)
    ocean_ds,ocean=source_layer(args.ocean)
    mask &= raster(ocean).astype(bool)
    for source in [args.minor_islands,args.reefs]:
        ds,layer=source_layer(source); mask &= ~raster(layer,all_touched=True).astype(bool)
    for name,a,b,c,d in INLAND_BOXES:
        add(ex,ogr.CreateGeometryFromWkt(f"POLYGON(({a} {b},{c} {b},{c} {d},{a} {d},{a} {b}))"))
    mask &= ~raster(ex,all_touched=True).astype(bool)
    print(f"After secondary ocean/island/reef/inland checks: {int(mask.sum())} positive cells",flush=True)
    ds,layer=mem_layer()
    label_info={1:("SEA",None),2:("OCEAN",None)}
    for is_sea,negarea,eid,geom,chosen in sorted(areas,key=lambda a:a[:3]):
        ident=len(label_info)+1 if chosen else (1 if is_sea else 2)
        if chosen:label_info[ident]=("SEA" if is_sea else "OCEAN",chosen)
        add(layer,geom,ident)
    named=raster(layer,attribute=True,dtype=gdal.GDT_UInt16)
    named[(named==0)&mask]=1
    named[~mask]=0
    np.savez_compressed(args.output/"review-cells.npz",labels=named)
    path=args.output/"world-marine-v1.ltwz"
    report=encode_polygons(named,label_info,path)
    report.update(stats); report.update({"gridResolutionDegrees":1/SCALE,
      "finalPositiveCells":int(mask.sum()),"sourceNameRows":len(inventory),
      "eligibleNames":len(areas),"draftLabels":len(labels),"reviewOnly":True,
      "coastAllowanceMetres":ERROR_METRES,
      "waterSource":"OpenStreetMap coastline water polygons, full-detail WGS84, ODbL 1.0",
      "nameSource":"Natural Earth geography marine polygons 1:10m; labels broadly generalized",
      "labelInfo":{str(k):v for k,v in label_info.items()}})
    dump(args.output/"name-inventory.json",inventory);dump(args.output/"review-report.json",report)
    dump(args.output/"manifest-marine.json",{"schemaVersion":1,"id":"WORLD-MARINE","version":1,
         "format":FORMAT,"languages":["en","ta","sa"],"asset":path.name,"sha256":sha256(path),
         "compressedBytes":path.stat().st_size,"reviewOnly":True,
         "attribution":"© OpenStreetMap contributors (ODbL 1.0); Natural Earth (public domain); Wikidata (CC0) name evidence"})
    print(json.dumps(report,ensure_ascii=False)[:1500],flush=True)
if __name__=="__main__":main()

#!/usr/bin/env python3
"""Extract scoped LK native-script evidence from pinned Survey/OCHA and OSM sources.

OSM coordinates and canonical label are used only to identify a unique place
node (never to replace base geometry). Requires openpyxl for source extraction,
not for staging/verification. OSM PBF reader supports the standard raw/zlib
blobs, normal nodes and DenseNodes; no ways/relations are inferred.
"""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import struct
import tempfile
import unicodedata as ud
import zlib

SOURCE_COD = "https://data.humdata.org/dataset/0bedcaf3-88cd-4591-b9d5-5d3220e26abf/resource/2a50d0af-7f0c-48d4-a998-d030939a5d33/download/lka_admin_boundaries.xlsx"
SOURCE_OSM = "https://download.geofabrik.de/asia/sri-lanka/sri-lanka-261229.osm.pbf"
COD_SHA = "ceadc08ca75b63ed4d7434bcadbbf0281e6172106e89dd98a3189665abd3250a"
OSM_SHA = "76a7e6ab4b98d6d1ef0195156a8e1abfa654f215d08c0c38401841505d2a5098"


def sha(path):
    with path.open("rb") as f:
        d=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b""):d.update(chunk)
        return d.hexdigest()


def key(s):
    return " ".join(ud.normalize("NFC",s or "").casefold().split())


def varint(b,p):
    v=0;shift=0
    while True:
        n=b[p];p+=1;v|=(n&127)<<shift
        if n<128:return v,p
        shift+=7
        if shift>70:raise ValueError("Invalid protobuf varint")


def fields(b):
    p=0
    while p<len(b):
        tag,p=varint(b,p);num=tag>>3;wire=tag&7
        if wire==0:
            val,p=varint(b,p)
        elif wire==2:
            n,p=varint(b,p);val=b[p:p+n];p+=n
        elif wire in (1,5):
            n=8 if wire==1 else 4;val=b[p:p+n];p+=n
        else:raise ValueError("Unsupported protobuf wire type")
        yield num,val


def packed(b):
    p=0
    while p<len(b):
        v,p=varint(b,p);yield v


def zig(v):
    return (v>>1)^-(v&1)


def int64(v):
    return v-(1<<64) if v>=1<<63 else v


def nodes(path):
    with path.open("rb") as f:
        while (length:=f.read(4)):
            size=struct.unpack(">I",length)[0]
            header=dict(fields(f.read(size)))
            blob=dict(fields(f.read(header[3])))
            if header[1]!=b"OSMData":continue
            raw=blob.get(1)
            if raw is None:
                if 3 not in blob:raise ValueError("Unsupported PBF compression")
                raw=zlib.decompress(blob[3])
            block=list(fields(raw));st=next(v for n,v in block if n==1)
            strings=[v.decode("utf-8") for n,v in fields(st) if n==1]
            if not ({"name:ta","name:si","name:en"}&set(strings)) or "place" not in strings:continue
            options={n:v for n,v in block if n in (17,19,20)}
            g=options.get(17,100);lat0=int64(options.get(19,0));lon0=int64(options.get(20,0))
            def item(i,lat,lon,tags):
                if tags.get("place") and (tags.get("name:ta") or tags.get("name:si") or tags.get("name:en") and any("\u0b80"<=c<="\u0dff" for c in tags.get("name",""))):
                    return {"id":i,"lat":(lat0+g*lat)*1e-9,"lon":(lon0+g*lon)*1e-9,
                            "tags":{k:v for k,v in tags.items() if k in {"name","name:en","name:ta","name:si","place"}}}
            for n,group in block:
                if n!=2:continue
                for typ,data in fields(group):
                    if typ==1:
                        x=dict(fields(data))
                        tags={strings[k]:strings[v] for k,v in zip(packed(x.get(2,b"")),packed(x.get(3,b"")))}
                        result=item(zig(x[1]),zig(x[8]),zig(x[9]),tags)
                        if result:yield result
                    elif typ==2:
                        x=dict(fields(data))
                        ids=packed(x[1]);lats=packed(x[8]);lons=packed(x[9]);kv=iter(packed(x.get(10,b"")))
                        i=lat=lon=0
                        for di,dlat,dlon in zip(ids,lats,lons):
                            i+=zig(di);lat+=zig(dlat);lon+=zig(dlon);tags={}
                            for k in kv:
                                if k==0:break
                                tags[strings[k]]=strings[next(kv)]
                            result=item(i,lat,lon,tags)
                            if result:yield result


def pure_native(value,script):
    if not isinstance(value,str):return None
    value=ud.normalize("NFC"," ".join(value.split())).replace("\u200d","").replace("\u200c","")
    if not value or not any(ud.name(c,"").startswith(script+" LETTER") for c in value):return None
    if any(not(ud.name(c,"").startswith(script) and ud.category(c)[0] in "LMN" or
               c in " .,-/()'’–—+!?&:;[]" or c.isascii() and c.isdecimal()) for c in value):return None
    return value


def base_rows(directory):
    m=json.loads((directory/"manifest.json").read_text())
    for e in m["packs"]:
        path=directory/(e["id"]+".db.gz")
        if sha(path)!=e["sha256"]:raise ValueError("Base hash differs")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"base.db";p.write_bytes(gzip.decompress(path.read_bytes()))
            with sqlite3.connect(p) as c:
                c.row_factory=sqlite3.Row
                for r in c.execute("SELECT * FROM place ORDER BY id"):
                    yield e["id"],dict(r)


def source_admin(workbook):
    import openpyxl
    book=openpyxl.load_workbook(workbook,read_only=True,data_only=True)
    provinces={};districts={};hints=defaultdict(list)
    for level in (1,2,3,4):
        rows=book[f"lka_admin{level}"].values
        header=next(rows)
        for values in rows:
            r=dict(zip(header,values));prefix=f"adm{level}_"
            src=r.get(prefix+"srcid");name=r.get(prefix+"name")
            if not src or not name:continue
            code="LK-"+r["adm1_srcid"][2:]
            ta=pure_native(r.get(prefix+"name2"),"TAMIL")
            si=pure_native(r.get(prefix+"name1"),"SINHALA")
            item={"sourceId":src,"sourceLevel":level,"canonical":name,"tamil":ta,"sinhala":si}
            if level==1:
                if not ta or not ta.endswith(" மாகாணம்"):raise ValueError(item)
                provinces[code]=item
            elif level==2:
                # The source field is sometimes truncated *in its district
                # suffix*, not in the proper name. Preserve proper name and
                # restore only the unambiguous administrative descriptor.
                if not ta:raise ValueError(item)
                root,sep,suffix=ta.rpartition(" ")
                if not sep or not "மாவட்டம்".startswith(suffix) or len(suffix)<3:raise ValueError(item)
                item["tamilSource"]=ta
                item["tamil"]=root+" மாவட்டம்"
                districts[code+"|"+name+" District"]=item
            elif ta or si:
                # Exact owner + text match is a spelling hint, not proof a
                # GN or DS area is identical to a settlement.
                if r.get("adm2_name"):
                    hints[(code,r["adm2_name"]+" District",key(name))].append(item)
    book.close()
    return provinces,districts,hints


def prepare(workbook,pbf,base,output):
    if sha(workbook)!=COD_SHA or sha(pbf)!=OSM_SHA:raise ValueError("Source file drift")
    provinces,districts,hints=source_admin(workbook)
    rows=list(base_rows(base));wanted=defaultdict(list)
    for code,row in rows:
        if row["place_type"]!="administrative_boundary":
            wanted[key(row["name"])].append((code,row))
    matches=defaultdict(dict)
    # 30 metres, no fuzzy spelling or administrative-area node matches.
    for node in nodes(pbf):
        t=node["tags"]
        if t.get("place") not in {"city","town","village","hamlet","locality","suburb","neighbourhood"}:continue
        for label in {key(t.get("name")),key(t.get("name:en"))}-{""}:
            for code,row in wanted.get(label,[]):
                if t["place"]!=row["place_type"]:continue
                dx=(node["lon"]-row["longitude"])*math.cos(math.radians(row["latitude"]))
                dy=node["lat"]-row["latitude"]
                distance=111195*math.hypot(dx,dy)
                if distance<=30:
                    matches[(code,row["id"])][node["id"]]=(node,distance)
    places={}
    for code,row in rows:
        if row["place_type"]=="administrative_boundary":continue
        info={}
        hint=hints.get((code,row["district"],key(row["name"])),[])
        # Prefer a unique DS Tamil reading to GN Sinhala hints; avoid
        # automatically resolving conflicting namesake subdivisions.
        for level in (3,4):
            eligible=[h for h in hint if h["sourceLevel"]==level]
            if len(eligible)==1:
                info["hint"]=eligible[0];break
        exact=matches.get((code,row["id"]),{})
        if len(exact)==1:
            node,dist=next(iter(exact.values()));t=node["tags"]
            ta=pure_native(t.get("name:ta"),"TAMIL")
            si=pure_native(t.get("name:si"),"SINHALA")
            if not ta and not t.get("name:ta"):ta=pure_native(t.get("name"),"TAMIL")
            if not si and not t.get("name:si"):si=pure_native(t.get("name"),"SINHALA")
            if ta or si:
                info["osm"]={"nodeId":node["id"],"latitude":node["lat"],"longitude":node["lon"],
                             "distanceMetres":round(dist,3),"placeType":t["place"],
                             "sourceName":t.get("name"),"sourceEnglish":t.get("name:en"),"tamil":ta,"sinhala":si}
        if info:
            info["base"]={k:row[k] for k in ("name","state","district","state_code","place_type","latitude","longitude")}
            places[f"{code}|{row['id']}"]=info
    evidence={"schemaVersion":1,"baseManifestSha256":sha(base/"manifest.json"),
              "sources":{"cod":{"url":SOURCE_COD,"sha256":COD_SHA,"attribution":"Survey Department of Sri Lanka / OCHA, COD-AB (valid 2022-08-16), CC BY-IGO 3.0"},
                         "osm":{"url":SOURCE_OSM,"sha256":OSM_SHA,"attribution":"© OpenStreetMap contributors, ODbL; Sri Lanka extract from Geofabrik"}},
              "provinces":provinces,"districts":districts,"places":places}
    data=(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n").encode("utf-8")
    if output.suffix==".gz":
        with output.open("wb") as raw,gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0,compresslevel=9) as gz:gz.write(data)
    else:output.write_bytes(data)
    print("Provinces",len(provinces),"districts",len(districts),"place hints",sum("hint" in v for v in places.values()),
          "OSM matched",sum("osm" in v for v in places.values()),
          "Tamil OSM",sum(bool(v.get("osm",{}).get("tamil")) for v in places.values()),
          "Sinhala OSM",sum(bool(v.get("osm",{}).get("sinhala")) for v in places.values()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for opt in ("workbook","pbf","base","output"):p.add_argument("--"+opt,type=Path,required=True)
    a=p.parse_args();prepare(a.workbook,a.pbf,a.base,a.output)

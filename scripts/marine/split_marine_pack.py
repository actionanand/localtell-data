#!/usr/bin/env python3
"""Repartition the pinned V1 positive water cells into LTW2 and independent names."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from collections import Counter
import numpy as np
from osgeo import gdal
from build_marine_pack import collect_areas, mem_layer, add, raster, encode_polygons, dump, sha256
from verify_marine_pack import decode, compare_cells, lookup
from build_water_mask import WIDTH, HEIGHT

PACK_ID="WORLD-MARINE"
VERSION=2
RELEASE=f"https://github.com/actionanand/localtell-data/releases/download/world-marine-v{VERSION}/"
OLD_SHA="3fac8a00f1c74e9e06c0b498b7346002cc358cf51db18177968a0f4a3a3683c4"
SOURCE_HASHES={".shp":"222bf1611ddb9d8afa0660843e37fbd8cd6a54fbf9110db5b99fd74198389af4",
               ".dbf":"7bc656599a3ca0410479dc620e3a4202c13961efcafb797ee52145ca1c21f8f4",
               ".shx":"69001b6557c01a1386049420cd59714cd57b4b3d586e3cb1e9f5e7adae92d568"}
LICENSE="© OpenStreetMap contributors (ODbL 1.0); Natural Earth (public domain); Wikidata (CC0) name evidence"

def valid_label(label,lang):
    if not isinstance(label,str) or not 0<len(label)<=160 or label.strip()!=label or any(ord(c)<32 or 127<=ord(c)<=159 for c in label):
        return False
    lower,upper={"ta":(0x0B80,0x0BFF),"sa":(0x0900,0x097F)}[lang]
    return any(lower<=ord(c)<=upper for c in label) and not any(c.isalpha() and not lower<=ord(c)<=upper for c in label)

def name_rows(inventory,represented):
    """Source labels are candidates, not blanket linguistic approval."""
    out={"ta":{},"sa":{}}
    evidence=[]
    # Multi-feature Wikidata IDs require a scoped override; never copy an
    # unqualified label to several distinct named geographic areas.
    counts=Counter(r["wikidata"] for r in inventory if r["eligible"] and r["wikidata"])
    for row in inventory:
        key=f"NE-{row['id']}"
        if key not in represented:continue
        chosen=row["previewLabels"]
        record={"id":key,"english":represented[key],"sourceName":row["name"],"wikidata":row["wikidata"],"languages":{}}
        for lang,index in [("ta",1),("sa",2)]:
            if chosen:
                label=chosen[index]; status="priority linguistic draft (not independent attestation)"
            elif lang=="ta" and counts[row["wikidata"]]==1:
                label=row["sourceLabelCandidates"].get("ta");status="Wikidata source-backed candidate; manual review pending"
            else:label=None;status="withheld; no source-scoped approved candidate"
            if valid_label(label,lang):
                out[lang][key]=label
                record["languages"][lang]={"label":label,"status":status}
            else:
                record["languages"][lang]={"label":None,"status":"withheld; missing or invalid-script evidence"}
        evidence.append(record)
    return out,evidence

def offer(path,version):
    return {"version":version,"url":RELEASE+path.name,"sha256":sha256(path),"bytes":path.stat().st_size}

def main():
    if not __debug__:raise RuntimeError("Verification must not run with Python -O")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior",type=Path,required=True)
    p.add_argument("--marine-names",type=Path,required=True)
    p.add_argument("--labels",type=Path,required=True)
    p.add_argument("--wikidata",type=Path,required=True)
    p.add_argument("--witnesses",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise ValueError("Output must not exist")
    for suffix, digest in SOURCE_HASHES.items():
        assert sha256(a.marine_names.with_suffix(suffix))==digest, f"Unexpected marine source {suffix}"
    assert sha256(a.labels)=="dfe7aa9fd36a45160df65a19cb2ea42aa2793648745ad64d8034a93d932620be"
    assert sha256(a.wikidata)=="2971f3bbd72b715bf25229817eca9afeded3e72d9ff70037027f3f8ff0f278d6"
    assert sha256(a.witnesses)=="7633a52ce8d69bada34c9636ff045f334cfda71f548e486b6d78f07d06447fc8"
    a.output.mkdir(parents=True)
    old=a.prior/"world-marine-v1.ltwz"
    assert sha256(old)==OLD_SHA,"Unexpected earlier geometry"
    old_features,_,_=decode(old)
    prev_report=json.loads((a.prior/"review-report.json").read_text())
    old_cells=np.load(a.prior/"review-cells.npz",allow_pickle=False)["labels"]
    assert old_cells.shape==(HEIGHT,WIDTH)
    compare_cells(old_features,old_cells,prev_report["labelInfo"])
    mask=old_cells>0
    areas,inventory,exds,ex=collect_areas(a.marine_names,json.loads(a.labels.read_text())["labels"],json.loads(a.wikidata.read_text()))
    rows={int(r["id"]):r for r in inventory if r["eligible"]}
    ds,layer=mem_layer()
    info={1:("SEA",None),2:("OCEAN",None)}
    for is_sea,negarea,eid,geom,chosen in sorted(areas,key=lambda a:a[:3]):
        r=rows[eid]; en=chosen[0] if chosen else r["sourceEnglish"]
        assert en and len(en)<=160 and en.strip()==en
        ident=len(info)+1
        info[ident]=("SEA" if is_sea else "OCEAN",[f"NE-{eid}",en])
        add(layer,geom,ident)
    named=raster(layer,attribute=True,dtype=gdal.GDT_UInt16)
    named[(named==0)&mask]=1
    named[~mask]=0
    assert np.array_equal(named>0,mask)
    # Drop the name partition for bundled detection; same positive cells.
    detection=np.zeros_like(named)
    for i,entry in info.items():detection[named==i]=1 if entry[0]=="SEA" else 2
    assert np.array_equal(detection>0,mask)
    base_path=a.output/"world-marine-v2.ltwz"
    detection_path=a.output/"marine-water.ltwz"
    report_base=encode_polygons(named,info,base_path,magic=b"LTW2")
    report_detector=encode_polygons(detection,{1:("SEA",None),2:("OCEAN",None)},detection_path)
    feats,grid,verts=decode(base_path,magic=b"LTW2")
    det,dgrid,dverts=decode(detection_path)
    assert compare_cells(feats,named,info)==int(mask.sum())
    assert compare_cells(det,detection,{1:("SEA",None),2:("OCEAN",None)})==int(mask.sum())
    represented={labels[0]:labels[1] for _,labels,_,_ in feats if labels}
    names,evidence=name_rows(inventory,represented)
    base=offer(base_path,VERSION)
    manifest={"schemaVersion":2,"id":PACK_ID,"reviewOnly":True,"attribution":LICENSE,"base":base,"names":{}}
    for lang in ("ta","sa"):
        path=a.output/f"world-marine-{lang}-v1.json"
        dump(path,{"schemaVersion":1,"id":PACK_ID,"language":lang,"version":1,"baseSha256":base["sha256"],"names":names[lang]})
        manifest["names"][lang]={**offer(path,1),"baseSha256":base["sha256"]}
    dump(a.output/"manifest-marine.json",manifest)
    dump(a.output/"names-evidence.json",evidence)
    np.savez_compressed(a.output/"review-cells.npz",labels=named,detection=detection)
    dump(a.output/"index-labels.json",{str(k):v for k,v in info.items()})
    witnesses=[]
    for w in json.loads(a.witnesses.read_text()):
        r=lookup(feats,grid,w["latitude"],w["longitude"],w.get("accuracy",10))
        d=lookup(det,dgrid,w["latitude"],w["longitude"],w.get("accuracy",10))
        actual=None if r is None else r[1][1] if r[1] else r[0]
        # Previous named witnesses must remain correct. Some broad named areas
        # now have finer subdivisions; every witness is reported for review.
        if w["expect"]=="land":assert r is None and d is None,f"Unexpected marine {w['name']}"
        elif w["expect"]=="marine":assert r is not None and d is not None,f"Missing marine {w['name']}"
        elif w["expect"]!="observe":assert actual==w["expect"] and d is not None,f"Wrong name {w['name']}: {actual}"
        witnesses.append({**w,"actual":actual,"detected":d is not None,
            "tamil":names["ta"].get(r[1][0]) if r and r[1] else None,
            "sanskrit":names["sa"].get(r[1][0]) if r and r[1] else None})
    dump(a.output/"witness-results.json",witnesses)
    report={"reviewOnly":True,"priorBaseSha256":OLD_SHA,"positiveCells":int(mask.sum()),
            "sourceEligibleAreas":len(rows),"representedEnglishAreas":len(represented),
            "tamilCandidates":len(names["ta"]),"sanskritCandidates":len(names["sa"]),
            "detector":{"bytes":detection_path.stat().st_size,"sha256":sha256(detection_path),"vertices":dverts,"features":len(det)},
            "base":{"bytes":base_path.stat().st_size,"sha256":base["sha256"],"vertices":verts,"features":len(feats)},
            "names":manifest["names"],"witnessCount":len(witnesses),
            "languageStatus":"Draft evidence; native-language sign-off pending; no automatic fabricated labels"}
    dump(a.output/"review-report.json",report)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
if __name__=="__main__":main()

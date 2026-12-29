#!/usr/bin/env python3
"""Read-only source and impact review of four exceptional owners and two high-count overlap groups."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile

from apply_india_name_corrections import require
from review_india_residual_removal_safety import Pack, SOI
from review_india_admin_source_ways import classify_sources,query_for,fetch,ring_fingerprint
from review_india_cross_state_districts import reference_for,area_km2
from review_bihar_foreign_boundaries import feature_list
from stage_india_narbal_kerala_followup import MANIFEST,EVIDENCE,ROLE,REFERENCE,SPECIAL,overlap_groups
from stage_india_targeted_formatting import read,write
from state_tools import sha256

TOP={"RJ":{36453:"Rajsamand",36794:"Beawar"},"JK":{4687:"Narbal Tehsil",4801:"Beerwah Tehsil"}}


def inspect_owner(p,i,name,home,other=None):
    from shapely.geometry import Point,Polygon
    from shapely.prepared import prep
    r=p.rows[i]
    require(r["name"]==name and r["place_type"]=="administrative_boundary" and p.raw[i],"Unexpected owner identity")
    own=p.area({i});require(own.is_valid and own.area>0,"Unexpected owner geometry")
    pp=prep(own);bounds=own.bounds
    contained=[];assigned=[]
    field={"5":"district","6":"sub_district"}.get(r["admin_level"])
    missing=[]
    for s in p.settlements:
        y,x=s["latitude"],s["longitude"]
        if field and s[field]==name:assigned.append(s)
        if bounds[0]<=x<=bounds[2] and bounds[1]<=y<=bounds[3] and pp.covers(Point(x,y)):
            if i not in p.hits(y,x):continue
            contained.append(s)
            if field:
                hits=p.hits(y,x)
                alternatives=[p.rows[j]["name"] for j in hits&p.admin if j!=i and p.rows[j]["admin_level"]==r["admin_level"]]
                # Report exact stored-field coverage rather than assume any owner is correct.
                if s[field] not in alternatives:missing.append(s["id"])
    evidence=[]
    for gid,raw in p.raw[i].items():
        pts=p.rings[gid][1];poly=Polygon([(x,y) for y,x in pts])
        evidence.append({"geometryId":gid,"geometrySha256":ring_fingerprint(raw),"polygonValid":poly.is_valid,
            "bbox":[min(y for y,x in pts),min(x for y,x in pts),max(y for y,x in pts),max(x for y,x in pts)]})
    result={"status":"retained_for_source_review","name":name,"record":r,"geometryEvidence":evidence,
        "areaKm2":area_km2(own),"insideHomeSOIKm2":area_km2(own.intersection(home)),
        "outsideHomeSOIKm2":area_km2(own.difference(home)),
        "representativeInsideOwn":pp.covers(Point(r["longitude"],r["latitude"])),
        "containedSettlementCount":len(contained),"assignedSettlementCount":len(assigned),
        "containedSettlementIds":[s["id"] for s in contained],"assignedSettlementIds":[s["id"] for s in assigned],
        "withoutMatchingAlternativeStoredHierarchyIds":missing,
        "currentContainedMembershipCounts":[{"district":d,"subdistrict":t,"count":n} for (d,t),n in
            sorted(Counter((s["district"] or "",s["sub_district"] or "") for s in contained).items())]}
    if other is not None:result["insideNeighborSOIKm2"]=area_km2(own.intersection(other))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("scan-dir","evidence","role-review","reference-review","soi-states","output-dir"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(tuple(map(sha256,(a.scan_dir/"manifest.json",a.evidence,a.role_review,a.reference_review,a.soi_states)))==
        (MANIFEST,EVIDENCE,ROLE,REFERENCE,SOI),"Wrong pinned input")
    require(not a.output_dir.exists(),"Choose fresh output directory")
    evidence=read(a.evidence);role=read(a.role_review);ref=read(a.reference_review)
    groups=overlap_groups(evidence);require(len(groups)==62,"Current overlap groups differ")
    entries={e["id"]:e for e in read(a.scan_dir/"manifest.json")["packs"]}
    q={(x["packId"],x["record"]["id"]):x for x in ref["records"]}
    gscope={k:dict(v) for k,v in SPECIAL.items()}
    for k,items in TOP.items():gscope.setdefault(k,{}).update(items)
    features=feature_list(a.soi_states)
    refs={k:reference_for(features,entries[k]["name"]) for k in set(gscope)|{"KA"}}
    report={"sourceManifestSha256":MANIFEST,"evidenceSha256":EVIDENCE,"roleReviewSha256":ROLE,"referenceReviewSha256":REFERENCE,
        "groups":groups,"ownerReview":{},"overlapDetails":{},"historicBhimRows":role["historicBhimRows"],
        "sourceErrors":[],"reviewOnly":True,"databaseModified":False,"authorizedRemovals":0,"releasePublished":False,
        "note":"Source/impact comparison only. Current source tags and matching polygons are evidence, not automatic removal or clipping authority."}
    a.output_dir.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="priority-owner-") as td:
        for k,targets in sorted(gscope.items()):
            print(f"Reviewing {k}: {len(targets)} priority owners",flush=True)
            with ExitStack() as stack:
                pack=Pack(stack,Path(td),a.scan_dir,entries[k])
                items=[inspect_owner(pack,i,name,refs[k],refs["KA"] if k=="MH" else None) for i,name in sorted(targets.items())]
                if k in TOP:
                    ids=set(TOP[k]);group=next(g for g in groups if g["packId"]==k and {o["id"] for o in g["owners"]}==ids)
                    i,j=sorted(ids);inter=pack.area({i}).intersection(pack.area({j}))
                    records=[]
                    for sid in group["affectedRecordIds"]:
                        r=pack.rows[sid];require(ids<=pack.hits(r["latitude"],r["longitude"]),"Stale overlap")
                        old=q[k,sid]
                        require(all(r[f]==old["record"][f] for f in ("name","latitude","longitude","state_code")),"Prior identity changed")
                        records.append({"record":r,"priorLGDNameEvidence":old.get("lgdNameEvidence",[]),
                            "referenceSubdistricts":old.get("referenceSubdistricts",[])})
                    report["overlapDetails"][k]={"ownerIds":sorted(ids),"overlapKm2":area_km2(inter),
                        "affectedRecords":records,"note":"Reference layer and current roster may be from different administrative vintages."}
                try:
                    source=fetch(query_for(items))
                    path=a.output_dir/f"{k}-osm.json";write(path,source)
                    for t in items:
                        t["sourceEvidence"]=classify_sources(t["record"],pack.raw[t["record"]["id"]],source["elements"])
                        t["osmResponseSha256"]=sha256(path)
                    print(f"{k}: OSM source response recorded",flush=True)
                except Exception as exc:
                    # No absence inference when the external request fails.
                    report["sourceErrors"].append({"packId":k,"error":str(exc)})
                    print(f"{k}: source request failed; local impact evidence retained",flush=True)
                report["ownerReview"][k]=items
    write(a.output_dir/"india-priority-owner-followup.json",report)
    print(json.dumps({"ownerCounts":{k:len(v) for k,v in report["ownerReview"].items()},
        "overlapAreasKm2":{k:v["overlapKm2"] for k,v in report["overlapDetails"].items()},
        "sourceErrors":report["sourceErrors"]},indent=2))
if __name__=="__main__":main()

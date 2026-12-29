#!/usr/bin/env python3
"""Review five out-of-gate administrative representatives; no geometry or DB edits."""
import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import tempfile

from shapely.geometry import Point,shape
from shapely.ops import unary_union
from apply_india_name_corrections import require
from review_bihar_foreign_boundaries import feature_list,repaired
from review_india_cross_state_districts import reference_for,area_km2
from review_india_residual_removal_safety import Pack,SOI
from review_india_targeted_names_hierarchy import key
from stage_india_targeted_semantic import REFERENCE_QA
from stage_india_targeted_formatting import CANDIDATE,read,write
from state_tools import sha256

TARGETS={"DH":[38,39,46],"MH":[34550],"TR":[134]}
DH_MERGED={key(s) for s in ("Dadra and Nagar Haveli and Daman and Diu","Dadra & Nagar Haveli and Daman & Diu",
                            "Dadra Nagar Haveli and Daman Diu","Dadra and Nagar Haveli and Daman and Diu (UT)")}
DH_PARTS=[{key(s) for s in ("Dadra and Nagar Haveli","Dadra & Nagar Haveli","Dadra Nagar Haveli","Dadra and Nagar Haveli (UT)")},
          {key(s) for s in ("Daman and Diu","Daman & Diu","Daman Diu","Daman and Diu (UT)")}]
def values(f):return {key(v) for v in f.get("properties",{}).values() if isinstance(v,str)}
def dh_reference(features):
    merged=[f for f in features if values(f)&DH_MERGED]
    parts=[[f for f in features if values(f)&a] for a in DH_PARTS]
    if len(merged)==1 and not any(parts): found=merged
    elif not merged and all(len(v)==1 for v in parts):found=[p[0] for p in parts]
    else:
        near=[f.get("properties",{}) for f in features if any(any(w in v for w in ("dadra","haveli","daman","diu")) for v in values(f))]
        raise ValueError(f"Unresolved DH reference: {near}")
    geom=unary_union([repaired(shape(f["geometry"])) for f in found])
    require(not geom.is_empty,"Empty DH reference")
    return geom,[f.get("properties",{}) for f in found]

def review_point(p,i,ref,expected):
    r=p.rows[i];require(r==expected["record"] and r["place_type"]=="administrative_boundary","Source row mismatch")
    require(sorted(p.raw[i])==expected["ownedGeometryIds"],"Ring inventory differs")
    y,x=r["latitude"],r["longitude"];old=Point(x,y);require(not p.hits(y,x)&p.state_ids,"Previously flagged point changed")
    own=p.area({i});gate=p.area(p.state_ids);canonical=p.area(p.canonical)
    common=own.intersection(gate).intersection(ref)
    v={"record":r,"geometryIds":sorted(p.raw[i]),"oldInsideOwn":own.covers(old),"oldInsideSOI":ref.covers(old),
       "oldInsideActualGate":False,"ownKm2":area_km2(own),"ownInsideActualGateKm2":area_km2(own.intersection(gate)),
       "ownInsideSOIKm2":area_km2(own.intersection(ref)),"commonAreaKm2":area_km2(common),"candidateRepresentative":None}
    if not common.is_empty and common.area>0:
        # Point on the largest common polygon; never use the bounding box center.
        from shapely.geometry import Polygon,MultiPolygon,GeometryCollection
        def parts(g):
            if isinstance(g,Polygon):return [g]
            if isinstance(g,(MultiPolygon,GeometryCollection)):return [z for h in g.geoms for z in parts(h)]
            return []
        polys=parts(common)
        if polys:
            pt=max(polys,key=lambda g:g.area).representative_point();hits=p.hits(pt.y,pt.x)
            if i in hits and hits&p.canonical and ref.covers(pt) and canonical.covers(pt):
                v["candidateRepresentative"]={"latitude":pt.y,"longitude":pt.x,"containingAdminIds":sorted(hits&p.admin),
                  "insideOwnActualCanonicalAndSOI":True}
    return v

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("scan-dir","reference-review","soi-states","output"):p.add_argument("--"+a,type=Path,required=True)
    a=p.parse_args()
    require((sha256(a.scan_dir/"manifest.json"),sha256(a.reference_review),sha256(a.soi_states))==(CANDIDATE,REFERENCE_QA,SOI),"Wrong baseline or reference")
    require(not a.output.exists(),"Choose a fresh report path")
    data=read(a.reference_review);entries={e["id"]:e for e in read(a.scan_dir/"manifest.json")["packs"]}
    by={(q["packId"],q["record"]["id"]):q for q in data["records"]}
    features=feature_list(a.soi_states);details={};errors={};sources={}
    with tempfile.TemporaryDirectory(prefix="admin-rep-") as tmp:
        for k,ids in TARGETS.items():
            try:
                if k=="DH":ref,sources[k]=dh_reference(features)
                else:ref=reference_for(features,entries[k]["name"]);sources[k]=entries[k]["name"]
            except ValueError as exc:errors[k]=str(exc);continue
            with ExitStack() as stack:
                pack=Pack(stack,Path(tmp),a.scan_dir,entries[k])
                details[k]=[review_point(pack,i,ref,by[k,i]) for i in ids]
                print(k,[(z["record"]["id"],z["candidateRepresentative"] is not None) for z in details[k]],flush=True)
    role=Counter((q["packId"],q["record"]["place_type"],str(q["record"]["admin_level"])) for q in data["records"]
      if {"unexpected_admin_level","settlement_has_admin_level"}.intersection(q["flags"].get("hierarchyReview",[])))
    write(a.output,{"sourceManifestSha256":CANDIDATE,"referenceReviewSha256":REFERENCE_QA,"soiSha256":SOI,"referenceMatches":sources,
      "representativeExceptions":details,"referenceErrors":errors,"metadataRoles":[{"packId":k,"placeType":p,"level":l,"count":n}
      for (k,p,l),n in sorted(role.items())],"reviewOnly":True,"databaseModified":False,
      "note":"Administrative representative previews only; no geometry changes or authorized removals. Confirm source identity before updating points."})
    print("Read-only representative evidence:",a.output)

if __name__=="__main__":main()

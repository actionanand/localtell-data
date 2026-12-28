#!/usr/bin/env python3
"""Stage only the corroborated Puducherry-related TN/PY/KL/AP corrections.

Keep all unique settlements. Clip only connected host consensus components
with proven wrong-pack representatives. No reverse PY boundary clipping.
"""
import argparse
from contextlib import ExitStack, closing
import copy
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from shapely.geometry import Point, box, mapping, shape
from shapely.ops import unary_union

from apply_india_name_corrections import require, read_db, integrity
from check_india_name_lookup import lookup
from review_india_neighbor_pack_boundaries import Pack, PACKS, OLD, SOI, PRIORITY, read
from review_india_puducherry_neighbors import CURRENT, NEIGHBOR, CODES, REGIONS, DUPLICATES, Model, point_ids
from review_india_cross_state_districts import reference_for, area_km2
from review_bihar_foreign_boundaries import feature_list
from stage_india_local_border_corrections import (
    overlapping_retained_rings, encode_clip, parity_polygon, state_model, model_gate, raw_gate
)
from stage_wb_enclave_correction import parts, polygon, EPS
from stage_uttarakhand_final_names import rows, table, winning_id, expected_lookup, SCHEMA, SHADOWS
from state_tools import sha256, gzip_deterministic, gzip_matches

REPORT="00bfa8b777aa396d291d0b2cb5c9b865d040c72e44aa61268dfff8760229522c"
AP_DUP={31860:66,33563:92,33564:93,33565:94}
ADMIN={"TN":{21925,21926,21927,21928,22150,22157,22158,22395,22445},
       "PY":{112},"KL":{9170,9408,9425},"AP":{36628}}
REMOVE={k:ADMIN[k]|(set(DUPLICATES) if k=="TN" else set(AP_DUP) if k=="AP" else set()) for k in CODES}
EDITS={"TN":{22598:{"district":"Cuddalore"}},"PY":{},"KL":{},"AP":{}}
REGION_FOR={"TN":"Puducherry","KL":"Mahe","AP":"Yanam"}
ANCHORS={"TN":(set(DUPLICATES)-{17215})|{21925,21926,21927,22157,22158,22395,22445},
         "KL":{9408,9425},"AP":set(AP_DUP)|{36628}}
MASK_AREA={"TN":58.453562549,"KL":6.614066106,"AP":24.022717427}
COMPONENTS={"TN":5,"KL":1,"AP":1}
DELETED={"TN":{74,75,76,77,299,306,307,383,*range(621,636),*range(703,708)},
         "PY":{58,59},"KL":{23,*range(261,277),303,304},"AP":{110}}
DEFERRED={
    "TN":[17215,1677,15369],
    "PY":[59],
    "note":"Kalmandapam TN duplicate removed; its PY copy retained. Conflicting state references, "
           "unanchored boundary components, Karaikal slivers, and unrelated border descriptors remain unresolved."
}


def plans(path):
    require(sha256(path)==REPORT,"Wrong Puducherry evidence report")
    d=read(path)
    require(d["reviewOnly"] and not d["databaseModified"] and not d["releasePublished"] and
            (d["sourceManifestSha256"],d["currentManifestSha256"],d["neighborReportSha256"],
             d["priorityEvidenceSha256"],d["referenceSha256"])==(OLD,CURRENT,NEIGHBOR,PRIORITY,SOI),
            "Wrong evidence provenance")
    require(d["selectedRecordCounts"]=={"TN":58,"PY":112,"KL":36,"AP":5} and
            d["outsideDiagnosticWindows"]=={"pyCanonicalKm2":0.0,"pyReferenceKm2":0.0,"pyRows":[]},
            "Unexpected evidence scope")
    rp={k:{v["record"]["id"]:v for v in d["reviewedRecords"] if v["sourcePack"]==k} for k in CODES}
    dup={k:{} for k in CODES}
    for v in d["exactSettlementDuplicates"]:
        k=v["sourcePack"]; a,b=v["source"],v["py"]
        require(a==rp[k][a["id"]]["record"] and b==rp["PY"][b["id"]]["record"] and
                all(a[f]==b[f] for f in ("name","place_type","latitude","longitude")) and
                not v["sourceHasUnmatchedGeometry"],"Duplicate identity or geometry differs")
        require(rp["PY"][b["id"]]["packChecks"]["PY"]["insideAnyLevel4"] and
                (rp[k][a["id"]]["referenceMatches"]==["PY"] or (k,a["id"],b["id"])==("TN",17215,59)),
                "Uncorroborated duplicate")
        dup[k][a["id"]]=v
    require({k:{i:v["py"]["id"] for i,v in z.items()} for k,z in dup.items()}==
            {"TN":DUPLICATES,"AP":AP_DUP,"PY":{},"KL":{}},"Unexpected duplicate scope")
    target={k:{v["record"]["id"]:v for v in d["administrativeTargets"][k]} for k in CODES}
    regions={v["region"]:v for v in d["regions"]}
    for k,name in REGION_FOR.items():
        r=regions[name]; e=r["diagnosticHostExclusion"]
        require(r["surroundingPack"]==k and set(e["coveredRepresentativeIds"])==ANCHORS[k] and
                ANCHORS[k]<=REMOVE[k] and not any("geometryReviewError" in v for v in e["affectedRings"]),
                f"{k}: unexpected exclusion evidence")
    require(set(target["TN"][22395]["assignedHierarchyIds"])==REMOVE["TN"]|{22598} and
            target["PY"][112]["assignedHierarchyIds"]==[112] and not target["PY"][112]["containedSettlementIds"],
            "Unexpected imported hierarchy scope")
    require(all(target["TN"][i]["outsideCanonicalKm2"]==0 for i in ADMIN["TN"] if i not in {22395,22445}) and
            target["KL"][9170]["outsideCanonicalKm2"]==0 and not target["KL"][9408]["containedSettlementIds"],
            "Noncanonical gate safety scope differs")
    require(rp["TN"][22598]["record"]["district"]=="Puducherry" and
            rp["TN"][22598]["record"]["name"]=="Cuddalore" and
            rp["TN"][22598]["referenceMatches"]==["TN"] and
            any(v["id"]==22382 and v["name"]=="Cuddalore" and v["level"]=="5"
                for v in rp["TN"][22598]["packChecks"]["TN"]["containingAdministrativePolygons"]),
            "Cuddalore correction not corroborated")
    return d,rp,dup,target,regions


def geometry_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extra_mahe_ring(m,py,rp,target):
    """Prove the non-overlapping KL ring belongs to a retained PY taluk.

    The previous report inventoried KL9425 only where its rings overlap the
    diagnostic host mask. Do not treat that inventory as the full ownership
    list. This single missing ring must independently pass source/counterpart
    checks using the already checksum-pinned archives.
    """
    gid,owner,dest=304,9425,111
    require(m.p.pack=="KL" and py.p.pack=="PY" and
            m.p.owned[owner]==[303,gid] and m.geoms[gid][1]==owner,
            "Unexpected additional Mahe Taluk geometry ownership")
    a,b=m.p.rows[owner],py.p.rows[dest]
    require(a==rp["KL"][owner]["record"] and b==rp["PY"][dest]["record"] and
            a["name"]==b["name"]=="Mahe Taluk" and
            a["place_type"]==b["place_type"]=="administrative_boundary" and
            a["admin_level"]==b["admin_level"]=="6" and
            (a["latitude"],a["longitude"])==(b["latitude"],b["longitude"]) and
            rp["KL"][owner]["referenceMatches"]==rp["PY"][dest]["referenceMatches"]==["PY"] and
            dest not in REMOVE["PY"],"Mahe Taluk counterpart differs")
    # Ring 275 is a previously reviewed southern Mahe component of the
    # imported Puducherry gate. Record its relationship, without assuming
    # the separately encoded taluk polygon is byte-identical.
    reference=next(v for v in target["KL"][9408]["geometryEvidence"] if v["geometryId"]==275)
    require(m.ring(275)==reference,"Reviewed southern Mahe ring differs")
    raw=m.poly(gid)
    counterpart=py.union({dest})
    require(not raw.is_empty and raw.is_valid and raw.area>EPS and
            not counterpart.is_empty and counterpart.is_valid,
            "Invalid additional Mahe Taluk polygon or counterpart")
    candidates=[g for g in py.p.owned[dest] if raw.intersection(py.poly(g)).area>0]
    uncovered=raw.difference(counterpart)
    retained=[i for i in point_ids(m.p,raw) if i not in REMOVE["KL"] and i not in m.p.admin]
    evidence=dict(m.ring(gid),counterpartPack="PY",counterpartPlaceId=dest,
                  counterpartGeometryEvidence=[py.ring(g) for g in candidates],
                  sourceAreaKm2=area_km2(raw),
                  outsideCounterpartKm2=area_km2(uncovered),
                  outsideCounterpartSqDegrees=uncovered.area,
                  outsidePYCanonicalKm2=area_km2(raw.difference(py.canonical)),
                  reviewedSouthernMaheRing=reference,
                  southernRingDifferenceKm2=area_km2(raw.symmetric_difference(m.poly(275))),
                  retainedKLSettlementIds=retained)
    print("Additional Mahe Taluk ring: "+json.dumps(evidence,ensure_ascii=False),flush=True)
    require(candidates and uncovered.area<=EPS and not retained,
            "Additional Mahe Taluk ring not fully corroborated; no candidate written")
    return evidence


def plan_pack(m,py,rp,dup,target,regions):
    p=m.p; k=p.pack; removed=REMOVE[k]; edited=EDITS[k]
    require(all(p.rows.get(i)==v["record"] for i,v in rp[k].items()),f"{k}: reviewed row changed")
    require(removed|set(edited)<=p.rows.keys(),"Missing approved records")
    if k=="TN":
        require({i for i,r in p.rows.items() if r["district"]=="Puducherry"}==removed|{22598} and
                {i for i,r in p.rows.items() if r["sub_district"]=="Villianur Taluk"}<=removed,
                "Unreviewed TN hierarchy assignments")
    if k=="AP":
        require({i for i,r in p.rows.items() if r["sub_district"]=="Yanam Taluk"}==removed,
                "Unreviewed AP Yanam assignments")
    if k=="PY":
        require({i for i,r in p.rows.items() if r["sub_district"]=="Cuddalore"}==removed,
                "Unreviewed PY Cuddalore assignments")
    if k=="KL":
        require({i for i,r in p.rows.items() if r["sub_district"]=="Mahe Taluk" or r["district"]=="Puducherry"}<=removed,
                "Unreviewed KL hierarchy assignments")
    delete={g for g,v in m.geoms.items() if v[1] in removed}
    require(delete==DELETED[k],f"{k}: deleted ring identities differ {sorted(delete)}")
    confirmed={}
    for i in removed:
        if i in dup[k]:
            v=dup[k][i]; dest=v["py"]["id"]
            require(py.p.rows[dest]==v["py"],"PY duplicate record changed")
            own=[g for g in delete if m.geoms[g][1]==i]
            other=[g for g,v in py.geoms.items() if v[1]==dest]
            require(all(m.geoms[g][2] in {py.geoms[j][2] for j in other} for g in own),
                    "Duplicate settlement has unique geometry")
            confirmed.update({g["geometryId"]:g for g in v["sourceGeometry"]})
        elif i in target[k]:
            confirmed.update({g["geometryId"]:g for g in target[k][i]["geometryEvidence"]})
        else:
            # AP Yanam Taluk and KL Mahe Taluk were inventoried in host overlaps.
            evidence=regions[REGION_FOR[k]]["diagnosticHostExclusion"]["affectedRings"]
            confirmed.update({g["geometryId"]:g for g in evidence if g["placeId"]==i})
    additional=[]
    if k=="KL":
        require(delete-set(confirmed)=={304} and set(confirmed)<=delete,
                "Unexpected missing KL geometry evidence")
        evidence=extra_mahe_ring(m,py,rp,target)
        confirmed[304]=evidence
        additional.append(evidence)
    require(set(confirmed)==delete,"Incomplete deleted geometry evidence")
    for g,v in confirmed.items():
        require(m.geoms[g][1]==v["placeId"] and geometry_digest(m.geoms[g][2])==v["sourceRingSha256"],
                f"{k}: deleted ring {g} changed")
    mask=None; mask_ids=[]; cuts={}; errors=[]
    if k in REGION_FOR:
        name=REGION_FOR[k]; r=regions[name]["diagnosticHostExclusion"]; w=box(*REGIONS[name][1])
        shared=py.canonical.intersection(w).intersection(m.canonical.intersection(w))
        full=shared.intersection(py.p.ref.intersection(w)).difference(p.ref.intersection(w))
        reviewed=shape(r["geometry"])
        full_poly=unary_union(parts(full)); reviewed_poly=unary_union(parts(reviewed))
        require(full_poly.symmetric_difference(reviewed_poly).area<=EPS and abs(area_km2(full_poly)-r["areaKm2"])<=1e-6,
                f"{k}: whole candidate differs from reviewed mask")
        pts=[Point(p.rows[i]["longitude"],p.rows[i]["latitude"]) for i in sorted(ANCHORS[k])]
        keep=[g for g in parts(reviewed) if any(g.contains(pt) for pt in pts)]
        require(len(keep)==COMPONENTS[k],f"{k}: unexpected anchored component count")
        mask=unary_union(keep)
        mask_ids=point_ids(p,mask)
        require(set(mask_ids)==ANCHORS[k] and mask.is_valid and abs(area_km2(mask)-MASK_AREA[k])<=1e-6,
                f"{k}: anchored mask scope differs")
        allowed={g["geometryId"]:g for g in r["affectedRings"] if g["geometryId"] not in delete}
        for gid,owner,text,raw,overlap in overlapping_retained_rings(p,mask,m.geoms,m.index,delete):
            v=allowed.get(gid)
            require(v is not None and p.rows[owner]==v["owner"] and
                    v["sourceRingSha256"]==geometry_digest(text) and not v["settlementGeometry"],
                    f"{k}: unapproved retained overlap {gid}/{owner}")
            try:
                encoded,_,_=encode_clip(raw,mask,gid,k)
                cuts[gid]=(owner,encoded,v["sourceRingValid"],area_km2(overlap))
            except Exception as exc:
                errors.append({"geometryId":gid,"owner":p.rows[owner]["name"],"error":f"{type(exc).__name__}: {exc}"})
        if not errors:
            require(any(v[0] in p.home_ids for v in cuts.values()),f"{k}: canonical boundary not clipped")
    return {"delete":delete,"cuts":cuts,"mask":mask,"maskIds":mask_ids,"errors":errors,
            "additionalGeometryEvidence":additional}


def apply(m,db,plan):
    p=m.p; k=p.pack; remove=REMOVE[k]; edits=EDITS[k]; delete=plan["delete"]; cuts=plan["cuts"]
    old_rows=p.rows
    expected={i:dict(r,**edits.get(i,{})) for i,r in old_rows.items() if i not in remove}
    expected_geoms={g:v for g,v in m.geoms.items() if g not in delete and g not in cuts}
    replacement={}; clipped={}; new_id=max(m.geoms)+1
    shutil.copyfile(db.parent.parent/f"{k}.db",db)
    with closing(sqlite3.connect(db)) as c:
        c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA secure_delete=ON")
        with c:
            for i,f in edits.items():
                require(c.execute("UPDATE place SET district=? WHERE id=? AND district='Puducherry'",
                                  (f["district"],i)).rowcount==1,"Unexpected district update")
            for gid in sorted(delete|cuts.keys()):
                c.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,))
                c.execute("DELETE FROM place_geometry WHERE id=?",(gid,))
            for i in sorted(remove):
                require(c.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Place deletion failed")
            for g,(owner,encoded,valid,overlap) in sorted(cuts.items()):
                ids=[]
                for n,t in enumerate(encoded):
                    ident=g if n==0 else new_id
                    if n: new_id+=1
                    l,b,r,top=polygon(t).bounds
                    c.execute("INSERT INTO place_geometry VALUES(?,?,?)",(ident,owner,t))
                    c.execute("INSERT INTO place_geometry_rtree VALUES(?,?,?,?,?)",(ident,b,top,l,r))
                    replacement[ident]=(ident,owner,t); ids.append(ident)
                clipped[g]={"placeId":owner,"newGeometryIds":ids,"sourceRingValid":valid,"removedAreaKm2":overlap}
            require(c.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
                              (str(PACKS[k][1]+1),str(PACKS[k][1]))).rowcount==1,"Version update failed")
        c.execute("VACUUM"); integrity(c)
        require(rows(c)==expected,"Unexpected logical row changes")
        columns=[v[1] for v in p.conn.execute("PRAGMA table_info(place)")]
        full=[]
        for v in table(p.conn,"place"):
            i=v[columns.index("id")]
            if i in remove: continue
            data=list(v)
            for field,value in edits.get(i,{}).items(): data[columns.index(field)]=value
            full.append(tuple(data))
        require(table(c,"place")==full,"Unexpected complete place changes")
        expected_geoms.update(replacement)
        require({v[0]:v for v in table(c,"place_geometry")}==expected_geoms,"Unexpected geometry changes")
        idx={v[0]:v for v in table(c,"place_geometry_rtree")}
        require(set(idx)==set(expected_geoms) and
                all(idx[g]==v for g,v in m.index.items() if g not in delete and g not in cuts),"RTree scope differs")
        for g,v in replacement.items():
            _,b,top,l,r=idx[g]; x1,y1,x2,y2=polygon(v[2]).bounds
            require(l<=x1<=x2<=r and b<=y1<=y2<=top,"RTree bounds differ")
        meta=dict(p.conn.execute("SELECT key,value FROM pack_meta")); meta["pack_version"]=str(PACKS[k][1]+1)
        require(dict(c.execute("SELECT key,value FROM pack_meta"))==meta,"Unexpected metadata changes")
        schema=p.conn.execute(SCHEMA).fetchall()
        require(c.execute(SCHEMA).fetchall()==schema,"Schema changed")
        for kind,name,_,_ in schema:
            if kind=="table" and name not in {"place","place_geometry","place_geometry_rtree","pack_meta"}|SHADOWS:
                require(table(c,name)==table(p.conn,name),f"Unexpected table changed: {name}")
    return expected,clipped,len(expected_geoms)


def verify(m,db,plan,expected,d,rp):
    p=m.p; k=p.pack; mask=plan["mask"]
    canonical=m.canonical if mask is None else m.canonical.difference(mask)
    # Any retained level-4 ring overlapping the mask is also clipped; removed
    # false gate objects are deliberately not part of the expected union.
    extras=m.union(p.states-p.home_ids-REMOVE[k])
    if mask is not None: extras=extras.difference(mask)
    wanted=unary_union([canonical,extras])
    old_models=state_model(p.conn)
    controls=[]
    for i,v in rp[k].items():
        r=v["record"]
        if r["latitude"] is not None and r["longitude"] is not None:
            controls.append((f"{k}:{i}",r["latitude"],r["longitude"]))
    # All PY representatives are useful foreign-gate controls for KL.
    for i,v in rp["PY"].items():
        r=v["record"]
        if r["latitude"] is not None and r["longitude"] is not None and k!="PY":
            controls.append((f"PY:{i}",r["latitude"],r["longitude"]))
    for c in d["controls"]+[c for r in d["regions"] for c in r["diagnosticControls"]]:
        controls.append((c["label"],c["latitude"],c["longitude"]))
    regressions=[]
    with closing(read_db(db)) as c:
        new_models=state_model(c)
        actual=unary_union([g for g,_,_ in new_models])
        canonical_rows=c.execute("""SELECT g.geometry FROM place_geometry g
             JOIN place p ON p.id=g.place_id WHERE p.id=? ORDER BY g.id""",(next(iter(p.home_ids)),))
        new_canonical=unary_union([parity_polygon(v[0]) for v in canonical_rows])
        require(new_canonical.symmetric_difference(canonical).area<=EPS and
                actual.symmetric_difference(wanted).area<=EPS and actual.difference(m.gate).area<=EPS,
                f"{k}: unapproved state gate change")
        checked=0
        for r in expected.values():
            y,x=r["latitude"],r["longitude"]
            if y is None or x is None: continue
            require(model_gate(old_models,y,x)==model_gate(new_models,y,x),f"{k}: retained representative gate changed {r['id']}")
            checked+=1
        for i in ANCHORS.get(k,[]):
            r=p.rows[i]
            require(not raw_gate(c,r["latitude"],r["longitude"]),f"{k}: foreign anchor still accepted {i}")
        samples_inside=samples_outside=0
        for g in parts(mask) if mask is not None else []:
            l,b,r,t=g.bounds; dx=(r-l)/8; dy=(t-b)/8
            for iy in range(-1,9):
                for ix in range(-1,9):
                    x=l+(ix+.5)*dx; y=b+(iy+.5)*dy; pt=Point(x,y)
                    if mask.boundary.distance(pt)<1e-8 or wanted.boundary.distance(pt)<1e-8: continue
                    before=raw_gate(p.conn,y,x); after=raw_gate(c,y,x)
                    require((not after or before) and after==wanted.contains(pt),f"{k}: local grid gate mismatch")
                    if mask.contains(pt):
                        require(before and not after,f"{k}: local mask interior still accepted")
                        samples_inside+=1
                    else: samples_outside+=1
        if mask is not None: require(samples_inside and samples_outside,"Missing local grid controls")
        removed_remote_controls=0
        if k=="KL":
            for v in rp["PY"].values():
                q=v["packChecks"]["KL"]; r=v["record"]
                if not q["insideCanonicalState"] and q["noncanonicalGateIds"]==[9408]:
                    require(not raw_gate(c,r["latitude"],r["longitude"]),"Remote KL false gate still accepted")
                    removed_remote_controls+=1
        for label,y,x in controls:
            old=winning_id(p.conn,y,x); new=winning_id(c,y,x)
            was=raw_gate(p.conn,y,x); now=raw_gate(c,y,x); pt=Point(x,y)
            require(not now or was,f"{k}: new state gate at {label}")
            # Raw boundary parity can differ exactly on a cut edge; no new
            # acceptance, and all interior control outcomes must match the model.
            if wanted.boundary.distance(pt)>1e-9:
                require(now==wanted.contains(pt),f"{k}: raw state gate mismatch at {label}")
            before=lookup(db.parent.parent/f"{k}.db",y,x).strip(); after=lookup(db,y,x).strip()
            require(before==expected_lookup(before,old,p.rows),"Baseline winner/display differs")
            if not now:
                require(new is None and after=="resolution_method: outside_pack","Outside gate lookup differs")
            elif old!=new:
                require(old in REMOVE[k] and new in expected,f"{k}: unapproved winner change {label}")
                require(after==expected_lookup(after,new,expected),"Changed fallback display differs")
            else:
                require(new in expected and after==expected_lookup(before,new,expected),f"{k}: retained winner/display differs {label}")
            regressions.append({"label":label,"latitude":y,"longitude":x,"before":before,"after":after,
                                "oldWinnerId":old,"newWinnerId":new,"beforeGate":was,"afterGate":now})
    return checked,regressions,area_km2(m.gate.difference(wanted)),samples_inside,samples_outside,removed_remote_controls


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","current-manifest","review-report","soi-states","output-dir"):
        ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args()
    require(not a.output_dir.exists(),"Choose fresh output directory")
    require(sha256(a.release_dir/"manifest.json")==OLD and sha256(a.current_manifest)==CURRENT
            and sha256(a.soi_states)==SOI,"Wrong pinned source")
    d,rp,dup,target,regions=plans(a.review_report)
    manifest=read(a.current_manifest); entries={x["id"]:x for x in manifest["packs"]}
    require(len(entries)==36 and all(entries[k]==d["sourcePacks"][k] for k in CODES),"Manifest scope differs")
    features=feature_list(a.soi_states)
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    merged=copy.deepcopy(manifest)
    with tempfile.TemporaryDirectory(prefix=".py-correction-",dir=a.output_dir.parent) as tmp, ExitStack() as stack:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        packs={k:Pack(stack,root,a.release_dir,k,entries[k],reference_for(features,PACKS[k][0])) for k in CODES}
        models={k:Model(p) for k,p in packs.items()}
        preflight={}
        for k,m in models.items():
            print(f"Preflighting every reviewed {k} ring before DB writes...",flush=True)
            v=plan_pack(m,models["PY"],rp,dup,target,regions); preflight[k]=v
            print(json.dumps({"pack":k,"deleted":sorted(v["delete"]),"clipped":sorted(v["cuts"]),
                              "maskKm2":0 if v["mask"] is None else area_km2(v["mask"]),
                              "errors":v["errors"]},ensure_ascii=False),flush=True)
        require(not any(v["errors"] for v in preflight.values()),"One or more encoding previews failed; no candidate written")
        qa={}
        for k,m in models.items():
            p=m.p; plan=preflight[k]; db=dest/f"{k}.db"
            print(f"Staging {k}...",flush=True)
            expected,clipped,gc=apply(m,db,plan)
            count,regressions,loss,inside,outside,remote=verify(m,db,plan,expected,d,rp)
            subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),
                            str(db),"--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
            archive=dest/f"{k}.db.gz"; gzip_deterministic(db,archive)
            require(gzip_matches(db,archive),"Gzip round trip failed")
            new=dict(entries[k],version=PACKS[k][1]+1,sha256=sha256(archive),
                     compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
            next(v for v in merged["packs"] if v["id"]==k).update(new)
            report=dest/f"{k}-coordinate-regressions.json"
            report.write_text(json.dumps(regressions,indent=2,ensure_ascii=False)+"\n")
            (dest/f"{k}-changes.json").write_text(json.dumps({"removed":[p.rows[i] for i in sorted(REMOVE[k])],
                "updated":[{"original":p.rows[i],"fields":v} for i,v in EDITS[k].items()]},indent=2,ensure_ascii=False)+"\n")
            if plan["mask"] is not None:
                (dest/f"{k}-local-exclusion.geojson").write_text(json.dumps(mapping(plan["mask"]))+"\n")
            qa[k]={"entry":new,"sourceVersion":PACKS[k][1],"sourceSha256":entries[k]["sha256"],
                   "sourceRecords":len(p.rows),"records":len(expected),"changedRecords":len(EDITS[k]),
                   "removedRecords":len(REMOVE[k]),"sourceGeometryRows":PACKS[k][3],"geometryRows":gc,
                   "deletedGeometryIds":sorted(plan["delete"]),"clippedGeometryIds":clipped,
                   "additionalGeometryEvidence":plan["additionalGeometryEvidence"],
                   "localExclusionKm2":0 if plan["mask"] is None else area_km2(plan["mask"]),
                   "totalRemovedGateKm2":loss,"maskRepresentativeIds":plan["maskIds"],
                   "retainedRepresentativeChecks":count,"coordinateRegressions":len(regressions),
                   "maskInteriorSamples":inside,"nearbyExteriorSamples":outside,"removedRemoteGateControls":remote,
                   "coordinateReportSha256":sha256(report),"stateGateDifferenceVerified":True,
                   "schemaAndOtherRowsUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True}
            print(f"PASS {k}: {len(expected)} retained records; {len(regressions)} coordinate checks",flush=True)
        require({x["id"] for x,y in zip(merged["packs"],manifest["packs"]) if x!=y}==set(CODES),
                "Unexpected manifest changes")
        merged["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest/"manifest.json").write_text(json.dumps(merged,indent=2)+"\n")
        report={"sourceManifestSha256":CURRENT,"reviewReportSha256":REPORT,"referenceSha256":SOI,
                "candidateManifestSha256":sha256(dest/"manifest.json"),"changedPackIds":list(qa),"unchangedPackCount":32,
                "packs":qa,"deferred":DEFERRED,"reviewOnly":True,"releasePublished":False}
        (dest/"publication-review.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        dest.rename(a.output_dir)
        print(json.dumps(report,indent=2,ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()

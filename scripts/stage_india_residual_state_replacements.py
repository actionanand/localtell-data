#!/usr/bin/env python3
"""Stage only pinned open-way state artifacts with coverage-preserving patches."""
import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, integrity
from build_geographic_pack import bbox
from review_india_admin_source_ways import read, write
from review_india_residual_removal_safety import (Pack, MANIFEST, REPORT, SOI, NEIGHBORS,
    verify_items, classify_report, category, in_box)
from review_india_residual_state_replacement import preview_state
from stage_india_residual_settlement_relations import DETAILS
from stage_india_verified_residual_admin_artifacts import SAFETY
from stage_india_admin_open_ways import geometry_inventory
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import parse_ring, contains
from validate_geographic_pack import parse_ring as validate_ring

PREVIEW="9895e7e15db6104e4b1ecab1d4aa4a6533dd5080146189930da3a77a49b81f6c"
PRIOR_QA="8ae762d95f67fdcd5d97cf3307d8c1d3aa8666b8699d4834e1cbb810d9fc5173"
PRIOR_MANIFEST="6dcf9cb186375b6da4fabef260f8f790c5f6d5e926297ea73db6246b483978bd"
COUNTS={"KL":(11,27),"TN":(10,46)}
EXPECTED_PACKS={"AP","BR","GA","HP","HR","KA","KL","MH","MN","TN"}
ZERO_FIELDS=("missingFromPreservationPreviewKm2","outsidePreservationPreviewKm2",
    "previewLostHomeSOIKm2","previewLossOutsideConfirmedNeighborKm2","previewAddedAreaKm2")
EMPTY_FIELDS=("nonPolygonParts","unrepresentableParts","conflictingGateChanges")


def accept_preview(code, v):
    removed, added=COUNTS[code]
    require(len(v["candidateIds"])==removed and len(v["canonicalOwnerIds"])==1 and
            v["quantizedRingCount"]==v["polygonPartCount"]==added and
            all(v[k]==0 for k in ZERO_FIELDS) and not any(v[k] for k in EMPTY_FIELDS),
            "Preview has unresolved topology or coverage conflict")
    for s in v["changedRepresentativeGates"]+v["changedGridGates"]:
        require(s["before"] and not s["previewAfter"] and not s["insideHomeSOI"] and
                s["neighborCorroboration"] and s.get("sourcePack")!=code,
                "Uncorroborated gate change")


def state_rows(p):
    return {i:(p.rows[i],dict(p.raw[i]),{g:p.rtree[g] for g in p.raw[i]}) for i in p.state_ids}


def apply_state(before, after, canonical, removed, patch_rings, code):
    """Only explicit invalid single-ring noncanonical state owners; preserve all else."""
    from shapely.geometry import Polygon
    remove_count,add_count=COUNTS[code]
    old=rows(before); geom={g:(p,raw) for g,p,raw in table(before,"place_geometry")}
    gone=set(removed.values())
    def is_state(i):
        r=old[i]
        return r["place_type"]=="administrative_boundary" and r["admin_level"]=="4" and r["state_code"]=="IN-"+code
    require(len(removed)==len(gone)==remove_count and len(patch_rings)==add_count and canonical not in removed and
            is_state(canonical) and old[canonical]["name"]==old[canonical]["state"],"Wrong state owner scope")
    for i,g in removed.items():
        require(is_state(i) and old[i]["name"]!=old[canonical]["name"] and
                {j for j,(p,_) in geom.items() if p==i}=={g},"Noncanonical false single ring required")
        require(not Polygon([(x,y) for y,x in parse_ring(geom[g][1])]).is_valid,"Valid ring cannot be deleted")
    new={}
    next_id=max(geom)+1
    for raw in patch_rings:
        ring=validate_ring(raw); poly=Polygon([(x,y) for y,x in ring])
        require(poly.is_valid and not poly.is_empty and poly.area>0,"Invalid replacement ring")
        new[next_id]=(canonical,raw)
        next_id+=1
    after.execute("PRAGMA foreign_keys=ON")
    after.execute("PRAGMA secure_delete=ON")
    with after:
        for i,g in sorted(removed.items()):
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(g,)).rowcount==1,"Missing RTree")
            require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(g,i)).rowcount==1,"Missing ring")
            require(after.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Missing false owner")
        for g,(owner,raw) in new.items():
            after.execute("INSERT INTO place_geometry(id,place_id,geometry) VALUES (?,?,?)",(g,owner,raw))
            after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(g,*bbox(parse_ring(raw))))
    integrity(after)
    require(before.execute(SCHEMA).fetchall()==after.execute(SCHEMA).fetchall(),"Schema changed")
    expected={g:v for g,v in geom.items() if g not in gone}|new
    require(table(after,"place_geometry")==[(g,*v) for g,v in sorted(expected.items())],"Unexpected ring change")
    rt={r[0]:r[1:] for r in table(after,"place_geometry_rtree")}
    old_rt={r[0]:r[1:] for r in table(before,"place_geometry_rtree")}
    require(rt.keys()==expected.keys() and {g:b for g,b in rt.items() if g not in new}==
            {g:b for g,b in old_rt.items() if g not in gone},"Unexpected RTree changes")
    for g,(_,raw) in new.items():
        a,b,c,d=bbox(parse_ring(raw)); w,x,y,z=rt[g]
        require(w<=a<=b<=x and y<=c<=d<=z and all(abs(j-k)<0.0001 for j,k in zip(rt[g],(a,b,c,d))),
                "Replacement geometry RTree bounds invalid")
    for typ,name,*_ in before.execute(SCHEMA):
        if typ!="table" or name in SHADOWS|{"place_geometry","place_geometry_rtree"}:continue
        want=table(before,name)
        if name=="place":want=[v for v in want if v[0] not in removed]
        require(want==table(after,name),f"Unexpected logical change {name}")
    return new


def gate(conn,y,x):
    with closing(conn.execute("""SELECT g.geometry FROM place_geometry_rtree r
        JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id
        WHERE r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?
        AND p.place_type='administrative_boundary' AND p.admin_level='4' ORDER BY r.id""",(y,y,x,x))) as cur:
        return any(contains(parse_ring(raw),y,x) for (raw,) in cur)


def check_actual_gates(code,before,after,items,neighbors,v):
    boxes=[g["bbox"] for t in items for g in t["geometryEvidence"]]
    expected={(s["sourcePack"],s["record"]["id"]):(s["before"],s["previewAfter"])
              for s in v["changedRepresentativeGates"]}
    actual={}; nearby=0
    for k,p in neighbors.items():
        for r in p.settlements:
            y,x=r["latitude"],r["longitude"]
            if not any(in_box(y,x,b) for b in boxes):continue
            nearby+=1; a,b=gate(before,y,x),gate(after,y,x)
            if a!=b:actual[k,r["id"]]=(a,b)
    require(actual==expected,"Actual RTree representative gate changes differ from preview")
    expected={(s["latitude"],s["longitude"]):(s["before"],s["previewAfter"]) for s in v["changedGridGates"]}
    actual={}; visited=set()
    for b in boxes:
        for iy in range(21):
            for ix in range(21):
                y=b[0]+(b[2]-b[0])*iy/20; x=b[1]+(b[3]-b[1])*ix/20
                key=round(y,9),round(x,9)
                if key in visited:continue
                visited.add(key)
                a,z=gate(before,y,x),gate(after,y,x)
                if a!=z:actual[y,x]=(a,z)
    require(len(visited)==v["gridSamples"] and actual==expected,"Actual RTree grid gate changes differ from preview")
    return {"nearbyRepresentativesChecked":nearby,"gridSamples":len(visited),
            "changedRepresentativeGates":v["changedRepresentativeGates"],"changedGridGates":v["changedGridGates"]}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","safety-review-dir","relation-details","soi-states",
              "full-precision-review","prior-candidate-dir","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args(); require(not args.output_dir.exists(),"Choose a fresh output directory")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    src=args.release_dir/"manifest.json"; rp=args.source_review_dir/"india-residual-geometry-review.json"
    sq=args.safety_review_dir/"india-residual-removal-safety.json"
    pm=args.prior_candidate_dir/"manifest.json"; pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(src,rp,sq,args.relation_details,args.soi_states,args.full_precision_review,pm,pq)))==
            (MANIFEST,REPORT,SAFETY,DETAILS,SOI,PREVIEW,PRIOR_MANIFEST,PRIOR_QA),"Wrong pinned inputs")
    original=read(src); prior=read(pm); qa=read(pq); review=read(args.full_precision_review)
    require(review["coordinatePrecision"]=="binary64-roundtrip" and not review["authorizedRemovalCount"],
            "Wrong preview mode")
    entries={e["id"]:e for e in original["packs"]}; pre={e["id"]:e for e in prior["packs"]}
    require(len(pre)==len(entries)==36 and pre.keys()==entries.keys() and
            {k for k in entries if entries[k]!=pre[k]}==EXPECTED_PACKS,"Prior candidate scope differs")
    report=read(rp); _,groups=classify_report(report)
    reports={p["packId"]:p for p in report["packs"]}; safety=read(sq)
    need={k for v in NEIGHBORS.values() for k in v}
    features=feature_list(args.soi_states); refs={k:reference_for(features,entries[k]["name"]) for k in need}
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".state-stage-",dir=args.output_dir.parent) as tmp,ExitStack() as stack:
        root=Path(tmp); s=root/"orig";s.mkdir(); scratch=root/"prior";scratch.mkdir(); dest=root/"candidate";dest.mkdir()
        packs={k:Pack(stack,s,args.release_dir,entries[k]) for k in sorted(need)}
        updates={}; results={}
        for k in sorted(EXPECTED_PACKS):
            f=args.prior_candidate_dir/f"{k}.db.gz"
            require(qa["entries"][k]==pre[k] and sha256(f)==pre[k]["sha256"] and f.stat().st_size==pre[k]["compressedBytes"],
                    "Prior archive differs")
            shutil.copytree(args.prior_candidate_dir/k,dest/k)
            updates[k]=pre[k]
            if k not in COUNTS:shutil.copyfile(f,dest/f.name)
        for k in ("KL","TN"):
            print("Verifying",k,"full source and state gate preview...",flush=True)
            p=packs[k]; items=[t for t in groups[k] if category(t)=="state_gate"]; v=review["statePreview"][k]
            accept_preview(k,v); verify_items(p,reports[k],items,args.source_review_dir)
            patch=[]
            reproduced=preview_state(p,items,{j:packs[j] for j in NEIGHBORS[k]},
                {j:refs[j] for j in NEIGHBORS[k]},safety["stateGateReviews"][k],True,patch)
            require(reproduced==v,"Full precision preview differs")
            current=Pack(stack,scratch,args.prior_candidate_dir,pre[k])
            require(state_rows(p)==state_rows(current),"Prior candidate state rows or RTree changed")
            removed={t["placeId"]:t["geometryEvidence"][0]["geometryId"] for t in items}
            require(all(len(t["geometryEvidence"])==1 and t["geometryEvidence"][0]["screenedInvalid"] for t in items),
                    "Not a single false ring")
            db=dest/f"{k}.db"; shutil.copyfile(scratch/f"{k}.db",db)
            with closing(sqlite3.connect(db)) as after:
                old_invalid=geometry_inventory(current.conn,current.rows)[1]
                require(old_invalid==set(removed.values()),"Unexpected prior invalid rings")
                new=apply_state(current.conn,after,v["canonicalOwnerIds"][0],removed,patch,k)
                final=rows(after)
                require(not geometry_inventory(after,final)[1],"Remaining invalid rings")
                checks=check_actual_gates(k,current.conn,after,items,{j:packs[j] for j in NEIGHBORS[k]},v)
                count=after.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0]
            subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
            arc=dest/f"{k}.db.gz";gzip_deterministic(db,arc);require(gzip_matches(db,arc),"Gzip mismatch")
            entry=dict(pre[k],sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
            updates[k]=entry
            proof=dest/k/"state-replacement";proof.mkdir()
            write(proof/"changes.json",{"removedFalseOwners":removed,"newCanonicalRings":new,
                "sourceItems":items,"precision":"binary64-roundtrip"})
            write(proof/"gate-checks.json",checks)
            results[k]={"entry":entry,"records":len(final),"geometryRows":count,"removedFalseAdministrativeObjects":len(removed),
                "newCanonicalRings":len(new),"invalidRingsBefore":len(old_invalid),"invalidRingsAfter":0,
                "allOtherLogicalRowsAndRTreeUnchanged":True,"allSettlementRowsUnchanged":True,"coveragePreviewReproduced":True,
                "actualGateChecksMatchPreview":True,"gridSamples":checks["gridSamples"],"nearbyRepresentativesChecked":checks["nearbyRepresentativesChecked"],
                "changedGridGates":len(checks["changedGridGates"]),"changedRepresentativeGates":len(checks["changedRepresentativeGates"]),
                "geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                "changesSha256":sha256(proof/"changes.json"),"gateChecksSha256":sha256(proof/"gate-checks.json")}
            print(f"PASS {k}: {len(removed)} false rings replaced by {len(new)} valid continuity components; actual RTree gates match",flush=True)
        manifest=dict(prior,packs=[updates.get(e["id"],e) for e in prior["packs"]])
        write(dest/"manifest.json",manifest)
        summary={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PRIOR_MANIFEST,
            "priorCandidateQASha256":PRIOR_QA,"fullPrecisionReviewSha256":PREVIEW,"candidateManifestSha256":sha256(dest/"manifest.json"),
            "changedPackIds":sorted(updates),"unchangedPackCount":26,"entries":updates,"stateQA":results,
            "invalidPolygonsEliminatedSinceBaseline":30,"remainingInvalidPolygons":45,
            "removedDuplicateRepresentations":47,"removedFalseAdministrativeObjectsSinceBaseline":27,
            "genuineSettlementIdentityLoss":False,"reviewOnly":True,"releasePublished":False,
            "note":"Continuity correction based on existing gate/SOI/neighbor agreement, not a complete authoritative redraw. Other 45 invalid rings retained. Android smoke test still advised."}
        write(dest/"publication-review.json",summary);require(sha256(src)==MANIFEST,"Baseline changed")
        dest.rename(args.output_dir)
    print(json.dumps(summary,indent=2),flush=True)

if __name__=="__main__":main()

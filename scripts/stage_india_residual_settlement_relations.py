#!/usr/bin/env python3
"""Stage source-backed Sathakkudi/Vatika City geometry; preserve every place row.

Combine with verified KL/MH candidates only after all local regression checks.
Gurugram and the state gates are not changed.
"""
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
from check_india_name_lookup import lookup
from review_india_admin_source_ways import read, write
from review_india_residual_removal_safety import MANIFEST, REPORT, Pack, verify_items, in_box
from review_india_residual_relation_and_gate_details import inspect_relation
from screen_india_packs import norm
from stage_india_admin_open_ways import geometry_inventory
from stage_india_verified_residual_admin_artifacts import SAFETY
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS, DISPLAY, winning_id
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import parse_ring, contains, SETTLEMENT_TYPES

DETAILS = "59ee095c87beb464f3af196080f5a1681ea1ad74831429af68278b2c61f47191"
ADMIN_QA = "686330f4ae12450473b08ab1a4cc0a27c48cff7c256a60a811625f3b0c42a773"
ADMIN_MANIFEST = "f803108367dcdfc3e15a8f459d692bbd9b6ce64cd83d3c3d7f72d4b56ab395fc"
SPECS = {"TN":{"falseOwner":22144,"falseRing":293,"relation":9628858,"member":692646793,
              "owner":22444,"rings":[701,702],"name":"Sathakkudi","invalid":11,
              "controls": [(8.1833,77.4119),(13.0827,80.2707)]},
         "HR":{"falseOwner":2442,"falseRing":94,"relation":3730390,"member":280717584,
              "owner":2442,"rings":[94],"name":"Vatika City","invalid":2,
              "controls":[(28.4595,77.0266),(30.3752,76.7821)]}}


def relation_plan(detail, code):
    spec=SPECS[code]
    r=detail["record"]
    require(detail["packId"]==code and r["id"]==spec["falseOwner"] and r["name"]==spec["name"] and
            r["place_type"] in ("village","neighbourhood") and detail["relationId"]==spec["relation"] and
            detail["matchedMemberWayIds"]==[spec["member"]] and spec["member"] in detail["memberWayIds"] and
            detail["ownerPointCoveredByRelation"] and not detail["hasHoles"] and
            detail["validOuterRingCount"]==len(spec["rings"])==len(detail["quantizedFullRelationRings"]),
            "Source relation identity or geometry differs")
    require(detail["tags"]["name"]==spec["name"] and detail["tags"]["type"]=="boundary" and
            detail["tags"]["boundary"]=="administrative" and detail["tags"]["admin_level"]=="10",
            "Unexpected source relation role")
    if code=="TN":
        peer=[z for z in detail["sameNamePeerGeometryEvidence"] if z["record"]["id"]==spec["owner"]]
        require(len(peer)==1,"Missing existing Sathakkudi relation representation")
        peer=peer[0]
        require(detail["tags"].get("mdds:code")=="639900" and peer["geometryIds"]==spec["rings"] and
                peer["allStoredRingsValid"] and peer["pointCoveredByFullRelation"] and
                peer["record"]["admin_level"]=="10" and all(peer["record"][k]==r[k] for k in DISPLAY) and
                peer["sourceRelationOverlapKm2"]/detail["fullRelationAreaKm2"]>0.99,
                "Sathakkudi peer is not adequately corroborated")
        # Do not delete the false-way place row: it has a representative
        # inside the verified village and the same label/hierarchy. Keep
        # original point/node and the existing relation owner; remove its
        # artificial area and replace peer rings with actual source rings.
        return {spec["falseRing"]:None,**{g:(spec["owner"],raw) for g,raw in
                  zip(spec["rings"],detail["quantizedFullRelationRings"])}}
    require(not detail["sameNamePeerGeometryEvidence"] and not detail["settlementContainmentChanges"],
            "Vatika City source coverage requires further review")
    return {spec["falseRing"]:(spec["owner"],detail["quantizedFullRelationRings"][0])}


def apply_geometry(before, after, changes, version):
    """No place writes permitted; update only explicitly reviewed rings/RTree."""
    expected={g:(p,raw) for g,p,raw in table(before,"place_geometry")}
    require(set(changes)<=expected.keys(),"Geometry not in baseline")
    records=rows(before)
    require(all(records[expected[g][0]]["place_type"] in SETTLEMENT_TYPES for g in changes),
            "Administrative or state geometry change is prohibited")
    after.execute("PRAGMA foreign_keys=ON")
    after.execute("PRAGMA secure_delete=ON")
    with after:
        for gid,value in sorted(changes.items()):
            owner,_=expected[gid]
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Missing RTree row")
            if value is None:
                require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(gid,owner)).rowcount==1,
                        "Unexpected ring deletion")
                del expected[gid]
            else:
                pid,raw=value; require(pid==owner,"Geometry owner change prohibited")
                ring=parse_ring(raw)
                require(after.execute("UPDATE place_geometry SET geometry=? WHERE id=? AND place_id=?",
                                      (raw,gid,pid)).rowcount==1,"Unexpected geometry update")
                after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(gid,*bbox(ring)))
                expected[gid]=value
        require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
                              (str(version+1),str(version))).rowcount==1,"Pack version mismatch")
    integrity(after)
    require(after.execute(SCHEMA).fetchall()==before.execute(SCHEMA).fetchall(),"Schema changed")
    require(table(after,"place_geometry")==[(g,*v) for g,v in sorted(expected.items())],"Unreviewed geometry change")
    rtree={r[0]:r[1:] for r in table(after,"place_geometry_rtree")}
    old={r[0]:r[1:] for r in table(before,"place_geometry_rtree")}
    require(rtree.keys()==expected.keys(),"RTree mismatch")
    require({g:r for g,r in rtree.items() if g not in changes}=={g:r for g,r in old.items() if g not in changes},
            "Unrelated RTree changes")
    for g,v in changes.items():
        if v is None: continue
        exact=bbox(parse_ring(v[1])); actual=rtree[g]
        require(all(abs(a-b)<=0.0001 for a,b in zip(actual,exact)) and
                actual[0]<=exact[0]<=exact[1]<=actual[1] and actual[2]<=exact[2]<=exact[3]<=actual[3],
                "Replacement RTree bounds invalid")
    for typ,name,*_ in before.execute(SCHEMA):
        if typ!="table" or name in SHADOWS|{"place_geometry","place_geometry_rtree"}: continue
        want=table(before,name)
        if name=="pack_meta": want=[(k,str(version+1) if k=="pack_version" else v) for k,v in want]
        require(want==table(after,name),f"Unreviewed logical change: {name}")


def display_tuple(records, ident):
    return tuple(records[ident][k] for k in DISPLAY) if ident is not None else None


def verify_lookups(p, after, detail, changes, baseline, db, code):
    spec=SPECS[code]; before=p.conn
    target={spec["falseOwner"],spec["owner"]}
    if code=="TN": target.add(4303)
    pts=[q for gid in changes for q in p.rings[gid][1]]
    pts += [q for v in changes.values() if v is not None for q in parse_ring(v[1])]
    lo,hi,left,right=bbox(pts)
    box=(lo, left, hi, right)
    representatives=[r for r in p.settlements if in_box(r["latitude"],r["longitude"],box)]
    rows_after=rows(after); require(rows_after==p.rows,"Place rows differ")
    evidence=[]
    for r in representatives:
        y,x=r["latitude"],r["longitude"]
        a,b=winning_id(before,y,x),winning_id(after,y,x)
        require(display_tuple(p.rows,a)==display_tuple(rows_after,b),
                f"Unintended named lookup change at stored representative {code}:{r['id']}")
        evidence.append({"record":r,"beforeWinnerId":a,"afterWinnerId":b})
    # Every source representative and all source-affected hamlets must be
    # checked, including identities with no geometry.
    required={spec["falseOwner"],spec["owner"]}
    if code=="TN": required|={4303,6948,6949}
    require(required<={e["record"]["id"] for e in evidence},"Missing representative checks")
    raw=[parse_ring(s) for s in detail["quantizedFullRelationRings"]]
    changed=[]; count=0; inside_count=0
    for iy in range(21):
        for ix in range(21):
            y=lo+(hi-lo)*iy/20; x=left+(right-left)*ix/20
            a,b=winning_id(before,y,x),winning_id(after,y,x)
            inside=any(contains(v,y,x) for v in raw)
            count+=1; inside_count+=int(inside)
            if a!=b:
                require(a in target or b in target,"Unrelated resolver winner changed")
                changed.append({"latitude":y,"longitude":x,"insideFullSourceRelation":inside,
                                "beforeWinner":p.rows.get(a),"afterWinner":rows_after.get(b)})
    require(inside_count and inside_count<count,"Missing source interior/exterior samples")
    controls=[]
    for y,x in spec["controls"]+[(0.0,0.0)]:
        a,b=lookup(baseline,y,x).strip(),lookup(db,y,x).strip()
        require(a==b,"Control lookup changed")
        controls.append({"latitude":y,"longitude":x,"before":a,"after":b})
    return {"representativeChecks":evidence,"gridSamples":count,"insideSourceSamples":inside_count,
            "changedGridWinners":changed,"controls":controls,
            "note":"All named representative lookups unchanged; grid changes limited to the reviewed settlement identities. This is a scoped correction, not a nationwide lookup guarantee."}


def stage(code, entry, originals, source_dir, safety_dir, safety, details, release_dir, scratch, dest):
    spec=SPECS[code]
    p_report=next(v for v in originals["packs"] if v["packId"]==code)
    t=next(v for v in p_report["candidateOwners"] if v["placeId"]==spec["falseOwner"])
    d=next(v for v in details["relationDetails"] if v["packId"]==code and v["record"]["id"]==spec["falseOwner"])
    prior=next(v for v in safety["otherOpenWayReviews"] if v["packId"]==code and v["record"]["id"]==spec["falseOwner"])
    rel=next(v for v in safety["relationReviews"] if v["relationId"]==spec["relation"])
    with ExitStack() as stack:
        p=Pack(stack,scratch,release_dir,entry); verify_items(p,p_report,[t],source_dir)
        checked=inspect_relation(p,t,prior,rel,safety_dir/f"{code}-{spec['relation']}-relation-osm.json")
        require(checked==d,"Source relation or peer review differs")
        changes=relation_plan(d,code)
        _,old_invalid=geometry_inventory(p.conn,p.rows)
        require(len(old_invalid)==spec["invalid"] and spec["falseRing"] in old_invalid,"Invalid ring baseline mismatch")
        baseline=scratch/f"{code}.db"; db=dest/f"{code}.db"; shutil.copyfile(baseline,db)
        with closing(sqlite3.connect(db)) as after:
            apply_geometry(p.conn,after,changes,entry["version"])
            _,new_invalid=geometry_inventory(after,rows(after))
            require(new_invalid==old_invalid-{spec["falseRing"]},"Unexpected topology change")
            evidence=verify_lookups(p,after,d,changes,baseline,db,code)
            count=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                    "--expected-pack-id",code,"--expected-state-code","IN-"+code],check=True)
    archive=dest/f"{code}.db.gz"; gzip_deterministic(db,archive); require(gzip_matches(db,archive),"Gzip round-trip failed")
    updated=dict(entry,version=entry["version"]+1,sha256=sha256(archive),
                 compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
    proof=dest/code; proof.mkdir()
    write(proof/"source-relation-and-changes.json",{"detail":d,"geometryChanges":changes})
    write(proof/"lookup-review.json",evidence)
    qa={"entry":updated,"originalEntry":entry,"records":len(p.rows),"geometryRows":count,
        "removedPlaceCount":0,"removedGeometryIds":[g for g,v in changes.items() if v is None],
        "updatedGeometryIds":[g for g,v in changes.items() if v is not None],
        "invalidRingsBefore":len(old_invalid),"invalidRingsAfter":len(new_invalid),
        "allPlaceRowsUnchanged":True,"stateGateUnchanged":True,"unrelatedLogicalRowsAndRTreeUnchanged":True,
        "representativeChecks":len(evidence["representativeChecks"]),"gridSamples":evidence["gridSamples"],
        "changedGridWinners":len(evidence["changedGridWinners"]),"controlChecks":len(evidence["controls"]),
        "changesSha256":sha256(proof/"source-relation-and-changes.json"),"lookupReviewSha256":sha256(proof/"lookup-review.json"),
        "geographicValidatorPassed":True,"gzipRoundTripPassed":True}
    write(proof/"qa.json",qa)
    print(f"PASS {code}: source relation correction; {qa['representativeChecks']} representative checks; {qa['gridSamples']} grid samples",flush=True)
    return updated,qa


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","safety-review-dir","relation-details","admin-candidate-dir","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args(); require(not args.output_dir.exists(),"Choose a fresh output directory")
    mp=args.release_dir/"manifest.json"; rp=args.source_review_dir/"india-residual-geometry-review.json"
    sp=args.safety_review_dir/"india-residual-removal-safety.json"
    aq=args.admin_candidate_dir/"publication-review.json"; am=args.admin_candidate_dir/"manifest.json"
    require((sha256(mp),sha256(rp),sha256(sp),sha256(args.relation_details),sha256(aq),sha256(am))==
            (MANIFEST,REPORT,SAFETY,DETAILS,ADMIN_QA,ADMIN_MANIFEST),"Wrong pinned inputs")
    originals=read(rp); safety=read(sp); details=read(args.relation_details); admin=read(aq)
    original=read(mp); entries={e["id"]:e for e in original["packs"]}
    earlier={e["id"]:e for e in read(am)["packs"]}
    require(len(entries)==len(earlier)==36 and entries.keys()==earlier.keys() and
            {k for k in entries if entries[k]!=earlier[k]}=={"KL","MH"},"Unexpected prior candidate manifest")
    require(details["reviewOnly"] and not details["databaseModified"] and details["authorizedRemovalCount"]==0 and
            all(not r["candidateForExplicitReview"] for group in details["stateGateDetails"].values() for r in group),
            "State gate review differs")
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".residual-relations-",dir=args.output_dir.parent) as temp:
        t=Path(temp); scratch=t/"before"; scratch.mkdir(); dest=t/"candidate"; dest.mkdir()
        updates={}; qa={}
        for k in ("KL","MH"):
            e=earlier[k]; v=admin["packs"][k]
            require(v["entry"]==e and v["originalEntry"]==entries[k] and
                    all(v[x] for x in ("allSettlementRowsAndGeometriesUnchanged","stateGateUnchanged",
                                       "otherLogicalRowsAndRTreeUnchanged","geographicValidatorPassed","gzipRoundTripPassed")),
                    "Prior candidate validation missing")
            source=args.admin_candidate_dir/f"{k}.db.gz"
            require(sha256(source)==e["sha256"] and source.stat().st_size==e["compressedBytes"],"Prior candidate archive mismatch")
            shutil.copyfile(source,dest/source.name); shutil.copytree(args.admin_candidate_dir/k,dest/k)
            updates[k]=e; qa[k]=v
        for k in sorted(SPECS):
            updates[k],qa[k]=stage(k,entries[k],originals,args.source_review_dir,args.safety_review_dir,safety,details,
                                      args.release_dir,scratch,dest)
        new=dict(original,packs=[updates.get(e["id"],e) for e in original["packs"]])
        require({x["id"] for x,y in zip(new["packs"],original["packs"]) if x!=y}=={"KL","MH","TN","HR"},"Unexpected change")
        write(dest/"manifest.json",new)
        result={"sourceManifestSha256":MANIFEST,"earlierCandidateManifestSha256":ADMIN_MANIFEST,
                "sourceReviewSha256":REPORT,"safetyReviewSha256":SAFETY,"relationDetailsSha256":DETAILS,
                "earlierCandidateQASha256":ADMIN_QA,"candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(updates),"unchangedPackCount":32,
                "invalidPolygonsEliminatedSinceBaseline":7,"removedFalseAdministrativeObjects":5,
                "removedSettlementPlaceCount":0,"packs":qa,"reviewOnly":True,"releasePublished":False,
                "note":"21 state rings, Gurgaon district relation and all other unconfirmed cases retained."}
        write(dest/"publication-review.json",result); require(sha256(mp)==MANIFEST,"Baseline manifest changed")
        dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)


if __name__=="__main__": main()

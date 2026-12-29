#!/usr/bin/env python3
"""Stage byte-identical duplicate representations and one proven Gurgaon false area."""
import argparse
from collections import Counter
from contextlib import ExitStack, closing
import json
from hashlib import sha256 as hash_bytes
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, integrity
from check_india_name_lookup import lookup
from review_india_admin_source_ways import read, write
from review_india_residual_geometry import duplicate_evidence
from review_india_residual_removal_safety import MANIFEST, REPORT, Pack, verify_items, other_review
from review_india_residual_relation_and_gate_details import inspect_relation
from review_india_residual_state_replacement import review_gurgaon
from stage_india_admin_open_ways import geometry_inventory
from stage_india_residual_settlement_relations import DETAILS
from stage_india_verified_residual_admin_artifacts import SAFETY
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS, winning_id
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import SETTLEMENT_TYPES

PRIOR_QA="6b935115a21dd8cae5a85bdee2f9bee0f7c0b7ac133ff414e3c24517c6a1d201"
PRIOR_MANIFEST="27d27374b60868252d5555eb8c18c2af87f0f701b6cd4d69b18df795c9a59884"
STATE_REVIEW="1ef3863f4b5a3054e4667e72c7d7b070d560fde669769b77b01c5cb234784e84"
COUNTS={"AP":2,"BR":1,"GA":1,"HP":1,"KA":1,"KL":36,"MN":4,"TN":1}
INVALID={"AP":0,"BR":3,"GA":3,"HP":0,"KA":0,"KL":11,"MN":0,"TN":10,"HR":1}
PRIOR_PACKS={"KL","MH","TN","HR"}
CONTROLS={"AP":(16.5062,80.6480),"BR":(25.5941,85.1376),"GA":(15.4909,73.8278),
          "HP":(31.1048,77.1734),"KA":(12.9716,77.5946),"KL":(8.5241,76.9366),
          "MN":(24.8170,93.9366),"TN":(13.0827,80.2707),"HR":(28.4595,77.0266)}


def plans(report):
    groups={}
    for p in report["packs"]:
        selected=[g for g in p["coincidentGroups"] if g["identicalStoredRepresentation"]]
        if selected: groups[p["packId"]]=selected
    require({k:len(v) for k,v in groups.items()}==COUNTS,"Wrong identical group scope")
    require(sum(len(g["placeIds"])-1 for v in groups.values() for g in v)==47,"Wrong duplicate count")
    for v in groups.values():
        seen=set()
        for g in v:
            ids=g["placeIds"]
            require(len(ids)==2 and sorted(ids)==ids and ids[0]==g["lowestIdForPossibleRetention"] and
                    not seen.intersection(ids) and g["placeFieldsEqualExceptId"] and
                    g["geometryAndRTreeMultisetsEqual"],"Ambiguous duplicate group")
            seen.update(ids)
    return groups


def verify_gurugram(p, report, safety, details, state_review, source_dir, safety_dir):
    t=next(v for v in report["candidateOwners"] if v["placeId"]==2472)
    v=next(v for v in safety["otherOpenWayReviews"] if v["packId"]=="HR" and v["record"]["id"]==2472)
    d=next(v for v in details["relationDetails"] if v["record"]["id"]==2472 and v["packId"]=="HR")
    rel=next(v for v in safety["relationReviews"] if v["relationId"]==3577685)
    verify_items(p,report,[t],source_dir)
    require(dict(other_review(p,t),packId="HR")==v and not v["containedSettlements"] and
            not v["assignedSettlements"] and not v["possibleHierarchyCoverageLoss"],"Gurgaon artifact impact differs")
    require(inspect_relation(p,t,v,rel,safety_dir/"HR-3577685-relation-osm.json")==d,
            "Gurgaon member relation evidence differs")
    g=review_gurgaon(p,d)
    require(g==state_review["gurugramDistrictReview"],"District identity evidence differs")
    canonical=[z for z in g["candidateOwners"] if z["record"]["id"]==2554]
    require(len(canonical)==1 and canonical[0]["record"]["name"]=="Gurugram" and
            canonical[0]["geometryIds"]==[209] and canonical[0]["allStoredRingsValid"] and
            canonical[0]["repInsideSourceRelation"] and
            canonical[0]["sourceOverlapKm2"]/g["sourceAreaKm2"]>0.999 and
            g["sourceRelationSettlementDistrictCounts"]=={"Gurugram":359} and
            not g["sourceRelationSettlementDistrictDisagreements"],"Canonical district not corroborated")
    require(t["record"]["admin_level"]=="5" and t["record"]["place_type"]=="administrative_boundary" and
            t["sourceEvidence"]["uniqueExactOpenSourceGeometryIds"]==[124] and
            d["matchedMemberWayIds"]==[754492375] and d["relationId"]==3577685 and
            754492375 in d["memberWayIds"] and not d["ownerPointCoveredByRelation"],
            "Invalid standalone source not confirmed")
    return {"artifact":t,"impact":v,"canonical":canonical[0],"sourceDistrictEvidence":g,
            "pinnedGeometry":{str(i):{str(gid):{"rawSha256":hash_bytes(raw.encode()).hexdigest(),"bounds":list(p.rtree[gid])}
                for gid,raw in p.raw[i].items()} for i in (2472,2554)}}


def apply(before, after, remove, retained_by_drop, version, new_version, confirmed_gurugram=False):
    """Only planned owners and their exact rings can be removed."""
    old=rows(before); gids={g for v in remove.values() for g in v}
    require(set(remove)<=old.keys() and len(gids)==sum(map(len,remove.values())),"Removal scope ambiguous")
    geometry={i:Counter((raw,*bounds) for raw,*bounds in before.execute(
        """SELECT geometry,min_lat,max_lat,min_lng,max_lng FROM place_geometry g
        JOIN place_geometry_rtree r ON g.id=r.id WHERE g.place_id=?""",(i,)))
        for i in set(remove)|set(retained_by_drop.values())}
    require(set(retained_by_drop)==set(remove)-({2472} if confirmed_gurugram else set()),
            "Removal has no explicit equivalent or confirmed artifact")
    for drop,keep in retained_by_drop.items():
        require(keep in old and keep not in remove and keep<drop and
                old[drop]["place_type"] in SETTLEMENT_TYPES and
                {k:v for k,v in old[drop].items() if k!="id"}=={k:v for k,v in old[keep].items() if k!="id"} and
                geometry[drop]==geometry[keep],"No retained identical representation")
    if confirmed_gurugram:
        require(remove.get(2472)==[124] and old[2472]["state_code"]=="IN-HR" and
                old[2472]["name"]=="Gurgaon" and old[2472]["admin_level"]=="5" and
                old[2472]["place_type"]=="administrative_boundary" and 2554 not in remove and
                old[2554]["name"]=="Gurugram", "Wrong verified artefact")
    after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
    with after:
        for i,owned in sorted(remove.items()):
            require([g for (g,) in after.execute("SELECT id FROM place_geometry WHERE place_id=? ORDER BY id",(i,))]==owned,
                    "Unexpected owned geometry")
            for gid in owned:
                require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Missing RTree entry")
                require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(gid,i)).rowcount==1,"Wrong geometry")
            require(after.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Wrong place")
        require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
            (str(new_version),str(version))).rowcount==1,"Version changed")
    integrity(after)
    require(after.execute(SCHEMA).fetchall()==before.execute(SCHEMA).fetchall(),"Schema changed")
    for typ,n,*_ in before.execute(SCHEMA):
        if typ!="table" or n in SHADOWS:continue
        expected=table(before,n)
        if n=="place":expected=[r for r in expected if r[0] not in remove]
        elif n in ("place_geometry","place_geometry_rtree"):expected=[r for r in expected if r[0] not in gids]
        elif n=="pack_meta":expected=[(k,str(new_version) if k=="pack_version" else v) for k,v in expected]
        require(expected==table(after,n),f"Unexpected logical change {n}")


def duplicate_plan(p, groups):
    remove={}; retained=[]
    for g in groups:
        # Recompare full SQLite field identity, exact geometry bytes and RTree
        # multisets on the actual staged (or published) archive.
        require(duplicate_evidence(g,p.rows,p.raw,p.rtree)==g,"Duplicate evidence changed")
        keep,drop=g["placeIds"]
        require(p.rows[keep]["place_type"] in SETTLEMENT_TYPES and keep<drop,"Wrong duplicate retention order")
        remove[drop]=list(g["geometryIdsByPlace"][str(drop)])
        retained.append(keep)
    return remove,retained


def stage(code, entry, version, base, scratch, dest, groups, hr_proof):
    with ExitStack() as stack:
        p=Pack(stack,scratch,base,entry)
        remove,retained=duplicate_plan(p,groups)
        retained_by_drop={g["placeIds"][1]:g["placeIds"][0] for g in groups}
        if code=="HR":
            require(hr_proof is not None and p.rows[2472]==hr_proof["artifact"]["record"] and
                    p.rows[2554]==hr_proof["canonical"]["record"] and set(p.raw[2472])=={124} and set(p.raw[2554])=={209} and
                    p.rows[2472]["place_type"]=="administrative_boundary" and p.rows[2472]["admin_level"]=="5",
                    "Staged Haryana district source differs")
            require({str(i):{str(gid):{"rawSha256":hash_bytes(raw.encode()).hexdigest(),"bounds":list(p.rtree[gid])}
                for gid,raw in p.raw[i].items()} for i in (2472,2554)}==hr_proof["pinnedGeometry"],
                    "Gurugram source geometry drift")
            remove[2472]=[124]
        require(len(remove)==COUNTS.get(code,0)+(code=="HR"),"Wrong removal count")
        old_invalid=geometry_inventory(p.conn,p.rows)[1]
        require(len(old_invalid)==INVALID[code],"Invalid ring baseline differs")
        db=dest/f"{code}.db"; baseline=scratch/f"{code}.db"; shutil.copyfile(baseline,db)
        checks=[]
        with closing(sqlite3.connect(db)) as after:
            apply(p.conn,after,remove,retained_by_drop,entry["version"],version,confirmed_gurugram=code=="HR")
            new=rows(after)
            new_invalid=geometry_inventory(after,new)[1]
            removed_rings={g for v in remove.values() for g in v}
            require(new_invalid==old_invalid-removed_rings and len(old_invalid-new_invalid)==int(code in {"BR","HR"}),
                    "Unexpected invalid ring change")
            require(all(i in new for i in retained),"Retained duplicate missing")
            coords={("retained:"+str(i),p.rows[i]["latitude"],p.rows[i]["longitude"]) for i in retained}
            if code=="HR": coords.add(("artifact",p.rows[2472]["latitude"],p.rows[2472]["longitude"]))
            coords|={("interior",*CONTROLS[code]),("outside",0.0,0.0)}
            for label,y,x in sorted(coords):
                a,b=winning_id(p.conn,y,x),winning_id(after,y,x)
                first,last=lookup(baseline,y,x).strip(),lookup(db,y,x).strip()
                require(a==b and first==last,f"Lookup regression {code}:{label}")
                if label=="outside":require(a is None,"Outside control failed")
                checks.append({"label":label,"latitude":y,"longitude":x,"winnerId":a,"before":first,"after":last})
            n=len(new); m=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                    "--expected-pack-id",code,"--expected-state-code","IN-"+code],check=True)
    archive=dest/f"{code}.db.gz"; gzip_deterministic(db,archive); require(gzip_matches(db,archive),"Gzip mismatch")
    updated=dict(entry,version=version,sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
    proof=dest/code/"duplicates-and-gurugram"; proof.mkdir(parents=True,exist_ok=False)
    write(proof/"changes.json",{"duplicateGroups":groups,"removedOwners":remove,"retainedEquivalentOwnerIds":retained,
                                 "gurugramEvidence":hr_proof if code=="HR" else None})
    write(proof/"coordinate-regressions.json",checks)
    qa={"entry":updated,"priorEntry":entry,"records":n,"geometryRows":m,"removedDuplicateRepresentations":len(retained),
        "removedFalseAdministrativeObjects":int(code=="HR"),"retainedEquivalentOwnerIds":retained,
        "invalidRingsBefore":len(old_invalid),"invalidRingsAfter":len(new_invalid),"coordinateRegressions":len(checks),
        "allOtherRowsAndRTreeUnchanged":True,"stateGateUnchanged":True,"resolverInputsEquivalentModuloIdenticalDuplicates":True,
        "geographicValidatorPassed":True,"gzipRoundTripPassed":True,
        "changesSha256":sha256(proof/"changes.json"),"coordinateReportSha256":sha256(proof/"coordinate-regressions.json")}
    write(proof/"qa.json",qa)
    print(f"PASS {code}: {len(retained)} exact duplicate representations, {int(code=='HR')} admin artifact, {len(checks)} checks",flush=True)
    return updated,qa


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","safety-review-dir","relation-details","state-replacement-review",
              "prior-candidate-dir","output-dir"):a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args(); require(not args.output_dir.exists(),"Choose fresh output directory")
    mp=args.release_dir/"manifest.json"; rp=args.source_review_dir/"india-residual-geometry-review.json"
    sp=args.safety_review_dir/"india-residual-removal-safety.json"
    cm=args.prior_candidate_dir/"manifest.json"; cq=args.prior_candidate_dir/"publication-review.json"
    require((sha256(mp),sha256(rp),sha256(sp),sha256(args.relation_details),sha256(args.state_replacement_review),sha256(cm),sha256(cq))==
            (MANIFEST,REPORT,SAFETY,DETAILS,STATE_REVIEW,PRIOR_MANIFEST,PRIOR_QA),"Wrong pinned inputs")
    report=read(rp); safety=read(sp); details=read(args.relation_details); state_review=read(args.state_replacement_review)
    groups=plans(report); original=read(mp); orig={e["id"]:e for e in original["packs"]}; prior={e["id"]:e for e in read(cm)["packs"]}
    earlier=read(cq); require(len(orig)==len(prior)==36 and orig.keys()==prior.keys() and
                             {k for k in orig if orig[k]!=prior[k]}==PRIOR_PACKS,"Prior candidate manifest differs")
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".residual-duplicate-stage-",dir=args.output_dir.parent) as tmp:
        root=Path(tmp); scratch=root/"before"; scratch.mkdir(); dest=root/"candidate"; dest.mkdir()
        orig_hr=root/"original-hr";orig_hr.mkdir()
        with ExitStack() as stack:
            p=Pack(stack,orig_hr,args.release_dir,orig["HR"])
            hr_proof=verify_gurugram(p,next(x for x in report["packs"] if x["packId"]=="HR"),safety,details,state_review,
                                     args.source_review_dir,args.safety_review_dir)
        updates={};qa={}
        for k in sorted(PRIOR_PACKS):
            require(earlier["packs"][k]["entry"]==prior[k],"Prior QA entry mismatch")
            f=args.prior_candidate_dir/f"{k}.db.gz"
            require(sha256(f)==prior[k]["sha256"] and f.stat().st_size==prior[k]["compressedBytes"],"Prior archive mismatch")
            shutil.copytree(args.prior_candidate_dir/k,dest/k)
            if k not in groups and k!="HR":shutil.copyfile(f,dest/f.name)
            updates[k]=prior[k]
        for k in sorted(set(groups)|{"HR"}):
            base=args.prior_candidate_dir if k in PRIOR_PACKS else args.release_dir
            updates[k],qa[k]=stage(k,prior[k],orig[k]["version"]+1,base,scratch,dest,groups.get(k,[]),hr_proof)
        new=dict(original,packs=[updates.get(e["id"],e) for e in original["packs"]])
        require(len(updates)==10 and {x["id"] for x,y in zip(new["packs"],original["packs"]) if x!=y}==set(updates),"Unexpected manifest scope")
        write(dest/"manifest.json",new)
        result={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PRIOR_MANIFEST,
                "priorCandidateQASha256":PRIOR_QA,"sourceReviewSha256":REPORT,"stateReplacementReviewSha256":STATE_REVIEW,
                "candidateManifestSha256":sha256(dest/"manifest.json"),"changedPackIds":sorted(updates),"unchangedPackCount":26,
                "removedDuplicateRepresentations":47,"removedFalseAdministrativeObjectsSinceBaseline":6,
                "invalidPolygonsEliminatedSinceBaseline":9,"genuineSettlementIdentityLoss":False,
                "entries":updates,"newPackQA":qa,"priorPackQA":earlier["packs"],"reviewOnly":True,"releasePublished":False,
                "note":"All 8 distinct coincident groups, 21 state rings and other unconfirmed candidates retained."}
        write(dest/"publication-review.json",result);require(sha256(mp)==MANIFEST,"Baseline changed")
        dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)

if __name__=="__main__": main()

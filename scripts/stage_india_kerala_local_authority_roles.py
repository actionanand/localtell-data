#!/usr/bin/env python3
"""Review the residual role/overlap ledger and stage corroborated KL role-only edits."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from datetime import datetime, timezone
import gzip
import itertools
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import integrity, read_db, require
from check_india_name_lookup import lookup
from review_india_residual_removal_safety import Pack
from review_india_remaining_source_names import identity
from stage_india_remaining_confirmed_names import REPORT
from stage_india_targeted_formatting import PREDECESSOR, read, write, verify_archive
from stage_uttarakhand_final_names import rows, winning_id
from state_tools import gzip_deterministic, gzip_matches, sha256
from test_locality_lookup import SETTLEMENT_TYPES

MANIFEST="b4a3ac1d2d9f23628db2649a20374419aaf718ba8320aab1b427040f28ccd880"
DISPOSITIONS="3ab4cb97dc4f410f05c0741d1b638063a697233d4361ae0d85757562da7d16ab"
DECISIONS="b98b3a54b305b81fa14efa4c01f2b716e066edb59fd18cd5095a0456e1c61126"
NAMES="5d84396a2fabb90c6787edf10cb9127dfd381bb13e5bb56ecab566c613fd404a"
PRIORITY="ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
REFERENCE="7a126ac5aed6c6fe8e95030a0f65d23c97f9642c0b5a22e8aa7753cb3f8ab89f"
ARTIFACT_QA="686330f4ae12450473b08ab1a4cc0a27c48cff7c256a60a811625f3b0c42a773"
PRIOR_REMOVED_ID=9361
PRIOR_REMOVED_RING=214
PRIOR_REMOVED_WAY=1338782420
PRIOR_REMOVED_NAME="Ward 12, Kokkur West, Alamkode Grama Panchayath, Malappuram District"
SOURCES=[
    "https://alamkodepanchayat.lsgkerala.gov.in/en/node/19",
    "https://alamkodepanchayat.lsgkerala.gov.in/en/page/elected-representatives",
    "https://nannammukkupanchayat.lsgkerala.gov.in/en/node/19",
    "https://nannammukkupanchayat.lsgkerala.gov.in/en/members-list",
    "https://wiki.openstreetmap.org/wiki/India/Administrative_Boundaries",
    "https://wiki.openstreetmap.org/wiki/India/Local_Government_Boundaries",
]
PARENTS={9364:("Alamkode Grama Panchayath, Malappuram District","5",21),
         9379:("Nannamukku Grama Panchayath","6",19)}
WARD_IDS=set(range(9356,9399))-set(PARENTS)
REVIEW_IDS=set(PARENTS)|WARD_IDS
LEVEL_FLAGS={"settlement_has_admin_level","unexpected_admin_level"}
SPATIAL_FLAGS={"overlapping_district_polygons","overlapping_sub_district_polygons",
               "district_polygon_disagreement","sub_district_polygon_disagreement"}
# These labels are clearly wards but their exact present names differ from the
# official roster. Preserve labels and geometries; role-only classification
# still requires parent containment and the existing parent/number inventory.
NAME_CONFLICTS={9367,9374,9378,9391,9392}


def parent_and_ward(i, record):
    if i in PARENTS:
        name,level,_=PARENTS[i]
        require((record["name"],record["admin_level"])==(name,level),"Panchayat identity differs")
        return i,None,"8"
    require(i in WARD_IDS and record["admin_level"]=="6","Wrong ward scope")
    parent=9364 if i<9379 else 9379
    m=re.match(r"^Ward\s+(\d+)(?:,|$)",record["name"])
    require(m is not None and 1<=int(m.group(1))<=PARENTS[parent][2],"Ward number not in official inventory")
    if parent==9364 and i!=9356:
        require("Alamkode Grama Panchayath, Malappuram District" in record["name"],"Alamkode ward identity differs")
    return parent,int(m.group(1)),"10"


def ledger(source,reference):
    refs={identity(r):r for r in reference["records"]}
    roles=[];spatial=[];overlaps=defaultdict(list)
    require(len(source["residualFlagLedger"])==579 and len(refs)==755,"Unexpected reviewed scope")
    for a in source["residualFlagLedger"]:
        k,i=identity(a);q=refs[k,i];r=a["record"];flags=set(a["flags"].get("hierarchyReview",[]))
        if flags&LEVEL_FLAGS:
            geom=q["ownedGeometryIds"]
            if r["place_type"]=="administrative_boundary":
                require(r["admin_level"] in {"7","8"} and geom,"Unexpected admin role")
                status="lower_local_administrative_level_not_a_schema_error"
            else:
                require(r["place_type"] in SETTLEMENT_TYPES,"Unexpected place type")
                status=("settlement_polygon_admin_level_not_used_for_lookup_priority" if geom else
                        "settlement_point_admin_level_not_used_for_lookup_priority")
            roles.append({"packId":k,"record":r,"geometryIds":geom,"roleDisposition":status,
                          "sourceRoleIndependentlyConfirmed":False,
                          "note":"Schema/lookup assessment only. No deletion, relabeling or geometry authority."})
        if flags&SPATIAL_FLAGS:
            actual=q["actualContainingAdminRecords"]
            s={"packId":k,"record":r,"referenceSubdistricts":q["referenceSubdistricts"],
                "storedOwnerIdsByLevel":{l:sorted({o["id"] for o in actual if o["admin_level"]==l and o["place_type"]=="administrative_boundary"}) for l in ("5","6")},
                "priorDisposition":a["priorDispositions"].get("spatialHierarchy"),
                "note":"Original containment evidence, not authorization to clip or reassign."}
            spatial.append(s)
            for l in ("5","6"):
                owners=tuple(sorted({(o["id"],o["name"]) for o in actual if o["admin_level"]==l and o["place_type"]=="administrative_boundary"}))
                if len(owners)>1:overlaps[(k,l,owners)].append(i)
    counts=Counter(x["roleDisposition"] for x in roles)
    require(len(roles)==281 and len(spatial)==251 and sorted(counts.values())==[25,108,148],"Residual flags differ")
    return {"roleCounts":dict(counts),"roleRecords":roles,"spatialRecords":spatial,
            "overlapGroups":[{"packId":k,"level":l,"owners":[{"id":i,"name":n} for i,n in owners],"affectedRecordIds":ids}
                             for (k,l,owners),ids in sorted(overlaps.items(),key=lambda x:(-len(x[1]),x[0]))],
            "specialRemainingOwnerCases":[["UP",5135,"non-district feature, source identity pending"],
                                         ["MH",34191,"Belagavi taluku in MH, cross-state geometry review"],
                                         ["JK",4712,"Hospital Premisis; lower-level role requires source evidence"],
                                         ["UP",5230,"16th Park View(GYC); lower-level role requires source evidence"]],
            "historicBhimRows":source["rajasthanReview"],
            "note":"No automatic resolution of the 251 geometric/reference flags, and no claim all 281 roles are official."}


def scope(priority):
    kl=next(p for p in priority["packs"] if p["packId"]=="KL")
    items={a["record"]["id"]:a for a in kl["adminCandidates"] if a["record"]["id"] in REVIEW_IDS}
    require(set(items)==REVIEW_IDS,"Wrong Kerala evidence scope")
    inventory=defaultdict(list)
    for i,a in items.items():
        r=a["record"];parent,num,level=parent_and_ward(i,r)
        require((r["place_type"],r["district"],r["sub_district"],r["state_code"])==
                ("administrative_boundary","Malappuram","Ponnani","IN-KL"),"Wrong local authority parent")
        require(not a["affectedHierarchyRows"] and len(a["geometryEvidence"])==1,"Unexpected stored hierarchy assignment")
        if num is not None:inventory[parent].append(num)
    require(sorted(inventory[9364])==sorted(list(range(1,22))+[10]) and
            sorted(inventory[9379])==list(range(1,20)),"Ward inventory differs")
    return items


def fraction_inside(a,b):
    return float(a.intersection(b).area/a.area) if a.area>0 else 0.0


def verify_prior_artifact(qa):
    """Verify the historical, already-staged deletion; do not authorize new removals."""
    require(qa["sourceManifestSha256"]==PREDECESSOR and
            qa["candidateManifestSha256"]=="f803108367dcdfc3e15a8f459d692bbd9b6ce64cd83d3c3d7f72d4b56ab395fc" and
            qa["reviewOnly"] and not qa["releasePublished"],"Wrong historical artifact QA")
    q=qa["packs"]["KL"]
    require(q["removedAdministrativePlaceIds"]==[PRIOR_REMOVED_ID] and
            q["removedGeometryIds"]==[PRIOR_REMOVED_RING] and
            q["invalidRingsBefore"]==12 and q["invalidRingsAfter"]==11 and
            not q["retainedAssignedSettlementIds"] and q["coordinateRegressions"]==3 and
            all(q[k] is True for k in (
                "allSettlementRowsAndGeometriesUnchanged","stateGateUnchanged",
                "otherLogicalRowsAndRTreeUnchanged","geographicValidatorPassed","gzipRoundTripPassed")),
            "Historical KL artifact safety evidence differs")


def reconcile_scope(p,items,artifact_qa):
    verify_prior_artifact(artifact_qa)
    require(set(items)==REVIEW_IDS,"Wrong historical owner inventory")
    missing=set(items)-p.rows.keys()
    require(missing=={PRIOR_REMOVED_ID},f"Unexpected missing historical KL owners: {sorted(missing)}")
    a=items[PRIOR_REMOVED_ID];r=a["record"]
    require(r["name"]==PRIOR_REMOVED_NAME and parent_and_ward(PRIOR_REMOVED_ID,r)==(9364,12,"10") and
            len(a["geometryEvidence"])==1 and a["geometryEvidence"][0]["geometryId"]==PRIOR_REMOVED_RING and
            a["geometryEvidence"][0]["polygonValid"] is False and not a["affectedHierarchyRows"] and
            not a["containedSettlementIds"] and not a["affectedSettlementIds"],
            "Prior artifact identity differs")
    require(not p.raw.get(PRIOR_REMOVED_ID) and PRIOR_REMOVED_RING not in p.rings and
            PRIOR_REMOVED_RING not in p.rtree and
            all(owner!=PRIOR_REMOVED_ID for owner,_ in p.rings.values()),
            "Previously removed KL artifact has residual geometry")
    return {i:a for i,a in items.items() if i!=PRIOR_REMOVED_ID}, {
        "record":r,"geometryIds":[PRIOR_REMOVED_RING],"parentId":9364,"wardNumber":12,
        "proposedLevel":None,"historicalOsmWayId":PRIOR_REMOVED_WAY,
        "priorArtifactReviewSha256":ARTIFACT_QA,"affectedSettlementIds":[],
        "disposition":"previously_removed_verified_open_way_artifact","changes":{},
        "note":"Earlier staged removal only; no ward deletion or restoration in this step."}


def evaluate(p,items,artifact_qa):
    from shapely.geometry import Point
    items,prior_decision=reconcile_scope(p,items,artifact_qa)
    plan={};decisions=[prior_decision]
    # Require existing authoritative district/taluk owners (not the civic objects).
    district={i for i in p.admin if p.rows[i]["admin_level"]=="5" and p.rows[i]["name"]=="Malappuram"}
    taluk={i for i in p.admin if p.rows[i]["admin_level"]=="6" and p.rows[i]["name"]=="Ponnani"}
    require(district and taluk and not (district|taluk)&REVIEW_IDS,"Missing canonical local revenue owners")
    areas={i:p.area({i}) for i in items}
    required={"5":district,"6":taluk}
    good_areas={l:p.area(ids) for l,ids in required.items()}
    for i,a in sorted(items.items()):
        r=a["record"];require(p.rows[i]==r,"Current KL record differs from reviewed identity")
        ids={g["geometryId"] for g in a["geometryEvidence"]}
        require(set(p.raw[i])==ids and areas[i].is_valid and areas[i].area>0,"KL geometry scope differs")
        parent,num,new=parent_and_ward(i,r);old=r["admin_level"]
        own=areas[i];pt=Point(r["longitude"],r["latitude"])
        candidate_hits=p.hits(r["latitude"],r["longitude"])
        parent_fraction=fraction_inside(own,areas[parent]); revenue_fraction=fraction_inside(own,good_areas[old])
        other_ward_fraction=fraction_inside(own,areas[9363]) if i==9356 else None
        # No fallback to approximate geometry editing. Keep questionable records.
        checks={"representativeInsideOwnAndParent":bool(own.covers(pt) and areas[parent].covers(pt)),
                "insideStateGate":bool(candidate_hits&p.canonical),
                "representativeInsideCorrectRevenueOwner":bool(candidate_hits&required[old]),
                "wardMostlyInsideNamedParent":parent_fraction>=0.98,
                "genericWardCorroboratedByNamedWardGeometry":i!=9356 or other_ward_fraction>=0.98}
        field={"5":"district","6":"sub_district"}[old]
        direct=[z["id"] for z in p.settlements if z[field]==r["name"]]
        checks["noSettlementAssignedToMisclassifiedName"]=not direct
        west,south,east,north=own.bounds
        affected=[];missing=[]
        for z in p.settlements:
            y,x=z["latitude"],z["longitude"]
            if not (south<=y<=north and west<=x<=east):continue
            if i not in (hits:=p.hits(y,x)):continue
            affected.append(z["id"])
            if not hits&required[old]: missing.append(z["id"])
        checks["allAffectedSettlementsRetainCorrectLevelCoverage"]=not missing
        ok=all(checks.values())
        if ok:plan[i]={"admin_level":new}
        decisions.append({"record":r,"geometryIds":sorted(ids),"parentId":parent,"wardNumber":num,
                          "proposedLevel":new,"parentAreaFraction":parent_fraction,
                          "existingRevenueAreaFraction":revenue_fraction,
                          "genericWardOverlapFraction":other_ward_fraction,"checks":checks,
                          "affectedSettlementIds":affected,"missingCorrectRevenueCoverageIds":missing,
                          "directAssignmentIds":direct,"nameVariantOrConflictRetained":i in NAME_CONFLICTS,
                          "disposition":"verified_role_metadata_only" if ok else "preserve_pending_coverage_or_identity",
                          "changes":plan.get(i,{})})
    return plan,decisions


def verify_logical(before,after,plan):
    sql="SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    schema=before.execute(sql).fetchall()
    require(schema==after.execute(sql).fetchall(),"Schema changed")
    sentinel=object()
    for kind,t,_,_ in schema:
        if kind!="table":continue
        tname='"'+t.replace('"','""')+'"'
        cols=[r[1] for r in before.execute(f"PRAGMA table_info({tname})")]
        query=f"SELECT * FROM {tname} ORDER BY "+",".join(str(i+1) for i in range(len(cols)))
        for a,b in itertools.zip_longest(before.execute(query),after.execute(query),fillvalue=sentinel):
            require(a is not sentinel and b is not sentinel,"Unexpected row count change")
            expected=list(a)
            if t=="place" and a[cols.index("id")] in plan:
                i=a[cols.index("id")];rec=dict(zip(cols,a));_,_,level=parent_and_ward(i,rec)
                require(plan[i]=={"admin_level":level},"Unapproved field or level")
                expected[cols.index("admin_level")]=level
            require(tuple(expected)==b,"Unexpected logical data change: "+t)


def stage(p,plan,decisions,root,dest):
    before=root/"KL.db";after=root/"KL-after.db"
    shutil.copyfile(before,after)
    with closing(sqlite3.connect(after)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        with c:
            for i,v in plan.items():
                require(c.execute("UPDATE place SET admin_level=? WHERE id=? AND admin_level=?",
                        (v["admin_level"],i,p.rows[i]["admin_level"])).rowcount==1,"Unexpected update")
        integrity(c);verify_logical(p.conn,c,plan)
        changes=[]
        # Admin levels are not used for settlement rankings, and no level-4
        # state owner changes. Confirm lookup winners and output at all changed
        # owners plus every affected settlement.
        points=set(plan)
        for e in decisions:
            if e["record"]["id"] in plan:points.update(e["affectedSettlementIds"])
        for i in sorted(points):
            y,x=p.rows[i]["latitude"],p.rows[i]["longitude"]
            w=winning_id(p.conn,y,x)
            require(w==winning_id(c,y,x) and lookup(before,y,x)==lookup(after,y,x),"Unexpected lookup change")
            changes.append({"placeId":i,"latitude":y,"longitude":x,"winnerId":w})
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(after),
                    "--expected-pack-id","KL","--expected-state-code","IN-KL"],check=True)
    archive=dest/"KL.db.gz";gzip_deterministic(after,archive)
    require(gzip_matches(after,archive),"Gzip round trip failed")
    entry=dict(p.entry,sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=after.stat().st_size)
    return entry,changes


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ("release-dir","prior-candidate-dir","source-review","reference-review","priority-evidence","artifact-review","output-dir"):
        ap.add_argument("--"+k,type=Path,required=True)
    a=ap.parse_args();c=a.prior_candidate_dir
    require(not a.output_dir.exists(),"Choose fresh output directory")
    inputs=[a.release_dir/"manifest.json",c/"manifest.json",c/"targeted-dispositions.json",
            c/"remaining-source-name-decisions.json",c/"remaining-name-review.json",
            a.source_review,a.reference_review,a.priority_evidence,a.artifact_review]
    require(tuple(map(sha256,inputs))==(PREDECESSOR,MANIFEST,DISPOSITIONS,DECISIONS,NAMES,REPORT,REFERENCE,PRIORITY,ARTIFACT_QA),
            "Wrong pinned input")
    m=read(inputs[1]); base={e["id"]:e for e in read(inputs[0])["packs"]}
    entries={e["id"]:e for e in m["packs"]}; prev=read(c/"publication-review.json")
    updated={k for k in entries if entries[k]!=base[k]}
    require(len(entries)==len(base)==36 and entries.keys()==base.keys() and len(updated)==28 and
            updated==set(prev["changedPackIds"]) and prev["candidateManifestSha256"]==MANIFEST and "KL" in updated and
            entries["KL"]["version"]==base["KL"]["version"]+1 and not prev["releasePublished"],"Wrong cumulative bundle")
    report=ledger(read(a.source_review),read(a.reference_review))
    items=scope(read(a.priority_evidence))
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".kl-local-roles-") as temp:
        root=Path(temp);out=root/"candidate";out.mkdir()
        for k,e in entries.items():verify_archive((c if k in updated else a.release_dir)/f"{k}.db.gz",e)
        with ExitStack() as stack:
            p=Pack(stack,root,c,entries["KL"])
            plan,decisions=evaluate(p,items,read(a.artifact_review))
            if plan:
                entry,reg=stage(p,plan,decisions,root,out)
            else:
                entry,reg=entries["KL"],[];shutil.copyfile(c/"KL.db.gz",out/"KL.db.gz")
            count=len(p.rows);geom=len(p.rings)
        for k in sorted(updated-{"KL"}):shutil.copyfile(c/f"{k}.db.gz",out/f"{k}.db.gz")
        m["packs"]=[entry if e["id"]=="KL" else e for e in m["packs"]]
        m["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(out/"manifest.json",m)
        for name in ("targeted-dispositions.json","remaining-source-name-decisions.json","remaining-name-review.json"):
            shutil.copyfile(c/name,out/name)
        report["keralaRoleDecisions"]=decisions
        report["referenceSources"]=SOURCES
        report["sourceManifestSha256"]=MANIFEST
        report["priorArtifactReviewSha256"]=ARTIFACT_QA
        report["authorizedRemovals"]=0
        write(out/"hierarchy-role-review.json",report)
        write(out/"coordinate-regressions.json",reg)
        qa={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":MANIFEST,
            "priorQASha256":sha256(c/"publication-review.json"),"candidateManifestSha256":sha256(out/"manifest.json"),
            "changedPackIds":sorted(updated),"unchangedPackCount":36-len(updated),
            "followupChangedPackIds":["KL"] if plan else [],"followupChangedRecords":len(plan),
            "gramPanchayatRolesCorrected":len(set(plan)&set(PARENTS)),
            "wardRolesCorrected":len(set(plan)&WARD_IDS),"localRoleCasesPreserved":len(decisions)-1-len(plan),
            "historicalLocalAuthorityOwners":len(decisions),"reviewedLocalAuthorityOwners":len(decisions)-1,
            "previouslyRemovedLocalAuthorityOwnerIds":[PRIOR_REMOVED_ID],
            "priorArtifactReviewSha256":ARTIFACT_QA,"remainingHistoricBhimRows":22,
            "priorRoleFlagCount":len(report["roleRecords"]),"priorSpatialFlagCount":len(report["spatialRecords"]),
            "overlapGroupCount":len(report["overlapGroups"]),"records":count,"geometryRows":geom,
            "coordinateRegressions":len(reg),"hierarchyRoleReviewSha256":sha256(out/"hierarchy-role-review.json"),
            "coordinateReportSha256":sha256(out/"coordinate-regressions.json"),
            "removedRecords":0,"allOtherRowsSchemaGeometryAndRTreeUnchanged":True,
            "settlementCoordinatesUnchanged":True,"allNamesUnchanged":True,
            "geographicValidatorPassed":bool(plan),"referenceSources":SOURCES,
            "entry":entry,"entries":{k:entry if k=="KL" else entries[k] for k in sorted(updated)},
            "reviewOnly":True,"releasePublished":False,"releaseReady":False,
            "note":"Role-only correction; official civic identities, not certified ward boundaries. Failed local coverage/identity checks preserved. Other overlapping geographic references and unverified roles remain documented."}
        write(out/"publication-review.json",qa);out.rename(a.output_dir)
    print(json.dumps({k:v for k,v in qa.items() if k not in ("entries",)},indent=2,ensure_ascii=False))

if __name__=="__main__":main()

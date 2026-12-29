#!/usr/bin/env python3
"""Stage six corroborated Narbal memberships and one checked civic representative."""
import argparse
from collections import defaultdict
from contextlib import ExitStack, closing
from datetime import datetime, timezone
import itertools
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, integrity
from check_india_name_lookup import lookup
from review_india_residual_removal_safety import Pack, SOI
from stage_india_targeted_formatting import PREDECESSOR, read, write, verify_archive
from stage_uttarakhand_final_names import rows, winning_id, expected_lookup
from state_tools import sha256, gzip_deterministic, gzip_matches

MANIFEST="7c55bde0705dec7ced844b94d9fba9393161e32eaf57309a41e781d408d75eac"
QA="1b8dacf958f25d6588b07282b8bc33dc7cb624cae56aaca6bba4a00e9d763e65"
EVIDENCE="f27b2c9fef903a65219cf2ab60b07923302693e74a76ff9f5ff0de0b80ba60b0"
ROLE="dbea307954f654ec04067447bdd20fbff868e028c812a9c697981b3daf9538e2"
REFERENCE="7a126ac5aed6c6fe8e95030a0f65d23c97f9642c0b5a22e8aa7753cb3f8ab89f"
NARBAL_DOC="https://cdn.s3waas.gov.in/s31141938ba2c2b13f5505d7c424ebae5f/uploads/2023/01/2023010755.pdf"
NARBAL_ROSTER="https://lgdirectory.gov.in/downloadDirectory.do"
NARBAL_TEHSILS="https://budgam.nic.in/tehsil/"
# Existing exact local IDs, current LGD village codes, documented revenue names.
# Nar Bal and Narbal are the same normalized name; preserve source spelling.
NARBAL={686:("kawoosa Khalisa","425","Kawoosa Khalisa"),
        3974:("Narbal","421","Nar Bal"),
        4210:("Yarigund","423","Yarigund"),
        4212:("Chewa","629","Chewa"),
        4513:("Gund I Khalil","422","Gund I Khalil"),
        4642:("Kawoosa Khalisa","425","Kawoosa Khalisa")}
WARD=9375
WARD_NAME="Ward 18, Changaramkulam Town, Alamkode Grama Panchayath, Malappuram District"
SPECIAL={"JK":{4712:"Hospital Premisis"},"UP":{5135:"Security Men Path Way",5230:"16th Park View(GYC)"},
         "MH":{34191:"Belagavi taluku"}}
SPATIAL={"overlapping_district_polygons","overlapping_sub_district_polygons",
         "district_polygon_disagreement","sub_district_polygon_disagreement"}


def norm(s):
    return "".join(c for c in s.casefold() if c.isalnum())


def overlap_groups(evidence):
    g=defaultdict(list)
    for a in evidence["rows"]:
        r=a["record"]
        if r["place_type"]=="administrative_boundary": continue
        flags=a["flags"].get("hierarchyReview",[])
        for l,field in (("5","district"),("6","sub_district")):
            if "overlapping_"+field+"_polygons" not in flags:continue
            owners=tuple(sorted({(z["id"],z["name"]) for z in a["containingAdministrativePolygons"] if z["level"]==l}))
            require(len(owners)>1,"Overlap flag lacks distinct owners")
            g[a["packId"],l,owners].append(r["id"])
    return [{"packId":p,"level":l,"owners":[{"id":i,"name":n} for i,n in o],"affectedRecordIds":sorted(ids)}
            for (p,l,o),ids in sorted(g.items(),key=lambda x:(-len(x[1]),x[0]))]


def narbal_plan(p,evidence,reference):
    e={a["record"]["id"]:a for a in evidence["rows"] if a["packId"]=="JK"}
    ref={a["record"]["id"]:a for a in reference["records"] if a["packId"]=="JK"}
    for i,n in ((4687,"Narbal Tehsil"),(4801,"Beerwah Tehsil"),(4736,"Budgam")):
        require(p.rows[i]["name"]==n and p.rows[i]["place_type"]=="administrative_boundary" and
                p.rows[i]["admin_level"]==("5" if i==4736 else "6") and p.raw[i],"Narbal owner identity differs")
    group={};details=[]
    for i,(name,vc,official) in sorted(NARBAL.items()):
        a=e[i];q=ref[i];r=a["record"]
        require(r==q["record"]==p.rows[i] and r["name"]==name and
                r["state_code"]=="IN-JK" and r["place_type"] in ("village","town","neighbourhood") and
                r["district"]=="Budgam" and r["sub_district"]=="Beerwah Tehsil" and r["admin_level"] is None,
                "Narbal settlement identity differs")
        require(set(p.raw[i])==set(q["ownedGeometryIds"]) and
                {x["id"] for x in a["containingAdministrativePolygons"]}>={4687,4801,4736} and
                q["referenceSubdistricts"] and all(x["district"]=="Budgam" and x["subdistrict"]=="Beerwah"
                                                   for x in q["referenceSubdistricts"]),"Narbal prior evidence differs")
        matches=[v for n in q.get("lgdNameEvidence",[]) for v in n["matches"]
                 if v["district_name"]=="Budgam"]
        require(len(matches)==1 and matches[0]["village_code"]==vc and
                matches[0]["subdistrict_code"]=="6813" and matches[0]["subdistrict_name"]=="Narbal" and
                matches[0]["state_name"]=="Jammu And Kashmir" and
                norm(matches[0]["village_name"])==norm(official)==norm(name),"Uncorroborated official village identity")
        hits=p.hits(r["latitude"],r["longitude"])
        require({4687,4801,4736}<=hits and bool(hits&p.canonical),"Current Narbal containment differs")
        group[i]={"sub_district":"Narbal Tehsil"}
        details.append({"record":r,"changes":group[i],"lgdVillage":matches[0],
                        "containingAdminIds":sorted(hits&p.admin),
                        "source":NARBAL_DOC,"sourceSection":"Rural land rates, 8. Tehsil Narbal, printed pages 34–35",
                        "note":"LGD current roster and documented revenue membership; geometry conflict retained."})
    return group,details


def polygon_parts(g):
    if g.geom_type=="Polygon":return [g] if not g.is_empty and g.area>0 else []
    if g.geom_type in ("MultiPolygon","GeometryCollection"):return [p for c in g.geoms for p in polygon_parts(c)]
    return []


def ward_plan(p,role,soi):
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    cases=[z for z in role["keralaRoleDecisions"] if z["disposition"]=="preserve_pending_coverage_or_identity"]
    require(len(cases)==1,"Unexpected preserved Kerala scope")
    q=cases[0];r=q["record"]
    require(r==p.rows[WARD] and r["id"]==WARD and r["name"]==WARD_NAME and r["admin_level"]=="6" and
            q["geometryIds"]==[228] and set(p.raw[WARD])=={228} and q["parentId"]==9364 and
            q["wardNumber"]==18 and q["affectedSettlementIds"]==[1440] and not q["directAssignmentIds"] and
            {k for k,v in q["checks"].items() if not v}=={"representativeInsideOwnAndParent"},
            "Wrong ward evidence")
    require(p.rows[9364]["name"]=="Alamkode Grama Panchayath, Malappuram District" and
            p.rows[9364]["admin_level"]=="8" and p.rows[9364]["place_type"]=="administrative_boundary",
            "Wrong current civic parent")
    d={i for i in p.admin if p.rows[i]["admin_level"]=="5" and p.rows[i]["name"]=="Malappuram"}
    t={i for i in p.admin if p.rows[i]["admin_level"]=="6" and p.rows[i]["name"]=="Ponnani"}
    require(d and t and p.canonical,"Missing revenue/state parents")
    own=p.area({WARD});parent=p.area({9364});old=Point(r["longitude"],r["latitude"])
    # A valid existing boundary is required, not merely a repaired parity area.
    require(Polygon([(x,y) for y,x in p.rings[228][1]]).is_valid and own.is_valid and
            own.area>0 and parent.is_valid and own.intersection(parent).area/own.area>=0.98 and
            not (own.covers(old) and parent.covers(old)),"Ward geometry/representative differs")
    oldhits=p.hits(old.y,old.x)
    require(oldhits&p.canonical and oldhits&t and oldhits&d,"Old point lacks revenue/state corroboration")
    affected=[];missing=[]
    for z in p.settlements:
        y,x=z["latitude"],z["longitude"]
        if not own.covers(Point(x,y)):continue
        hits=p.hits(y,x)
        if WARD in hits:
            affected.append(z["id"])
            if not hits&t or not hits&d:missing.append(z["id"])
    require(sorted(affected)==[1440] and not missing and not any(z["sub_district"]==r["name"] for z in p.settlements),
            "Ward settlement coverage differs")
    common=own.intersection(parent).intersection(p.area(d)).intersection(p.area(t)).intersection(p.area(p.canonical)).intersection(soi)
    parts=polygon_parts(common)
    detail={"record":r,"oldInsideOwn":own.covers(old),"oldInsideParent":parent.covers(old),
            "affectedSettlementIds":affected,"sourceGeometryIds":[228],"parentId":9364,
            "candidateRepresentative":None,"changes":{}}
    if not parts:
        detail["disposition"]="retain_no_common_interior";return {},[detail]
    poly=max(parts,key=lambda z:z.area);pt=poly.representative_point();hits=p.hits(pt.y,pt.x)
    if not ({WARD,9364}<=hits and hits&d and hits&t and hits&p.canonical and
            all(z.contains(pt) for z in (own,parent,p.area(d),p.area(t),p.area(p.canonical),soi))):
        detail["disposition"]="retain_interior_check_failed";return {},[detail]
    change={"admin_level":"10","latitude":pt.y,"longitude":pt.x}
    detail.update(candidateRepresentative={"latitude":pt.y,"longitude":pt.x,"containingAdminIds":sorted(hits&p.admin)},
                  changes=change,disposition="administrative_representative_and_role_only")
    return {WARD:change},[detail]


def allowed(k,i,change,old):
    if k=="JK":
        require(i in NARBAL and old["sub_district"]=="Beerwah Tehsil" and
                change=={"sub_district":"Narbal Tehsil"} and old["place_type"]!="administrative_boundary","Unapproved JK field")
    else:
        require(k=="KL" and i==WARD and old["name"]==WARD_NAME and old["place_type"]=="administrative_boundary" and
                set(change)=={"admin_level","latitude","longitude"} and change["admin_level"]=="10" and
                old["admin_level"]=="6" and -90<=change["latitude"]<=90 and -180<=change["longitude"]<=180,
                "Unapproved KL field")


def verify_logical(before,after,k,group):
    sql="SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    schema=before.execute(sql).fetchall()
    require(schema==after.execute(sql).fetchall(),"Schema changed")
    sentinel=object()
    for kind,t,_,_ in schema:
        if kind!="table":continue
        ident='"'+t.replace('"','""')+'"'
        cols=[r[1] for r in before.execute(f"PRAGMA table_info({ident})")]
        query=f"SELECT * FROM {ident} ORDER BY "+",".join(str(i+1) for i in range(len(cols)))
        for a,b in itertools.zip_longest(before.execute(query),after.execute(query),fillvalue=sentinel):
            require(a is not sentinel and b is not sentinel,"Unexpected row count change")
            expected=list(a)
            if t=="place" and a[cols.index("id")] in group:
                i=a[cols.index("id")];allowed(k,i,group[i],dict(zip(cols,a)))
                for f,v in group[i].items():expected[cols.index(f)]=v
            require(tuple(expected)==b,"Unexpected logical data change: "+t)


def stage(p,group,root,dest):
    k=p.code;before=root/f"{k}.db";after=root/f"{k}-after.db"
    shutil.copyfile(before,after)
    with closing(sqlite3.connect(after)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            for i,v in group.items():
                allowed(k,i,v,p.rows[i])
                require(conn.execute("UPDATE place SET "+",".join(f"{f}=?" for f in v)+" WHERE id=?",
                        (*v.values(),i)).rowcount==1,"Update failed")
        integrity(conn);verify_logical(p.conn,conn,k,group)
        actual=rows(conn);require(actual=={i:dict(r,**group.get(i,{})) for i,r in p.rows.items()},"Unexpected rows")
        # Same lookup geometry and winning IDs. At each changed settlement,
        # the only permitted display-output difference is its new membership.
        points={(p.rows[i]["latitude"],p.rows[i]["longitude"]) for i in group}
        if k=="KL":
            points.add((actual[WARD]["latitude"],actual[WARD]["longitude"]))
            points.add((p.rows[1440]["latitude"],p.rows[1440]["longitude"]))
        # Also inspect every changed settlement polygon's interior point.
        if k=="JK":
            for i in group:
                if p.raw[i]:
                    pt=p.area({i}).representative_point();points.add((pt.y,pt.x))
        checks=[]
        for y,x in sorted(points):
            w=winning_id(p.conn,y,x)
            require(w==winning_id(conn,y,x),"Unexpected winner change")
            old=lookup(before,y,x).strip();new=lookup(after,y,x).strip()
            require(new==expected_lookup(old,w,actual),"Unexpected lookup output")
            checks.append({"latitude":y,"longitude":x,"winnerId":w,"before":old,"after":new})
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(after),
                    "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
    arc=dest/f"{k}.db.gz";gzip_deterministic(after,arc)
    require(gzip_matches(after,arc),"Gzip round trip failed")
    return dict(p.entry,sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=after.stat().st_size),checks


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for k in ("release-dir","prior-candidate-dir","evidence","role-review","reference-review","soi-states","output-dir"):
        a.add_argument("--"+k,type=Path,required=True)
    a=a.parse_args();c=a.prior_candidate_dir
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    paths=[a.release_dir/"manifest.json",c/"manifest.json",c/"publication-review.json",
           a.evidence,a.role_review,a.reference_review,a.soi_states]
    require(tuple(map(sha256,paths))==(PREDECESSOR,MANIFEST,QA,EVIDENCE,ROLE,REFERENCE,SOI),"Wrong pinned input")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    m=read(paths[1]);base={e["id"]:e for e in read(paths[0])["packs"]}
    entries={e["id"]:e for e in m["packs"]};prior=read(paths[2])
    changed={k for k in entries if entries[k]!=base[k]}
    require(len(entries)==len(base)==36 and set(entries)==set(base) and len(changed)==28 and
            changed==set(prior["changedPackIds"]) and {"JK","KL"}<=changed and not prior["releasePublished"],
            "Wrong cumulative candidate")
    for k,e in entries.items():verify_archive((c if k in changed else a.release_dir)/f"{k}.db.gz",e)
    evidence=read(a.evidence);role=read(a.role_review);ref=read(a.reference_review)
    groups=overlap_groups(evidence)
    require(len(groups)==62 and len(groups[0]["affectedRecordIds"])==46 and len(groups[1]["affectedRecordIds"])==37,
            "Current overlap scope differs")
    require(evidence["sourceManifestSha256"]==MANIFEST and len(evidence["rows"])==613 and not evidence["coverageOutsideState"],
            "Wrong current evidence")
    soi=reference_for(feature_list(a.soi_states),"Kerala")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".narbal-ward-") as td:
        root=Path(td);out=root/"candidate";out.mkdir();details={};regs={};counts={};updates=dict(entries)
        for k in ("JK","KL"):
            with ExitStack() as stack:
                p=Pack(stack,root,c,entries[k])
                plan,details[k]=(narbal_plan(p,evidence,ref) if k=="JK" else ward_plan(p,role,soi))
                counts[k]=len(plan)
                if plan:updates[k],regs[k]=stage(p,plan,root,out)
                else:shutil.copyfile(c/f"{k}.db.gz",out/f"{k}.db.gz");regs[k]=[]
                print(f"PASS {k}: {counts[k]} reviewed changes; {len(regs[k])} lookup checks",flush=True)
        for k in sorted(changed-{"JK","KL"}):shutil.copyfile(c/f"{k}.db.gz",out/f"{k}.db.gz")
        m["packs"]=[updates[e["id"]] for e in m["packs"]]
        m["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(out/"manifest.json",m)
        for n in ("targeted-dispositions.json","remaining-source-name-decisions.json","remaining-name-review.json","hierarchy-role-review.json"):
            shutil.copyfile(c/n,out/n)
        write(out/"narbal-ward-changes.json",details);write(out/"coordinate-regressions.json",regs)
        qa={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":MANIFEST,"priorQASha256":QA,
            "candidateManifestSha256":sha256(out/"manifest.json"),"changedPackIds":sorted(changed),
            "unchangedPackCount":36-len(changed),"followupChangedPackIds":[k for k,n in counts.items() if n],
            "followupChangedRecords":sum(counts.values()),"narbalMembershipChanges":counts["JK"],
            "keralaAdministrativeRepresentativeChanges":counts["KL"],"otherNarbalOverlapRecordsPreserved":31,
            "remainingRecordRemovals":0,"settlementCoordinatesUnchanged":True,"allNamesUnchanged":True,
            "schemaAllGeometriesAndRTreeUnchanged":True,"coordinateRegressions":sum(map(len,regs.values())),
            "reviewInputSha256":EVIDENCE,"roleReviewSha256":ROLE,"referenceReviewSha256":REFERENCE,
            "changesReportSha256":sha256(out/"narbal-ward-changes.json"),
            "coordinateReportSha256":sha256(out/"coordinate-regressions.json"),"referenceSources":[NARBAL_DOC,NARBAL_ROSTER,NARBAL_TEHSILS],
            "entries":{k:updates[k] for k in sorted(changed)},
            "reviewOnly":True,"releasePublished":False,"releaseReady":False,
            "note":"No polygon edits. Narbal/Beerwah geometric overlap remains. The Kerala representative correction applies only after successful own, civic, revenue, state and SOI interior checks."}
        write(out/"publication-review.json",qa);out.rename(a.output_dir)
    print(json.dumps({k:v for k,v in qa.items() if k!="entries"},indent=2))

if __name__=="__main__":main()

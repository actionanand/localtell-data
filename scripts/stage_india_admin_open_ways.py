#!/usr/bin/env python3
"""Stage 45 evidence-matched false administrative area objects in ten India packs."""
import argparse
from collections import defaultdict, Counter
from contextlib import closing
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from check_india_display_scripts import matching_archive
from check_india_name_lookup import lookup
from review_india_admin_source_ways import (MANIFEST, PRIORITY, EXPECTED, read, write,
    inspect, classify_sources, impacts, ring_fingerprint)
from screen_india_packs import get_hits, norm, Polygon, prep
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS, winning_id
from state_tools import sha256, gzip_matches, gzip_deterministic
from test_locality_lookup import parse_ring

REPORT = "edaa14f8a9cc07223f78e4812c5f2d9281b2d66e7e12f706f6381814f57ac3d4"
# Reviewed place id -> (geometry id, exact current OSM way id).
REMOVE = {
    "AP": {36564:(37,735042823),36602:(75,1302738325),36603:(76,1302738326),36604:(77,1302738327),36605:(78,1302738328)},
    "GJ": {3716:(232,1235827679),3717:(233,1235827681)},
    "HP": {14424:(56,718975591),14452:(84,1237729717),14453:(85,1237729718),
           14454:(86,1237729719),14455:(87,1237729720),14456:(88,1237729721),
           14457:(89,1237729722),14458:(90,1237729723),14459:(91,1237729724),
           14460:(92,1237729725),14461:(93,1237729726),14462:(94,1237729727)},
    "KA": {25229:(33,284308014)},
    "KL": {9161:(14,281937936),9187:(40,732409186),9214:(67,827910127),
           9215:(68,832918671),9217:(70,833951818),9218:(71,833962051),
           9219:(72,833970596),9220:(73,835273076),9221:(74,835273082),
           9223:(76,835773572),9224:(77,835773574),9225:(78,835773578),9231:(84,848548678)},
    "ML": {362:(1,150469481),366:(5,751308548)},
    "MN": {1546:(3,687019704),1547:(4,728855914),1551:(8,1410089546)},
    "PB": {7927:(247,1237224220)},
    "TN": {21921:(70,135170337),22153:(302,746746956),22155:(304,747831307),22156:(305,747831313)},
    "WB": {4821:(48,751563120),4822:(49,752701472)},
}
# Same-name complete district objects must survive. No shape replacements.
CANONICAL = {"AP":37300,"GJ":3778,"KL":9413,"ML":372,"TN":22378}
COUNTS = { # invalid removed, assignment/containment rows, removed hits, district overlap resolutions, subdistrict overlap resolutions
    "AP":(3,655,6,6,0),"GJ":(2,1,1,1,0),"HP":(10,16,16,16,0),
    "KA":(0,11,11,0,11),"KL":(6,760,1,1,0),"ML":(1,9,0,0,0),
    "MN":(3,6,6,6,0),"PB":(0,11,11,11,0),"TN":(2,1521,9,6,0),"WB":(1,0,0,0,0),
}
CONTROLS = {
    "AP":(16.5062,80.6480),"GJ":(23.0225,72.5714),"HP":(31.1048,77.1734),
    "KA":(12.9716,77.5946),"KL":(8.5241,76.9366),"ML":(25.5788,91.8933),
    "MN":(24.8170,93.9368),"PB":(30.9010,75.8573),"TN":(13.0827,80.2707),
    "WB":(22.5726,88.3639),
}


def verified_plan(path):
    require(sha256(path)==REPORT,"Wrong exact reviewed source-way report")
    report=read(path)
    require((report["manifestSha256"],report["priorityEvidenceSha256"])==(MANIFEST,PRIORITY)
            and report["reviewOnly"] and not report["databaseModified"] and not report["releasePublished"]
            and not report["sourceErrors"] and (report["packCount"],report["previousCandidateCount"],
            report["absentCandidateCount"],report["fullyMatchedOpenSourceOwnerCount"],report["affectedSettlementCount"])
            ==(15,67,8,45,2990),"Wrong reviewed scope")
    packs={p["packId"]:p for p in report["packs"]}
    require({k:len(v["candidates"]) for k,v in packs.items()}==EXPECTED,"Report candidates differ")
    plan={}
    for k,p in packs.items():
        accepted={v["placeId"]:v for v in p["candidates"] if
                  v.get("sourceEvidence",{}).get("allOwnedRingsUniqueOpenSourceMatches")}
        expected=REMOVE.get(k,{})
        require(set(accepted)==set(expected) and len(accepted)==p["fullyMatchedOpenSourceOwnerCount"],
                f"Unexpected accepted objects {k}")
        if not expected: continue
        for i,(gid,wid) in expected.items():
            v=accepted[i]; r=v["record"]; g=v["geometryEvidence"]; e=v["sourceEvidence"]
            require(r["id"]==i and r["place_type"]=="administrative_boundary" and
                    r["admin_level"] in ("5","6") and len(g)==1 and g[0]["geometryId"]==gid
                    and e["uniqueExactOpenSourceGeometryIds"]==[gid],"Unsupported removal")
            matches=e["ringMatches"][str(gid)]
            require(len(matches)==1 and matches[0]["osmId"]==wid and matches[0]["openGeometry"] is True
                    and matches[0]["completeGeometry"] and matches[0]["tags"]["boundary"]=="administrative"
                    and matches[0]["tags"]["admin_level"]==r["admin_level"],"Open source identity differs")
        require(sum(not v["geometryEvidence"][0]["polygonValid"] for v in accepted.values())==COUNTS[k][0],
                "Invalid removal scope differs")
        require(len(p["affectedSettlements"])==p["affectedSettlementCount"]==COUNTS[k][1],"Affected row count differs")
        plan[k]=p
    require(set(plan)==set(REMOVE) and sum(map(len,REMOVE.values()))==45,"Incomplete approved plan")
    return plan


def check_raw(p, review_dir):
    k=p["packId"]; path=review_dir/f"{k}-osm.json"
    require(sha256(path)==p["osmResponseSha256"],f"Wrong raw OSM response {k}")
    d=read(path)
    require(not d.get("remark") and isinstance(d.get("elements"),list)
            and d.get("osm3s",{}).get("timestamp_osm_base")==p["osmBaseTimestamp"],
            f"Incomplete or mismatched OSM evidence {k}")
    return d["elements"]


def preflight(before, entry, report, elements):
    k=entry["id"]
    # Inspect again using the exact pinned current archive, not historic IDs alone.
    prior=[{"record":c["priorRecord"],"reason":c["reason"],
            "geometryEvidence":[{"geometryId":g} for g in c["priorGeometryIds"]]}
           for c in report["candidates"]]
    items,old,owned,geoms=inspect(before,k,entry,prior)
    for item in items:
        if item["status"]=="retained_for_source_review":
            item["sourceEvidence"]=classify_sources(item["record"],owned[item["placeId"]],elements)
    require(items==report["candidates"],f"Current source proof differs from reviewed report {k}")
    evidence=impacts(before,old,geoms,items)
    require(evidence==report["affectedSettlements"],f"Current impact evidence differs {k}")
    if k in CANONICAL:
        require(CANONICAL[k] in old and old[CANONICAL[k]]["admin_level"]=="5" and
                CANONICAL[k] not in REMOVE[k] and bool(owned[CANONICAL[k]]),"Canonical district missing")
    return old,geoms,evidence


def apply_deletions(before, after, remove, version):
    ids=set(remove); gids={g for g,w in remove.values()}
    after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
    with after:
        for i,(gid,_) in sorted(remove.items()):
            require(after.execute("SELECT id FROM place_geometry WHERE place_id=?",(i,)).fetchall()==[(gid,)],
                    "Unexpected additional rings")
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Wrong RTree removal")
            require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(gid,i)).rowcount==1,"Wrong ring removal")
            require(after.execute("DELETE FROM place WHERE id=? AND place_type='administrative_boundary' AND admin_level IN ('5','6')",
                                  (i,)).rowcount==1,"Wrong admin removal")
        require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
                              (str(version+1),str(version))).rowcount==1,"Version update failed")
    integrity(after)
    schema=before.execute(SCHEMA).fetchall()
    require(schema==after.execute(SCHEMA).fetchall(),"Unexpected schema change")
    for kind,name,*_ in schema:
        if kind!="table" or name in SHADOWS: continue
        expected=table(before,name)
        if name in ("place","place_geometry","place_geometry_rtree"):
            excluded=ids if name=="place" else gids
            expected=[row for row in expected if row[0] not in excluded]
        elif name=="pack_meta":
            expected=[(key,str(version+1) if key=="pack_version" else value) for key,value in expected]
        require(expected==table(after,name),f"Unreviewed logical changes: {name}")
    # The resolver reads only level-4 gates and settlement records/rings.
    # Exact table comparison proves all these inputs (including coordinates)
    # remain stable for every coordinate, not only regression samples.
    return rows(after)


def geometry_inventory(conn, records):
    admin={}; invalid=set()
    for gid,pid,raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
        ring=parse_ring(raw); polygon=Polygon([(x,y) for y,x in ring])
        valid=polygon.is_valid and not polygon.is_empty and polygon.area>0
        if not valid: invalid.add(gid)
        if records[pid]["place_type"]=="administrative_boundary":
            admin[gid]=(pid,ring,prep(polygon) if valid else None)
    return admin,invalid


def check_impacts(after, records, geoms, evidence, pack):
    def view(ids):
        return [{"id":i,"name":records[i]["name"],"level":records[i]["admin_level"]} for i in ids]
    summary=Counter(); unchanged_disagreements=[]; changed=[]
    for t in evidence:
        r=t["record"]; i=r["id"]
        require(records[i]==r,"Settlement row altered")
        old=t["storedContainingAdministrativePolygons"]
        new=view(get_hits(after,r["latitude"],r["longitude"],geoms))
        require(new==t["withoutExactOpenWayCandidates"],f"Unexpected post-change containment {pack}:{i}")
        if new!=old:
            changed.append(i); summary["removedHits"]+=1
        for level,field in (("4","state"),("5","district"),("6","sub_district")):
            a={norm(h["name"]) for h in old if h["level"]==level}
            b={norm(h["name"]) for h in new if h["level"]==level}
            name=norm(r[field])
            require((not a or b) and (not name or name not in a or name in b),
                    f"Loss of existing hierarchy coverage at {pack}:{i}/{field}")
            if name and name not in b:
                unchanged_disagreements.append({"record":r,"field":field,"remainingLabels":sorted(b)})
            if len(a)>1 and len(b)==1:
                summary[field+"OverlapResolved"]+=1
    require((summary["removedHits"],summary["districtOverlapResolved"],summary["sub_districtOverlapResolved"])
            ==COUNTS[pack][2:],f"Overlap resolution differs: {pack}")
    require([(x["record"]["id"],x["field"]) for x in unchanged_disagreements]==
            ([(18701,"sub_district")] if pack=="AP" else []),"Unexpected residual hierarchy discrepancy")
    return changed,summary,unchanged_disagreements


def stage(entry, report, archive, review_dir, dest):
    k=entry["id"]; version=entry["version"]; remove=REMOVE[k]
    raw=check_raw(report,review_dir)
    with tempfile.TemporaryDirectory(prefix=f"admin-stage-{k}-") as temp:
        baseline=Path(temp)/"baseline.db"
        with gzip.open(archive,"rb") as f,baseline.open("wb") as g: shutil.copyfileobj(f,g)
        require(baseline.stat().st_size==entry["uncompressedBytes"],"Wrong baseline size")
        db=dest/f"{k}.db"; proof=dest/k; proof.mkdir()
        with closing(read_db(baseline)) as before:
            old,_,evidence=preflight(before,entry,report,raw)
            _,invalid_before=geometry_inventory(before,old)
            shutil.copyfile(baseline,db)
            with closing(sqlite3.connect(db)) as after:
                new=apply_deletions(before,after,remove,version)
                require(new=={i:r for i,r in old.items() if i not in remove},"Retained rows changed")
                geoms,invalid_after=geometry_inventory(after,new)
                removed_geometry={g for g,w in remove.values()}
                require(invalid_after==invalid_before-removed_geometry and len(invalid_before-invalid_after)==COUNTS[k][0],
                        "Unexpected topology change")
                changed,summary,disagreements=check_impacts(after,new,geoms,evidence,k)
                # Sample every removed representative and actual disturbed
                # containment point, plus one interior and one outside control.
                test_ids=sorted(set(remove)|set(changed)|({CANONICAL[k]} if k in CANONICAL else set()))
                coordinates=[(f"{k}:{i}",old[i]["latitude"],old[i]["longitude"]) for i in test_ids]
                coordinates+=[(f"{k}:interior-control",*CONTROLS[k]),(f"{k}:outside-control",0.0,0.0)]
                checks=[]
                for label,y,x in coordinates:
                    require(y is not None and x is not None,"Missing sample coordinate")
                    first,last=winning_id(before,y,x),winning_id(after,y,x)
                    a,b=lookup(baseline,y,x).strip(),lookup(db,y,x).strip()
                    require(first==last and a==b,f"Unintended resolver change {label}")
                    if label.endswith("outside-control"):
                        require(first is None and a=="resolution_method: outside_pack","Outside control failed")
                    if label.endswith("interior-control"):
                        require(first is not None,"Interior control failed")
                    checks.append({"label":label,"latitude":y,"longitude":x,"winnerId":first,"before":a,"after":b})
                geometry_count=len(table(after,"place_geometry"))
                count=len(new)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
            "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
        out=dest/f"{k}.db.gz"; gzip_deterministic(db,out); require(gzip_matches(db,out),"Gzip round trip failed")
        current=dict(entry,version=version+1,sha256=sha256(out),compressedBytes=out.stat().st_size,uncompressedBytes=db.stat().st_size)
        approved=[v for v in report["candidates"] if v["placeId"] in remove]
        write(proof/"changes.json",approved); write(proof/"coordinate-regressions.json",checks)
        write(proof/"remaining-hierarchy-disagreements.json",disagreements)
        qa={"entry":current,"sourceVersion":version,"sourceSha256":entry["sha256"],
            "rawOsmSha256":report["osmResponseSha256"],"removedPlaceIds":sorted(remove),
            "removedGeometryIds":sorted(removed_geometry),"sourceRecords":len(old),"records":count,
            "sourceGeometryRows":geometry_count+len(removed_geometry),"geometryRows":geometry_count,
            "removedRecords":len(remove),"invalidPolygonsBefore":len(invalid_before),
            "invalidPolygonsRemoved":len(invalid_before-invalid_after),"invalidPolygonsRemaining":len(invalid_after),
            "affectedSettlementChecks":len(evidence),"actualChangedContainmentRows":changed,
            "districtOverlapsResolved":summary["districtOverlapResolved"],
            "subdistrictOverlapsResolved":summary["sub_districtOverlapResolved"],
            "existingHierarchyDisagreements":len(disagreements),"coordinateRegressions":len(checks),
            "changesReportSha256":sha256(proof/"changes.json"),"coordinateReportSha256":sha256(proof/"coordinate-regressions.json"),
            "remainingHierarchyReportSha256":sha256(proof/"remaining-hierarchy-disagreements.json"),
            "allSettlementRowsAndGeometriesUnchanged":True,"stateBoundaryUnchanged":True,
            "retainedLogicalRowsAndRTreeUnchanged":True,"allResolverInputsUnchanged":True,
            "geographicValidatorPassed":True,"gzipRoundTripPassed":True}
        write(proof/"qa.json",qa)
        print(f"PASS {k}: {len(remove)} false area objects, {qa['invalidPolygonsRemoved']} invalid rings, {len(evidence)} affected checks, {len(checks)} coordinate regressions",flush=True)
        return current,qa


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("manifest","archive-root","review-dir","output-dir"): p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    require(Polygon is not None,"Shapely required")
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    require(sha256(a.manifest)==MANIFEST,"Wrong published predecessor manifest")
    source_report=a.review_dir/"india-admin-source-review.json"; plan=verified_plan(source_report)
    manifest=read(a.manifest); entries={e["id"]:e for e in manifest["packs"]}
    require(len(entries)==len(manifest["packs"])==36,"Unexpected manifest")
    cache=defaultdict(list)
    for f in a.archive_root.rglob("*.db.gz"):
        if f.is_file(): cache[f.name].append(f)
    archives={}
    for k in plan:
        e=entries[k]
        require(e["sha256"]==plan[k]["sourceSha256"] and e["version"]==plan[k]["sourceVersion"],"Review archive differs")
        archives[k]=matching_archive(e,cache[k+".db.gz"])
        check_raw(plan[k],a.review_dir)
    print("Verified pinned review, all ten baseline archives and raw OSM response hashes",flush=True)
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".india-open-ways-",dir=a.output_dir.parent) as tmp:
        dest=Path(tmp)/"candidate"; dest.mkdir(); qa={}
        for k in sorted(plan):
            print(f"Staging {k} v{entries[k]['version']+1}...",flush=True)
            entry,qa[k]=stage(entries[k],plan[k],archives[k],a.review_dir,dest)
            entries[k].update(entry)
        require([x for x in manifest["packs"] if x["id"] not in REMOVE]==
                [x for x in read(a.manifest)["packs"] if x["id"] not in REMOVE],"Unrelated manifest entries changed")
        require(sha256(a.manifest)==MANIFEST and sha256(source_report)==REPORT,"Input drift")
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        report={"sourceManifestSha256":MANIFEST,"sourceReviewSha256":REPORT,
            "candidateManifestSha256":sha256(dest/"manifest.json"),"changedPackIds":sorted(qa),
            "unchangedPackCount":26,"removedRecords":sum(v["removedRecords"] for v in qa.values()),
            "removedGeometryRows":sum(len(v["removedGeometryIds"]) for v in qa.values()),
            "invalidPolygonsRemoved":sum(v["invalidPolygonsRemoved"] for v in qa.values()),
            "affectedSettlementChecks":sum(v["affectedSettlementChecks"] for v in qa.values()),
            "actualChangedContainmentRows":sum(len(v["actualChangedContainmentRows"]) for v in qa.values()),
            "districtOverlapsResolved":sum(v["districtOverlapsResolved"] for v in qa.values()),
            "subdistrictOverlapsResolved":sum(v["subdistrictOverlapsResolved"] for v in qa.values()),
            "existingHierarchyDisagreements":sum(v["existingHierarchyDisagreements"] for v in qa.values()),
            "coordinateRegressions":sum(v["coordinateRegressions"] for v in qa.values()),
            "packs":qa,"reviewOnly":True,"releasePublished":False,"prepublicationChecksPassed":True,
            "note":"Only exact open-source administrative objects removed. All resolver inputs and retained geometry/labels preserved. Other invalid geometry and unreviewed administrative roles remain; run nationwide display gate before publication."}
        require((report["removedRecords"],report["removedGeometryRows"],report["invalidPolygonsRemoved"],
            report["affectedSettlementChecks"],report["actualChangedContainmentRows"],report["districtOverlapsResolved"],
            report["subdistrictOverlapsResolved"],report["existingHierarchyDisagreements"])==(45,45,28,2990,61,47,11,1),
            "Unexpected aggregate result")
        write(dest/"publication-review.json",report)
        dest.rename(a.output_dir)
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    main()

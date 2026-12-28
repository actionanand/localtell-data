#!/usr/bin/env python3
"""Stage only six proven false area objects and one exact AR v6 duplicate."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from shapely.geometry import Polygon
from shapely.prepared import prep
from apply_india_name_corrections import require, read_db, integrity
from check_india_name_lookup import lookup
from review_ar_remaining_geometry import MANIFEST, ARCHIVE, TARGETS, PAIR, OFFICIAL, read, write
from screen_india_packs import get_hits, norm
from stage_ar_census_final_names import NAMES, CONTROLS
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS, winning_id
from state_tools import sha256, gzip_matches, gzip_deterministic
from test_locality_lookup import parse_ring

REPORT = "aaf7c288dd4d0f1a37e15d7b87102ac35faa848742c5af86cf04bc23ff93465a"
OSM = "c9f2434fd87db25c8b86ffece0df64d71c03d9685fc9323dd2318b7a2bc9e4fa"
WAYS = dict(zip(TARGETS,(727077467,727077475,727077476,727077480,727464319,727464320)))
OVERLAPS = {43:2379,1676:2377,1677:2377,1678:2377,1687:2374,1986:2377,1987:2377}
REMOVE = set(TARGETS) | {PAIR[1]}
GEOMS = set(TARGETS.values())
CENSUS_TV = "https://censusindia.gov.in/nada/index.php/catalog/6436"
HANDBOOK = "https://censusindia.gov.in/nada/index.php/catalog/182/download/378/DH_2011_1201_PART_A_DCHB_TAWANG.pdf"
CIRCLE_CODES = "https://censusindia.gov.in/nada/index.php/catalog/42091"
DDMP = "https://sdma-arunachal.in/storage/2020/10/DDMP-TAWANG.pdf"
VVP = "https://www.arunachalplan.gov.in/wp-content/uploads/2024/06/list-of-identified-villagescovered-under-VVP.pdf"
# Historical official membership is not a current authoritative circle polygon.
# Keep as an evidence queue, not an instruction to change the candidate fields.
HISTORICAL = {
    43:("Gispu","261415","01557","Lumla Circle"),
    1676:("Muktur","261443","01558","Dudunghar Circle"),
    1677:("Chellengdung","261428","01558","Dudunghar Circle"),
    1678:("Pamdung","261432","01558","Dudunghar Circle"),
    1687:("Surbu/Tseretse","261580","01562","Lhou Circle"),
    1986:("Yuser","261423","01558","Dudunghar Circle"),
    1987:("Marmay","261422","01558","Dudunghar Circle"),
}


def ordered_open_sequence(stored, source):
    """Prove identical endpoints and ordered retained vertices, not just name."""
    ring = parse_ring(stored)
    if len(ring)<4 or ring[0]!=ring[-1] or len(source)<3 or source[0]==source[-1]:
        return False
    ring = ring[:-1]
    for seq in (source, source[::-1]):
        if (ring[0],ring[-1]) != (seq[0],seq[-1]):
            continue
        iterator = iter(seq)
        if all(any(point==v for point in iterator) for v in ring):
            return True
    return False


def verify_reports(report, response):
    require(sha256(report)==REPORT and sha256(response)==OSM,"Wrong reviewed evidence")
    r,o=read(report),read(response)
    require((r["packId"],r["sourceVersion"],r["sourceSha256"],r["sourceManifestSha256"],
             r["osmResponseSha256"])==("AR",6,ARCHIVE,MANIFEST,OSM)
            and r["reviewOnly"] and not r["databaseModified"] and not r["releasePublished"]
            and not o.get("remark") and not r["residualHierarchyIdsWithoutDescriptors"],
            "Wrong source scope")
    ds={v["record"]["id"]:v for v in r["descriptors"]}
    require(set(ds)==set(TARGETS) and len(r["descriptors"])==6,"Unexpected descriptors")
    sources=[]
    for i,g in TARGETS.items():
        d=ds[i]; p=d["record"]; name=p["name"]
        matches=[v for v in o["elements"] if v.get("type")=="way" and v.get("tags",{}).get("name")==name]
        require(len(matches)==1,"Ambiguous source way")
        w=matches[0]; tags=w["tags"]; coords=[(v["lat"],v["lon"]) for v in w["geometry"]]
        require(w["id"]==WAYS[i] and tags["boundary"]=="administrative" and tags["admin_level"]=="6"
                and len(w["nodes"])==len(coords) and w["nodes"][0]!=w["nodes"][-1]
                and ordered_open_sequence(d["storedRing"],coords)
                and d["geometryId"]==g and p["place_type"]=="administrative_boundary" and p["admin_level"]=="6"
                and d["otherHierarchyAssignments"]=={"district":[],"sub_district":[]}
                and d["polygonValid"]==(g not in (9,10))
                and d["validPolygonOutsideGenuineCirclesSqDegrees"]==(0.0 if g not in (9,10) else None)
                and hashlib.sha256(d["storedRing"].encode()).hexdigest()==d["storedRingSha256"],
                f"Open boundary identity not proved: {i}")
        sources.append({"placeId":i,"geometryId":g,"osmWay":w["id"],"sourceVertexCount":len(coords),
                        "storedOpenVertexCount":len(parse_ring(d["storedRing"]))-1,
                        "sourceWayOpen":True,"orderedSubsequenceWithSameEndpoints":True})
    require({v["geometryId"] for v in r["invalidPolygonFindings"]}=={9,10},"Invalid geometry scope changed")
    overlaps={v["record"]["id"]:v for v in r["overlappingSettlementRecords"]}
    require(set(overlaps)==set(OVERLAPS) and len(r["overlappingSettlementRecords"])==7 and all(
            v["remainingSubDistrictIds"]==[OVERLAPS[i]] and v["storedSubDistrictStillCorroborated"]
            for i,v in overlaps.items()),"Overlap evidence changed")
    pair=r["coincidentPair"]
    require([v["record"]["id"] for v in pair]==list(PAIR)
            and all(not v["geometryIds"] and not v["geometryEvidence"] for v in pair)
            and r["pairLogicalFieldsIdenticalExceptId"]
            and dict(pair[0]["record"],id=PAIR[1])==pair[1]["record"],"Duplicate pair differs")
    duplicate=pair[0]["record"]
    nodes=[v for v in o["elements"] if v.get("tags",{}).get("name")==duplicate["name"]]
    require(len(nodes)==2 and {v["id"] for v in nodes}=={13851579829,13851609675}
            and nodes==r["pairOsmSourceObjects"] and all(v["type"]=="node"
            and v["tags"]=={"name":"Old Dongrong","place":"village"}
            and (v["lat"],v["lon"])==(duplicate["latitude"],duplicate["longitude"]) for v in nodes),
            "Duplicate source nodes differ")
    return r,sources


def admin_inventory(conn, records, expected_invalid):
    admin={}; invalid=set()
    for gid,pid,raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
        ring=parse_ring(raw)
        polygon=Polygon([(x,y) for y,x in ring])
        valid=polygon.is_valid and not polygon.is_empty and polygon.area>0
        if not valid: invalid.add(gid)
        if records[pid]["place_type"]=="administrative_boundary":
            admin[gid]=(pid,ring,prep(polygon) if valid else None)
    require(invalid==expected_invalid,f"Unexpected polygon validity findings: {sorted(invalid)}")
    return admin


def verify_source(conn, report):
    old=rows(conn)
    require(len(old)==2786 and len(table(conn,"place_geometry"))==380
            and len(table(conn,"place_geometry_rtree"))==380,"Wrong source counts")
    require(dict(conn.execute("SELECT key,value FROM pack_meta"))["pack_version"]=="6"
            and all(old[i]["name"]==n for i,n in NAMES.items()),"Previous name corrections differ")
    for v in report["descriptors"]:
        i=v["record"]["id"]
        require(old[i]==v["record"] and conn.execute(
            "SELECT id,geometry FROM place_geometry WHERE place_id=?",(i,)).fetchall()
            ==[(TARGETS[i],v["storedRing"])],"Source descriptor differs")
        require(not any(x["id"]!=i and v["record"]["name"] in (x["district"],x["sub_district"])
                        for x in old.values()),"Descriptor used in another hierarchy")
    for v in report["coincidentPair"]:
        i=v["record"]["id"]
        require(old[i]==v["record"] and not conn.execute(
            "SELECT id FROM place_geometry WHERE place_id=?",(i,)).fetchall(),"Source duplicate differs")
    for v in report["genuineTawangCircleRecords"]+report["overlappingSettlementRecords"]:
        p=v.get("record",v)
        require(old[p["id"]]==p,"Reviewed source row differs")
    return old


def apply_and_compare(before, after, old):
    after.execute("PRAGMA foreign_keys=ON")
    after.execute("PRAGMA secure_delete=ON")
    with after:
        for gid in sorted(GEOMS):
            for name in ("place_geometry_rtree","place_geometry"):
                require(after.execute(f"DELETE FROM {name} WHERE id=?",(gid,)).rowcount==1,
                        f"Unexpected deletion: {name}/{gid}")
        for i in sorted(REMOVE):
            require(after.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Unexpected place deletion")
        require(after.execute("UPDATE pack_meta SET value='7' WHERE key='pack_version' AND value='6'").rowcount==1,
                "Version update failed")
    integrity(after)
    schema=before.execute(SCHEMA).fetchall()
    require(after.execute(SCHEMA).fetchall()==schema,"Schema changed")
    for kind,name,_,_ in schema:
        if kind!="table" or name in SHADOWS: continue
        expected=table(before,name)
        if name in ("place","place_geometry","place_geometry_rtree"):
            keyset=REMOVE if name=="place" else GEOMS
            expected=[r for r in expected if r[0] not in keyset]
        elif name=="pack_meta":
            expected=[(k,"7" if k=="pack_version" else v) for k,v in expected]
        require(expected==table(after,name),f"Unexpected logical table changes: {name}")
    remaining=rows(after)
    require(remaining=={i:v for i,v in old.items() if i not in REMOVE}
            and len(remaining)==2779 and len(table(after,"place_geometry"))==374,"Unexpected counts")
    return remaining


def verify_hierarchy(before,after,old,new):
    b=admin_inventory(before,old,{9,10})
    a=admin_inventory(after,new,set())
    old_overlaps=set(); points=defaultdict(list); tawang=[]
    for i,r in new.items():
        if r["place_type"]=="administrative_boundary": continue
        y,x=r["latitude"],r["longitude"]
        require(y is not None and x is not None,"Missing settlement coordinate")
        old_hits=get_hits(before,y,x,b); new_hits=get_hits(after,y,x,a)
        require(new_hits==[j for j in old_hits if j not in TARGETS],f"Unexpected containment change: {i}")
        circles=[j for j in new_hits if new[j]["admin_level"]=="6"]
        if len({norm(old[j]["name"]) for j in old_hits if old[j]["admin_level"]=="6"})>1:
            old_overlaps.add(i)
            require(circles==[OVERLAPS[i]] and norm(r["sub_district"])==norm(new[circles[0]]["name"]),
                    f"Residual original overlap: {i}")
        require(len({norm(new[j]["name"]) for j in circles})<=1,f"Multiple stored circles: {i}")
        points[(y,x)].append(i)
        if r["district"]=="Tawang district":
            tawang.append({"record":r,"containingCircleRecords":[new[j] for j in circles]})
    require(old_overlaps==set(OVERLAPS) and all(len(v)==1 for v in points.values()),
            "Overlap or coincident scope differs")
    return tawang,len(points)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate-dir","review-report","osm-response","output-dir"):
        ap.add_argument("--"+n,type=Path,required=True)
    args=ap.parse_args()
    require(not args.output_dir.exists(),"Choose a fresh output directory")
    original=args.candidate_dir/"AR.db"; arc=args.candidate_dir/"AR.db.gz"; mp=args.candidate_dir/"manifest.json"
    require(sha256(mp)==MANIFEST and sha256(arc)==ARCHIVE and gzip_matches(original,arc),"Wrong v6 baseline")
    report,sources=verify_reports(args.review_report,args.osm_response)
    manifest=read(mp); entry=next(p for p in manifest["packs"] if p["id"]=="AR")
    require(len(manifest["packs"])==36 and len({p["id"] for p in manifest["packs"]})==36
            and entry["version"]==6 and entry["sha256"]==ARCHIVE
            and entry["uncompressedBytes"]==original.stat().st_size and entry["compressedBytes"]==arc.stat().st_size,
            "Manifest mismatch")
    print("[15%] Pinned v6 and all six open source ways plus duplicate verified",flush=True)
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-v7-",dir=args.output_dir.parent) as tmp:
        dest=Path(tmp)/"candidate"; dest.mkdir(); db=dest/"AR.db"
        shutil.copyfile(original,db)
        with closing(read_db(original)) as before, closing(sqlite3.connect(db)) as after:
            integrity(before)
            old=verify_source(before,report)
            new=apply_and_compare(before,after,old)
            tawang,settlement_count=verify_hierarchy(before,after,old,new)
            print("[50%] Six false polygons, seven stored overlaps and one duplicate resolved",flush=True)
            for i,r in old.items():
                require(winning_id(before,r["latitude"],r["longitude"])==winning_id(after,r["latitude"],r["longitude"]),
                        f"Lookup identity changed at source representative {i}")
            tests=[(f"AR:{i}",old[i]["latitude"],old[i]["longitude"]) for i in sorted(set(TARGETS)|set(PAIR)|set(OVERLAPS))]+CONTROLS
            checks=[]
            for label,y,x in tests:
                v1=lookup(original,y,x).strip(); v2=lookup(db,y,x).strip()
                require(v1==v2,f"Raw lookup changed: {label}")
                if label.endswith("outside"):
                    require(v2=="resolution_method: outside_pack",f"Outside control failed: {label}")
                checks.append({"label":label,"latitude":y,"longitude":x,"before":v1,"after":v2})
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),
                        str(db),"--expected-pack-id","AR","--expected-state-code","IN-AR"],check=True)
        outarc=dest/"AR.db.gz"; gzip_deterministic(db,outarc)
        require(gzip_matches(db,outarc),"Gzip roundtrip failed")
        entry.update(version=7,sha256=sha256(outarc),compressedBytes=outarc.stat().st_size,uncompressedBytes=db.stat().st_size)
        require([p for p in manifest["packs"] if p["id"]!="AR"]==[p for p in read(mp)["packs"] if p["id"]!="AR"],
                "Unrelated pack changed")
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        write(dest/"coordinate-regressions.json",checks)
        write(dest/"changes.json",{"removedDescriptors":report["descriptors"],"sourceSequenceProofs":sources,
                                    "removedDuplicate":report["coincidentPair"][1],"retainedDuplicate":report["coincidentPair"][0],
                                    "previousStoredOverlapRecords":report["overlappingSettlementRecords"]})
        historical=[{"record":new[i],"censusName":n,"censusVillageCode":c,"censusCircleCode":s,"censusCircle":circle,
                     "status":"historical_reference_disagrees_with_stored_circle; requires current reconciliation"}
                    for i,(n,c,s,circle) in HISTORICAL.items()]
        write(dest/"tawang-circle-reference-review.json",{"reviewOnly":True,"databaseModifiedForHistoricalDisagreements":False,
                   "references":[CENSUS_TV,HANDBOOK,CIRCLE_CODES,DDMP,VVP],
                   "historicalDisagreements":historical,"genuineCircleRecords":report["genuineTawangCircleRecords"],
                   "tawangSettlementInventory":tawang})
        qa={"packId":"AR","sourceVersion":6,"candidateVersion":7,"sourceSha256":ARCHIVE,
            "sourceManifestSha256":MANIFEST,"candidateSha256":entry["sha256"],
            "candidateManifestSha256":sha256(dest/"manifest.json"),"entry":entry,
            "reviewReportSha256":REPORT,"osmResponseSha256":OSM,"osmBaseTimestamp":report["osmBaseTimestamp"],
            "references":OFFICIAL+[report["osmSource"],CENSUS_TV,HANDBOOK,CIRCLE_CODES,DDMP,VVP],
            "sourceRecords":2786,"records":2779,"unchangedRecords":2779,"changedRecords":0,"removedRecords":7,
            "sourceGeometryRows":380,"geometryRows":374,"removedAdministrativeObjects":TARGETS,
            "removedDuplicateId":PAIR[1],"retainedDuplicateId":PAIR[0],"remainingInvalidPolygons":0,
            "remainingStoredSubDistrictOverlapRecords":0,"remainingCoincidentSettlementGroups":0,
            "preservedPreviousNameCorrections":len(NAMES),"stateBoundaryUnchanged":True,
            "retainedLogicalRowsAndGeometriesUnchanged":True,"schemaUnchanged":True,
            "settlementHierarchyContainmentChecks":settlement_count,"representativeIdentityChecks":len(old),
            "coordinateRegressions":len(checks),"coordinateReportSha256":sha256(dest/"coordinate-regressions.json"),
            "changesReportSha256":sha256(dest/"changes.json"),
            "tawangCircleReferenceReportSha256":sha256(dest/"tawang-circle-reference-review.json"),
            "historicalCircleReferenceDisagreements":len(historical),"tawangSettlementInventoryCount":len(tawang),
            "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"unchangedPackCount":35,
            "reviewOnly":True,"releasePublished":False,"releaseReady":False,
            "note":"Stored topology/duplicate correction only. Historical circle reference discrepancies must be reconciled separately."}
        write(dest/"geometry-correction-report.json",qa)
        dest.rename(args.output_dir)
        print(json.dumps(qa,indent=2,ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()

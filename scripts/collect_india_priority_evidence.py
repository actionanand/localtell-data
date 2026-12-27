#!/usr/bin/env python3
"""Collect only screened naming and high-impact administrative evidence, read-only."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from audit_india_names import COLUMNS
from screen_india_packs import get_hits
from state_tools import sha256
from test_locality_lookup import contains
from validate_geographic_pack import parse_ring
from screen_india_packs import Point, Polygon, prep

SUMMARY_SHA = "c179d8490d290b015ae3cb2e06571cdc3b5950d7371d400e47a64ccc0076e719"
MANIFEST_SHA = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
# Only candidates identified in the 2026-12-27 nationwide inventory.
# No rename/removal rules. Level and exact label must both match.
ADMIN = {
    "AP": {("5","Bapatla"): "duplicate_district_objects"},
    "AR": {("6",s):"boundary_descriptor" for s in ("Kitpi-Tawang Circle Boundary",
           "Lhou-Kitpi circle boundary","Lhou-Tawang circle boundary",
           "Lumla-Bongkha Circle Boundary","Lumla-Dudunghar Circle Boundary",
           "Lumla-Zemithang Circle Boundary")},
    "AS": {("5","peterpanenkoek"):"unexpected_district_label",
           ("5","Karimganj"):"legacy_district_review"},
    "CG": {("5","Kalahandi"):"other_state_district"},
    "GJ": {("5","Jhabua"):"other_state_district",
           ("5","Devbhumi Dwarka"):"duplicate_or_variant_district_objects",
           ("5","Devbhumi Dwaraka"):"duplicate_or_variant_district_objects"},
    "HP": {("5","Chamba-Kangra"):"boundary_descriptor"},
    "HR": {("5","Gurgaon"):"legacy_district_review"},
    "JK": {("5","مظفرآباد ڈویژن"):"external_administrative_division"},
    "KA": {("5","Karnataka - Maharashtra border"):"boundary_descriptor",
           ("5","Shimoga"):"legacy_district_review",
           ("5","Bengaluru North"):"current_hierarchy_review",
           ("6","Bavineni Road"):"non_revenue_feature"},
    "KL": {("5","kumbalangi palam"):"non_district_feature",
           ("5","Alamkode Grama Panchayath, Malappuram District"):"non_district_feature",
           ("5","Kollam"):"duplicate_district_objects"},
    "LA": {("5",s):"boundary_descriptor" for s in ("Drass-Kargil boundary",
           "Drass-Sankoo tehsil boundary","Leh-Nubra","Leh-Sham Valley",
           "Nubra-Sham Valley","Zanskar-Kargil boundary")},
    "MH": {("5","Seoni"):"other_state_district",
           ("5","Karnataka - Maharashtra border"):"boundary_descriptor"},
    "ML": {("5","East Garo Hills"):"duplicate_district_objects"},
    "MN": {("5","Churachandpur-Kakching"):"boundary_descriptor",
           ("5","Kangpokpi-Ukhrul district boundary"):"boundary_descriptor"},
    "OD": {("5","Srikakulam"):"other_state_district",
           ("6","Bhusan Steel Limited"):"non_revenue_feature"},
    "PB": {("5","Faridkot Ferozepur Boundry"):"boundary_descriptor"},
    "RJ": {("5","Rewari"):"other_state_district",
           ("5","Shivpuri"):"other_state_district"},
    "TN": {("5","Puducherry"):"other_state_district",
           ("5","SALEM"):"duplicate_or_variant_district_objects",
           ("5","Salem"):"duplicate_or_variant_district_objects",
           ("5","திருவில்லிபுத்தூர் தொகுதி எல்லை - Srivilliputtur  Constiuency limit"):"non_district_feature"},
    "UK": {("5","阿里地区 མངའ་རིས་ས་ཁུལ་"):"external_administrative_division"},
    "UP": {("5","Security Men Path Way"):"non_district_feature"},
    "WB": {("5","Border Kamimpong - Jalpaiguri"):"boundary_descriptor",
           ("5","Eastern Metropolitan Bypass"):"non_district_feature"},
}
CANONICAL_STATE = {"TN":"Tamil Nadu","KL":"Kerala"}
HIGH = {"external_administrative_division","other_state_district","non_district_feature",
        "unexpected_district_label","non_canonical_state_geometry","boundary_descriptor"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def admin_reason(pack, row):
    if row["place_type"] != "administrative_boundary":
        return None
    level, name = row["admin_level"],row["name"]
    if level == "4" and pack in CANONICAL_STATE and name != CANONICAL_STATE[pack]:
        return "non_canonical_state_geometry"
    if pack=="KL" and level=="6" and isinstance(name,str) and (name.startswith("Ward ") or
            name.startswith("Nannamukku Grama Panchayath") or name.startswith("Alamkode Grama Panchayath")):
        return "possible_ward_or_panchayat_in_revenue_layer"
    return ADMIN.get(pack,{}).get((level,name))


def load_jsonl(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def row_hits(conn, row, geoms, by_id):
    if row["latitude"] is None or row["longitude"] is None:
        return []
    return [{"id":i,"name":by_id[i]["name"],"level":by_id[i]["admin_level"]}
            for i in get_hits(conn,row["latitude"],row["longitude"],geoms)]


def inside(ring, prepared, lat, lon):
    if prepared is None:
        return contains(ring,lat,lon)
    point=Point(lon,lat)
    return prepared.contains(point) or (prepared.covers(point) and contains(ring,lat,lon))


def collect_admin(conn, pack, by_id):
    targets={i:admin_reason(pack,r) for i,r in by_id.items() if admin_reason(pack,r)}
    if not targets:
        return []
    geoms={}
    for gid,pid,raw in conn.execute("""SELECT g.id,g.place_id,g.geometry FROM place_geometry g
         JOIN place p ON p.id=g.place_id WHERE p.place_type='administrative_boundary'"""):
        try:
            ring=parse_ring(raw)
        except (ValueError,TypeError):
            # Malformed rings cannot be used as containment evidence.
            continue
        poly=Polygon([(x,y) for y,x in ring]) if Polygon else None
        prepared=prep(poly) if poly is not None and poly.is_valid and not poly.is_empty else None
        geoms[gid]=(pid,ring,prepared)
    settlements=[r for r in by_id.values() if r["place_type"]!="administrative_boundary"]
    result=[]
    # Include every row with the implicated stored hierarchy, not just the
    # original detector's example. Compute overlaps from stored rings only.
    for ident,reason in sorted(targets.items()):
        record=by_id[ident]
        level=record["admin_level"]
        field={"4":"state","5":"district","6":"sub_district"}.get(level)
        affected=[r for r in by_id.values() if field and r[field]==record["name"]]
        affected_set={r["id"] for r in affected if r["place_type"]!="administrative_boundary"}
        owned=[]
        contained=set()
        for gid, in conn.execute("SELECT id FROM place_geometry WHERE place_id=? ORDER BY id",(ident,)):
            if gid not in geoms:
                owned.append({"geometryId":gid,"ringParsed":False})
                continue
            _,ring,prepared=geoms[gid]
            lo,hi=min(p[0] for p in ring),max(p[0] for p in ring)
            left,right=min(p[1] for p in ring),max(p[1] for p in ring)
            hits={r["id"] for r in settlements if r["latitude"] is not None and r["longitude"] is not None
                  and lo<=r["latitude"]<=hi and left<=r["longitude"]<=right
                  and inside(ring,prepared,r["latitude"],r["longitude"])}
            contained.update(hits)
            owned.append({"geometryId":gid,"ringParsed":True,
                          "polygonValid":(prepared is not None) if Polygon else None,
                          "bbox":[lo,left,hi,right],"containedSettlementCount":len(hits)})
        other_state_gate=[]
        if level=="4":
            for i in sorted(contained):
                r=by_id[i]
                hits=row_hits(conn,r,geoms,by_id)
                if not any(h["level"]=="4" and h["name"]==CANONICAL_STATE.get(pack) for h in hits):
                    other_state_gate.append(i)
        # High-impact assignments are returned in full for next-stage
        # verification; legacy/duplicate assignments are summarized, not huge dumps.
        detailed=[]
        if reason in HIGH:
            detailed=[{"record":by_id[i],"containingAdministrativePolygons":row_hits(conn,by_id[i],geoms,by_id)}
                      for i in sorted(affected_set | set(other_state_gate))]
        result.append({"record":record,"reason":reason,"geometryEvidence":owned,
                       "affectedHierarchyRows":len(affected),"affectedSettlementIds":sorted(affected_set),
                       "containedSettlementIds":sorted(contained),"outsideCanonicalStateSettlementIds":other_state_gate,
                       "affectedExamples":affected[:3],"detailedAffectedRecords":detailed})
    return result


def run(release, screening, output):
    require(not output.exists(),"Choose a fresh evidence output file")
    summary_path=screening/"india-screening-summary.json"
    require(sha256(summary_path)==SUMMARY_SHA,"Screening summary differs from reviewed snapshot")
    summary=json.loads(summary_path.read_text(encoding="utf-8"))
    require(summary["complete"] and summary["screenedPackCount"]==36 and summary["topologyChecked"]
            and summary["sourceManifestSha256"]==MANIFEST_SHA,"Unexpected screening state")
    require(sha256(release/"manifest.json")==MANIFEST_SHA,"Published baseline manifest differs")
    manifest=json.loads((release/"manifest.json").read_text(encoding="utf-8"))
    entries={e["id"]:e for e in manifest["packs"]}
    packs=[]
    for item in summary["packs"]:
        pack=item["packId"]
        categories=item["categoryCounts"]
        if not (categories.get("nameReview") or categories.get("hierarchyReview")
                or item["nativeOnlyRecordCount"] or pack in ADMIN or pack in CANONICAL_STATE):
            continue
        source=release/f"{pack}.db.gz"
        entry=entries[pack]
        require(entry["sha256"]==item["sourceSha256"]==sha256(source)
                and source.stat().st_size==entry["compressedBytes"],f"Archive mismatch: {pack}")
        name_rows=[]
        hierarchy_rows=[]
        for row in load_jsonl(screening/pack/"review-candidates.jsonl"):
            flags=row["flags"]
            if flags.get("nameReview"):
                name_rows.append(row)
            if any(x in flags.get("hierarchyReview",()) for x in (
                "district_polygon_disagreement","sub_district_polygon_disagreement",
                "outside_stored_state_polygon","unexpected_state_code","state_name_differs_from_catalog")):
                hierarchy_rows.append(row)
        natives=list(load_jsonl(screening/pack/"native-only-candidates.jsonl")) if item["nativeOnlyRecordCount"] else []
        require(len(name_rows)==categories.get("nameReview",0) and len(natives)==item["nativeOnlyRecordCount"],
                f"Candidate count mismatch {pack}")
        if not (name_rows or hierarchy_rows or natives or pack in ADMIN or pack in CANONICAL_STATE):
            continue
        print(f"Collecting {pack} targeted evidence",flush=True)
        with tempfile.TemporaryDirectory(prefix=f"india-priority-{pack}-") as tmp:
            db=Path(tmp)/f"{pack}.db"
            with gzip.open(source,"rb") as src,db.open("wb") as dst:
                shutil.copyfileobj(src,dst)
            require(db.stat().st_size==entry["uncompressedBytes"],f"Size mismatch {pack}")
            with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
                meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
                require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==
                        (pack,str(item["sourceVersion"]),"3"),f"Metadata mismatch {pack}")
                by_id={r[0]:dict(zip(COLUMNS,r)) for r in conn.execute("SELECT "+",".join(COLUMNS)+" FROM place")}
                require(len(by_id)==item["records"],f"Record count mismatch {pack}")
                for collection in (name_rows,hierarchy_rows,natives):
                    require(len({x["record"]["id"] for x in collection})==len(collection),f"Duplicate report rows {pack}")
                    require(all(x["packId"]==pack and by_id.get(x["record"]["id"])==x["record"] for x in collection),
                            f"Report row identity mismatch {pack}")
                admin=collect_admin(conn,pack,by_id)
                expected=set(ADMIN.get(pack,{}))
                actual={(x["record"]["admin_level"],x["record"]["name"]) for x in admin}
                require(expected<=actual,f"Reviewed admin label missing {pack}: {expected-actual}")
        packs.append({"packId":pack,"sourceVersion":item["sourceVersion"],"sourceSha256":item["sourceSha256"],
                      "nameCandidates":name_rows,"directHierarchyDisagreements":hierarchy_rows,
                      "nativeOnlyCandidates":natives,"adminCandidates":admin})
    report={"sourceManifestSha256":MANIFEST_SHA,"screeningSummarySha256":SUMMARY_SHA,
            "reviewOnly":True,"databaseModified":False,"packCount":len(packs),
            "nameCandidateCount":sum(len(p["nameCandidates"]) for p in packs),
            "nativeOnlyCandidateCount":sum(len(p["nativeOnlyCandidates"]) for p in packs),
            "directHierarchyCandidateCount":sum(len(p["directHierarchyDisagreements"]) for p in packs),
            "adminCandidateCount":sum(len(p["adminCandidates"]) for p in packs),
            "topologyChecked":Polygon is not None,"packs":packs,
            "note":"Candidates only. Containment is from stored polygons, not independent legal boundaries. No geometry or name changes."}
    require(report["nameCandidateCount"]==summary["categoryTotals"]["nameReview"],
            "Incomplete name-candidate extraction")
    require(report["adminCandidateCount"]==169 and report["nativeOnlyCandidateCount"]==168,
            "Incomplete reviewed admin or native-only candidate extraction")
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="packs"},indent=2),flush=True)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir",type=Path,required=True)
    parser.add_argument("--screening-dir",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.release_dir,args.screening_dir,args.output)

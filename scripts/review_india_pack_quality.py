#!/usr/bin/env python3
"""Read-only broader locality, hierarchy and geometry audit of one published India pack."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import gzip
import json
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata

from shapely.geometry import Polygon
from apply_india_name_corrections import require, integrity, read_db
from audit_india_names import COLUMNS, FIELDS, classify
from state_tools import sha256
from test_locality_lookup import contains, parse_ring

GENERIC = re.compile(r"^(?:unknown|unnamed|no[ _-]?name|n/?a|null|none|test|camp(?:\s*\d+)?|village|locality|hamlet|town|city|settlement|place|administrative area)\.?$",re.I)
LEGACY_AN = re.compile(r"\b(?:port\s*blair|havelock|neil island|ross island)\b",re.I)
AN_DISTRICTS = {"south andaman","north and middle andaman","nicobar"}
AN_TEHSILS = {
    "south andaman":{"port blair","sri vijaya puram","ferrargunj","little andaman"},
    "north and middle andaman":{"diglipur","mayabunder","rangat"},
    "nicobar":{"car nicobar","nancowry","great nicobar","campbell bay"},
}

def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s or "").casefold().replace("&"," and ").split())

def label_flags(s,pack):
    if not s or not s.strip():
        return ["missing"]
    flags=[]
    if GENERIC.fullmatch(s.strip()):
        flags.append("generic_label")
    if s!=s.strip() or re.search(r"\s{2,}",s):
        flags.append("whitespace")
    if any(unicodedata.category(c)=="Cc" for c in s):
        flags.append("control_character")
    if re.search(r"https?://|www\.|\b(?:latitude|longitude|weather forecast)\b",s,re.I):
        flags.append("possible_unrelated_text")
    if re.search(r"\b\d{6}\b",s):
        flags.append("possible_postal_code")
    if len(s)>100:
        flags.append("long_label")
    if classify(s):
        flags.append("non_latin_or_mixed_script")
    if pack=="AN" and LEGACY_AN.search(s):
        flags.append("legacy_name_review")
    return flags


def run(release,pack,output,include_all):
    require(re.fullmatch(r"[A-Z]{2}",pack) is not None,"Invalid pack ID")
    require(not output.exists(),"Choose a fresh output file")
    manifest_path=release/"manifest.json"
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    entries=[x for x in manifest["packs"] if x["id"]==pack]
    require(len(entries)==1,"Expected exactly one manifest entry")
    entry=entries[0]
    archive=release/f"{pack}.db.gz"
    require(entry["sha256"]==sha256(archive) and entry["compressedBytes"]==archive.stat().st_size,"Published archive integrity mismatch")
    print("[15%] Manifest and archive integrity verified",flush=True)
    with tempfile.TemporaryDirectory(prefix=f"{pack.lower()}-quality-") as tmp:
        db=Path(tmp)/f"{pack}.db"
        with gzip.open(archive,"rb") as f,db.open("wb") as g:
            shutil.copyfileobj(f,g)
        require(db.stat().st_size==entry["uncompressedBytes"],"Uncompressed size mismatch")
        with closing(read_db(db)) as conn:
            integrity(conn)
            meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
            require(meta.get("schema_version")=="3" and meta.get("pack_id")==pack and meta.get("pack_version")==str(entry["version"]),"Wrong schema or pack version")
            records=[dict(zip(COLUMNS,r)) for r in conn.execute("SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")]
            by_id={r["id"]:r for r in records}
            geom_rows=conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id").fetchall()
            rtree_rows={r[0]:r for r in conn.execute("SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree")}
            bad_geoms=[]; geoms={}; owned=defaultdict(list)
            for gid,pid,raw in geom_rows:
                owned[pid].append(gid)
                reasons=[]
                if pid not in by_id:
                    reasons.append("missing_place")
                try:
                    ring=parse_ring(raw)
                    if len(ring)<4 or ring[0]!=ring[-1] or any(not(-90<=y<=90 and -180<=x<=180) for y,x in ring):
                        raise ValueError("malformed ring")
                    poly=Polygon([(x,y) for y,x in ring])
                    if poly.is_empty or not poly.is_valid or poly.area<=0:
                        reasons.append("invalid_polygon")
                    geoms[gid]=(pid,ring)
                    if gid not in rtree_rows:
                        reasons.append("missing_rtree")
                    else:
                        _,lo,hi,left,right=rtree_rows[gid]
                        if not all(lo<=y<=hi and left<=x<=right for y,x in ring):
                            reasons.append("rtree_extent_mismatch")
                except (ValueError,TypeError,IndexError) as e:
                    reasons.append("malformed_geometry:"+str(e))
                if reasons:
                    bad_geoms.append({"geometryId":gid,"placeId":pid,"reasons":reasons})
            orphan_rtree=sorted(set(rtree_rows)-{g[0] for g in geom_rows})
            print("[50%] Reviewed geometry ownership, validity and RTree entries",flush=True)
            inventory={f:sorted({r[f] for r in records if r[f] is not None}) for f in FIELDS}
            groups=defaultdict(list); points=defaultdict(list); findings=[]; all_rows=[]
            for r in records:
                i=r["id"]; lat=r["latitude"]; lon=r["longitude"]
                reasons=[]; flags={}
                for f in FIELDS:
                    # Missing lower administrative fields may be expected for admin polygons.
                    if not r[f] and f in {"district","sub_district"} and r["place_type"]=="administrative_boundary":
                        continue
                    issues=label_flags(r[f],pack)
                    if issues: flags[f]=issues
                if r["state_code"]!=f"IN-{pack}":
                    reasons.append("unexpected_state_code")
                if pack=="AN" and norm(r["state"]) not in {"andaman and nicobar islands","andaman and nicobar"}:
                    reasons.append("state_label_review")
                if pack=="AN" and r["district"] and norm(r["district"]) not in AN_DISTRICTS:
                    reasons.append("district_label_not_in_official_review_list")
                if pack=="AN" and norm(r["district"]) in AN_TEHSILS and r["sub_district"] and norm(r["sub_district"]) not in AN_TEHSILS[norm(r["district"])]:
                    reasons.append("subdistrict_label_review")
                hits=[]
                if lat is None or lon is None or not (-90<=lat<=90 and -180<=lon<=180):
                    reasons.append("invalid_or_missing_coordinate")
                else:
                    for (gid,) in conn.execute("""SELECT id FROM place_geometry_rtree
                        WHERE min_lat<=? AND max_lat>=? AND min_lng<=? AND max_lng>=?""",(lat,lat,lon,lon)):
                        if gid not in geoms:
                            continue
                        pid,ring=geoms[gid]
                        if pid in by_id and by_id[pid]["place_type"]=="administrative_boundary" and contains(ring,lat,lon):
                            hits.append(pid)
                    hits=sorted(set(hits))
                    if not any(by_id[j]["admin_level"]=="4" for j in hits):
                        reasons.append("outside_stored_state_polygon")
                    district_names={norm(by_id[j]["name"]) for j in hits if by_id[j]["admin_level"]=="5"}
                    if r["place_type"]!="administrative_boundary":
                        if district_names and norm(r["district"]) not in district_names:
                            reasons.append("district_polygon_name_disagreement")
                        if not district_names:
                            reasons.append("no_stored_district_polygon_match")
                        if len(district_names)>1:
                            reasons.append("overlapping_district_polygons")
                        subdistrict_names={norm(by_id[j]["name"]) for j in hits if by_id[j]["admin_level"]=="6"}
                        if subdistrict_names and norm(r["sub_district"]) not in subdistrict_names:
                            reasons.append("subdistrict_polygon_name_disagreement")
                        if not subdistrict_names:
                            reasons.append("no_stored_subdistrict_polygon_match")
                        points[(lat,lon)].append(i)
                if r["place_type"]!="administrative_boundary" and r["name"]:
                    groups[(norm(r["name"]),r["place_type"],norm(r["district"]))].append(i)
                item={"record":r,"geometryIds":owned[i],"containingAdministrativePolygons":[{"id":j,"name":by_id[j]["name"],"level":by_id[j]["admin_level"]} for j in hits],
                      "labelFlags":flags,"geographicFlags":reasons}
                if flags or reasons: findings.append(item)
                if include_all: all_rows.append(item)
            duplicates=[{"name":k[0],"placeType":k[1],"district":k[2],"recordIds":v} for k,v in groups.items() if len(v)>1]
            coincident=[{"latitude":k[0],"longitude":k[1],"recordIds":v} for k,v in points.items() if len(v)>1]
            report={"packId":pack,"sourceVersion":entry["version"],"sourceSha256":entry["sha256"],
                    "sourceManifestSha256":sha256(manifest_path),"reviewOnly":True,"databaseModified":False,
                    "records":len(records),"geometryRows":len(geom_rows),
                    "placeTypeCounts":dict(Counter(r["place_type"] for r in records)),
                    "adminLevelCounts":dict(Counter(r["admin_level"] or "none" for r in records)),
                    "nameInventory":inventory,"flaggedRecords":len(findings),"findings":findings,
                    "geometryFindings":bad_geoms,"orphanRtreeIds":orphan_rtree,
                    "possibleDuplicateNames":duplicates,"coincidentSettlementCoordinates":coincident,
                    "note":"Diagnostic flags only. Stored polygons are not an independent geographic reference; legitimate island/administrative aliases, shoreline mismatches and shared labels require manual review. No corrections or coverage claims."}
            if include_all: report["allRecords"]=all_rows
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("packId","sourceVersion","sourceSha256","sourceManifestSha256","records","geometryRows","placeTypeCounts","flaggedRecords","geometryFindings","orphanRtreeIds","possibleDuplicateNames","coincidentSettlementCoordinates")},ensure_ascii=False,indent=2))
    print("[100%] Read-only quality review complete",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--release-dir",type=Path,required=True)
    p.add_argument("--pack",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--include-all-records",action="store_true")
    a=p.parse_args()
    run(a.release_dir,a.pack,a.output,a.include_all_records)

if __name__=="__main__":
    main()

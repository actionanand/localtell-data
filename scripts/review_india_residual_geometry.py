#!/usr/bin/env python3
"""Read-only source/repair/duplicate review of the pinned residual India screening."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from review_india_admin_source_ways import (classify_sources, fetch, query_for,
    ring_fingerprint, write, ENDPOINT, TOLERANCE)
from screen_india_packs import norm
from stage_uttarakhand_final_names import rows
from state_tools import sha256
from test_locality_lookup import contains, SETTLEMENT_TYPES
from validate_geographic_pack import parse_ring

try:
    import shapely
    from shapely.geometry import Polygon
    from shapely.validation import explain_validity
except ImportError:
    shapely = Polygon = explain_validity = None

MANIFEST = "95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab"
SUMMARY = "7daa52106101b70bc0b10771134034081e86cecb389ba57661fb1add183b08c3"
# Count and exact SHA-256 of each selected JSONL from the reviewed WSL evidence.
GEOMETRY = {
    "BR": (3,"7d0111a3a40a0c2fa098f809d21ee8e1948c464842e4bd7e9b1808a62135e4c9"),
    "CG": (1,"33868b70a48778a6e852b8adb8b63ef807087d7d041b7df39a1a7016c9dc0c3c"),
    "GA": (3,"a5ac1aa2961d43ec00d78c50dbbcbbfec7006407155dde492e52b00f7ef2b440"),
    "GJ": (7,"b9bd3e04164c6c25ccf023c6fc3a03cb50c62fdd0950a97dfd08cfb8982c41ef"),
    "HR": (2,"b6685a80a1886088d2f0ddf66c5e48755ead5ce9c74d16c91c2e0d9ad111644f"),
    "KL": (12,"1146e3d13c72e8500cba491284f3e99bcdffc258a4d27719f593edac2fab91ac"),
    "LA": (6,"142a81d042525b8e91434d88ef2cdd7362c1fb3bd4e9556526ab69a9e9e78320"),
    "LD": (2,"ee2bacd85f7f2b1d51fa34600f933efd29081c83aac1f9e1686876b4b982d0a1"),
    "MH": (5,"264132ea21c21f89fae00e7ccd32df9cb5bf5d7ede4db28af5e0b52d54b8b04e"),
    "MP": (9,"6a959adb8ecc56755b3f5e825941587e09c64ea73d74be328a79e36c59c13639"),
    "PB": (3,"2ffa9595f9e007c2b32baf2b17daf7daea1d3101228294a9e7d8f32683e25e32"),
    "PY": (3,"57c420376e472b50d763208d9155a1f9f3cc102f3690f57332af679c05869942"),
    "RJ": (5,"c58cd48645943bb4d8141263966b863ae0d700191c163a112244f01c20da3e4a"),
    "TN": (11,"b7cf706ae6f0bac87ec06391f5ff0a57d1ac58fe8cd11b3a07f5b7112636804c"),
    "TS": (3,"e5fac08cc2221bd1a414d537f87d8f53f52e51a4fd2d2f6cd19c1bc6ae97e432"),
}
DUPLICATES = {
    "AP": (6,"5dbb41f6c3d3692b9b439dc8556b969487713b88a9b513560aedc03f4642a0c3"),
    "BR": (1,"55d50c14d7d4a1d751cf92ec5f987c87028b7b3fe5279a7f2ce032f340cbf631"),
    "GA": (1,"189a2f03309672f048f23d84befdd2c3444083f6c7961338db7b98c15a87a332"),
    "HP": (1,"7487fa89937410f2e51901d5304f0858540845c01036ffddc2dc0788c4d449cb"),
    "KA": (1,"d61c517d566076325db40cd4375f30f7d3dafb252b7c2a24e1b1ae9249f12b7c"),
    "KL": (36,"f2adf8361db2192d191f00c5bdd6fae14c7c9e047f87edb6ab237346bc5c97e0"),
    "MN": (4,"dc2149e3739fe7ac5dd1c94d7605e06e09aa8455316a2d75fbd45130149855d4"),
    "MP": (3,"9c484b39ffcfbfc90aff532d657590f52ce315b273e023df1a0c162a8e3d5260"),
    "TN": (1,"4095c9a0144ccdbae6f8e93ca12366a5af828bc8427704b6dc9ffb03a1cdd574"),
    "UK": (1,"cb3ffbfeaae11350826f9a1bbc14a638c6d3af1dc33f95bb0bd01d0ba3d26ea1"),
}
# Nine unresolved source-role objects from the previous documented review;
# six are also in the invalid-ring inventory. These are NOT deletion rules.
ROLES = {
    "LA": {1251,1252,1253,1254,1280,1281},
    "KL": {9364},
    "OD": {13491},
    "UP": {5135},
}


def jsonl(path, digest):
    require(sha256(path)==digest, f"Unexpected screening evidence: {path}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pinned_scope(screening):
    path=screening/"india-screening-summary.json"
    require(sha256(path)==SUMMARY,"Wrong residual screening summary")
    summary=json.loads(path.read_text(encoding="utf-8"))
    require(summary["sourceManifestSha256"]==MANIFEST and summary["complete"]
            and summary["topologyChecked"] and summary["screenedPackCount"]==36
            and summary["records"]==313691 and summary["geometryRows"]==13355
            and not summary["errors"],"Incomplete screening")
    summaries={p["packId"]:p for p in summary["packs"]}
    require(len(summaries)==len(summary["packs"])==36,"Bad screening scope")
    require({k:v["geometryFindingCount"] for k,v in summaries.items() if v["geometryFindingCount"]}
            =={k:v[0] for k,v in GEOMETRY.items()},"Geometry scope differs")
    require({k:v["coincidentCoordinateGroups"] for k,v in summaries.items() if v["coincidentCoordinateGroups"]}
            =={k:v[0] for k,v in DUPLICATES.items()},"Duplicate scope differs")
    findings={}; duplicates={}
    for pack,(n,digest) in GEOMETRY.items():
        values=jsonl(screening/pack/"geometry-findings.jsonl",digest)
        require(len(values)==n and all(v["reasons"]==["invalid_polygon"] for v in values)
                and len({v["geometryId"] for v in values})==n,f"Unexpected invalid-ring scope {pack}")
        findings[pack]=values
    for pack,(n,digest) in DUPLICATES.items():
        values=[v for v in jsonl(screening/pack/"duplicate-candidates.jsonl",digest)
                if v["kind"]=="coincident_settlement_coordinates"]
        require(len(values)==n,f"Unexpected coincident groups {pack}")
        duplicates[pack]=values
    return summaries,findings,duplicates


def without_id(record):
    return {k:v for k,v in record.items() if k!="id"}


def duplicate_evidence(group, records, owned, rtree):
    expected=group["records"]
    ids=sorted(r["id"] for r in expected)
    require(len(ids)>=2 and len(set(ids))==len(ids),"Bad coincident group")
    require(all(records.get(r["id"])==r for r in expected),"Coincident place identity drift")
    require(all(r["place_type"] in SETTLEMENT_TYPES for r in expected),"Nonsettlement duplicate")
    require(len({(r["latitude"],r["longitude"]) for r in expected})==1,"Coordinates differ")
    fields_equal=all(without_id(r)==without_id(expected[0]) for r in expected)
    # Compare geometry bytes and RTree bounds as multisets, excluding only IDs.
    signatures={}
    for i in ids:
        signatures[i]=Counter((raw,rtree[g]) for g,raw in owned.get(i,{}).items())
    geometry_equal=all(signatures[i]==signatures[ids[0]] for i in ids)
    return {"placeIds":ids,"records":expected,"placeFieldsEqualExceptId":fields_equal,
            "geometryAndRTreeMultisetsEqual":geometry_equal,
            "geometryIdsByPlace":{str(i):sorted(owned.get(i,{})) for i in ids},
            "geometrySha256ByPlace":{str(i):[ring_fingerprint(raw) for raw in owned.get(i,{}).values()] for i in ids},
            "identicalStoredRepresentation":fields_equal and geometry_equal,
            "lowestIdForPossibleRetention":ids[0] if fields_equal and geometry_equal else None}


def polygon_parts(g):
    """Separate polygonal and lower-dimensional parts; never silently drop either."""
    if g.is_empty:
        return [],[]
    if g.geom_type=="Polygon":
        return [g],[]
    if hasattr(g,"geoms"):
        polys=[]; other=[]
        for part in g.geoms:
            p,o=polygon_parts(part); polys.extend(p); other.extend(o)
        return polys,other
    return [],[g.geom_type]


def geometry_evidence(gid, raw, owner, rtree, is_flagged):
    ring=parse_ring(raw)
    poly=Polygon([(x,y) for y,x in ring])
    valid=poly.is_valid and not poly.is_empty and poly.area>0
    west,south,east,north=poly.bounds
    record={"geometryId":gid,"geometrySha256":ring_fingerprint(raw),
            "vertexCount":len(ring),"bbox":[south,west,north,east],
            "rtreeBounds":list(rtree),"polygonValid":valid,
            "screenedInvalid":is_flagged,"validityReason":explain_validity(poly)}
    y,x=owner["latitude"],owner["longitude"]
    record["containsOwnerRepresentativeClient"]=contains(ring,y,x) if y is not None and x is not None else None
    require(valid != is_flagged,"Stored polygon validity differs from screening")
    if is_flagged:
        try:
            repaired=shapely.make_valid(poly)
            polys,other=polygon_parts(repaired)
            # Preview only. The existing schema cannot express polygon holes;
            # quantization could introduce new defects or change containment.
            quantized=[Polygon([(round(x,7),round(y,7)) for x,y in p.exterior.coords])
                       for p in polys]
            record["makeValidPreview"]={
                "resultType":repaired.geom_type,"polygonParts":len(polys),
                "nonPolygonParts":other,"interiorRingCount":sum(len(p.interiors) for p in polys),
                "originalAlgebraicAreaDegrees2":poly.area,
                "polygonalAreaDegrees2":sum(p.area for p in polys),
                "allQuantizedExteriorsValid":bool(quantized) and all(p.is_valid and not p.is_empty and p.area>0 for p in quantized),
                "ownerRepresentativeCoveredByRepair":any(p.covers(shapely.Point(x,y)) for p in polys) if y is not None and x is not None else None,
            }
        except Exception as ex:
            record["makeValidPreview"]={"error":str(ex)}
    return record


def inspect_pack(conn, pack, entry, expected, invalid, duplicate_groups, role_ids):
    integrity(conn)
    meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
    require((meta.get("schema_version"),meta.get("pack_id"),meta.get("pack_version"))
            ==("3",pack,str(entry["version"])),"Wrong pack metadata")
    records=rows(conn)
    require(len(records)==expected["records"],f"Place count differs {pack}")
    owned=defaultdict(dict); owner_by_geometry={}
    for gid,pid,raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
        require(pid in records and gid not in owner_by_geometry,"Unexpected geometry owner")
        owned[pid][gid]=raw; owner_by_geometry[gid]=pid
    rtree={row[0]:row[1:] for row in conn.execute(
        "SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree")}
    require(set(rtree)==set(owner_by_geometry) and len(rtree)==expected["geometryRows"],"Geometry/RTree count differs")
    flagged={v["geometryId"]:v["placeId"] for v in invalid}
    require(all(owner_by_geometry.get(g)==i for g,i in flagged.items()),"Flagged geometry identity differs")
    ids=set(flagged.values())|set(role_ids)
    require(ids<=records.keys(),"Target owner absent")
    candidates=[]
    for i in sorted(ids):
        r=records[i]
        evidence=[geometry_evidence(g,raw,r,rtree[g],g in flagged) for g,raw in owned.get(i,{}).items()]
        require(evidence,"Expected owned geometry")
        # Preserve genuine state/settlement/multi-ring owners for separate review.
        field={"5":"district","6":"sub_district"}.get(r["admin_level"]) if r["place_type"]=="administrative_boundary" else None
        count=sum(norm(p[field])==norm(r["name"]) for p in records.values()
                  if p["place_type"] in SETTLEMENT_TYPES) if field else None
        candidates.append({"placeId":i,"name":r["name"],"record":r,
                           "status":"retained_for_source_review",
                           "previousRoleCandidate":i in role_ids,
                           "level4StateOwner":r["place_type"]=="administrative_boundary" and r["admin_level"]=="4",
                           "geometryEvidence":evidence,"assignedSettlementCount":count})
    exact=[duplicate_evidence(g,records,owned,rtree) for g in duplicate_groups]
    return candidates,exact,owned


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","screening-dir","output-dir"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--skip-osm",action="store_true",help="Collect local evidence without requesting current OSM")
    a=p.parse_args()
    require(shapely is not None and hasattr(shapely,"make_valid"),"Shapely 2.x required")
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==MANIFEST,"Wrong published manifest")
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    entries={e["id"]:e for e in manifest["packs"]}
    summaries,findings,duplicates=pinned_scope(a.screening_dir)
    require(entries.keys()==summaries.keys() and len(entries)==len(manifest["packs"])==36,"Manifest catalog mismatch")
    targets=sorted(set(findings)|set(duplicates)|set(ROLES))
    a.output_dir.mkdir(parents=True)
    reports=[]; failures=[]
    for pack in targets:
        entry=entries[pack]; expected=summaries[pack]
        require((entry["version"],entry["sha256"])==(expected["sourceVersion"],expected["sourceSha256"]),"Screened archive differs")
        archive=a.release_dir/f"{pack}.db.gz"
        require(archive.stat().st_size==entry["compressedBytes"] and sha256(archive)==entry["sha256"],f"Archive mismatch {pack}")
        print(f"Reviewing {pack} v{entry['version']}: {len(findings.get(pack,[]))} invalid rings, "
              f"{len(duplicates.get(pack,[]))} coincident groups...",flush=True)
        with tempfile.TemporaryDirectory(prefix=f"residual-{pack}-") as tmp:
            db=Path(tmp)/"pack.db"
            with gzip.open(archive,"rb") as src,db.open("wb") as dest:
                shutil.copyfileobj(src,dest)
            require(db.stat().st_size==entry["uncompressedBytes"],"Uncompressed size mismatch")
            with closing(read_db(db)) as conn:
                candidates,coincident,owned=inspect_pack(conn,pack,entry,expected,
                    findings.get(pack,[]),duplicates.get(pack,[]),ROLES.get(pack,set()))
                query=query_for(candidates)
                source_hash=timestamp=error=None
                if query:
                    (a.output_dir/f"{pack}-overpass-query.txt").write_text(query+"\n",encoding="utf-8")
                    if not a.skip_osm:
                        try:
                            response=fetch(query)
                            path=a.output_dir/f"{pack}-osm.json"
                            write(path,response)
                            source_hash=sha256(path)
                            timestamp=response.get("osm3s",{}).get("timestamp_osm_base")
                            for item in candidates:
                                item["sourceEvidence"]=classify_sources(item["record"],owned[item["placeId"]],response["elements"])
                        except (subprocess.CalledProcessError,ValueError,RecursionError) as ex:
                            error=getattr(ex,"stderr",None) or str(ex)
                            failures.append({"packId":pack,"error":error})
        report={"packId":pack,"sourceVersion":entry["version"],"sourceSha256":entry["sha256"],
                "invalidRings":len(findings.get(pack,[])),"roleCandidates":len(ROLES.get(pack,[])),
                "candidateOwners":candidates,"coincidentGroups":coincident,
                "identicalStoredGroups":sum(g["identicalStoredRepresentation"] for g in coincident),
                "sourceError":error,"osmBaseTimestamp":timestamp,"osmResponseSha256":source_hash}
        reports.append(report)
        print(f"  {len(candidates)} source-review owners; {report['identicalStoredGroups']} identical stored groups",flush=True)
    require(sha256(manifest_path)==MANIFEST,"Manifest changed during review")
    n_invalid=sum(p["invalidRings"] for p in reports)
    n_duplicates=sum(len(p["coincidentGroups"]) for p in reports)
    require(n_invalid==75 and n_duplicates==55 and sum(p["roleCandidates"] for p in reports)==9,"Scope changed")
    require(sum(g["placeFieldsEqualExceptId"] for p in reports for g in p["coincidentGroups"])==47,"Coincident row evidence differs")
    result={"manifestSha256":MANIFEST,"screeningSummarySha256":SUMMARY,"checkedUtc":datetime.now(timezone.utc).isoformat(),
            "shapelyVersion":shapely.__version__,"source":ENDPOINT,"generatorSimplificationTolerance":TOLERANCE,
            "targetedPackCount":len(reports),"invalidRingCount":n_invalid,"unresolvedRoleCandidates":9,
            "coincidentGroupCount":n_duplicates,"identicalPlaceFieldGroups":47,
            "identicalStoredGroups":sum(p["identicalStoredGroups"] for p in reports),
            "sourceRequestsSkipped":a.skip_osm,"sourceErrors":failures,"sourceComplete":not a.skip_osm and not failures,
            "reviewOnly":True,"databaseModified":False,"releasePublished":False,"packs":reports,
            "note":"Review only. Exact current OSM matches are evidence, not deletion rules. Make-valid previews are not authoritative boundaries; no geometry was repaired. State owners, multi-ring owners, distinct coincident places, holes and nonpolygonal remnants require explicit review."}
    path=a.output_dir/"india-residual-geometry-review.json"
    write(path,result)
    print(json.dumps({k:v for k,v in result.items() if k!="packs"},indent=2),flush=True)
    print(f"Review: {path}",flush=True)


if __name__=="__main__":
    main()

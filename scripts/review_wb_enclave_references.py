#!/usr/bin/env python3
"""Read-only verification of the already-published WB v4 enclave correction."""
import argparse
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unicodedata

from pyproj import Transformer
from shapely.geometry import Point, Polygon, box, shape, mapping
from shapely.ops import transform, unary_union

from apply_india_name_corrections import require, read_db, integrity
from audit_india_names import COLUMNS
from review_bihar_foreign_boundaries import feature_list, repaired
from state_tools import sha256
from validate_geographic_pack import parse_ring
from test_locality_lookup import contains

MANIFEST="946fde1df293655d96596ad60965f9bbad8726fde2699b583e8ef982920bd910"
SOURCE="f5d778bd939f8e73f9de5dc391bc7c7728216169fb7ec824db30f809e65d634b"
SOI="4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
PRIOR="75adcd7762eb06150480ab30bb27731195cdb3aed4dd360a723fd5f05dbd141a"
PRIOR_RING="4833801dc42a89ee4027b7d158b500075ed28c4112a03463b73d95196d56b08b"
WITNESS_SHA="35dbc30b9a8358d537e3fdecdde6ee9a981c4c9219175dbf4dc6161e9df4279a"
WITNESS=Path(__file__).resolve().parent.parent/"documentation/reviews/IN-WB-v3-dahagram-enclave-ring.json"
EPS=1e-10 # same square-degree tolerance as the original v4 stage
PRIOR_TARGETS=[
    (850,"দহগ্রাম","village",26.3040722,88.945511),
    (1543,"আঙ্গোরপোতা","village",26.3252271,88.9341759),
    (5266,"দহগ্রাম ইউনিয়ন","administrative_boundary",26.301309938624588,88.94819839330125),
]
# A small window around the known issue, not a country-boundary replacement.
WINDOW=box(88.90,26.26,89.01,26.36)
CORRIDOR=(26.30089,88.98396) # OSM-derived label point; control, not legal survey.
SOURCES={
    "dghs":"https://gis.dghs.gov.bd/server/rest/services/Hosted/All_Union/FeatureServer/0",
    "arcgis":"https://services.arcgis.com/5T5nSi527N4F7luB/ArcGIS/rest/services/bgd_adm4_union/FeatureServer/0",
}
PROJECT=Transformer.from_crs("EPSG:4326","EPSG:32645",always_xy=True).transform


def normalized(s):
    if not isinstance(s,str): return ""
    return "".join(c for c in unicodedata.normalize("NFC",s).casefold()
                   if not c.isspace() and c not in "-_.")


def named_union(properties):
    names={"dahagram","dahgram","dahagramunion","dahgramunion","দহগ্রাম","দহগ্রামইউনিয়ন"}
    return any(normalized(v) in {normalized(n) for n in names} for v in properties.values())


def area(g):
    if g.is_empty: return 0.0
    return round(transform(PROJECT,g).area/1e6,9)


def geometry(g):
    return {"type":"Feature","properties":{},"geometry":mapping(g)}


def reference(path,source):
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    require(data.get("type")=="FeatureCollection" and not data.get("error")
            and not data.get("exceededTransferLimit"),"Incomplete or invalid Bangladesh GeoJSON response")
    features=data["features"]
    matches=[f for f in features if named_union(f.get("properties",{}))]
    require(len(matches)==1,"Expected exactly one named Dahagram Union; inspect returned properties")
    f=matches[0]; raw=shape(f["geometry"])
    require(raw.geom_type in ("Polygon","MultiPolygon") and not raw.is_empty,"Invalid union geometry type")
    g=repaired(raw)
    require(not g.is_empty and g.intersects(WINDOW),"Bangladesh reference does not intersect local window")
    return g,{"source":SOURCES[source],"sourceSha256":sha256(path),"featureCount":len(features),
              "featureProperties":f["properties"],"originalGeometryValid":raw.is_valid,
              "queryWindowLonLat":list(WINDOW.bounds),"geometry":geometry(g)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("release-dir","soi-states","output"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--bangladesh-unions",type=Path)
    p.add_argument("--bangladesh-source",choices=sorted(SOURCES))
    a=p.parse_args()
    require(not a.output.exists(),"Choose a fresh review output")
    require(bool(a.bangladesh_unions)==bool(a.bangladesh_source),"Supply both Bangladesh file and source, or neither")
    require(sha256(WITNESS)==WITNESS_SHA,"Wrong historical enclave witness")
    witness=json.loads(WITNESS.read_text(encoding="utf-8"))
    require(witness["priorEnclaveReportSha256"]==PRIOR and witness["geometryId"]==764
            and witness["placeId"]==5266 and hashlib.sha256(witness["ring"].encode()).hexdigest()==PRIOR_RING,
            "Historical ring evidence mismatch")
    old_ring=parse_ring(witness["ring"])
    enclave=Polygon([(x,y) for y,x in old_ring])
    require(enclave.is_valid and WINDOW.covers(enclave) and abs(enclave.area-0.0017151728365550124)<=EPS,
            "Historical enclave polygon differs")
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==MANIFEST,"Unexpected current published manifest; do not mix baselines")
    require(sha256(a.soi_states)==SOI,"Wrong previously pinned SOI reference")
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    entry=next(x for x in manifest["packs"] if x["id"]=="WB")
    arc=a.release_dir/"WB.db.gz"
    require(entry["version"]==4 and entry["sha256"]==SOURCE==sha256(arc)
            and entry["compressedBytes"]==arc.stat().st_size,"Wrong WB source archive")
    refs=[f for f in feature_list(a.soi_states) if any(normalized(v)=="westbengal"
          for v in f.get("properties",{}).values())]
    require(len(refs)==1,"Expected one SOI West Bengal feature")
    soi_raw=shape(refs[0]["geometry"]); soi=repaired(soi_raw)
    require(soi.covers(Point(88.3639,22.5726)) and not soi.covers(Point(90.4125,23.8103)),
            "SOI reference failed Kolkata/Dhaka controls")
    soi_local=soi.intersection(WINDOW)
    bd=None; bd_report=None
    if a.bangladesh_unions:
        bd,bd_report=reference(a.bangladesh_unions,a.bangladesh_source)
    with tempfile.TemporaryDirectory(prefix="wb-enclave-reference-") as tmp:
        db=Path(tmp)/"WB.db"
        with gzip.open(arc,"rb") as f,db.open("wb") as out: shutil.copyfileobj(f,out)
        require(db.stat().st_size==entry["uncompressedBytes"],"Source database size mismatch")
        with closing(read_db(db)) as conn:
            integrity(conn)
            meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
            require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==("WB","4","3"),
                    "Unexpected pack metadata")
            rows={r[0]:dict(zip(COLUMNS,r)) for r in conn.execute("SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")}
            require(len(rows)==5266,"Wrong screened WB record count")
            targets=[]
            for old_id,name,ptype,y,x in PRIOR_TARGETS:
                found=[r for r in rows.values() if r["name"]==name and r["place_type"]==ptype
                       and r["latitude"] is not None and r["longitude"] is not None
                       and abs(r["latitude"]-y)<1e-7 and abs(r["longitude"]-x)<1e-7]
                historical=next(r for r in witness["records"] if r["id"]==old_id)
                require(historical["name"]==name and historical["place_type"]==ptype
                        and historical["latitude"]==y and historical["longitude"]==x,"Historical row witness differs")
                targets.append({"priorId":old_id,"priorRecord":historical,
                                "priorIdStillPresent":old_id in rows,"matchingPublishedRows":found})
            historical_ids={r["id"] for r in witness["records"]}
            require(historical_ids=={850,1543,5266},"Unexpected historical record inventory")
            geoms=[]; state_count=0; state_owners=set(); count=0
            for gid,pid,raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
                count+=1; r=rows[pid]
                is_state=r["place_type"]=="administrative_boundary" and r["admin_level"]=="4"
                if is_state: state_count+=1; state_owners.add(pid)
                ring=parse_ring(raw)
                # Only inspect local geometry; no edits to any source ring.
                if not box(min(x for y,x in ring),min(y for y,x in ring),
                           max(x for y,x in ring),max(y for y,x in ring)).intersects(WINDOW):
                    continue
                raw_poly=Polygon([(x,y) for y,x in ring])
                g=repaired(raw_poly)
                if not g.is_empty and g.intersects(WINDOW):
                    geoms.append({"id":gid,"owner":r,"raw":raw,"ring":ring,
                                  "valid":raw_poly.is_valid,"geometry":g})
            require(count==794,"Wrong screened WB geometry count")
            require(len(state_owners)==1 and rows[next(iter(state_owners))]["name"]=="West Bengal",
                    "Unexpected canonical state owner")
            owned=[g for g in geoms if g["owner"]["id"]==5266
                   or hashlib.sha256(g["raw"].encode()).hexdigest()==PRIOR_RING]
            states=[g for g in geoms if g["owner"]["id"] in state_owners]
            state_local=unary_union([g["geometry"].intersection(WINDOW) for g in states])
            # RTree query plus ray-cast to reproduce client membership, including
            # shared/invalid ring boundaries. Diagnostic overlay uses repaired polygons.
            local_by_id={g["id"]:g for g in geoms}
            def point_review(y,x):
                point=Point(x,y)
                gids=[gid for gid, in conn.execute("""SELECT id FROM place_geometry_rtree
                    WHERE min_lat<=? AND max_lat>=? AND min_lng<=? AND max_lng>=?""",(y,y,x,x))
                      if gid in local_by_id and contains(local_by_id[gid]["ring"],y,x)]
                hits=[local_by_id[i] for i in gids]
                return {"latitude":y,"longitude":x,
                        "insideStoredWBLookupState":any(g["owner"]["id"] in state_owners for g in hits),
                        "insideHistoricalEnclave":contains(old_ring,y,x),
                        "insideSOIReference":bool(soi.covers(point)),
                        "insideBangladeshReference":bool(bd.covers(point)) if bd is not None else None,
                        "containingAdministrativePolygons":[{"geometryId":g["id"],"placeId":g["owner"]["id"],
                            "name":g["owner"]["name"],"level":g["owner"]["admin_level"]}
                            for g in hits if g["owner"]["place_type"]=="administrative_boundary"]}
            local_rows=[]
            for r in rows.values():
                y,x=r["latitude"],r["longitude"]
                if y is None or x is None or not WINDOW.covers(Point(x,y)): continue
                local_rows.append({"record":r,**point_review(y,x)})
            for t in targets:
                t.update(point_review(t["priorRecord"]["latitude"],t["priorRecord"]["longitude"]))
            corridor=point_review(*CORRIDOR)
            intersections=[]
            for g in geoms:
                inter=g["geometry"].intersection(enclave)
                if inter.is_empty or inter.area<=EPS: continue
                intersections.append({"geometryId":g["id"],"record":g["owner"],
                    "valid":g["valid"],"overlapKm2":area(inter),
                    "sourceRingSha256":hashlib.sha256(g["raw"].encode()).hexdigest(),
                    "interiorRingCount":sum(len(p.interiors) for p in
                        ([g["geometry"]] if g["geometry"].geom_type=="Polygon" else g["geometry"].geoms))})
            current_overlap=state_local.intersection(enclave).area
            retained_in_enclave=[r for r in local_rows if r["insideHistoricalEnclave"]]
            prior_fix_verified=(all(not t["priorIdStillPresent"] and not t["matchingPublishedRows"]
                                    and not t["insideStoredWBLookupState"] for t in targets)
                                and not owned and not retained_in_enclave
                                and current_overlap<=EPS and not intersections)
            summary={
                "historicalEnclaveKm2":area(enclave),
                "enclaveInsideStoredWBKm2":area(enclave.intersection(state_local)),
                "enclaveInsideSOIKm2":area(enclave.intersection(soi_local)),
                "enclaveOutsideSOIKm2":area(enclave.difference(soi_local)),
                "localStoredOutsideSOIKm2":area(state_local.difference(soi_local)),
                "localSOIOutsideStoredKm2":area(soi_local.difference(state_local)),
            }
            if bd is not None:
                summary.update({"bangladeshUnionKm2":area(bd),
                    "storedEnclaveOverlapBangladeshKm2":area(enclave.intersection(bd)),
                    "storedEnclaveOutsideBangladeshKm2":area(enclave.difference(bd)),
                    "bangladeshOutsideStoredEnclaveKm2":area(bd.difference(enclave)),
                    "bangladeshUnionOverlapSOIKm2":area(bd.intersection(soi)),
                    "enclaveInsideBangladeshOutsideSOIKm2":area(enclave.intersection(bd).difference(soi))})
            reference_geometries={"storedEnclave":geometry(enclave),"storedWBLocal":geometry(state_local),
                "soiWBLocal":geometry(soi_local),"enclaveOutsideSOI":geometry(enclave.difference(soi_local))}
            if bd is not None:
                reference_geometries["overlapExcludedBySOIAndInBangladesh"]=geometry(enclave.intersection(bd).difference(soi_local))
            report={"packId":"WB","sourceVersion":4,"sourceSha256":SOURCE,"sourceManifestSha256":MANIFEST,
                    "priorEnclaveReportSha256":PRIOR,"referenceSha256":SOI,
                    "referenceSource":"https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states",
                    "records":len(rows),"geometryRows":count,"stateGeometryCount":state_count,
                    "priorReportedStateGeometryCount":92,"priorReportedEnclaveGeometryId":764,
                    "actualEnclaveGeometryIds":[g["id"] for g in owned],
                    "historicalWitnessSha256":WITNESS_SHA,
                    "priorRingStillPresent":any(hashlib.sha256(g["raw"].encode()).hexdigest()==PRIOR_RING for g in owned),
                    "previousCorrectionVerified":prior_fix_verified,
                    "currentMeaningfulEnclaveOverlapGeometryCount":len(intersections),
                    "retainedRepresentativeRecordsInsideHistoricalEnclave":retained_in_enclave,
                    "targetRecords":targets,"areaComparisonKm2":summary,"localRows":local_rows,
                    "intersectingGeometries":intersections,"corridorControl":corridor,
                    "corridorControlSource":"https://mapcarta.com/N6127940028/Map",
                    "localWindowLonLat":list(WINDOW.bounds),"bangladeshReference":bd_report,
                    "referenceGeometries":reference_geometries,
                    "reviewOnly":True,"databaseModified":False,
                    "note":"WB v4 previously removed the three historical imported objects and clipped the reviewed enclave. This is verification of that existing fix, not a new correction. The independent references and approximate OSM control are diagnostic only, not surveyed boundaries. Do not redraw Indian territory merely because reference layers disagree."}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("packId","sourceVersion","records","geometryRows","stateGeometryCount",
        "priorReportedStateGeometryCount","actualEnclaveGeometryIds","priorRingStillPresent","previousCorrectionVerified",
        "currentMeaningfulEnclaveOverlapGeometryCount","areaComparisonKm2",
        "corridorControl","reviewOnly","databaseModified")},ensure_ascii=False,indent=2),flush=True)
    print(f"Read-only WB comparison complete: {a.output}",flush=True)
    require(report["previousCorrectionVerified"],"Previous enclave correction requires additional review; no database was modified")


if __name__=="__main__":
    main()

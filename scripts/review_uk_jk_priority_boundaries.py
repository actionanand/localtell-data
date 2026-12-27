#!/usr/bin/env python3
"""Read-only targeted UK/JK boundary and naming review, pinned to nationwide evidence."""
import argparse
from collections import Counter
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import unicodedata

from pyproj import Transformer
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform, unary_union
from shapely.prepared import prep

from apply_india_name_corrections import require, read_db, integrity
from audit_india_names import COLUMNS
from review_bihar_foreign_boundaries import feature_list, repaired
from screen_india_packs import get_hits
from state_tools import sha256
from validate_geographic_pack import parse_ring

EVIDENCE_SHA = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
MANIFEST_SHA = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
SOI_SHA = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
SPECS = {
    "UK": {
        "archive": "1400fa7fa3e56b9f47a8b645102b55e2eba2d25e31721367ccc10475f8b7c983",
        "aliases": {"uttarakhand", "uttaranchal"}, "state": "Uttarakhand",
        "records": 14510, "geometryRows": 211, "epsg": 32644,
        "foreign": "阿里地区 མངའ་རིས་ས་ཁུལ་", "foreignId": 14424,
        "foreignGeometry": 121, "foreignCount": 27, "extraAdminId": 14425,
        "extraAdminName": "डडेलधुरा", "osmCount": 13,
        "insideControl": (30.3165,78.0322), "outsideControl": (31.1048,77.1734),
    },
    "JK": {
        "archive": "f1c1e26f61cf381cc57aef60449e466884db8d2fb49f37a072f419d55006f296",
        "aliases": {"jammu and kashmir", "jammu & kashmir", "jammu kashmir"},
        "state": "Jammu and Kashmir",
        "records": 4826, "geometryRows": 313, "epsg": 32643,
        "foreign": "مظفرآباد ڈویژن", "foreignId": 4825,
        "foreignGeometry": 312, "foreignCount": 129, "osmCount": 39,
        "insideControl": (34.0837,74.7973), "outsideControl": (31.634,74.8723),
    },
}
FIELD_NAMES = ("name","district","sub_district","state")


def cjk(value):
    return isinstance(value,str) and any("CJK" in unicodedata.name(c,"") for c in value)


def same_rows(rows, values):
    for item in values:
        r=item["record"]
        require(rows.get(r["id"])==r,f"Reviewed row identity mismatch: {r['id']}")


def normalized(value):
    return " ".join(value.strip().casefold().split()) if isinstance(value,str) else ""


def state_ref(features, spec):
    refs=[f for f in features if any(normalized(v) in spec["aliases"]
          for v in f.get("properties",{}).values())]
    require(len(refs)==1,f"Expected exactly one independent reference for {spec['state']}")
    g=repaired(shape(refs[0]["geometry"]))
    require(not g.is_empty and g.covers(Point(*reversed(spec["insideControl"])))
            and not g.covers(Point(*reversed(spec["outsideControl"]))),
            f"SOI controls failed for {spec['state']}")
    return g


def review_pack(release, item, entry, reference):
    pack=item["packId"]; s=SPECS[pack]
    arc=release/f"{pack}.db.gz"
    require(item["sourceVersion"]==entry["version"]==3 and
            item["sourceSha256"]==entry["sha256"]==s["archive"]==sha256(arc)
            and arc.stat().st_size==entry["compressedBytes"],f"{pack}: archive mismatch")
    project=Transformer.from_crs("EPSG:4326",f"EPSG:{s['epsg']}",always_xy=True).transform
    def projected(g):
        return repaired(transform(project,g))
    def area(g):
        return round(g.area/1e6,6)
    ref_projected=projected(reference)
    ref_ready=prep(reference)
    boundary=ref_projected.boundary
    with tempfile.TemporaryDirectory(prefix=f"{pack}-priority-review-") as tmp:
        db=Path(tmp)/f"{pack}.db"
        with gzip.open(arc,"rb") as source,db.open("wb") as dest:
            shutil.copyfileobj(source,dest)
        require(db.stat().st_size==entry["uncompressedBytes"],f"{pack}: database size mismatch")
        with closing(read_db(db)) as conn:
            integrity(conn)
            meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
            require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==(pack,"3","3"),
                    f"{pack}: metadata mismatch")
            rows={r[0]:dict(zip(COLUMNS,r)) for r in conn.execute(
                "SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")}
            require(len(rows)==s["records"],f"{pack}: row count mismatch")
            for key in ("nameCandidates","nativeOnlyCandidates","directHierarchyDisagreements"):
                same_rows(rows,item[key])
            a=item["adminCandidates"]
            require(len(a)==1 and a[0]["record"]["id"]==s["foreignId"],f"{pack}: admin candidate mismatch")
            same_rows(rows,a)
            same_rows(rows,a[0]["detailedAffectedRecords"])
            foreign_id=s["foreignId"]
            foreign_label=s["foreign"]
            contaminated={i for i,r in rows.items() if any(r[k]==foreign_label for k in FIELD_NAMES)}
            require(len(contaminated)==s["foreignCount"] and foreign_id in contaminated,
                    f"{pack}: foreign assignment count mismatch")
            # All contaminated rows must have been captured by the prior native-field review.
            require({x["record"]["id"] for x in item["nativeOnlyCandidates"]}>=contaminated,
                    f"{pack}: foreign rows missing from prior evidence")
            name_targets={x["record"]["id"] for x in item["nameCandidates"]}
            extra={s["extraAdminId"]} if "extraAdminId" in s else set()
            if extra:
                r=rows[s["extraAdminId"]]
                require(r["name"]==s["extraAdminName"] and r["place_type"]=="administrative_boundary",
                        "Unexpected Dadeldhura object")
            targets=contaminated|name_targets|extra
            if pack=="UK":
                # Verify all Han-script names; other regional scripts are not a defect.
                require({i for i,r in rows.items() if any(cjk(r[k]) for k in FIELD_NAMES)}
                        <=targets,"Additional Chinese-script rows need review")
            osm_ids={i for i in name_targets if rows[i]["place_type"]!="administrative_boundary"
                     and (cjk(rows[i]["name"]) or any("generic:" in f for x in item["nameCandidates"]
                         if x["record"]["id"]==i for f in x["flags"].get("nameReview",[])))}
            require(len(osm_ids)==s["osmCount"],f"{pack}: unexpected OSM review count")
            admin={i:r for i,r in rows.items() if r["place_type"]=="administrative_boundary"}
            geoms={}; admin_geoms={}
            count=0
            for gid,pid,raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
                count+=1
                if pid not in admin:
                    continue
                ring=parse_ring(raw)
                g=Polygon([(lon,lat) for lat,lon in ring])
                valid=g.is_valid and not g.is_empty
                geoms[gid]=(pid,ring,prep(g) if valid else None)
                admin_geoms[gid]=(pid,valid,projected(g))
            require(count==s["geometryRows"],f"{pack}: geometry row count mismatch")
            state_ids={i for i,r in admin.items() if r["admin_level"]=="4" and r["name"]==s["state"]}
            require(len(state_ids)==1 and {i for i,r in admin.items() if r["admin_level"]=="4"}==state_ids,
                    f"{pack}: unexpected state boundary inventory")
            state=unary_union([g for pid,_,g in admin_geoms.values() if pid in state_ids])
            require(not state.is_empty,f"{pack}: empty state geometry")
            foreign_objects={foreign_id}|extra
            require([gid for gid,(pid,_,_) in admin_geoms.items() if pid==foreign_id]==[s["foreignGeometry"]],
                    f"{pack}: foreign geometry ownership differs")
            object_rows=[]; coverage={i:[] for i in foreign_objects}
            for i in sorted(foreign_objects):
                owned=[(gid,valid,g) for gid,(pid,valid,g) in admin_geoms.items() if pid==i]
                require(owned,f"{pack}: missing foreign geometry")
                u=unary_union([g for _,_,g in owned])
                object_rows.append({"record":rows[i],"geometryIds":[gid for gid,_,_ in owned],
                    "invalidGeometryIds":[gid for gid,valid,_ in owned if not valid],
                    "areaKm2":area(u),"insideSOIKm2":area(u.intersection(ref_projected)),
                    "insideStoredStateKm2":area(u.intersection(state)),
                    "outsideSOIKm2":area(u.difference(ref_projected)),
                    "overlappingIndianAdministrativeObjects":[
                        {"id":j,"name":admin[j]["name"],"level":admin[j]["admin_level"],
                         "overlapKm2":area(inter)}
                        for j in sorted(admin) if j not in foreign_objects
                        and not (inter:=u.intersection(unary_union([g for pid,_,g in admin_geoms.values() if pid==j]))).is_empty
                        and inter.area>0]})
            # Scan all representative points to detect additional objects influenced
            # by the suspect polygons, but only include targeted/outside rows.
            reviewed=[]; additionally_contained=[]; outside=[]; mismatches=[]; counts=Counter()
            for i,r in rows.items():
                y,x=r["latitude"],r["longitude"]
                if y is None or x is None:
                    require(i not in targets,f"{pack}: target has no coordinate")
                    counts["missingRepresentative"]+=1
                    continue
                hits=get_hits(conn,y,x,geoms)
                in_state=bool(state_ids.intersection(hits))
                in_ref=bool(ref_ready.covers(Point(x,y)))
                counts["representativePoints"]+=1
                counts["insideSOI"]+=in_ref
                counts["insideStoredState"]+=in_state
                inside_foreign=foreign_objects.intersection(hits)
                for j in inside_foreign:
                    coverage[j].append(i)
                if i not in targets and not inside_foreign and in_ref and in_state:
                    continue
                result={"record":r,"insideSOI":in_ref,"insideStoredState":in_state,
                        "distanceToSOIBoundaryMetres":round(boundary.distance(Point(*project(x,y))),2),
                        "containingAdministrativePolygons":[{"id":j,"name":admin[j]["name"],"level":admin[j]["admin_level"]}
                                                            for j in hits]}
                if i in targets:
                    reviewed.append(result)
                elif inside_foreign:
                    additionally_contained.append(result)
                if not in_ref:
                    outside.append(result)
                if in_ref!=in_state:
                    mismatches.append(result)
            require({x["record"]["id"] for x in reviewed}==targets,f"{pack}: incomplete target evidence")
            for obj in object_rows:
                obj["containedRepresentativeIds"]=coverage[obj["record"]["id"]]
                obj["containedSettlementIds"]=[i for i in coverage[obj["record"]["id"]] if i not in admin]
            report={"packId":pack,"sourceVersion":3,"sourceSha256":s["archive"],
                    "records":len(rows),"geometryRows":count,
                    "foreignAssignmentCount":len(contaminated),
                    "contaminatedIds":sorted(contaminated),"reviewedRecords":reviewed,
                    "suspectAdministrativeObjects":object_rows,
                    "additionalContainedRecords":additionally_contained,
                    "representativeCounts":dict(counts),
                    "outsideSOIRepresentativeRecords":outside,"referenceDisagreements":mismatches,
                    "stateComparison":{"storedAreaKm2":area(state),"soiAreaKm2":area(ref_projected),
                        "storedOutsideSOIKm2":area(state.difference(ref_projected)),
                        "soiOutsideStoredKm2":area(ref_projected.difference(state))}}
            return report,[dict(rows[i],packId=pack) for i in sorted(osm_ids)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","priority-evidence","soi-states","output-dir"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    require(not a.output_dir.exists(),"Choose fresh output directory")
    require(sha256(a.priority_evidence)==EVIDENCE_SHA,"Wrong reviewed priority evidence")
    require(sha256(a.release_dir/"manifest.json")==MANIFEST_SHA,"Wrong source manifest")
    require(sha256(a.soi_states)==SOI_SHA,"Wrong previously reviewed SOI reference")
    evidence=json.loads(a.priority_evidence.read_text(encoding="utf-8"))
    require(evidence["sourceManifestSha256"]==MANIFEST_SHA and evidence["reviewOnly"] is True
            and evidence["databaseModified"] is False,"Unexpected evidence provenance")
    entries={x["id"]:x for x in json.loads((a.release_dir/"manifest.json").read_text())["packs"]}
    items={x["packId"]:x for x in evidence["packs"]}
    features=feature_list(a.soi_states)
    results=[]; inputs={}
    for pack,spec in SPECS.items():
        print(f"Reviewing {pack} against the pinned SOI state reference...",flush=True)
        r,osm=review_pack(a.release_dir,items[pack],entries[pack],state_ref(features,spec))
        results.append(r); inputs[pack]=osm
        print(json.dumps({"packId":pack,"foreignAssignmentCount":r["foreignAssignmentCount"],
              "reviewedRecords":len(r["reviewedRecords"]),"osmCandidates":len(osm),
              "outsideSOI":len(r["outsideSOIRepresentativeRecords"]),
              "referenceDisagreements":len(r["referenceDisagreements"])},indent=2),flush=True)
    a.output_dir.mkdir(parents=True)
    report={"reviewOnly":True,"databaseModified":False,"sourceManifestSha256":MANIFEST_SHA,
            "priorityEvidenceSha256":EVIDENCE_SHA,"referenceSha256":SOI_SHA,
            "referenceSource":"https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states",
            "packs":results,
            "note":"Comparison to a specific SOI-derived reference and stored polygons, not a legal boundary or individual settlement identity determination. Invalid rings repaired only for diagnostic area calculations; actual containment follows the stored lookup convention."}
    (a.output_dir/"uk-jk-boundary-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for pack,rows in inputs.items():
        (a.output_dir/f"{pack.lower()}-osm-input.jsonl").write_text(
            "".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")
    print(f"Read-only review complete: {a.output_dir}",flush=True)


if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Read-only review of ten selected administrative objects in seven screened packs."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import tempfile

from pyproj import Transformer
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform, unary_union
from shapely.prepared import prep

from apply_india_name_corrections import require, read_db, integrity
from audit_india_names import COLUMNS
from collect_india_priority_evidence import inside
from review_bihar_foreign_boundaries import feature_list, repaired
from screen_india_packs import get_hits
from state_tools import sha256
from validate_geographic_pack import parse_ring

OLD_MANIFEST = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
CURRENT_MANIFEST = "946fde1df293655d96596ad60965f9bbad8726fde2699b583e8ef982920bd910"
EVIDENCE = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
REFERENCE = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
# Exact previously reviewed IDs, not a global name replacement list.
SPECS = {
    "AS": ("Assam", 2070, 259, {1846: ("peterpanenkoek", None), 1870: ("Karimganj", None)}),
    "CG": ("Chhattisgarh", 5210, 219, {5041: ("Kalahandi", "Odisha")}),
    "GJ": ("Gujarat", 4063, 739, {3773: ("Jhabua", "Madhya Pradesh")}),
    "MH": ("Maharashtra", 34577, 948, {
        33834: ("Karnataka - Maharashtra border", "Karnataka"), 34161: ("Seoni", "Madhya Pradesh")}),
    "OD": ("Odisha", 13798, 647, {13318: ("Srikakulam", "Andhra Pradesh")}),
    "RJ": ("Rajasthan", 36808, 543, {36428: ("Rewari", "Haryana"), 36455: ("Shivpuri", "Madhya Pradesh")}),
    "TN": ("Tamil Nadu", 22692, 990, {22395: ("Puducherry", "Puducherry")}),
}
ALIASES = {"Odisha": {"orissa"}, "Puducherry": {"pondicherry", "puducherry (ut)"},
           "Chhattisgarh": {"chattisgarh"}}
PROJECT = Transformer.from_crs("EPSG:4326", "EPSG:6933", always_xy=True).transform


def normal(s):
    return " ".join(s.strip().casefold().split()) if isinstance(s, str) else ""


def reference_for(features, name):
    aliases = {normal(name)} | ALIASES.get(name, set())
    matches = [f for f in features if any(normal(v) in aliases for v in f.get("properties", {}).values())]
    require(len(matches) == 1, f"Expected one SOI reference for {name}, found {len(matches)}")
    geom = repaired(shape(matches[0]["geometry"]))
    require(not geom.is_empty, f"Empty SOI reference for {name}")
    return geom


def area_km2(g):
    return round(transform(PROJECT, g).area / 1e6, 9)


def review_pack(base, entry, item, refs):
    pack = item["packId"]
    state, record_count, geometry_count, targets = SPECS[pack]
    archive = base / f"{pack}.db.gz"
    require(item["sourceVersion"] == entry["version"] == 4 and
            item["sourceSha256"] == entry["sha256"] == sha256(archive) and
            archive.stat().st_size == entry["compressedBytes"], f"{pack}: source archive mismatch")
    names = {state} | {other for _, other in targets.values() if other}
    reference_prepared = {n: prep(refs[n]) for n in names}
    prior = {a["record"]["id"]: a for a in item["adminCandidates"] if a["record"]["id"] in targets}
    require(set(prior) == set(targets), f"{pack}: prior evidence missing target")
    with tempfile.TemporaryDirectory(prefix=f"{pack}-district-review-") as tmp:
        path = Path(tmp) / f"{pack}.db"
        with gzip.open(archive, "rb") as src, path.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        require(path.stat().st_size == entry["uncompressedBytes"], f"{pack}: database size mismatch")
        with closing(read_db(path)) as conn:
            integrity(conn)
            meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
            require((meta["pack_id"], meta["pack_version"], meta["schema_version"]) ==
                    (pack, "4", "3"), f"{pack}: metadata mismatch")
            rows = {r[0]: dict(zip(COLUMNS, r)) for r in conn.execute(
                "SELECT " + ",".join(COLUMNS) + " FROM place ORDER BY id")}
            require(len(rows) == record_count, f"{pack}: place count mismatch")
            admins = {i: r for i, r in rows.items() if r["place_type"] == "administrative_boundary"}
            state_ids = {i for i, r in admins.items() if r["admin_level"] == "4"}
            home_ids = {i for i in state_ids if normal(admins[i]["name"]) == normal(state)}
            require(len(home_ids) == 1, f"{pack}: canonical state object missing or ambiguous")
            require(conn.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0] ==
                    geometry_count, f"{pack}: geometry count mismatch")
            geoms, polygons = {}, {}
            skipped = []
            for gid, pid, raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
                if pid not in admins:
                    continue
                try:
                    ring = parse_ring(raw)
                except (ValueError, TypeError):
                    skipped.append({"geometryId": gid, "placeId": pid})
                    continue
                g = Polygon([(lon, lat) for lat, lon in ring])
                valid = g.is_valid and not g.is_empty
                geoms[gid] = (pid, ring, prep(g) if valid else None)
                if pid in targets or pid in state_ids:
                    polygons[gid] = repaired(g)
            require(not any(x["placeId"] in set(targets) | state_ids for x in skipped),
                    f"{pack}: target/state geometry parsing failed")
            home_geom = unary_union([polygons[gid] for gid, (pid, _, _) in geoms.items() if pid in home_ids])
            require(not home_geom.is_empty, f"{pack}: empty canonical state geometry")
            # Review only exact assignments, prior contained points and the
            # selected objects. Verify all contained settlement identities using
            # the same ring convention as the nationwide inventory.
            results = []
            lookup_cache = {}

            def point_evidence(i):
                if i not in lookup_cache:
                    r = rows[i]
                    lat, lon = r["latitude"], r["longitude"]
                    require(lat is not None and lon is not None, f"{pack}: target {i} lacks a point")
                    p = Point(lon, lat)
                    hits = get_hits(conn, lat, lon, geoms)
                    lookup_cache[i] = {
                        "record": r,
                        "insideHomeSOI": bool(reference_prepared[state].covers(p)),
                        "matchingSOIReferences": sorted(n for n, g in reference_prepared.items() if g.covers(p)),
                        "distanceToHomeSOIBoundaryMetres": round(
                            # Compare the point against the nearest point on the boundary
                            # in geographic space; report approximate distance using WGS84.
                            home_boundary_distance(lon, lat, refs[state]), 2),
                        "insideStoredCanonicalState": bool(home_ids.intersection(hits)),
                        "insideAnyStoredLevel4": bool(state_ids.intersection(hits)),
                        "containingAdministrativePolygons": [
                            {"id": j, "name": admins[j]["name"], "level": admins[j]["admin_level"]}
                            for j in hits],
                    }
                return lookup_cache[i]

            for ident, (label, other) in targets.items():
                a = prior[ident]
                require(rows.get(ident) == a["record"] and rows[ident]["name"] == label and
                        ident in admins and rows[ident]["admin_level"] == "5",
                        f"{pack}: target row changed {ident}")
                affected = {i for i, r in rows.items() if r["district"] == label}
                affected_set = affected - set(admins)
                require(len(affected) == a["affectedHierarchyRows"] and
                        affected_set == set(a["affectedSettlementIds"]),
                        f"{pack}: district assignment evidence mismatch {ident}")
                for v in a["detailedAffectedRecords"]:
                    require(rows.get(v["record"]["id"]) == v["record"], f"{pack}: reviewed source row mismatch")
                owned = sorted(gid for gid, (pid, _, _) in geoms.items() if pid == ident)
                require(owned and owned == [g["geometryId"] for g in a["geometryEvidence"]],
                        f"{pack}: geometry ownership mismatch {ident}")
                contained = set()
                ring_details = []
                for gid in owned:
                    _, ring, ready = geoms[gid]
                    ymin, xmin, ymax, xmax = (min(p[0] for p in ring), min(p[1] for p in ring),
                                               max(p[0] for p in ring), max(p[1] for p in ring))
                    hits = {i for i, r in rows.items() if i not in admins and
                            r["latitude"] is not None and r["longitude"] is not None and
                            ymin <= r["latitude"] <= ymax and xmin <= r["longitude"] <= xmax and
                            inside(ring, ready, r["latitude"], r["longitude"])}
                    contained.update(hits)
                    ring_details.append({"geometryId": gid, "polygonValid": ready is not None,
                                         "containedSettlementIds": sorted(hits)})
                require(contained == set(a["containedSettlementIds"]),
                        f"{pack}: contained settlement evidence mismatch {ident}")
                poly = unary_union([polygons[gid] for gid in owned])
                require(not poly.is_empty, f"{pack}: empty diagnostic polygon {ident}")
                selected = affected | contained | {ident}
                if pack == "AS" and ident == 1870:
                    # District and town have distinct official naming history from
                    # the revenue circle. Capture all exact old/new fields.
                    selected |= {i for i, r in rows.items() if
                                 any(normal(r[k]) in {"karimganj", "sribhumi"} for k in
                                     ("name", "district", "sub_district"))}
                details = [dict(point_evidence(i), assignedDistrict=i in affected,
                                containedSettlement=i in contained) for i in sorted(selected)]
                area = {"targetKm2": area_km2(poly),
                        "insideCanonicalStateKm2": area_km2(poly.intersection(home_geom)),
                        "insideHomeSOIKm2": area_km2(poly.intersection(refs[state])),
                        "outsideHomeSOIKm2": area_km2(poly.difference(refs[state]))}
                if other:
                    area["insideNamedOtherStateSOIKm2"] = area_km2(poly.intersection(refs[other]))
                results.append({"record": rows[ident], "reason": a["reason"], "otherStateReference": other,
                                "geometryEvidence": ring_details, "areaComparisonKm2": area,
                                "districtAssignmentCount": len(affected), "affectedSettlementCount": len(affected_set),
                                "containedSettlementCount": len(contained), "reviewedRecords": details,
                                "referenceDisagreementIds": [d["record"]["id"] for d in details if
                                    d["insideHomeSOI"] != d["insideStoredCanonicalState"]],
                                "outsideHomeSOIIds": [d["record"]["id"] for d in details if not d["insideHomeSOI"]]})
            return {"packId": pack, "sourceVersion": entry["version"], "sourceSha256": entry["sha256"],
                    "records": len(rows), "geometryRows": geometry_count,
                    "canonicalStateObjectIds": sorted(home_ids),
                    "otherStoredLevel4Objects": [admins[i] for i in sorted(state_ids - home_ids)],
                    "unparsedOtherAdministrativeGeometries": skipped,
                    "referenceNames": sorted(names), "targets": results}


def home_boundary_distance(lon, lat, ref):
    from pyproj import Geod
    from shapely.ops import nearest_points
    p = Point(lon, lat)
    q = nearest_points(p, ref.boundary)[1]
    return abs(Geod(ellps="WGS84").inv(lon, lat, q.x, q.y)[2])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("release-dir", "current-manifest", "priority-evidence", "soi-states", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    a = parser.parse_args()
    require(not a.output.exists(), "Choose a fresh output report path")
    base_manifest = a.release_dir / "manifest.json"
    require(sha256(base_manifest) == OLD_MANIFEST, "Wrong nationwide baseline")
    require(sha256(a.current_manifest) == CURRENT_MANIFEST, "Wrong reviewed current manifest")
    require(sha256(a.priority_evidence) == EVIDENCE, "Wrong priority evidence")
    require(sha256(a.soi_states) == REFERENCE, "Wrong previously reviewed SOI reference")
    old = {x["id"]: x for x in json.loads(base_manifest.read_text())["packs"]}
    current = {x["id"]: x for x in json.loads(a.current_manifest.read_text())["packs"]}
    require(len(old) == len(current) == 36 and old.keys() == current.keys(), "Manifest pack inventory changed")
    require({k for k in old if old[k] != current[k]} == {"UK", "JK"}, "Unexpected manifest changes")
    evidence = json.loads(a.priority_evidence.read_text(encoding="utf-8"))
    require(evidence["sourceManifestSha256"] == OLD_MANIFEST and evidence["reviewOnly"] is True
            and evidence["databaseModified"] is False, "Wrong evidence provenance")
    items = {p["packId"]: p for p in evidence["packs"]}
    features = feature_list(a.soi_states)
    ref_names = {s[0] for s in SPECS.values()} | {other for s in SPECS.values()
                 for _, other in s[3].values() if other}
    refs = {name: reference_for(features, name) for name in sorted(ref_names)}
    results = []
    for pack in SPECS:
        print(f"Reviewing {pack}: {len(SPECS[pack][3])} selected administrative objects", flush=True)
        result = review_pack(a.release_dir, current[pack], items[pack], refs)
        results.append(result)
        for t in result["targets"]:
            print(json.dumps({"packId": pack, "placeId": t["record"]["id"], "name": t["record"]["name"],
                              "districtAssignments": t["districtAssignmentCount"],
                              "containedSettlements": t["containedSettlementCount"],
                              "reviewedRecords": len(t["reviewedRecords"]),
                              "outsideHomeSOI": len(t["outsideHomeSOIIds"]),
                              "stateDisagreements": len(t["referenceDisagreementIds"]),
                              "areaComparisonKm2": t["areaComparisonKm2"]}, ensure_ascii=False), flush=True)
    report = {"reviewOnly": True, "databaseModified": False, "sourceManifestSha256": OLD_MANIFEST,
              "reviewedCurrentManifestSha256": CURRENT_MANIFEST, "priorityEvidenceSha256": EVIDENCE,
              "referenceSha256": REFERENCE,
              "referenceSource": "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states",
              "packs": results, "note": "Pinned state reference is diagnostic, not an exact surveyed border. "
                  "Invalid rings repaired in memory for area only; lookup uses original source ring convention. "
                  "Point distances are approximate. No automatic district or settlement reassignment."}
    with a.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)
        out.write("\n")
    print(f"Read-only review complete: {a.output}", flush=True)


if __name__ == "__main__":
    main()

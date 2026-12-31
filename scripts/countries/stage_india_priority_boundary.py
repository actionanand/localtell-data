#!/usr/bin/env python3
"""Review-only India territorial reference, foreign exclusion mask, JK/LA candidates.

No download, publish, or catalog activation. Exact historical inputs are required.
The SOI-derived claim reference is not an assertion about effective administration.
"""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shapely import make_valid, transform, normalize
from shapely.geometry import Point, Polygon, mapping, shape
from shapely.ops import unary_union
from shapely.prepared import prep
from pyproj import Transformer

from stage_tamil_pilot import gzip_file, meta_for, require, sha256, verify_archive
from stage_wb_enclave_correction import hole_free, parts, ring_text
from stage_india_local_border_corrections import parity_polygon
from test_locality_lookup import contains, distance_meters, parse_ring, SETTLEMENT_TYPES

SOURCE_SHA = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
MANIFEST_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
NAMES_SHA = "cddea759c764b772cb86b4f7f6ce509e2a1cdcb642b1265437b87722bd262ddc"
BORDER = ("JK", "LA", "PB", "RJ", "GJ", "HP", "UK", "SK", "AR")
CANDIDATES = ("JK", "LA")
LGD = {1:"JK",2:"HP",3:"PB",4:"CH",5:"UK",6:"HR",7:"DL",8:"RJ",9:"UP",10:"BR",
       11:"SK",12:"AR",13:"NL",14:"MN",15:"MZ",16:"TR",17:"ML",18:"AS",19:"WB",20:"JH",
       21:"OD",22:"CG",23:"MP",24:"GJ",27:"MH",28:"AP",29:"KA",30:"GA",31:"LD",32:"KL",
       33:"TN",34:"PY",35:"AN",36:"TS",37:"LA",38:"DH"}
GATE = """SELECT p.id,p.name,g.id,g.geometry FROM place p JOIN place_geometry g
          ON p.id=g.place_id WHERE p.place_type='administrative_boundary'
          AND p.admin_level='4' ORDER BY g.id"""
PROJ = Transformer.from_crs("EPSG:4326", "+proj=laea +lat_0=25 +lon_0=80 +datum=WGS84 +units=m +no_defs",
                            always_xy=True)
WITNESSES = {"Srinagar": (34.08,74.8,"JK"), "Leh": (34.15,77.58,"LA"),
             "Muzaffarabad": (34.37,73.47,"JK"), "Mirpur": (33.14,73.75,"JK"),
             "Gilgit": (35.92,74.31,"LA"), "Skardu": (35.30,75.63,"LA"),
             "Aksai Chin sample": (35.2,79.3,"LA")}


def km2(g):
    return transform(g, PROJ.transform, interleaved=False).area / 1e6


def json_write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def polygonal(g):
    p = unary_union(parts(g))
    require(not p.is_empty and p.is_valid and p.area > 0, "Invalid polygonal coverage")
    return p


def reference(path):
    require(sha256(path) == SOURCE_SHA, "Wrong SOI-derived source snapshot")
    states, features, repairs = {}, [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        f = json.loads(line)
        prop = f["properties"]
        g = shape(f["geometry"])
        if not g.is_valid:
            repairs.append(prop["STATE_C"])
            g = make_valid(g)
        g = polygonal(g)
        code = LGD.get(prop["State_LGD"])
        if code:
            require(code not in states, f"Duplicate state {code}")
            states[code] = g
        features.append({"type":"Feature","properties":{"packId":code,"referenceName":prop["STATE_C"],
                          "referenceRole":"territorial-reference-not-locality-coverage"}, "geometry":mapping(normalize(g))})
    require(set(states) == set(LGD.values()), "Reference state coverage differs")
    require(all(g.is_valid for g in states.values()), "Invalid reference state")
    return states, features, repairs, polygonal(unary_union([shape(f["geometry"]) for f in features]))


def db_integrity(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failed")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "Foreign key failure")


def gate(db):
    rows = db.execute(GATE).fetchall()
    require(bool(rows), "Missing level-4 geometry")
    polys = []
    invalid = []
    for _, _, gid, raw in rows:
        p = Polygon([(x,y) for y,x in parse_ring(raw)])
        if not p.is_valid:
            invalid.append(gid)
            p = parity_polygon(raw)
        polys.append(p)
    return rows, polygonal(unary_union(polys)), invalid


def table(db, name):
    order = "place_id,field" if name == "localized_place_name" else "1"
    return db.execute(f"SELECT * FROM {name} ORDER BY {order}").fetchall()


def metadata(db, entry):
    db_integrity(db)
    data = dict(db.execute("SELECT key,value FROM pack_meta"))
    require((data["schema_version"],data["pack_id"],data["pack_version"]) ==
            ("3",entry["id"],str(entry["version"])), "Base pack identity mismatch")


def archive_entry(path, raw):
    return {"file":path.name, "sha256":sha256(path), "compressedBytes":path.stat().st_size,
            "uncompressedBytes":raw.stat().st_size}


def write_geojson_gz(out, name, obj):
    path = out / name
    data = (json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n").encode()
    with path.open("xb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0, compresslevel=9) as gz:
        gz.write(data)
    require(json.loads(gzip.decompress(path.read_bytes())) == json.loads(data), "GeoJSON roundtrip differs")
    return {"file":name,"sha256":sha256(path),"compressedBytes":path.stat().st_size}


def points_displaced(db, old, ref):
    ready, prior = prep(ref), prep(old)
    hits = []
    for pid,name,typ,lat,lon in db.execute("SELECT id,name,place_type,latitude,longitude FROM place WHERE latitude IS NOT NULL AND longitude IS NOT NULL ORDER BY id"):
        pt=Point(lon,lat)
        if prior.covers(pt) and not ready.covers(pt):
            hits.append({"placeId":pid,"name":name,"type":typ,"latitude":lat,"longitude":lon})
    return hits


def legacy_nearest(db, lat, lon):
    # Android's current resolver uses the nearest 16 by squared degrees, then
    # great-circle distance, with no distance limit. No fabricated place.
    q = ",".join("?" for _ in SETTLEMENT_TYPES)
    results = db.execute(f"""SELECT id,name,latitude,longitude FROM place
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND lower(place_type) IN ({q})
        ORDER BY ((latitude-?)*(latitude-?))+((longitude-?)*(longitude-?)),id LIMIT 16""",
        (*SETTLEMENT_TYPES,lat,lat,lon,lon)).fetchall()
    if not results:
        return None
    pid,name,y,x = min(results,key=lambda r:(distance_meters(lat,lon,r[2],r[3]),r[0]))
    return {"placeId":pid,"name":name,"distanceKm":round(distance_meters(lat,lon,y,x)/1000,3)}


def stage_candidate(src, out_db, entry, ref):
    """Only replace canonical gate; preserve the exact prior locality gate separately."""
    shutil.copyfile(src,out_db)
    with closing(sqlite3.connect(src)) as before, closing(sqlite3.connect(out_db)) as after:
        metadata(before,entry)
        old_rows, old, invalid = gate(before)
        require(len(old_rows)==1 and not invalid and ref.geom_type=="Polygon",
                "JK/LA gate shape has changed; re-review")
        pid,name,gid,old_text = old_rows[0]
        require(ref.is_valid, "Reference polygon invalid")
        texts=[ring_text(p) for p in hole_free(ref)]
        polygons=[Polygon([(x,y) for y,x in parse_ring(raw)]) for raw in texts]
        rebuilt=unary_union(polygons)
        require(all(p.is_valid and not p.interiors for p in polygons) and rebuilt.symmetric_difference(ref).area < 1e-12,
                "Serialization changed claimed boundary")
        after.execute("PRAGMA foreign_keys=ON")
        after.execute("CREATE TABLE locality_lookup_gate (id INTEGER PRIMARY KEY, geometry TEXT NOT NULL)")
        after.execute("INSERT INTO locality_lookup_gate VALUES (?,?)",(gid,old_text))
        next_id=after.execute("SELECT MAX(id)+1 FROM place_geometry").fetchone()[0]
        gate_ids=[gid]+list(range(next_id,next_id+len(texts)-1))
        for idx,(new_id,text,poly) in enumerate(zip(gate_ids,texts,polygons)):
            left,bottom,right,top=poly.bounds
            if idx == 0:
                after.execute("UPDATE place_geometry SET geometry=? WHERE id=?",(text,new_id))
                after.execute("UPDATE place_geometry_rtree SET min_lat=?,max_lat=?,min_lng=?,max_lng=? WHERE id=?",
                              (bottom,top,left,right,new_id))
            else:
                after.execute("INSERT INTO place_geometry(id,place_id,geometry) VALUES (?,?,?)",(new_id,pid,text))
                after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(new_id,bottom,top,left,right))
        after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version'",(str(entry["version"]+1),))
        after.executemany("INSERT INTO pack_meta VALUES (?,?)",[
            ("territorial_boundary_reference_sha256",SOURCE_SHA),
            ("territorial_boundary_review_only","true"),
            ("territorial_boundary_mode","reference-with-original-locality-gate")])
        after.commit()
        db_integrity(after)
        require(table(before,"place")==table(after,"place"), "Canonical names/IDs changed")
        for tab in ("place_geometry","place_geometry_rtree"):
            original=[r for r in table(before,tab) if r[0]!=gid]
            retained=[r for r in table(after,tab) if r[0] not in gate_ids]
            require(original==retained, f"Non-gate {tab} changed")
        require(table(after,"locality_lookup_gate")==[(gid,old_text)], "Original locality eligibility lost")
        for new_id,poly in zip(gate_ids,polygons):
            left,bottom,right,top=poly.bounds
            idx=after.execute("SELECT min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree WHERE id=?",(new_id,)).fetchone()
            require(idx[0]<=bottom<=top<=idx[1] and idx[2]<=left<=right<=idx[3], "RTree does not enclose gate")
        after_rows, after_geom, _=gate(after)
        require(after_geom.symmetric_difference(ref).area < 1e-12, "Stored gate differs from reference")
        regs={}
        for label,(lat,lon,code) in WITNESSES.items():
            if code != entry["id"]: continue
            require(any(contains(parse_ring(row[3]),lat,lon) for row in after_rows),f"Missing reference witness {label}")
            known=contains(parse_ring(old_text),lat,lon)
            regs[label]={"coordinate":[lat,lon],"claimGate":True,"oldLocalityGate":known,
                         "safeFutureResult":"existing-locality-lookup" if known else "region-only-no-locality",
                         "legacyNearestIfNoSettlementPolygon":None if known else legacy_nearest(after,lat,lon)}
        return {"unchangedPlaceRows":len(table(before,"place")),"statePlaceId":pid,"stateGeometryIds":gate_ids,
                "oldGateKm2":km2(old),"correctedGateKm2":km2(after_geom),
                "newlyOutsideExistingRepresentatives":points_displaced(before,old,ref),
                "witnesses":regs}


def stage_names(source, target, entry, base_entry, new_base, base_db):
    require(entry["basePackVersion"]==base_entry["version"] and
            entry["basePackSha256"]==base_entry["sha256"],"Old sidecar does not match base")
    verify_archive(source,entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],target)
    with closing(sqlite3.connect(target)) as db, closing(sqlite3.connect(base_db)) as base:
        db_integrity(db)
        require(dict(db.execute("SELECT key,value FROM pack_meta"))==meta_for(entry),"Sidecar metadata differs")
        before=table(db,"localized_place_name")
        ids={(r[0],field) for r in base.execute("SELECT id,name,sub_district,district,state FROM place")
             for field,value in zip(("name","sub_district","district","state"),r[1:]) if value and value.strip()}
        require({(r[0],r[1]) for r in before}==ids and len(before)==len(ids),"Sidecar coverage mismatch")
        new={"packId":entry["packId"],"language":entry["language"],"version":entry["version"]+1,
             "basePackVersion":base_entry["version"]+1,"basePackSha256":new_base["sha256"]}
        db.executemany("UPDATE pack_meta SET value=? WHERE key=?",
                       [(v,k) for k,v in meta_for(new).items()])
        db.commit()
        db_integrity(db)
        require(table(db,"localized_place_name")==before, "Localized text/provenance changed")
        require(dict(db.execute("SELECT key,value FROM pack_meta"))==meta_for(new),"New sidecar metadata differs")
        return new,len(before)


def build(args):
    require(not args.output.exists(),"Choose a new output directory")
    require(sha256(args.base/"manifest.json")==MANIFEST_SHA and sha256(args.catalog)==NAMES_SHA,
            "Live manifest or sidecar catalog changed; do not rebase automatically")
    manifest=json.loads((args.base/"manifest.json").read_text())
    entries={e["id"]:e for e in manifest["packs"]}
    require(set(entries)==set(LGD.values()) and len(entries)==len(manifest["packs"]), "Base manifest IDs differ")
    names=json.loads(args.catalog.read_text())
    require(names["countryCode"]=="IN" and len(names["packs"])==72,"Names catalog differs")
    states,features,repairs,national=reference(args.reference)
    with tempfile.TemporaryDirectory(prefix="india-priority-") as tmp:
        root=Path(tmp); shapes={}; info={}
        for k,e in sorted(entries.items()):
            raw=root/f"{k}.db"
            verify_archive(args.base/f"{k}.db.gz",e["sha256"],e["compressedBytes"],e["uncompressedBytes"],raw)
            with closing(sqlite3.connect(raw)) as db:
                metadata(db,e);rows,shapes[k],invalid=gate(db)
                require(not invalid,f"Unexpected invalid live level-4 ring {k}")
                info[k]={"version":e["version"],"archiveSha256":e["sha256"],"gateRings":len(rows)}
                print(f"PASS source {k}: archive, SQLite, exact identity and gate",flush=True)
        print("Building full territorial reference and conservative foreign exclusion mask...",flush=True)
        actual=polygonal(unary_union(list(shapes.values())))
        exclusion=polygonal(unary_union([national,actual]))
        require(national.difference(exclusion).area<1e-12 and actual.difference(exclusion).area<1e-12,
                "Foreign exclusion omits India reference or existing India footprint")
        stage=root/"staged";stage.mkdir()
        report={"reviewOnly":True,"published":False,"publicationBlocked":True,
                "sourceSha256":SOURCE_SHA,"baseManifestSha256":MANIFEST_SHA,"namesCatalogSha256":NAMES_SHA,
                "basePacks":info,"referenceTopologyRepairs":repairs,"borderAudit":{},"candidates":{},"sidecars":[]}
        for k in BORDER:
            ref,old=states[k],shapes[k]
            with closing(sqlite3.connect(root/f"{k}.db")) as db:
                report["borderAudit"][k]={
                    "referenceKm2":round(km2(ref),6),"publishedGateKm2":round(km2(old),6),
                    "referenceMissingFromPackKm2":round(km2(ref.difference(old)),6),
                    "referenceMissingFromAllIndiaKm2":round(km2(ref.difference(actual)),6),
                    "publishedGateOutsideNationalReferenceKm2":round(km2(old.difference(national)),6),
                    "publishedGateOutsideOwnReferenceKm2":round(km2(old.difference(ref)),6),
                    "newlyOutsideExistingRepresentatives":points_displaced(db,old,ref)}
        print("Writing audited reference and exclusion geometry...",flush=True)
        report["referenceLayer"]=write_geojson_gz(stage,"india-territorial-reference.geojson.gz",
                              {"type":"FeatureCollection","features":features})
        report["foreignExclusionLayer"]=write_geojson_gz(stage,"india-priority-exclusion.geojson.gz",
                              {"type":"Feature","properties":{"role":"conservative-exclusion-not-sovereignty",
                                  "sourceSha256":SOURCE_SHA,"manifestSha256":MANIFEST_SHA},
                               "geometry":mapping(normalize(exclusion))})
        # Do not use these files as a public manifest: they have no downloadUrl.
        for k in CANDIDATES:
            raw=root/f"{k}-candidate.db"
            result=stage_candidate(root/f"{k}.db",raw,entries[k],states[k])
            archived=stage/f"{k}-review-v{entries[k]['version']+1}.db.gz"
            gzip_file(raw,archived)
            result["archive"]={"id":k,"version":entries[k]["version"]+1,**archive_entry(archived,raw)}
            report["candidates"][k]=result
            for entry in names["packs"]:
                if entry["packId"]!=k:continue
                p=root/f"{k}-{entry['language']}-names.db"
                e,count=stage_names(args.names/entry["downloadUrl"].rsplit("/",1)[1],p,entry,entries[k],
                                    result["archive"],root/f"{k}.db")
                archived=stage/f"{k}-{entry['language']}-review-base-v{e['basePackVersion']}-names-v{e['version']}.db.gz"
                gzip_file(p,archived)
                report["sidecars"].append({**e,**archive_entry(archived,p),"unchangedLocalizedRows":count})
        print("PASS JK/LA gate and language candidate staging",flush=True)
        require(len(report["sidecars"])==4,"Expected four exact language offers")
        json_write(stage/"review-report.json",report)
        sums="".join(f"{sha256(p)}  {p.name}\n" for p in sorted(stage.iterdir()))
        (stage/"SHA256SUMS").write_text(sums,encoding="utf-8")
        args.output.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(stage,args.output)
    print(f"PASS: 36 live archives, 9 border audits, 2 review-only boundaries, 4 unchanged/rebound language packs: {args.output}")
    print("Publication blocked: current Android resolver ignores locality_lookup_gate; no production changes.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("base","reference","catalog","names","output"):
        p.add_argument("--"+flag,type=Path,required=True)
    build(p.parse_args())


if __name__=="__main__":
    main()

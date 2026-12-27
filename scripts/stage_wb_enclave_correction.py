#!/usr/bin/env python3
"""Build a separate WB v4 geographic QA candidate from the reviewed name candidate.

Clip only the known Dahagram-Angorpota overlap, using the existing OSM-derived
union polygon. No source archive or database is edited.
"""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import split, unary_union

from apply_india_name_corrections import read_db, require, integrity, verify_unchanged
from audit_india_names import COLUMNS
from check_india_name_lookup import WB_POINTS, lookup
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains, parse_ring

TARGETS = (850, 1543, 5266)
CLIP = {120: 4893, 126: 4898, 399: 4988}
ENCLAVE = 764
REVIEWED_AREA = 0.0017151728365550124
EPS = 1e-10

def polygon(ring):
    p = Polygon([(lon, lat) for lat, lon in parse_ring(ring)])
    require(p.is_valid and not p.is_empty and p.area > 0, "Invalid reviewed polygon")
    return p

def parts(shape):
    if shape.geom_type == "Polygon":
        return [shape] if not shape.is_empty else []
    if shape.geom_type in ("MultiPolygon", "GeometryCollection"):
        return [p for g in shape.geoms for p in parts(g)]
    return []

def hole_free(shape):
    """Split at an interior hole point; do not drop any area or fill holes."""
    queue = parts(shape)
    result = []
    while queue:
        p = queue.pop()
        if not p.interiors:
            result.append(p)
            continue
        hole = Polygon(p.interiors[0])
        x, y = hole.representative_point().coords[0]
        xmin, ymin, xmax, ymax = p.bounds
        cutters = [
            LineString([(xmin-1, y), (xmax+1, y)]),
            LineString([(x, ymin-1), (x, ymax+1)]),
        ]
        for cutter in cutters:
            fragments = parts(split(p, cutter))
            if len(fragments) > 1 and sum(len(g.interiors) for g in fragments) < len(p.interiors):
                queue.extend(fragments)
                break
        else:
            raise ValueError("Could not represent polygon holes as simple rings")
    require(result and all(p.is_valid and not p.interiors for p in result), "Invalid hole-free output")
    require(unary_union(result).symmetric_difference(shape).area <= EPS, "Splitting changed coverage")
    return sorted(result, key=lambda p: p.bounds)

def ring_text(p):
    return ";".join(f"{y:.15g},{x:.15g}" for x, y in p.exterior.coords)

def table(conn, name):
    return {row[0]: tuple(row) for row in conn.execute(f"SELECT * FROM {name}")}

def state_geometry(conn):
    return [row[0] for row in conn.execute("""SELECT g.geometry FROM place_geometry g
        JOIN place p ON p.id=g.place_id
        WHERE p.admin_level='4' AND p.place_type='administrative_boundary'""")]

def lookup_state(rings, lat, lon):
    return any(contains(ring, lat, lon) for ring in rings)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("release-dir", "mapping", "name-candidate-dir", "output-dir"):
        ap.add_argument("--"+name, required=True, type=Path)
    args = ap.parse_args()
    release, mapping, names, out = args.release_dir, args.mapping, args.name_candidate_dir, args.output_dir
    require(not out.exists(), "Choose a new output directory")
    m = json.loads(mapping.read_text(encoding="utf-8"))
    require(m["packId"] == "WB" and m["sourceVersion"] == 3 and m["expectedRecords"] == 5269, "Unexpected mapping")
    require(len(m["changes"]) == 14, "Incorrect reviewed name count")
    require(tuple(sorted(x["original"]["id"] for x in m["pendingGeographicReview"])) == TARGETS, "Incorrect pending register")
    require(sha256(release/"manifest.json") == m["sourceManifestSha256"], "Wrong baseline manifest")
    original_manifest = json.loads((release/"manifest.json").read_text())
    source_entry = next(p for p in original_manifest["packs"] if p["id"] == "WB")
    require(source_entry["version"] == 3 and sha256(release/"WB.db.gz") == source_entry["sha256"] == m["sourceSha256"], "Wrong baseline archive")
    name_manifest = json.loads((names/"manifest.json").read_text())
    name_entry = next(p for p in name_manifest["packs"] if p["id"] == "WB")
    require(name_entry["version"] == 4 and name_entry["sha256"] == sha256(names/"WB.db.gz") and gzip_matches(names/"WB.db", names/"WB.db.gz"), "Unverified name candidate")
    require([p for p in original_manifest["packs"] if p["id"]!="WB"] == [p for p in name_manifest["packs"] if p["id"]!="WB"], "Other packs changed")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".wb-enclave-",dir=out.parent) as temp:
        root = Path(temp)
        original = root/"original.db"
        stage = root/"candidate"
        stage.mkdir()
        db = stage/"WB.db"
        with gzip.open(release/"WB.db.gz","rb") as src, original.open("wb") as dest:
            shutil.copyfileobj(src,dest)
        replacements = {c["original"]["id"]:f'{c["original"]["name"]} ({c["romanized"]})' for c in m["changes"]}
        with closing(read_db(original)) as before, closing(read_db(names/"WB.db")) as named:
            verify_unchanged(before,named,replacements,4)
        shutil.copyfile(names/"WB.db",db)
        print("[15%] Verified pinned baseline and name-only candidate",flush=True)
        with closing(read_db(names/"WB.db")) as before, closing(sqlite3.connect(db)) as after:
            after.execute("PRAGMA foreign_keys=ON")
            integrity(before)
            places=table(before,"place")
            geoms=table(before,"place_geometry")
            indexes=table(before,"place_geometry_rtree")
            require(len(places)==5269 and len(geoms)==767, "Unexpected review counts")
            for item in m["pendingGeographicReview"]:
                row=item["original"]
                actual=before.execute("SELECT "+",".join(COLUMNS)+" FROM place WHERE id=?",(row["id"],)).fetchone()
                require(dict(zip(COLUMNS,actual))==row,"Pending record identity mismatch")
            require(geoms[ENCLAVE][1]==5266,"Wrong stored enclave geometry")
            enclave=polygon(geoms[ENCLAVE][2])
            require(abs(enclave.area-REVIEWED_AREA)<=EPS,"Enclave polygon differs from review")
            overlap_ids=[]
            for gid, pid, text in geoms.values():
                raw=Polygon([(lon,lat) for lat,lon in parse_ring(text)])
                if raw.intersects(enclave):
                    require(raw.is_valid,"Invalid overlapping polygon")
                    if raw.intersection(enclave).area>EPS:
                        overlap_ids.append(gid)
            require(set(overlap_ids)==set(CLIP)|{ENCLAVE},"Unexpected overlapping geometry")
            for gid,pid in CLIP.items():
                require(geoms[gid][1]==pid and abs(polygon(geoms[gid][2]).intersection(enclave).area-enclave.area)<=EPS,"Unexpected reviewed overlap")
            coords=list(before.execute("SELECT id,latitude,longitude FROM place WHERE latitude IS NOT NULL AND longitude IS NOT NULL"))
            require({pid for pid,lat,lon in coords if enclave.covers(Point(lon,lat))}==set(TARGETS),"Unexpected records inside enclave")
            require({gid for gid,pid,text in geoms.values() if pid in TARGETS}=={ENCLAVE},"Unexpected target geometry")
            new_geoms={}
            nextid=max(geoms)+1
            with after:
                for gid,pid in CLIP.items():
                    expected=polygon(geoms[gid][2]).difference(enclave)
                    fragments=hole_free(expected)
                    encoded=[ring_text(p) for p in fragments]
                    rebuilt=unary_union([polygon(t) for t in encoded])
                    require(rebuilt.symmetric_difference(expected).area<=EPS and rebuilt.intersection(enclave).area<=EPS,"Encoded polygon changed coverage")
                    after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,))
                    after.execute("DELETE FROM place_geometry WHERE id=?",(gid,))
                    for i,text in enumerate(encoded):
                        new_id=gid if i==0 else nextid
                        if i: nextid+=1
                        after.execute("INSERT INTO place_geometry VALUES (?,?,?)",(new_id,pid,text))
                        xmin,ymin,xmax,ymax=polygon(text).bounds
                        after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(new_id,ymin,ymax,xmin,xmax))
                        new_geoms[new_id]=(new_id,pid,text)
                after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(ENCLAVE,))
                after.execute("DELETE FROM place_geometry WHERE id=?",(ENCLAVE,))
                after.executemany("DELETE FROM place WHERE id=?",[(i,) for i in TARGETS])
            integrity(after)
            require(table(after,"place")=={k:v for k,v in places.items() if k not in TARGETS},"Unapproved place change")
            expected_geoms={k:v for k,v in geoms.items() if k not in set(CLIP)|{ENCLAVE}}
            expected_geoms.update(new_geoms)
            require(table(after,"place_geometry")==expected_geoms,"Unapproved geometry change")
            after_indexes=table(after,"place_geometry_rtree")
            require(set(after_indexes)==set(expected_geoms),"RTree geometry mismatch")
            require(all(after_indexes[k]==v for k,v in indexes.items() if k not in set(CLIP)|{ENCLAVE}),"Unapproved RTree change")
            require(table(after,"pack_meta")==table(before,"pack_meta"),"Metadata changed")
            sql="SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
            require(before.execute(sql).fetchall()==after.execute(sql).fetchall(),"Schema changed")
            for gid in new_geoms:
                _,lo,hi,left,right=after_indexes[gid]
                xmin,ymin,xmax,ymax=polygon(new_geoms[gid][2]).bounds
                require(lo<=ymin<=ymax<=hi and left<=xmin<=xmax<=right,"RTree bounds invalid")
            print("[60%] Clipped only three reviewed administrative polygons; removed three foreign records",flush=True)
            old_rings=[parse_ring(t) for t in state_geometry(before)]
            new_rings=[parse_ring(t) for t in state_geometry(after)]
            # Only the one affected state polygon changed. Compare state coverage
            # near the enclave, and preserve every retained representative point.
            from shapely.prepared import prep
            old_state=prep(unary_union([Polygon([(x,y) for y,x in ring]) for ring in old_rings]))
            new_state=prep(unary_union([Polygon([(x,y) for y,x in ring]) for ring in new_rings]))
            for pid,lat,lon in coords:
                if pid in TARGETS:
                    require(not lookup_state(new_rings,lat,lon),"Foreign coordinate still resolves inside WB")
                else:
                    point=Point(lon,lat)
                    require(old_state.contains(point)==new_state.contains(point),f"State coverage changed at retained row {pid}")
            xmin,ymin,xmax,ymax=enclave.bounds
            dx=(xmax-xmin)/20; dy=(ymax-ymin)/20
            inside=outside=0
            for iy in range(-2,23):
                for ix in range(-2,23):
                    x=xmin+(ix+.5)*dx; y=ymin+(iy+.5)*dy
                    pt=Point(x,y)
                    if enclave.boundary.distance(pt)<1e-8: continue
                    if enclave.contains(pt):
                        require(not lookup_state(new_rings,y,x),"Enclave sample still resolves inside WB")
                        inside+=1
                    elif old_state.contains(pt):
                        require(lookup_state(new_rings,y,x),"Nearby Indian coverage changed")
                        outside+=1
            require(inside>0 and outside>0,"Missing geographic control samples")
            geometry_count=len(expected_geoms)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),"--expected-pack-id","WB","--expected-state-code","IN-WB"],check=True)
        for item in m["pendingGeographicReview"]:
            row=item["original"]
            result=subprocess.check_output([sys.executable,str(Path(__file__).with_name("test_locality_lookup.py")),str(db),"--lat",str(row["latitude"]),"--lon",str(row["longitude"])],text=True)
            require(result.strip()=="resolution_method: outside_pack","Enclave lookup failed")
        checks = [(str(c["original"]["id"]), c["original"]["latitude"], c["original"]["longitude"]) for c in m["changes"]] + WB_POINTS
        for label, lat, lon in checks:
            require(lookup(names/"WB.db",lat,lon)==lookup(db,lat,lon),f"Name regression after geographic correction: {label}")
        print(f"[85%] Geographic validation and {len(checks)} retained name regressions passed; packaging QA candidate",flush=True)
        archive=stage/"WB.db.gz"
        gzip_deterministic(db,archive)
        require(gzip_matches(db,archive),"Gzip round trip failed")
        name_entry.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
        (stage/"manifest.json").write_text(json.dumps(name_manifest,indent=2)+"\n")
        report={"packId":"WB","sourceVersion":3,"candidateVersion":4,"reviewOnly":True,"releaseReady":False,
          "sourceSha256":source_entry["sha256"],"sourceManifestSha256":m["sourceManifestSha256"],
          "candidateSha256":name_entry["sha256"],"totalPlaces":5266,"nameChanges":14,
          "removedForeignPlaceIds":list(TARGETS),"clippedGeometryIds":list(CLIP),"removedEnclaveGeometryId":ENCLAVE,
          "geometryRows":geometry_count,"retainedRepresentativePointChecks":len(coords)-3,
          "nameCoordinateRegressions":len(checks),"enclaveCoordinateChecks":3,"enclaveInteriorSamples":inside,"nearbyIndianSamples":outside,
          "otherRowsGeometryAndSchemaUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,
          "otherManifestEntriesUnchanged":True,"releasePublished":False,
          "note":"Stored OSM-derived enclave polygon used; not a new survey or a complete international border audit."}
        (stage/"enclave-correction-report.json").write_text(json.dumps(report,indent=2)+"\n")
        stage.rename(out)
    print(json.dumps(report,indent=2))
    print("[100%] QA candidate only. Nothing published.")
if __name__=="__main__":
    main()

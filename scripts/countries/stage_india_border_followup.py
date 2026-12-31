#!/usr/bin/env python3
"""Stage the seven remaining India border reference packs, never activate them.

The original locality gates and every canonical/localized row are retained. The
reference is the exact published review reference, NOT actual settlement coverage.
A coverage-loss register is mandatory; unresolved source disagreement blocks activation.
"""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import split, unary_union
from shapely.prepared import prep

from stage_india_priority_boundary import (
    BORDER, LGD, MANIFEST_SHA, NAMES_SHA, SOURCE_SHA, archive_entry, db_integrity,
    gate, json_write, km2, metadata, points_displaced, stage_names, table,
)
from stage_tamil_pilot import gzip_file, require, sha256, verify_archive
from stage_wb_enclave_correction import hole_free, parts, ring_text
from test_locality_lookup import parse_ring, contains

TARGETS = tuple(k for k in BORDER if k not in ("JK", "LA"))
REFERENCE_ARCHIVE_SHA = "34c88f9a8d142975fff0fc0a640e85ad4851c8a26e367098fc4fed1c8ecd8a30"
EXCLUSION_SHA = "8c78e029ea9d145f25d850cab3f0afd050ee8dc20b443ae9d471a2167fe343b3"
MAX_RING = 512 * 1024
CAPITAL_WITNESSES = {
    "PB": [("Amritsar", 31.6340, 74.8723), ("Ludhiana", 30.9010,75.8573)],
    "RJ": [("Jaipur", 26.9124,75.7873), ("Jaisalmer",26.9157,70.9083)],
    "GJ": [("Gandhinagar",23.2156,72.6369), ("Bhuj",23.2420,69.6669)],
    "HP": [("Shimla",31.1048,77.1734), ("Dharamshala",32.2190,76.3234)],
    "UK": [("Dehradun",30.3165,78.0322), ("Pithoragarh",29.5829,80.2182)],
    "SK": [("Gangtok",27.3389,88.6065), ("Namchi",27.1667,88.3635)],
    "AR": [("Itanagar",27.0844,93.6053), ("Tawang",27.586,91.866)],
}


def reference(path):
    require(sha256(path) == REFERENCE_ARCHIVE_SHA, "Wrong published review reference")
    data=json.loads(gzip.decompress(path.read_bytes()))
    states={}
    for feature in data["features"]:
        k=feature["properties"]["packId"]
        if k is not None:
            require(k not in states, "Duplicate reference state")
            g=shape(feature["geometry"])
            require(g.is_valid and not g.is_empty and g.area > 0, "Invalid reference state")
            states[k]=g
    require(set(states)==set(LGD.values()), "Incomplete reference inventory")
    return states


def bounded_rings(ref):
    """Represent holes faithfully; bisect large pieces rather than simplify."""
    queue=list(hole_free(ref)); result=[]
    while queue:
        p=queue.pop()
        raw=ring_text(p)
        if len(raw.encode("utf-8")) < MAX_RING:
            result.append(raw)
            continue
        xmin,ymin,xmax,ymax=p.bounds
        x=(xmin+xmax)/2; y=(ymin+ymax)/2
        candidates=[LineString([(x,ymin-1),(x,ymax+1)]),LineString([(xmin-1,y),(xmax+1,y)])]
        for line in candidates:
            fragments=parts(split(p,line))
            if len(fragments)>1 and max(g.area for g in fragments)<p.area:
                for g in fragments: queue.extend(hole_free(g))
                break
        else: raise ValueError("Could not split oversized geographic ring")
    polygons=[Polygon([(x,y) for y,x in parse_ring(r)]) for r in result]
    require(all(p.is_valid and not p.interiors for p in polygons),"Invalid serialized ring")
    require(unary_union(polygons).symmetric_difference(ref).area < 1e-12,
            "Serialization or split changed source coverage")
    return sorted(zip(result,polygons),key=lambda pair:(pair[1].bounds,pair[0]))


def stage(src,dst,entry,ref,states):
    shutil.copyfile(src,dst)
    with closing(sqlite3.connect(src)) as old, closing(sqlite3.connect(dst)) as new:
        metadata(old,entry)
        rows,old_geom,invalid=gate(old)
        require(not invalid and len({row[0] for row in rows})==1,"Invalid or multiple original state owners")
        pid=rows[0][0]
        canonical=old.execute("SELECT name,state,state_code FROM place WHERE id=?",(pid,)).fetchone()
        require(canonical[0]==canonical[1] and canonical[2]=="IN-"+entry["id"],"State identity mismatch")
        require(0<len(rows)<=1024 and all(15<=len(r[3])<=MAX_RING for r in rows),"Old gate exceeds Android bounds")
        rings=bounded_rings(ref)
        # Keep old gate IDs available for all original rings. When the reference has
        # more pieces, allocate new IDs strictly above the source maximum.
        prior_ids=[r[2] for r in rows]
        next_id=old.execute("SELECT MAX(id)+1 FROM place_geometry").fetchone()[0]
        ids=prior_ids[:len(rings)]+list(range(next_id,next_id+max(0,len(rings)-len(prior_ids))))
        require(len(ids)==len(rings) and len(set(ids))==len(ids),"Invalid new gate IDs")
        new.execute("PRAGMA foreign_keys=ON")
        new.execute("CREATE TABLE locality_lookup_gate(id INTEGER PRIMARY KEY,geometry TEXT NOT NULL)")
        new.executemany("INSERT INTO locality_lookup_gate VALUES (?,?)",[(r[2],r[3]) for r in rows])
        new.executemany("DELETE FROM place_geometry_rtree WHERE id=?",[(i,) for i in prior_ids])
        new.executemany("DELETE FROM place_geometry WHERE id=?",[(i,) for i in prior_ids])
        for gid,(text,p) in zip(ids,rings):
            l,d,r,u=p.bounds
            new.execute("INSERT INTO place_geometry(id,place_id,geometry) VALUES(?,?,?)",(gid,pid,text))
            new.execute("INSERT INTO place_geometry_rtree VALUES(?,?,?,?,?)",(gid,d,u,l,r))
        new.execute("UPDATE pack_meta SET value=? WHERE key='pack_version'",(str(entry["version"]+1),))
        new.executemany("INSERT INTO pack_meta VALUES(?,?)",[
            ("territorial_boundary_reference_sha256",SOURCE_SHA),
            ("territorial_boundary_review_only","true"),
            ("territorial_boundary_mode","reference-with-original-locality-gate")])
        new.commit()
        db_integrity(new)
        require(table(old,"place")==table(new,"place"),"Canonical rows changed")
        for t in ("place_geometry","place_geometry_rtree"):
            require([r for r in table(old,t) if r[0] not in prior_ids] ==
                    [r for r in table(new,t) if r[0] not in ids], "Non-state geometry changed")
        nr,geom,invalid=gate(new)
        require(not invalid and geom.symmetric_difference(ref).area<1e-12,"Stored reference differs")
        witnesses={}
        for label,lat,lng in CAPITAL_WITNESSES.get(entry["id"],[]):
            require(any(contains(parse_ring(row[3]),lat,lng) for row in nr), f"Reference misses {label}")
            require(any(contains(parse_ring(row[3]),lat,lng) for row in rows), f"Existing locality gate misses {label}")
            witnesses[label]={"latitude":lat,"longitude":lng,"territorial":True,"originalLocalityGate":True}
        losses=points_displaced(old,old_geom,ref)
        for item in losses:
            point=Point(item["longitude"],item["latitude"])
            item["referenceOwners"]=[code for code,g in sorted(states.items()) if g.covers(point)]
            item["disposition"]="unresolved-source-conflict; preserve source row; activation blocked"
        return {"unchangedPlaceRows":len(table(old,"place")),"originalGateRings":len(rows),
                "statePlaceId":pid,"stateGeometryIds":ids,"correctedGateRings":len(nr),
                "oldGateKm2":km2(old_geom),"correctedGateKm2":km2(geom),
                "coverageAddedKm2":km2(ref.difference(old_geom)),
                "coverageRemovedKm2":km2(old_geom.difference(ref)),
                "newlyOutsideExistingRepresentatives":losses,"witnesses":witnesses}


def build(args):
    require(not args.output.exists(),"Choose a new output directory")
    require(sha256(args.base/"manifest.json")==MANIFEST_SHA and sha256(args.catalog)==NAMES_SHA,
            "Wrong manifest or catalog")
    names=json.loads(args.catalog.read_text())
    base=json.loads((args.base/"manifest.json").read_text())
    entries={e["id"]:e for e in base["packs"]}
    require(set(entries)==set(LGD.values()) and len(entries)==36,"Wrong base inventory")
    require({(e["packId"],e["language"]) for e in names["packs"]} ==
            {(k,lang) for k in entries for lang in ("ta","sa")} and len(names["packs"])==72,"Wrong sidecar inventory")
    states=reference(args.reference)
    report={"reviewOnly":True,"publicationBlocked":True,"published":False,
        "sourceSha256":SOURCE_SHA,"referenceArchiveSha256":REFERENCE_ARCHIVE_SHA,
        "baseManifestSha256":MANIFEST_SHA,"namesCatalogSha256":NAMES_SHA,
        "candidates":{}, "sidecars":[]}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);out=root/"release";out.mkdir()
        for k in TARGETS:
            e=entries[k]; src=root/f"{k}.db"; dst=root/f"{k}-review.db"
            verify_archive(args.base/f"{k}.db.gz",e["sha256"],e["compressedBytes"],e["uncompressedBytes"],src)
            value=stage(src,dst,e,states[k],states)
            arc=out/f"{k}-review-v{e['version']+1}.db.gz";gzip_file(dst,arc)
            value["archive"]={"id":k,"version":e["version"]+1,**archive_entry(arc,dst)}
            report["candidates"][k]=value
            for n in names["packs"]:
                if n["packId"]!=k: continue
                path=root/f"{k}-{n['language']}.db"
                new,count=stage_names(args.names/n["downloadUrl"].rsplit("/",1)[1],path,n,e,value["archive"],dst)
                arc=out/f"{k}-{new['language']}-review-base-v{new['basePackVersion']}-names-v{new['version']}.db.gz"
                gzip_file(path,arc)
                report["sidecars"].append({**new,**archive_entry(arc,path),"unchangedLocalizedRows":count})
            print(f"PASS {k}: {value['unchangedPlaceRows']} rows, {value['correctedGateRings']} reference rings, {len(value['newlyOutsideExistingRepresentatives'])} coverage-loss review rows; both languages rebound",flush=True)
        require(len(report["sidecars"])==14,"Expected 14 sidecars")
        json_write(out/"review-report.json",report)
        (out/"SHA256SUMS").write_text("".join(f"{sha256(p)}  {p.name}\n" for p in sorted(out.iterdir())),encoding="utf-8")
        shutil.copytree(out,args.output)
    print("PASS: seven reference candidates; 14 rebound language sidecars; review-only, no publication or activation")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ("base","reference","catalog","names","output"):
        parser.add_argument("--"+flag,type=Path,required=True)
    build(parser.parse_args())

if __name__=="__main__": main()

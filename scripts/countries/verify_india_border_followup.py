#!/usr/bin/env python3
"""Verify actual compressed seven-state artifacts independently of staging.

All original rows, exact state geometry, original eligibility, RTree, sidecar
field coverage and exact base digests must match. Production activation is not
authorized by a passing verification.
"""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3
import tempfile
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from stage_india_border_followup import TARGETS, REFERENCE_ARCHIVE_SHA, MAX_RING, reference
from stage_india_priority_boundary import MANIFEST_SHA, NAMES_SHA, SOURCE_SHA, gate, metadata, table, db_integrity
from stage_tamil_pilot import meta_for, require, sha256, verify_archive
from stage_wb_enclave_correction import parts
from test_locality_lookup import parse_ring, contains


def verify(args):
    require(sha256(args.base/"manifest.json")==MANIFEST_SHA and sha256(args.catalog)==NAMES_SHA
            and sha256(args.reference)==REFERENCE_ARCHIVE_SHA,"Wrong reviewed inputs")
    states=reference(args.reference)
    m=json.loads((args.base/"manifest.json").read_text())
    old_entries={e["id"]:e for e in m["packs"]}
    names={(e["packId"],e["language"]):e for e in json.loads(args.catalog.read_text())["packs"]}
    report=json.loads((args.candidate/"review-report.json").read_text())
    require(report["reviewOnly"] and report["publicationBlocked"] and not report["published"],"Not review-only")
    require(set(report["candidates"])==set(TARGETS),"Unexpected candidate inventory")
    new_names={(e["packId"],e["language"]):e for e in report["sidecars"]}
    require(set(new_names)=={(k,l) for k in TARGETS for l in ("ta","sa")} and len(report["sidecars"])==14,"Sidecars incomplete")
    expected={e["archive"]["file"] for e in report["candidates"].values()} | {n["file"] for n in new_names.values()} | {"review-report.json"}
    checks={name:digest for digest,name in (line.split("  ",1) for line in (args.candidate/"SHA256SUMS").read_text().splitlines())}
    require(set(checks)==expected and {p.name for p in args.candidate.iterdir()}==expected|{"SHA256SUMS"},"Unexpected review files")
    for name,digest in checks.items(): require(sha256(args.candidate/name)==digest,"Checksum mismatch: "+name)
    total=fields=0; witnesses=0
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for k in TARGETS:
            old=old_entries[k]; value=report["candidates"][k]; new=value["archive"]
            require(new["version"]==old["version"]+1,"Version not advanced")
            a=root/f"{k}-old.db"; b=root/f"{k}-new.db"
            for path,e,dst in ((args.base/f"{k}.db.gz",old,a),(args.candidate/new["file"],new,b)):
                verify_archive(path,e["sha256"],e["compressedBytes"],e["uncompressedBytes"],dst)
            with closing(sqlite3.connect(a)) as before, closing(sqlite3.connect(b)) as after:
                metadata(before,old);metadata(after,new)
                meta=dict(after.execute("SELECT * FROM pack_meta"))
                expected_meta=dict(before.execute("SELECT * FROM pack_meta"))
                expected_meta.update(pack_version=str(new["version"]),territorial_boundary_review_only="true",
                    territorial_boundary_reference_sha256=SOURCE_SHA,territorial_boundary_mode="reference-with-original-locality-gate")
                require(meta==expected_meta,"Unexpected metadata change")
                old_rows,old_g,invalid=gate(before);new_rows,new_g,invalid2=gate(after)
                require(not invalid and not invalid2,"Invalid old or new stored rings")
                require(new_g.symmetric_difference(states[k]).area<1e-12,"Reference differs")
                require(table(before,"place")==table(after,"place"),"Changed place rows")
                total+=len(table(after,"place"))
                require(table(after,"locality_lookup_gate")==[(x[2],x[3]) for x in old_rows],"Original lookup gate differs")
                old_ids={r[2] for r in old_rows};new_ids={r[2] for r in new_rows}
                for t in ("place_geometry","place_geometry_rtree"):
                    require([r for r in table(before,t) if r[0] not in old_ids]==[r for r in table(after,t) if r[0] not in new_ids],"Non-state geometry differs")
                require(after.execute("SELECT count(*) FROM place_geometry g LEFT JOIN place_geometry_rtree t ON t.id=g.id WHERE t.id IS NULL").fetchone()[0]==0 and
                    after.execute("SELECT count(*) FROM place_geometry_rtree t LEFT JOIN place_geometry g ON t.id=g.id WHERE g.id IS NULL").fetchone()[0]==0,"RTree key mismatch")
                for _,_,gid,text in new_rows:
                    require(len(text.encode())<MAX_RING,"Oversized ring")
                    p=Polygon([(x,y) for y,x in parse_ring(text)])
                    l,d,r,u=p.bounds
                    idx=after.execute("SELECT min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree WHERE id=?",(gid,)).fetchone()
                    require(idx[0]<=d<=u<=idx[1] and idx[2]<=l<=r<=idx[3],"RTree bounds missing coverage")
                # For exact rings independently test every hole and the largest
                # retained, newly covered, and newly excluded component.
                for p in parts(states[k]):
                    for ring in p.interiors:
                        w=Polygon(ring).representative_point()
                        if states[k].covers(w): continue # a separate island inside the hole
                        require(not any(contains(parse_ring(row[3]),w.y,w.x) for row in new_rows),"Filled interior hole")
                        witnesses+=1
                for label,shape,expected_claim,expected_locality in (
                    ("retained",states[k].intersection(old_g),True,True),
                    ("added",states[k].difference(old_g),True,False),
                    ("removed",old_g.difference(states[k]),False,True)):
                    ps=parts(shape)
                    if not ps:continue
                    point=max(ps,key=lambda p:p.area).representative_point()
                    require(any(contains(parse_ring(row[3]),point.y,point.x) for row in new_rows)==expected_claim,"Wrong new claim: "+label)
                    require(any(contains(parse_ring(row[3]),point.y,point.x) for row in old_rows)==expected_locality,"Wrong old eligibility: "+label)
                    witnesses+=1
                expected_rows={(r[0],field) for r in after.execute("SELECT id,name,sub_district,district,state FROM place")
                    for field,v in zip(("name","sub_district","district","state"),r[1:]) if v and v.strip()}
                old_points={r[0]:(r[1],r[2]) for r in before.execute("SELECT id,latitude,longitude FROM place WHERE latitude IS NOT NULL AND longitude IS NOT NULL")}
                old_p,new_p=prep(old_g),prep(new_g)
                losses={pid for pid,(lat,lon) in old_points.items() if old_p.covers(Point(lon,lat)) and not new_p.covers(Point(lon,lat))}
                require(losses=={r["placeId"] for r in value["newlyOutsideExistingRepresentatives"]},"Coverage-loss register incomplete")
            for l in ("ta","sa"):
                x,y=names[k,l],new_names[k,l];aa=root/f"{k}-{l}-old.db";bb=root/f"{k}-{l}-new.db"
                verify_archive(args.names/x["downloadUrl"].rsplit("/",1)[1],x["sha256"],x["compressedBytes"],x["uncompressedBytes"],aa)
                verify_archive(args.candidate/y["file"],y["sha256"],y["compressedBytes"],y["uncompressedBytes"],bb)
                with closing(sqlite3.connect(aa)) as before,closing(sqlite3.connect(bb)) as after:
                    db_integrity(before);db_integrity(after)
                    require(dict(before.execute("SELECT * FROM pack_meta"))==meta_for(x),"Original sidecar identity mismatch")
                    require(dict(after.execute("SELECT * FROM pack_meta"))==meta_for(y)
                        and y["basePackVersion"]==new["version"] and y["basePackSha256"]==new["sha256"] and y["version"]==x["version"]+1,
                        "Rebound sidecar identity mismatch")
                    rows=table(after,"localized_place_name")
                    require(rows==table(before,"localized_place_name"),"Translated text/source changed")
                    require(len(rows)==len(expected_rows) and {(r[0],r[1]) for r in rows}==expected_rows,"Missing/extra localized fields")
                    require(len(rows)==y["unchangedLocalizedRows"],"Reported language count differs")
                    fields+=len(rows)
            print(f"PASS {k}: source geometry, exact rows, complete language coverage, checksums and {len(losses)} review-only losses",flush=True)
    print(f"PASS: 7 base maps; 14 language sidecars; {total} canonical rows, {fields} localized fields, {witnesses} geometric witnesses. No activation.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("base","reference","catalog","names","candidate"):p.add_argument("--"+flag,type=Path,required=True)
    verify(p.parse_args())

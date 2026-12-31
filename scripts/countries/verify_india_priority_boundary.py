#!/usr/bin/env python3
"""Independently reopen the staged compressed JK/LA candidates and sidecars.

Verify actual stored ring coverage, source row parity and exact language binding.
The output is a review check, not authorisation to publish.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

from shapely.geometry import Polygon, Point, shape

from stage_india_priority_boundary import (CANDIDATES, LGD, MANIFEST_SHA, NAMES_SHA, SOURCE_SHA,
    WITNESSES, db_integrity, gate, metadata, table)
from stage_tamil_pilot import meta_for, require, sha256, verify_archive
from test_locality_lookup import parse_ring, contains


def verify(args):
    require(sha256(args.base/"manifest.json")==MANIFEST_SHA and sha256(args.catalog)==NAMES_SHA
            and sha256(args.reference)==SOURCE_SHA,"Reviewed source snapshot differs")
    report=json.loads((args.candidate/"review-report.json").read_text())
    require(report["reviewOnly"] and report["publicationBlocked"] and not report["published"],
            "Not a review-only report")
    expected={line.split("  ",1)[1]:line.split("  ",1)[0]
              for line in (args.candidate/"SHA256SUMS").read_text().splitlines()}
    require(set(expected)=={p.name for p in args.candidate.iterdir() if p.name!="SHA256SUMS"},
            "Candidate file set differs")
    for name,digest in expected.items():
        require(sha256(args.candidate/name)==digest,f"Candidate checksum mismatch: {name}")
    entries={e["id"]:e for e in json.loads((args.base/"manifest.json").read_text())["packs"]}
    names={(e["packId"],e["language"]):e for e in json.loads(args.catalog.read_text())["packs"]}
    refs={}
    for line in args.reference.read_text().splitlines():
        f=json.loads(line);k=LGD.get(f["properties"]["State_LGD"])
        if k in CANDIDATES:refs[k]=shape(f["geometry"])
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for k in CANDIDATES:
            old,new=root/f"{k}-old.db",root/f"{k}-new.db"
            entry=entries[k]; candidate=report["candidates"][k]; arc=candidate["archive"]
            verify_archive(args.base/f"{k}.db.gz",entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],old)
            verify_archive(args.candidate/arc["file"],arc["sha256"],arc["compressedBytes"],arc["uncompressedBytes"],new)
            with closing(sqlite3.connect(old)) as a,closing(sqlite3.connect(new)) as b:
                metadata(a,entry);metadata(b,arc)
                old_rows,_,_=gate(a);new_rows,g,invalid=gate(b)
                require(not invalid and g.symmetric_difference(refs[k]).area<1e-12,
                        f"{k}: serialized territorial boundary differs")
                require(table(a,"place")==table(b,"place"),f"{k}: changed places")
                require(table(b,"locality_lookup_gate")==[(r[2],r[3]) for r in old_rows],
                        f"{k}: changed old locality gate")
                old_ids={r[2] for r in old_rows};new_ids={r[2] for r in new_rows}
                for tab in ("place_geometry","place_geometry_rtree"):
                    require([r for r in table(a,tab) if r[0] not in old_ids] ==
                            [r for r in table(b,tab) if r[0] not in new_ids],f"{k}: changed non-gate {tab}")
                for _,_,gid,raw in new_rows:
                    p=Polygon([(x,y) for y,x in parse_ring(raw)])
                    l,d,r,u=p.bounds
                    idx=b.execute("SELECT min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree WHERE id=?",(gid,)).fetchone()
                    require(idx[0]<=d<=u<=idx[1] and idx[2]<=l<=r<=idx[3],"RTree misses gate")
                    # The Android app parses the full string into a CursorWindow:
                    # keep the rings comfortably below Android's usual 2 MiB window.
                    require(len(raw.encode("utf-8"))<512*1024,"Oversized Android geometry row")
                for h in refs[k].interiors:
                    p=Polygon(h).representative_point()
                    require(not any(contains(parse_ring(row[3]),p.y,p.x) for row in new_rows),
                            f"{k}: interior hole was filled")
                for label,(lat,lon,owner) in WITNESSES.items():
                    if owner==k:
                        require(any(contains(parse_ring(row[3]),lat,lon) for row in new_rows),
                                f"{k}: missing witness {label}")
                print(f"PASS {k}: exact reference, hole, RTree, unchanged place identities and original locality gate")
            for lang in ("ta","sa"):
                old_name=names[k,lang]
                new_name=next(v for v in report["sidecars"] if (v["packId"],v["language"])==(k,lang))
                old_file=root/f"{k}-{lang}-old.db";new_file=root/f"{k}-{lang}-new.db"
                verify_archive(args.names/old_name["downloadUrl"].rsplit("/",1)[1],old_name["sha256"],
                               old_name["compressedBytes"],old_name["uncompressedBytes"],old_file)
                verify_archive(args.candidate/new_name["file"],new_name["sha256"],
                               new_name["compressedBytes"],new_name["uncompressedBytes"],new_file)
                with closing(sqlite3.connect(old_file)) as a,closing(sqlite3.connect(new_file)) as b:
                    db_integrity(a);db_integrity(b)
                    require(table(a,"localized_place_name")==table(b,"localized_place_name"),"Changed localized names")
                    require(dict(b.execute("SELECT * FROM pack_meta"))==meta_for(new_name) and
                            new_name["basePackVersion"]==arc["version"] and new_name["basePackSha256"]==arc["sha256"],
                            "Wrong sidecar/base binding")
                print(f"PASS {k}/{lang}: all names and source kinds unchanged, exact candidate base binding")
    print("PASS: review-only candidate checks. Publication still blocked by Android runtime contract.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("base","reference","catalog","names","candidate"):
        p.add_argument("--"+flag,type=Path,required=True)
    verify(p.parse_args())


if __name__=="__main__":
    main()

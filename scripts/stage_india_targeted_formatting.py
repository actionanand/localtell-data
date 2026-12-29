#!/usr/bin/env python3
"""Stage the 52 pinned settlement display whitespace fixes, not semantic changes."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import read_db, integrity, require, verify_unchanged
from check_india_name_lookup import lookup
from stage_uttarakhand_final_names import rows, winning_id, expected_lookup
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import SETTLEMENT_TYPES

CANDIDATE = "c3cfc98f038ff4a02ac316f72e2403c7f0bfb426a19afbe0bf93e66381d73a7a"
EVIDENCE = "8440d7ee13fe827d19d0934193ffb0f8296c697ba99a21f64927d891bcacbb1b"
PREDECESSOR = "95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab"
PRIOR_QA = "3a8380d5977e761a262abe8a7879ebd1f1c905efeacd7d2ebd178be493d5b776"
COUNTS = {"AP":19,"BR":1,"GJ":6,"HP":1,"KA":4,"KL":11,"MH":4,"MP":3,"OD":1,"TS":1,"UP":1}
FLAGS = {"whitespace:name", "control_character:name"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def clean_name(old):
    new = " ".join(old.split())
    require(new and new != old, "Not a whitespace correction")
    require("".join(c for c in old if not c.isspace()) ==
            "".join(c for c in new if not c.isspace()), "Unexpected substantive change")
    return new


def plans(evidence):
    require(evidence["sourceManifestSha256"] == CANDIDATE and evidence["reviewOnly"] and
            not evidence["databaseModified"] and len(evidence["rows"]) == 735, "Stale evidence")
    groups = defaultdict(dict)
    for x in evidence["rows"]:
        if not FLAGS.intersection(x["flags"].get("nameReview", [])):
            continue
        r=x["record"]; k=x["packId"]; i=r["id"]
        require(r["place_type"] in SETTLEMENT_TYPES and r["state_code"]=="IN-"+k,
                "Not a home-pack settlement")
        require(i not in groups[k], "Duplicate correction")
        groups[k][i] = (r, clean_name(r["name"]))
    require({k:len(v) for k,v in groups.items()} == COUNTS, "Correction scope differs")
    return groups


def verify_archive(path, entry):
    require(path.is_file() and path.stat().st_size == entry["compressedBytes"] and
            sha256(path) == entry["sha256"], "Archive differs: "+entry["id"])


def stage_one(k, source, entry, base, group, root, dest):
    verify_archive(source,entry)
    old=root/f"{k}-before.db"; db=root/f"{k}-after.db"
    with gzip.open(source,"rb") as f, old.open("wb") as g:
        shutil.copyfileobj(f,g)
    require(old.stat().st_size==entry["uncompressedBytes"], "Wrong raw DB size")
    shutil.copyfile(old,db)
    # A pack version advances once relative to the published predecessor.
    # Existing unpublished candidate versions do not need another increment.
    version=base["version"]+1
    require(entry["version"] in (base["version"],version), "Unexpected prior version")
    replacements={i:new for i,(_,new) in group.items()}
    with closing(read_db(old)) as before, closing(sqlite3.connect(db)) as after:
        integrity(before)
        original=rows(before)
        require(all(original[i]==r for i,(r,_) in group.items()), "Reviewed identity changed")
        meta=dict(before.execute("SELECT key,value FROM pack_meta"))
        require((meta["pack_id"],meta["pack_version"],meta["schema_version"]) ==
                (k,str(entry["version"]),"3"), "Wrong source metadata")
        after.execute("PRAGMA foreign_keys=ON")
        after.execute("PRAGMA secure_delete=ON")
        with after:
            for i,(r,new) in sorted(group.items()):
                require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",
                       (new,i,r["name"])).rowcount==1, "Update failed")
            require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
                    (str(version),str(entry["version"]))).rowcount==1, "Version update failed")
        integrity(after)
        verify_unchanged(before,after,replacements,version)
        actual=rows(after)
        require(actual=={i:dict(r,name=replacements.get(i,r["name"])) for i,r in original.items()},
                "Unexpected logical changes")
        regressions=[]
        for i,(r,new) in sorted(group.items()):
            y,x=r["latitude"],r["longitude"]
            require(y is not None and x is not None, "Invalid representative")
            w=winning_id(before,y,x)
            require(w==winning_id(after,y,x), "Lookup winner changed")
            prior=lookup(old,y,x).strip(); result=lookup(db,y,x).strip()
            require(result==expected_lookup(prior,w,actual), "Unexpected lookup display change")
            regressions.append({"id":i,"winnerId":w,"oldName":r["name"],"newName":new,
                                "before":prior,"after":result})
        geom_count=before.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0]
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                   "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
    arc=dest/f"{k}.db.gz"
    gzip_deterministic(db,arc)
    require(gzip_matches(db,arc), "Gzip round trip failed")
    new_entry=dict(entry,version=version,sha256=sha256(arc),compressedBytes=arc.stat().st_size,
                  uncompressedBytes=db.stat().st_size)
    old.unlink(); db.unlink()
    return new_entry, {"sourceEntry":entry,"entry":new_entry,"records":len(original),
            "geometryRows":geom_count,"changedRecords":len(group),"removedRecords":0,
            "allOtherRowsSchemaGeometryAndRTreeUnchanged":True,"geographicValidatorPassed":True,
            "gzipRoundTripPassed":True,"coordinateRegressions":regressions}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for s in ("release-dir","prior-candidate-dir","scan-dir","evidence","output-dir"):
        ap.add_argument("--"+s,type=Path,required=True)
    a=ap.parse_args()
    mp=a.prior_candidate_dir/"manifest.json"; bp=a.release_dir/"manifest.json"
    pq=a.prior_candidate_dir/"publication-review.json"
    require(not a.output_dir.exists(),"Choose fresh output directory")
    require((sha256(mp),sha256(bp),sha256(pq),sha256(a.evidence),sha256(a.scan_dir/"manifest.json"))==
            (CANDIDATE,PREDECESSOR,PRIOR_QA,EVIDENCE,CANDIDATE),"Wrong pinned inputs")
    manifest=read(mp);base={e["id"]:e for e in read(bp)["packs"]};old={e["id"]:e for e in manifest["packs"]}
    prev=read(pq)
    prior_changed={k for k in old if old[k]!=base[k]}
    require(len(old)==len(base)==36 and prior_changed==set(prev["changedPackIds"]) and len(prior_changed)==19,
            "Unexpected original cumulative bundle")
    group=plans(read(a.evidence))
    final_changed=prior_changed|set(group)
    require(len(final_changed)==21,"Unexpected cumulative scope")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".formatting-") as temp:
        root=Path(temp);dest=root/"candidate";dest.mkdir()
        updates={};qa={}
        for k in sorted(final_changed):
            source=a.scan_dir/f"{k}.db.gz"
            verify_archive(source,old[k])
            if k in group:
                updates[k],qa[k]=stage_one(k,source,old[k],base[k],group[k],root,dest)
                print(f"PASS {k}: {len(group[k])} name formatting corrections; geometry unchanged",flush=True)
            else:
                shutil.copyfile(source,dest/source.name);updates[k]=old[k]
        manifest["packs"]=[updates.get(e["id"],e) for e in manifest["packs"]]
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        write(dest/"formatting-changes.json",[{"packId":k,"original":r,"replacementName":new,
              "method":"whitespace-only"} for k,vs in sorted(group.items()) for i,(r,new) in sorted(vs.items())])
        shutil.copyfile(pq,dest/"prior-publication-review.json")
        report={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":CANDIDATE,
                "priorQASha256":PRIOR_QA,"evidenceSha256":EVIDENCE,
                "candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(final_changed),"unchangedPackCount":36-len(final_changed),
                "entries":updates,"formattingChangedPackIds":sorted(group),"formattingChangedRecords":52,
                "formattingRemovedRecords":0,"formattingChangesSha256":sha256(dest/"formatting-changes.json"),
                "formattingPackQA":qa,"reviewOnly":True,"releasePublished":False,"releaseReady":False,
                "note":"Formatting only. Ambiguous name and hierarchy cases remain in separate review."}
        write(dest/"publication-review.json",report)
        dest.rename(a.output_dir)
    print(json.dumps({k:v for k,v in report.items() if k not in ("entries","formattingPackQA")},indent=2))


if __name__=="__main__":
    main()

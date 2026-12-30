#!/usr/bin/env python3
"""Review and stage Sanskrit-only revisions of the seven published South packs.

Requires the exact published bases and v1 names archives. Reconstructed
snapshots are not accepted. Tamil and geographic archives are never written.
"""
import argparse
import csv
from collections import Counter
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile

from stage_tamil_pilot import (
    FIELDS, SCHEMA, gzip_file, meta_for, open_base, read_json, require, sha256,
    validate_sidecar, verify_archive, write_json, readonly,
)
from stage_west_india_languages import BASE_SHA, PRIOR_SHA, required_rows, filename
from validate_runtime_catalog import validate_localized_names_manifest
from west_india_transliteration import validate
from sanskrit_transliteration import decide
import sanskrit_name_policy as policy

PACKS = {
    "TN": (8, 22655, 90331), "PY": (5, 111, 444),
    "KL": (7, 9439, 37756), "KA": (7, 25629, 102516),
    "AP": (7, 37302, 149208), "TS": (4, 15902, 63608), "LD": (4, 23, 90),
}
RELEASE_TAG = "localized-names-in-v4"


def inputs(base_dir):
    require(sha256(base_dir / "manifest.json") == BASE_SHA and
            sha256(base_dir / "IN.json") == PRIOR_SHA,
            "Live manifests changed: repeat source review")
    base, prior = (read_json(base_dir / f) for f in ("manifest.json", "IN.json"))
    require(validate_localized_names_manifest(prior, "IN", base) == 14,
            "Unexpected prior names catalog")
    bases = {e["id"]: e for e in base["packs"]}
    old = {e["packId"]: e for e in prior["packs"] if e["language"] == "sa"}
    require(set(bases) and set(old) == set(PACKS), "Unexpected source inventory")
    require(all(old[c]["version"] == 1 and bases[c]["version"] == PACKS[c][0] for c in PACKS),
            "Unexpected prior pack version")
    return base, prior, bases, old


def rows_for(conn, code):
    rows = {}
    for r in conn.execute("SELECT id,name,sub_district,district,state,state_code,place_type,admin_level,latitude,longitude FROM place ORDER BY id"):
        require(r["state_code"] == "IN-" + code and isinstance(r["name"], str) and r["name"].strip(),
                "Unexpected base identity or missing primary name")
        rows[r["id"]] = dict(r)
    require((len(rows), len(required_rows(rows))) == PACKS[code][1:], "Base record inventory changed")
    return rows


def revision(code, rows, before):
    actual = {(i,f) for i,f,_,_ in before}
    require(len(actual) == len(before) and actual == required_rows(rows),
            "Prior Sanskrit archive does not exactly cover all required fields")
    corrected, changes = [], []
    for i,f,old,kind in before:
        require(kind in {"verified_name","reviewed_transliteration","generated_transliteration"},
                "Unsupported prior provenance")
        decision = decide(rows[i][f], code, field=f, row=rows[i], previous=old)
        new = decision.name
        new_kind = (kind if decision.classification == policy.MANUAL and new == old
                    and kind != "verified_name" else policy.SOURCE_KIND[decision.classification])
        require(validate(new,"sa") == new, f"{code}/{i}/{f}: invalid Sanskrit script")
        corrected.append((i,f,new,new_kind))
        if (new, new_kind) != (old, kind):
            changes.append((i,f,rows[i][f],old,new,new_kind))
    require(len(corrected) == len(before), "Revision coverage changed")
    return corrected, changes


def load_before(base_dir, old_dir, base, entry, code, tmp):
    with open_base(base_dir, base) as conn:
        rows = rows_for(conn,code)
    before_db = tmp / (code+"-prior.db")
    verify_archive(old_dir / filename(entry), entry["sha256"], entry["compressedBytes"],
                   entry["uncompressedBytes"], before_db)
    with closing(readonly(before_db)) as con:
        before = [tuple(r) for r in con.execute(
            "SELECT place_id,field,name,source_kind FROM localized_place_name ORDER BY place_id,field")]
    validate_sidecar(before_db, entry, before, rows, name_validator=lambda n: validate(n,"sa"))
    expected, changes = revision(code,rows,before)
    return rows,before,expected,changes


def new_offer(old):
    entry = {**old, "version": old["version"]+1}
    entry["downloadUrl"] = (
        f"https://github.com/actionanand/localtell-data/releases/download/{RELEASE_TAG}/{filename(entry)}")
    return entry


def write_changes(path, changes):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f,delimiter="\t",lineterminator="\n")
        w.writerow(("place_id","field","canonical","before","after","source_kind"))
        w.writerows(changes)


def summary(code, rows, before, changes, old, entry, review):
    return {"packId":code,"baseVersion":old["basePackVersion"],"places":len(rows),
            "fields":len(before),"changedFields":len(changes),
            "changedPlaces":len({r[0] for r in changes}),"fieldChanges":dict(Counter(r[1] for r in changes)),
            "priorVerifiedNames":sum(r[3]=="verified_name" for r in before),
            "previousNamesVersion":old["version"],"candidateNamesVersion":entry["version"],
            "previousNamesSha256":old["sha256"],"candidateNamesSha256":entry["sha256"],
            "changesSha256":sha256(review)}


def report(candidate, results):
    return {"baseManifestSha256":BASE_SHA,"priorNamesManifestSha256":PRIOR_SHA,
            "candidateNamesManifestSha256":sha256(candidate/"IN.json"),
            "sanskritPolicySha256":sha256(Path(policy.__file__)),
            "releaseTag":RELEASE_TAG,"packs":results,
            "totalPlaces":sum(p["places"] for p in results),
            "totalFields":sum(p["fields"] for p in results),
            "changedFields":sum(p["changedFields"] for p in results),
            "missingPlaces":0,"missingFields":0,"allTamilOffersUnchanged":True,
            "geographicArchivesModified":False,"published":False,"reviewOnly":True}


def stage(base_dir, old_dir, output):
    base, prior, bases, source = inputs(base_dir)
    require(not output.exists(),"Choose a fresh output directory")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as t:
        tmp=Path(t); candidate=tmp/"candidate"; candidate.mkdir()
        entries, results = {}, []
        for code in PACKS:
            old=source[code]
            rows,before,expected,changes=load_before(base_dir,old_dir,bases[code],old,code,tmp)
            entry=old
            if changes:
                entry=new_offer(old); db=tmp/(code+"-new.db")
                with closing(sqlite3.connect(db)) as con:
                    con.executescript(SCHEMA)
                    con.executemany("INSERT INTO pack_meta VALUES (?,?)",sorted(meta_for(entry).items()))
                    con.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",expected)
                    con.commit();con.execute("VACUUM")
                validate_sidecar(db,entry,expected,rows,name_validator=lambda n:validate(n,"sa"))
                archive=candidate/filename(entry);gzip_file(db,archive)
                entry.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,
                             uncompressedBytes=db.stat().st_size)
            entries[code]=entry;review=candidate/(code+"-sa-corrections.tsv")
            write_changes(review,changes)
            results.append(summary(code,rows,before,changes,old,entry,review))
            print(f"STAGED {code}: {len(changes)} corrected fields; names V{entry['version']}",flush=True)
        combined={**prior,"packs":[entries[e["packId"]] if e["language"]=="sa" else e for e in prior["packs"]]}
        require(validate_localized_names_manifest(combined,"IN",base)==14,"Invalid revision manifest")
        write_json(candidate/"IN.json",combined);write_json(candidate/"review.json",report(candidate,results))
        candidate.rename(output)
    print("PASS: Sanskrit-only revision staged; no publication",flush=True)


def verify(base_dir, old_dir, candidate):
    base,prior,bases,source=inputs(base_dir)
    combined=read_json(candidate/"IN.json")
    require(validate_localized_names_manifest(combined,"IN",base)==14,"Invalid revision manifest")
    require([e for e in combined["packs"] if e["language"]=="ta"] ==
            [e for e in prior["packs"] if e["language"]=="ta"],"Tamil offers changed")
    entries={e["packId"]:e for e in combined["packs"] if e["language"]=="sa"}
    require(set(entries)==set(source),"Missing or unexpected Sanskrit offers")
    results=[]
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)
        for code in PACKS:
            old=source[code];entry=entries[code]
            rows,before,expected,changes=load_before(base_dir,old_dir,bases[code],old,code,tmp)
            if changes:
                keys=("packId","language","version","basePackVersion","basePackSha256","downloadUrl")
                require(all(entry[k]==new_offer(old)[k] for k in keys),"Changed revision identity")
                db=tmp/(code+"-new.db")
                verify_archive(candidate/filename(entry),entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],db)
                validate_sidecar(db,entry,expected,rows,name_validator=lambda n:validate(n,"sa"))
            else:
                require(entry==old,"Unchanged pack should retain its current version")
            review=tmp/(code+"-sa-corrections.tsv");write_changes(review,changes)
            require(sha256(review)==sha256(candidate/review.name),"Corrections report altered")
            results.append(summary(code,rows,before,changes,old,entry,review))
            print(f"PASS {code}: {len(rows)} places, {len(expected)} fields, {len(changes)} corrected",flush=True)
    result=report(candidate,results)
    require(read_json(candidate/"review.json")==result,"Revision report differs from verification")
    print("PASS: all seven live Sanskrit packs checked; no missing fields; Tamil unchanged",flush=True)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir",required=True,type=Path)
    p.add_argument("--prior-names-dir",required=True,type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir",type=Path)
    mode.add_argument("--verify-dir",type=Path)
    a=p.parse_args()
    if a.output_dir:stage(a.base_dir,a.prior_names_dir,a.output_dir)
    else:verify(a.base_dir,a.prior_names_dir,a.verify_dir)


if __name__=="__main__":
    main()

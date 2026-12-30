#!/usr/bin/env python3
"""Stage and verify North-East India names-only candidates; never publish."""
import argparse
from collections import Counter
from contextlib import closing
import csv
import gzip
import io
import re
from pathlib import Path
import sqlite3
import tempfile

from stage_tamil_pilot import (FIELDS, SCHEMA, gzip_file, meta_for, open_base,
    read_json, require, sha256, validate_sidecar, verify_archive, write_json)
from validate_runtime_catalog import validate_localized_names_manifest
import northeast_india_transliteration as tr

BASE_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
PARENT_SHA = "f58b7b413b4f3998728146c22be6837caab971a41382c9ea310f5e2b8e9375aa"
RELEASE_TAG = "localized-names-in-v10"
PACKS = {
    "AS": (6, 2069, 8276), "AR": (7, 2779, 11111),
    "MN": (5, 1607, 6358), "ML": (5, 424, 1696),
    "MZ": (3, 274, 1085), "NL": (3, 666, 2664),
    "SK": (4, 134, 536), "TR": (5, 165, 660),
}
PRIOR_PACKS = set("TN PY KL KA AP TS LD AN MH GJ GA DH MP CG UP UK BR JH OD WB RJ PB HR HP CH DL JK LA".split())
LANGUAGES = ("ta", "sa")
assert set(PACKS) == tr.PACKS


def inputs(base_dir, prior_path):
    base_path = base_dir / "manifest.json"
    require(sha256(base_path) == BASE_SHA, "Geographic manifest drift")
    require(sha256(prior_path) == PARENT_SHA, "Stale or unexpected 56-offer parent catalog")
    manifest, prior = read_json(base_path), read_json(prior_path)
    bases = {e["id"]: e for e in manifest["packs"]}
    require(validate_localized_names_manifest(prior,"IN",manifest)==56 and
            {(e["packId"],e["language"]) for e in prior["packs"]} ==
            {(c,l) for c in PRIOR_PACKS for l in LANGUAGES}, "Unexpected prior offer inventory")
    require(all(bases[c]["version"]==v[0] and bases[c]["region"]=="northeast"
                for c,v in PACKS.items()), "Incorrect base identity")
    return manifest,bases,prior


def required_rows(rows):
    return {(i,f) for i,r in rows.items() for f in FIELDS
            if isinstance(r[f],str) and r[f].strip()}


def source_rows(conn, code):
    rows = {r["id"]:dict(r) for r in conn.execute(
        "SELECT id,name,sub_district,district,state,state_code,place_type,admin_level,latitude,longitude FROM place ORDER BY id")}
    require(all(r["state_code"]=="IN-"+code and r["state"]==tr.STATES[code][0]
                and isinstance(r["name"],str) and r["name"].strip() for r in rows.values()),
            "Base state or primary label differs")
    require((len(rows),len(required_rows(rows)))==PACKS[code][1:], "Base counts differ")
    return rows


def complete(code,rows,lang):
    result, reasons = [],{}
    for i,f in sorted(required_rows(rows)):
        raw=rows[i][f]
        try:
            name,kind,reason=tr.render(raw,code,lang,field=f,row=rows[i])
            require(tr.validate(name,lang)==name,"Invalid language script")
            require(kind in {"verified_name","reviewed_transliteration","generated_transliteration"},"Invalid provenance")
            require(not Counter(re.findall(r"[0-9]+",raw))-Counter(re.findall(r"[0-9]+",name)),
                    "Numeric identifier dropped")
        except ValueError as exc:
            raise ValueError(f"{code}/{i}/{f}: {raw!r}: {exc}") from exc
        result.append((i,f,name,kind))
        reasons[i,f]=reason
    require(len(result)==len(required_rows(rows)) and
            {(i,f) for i,f,_,_ in result}==required_rows(rows),"Field coverage differs")
    return result,reasons


def filename(e):
    return f"{e['packId']}-{e['language']}-base-v{e['basePackVersion']}-names-v{e['version']}.db.gz"


def offer(base,lang):
    e={"packId":base["id"],"language":lang,"version":1,
       "basePackVersion":base["version"],"basePackSha256":base["sha256"]}
    e["downloadUrl"]=f"https://github.com/actionanand/localtell-data/releases/download/{RELEASE_TAG}/{filename(e)}"
    return e


def row_report(path,rows,names,reasons):
    with path.open("xb") as raw, gzip.GzipFile(fileobj=raw,filename="",mtime=0,mode="wb") as zipped, io.TextIOWrapper(zipped,encoding="utf-8",newline="") as f:
        writer=csv.writer(f,delimiter="\t",lineterminator="\n")
        writer.writerow(("place_id","field","canonical","localized","source_kind","reason","district","sub_district","place_type","latitude","longitude"))
        for i,field,name,kind in names:
            r=rows[i]
            writer.writerow((i,field,r[field],name,kind,reasons[i,field],r["district"],r["sub_district"],r["place_type"],r["latitude"],r["longitude"]))


def inventory(e,rows,names,reasons,path):
    pending=[(i,f) for i,f,_,_ in names if reasons[i,f].startswith("Requires manual review")]
    return {"packId":e["packId"],"language":e["language"],"places":len(rows),
            "fields":len(names),"provenance":dict(Counter(k for _,_,_,k in names)),
            "manualReviewFields":len(pending),"manualReviewDistinctFieldLabels":len({(f,rows[i][f]) for i,f in pending}),
            "archiveSha256":e["sha256"],"reviewSha256":sha256(path)}


def report(directory, inventories):
    scripts=Path(__file__).resolve().parent
    deps=("stage_northeast_india_languages.py","northeast_india_transliteration.py","north_india_transliteration.py","sanskrit_transliteration.py",
          "sanskrit_name_policy.py","tamil_name_policy.py","west_india_transliteration.py","stage_tamil_pilot.py",
          "validate_runtime_catalog.py")
    return {"baseManifestSha256":BASE_SHA,"priorNamesManifestSha256":PARENT_SHA,
            "candidateNamesManifestSha256":sha256(directory/"IN.json"),"releaseTag":RELEASE_TAG,
            "ruleSha256":{name:sha256(scripts/name) for name in deps},"packs":inventories,
            "totalPlacesPerLanguage":sum(v[1] for v in PACKS.values()),
            "totalFieldsPerLanguage":sum(v[2] for v in PACKS.values()),
            "missingFields":0,"existingOffersUnchanged":True,"baseDatabasesModified":False,
            "reviewOnly":True,"published":False}


def check_delta(manifest,prior,combined):
    require(validate_localized_names_manifest(combined,"IN",manifest)==72,"Invalid candidate catalog")
    require({**combined,"packs":combined["packs"][:56]}==prior,"Prior offers or metadata changed")
    entries={(e["packId"],e["language"]):e for e in combined["packs"][56:]}
    require(set(entries)=={(c,l) for c in PACKS for l in LANGUAGES},"Unexpected added offers")
    return entries


def stage(base_dir,prior_path,output):
    manifest,bases,prior=inputs(base_dir,prior_path)
    require(not output.exists(),"Choose fresh output directory")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        tmp=Path(work); candidate=tmp/"candidate";candidate.mkdir()
        entries, inventories=[],[]
        for code in PACKS:
            with open_base(base_dir,bases[code]) as conn:
                rows=source_rows(conn,code)
                for lang in LANGUAGES:
                    names,reasons=complete(code,rows,lang)
                    e=offer(bases[code],lang)
                    db=tmp/f"{code}-{lang}.db"
                    with closing(sqlite3.connect(db)) as c:
                        c.executescript(SCHEMA)
                        c.executemany("INSERT INTO pack_meta VALUES (?,?)",sorted(meta_for(e).items()))
                        c.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",names)
                        c.commit();c.execute("VACUUM")
                    validate_sidecar(db,e,names,rows,name_validator=lambda n:tr.validate(n,lang))
                    archive=candidate/filename(e);gzip_file(db,archive)
                    e.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,
                             uncompressedBytes=db.stat().st_size)
                    path=candidate/f"{code}-{lang}-review.tsv.gz"
                    row_report(path,rows,names,reasons)
                    entries.append(e); inventories.append(inventory(e,rows,names,reasons,path))
                    print(f"STAGED {code}/{lang}: {len(names)} fields",flush=True)
        combined={**prior,"packs":prior["packs"]+entries}
        check_delta(manifest,prior,combined)
        inputs(base_dir,prior_path)
        write_json(candidate/"IN.json",combined)
        write_json(candidate/"review.json",report(candidate,inventories))
        candidate.rename(output)


def verify(base_dir,prior_path,directory):
    manifest,bases,prior=inputs(base_dir,prior_path)
    entries=check_delta(manifest,prior,read_json(directory/"IN.json"))
    require({p.name for p in directory.glob("*.db.gz")}=={filename(e) for e in entries.values()},
            "Candidate archive inventory differs")
    inventories=[]
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for code in PACKS:
            with open_base(base_dir,bases[code]) as conn:
                rows=source_rows(conn,code)
                for lang in LANGUAGES:
                    e=entries[code,lang]
                    require(all(e.get(k)==v for k,v in offer(bases[code],lang).items()),
                            "Incorrect initial offer or release binding")
                    db=tmp/f"{code}-{lang}.db"
                    verify_archive(directory/filename(e),e["sha256"],e["compressedBytes"],e["uncompressedBytes"],db)
                    names,reasons=complete(code,rows,lang)
                    validate_sidecar(db,e,names,rows,name_validator=lambda n:tr.validate(n,lang))
                    path=tmp/f"{code}-{lang}-review.tsv.gz"
                    row_report(path,rows,names,reasons)
                    require(sha256(path)==sha256(directory/path.name),"Field review changed")
                    inventories.append(inventory(e,rows,names,reasons,path))
                    print(f"PASS {code}/{lang}: {len(names)} fields",flush=True)
    inputs(base_dir,prior_path)
    r=report(directory,inventories)
    require(r==read_json(directory/"review.json"),"Candidate review report differs")
    print("PASS: 16 archives; exact live parent and 56 unchanged prior offers; no publication",flush=True)
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir",type=Path,required=True)
    p.add_argument("--prior-catalog",type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir",type=Path)
    mode.add_argument("--verify-dir",type=Path)
    a=p.parse_args()
    if a.output_dir:stage(a.base_dir,a.prior_catalog,a.output_dir)
    else:verify(a.base_dir,a.prior_catalog,a.verify_dir)

if __name__=="__main__":
    main()

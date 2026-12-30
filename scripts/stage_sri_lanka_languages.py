#!/usr/bin/env python3
"""Stage and verify Sri Lanka names-only candidates; never publish."""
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
from validate_runtime_catalog import validate_catalog, validate_localized_names_manifest
import sri_lanka_transliteration as tr

BASE_SHA = "0765b1b130a1e861f90e02adc7f104fb0c755c8710d6790aaf955bb06b5b49db"
INDIA_BASE_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
INDIA_SHA = "cddea759c764b772cb86b4f7f6ce509e2a1cdcb642b1265437b87722bd262ddc"
COUNTRY_SHA = "956c3dc874424261ad6a6a66e77b4f21aa9514e5ae30641c2843e3ba3baf09ce"
EVIDENCE_SHA = "c1bfa64f1f62ea6b665a8937f1c3825a0bede1693ba9b61391cf41add158bec3"
RELEASE_TAG = "localized-names-lk-v1"
PACKS = {
    "LK-1": (1,1035,3105), "LK-2": (1,1469,4407), "LK-3": (1,639,1917),
    "LK-4": (1,755,2265), "LK-5": (1,280,840), "LK-6": (1,585,1755),
    "LK-7": (1,323,969), "LK-8": (1,988,2964), "LK-9": (1,907,2721),
}
LANGUAGES = ("ta", "sa")
assert set(PACKS) == tr.PACKS


def inputs(base_dir):
    require(sha256(base_dir/"manifest.json")==BASE_SHA, "Geographic manifest drift")
    require(sha256(base_dir/"india-manifest.json")==INDIA_BASE_SHA, "India geographic manifest drift")
    require(sha256(base_dir/"IN.json")==INDIA_SHA, "Live India names catalog drift")
    require(sha256(base_dir/"countries.json")==COUNTRY_SHA, "Country catalog drift")
    require(sha256(tr.EVIDENCE)==EVIDENCE_SHA, "Native evidence drift")
    manifest=read_json(base_dir/"manifest.json")
    prior=read_json(base_dir/"countries.json")
    india=read_json(base_dir/"IN.json")
    require(tr.evidence()["baseManifestSha256"]==BASE_SHA,"Evidence bound to different base")
    require(manifest["countryCode"]=="LK" and manifest["packType"]=="province","Incorrect base country")
    bases={e["id"]:e for e in manifest["packs"]}
    require(len(bases)==len(manifest["packs"])==9 and set(bases)==set(PACKS),"Unexpected province inventory")
    require(all(bases[c]["version"]==v[0] and bases[c]["adminCode"]==c for c,v in PACKS.items()),"Incorrect base identity")
    validate_catalog(prior)
    lk=next(e for e in prior["countries"] if e["countryCode"]=="LK")
    require(lk["enabled"] and lk["layout"]=="flat" and lk["packType"]=="province"
            and "localizedNamesManifestUrl" not in lk,"Unexpected LK country entry")
    require(validate_localized_names_manifest(india,"IN",read_json(base_dir/"india-manifest.json"))==72,
            "Existing India offers invalid")
    return manifest,bases,prior

def updated_countries(prior):
    return {**prior,"countries":[{**e,"localizedNamesManifestUrl":
        "https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/LK.json"}
        if e["countryCode"]=="LK" else e for e in prior["countries"]]}

def required_rows(rows):
    return {(i,f) for i,r in rows.items() for f in FIELDS
            if isinstance(r[f],str) and r[f].strip()}


def source_rows(conn, code):
    rows = {r["id"]:dict(r) for r in conn.execute(
        "SELECT id,name,sub_district,district,state,state_code,place_type,admin_level,latitude,longitude FROM place ORDER BY id")}
    meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
    require(meta["country_code"]=="LK" and meta["pack_type"]=="province" and meta["boundary_code"]==code,
            "Incorrect geographic SQLite owner")
    require(all(r["state_code"]==code and r["state"]==tr.evidence()["provinces"][code]["canonical"]+" Province"
                and code+"|"+r["district"] in tr.evidence()["districts"]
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
            require(Counter(re.findall(r"[0-9]+",raw))==Counter(re.findall(r"[0-9]+",name)),
                    "Numeric identifier changed")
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
    deps=("stage_sri_lanka_languages.py","sri_lanka_transliteration.py","sanskrit_transliteration.py",
          "sanskrit_name_policy.py","tamil_name_policy.py","west_india_transliteration.py",
          "stage_tamil_pilot.py","validate_runtime_catalog.py")
    return {"baseManifestSha256":BASE_SHA,"indiaBaseManifestSha256":INDIA_BASE_SHA,
            "indiaNamesManifestSha256":INDIA_SHA,"priorCountryCatalogSha256":COUNTRY_SHA,
            "evidenceSha256":EVIDENCE_SHA,"countryCatalogSha256":sha256(directory/"countries.json"),
            "candidateNamesManifestSha256":sha256(directory/"LK.json"),"releaseTag":RELEASE_TAG,
            "ruleSha256":{name:sha256(scripts/name) for name in deps},"packs":inventories,
            "totalPlacesPerLanguage":sum(v[1] for v in PACKS.values()),
            "totalFieldsPerLanguage":sum(v[2] for v in PACKS.values()),
            "missingFields":0,"existingIndiaOffersUnchanged":True,"baseDatabasesModified":False,
            "reviewOnly":True,"published":False}


def check_delta(manifest,prior,countries,combined):
    validate_catalog(countries)
    require(countries==updated_countries(prior),"Unexpected country catalog change")
    require(validate_localized_names_manifest(combined,"LK",manifest)==18,"Invalid LK candidate catalog")
    entries={(e["packId"],e["language"]):e for e in combined["packs"]}
    require(set(entries)=={(c,l) for c in PACKS for l in LANGUAGES},"Unexpected added offers")
    return entries

def stage(base_dir,output):
    manifest,bases,prior=inputs(base_dir)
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
                        c.executemany("INSERT INTO pack_meta VALUES (?,?)",sorted(meta_for(e,country_code="LK").items()))
                        c.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",names)
                        c.commit();c.execute("VACUUM")
                    validate_sidecar(db,e,names,rows,name_validator=lambda n:tr.validate(n,lang),country_code="LK")
                    archive=candidate/filename(e);gzip_file(db,archive)
                    e.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,
                             uncompressedBytes=db.stat().st_size)
                    path=candidate/f"{code}-{lang}-review.tsv.gz"
                    row_report(path,rows,names,reasons)
                    entries.append(e); inventories.append(inventory(e,rows,names,reasons,path))
                    print(f"STAGED {code}/{lang}: {len(names)} fields",flush=True)
        combined={"schemaVersion":1,"countryCode":"LK","packs":entries}
        countries=updated_countries(prior)
        check_delta(manifest,prior,countries,combined)
        inputs(base_dir)
        write_json(candidate/"countries.json",countries)
        write_json(candidate/"LK.json",combined)
        write_json(candidate/"review.json",report(candidate,inventories))
        candidate.rename(output)


def verify(base_dir,directory):
    manifest,bases,prior=inputs(base_dir)
    entries=check_delta(manifest,prior,read_json(directory/"countries.json"),read_json(directory/"LK.json"))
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
                    validate_sidecar(db,e,names,rows,name_validator=lambda n:tr.validate(n,lang),country_code="LK")
                    path=tmp/f"{code}-{lang}-review.tsv.gz"
                    row_report(path,rows,names,reasons)
                    require(sha256(path)==sha256(directory/path.name),"Field review changed")
                    inventories.append(inventory(e,rows,names,reasons,path))
                    print(f"PASS {code}/{lang}: {len(names)} fields",flush=True)
    inputs(base_dir)
    r=report(directory,inventories)
    require(r==read_json(directory/"review.json"),"Candidate review report differs")
    print("PASS: 18 archives; exact LK base, 72 unchanged India offers and country pointer only; no publication",flush=True)
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir",type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir",type=Path)
    mode.add_argument("--verify-dir",type=Path)
    a=p.parse_args()
    if a.output_dir:stage(a.base_dir,a.output_dir)
    else:verify(a.base_dir,a.verify_dir)

if __name__=="__main__":
    main()

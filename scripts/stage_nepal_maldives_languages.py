#!/usr/bin/env python3
"""Prepare/recheck Nepal and Maldives sidecars from pinned live base archives."""
import argparse
from collections import Counter
from contextlib import closing
import csv
import gzip
import io
from pathlib import Path
import sqlite3
import tempfile
from stage_tamil_pilot import (FIELDS,SCHEMA,gzip_file,meta_for,open_base,read_json,require,
                               sha256,validate_sidecar,verify_archive,write_json)
from validate_runtime_catalog import validate_catalog,validate_localized_names_manifest
import nepal_maldives_transliteration as tr

PRIOR_SHA = "bddd56759dfe699f1a0b63b27f86e677d7bdba834e4bbeafb642ae9ca9de7ab1"
PINS = {"NP":"34346ba8ab3821aceb4e67f621ef1269668c37c44345ddbe681c46fc8932de81",
        "MV":"f422521538bdd722735a84b832717bb54e72c21efae086e7ab6e53d5627a6546"}
LANGS={"NP":("ta","sa"),"MV":("ta",)}
TAGS={"NP":"country-np-v2","MV":"country-mv-v1"}
COUNTS={"NP":7,"MV":21}
ROOT_URL="https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/"

def manifest(root,cc):
    p=root/cc/f"manifest-{cc}.json"
    require(sha256(p)==PINS[cc],f"{cc} manifest differs from reviewed live release")
    m=read_json(p)
    require(m["countryCode"]==cc and len(m["packs"])==COUNTS[cc] and
            len({e["id"] for e in m["packs"]})==COUNTS[cc],"base inventory mismatch")
    return m

def filename(e):
    return f"{e['packId']}-{e['language']}-base-v{e['basePackVersion']}-names-v{e['version']}.db.gz"

def offer(base,cc,lang):
    e=dict(packId=base["id"],language=lang,version=1,basePackVersion=base["version"],basePackSha256=base["sha256"])
    e["downloadUrl"]=f"https://github.com/actionanand/localtell-data/releases/download/localized-names-{cc.lower()}-v1/{filename(e)}"
    return e

def rows_from(conn,cc,b):
    meta=dict(conn.execute("select key,value from pack_meta"))
    require(meta["country_code"]==cc and meta["boundary_code"]==b["id"],"wrong base owner")
    rows={r["id"]:dict(r) for r in conn.execute("SELECT * FROM place ORDER BY id")}
    require(rows and all(r["state_code"]==b["id"] and r["name"].strip() for r in rows.values()),"wrong place identity")
    return rows

def expected(rows,cc,lang):
    names=[]; inventory={}
    for i,r in rows.items():
        for field in sorted(FIELDS):
            raw=r[field]
            if not isinstance(raw,str) or not raw.strip():continue
            try:name,reason=tr.render(raw,cc,lang)
            except ValueError as exc:raise ValueError(f"{cc}/{i}/{field}: {raw!r}: {exc}") from exc
            names.append((i,field,name,"generated_transliteration"))
            inventory[(raw,name,reason)]=inventory.get((raw,name,reason),0)+1
    required={(i,f) for i,r in rows.items() for f in FIELDS if isinstance(r[f],str) and r[f].strip()}
    require({(i,f) for i,f,_,_ in names}==required and len(names)==len(required),"field coverage differs")
    return names,inventory

def report_rows(directory,cc,lang,inventory):
    dest=directory/f"{cc}-{lang}-review.tsv.gz"
    with dest.open("xb") as raw,gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as gz,io.TextIOWrapper(gz,encoding="utf-8",newline="") as out:
        w=csv.writer(out,delimiter="\t",lineterminator="\n")
        w.writerow(("canonical","localized","source_reason","field_count"))
        for (source,localized,reason),count in sorted(inventory.items()):w.writerow((source,localized,reason,count))
    return sha256(dest)

def countries(prior):
    validate_catalog(prior)
    result={**prior,"countries":[]}
    for row in prior["countries"]:
        cc=row["countryCode"]
        if cc in LANGS:
            require(row["enabled"] and row["manifestUrl"].endswith(f"/{TAGS[cc]}/manifest-{cc}.json")
                    and "localizedNamesManifestUrl" not in row,"unexpected live country entry")
            row={**row,"localizedNamesManifestUrl":ROOT_URL+cc+".json"}
        result["countries"].append(row)
    require({r["countryCode"] for r in result["countries"]}>=set(LANGS),"missing country")
    validate_catalog(result)
    return result

def run(root,prior_path,out,verify=False):
    require(sha256(prior_path)==PRIOR_SHA,"SOI country catalog has changed; review the delta before activation")
    prior=read_json(prior_path)
    proposed=countries(prior)
    if verify:require(read_json(out/"countries-soi-v1.json")==proposed,"catalog delta mismatch")
    else:out.mkdir(parents=True,exist_ok=False);write_json(out/"countries-soi-v1.json",proposed)
    reports=[]
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        for cc,langs in LANGS.items():
            m=manifest(root,cc)
            entries=[]; inventories={l:Counter() for l in langs}
            existing=read_json(out/f"{cc}.json") if verify else None
            if verify:
                require(validate_localized_names_manifest(existing,cc,m)==COUNTS[cc]*len(langs),"offer inventory invalid")
                require({(e["packId"],e["language"]) for e in existing["packs"]}==
                        {(b["id"],l) for b in m["packs"] for l in langs},"unexpected language coverage")
            for b in m["packs"]:
                with open_base(root/cc,b) as conn:
                    rows=rows_from(conn,cc,b)
                    for lang in langs:
                        names,inv=expected(rows,cc,lang);inventories[lang].update(inv)
                        e=offer(b,cc,lang)
                        db=tmp/"names.db"
                        dest=out/filename(e)
                        if verify:
                            stored=next(x for x in existing["packs"] if (x["packId"],x["language"])==(b["id"],lang))
                            require(all(stored[k]==v for k,v in e.items()),"offer differs")
                            e=stored
                            verify_archive(dest,e["sha256"],e["compressedBytes"],e["uncompressedBytes"],db)
                        else:
                            with closing(sqlite3.connect(db)) as c:
                                c.executescript(SCHEMA)
                                c.executemany("INSERT INTO pack_meta VALUES (?,?)",sorted(meta_for(e,country_code=cc).items()))
                                c.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",names)
                                c.commit();c.execute("VACUUM")
                            gzip_file(db,dest)
                            e.update(sha256=sha256(dest),compressedBytes=dest.stat().st_size,uncompressedBytes=db.stat().st_size)
                        validate_sidecar(db,e,names,rows,name_validator=lambda n:tr.validate(n,lang),country_code=cc)
                        db.unlink()
                        entries.append(e)
                        reports.append(dict(countryCode=cc,packId=b["id"],language=lang,baseVersion=b["version"],
                                            places=len(rows),fields=len(names),archiveSha256=e["sha256"]))
                        print(f"PASS {b['id']}/{lang}: {len(names)} fields",flush=True)
            final=dict(schemaVersion=1,countryCode=cc,packs=entries)
            require(validate_localized_names_manifest(final,cc,m)==COUNTS[cc]*len(langs),"invalid final manifest")
            if verify:require(final==existing,"manifest differs")
            else:write_json(out/f"{cc}.json",final)
            for lang,inv in inventories.items():
                p=tmp if verify else out
                digest=report_rows(p,cc,lang,inv)
                if verify:require(digest==sha256(out/f"{cc}-{lang}-review.tsv.gz"),"review inventory differs")
    report=dict(baseManifestSha256=PINS,priorCountryCatalogSha256=sha256(prior_path),
                proposedCountryCatalogSha256=sha256(out/"countries-soi-v1.json"),packs=reports,
                generatedFields=sum(r["fields"] for r in reports),missingFields=0,
                baseDatabasesModified=False,manualLinguisticReviewPending=True,published=False)
    if verify:
        require(read_json(out/"review.json")==report,"review report differs")
        require({p.name for p in out.glob("*.db.gz")}==
                {filename(e) for cc in LANGS for e in read_json(out/f"{cc}.json")["packs"]},"extra archive")
    else:write_json(out/"review.json",report)
    print(f"PASS: {len(reports)} sidecars, {report['generatedFields']} fields, no base changes; review only")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir",type=Path,required=True)
    p.add_argument("--prior-catalog",type=Path,required=True)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--output-dir",type=Path);g.add_argument("--verify-dir",type=Path)
    a=p.parse_args()
    run(a.base_dir,a.prior_catalog,a.output_dir or a.verify_dir,bool(a.verify_dir))

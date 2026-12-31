#!/usr/bin/env python3
"""Prepare an isolated production-format territorial release; never activate a catalog."""
import argparse
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

ROOT=Path(__file__).resolve().parents[2]
BASE_SHA="935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
NAMES_SHA="cddea759c764b772cb86b4f7f6ce509e2a1cdcb642b1265437b87722bd262ddc"
REVIEW_SHA="1128ce7968b18c38f05f2b0d99d00eb12543617d1a773ff277da6ee50af0ef58"
V3_SHA="cf1607d2f79a48b1945936d28cda9c3f19d3ff7f08d4c5d36612ded13e41115a"
JKLA_SHA="1a1e60df374ee1b5a8a54b31fecbf4370e6c7f3cbbe52b4ef6a52cd7c7359f7b"
REGISTRY_SHA="818d5131f727db371b3f31eec6b0276ed81bfcc986128a9e2d2acedbf9627029"
REFERENCE_SHA="4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
PACKS=set("AR GJ HP HR JK LA PB RJ SK UK".split())
ALL_PACKS=set("AN AP AR AS BR CG CH DH DL GA GJ HP HR JH JK KA KL LA LD MH ML MN MP MZ NL OD PB PY RJ SK TN TR TS UK UP WB".split())
LANGS={"ta","sa"}
TAG="cell-data-v3-territorial-v1"
URL=f"https://github.com/actionanand/localtell-data/releases/download/{TAG}/"
APP_REVISION="90f18d872f212f91d5bd0ceefe493450c106db82"
DATA_REVIEW="2dd4210614e0cd62d9bfbc25c4cd0723f4c59c3c"
ANDROID_RUN=52950655933

def require(condition,message):
    if not condition: raise ValueError(message)
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def pinned(p,h):
    require(sha(p)==h,f"Checksum mismatch: {p}")
    return json.loads(p.read_text(encoding="utf-8"))
def write(p,data):
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def meta(db): return dict(db.execute("SELECT key,value FROM pack_meta"))
def names_meta(e):
    return dict(schema_version="1",country_code="IN",pack_id=e["packId"],language=e["language"],
                version=str(e["version"]),base_pack_version=str(e["basePackVersion"]),base_pack_sha256=e["basePackSha256"])
def inflate(path,e,destination):
    require(path.stat().st_size==e["compressedBytes"] and sha(path)==e["sha256"],f"Archive identity: {path}")
    with gzip.open(path,"rb") as stream,destination.open("xb") as f: shutil.copyfileobj(stream,f)
    require(destination.stat().st_size==e["uncompressedBytes"],f"Uncompressed size: {path}")
def compress(src,dst):
    with src.open("rb") as f,dst.open("xb") as out:
        with gzip.GzipFile(filename="",mode="wb",fileobj=out,mtime=0,compresslevel=9) as z: shutil.copyfileobj(f,z)
def archive_info(p,db):
    return dict(downloadUrl=URL+p.name,sha256=sha(p),compressedBytes=p.stat().st_size,uncompressedBytes=db.stat().st_size)
def integrity(db):
    require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"SQLite integrity")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(),"Foreign key violation")
def fields(db):
    return {(r[0],f) for r in db.execute("SELECT id,name,sub_district,district,state FROM place") for f,v in zip(("name","sub_district","district","state"),r[1:]) if v and v.strip()}
def compare_payload(before,after,expected_meta):
    integrity(before);integrity(after)
    schema="SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    a=before.execute(schema).fetchall();b=after.execute(schema).fetchall()
    require(a==b,"Schema modified")
    for type_,name,_,_ in a:
        if type_!="table" or name=="pack_meta":continue
        identifier='"'+name.replace('"','""')+'"'
        n=len(before.execute(f"PRAGMA table_info({identifier})").fetchall())
        query=f"SELECT * FROM {identifier} ORDER BY "+",".join(str(i) for i in range(1,n+1))
        require(before.execute(query).fetchall()==after.execute(query).fetchall(),f"Payload changed: {name}")
    require(meta(after)==expected_meta,"Metadata differs")
def rewrite(src,e,output,name,updates,validate):
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp); original=t/"original.db"; inflated=t/"roundtrip.db"; dbfile=t/"active.db"
        inflate(src,e,original)
        shutil.copyfile(original,dbfile)
        with closing(sqlite3.connect(original)) as before, closing(sqlite3.connect(dbfile)) as db:
            validate(before)
            expected=meta(before)
            for key,value in updates.items():
                require(key in expected,f"Missing metadata key {key}")
                db.execute("UPDATE pack_meta SET value=? WHERE key=?",(value,key))
                expected[key]=value
            db.commit();compare_payload(before,db,expected)
        arc=output/name; compress(dbfile,arc); info=archive_info(arc,dbfile)
        inflate(arc,info,inflated)
        with closing(sqlite3.connect(original)) as before,closing(sqlite3.connect(inflated)) as after:
            compare_payload(before,after,expected)
        return info

def prepare(a):
    oldbase=pinned(a.base_manifest,BASE_SHA);oldnames=pinned(a.names_catalog,NAMES_SHA)
    review=pinned(ROOT/"documentation/reviews/india-border-source-area-review.json",REVIEW_SHA)
    v3=pinned(a.v3/"reconciliation-report.json",V3_SHA)
    jkla=pinned(a.jkla/"review-report.json",JKLA_SHA)
    registry=ROOT/"config/india-reviewed-points-v4.json";pinned(registry,REGISTRY_SHA)
    base={e["id"]:e for e in oldbase["packs"]}; names={(e["packId"],e["language"]):e for e in oldnames["packs"]}
    require(oldbase["schemaVersion"]==2 and oldnames["schemaVersion"]==1 and oldnames["countryCode"]=="IN","Catalog schema")
    require(len(base)==len(oldbase["packs"])==36 and set(base)==ALL_PACKS,"Base inventory")
    require(len(names)==len(oldnames["packs"])==72 and set(names)=={(k,l) for k in ALL_PACKS for l in LANGS},"Name inventory")
    for (k,l),n in names.items():require((n["basePackVersion"],n["basePackSha256"])==(base[k]["version"],base[k]["sha256"]),f"Old base mismatch {k}/{l}")
    reviewed={**v3["candidates"],**{k:v["archive"] for k,v in jkla["candidates"].items()}}
    reviewed_names={(e["packId"],e["language"]):e for e in v3["sidecars"]+jkla["sidecars"]}
    require(set(reviewed)==PACKS and set(reviewed_names)=={(k,l) for k in PACKS for l in LANGS},"Reviewed inventory")
    e_by_file={e["file"]:e for e in reviewed.values()} | {e["file"]:e for e in reviewed_names.values()}
    require(len(e_by_file)==30 and {e["file"]:e["sha256"] for e in review["archives"]}=={k:e["sha256"] for k,e in e_by_file.items()},"Review report archive mismatch")
    require(not a.output.exists(),"Use a fresh output directory")
    a.output.mkdir(parents=True)
    counts={};changes=[]
    # Build base and both names together; filenames differ from all historic releases.
    for k in sorted(PACKS):
        folder=a.jkla if k in {"JK","LA"} else a.v3
        e=reviewed[k]; b=base[k]
        require(e["version"]>b["version"],"Non-increasing base version")
        def check_base(db):
            m=meta(db)
            require(m["schema_version"]=="3" and m["pack_id"]==k and m["pack_name"]==b["name"] and m["pack_version"]==str(e["version"]),"Base identity")
            require(m["territorial_boundary_reference_sha256"]==REFERENCE_SHA and m["territorial_boundary_review_only"]=="true","Review-only metadata")
            require(m["territorial_boundary_mode"] in {"reference-with-original-locality-gate","original-boundary-with-reviewed-points"},"Unsupported lookup contract")
            require(db.execute("SELECT COUNT(*) FROM locality_lookup_gate").fetchone()[0]>0,"Missing original locality gate")
            require(db.execute("SELECT COUNT(*) FROM place_geometry").fetchone()==db.execute("SELECT COUNT(*) FROM place_geometry_rtree").fetchone(),"Missing RTree rows")
            counts[k]=dict(canonical=db.execute("SELECT COUNT(*) FROM place").fetchone()[0],localized=0)
            field_keys=fields(db); counts[k]["fieldKeys"]=field_keys
        info=rewrite(folder/e["file"],e,a.output,f"{k}-territorial-v{e['version']}.db.gz",{"territorial_boundary_review_only":"false"},check_base)
        base[k]={**b,"version":e["version"],**info}
        for l in sorted(LANGS):
            n=reviewed_names[k,l]; old=names[k,l]
            require(n["version"]>old["version"] and (n["basePackVersion"],n["basePackSha256"])==(e["version"],e["sha256"]),"Names version/base binding")
            def check_names(db):
                require(meta(db)==names_meta(n),"Review names identity")
                rows=db.execute("SELECT place_id,field FROM localized_place_name").fetchall()
                require(set(rows)==counts[k]["fieldKeys"] and len(rows)==len(set(rows)),"Name coverage or duplicates")
                counts[k]["localized"]+=len(rows)
            info2=rewrite(folder/n["file"],n,a.output,f"{k}-{l}-territorial-base-v{e['version']}-names-v{n['version']}.db.gz",{"base_pack_sha256":info["sha256"]},check_names)
            names[k,l]={**old,"version":n["version"],"basePackVersion":e["version"],"basePackSha256":info["sha256"],**info2}
        counts[k].pop("fieldKeys")
        changes.append(dict(packId=k,base=base[k],names=[names[k,l] for l in sorted(LANGS)],**counts[k]))
        print(f"PASS {k}: production-format base + two names; schema, all non-metadata rows and roundtrip exactly match reviewed bytes",flush=True)
    require(sum(x["canonical"] for x in counts.values())==89717 and sum(x["localized"] for x in counts.values())==715636,"Review row counts")
    for (k,l),n in names.items():require((n["basePackVersion"],n["basePackSha256"])==(base[k]["version"],base[k]["sha256"]),f"Candidate base mismatch {k}/{l}")
    write(a.output/"manifest.json",{**oldbase,"generatedAt":"2026-12-31T11:23:04Z","packs":[base[x["id"]] for x in oldbase["packs"]]})
    write(a.output/"IN-territorial-v1.json",{**oldnames,"packs":[names[x["packId"],x["language"]] for x in oldnames["packs"]]})
    shutil.copyfile(registry,a.output/"india-reviewed-points-v4.json")
    write(a.output/"provenance-IN-territorial-v1.json",dict(releaseTag=TAG,productionFormat=True,activationAuthorized=False,legacyCatalogUnchanged=True,
        dataReviewRevision=DATA_REVIEW,appCompatibilityRevision=APP_REVISION,androidValidationRun=ANDROID_RUN,registrySha256=REGISTRY_SHA,
        referenceSha256=REFERENCE_SHA,sourceBaseManifestSha256=BASE_SHA,sourceNamesCatalogSha256=NAMES_SHA,sourceAreaReviewSha256=REVIEW_SHA,
        canonicalRows=89717,localizedFields=715636,changedBaseCount=10,changedNamesCount=20,unchangedBaseCount=26,unchangedNamesCount=52,
        pendingActivationGates=["Review existing Nepal/Bhutan overlaps","Validate exact production-format artifacts in compatible app and upgrade","Activate only paired territorial catalog pointers; preserve legacy pointers"],changes=changes))
    files=sorted(a.output.iterdir())
    (a.output/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p.name}\n" for p in files),encoding="utf-8")
    print("PASS: 36 base offers and 72 localized offers, 10 converted bases and 20 rebound sidecars; no activation",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("base-manifest","names-catalog","v3","jkla","output"):p.add_argument("--"+k,type=Path,required=True)
    prepare(p.parse_args())

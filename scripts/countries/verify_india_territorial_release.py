#!/usr/bin/env python3
"""Independently verify the isolated territorial release against its reviewed source."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3
import tempfile
from prepare_india_territorial_release import (BASE_SHA,NAMES_SHA,REVIEW_SHA,REGISTRY_SHA,
    PACKS,ALL_PACKS,LANGS,URL,REFERENCE_SHA,ROOT,sha,pinned,require,names_meta)

def read(p): return json.loads(p.read_text(encoding="utf-8"))
def entries(d,key): return {key(e):e for e in d["packs"]}
def verify(a):
    oldbase=entries(pinned(a.base_manifest,BASE_SHA),lambda e:e["id"])
    oldnames=entries(pinned(a.names_catalog,NAMES_SHA),lambda e:(e["packId"],e["language"]))
    reviewed=pinned(ROOT/"documentation/reviews/india-border-source-area-review.json",REVIEW_SHA)
    p=a.release
    base_doc=read(p/"manifest.json");names_doc=read(p/"IN-territorial-v1.json")
    base=entries(base_doc,lambda e:e["id"]);names=entries(names_doc,lambda e:(e["packId"],e["language"]))
    require(base_doc["schemaVersion"]==2 and names_doc["schemaVersion"]==1 and names_doc["countryCode"]=="IN","Catalog schemas")
    require(len(base)==len(base_doc["packs"])==36 and set(base)==ALL_PACKS,"Base inventory")
    require(len(names)==len(names_doc["packs"])==72 and set(names)=={(k,l) for k in ALL_PACKS for l in LANGS},"Names inventory")
    require({k for k in base if base[k]!=oldbase[k]}==PACKS and {k for k in names if names[k]!=oldnames[k]}=={(k,l) for k in PACKS for l in LANGS},"Unapproved offer changes")
    for (k,l),n in names.items():
        require((n["basePackVersion"],n["basePackSha256"])==(base[k]["version"],base[k]["sha256"]),f"Name binding {k}/{l}")
    checks={}
    for line in (p/"SHA256SUMS").read_text().splitlines():
        digest,name=line.split("  ",1)
        require(name==Path(name).name and name not in checks and sha(p/name)==digest,"Checksum inventory")
        checks[name]=digest
    require(set(checks)=={x.name for x in p.iterdir() if x.name!="SHA256SUMS"} and len(checks)==34,"Unlisted assets")
    require(sha(p/"india-reviewed-points-v4.json")==REGISTRY_SHA,"Registry differs")
    counts=[0,0]
    with tempfile.TemporaryDirectory() as t:
        temp=Path(t)
        def extract(e,name):
            expected=e["downloadUrl"]
            require(expected.startswith(URL) and expected[len(URL):]==Path(expected).name,"Untrusted asset URL")
            arc=p/Path(expected).name
            require(sha(arc)==e["sha256"] and arc.stat().st_size==e["compressedBytes"],"Failed archive binding")
            raw=gzip.decompress(arc.read_bytes());require(len(raw)==e["uncompressedBytes"],"Size mismatch")
            dest=temp/name;dest.write_bytes(raw);return dest
        for k in sorted(PACKS):
            e=base[k];require(e["version"]>oldbase[k]["version"],"Base version regression")
            with closing(sqlite3.connect(extract(e,f"{k}.db"))) as db:
                require(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"Base integrity")
                m=dict(db.execute("SELECT * FROM pack_meta"))
                require(m["pack_id"]==k and m["pack_version"]==str(e["version"]) and m["schema_version"]=="3" and m["territorial_boundary_review_only"]=="false" and m["territorial_boundary_reference_sha256"]==REFERENCE_SHA,"Base contract")
                require(db.execute("SELECT COUNT(*) FROM locality_lookup_gate").fetchone()[0]>0,"Locality gate missing")
                require(db.execute("SELECT COUNT(*) FROM place_geometry").fetchone()==db.execute("SELECT COUNT(*) FROM place_geometry_rtree").fetchone(),"RTree coverage")
                rows=db.execute("SELECT id,name,sub_district,district,state FROM place").fetchall()
                fields={(r[0],f) for r in rows for f,v in zip(("name","sub_district","district","state"),r[1:]) if v and v.strip()}
                counts[0]+=len(rows)
                for l in sorted(LANGS):
                    n=names[k,l];require(n["version"]>oldnames[k,l]["version"],"Names version regression")
                    with closing(sqlite3.connect(extract(n,f"{k}-{l}.db"))) as nd:
                        require(nd.execute("PRAGMA integrity_check").fetchone()==("ok",) and dict(nd.execute("SELECT * FROM pack_meta"))==names_meta(n),"Names integrity/identity")
                        local=nd.execute("SELECT place_id,field FROM localized_place_name").fetchall()
                        require(len(local)==len(fields) and set(local)==fields,"Names fields not exact")
                        counts[1]+=len(local)
            print(f"PASS {k}: serialized base and exact paired language coverage")
    require(counts==[reviewed["canonicalRows"],reviewed["localizedFields"]],"Row counts")
    proof=read(p/"provenance-IN-territorial-v1.json")
    require(proof["activationAuthorized"] is False and proof["legacyCatalogUnchanged"] is True and proof["registrySha256"]==REGISTRY_SHA,"Release authorization mismatch")
    print(f"PASS: {counts[0]} canonical rows; {counts[1]} localized fields; 36/72 offers; no activation")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("base-manifest","names-catalog","release"):p.add_argument("--"+k,type=Path,required=True)
    verify(p.parse_args())

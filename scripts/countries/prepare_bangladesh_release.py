#!/usr/bin/env python3
"""Promote only the independently verified Bangladesh draft into local release assets.

Never builds unreviewed source geometry, changes an existing country, uploads
assets, creates a tag, or activates a runtime catalog. The ordinary country
config stays draft to prevent bypassing the India-protection/name-review gate.
"""
import argparse
from contextlib import closing
import datetime as dt
import gzip
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import unicodedata

from audit_bangladesh_boundaries import ROOT, read_india, INDIA_BORDER_PACKS
from build_geographic_pack import bbox
from country_tools import load_country, paths, sha256, gzip_deterministic
from smoke_country import lookup
from stage_bangladesh_candidate import (SOURCE_SHA, INDIA_MANIFEST_SHA, IDENTITIES_SHA,
    DECISIONS_SHA, EXPECTED, POLICY, canonical_sha)
from verify_bangladesh_candidate import check_candidate, COORDINATES_SHA

REPO = "actionanand/localtell-data"
TAG = "country-bd-v1"
REVIEW_NAME_POLICY = "source-latin-or-original-bengali-v1"
NAME_POLICY = "source-latin-or-romanized-with-original-bengali-v1"
RELEASE_POLICY = "bangladesh-reviewed-promotion-v2"
ROMANIZATION_POLICY = "generated-latin-with-original-bengali-v1"
ROMANIZATION_SHA = "c1f1905e6b2d53c44d075ee40a5e2c80ddf8d758b1c0e093677a137c03b8ecdd"
SPEC = ROOT / "config/bangladesh-reviewed-release.json"
SPEC_SHA = "7829f60f2c5d5570dcab3fd69abac55a49b54da4d47be35b6c8754493e6161d6"
IDS = ROOT / "documentation/reviews/bangladesh-boundary-identities.json"
DECISIONS = ROOT / "documentation/reviews/bangladesh-name-decisions.json"
COORDINATES = ROOT / "documentation/reviews/bangladesh-candidate-coordinate-tests.json"
ROMANIZATIONS = ROOT / "documentation/reviews/bangladesh-romanized-names.json"
PLACES = ("id","name","place_type","admin_level","sub_district","district","state","state_code","latitude","longitude")
GEOMETRY = ("id","place_id","geometry")
RTREE = ("id","min_lat","max_lat","min_lng","max_lng")
BASE_META = {"schema_version":"3","country_code":"BD","country_name":"Bangladesh","pack_type":"division",
             "boundary_admin_level":"4","district_admin_level":"5","subdistrict_admin_level":"","source_sha256":SOURCE_SHA}
REVIEW_META = {"review_only":"true","review_boundary_policy":POLICY,
               "review_india_manifest_sha256":INDIA_MANIFEST_SHA,"review_name_policy":REVIEW_NAME_POLICY,
               "review_name_decisions_sha256":DECISIONS_SHA,"review_boundary_identities_sha256":IDENTITIES_SHA,
               "naming_policy":"60052279f9ead39480be39990651ef36b54f2d7c4faf2f3d9625c4e27d3a6538"}
PRODUCTION_META = {"release_policy":RELEASE_POLICY,"boundary_policy":POLICY,
                   "india_manifest_sha256":INDIA_MANIFEST_SHA,"name_policy":NAME_POLICY,
                   "name_decisions_sha256":DECISIONS_SHA,"boundary_identities_sha256":IDENTITIES_SHA,
                   "romanization_sha256":ROMANIZATION_SHA,
                   "naming_policy":canonical_sha({"policy":NAME_POLICY,"decisionsSha256":DECISIONS_SHA,
                                                  "romanizationSha256":ROMANIZATION_SHA})}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def logical_payload(db):
    """Bind all place fields/IDs and the exact stored rings, not SQLite page layout.

    Representative coordinates are compared at the schema-v3 ring precision
    (seven decimal degrees). Original SQLite coordinates remain unchanged.
    RTree bounds are checked independently, since SQLite stores float32 bounds.
    """
    for table,columns in (("place",PLACES),("place_geometry",GEOMETRY),("place_geometry_rtree",RTREE)):
        if tuple(row[1] for row in db.execute(f"PRAGMA table_info({table})"))!=columns:
            raise ValueError(f"unexpected schema-v3 columns: {table}")
    places=[]
    for record in db.execute("SELECT "+",".join(PLACES)+" FROM place ORDER BY id"):
        if record[-2] is None or record[-1] is None or not(-90<=record[-2]<=90 and -180<=record[-1]<=180):
            raise ValueError("missing or invalid representative coordinate")
        places.append([*record[:-2],format(record[-2],".7f"),format(record[-1],".7f")])
    rings=[list(row) for row in db.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id")]
    return {"places":places,"geometry":rings}



def has_bengali(value):
    return any("BENGALI" in unicodedata.name(c,"") for c in value)


def bilingual_name(row):
    return f"{row['romanizedName']} ({row['bengaliName']})"


def load_romanizations():
    """Resolve exactly the previously reviewed Bengali fallback identities.

    The stored names are readable generated Romanizations, not sourced English
    spellings. Complete Bengali text, including qualifiers, is never replaced.
    The pre-existing source evidence and review candidate remain unchanged.
    """
    raw=read_json(ROMANIZATIONS)
    decisions=read_json(DECISIONS)
    ids=read_json(IDS)
    if (canonical_sha(raw)!=ROMANIZATION_SHA or canonical_sha(decisions)!=DECISIONS_SHA
            or canonical_sha(ids)!=IDENTITIES_SHA or raw.get("countryCode")!="BD"
            or raw.get("sourceSha256")!=SOURCE_SHA or raw.get("nameDecisionsSha256")!=DECISIONS_SHA
            or raw.get("policy")!=ROMANIZATION_POLICY):
        raise ValueError("Romanization evidence differs from pinned review")
    expected={r["identity"]:r for r in decisions["decisions"]
              if r["method"] in {"original-bengali","complete-bengali-fragment"}}
    rows=raw["entries"]
    if len(rows)!=289 or len(expected)!=289 or {r["identity"] for r in rows}!=set(expected):
        raise ValueError("Romanization coverage must match all 289 Bengali fallback identities")
    result={code:[] for code in EXPECTED}
    seen=set()
    for row in rows:
        original=expected[row["identity"]]
        latin=row["romanizedName"]
        key=(row["packId"],row["placeId"])
        if (key in seen or row["packId"]!=original["packId"]
                or type(row["placeId"]) is not int or row["placeId"]<=0
                or row["bengaliName"]!=original["displayName"] or not has_bengali(row["bengaliName"])
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .,'-]*",latin)
                or not re.search(r"[A-Za-z]",latin) or latin!=latin.strip()):
            raise ValueError(f"invalid Romanization evidence: {row['identity']}")
        seen.add(key)
        result[row["packId"]].append({**row,"district":ids["districts"][original["districtCode"]]["name"],
                                      "placeType":original["placeType"],"point":original["point"]})
    return result


def verify_display_names(db, code, rows, *, review):
    # Exact place ID plus hierarchy, point and full name prevent changing a
    # homonymous locality or accepting a different source candidate.
    expected={}
    for row in rows:
        name=row["bengaliName"] if review else bilingual_name(row)
        lat,lon=row["point"]
        matches=db.execute("""SELECT count(*) FROM place WHERE id=? AND name=? AND state_code=?
          AND district=? AND place_type=? AND abs(latitude-?)<=1e-7 AND abs(longitude-?)<=1e-7""",
            (row["placeId"],name,code,row["district"],row["placeType"],lat,lon)).fetchone()[0]
        if matches!=1 or row["placeId"] in expected:
            raise ValueError(f"{code}: Romanization identity or name mismatch: {row['identity']}")
        expected[row["placeId"]]=name
    actual={pid:name for pid,name in db.execute("SELECT id,name FROM place") if has_bengali(name)}
    if actual!=expected:
        raise ValueError(f"{code}: unreviewed Bengali display name or missing original")


def load_spec():
    spec=read_json(SPEC)
    if canonical_sha(spec)!=SPEC_SHA:
        raise ValueError("reviewed release specification changed")
    ids=read_json(IDS)
    romanizations=load_romanizations()
    if (canonical_sha(ids)!=IDENTITIES_SHA or canonical_sha(read_json(DECISIONS))!=DECISIONS_SHA
            or canonical_sha(read_json(COORDINATES))!=COORDINATES_SHA
            or spec.get("countryCode")!="BD" or spec.get("sourceSha256")!=SOURCE_SHA
            or spec.get("indiaManifestSha256")!=INDIA_MANIFEST_SHA or spec.get("releaseTag")!=TAG
            or spec.get("nameDecisionsSha256")!=DECISIONS_SHA or spec.get("boundaryIdentitiesSha256")!=IDENTITIES_SHA
            or spec.get("coordinateTestsSha256")!=COORDINATES_SHA
            or spec.get("romanizationSha256")!=ROMANIZATION_SHA
            or list(spec["packs"])!=sorted(EXPECTED)):
        raise ValueError("release specification disagrees with pinned review")
    for order,(code,pack) in enumerate(spec["packs"].items(),1):
        children=sorted(k for k,v in ids["districts"].items() if v["division"]==code)
        if (pack["name"]!=ids["divisions"][code]["name"] or pack["districtCodes"]!=children
                or pack["settlements"]!=EXPECTED[code] or pack["places"]!=EXPECTED[code]+len(children)+1
                or pack["version"]!=1 or pack["displayOrder"]!=order
                or pack["romanizedNames"]!=len(romanizations[code])
                or not re.fullmatch(r"[0-9a-f]{64}",pack["logicalSha256"])
                or not re.fullmatch(r"[0-9a-f]{64}",pack["productionLogicalSha256"])):
            raise ValueError(f"invalid reviewed pack specification: {code}")
    return spec


def expected_metadata(code, pack, review):
    return {**BASE_META,"pack_id":code,"boundary_code":code,"pack_name":pack["name"],
            "pack_version":str(pack["version"]),"district_codes":",".join(pack["districtCodes"]),
            **(REVIEW_META if review else PRODUCTION_META)}


def validate_db(path, code, pack, *, review):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)] or db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError(f"{code}: SQLite integrity failed")
        if db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()!=("ok",):
            raise ValueError(f"{code}: RTree integrity failed")
        if dict(db.execute("SELECT key,value FROM pack_meta"))!=expected_metadata(code,pack,review):
            raise ValueError(f"{code}: wrong or incomplete {'review' if review else 'production'} metadata")
        payload=logical_payload(db)
        expected_digest=pack["logicalSha256" if review else "productionLogicalSha256"]
        if (len(payload["places"])!=pack["places"] or len(payload["geometry"])!=pack["geometryRows"]
                or canonical_sha(payload)!=expected_digest):
            raise ValueError(f"{code}: logical contents differ from independently reviewed data; stop and compare")
        # A correct logical digest must not hide a missing or overly broad
        # RTree row. Float32 rounding is allowed only within a tight envelope.
        index=db.execute("SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree ORDER BY id").fetchall()
        if len(index)!=len(payload["geometry"]):
            raise ValueError(f"{code}: RTree row count differs")
        for (rid,lo,hi,xlo,xhi),(gid,_,encoded) in zip(index,payload["geometry"]):
            ring=[tuple(map(float,p.split(","))) for p in encoded.split(";")]
            a,b,c,d=bbox(ring)
            if (rid!=gid or not(lo<=a<=b<=hi and xlo<=c<=d<=xhi)
                    or max(a-lo,hi-b,c-xlo,xhi-d)>0.00003):
                raise ValueError(f"{code}: RTree bounds differ at geometry {gid}")
    return expected_digest


def promote_db(source, target, code, pack, romanizations):
    validate_db(source,code,pack,review=True)
    # SQLite backup copies the verified logical DB without relying on its
    # raw file-page layout, then changes only metadata and the 289
    # identity-scoped display names on the new copies.
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            verify_display_names(src,code,romanizations,review=True)
            src.backup(dst)
            for row in romanizations:
                changed=dst.execute("UPDATE place SET name=? WHERE id=? AND name=?",
                                    (bilingual_name(row),row["placeId"],row["bengaliName"])).rowcount
                if changed!=1:
                    raise ValueError(f"{code}: failed to update exact reviewed name")
            verify_display_names(dst,code,romanizations,review=False)
            dst.executemany("DELETE FROM pack_meta WHERE key=?",[(k,) for k in REVIEW_META])
            dst.executemany("INSERT INTO pack_meta VALUES (?,?)",list(PRODUCTION_META.items()))
            dst.commit()
    validate_db(target,code,pack,review=False)


def entry(code,pack,raw,gz):
    return {"id":code,"name":pack["name"],"adminCode":code,"version":pack["version"],
            "displayOrder":pack["displayOrder"],"downloadUrl":f"https://github.com/{REPO}/releases/download/{TAG}/{code}.db.gz",
            "sha256":sha256(gz),"compressedBytes":gz.stat().st_size,"uncompressedBytes":raw.stat().st_size}


def release_files(spec):
    return sorted([f"{code}.db.gz" for code in spec["packs"]]+["manifest-BD.json","provenance-BD.json"])


def checksums(directory,spec):
    return "".join(f"{sha256(directory/name)}  {name}\n" for name in release_files(spec))


def verify_production_lookups(raw,india_assets):
    suite=read_json(COORDINATES)
    if canonical_sha(suite)!=COORDINATES_SHA:
        raise ValueError("reference coordinate suite differs")
    names={r["identity"]:bilingual_name(r) for rows in load_romanizations().values() for r in rows}
    with tempfile.TemporaryDirectory() as tmp:
        ind=Path(tmp)
        for code in INDIA_BORDER_PACKS:
            with gzip.open(india_assets/f"{code}.db.gz","rb") as src,(ind/f"{code}.db").open("wb") as dst:
                shutil.copyfileobj(src,dst)
        for t in suite["tests"]:
            found={}
            for code in EXPECTED:
                r=lookup(raw/f"{code}.db",t)
                if r.get("resolution_method") in {"polygon","nearest_place_fallback"}:
                    found[code]=r
                elif r.get("resolution_method")!="outside_pack":
                    raise ValueError(f"incomplete production reference lookup: {code}/{t['label']}")
            expected=t["expectedPackId"]
            if set(found)!=({expected} if expected else set()):
                raise ValueError(f"production lookup mismatch: {t['label']}")
            if expected:
                r=found[expected]
                if r.get("state_code")!=expected or r.get("district")!=t.get("expectedDistrict") or not r.get("name") or r["name"]=="None":
                    raise ValueError(f"production hierarchy mismatch: {t['label']}")
                if t.get("sourceIdentity") in names:
                    if r["name"]!=names[t["sourceIdentity"]]:
                        raise ValueError(f"production Romanized lookup mismatch: {t['label']}")
                    print(f"PASS bilingual display: {r['name']}",flush=True)
            if t.get("expectedIndiaPackId"):
                r=lookup(ind/f"{t['expectedIndiaPackId']}.db",t)
                if r.get("resolution_method") not in {"polygon","nearest_place_fallback"}:
                    raise ValueError(f"original Indian lookup changed: {t['label']}")
            print(f"PASS production lookup: {t['label']} -> {expected or 'outside Bangladesh'}",flush=True)


def validate_reference(india_manifest,india_assets):
    if sha256(india_manifest)!=INDIA_MANIFEST_SHA:
        raise ValueError("India manifest changed; new border review required")
    _,refs=read_india(india_manifest,india_assets)
    return refs


def verify_bundle(directory,india_manifest,india_assets,*,require_revision=False):
    spec=load_spec()
    romanizations=load_romanizations()
    refs=validate_reference(india_manifest,india_assets)
    required=set(release_files(spec))|{"SHA256SUMS"}
    if not directory.is_dir() or {p.name for p in directory.iterdir()}!=required or any(not p.is_file() or p.is_symlink() for p in directory.iterdir()):
        raise ValueError("release directory must contain exactly the reviewed release files and SHA256SUMS")
    if (directory/"SHA256SUMS").read_text(encoding="utf-8")!=checksums(directory,spec):
        raise ValueError("local release checksum inventory differs")
    manifest=read_json(directory/"manifest-BD.json")
    provenance=read_json(directory/"provenance-BD.json")
    expected_provenance={"countryCode":"BD","sourceSha256":SOURCE_SHA,
        "indiaManifestSha256":INDIA_MANIFEST_SHA,"indiaReferences":refs,
        "boundaryPolicy":POLICY,"namePolicy":NAME_POLICY,"releasePolicy":RELEASE_POLICY,
        "nameDecisionsSha256":DECISIONS_SHA,"boundaryIdentitiesSha256":IDENTITIES_SHA,
        "coordinateTestsSha256":COORDINATES_SHA,"releaseSpecSha256":SPEC_SHA,
        "romanizationSha256":ROMANIZATION_SHA,"romanizationPolicy":ROMANIZATION_POLICY,
        "romanizedNameCount":289,
        "reviewLogicalPackSha256":{k:v["logicalSha256"] for k,v in spec["packs"].items()},
        "logicalPackSha256":{k:v["productionLogicalSha256"] for k,v in spec["packs"].items()}}
    config=load_country(ROOT/"config/countries/bangladesh.json",allow_draft=True)
    expected_provenance["sourceUrl"]=config["source"]["url"]
    revision=provenance.get("buildRevision")
    if (revision is not None and (not isinstance(revision,str) or not re.fullmatch(r"[0-9a-f]{40}",revision))) or (require_revision and revision is None):
        raise ValueError("production release provenance must identify a Git commit")
    if any(provenance.get(k)!=v for k,v in expected_provenance.items()):
        raise ValueError("release provenance differs from pinned review")
    generated=manifest.get("generatedAt")
    if not isinstance(generated,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",generated) or provenance.get("generatedAt")!=generated:
        raise ValueError("invalid release generation timestamp")
    with tempfile.TemporaryDirectory() as tmp:
        raw=Path(tmp)
        entries=[]
        for code,pack in spec["packs"].items():
            gz=directory/f"{code}.db.gz"
            path=raw/f"{code}.db"
            with gzip.open(gz,"rb") as src,path.open("wb") as dst:
                shutil.copyfileobj(src,dst)
            validate_db(path,code,pack,review=False)
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
                verify_display_names(db,code,romanizations[code],review=False)
            entries.append(entry(code,pack,path,gz))
            print(f"PASS packaged {code}: exact reviewed production content, schema-v3, RTree, "
                  f"{len(romanizations[code])} Romanized names with original Bengali",flush=True)
        expected_manifest={"schemaVersion":1,"countryCode":"BD","countryName":"Bangladesh","packType":"division",
                           "generatedAt":generated,"packs":entries}
        if manifest!=expected_manifest:
            raise ValueError("manifest does not match independently verified archives")
        verify_production_lookups(raw,india_assets)
    print("PASS: eight production-format archives, exact manifest/provenance, all checksums and 289 Romanized labels with original Bengali, 26 reference lookups; no publication",flush=True)


def prepare(candidate,india_manifest,india_assets,out,*,require_revision=False):
    config=load_country(ROOT/"config/countries/bangladesh.json",allow_draft=True)
    if config.get("status")!="draft" or config.get("packs") or config.get("requiredPackIds") or config.get("countryCode")!="BD" or config.get("sourceSha256")!=SOURCE_SHA:
        raise ValueError("generic Bangladesh configuration must remain safely disabled")
    if out.exists():
        raise ValueError("release output exists; use a new directory")
    spec=load_spec()
    romanizations=load_romanizations()
    refs=validate_reference(india_manifest,india_assets)
    # Independent geometry/name/point test on the actual WSL review candidate.
    check_candidate(candidate,india_manifest,india_assets,COORDINATES,IDS,DECISIONS)
    for code,pack in spec["packs"].items():
        validate_db(candidate/f"{code}.db",code,pack,review=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        raise ValueError("release output exists; use a new directory")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        tmp=Path(tmp)
        stage=tmp/"release";stage.mkdir()
        raw=tmp/"raw";raw.mkdir()
        entries=[]
        for code,pack in spec["packs"].items():
            source=candidate/f"{code}.db"
            target=raw/f"{code}.db"
            promote_db(source,target,code,pack,romanizations[code])
            gz=stage/f"{code}.db.gz"
            gzip_deterministic(target,gz)
            entries.append(entry(code,pack,target,gz))
        generated=dt.datetime.now(dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        manifest={"schemaVersion":1,"countryCode":"BD","countryName":"Bangladesh","packType":"division",
                  "generatedAt":generated,"packs":entries}
        revision=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True,check=False)
        provenance={"countryCode":"BD","sourceUrl":config["source"]["url"],"sourceSha256":SOURCE_SHA,
                    "generatedAt":generated,"buildRevision":revision.stdout.strip() if revision.returncode==0 else None,
                    "indiaManifestSha256":INDIA_MANIFEST_SHA,"indiaReferences":refs,
                    "boundaryPolicy":POLICY,"namePolicy":NAME_POLICY,"releasePolicy":RELEASE_POLICY,
                    "nameDecisionsSha256":DECISIONS_SHA,"boundaryIdentitiesSha256":IDENTITIES_SHA,
                    "coordinateTestsSha256":COORDINATES_SHA,"releaseSpecSha256":SPEC_SHA,
                    "romanizationSha256":ROMANIZATION_SHA,"romanizationPolicy":ROMANIZATION_POLICY,
                    "romanizedNameCount":289,
                    "reviewLogicalPackSha256":{k:v["logicalSha256"] for k,v in spec["packs"].items()},
                    "logicalPackSha256":{k:v["productionLogicalSha256"] for k,v in spec["packs"].items()}}
        for name,data in (("manifest-BD.json",manifest),("provenance-BD.json",provenance)):
            (stage/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        (stage/"SHA256SUMS").write_text(checksums(stage,spec),encoding="utf-8")
        verify_bundle(stage,india_manifest,india_assets,require_revision=require_revision)
        stage.rename(out)
    print(f"Local release bundle: {out}; production catalog and GitHub releases unchanged",flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--india-manifest",type=Path,required=True)
    p.add_argument("--india-assets",type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--candidate",type=Path)
    mode.add_argument("--verify-release",type=Path)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.verify_release:
        if a.output:
            p.error("--output is only for candidate promotion")
        verify_bundle(a.verify_release.resolve(),a.india_manifest,a.india_assets,require_revision=True)
    else:
        if not a.output:
            p.error("--candidate requires --output")
        config=load_country(ROOT/"config/countries/bangladesh.json",allow_draft=True)
        root,_,_,release=paths(config)
        candidate=a.candidate.expanduser().resolve();output=a.output.expanduser().resolve()
        if not candidate.is_relative_to(root/"inspection") or not output.is_relative_to(release) or output==release:
            p.error("use the dedicated Bangladesh inspection candidate and a new subdirectory under release-test")
        prepare(candidate,a.india_manifest,a.india_assets,output,require_revision=True)

if __name__=="__main__":
    main()

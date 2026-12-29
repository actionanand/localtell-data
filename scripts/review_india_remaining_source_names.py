#!/usr/bin/env python3
"""Review 14 unresolved labels and 22 historical Bhim rows without modifying packs."""
import argparse
from collections import Counter
from contextlib import closing
from difflib import SequenceMatcher
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unicodedata

from apply_india_name_corrections import read_db, integrity, require
from stage_uttarakhand_final_names import rows
from stage_india_targeted_formatting import read, write, verify_archive
from extract_tawang_lgd_snapshot import COLUMNS, PARQUET_SHA
from test_locality_lookup import distance_meters
from state_tools import sha256

MANIFEST = "bffb59745051995d17fe9f2a3860622da13a997a2331da4603fd65629d47d9aa"
QA = "dba5a7b63f20f5e08a80a810e99adbc55ccdbbbc152b76fb97f69e507bff48a7"
NAMES = "3cf4a00e9747d89d57ff3aef12a6d8ea9ca75752d13704ca48fe0e07a855bbfb"
EVIDENCE = "5fc04008bc74df3d5d0e3e7abba80e40753329a8e19408660d784bfb1a690e91"
REFERENCE = "7a126ac5aed6c6fe8e95030a0f65d23c97f9642c0b5a22e8aa7753cb3f8ab89f"
DISPOSITIONS = "3159457cdd39a0e5bbba5a714f3c32e8df2e855da5b203673619cb6cbb13fc47"
METADATA = "50e7a59cde7aa1eff46c85d05342bd55969f8889dadddfa0dd1652a86bd530aa"
API = "https://api.openstreetmap.org/api/0.6"
AP_SUFFIX = {6942,35793,35883,35984}
LOCAL_CORROBORATION = {
    1199: ["https://www.celsgd.kerala.gov.in/celsgd/pdf/go20200318_25886.pdf#page=22",
           "https://prd.kerala.gov.in/en/node/342255"],
    1201: ["https://akshaya.kerala.gov.in/centers/2456/akshaya-centre-chelannur82-kozhikode?page=2"],
}
CENSUS = "https://censusindia.gov.in/nada/index.php/catalog/1044/download/3190/DH_2011_0825_PART_A_DCHB_RAJSAMAND.pdf"
MAPPLS_DOC = "https://developer.mappls.com/mappls-apps/mappls-app/"
RJ_IDS = {13547,13550,13552,13554,15427,15429,15432,15434,15466,15467,15470,
          15474,15475,15487,15488,33561,33562,33573,33674,33675,33677,33686}


def identity(q):
    return q["packId"],q["record"]["id"]


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKC",str(s or "")).casefold()
                   if c.isalnum() or unicodedata.category(c).startswith("M"))


def history_evidence(raw,source,record):
    v=json.loads(raw)["elements"]
    require(v and all((e["type"],e["id"])==(source["type"],source["id"]) for e in v),
            "Unexpected OSM source identity")
    require(all(isinstance(e.get("version"),int) for e in v),"Missing OSM version")
    v=sorted(v,key=lambda e:e["version"])
    require(len({e["version"] for e in v})==len(v),"Duplicate OSM history version")
    versions=[]
    for e in v:
        tags=e.get("tags",{})
        at_point=(e["type"]=="node" and e.get("lat")==record["latitude"]
                  and e.get("lon")==record["longitude"])
        versions.append({"version":e["version"],"timestamp":e.get("timestamp"),
                         "visible":e.get("visible",True),"changeset":e.get("changeset"),
                         "latitude":e.get("lat"),"longitude":e.get("lon"),
                         "sameStoredPoint":at_point,
                         "tags":{k:t for k,t in tags.items() if k in
                                 {"name","alt_name","old_name","loc_name","official_name","place","type","ref","population","survey:date","source","source:name"}
                                 or k.startswith("name:")},
                         "memberCount":len(e.get("members",[]))})
    old=source["tags"]["name"]
    had_source=any(x["visible"] and x["tags"].get("name")==old and
                   (source["type"]=="relation" or x["sameStoredPoint"]) for x in versions)
    return {"sourceNameSeenInHistory":had_source,"versions":versions,
            "latestVersion":versions[-1]["version"],
            "samePointHistoricalNames":sorted({e["tags"]["name"] for e in versions
                 if e["visible"] and e["sameStoredPoint"] and e["tags"].get("name")})}


def fetch_history(source,record):
    url=f"{API}/{source['type']}/{source['id']}/history.json"
    try:
        response=subprocess.run(["curl","-fsSL","--retry","2","--retry-delay","2",
            "--connect-timeout","15","--max-time","45","--max-filesize","20000000",
            "-H","Accept: application/json","-A",
            "LocalTell geographic QA (https://github.com/actionanand/localtell-data)",url],
            capture_output=True,check=True,timeout=160)
        raw=response.stdout
        return {"url":url,"sha256":hashlib.sha256(raw).hexdigest(),
                **history_evidence(raw,source,record)}
    except (subprocess.SubprocessError,ValueError,KeyError,OSError) as e:
        return {"url":url,"error":str(e)}


def rajasthan_roster(path):
    import duckdb
    # Both current parent and historic Census code range are review hints,
    # not authority to infer village identity from a similar spelling.
    with duckdb.connect(":memory:") as conn:
        result=conn.execute("SELECT "+", ".join(COLUMNS)+" FROM read_parquet(?) "
            "WHERE lower(trim(state_name))='rajasthan' AND "
            "(try_cast(census_2011_code AS INTEGER) BETWEEN 96394 AND 96429 "
            "OR (lower(trim(district_name))='beawar' AND lower(trim(subdistrict_name))='beawar')) "
            "ORDER BY village_code",[str(path)]).fetchall()
    return [dict(zip(COLUMNS,[None if x is None else str(x) for x in r])) for r in result]


def variants(record,roster):
    a=norm(record["name"])
    ranked=[]
    for v in roster:
        b=norm(v["village_name"])
        if not b:continue
        score=SequenceMatcher(None,a,b,autojunk=False).ratio()
        ranked.append((score,v))
    ranked.sort(key=lambda q:(-q[0],q[1]["village_code"] or ""))
    return [{"similarity":round(s,4),"exactNormalizedName":s==1.0,"record":v}
            for s,v in ranked[:8]]


def categorize(evidence,disps):
    out=[]
    for q in evidence["rows"]:
        d=disps[identity(q)]
        out.append({"packId":q["packId"],"record":q["record"],"flags":q["flags"],
                    "priorDispositions":d["dispositions"],
                    "finalNameDisposition":d.get("finalNameDisposition"),
                    "priorMembershipChanges":d.get("followupChanges",{}),
                    "note":"Screening flag retained for transparency; not automatic error or removal authorization."})
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("candidate-dir","scan-dir","evidence","reference-review","lgd-parquet","lgd-metadata","output"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--skip-osm",action="store_true",help="Offline evidence review; source histories not verified")
    a=p.parse_args(); c=a.candidate_dir
    paths=[c/"manifest.json",c/"publication-review.json",c/"remaining-name-review.json",
           a.evidence,a.reference_review,c/"targeted-dispositions.json",a.lgd_parquet,a.lgd_metadata]
    require(not a.output.exists(),"Choose a fresh report path")
    require(tuple(map(sha256,paths))==(MANIFEST,QA,NAMES,EVIDENCE,REFERENCE,DISPOSITIONS,PARQUET_SHA,METADATA),
            "Wrong pinned source inputs")
    require(sha256(a.scan_dir/"manifest.json")==MANIFEST,"Wrong scan manifest")
    manifest,qa,unresolved,evidence,reference,ds=map(read,paths[:6])
    ref={identity(q):q for q in reference["records"]}
    disps={identity(q):q for q in ds}
    require(len(ref)==len(disps)==755 and ref.keys()==disps.keys(),"Wrong reference identities")
    require(len(unresolved)==14 and len(evidence["rows"])==579 and
            not evidence["coverageOutsideState"],"Wrong residual inventory")
    entries={e["id"]:e for e in manifest["packs"]}
    current={}
    # Only the four packs with the next actionable source questions.
    with tempfile.TemporaryDirectory(prefix="localtell-remaining-") as td:
        for k in ("AP","GJ","KL","RJ"):
            src=a.scan_dir/f"{k}.db.gz";verify_archive(src,entries[k])
            db=Path(td)/f"{k}.db"
            with gzip.open(src,"rb") as inp,db.open("wb") as dst:shutil.copyfileobj(inp,dst)
            require(db.stat().st_size==entries[k]["uncompressedBytes"],"Wrong raw database size")
            with closing(read_db(db)) as conn:
                integrity(conn);current[k]=rows(conn)
        for q in evidence["rows"]:
            k,i=identity(q)
            if k in current:require(current[k][i]==q["record"],"Current scan record differs")
    ledger=categorize(evidence,disps)
    names=[]
    for q in unresolved:
        k,i=identity(q);old=q["record"];r=current[k][i]
        expected=dict(old)
        if k=="AP" and i in AP_SUFFIX:expected["name"]=" ".join(old["name"].split())
        require(r==expected,"Unresolved source record changed")
        source=ref[k,i]["osm"]["exactNameMatches"]
        require(len(source)==1,"Ambiguous source identity")
        source=source[0]
        require(source["tags"]["name"]==old["name"] and
                (source["type"]=="relation" or source["distanceMetres"]==0),"Wrong source match")
        h={"skipped":True} if a.skip_osm else fetch_history(source,r)
        x={"packId":k,"record":r,"reviewedSource":source,"history":h,
           "disposition":"retain_pending_identity_confirmation"}
        if k=="KL" and i in LOCAL_CORROBORATION:
            x.update(disposition="retain_corroborated_local_numeric_name",
                     independentSources=LOCAL_CORROBORATION[i])
        if k=="KL" and i==1051:
            x["regionalReferenceOnly"]="https://mvd.kerala.gov.in/sites/default/files/News_attachments/Agenda%20of%20RTA%20Wayanad%20dtd12_07_2023.pdf#page=13"
        if k=="AP" and i in AP_SUFFIX:
            label,suffix=r["name"].rsplit(" ",1)
            x.update(proposedLabelForReview=label,opaqueSuffix=suffix,
                     addressCodeFormatReference=MAPPLS_DOC,
                     note="Six-character format alone does not establish this code or authorize suffix removal.")
        names.append(x)
        print(f"{k}/{i} {r['name']}: {x['disposition']}; history "+
              ("skipped" if a.skip_osm else "error" if "error" in h else "retrieved"),flush=True)
    roster=rajasthan_roster(a.lgd_parquet)
    require(roster,"Empty Beawar/historical Census roster")
    rj=[q for q in evidence["rows"] if q["packId"]=="RJ" and
         (q["record"]["district"],q["record"]["sub_district"])==("Beawar","Bhim Tehsil")]
    require({q["record"]["id"] for q in rj}==RJ_IDS,"Wrong historical Bhim inventory")
    peers=[r for r in current["RJ"].values() if r["district"]=="Beawar" and
           r["sub_district"]=="Beawar Tehsil" and r["latitude"] is not None and r["longitude"] is not None
           and r["place_type"] in ("hamlet","village","locality","town","city","suburb","neighbourhood")]
    review=[]
    for q in rj:
        r=q["record"]
        near=sorted((distance_meters(r["latitude"],r["longitude"],s["latitude"],s["longitude"]),s["id"],s)
                    for s in peers)[:5]
        review.append({"record":r,"variantCandidates":variants(r,roster),
                       "nearbyCurrentBeawarRecords":[{"distanceMetres":round(d,1),"record":s} for d,_,s in near],
                       "disposition":"variant_or_hamlet_identity_requires_corroboration"})
    report={"sourceManifestSha256":MANIFEST,"priorPublicationReviewSha256":QA,
            "evidenceSha256":EVIDENCE,"referenceReviewSha256":REFERENCE,
            "priorDispositionsSha256":DISPOSITIONS,"lgdParquetSha256":PARQUET_SHA,
            "historicCensusReference":CENSUS,
            "nameReview":names,"rajasthanReview":review,"rajasthanRoster":roster,
            "residualFlagLedger":ledger,"coincidentGroups":evidence["coincidentGroups"],
            "summary":{"flaggedRows":len(ledger),"uncertainNameRows":len(names),
                       "corroboratedNumericNames":sum(n["disposition"]=="retain_corroborated_local_numeric_name" for n in names),
                       "historicBhimRows":len(review),"historicalRosterRows":len(roster),
                       "sourceHistoryErrors":sum("error" in n["history"] for n in names),
                       "sourceHistoriesSkipped":a.skip_osm,
                       "priorDispositionCounts":dict(Counter(f"{k}:{v}" for q in ledger for k,v in q["priorDispositions"].items()))},
            "databaseModified":False,"authorizedRemovals":0,"releasePublished":False,"reviewOnly":True,
            "note":"No fuzzy name matches, historic source names, or nearby localities are automatic correction authority. No pack edits."}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write("\n")
    print(json.dumps(report["summary"],indent=2));print(f"Read-only report: {a.output}")


if __name__=="__main__":main()

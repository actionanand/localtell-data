#!/usr/bin/env python3
"""Stage four source-backed AP name corrections; preserve uncertain identities."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import tempfile

from apply_india_name_corrections import read_db, integrity, require
from stage_uttarakhand_final_names import rows
from stage_india_targeted_formatting import PREDECESSOR, read, write, verify_archive
from stage_india_targeted_membership_representatives import stage_one
from review_india_remaining_source_names import MANIFEST, QA, DISPOSITIONS, NAMES, identity
from state_tools import sha256

REPORT = "1f4a32f01594c3ec1d369451aa01f11e3a44952226e39a038d834e741a7ca6ce"
YERRAPPA = "https://www.onefivenine.com/india/villages/Cuddapah/T.Sundupalle/Yerrappagaripalle"
CHERUKUMALLU = [
    "https://www.onefivenine.com/india/villages/Alluri-Sitharama-Raju/Gudem-Kotha-Veedhi/Cherukumallu",
    "https://educonnectin.com/schools/andhra-pradesh/alluri-sitharama-raju/darakonda/govt-ps-tw-cherukumallu",
    "https://www.schoolsworld.in/schools/showschoolsinarea.php?block_name=G.K.VEEDHI&district_code=2813",
]
HISTORICAL = {
    6942: ("Katti Vandlapalle ef8g8j","Kattravadlapalle",5426230688,2),
    21734: ("32","Koderuvarlpalem",5630888317,1),
}
CORROBORATED = {
    35883: ("Yerrappa Garipalle 8tkh00","Yerrappa Garipalle",13556290269,[YERRAPPA]),
    35984: ("Cherukumallu 8ke1a3","Cherukumallu",13577068545,CHERUKUMALLU),
}
RETAIN_KL={1051,1195,1196,1198,1199,1200,1201,1202}


def plan(report, actual):
    ns={identity(n):n for n in report["nameReview"]}
    require(len(ns)==14 and report["summary"]["sourceHistoryErrors"]==0 and
            not report["summary"]["sourceHistoriesSkipped"] and
            report["summary"]["historicBhimRows"]==22 and
            report["databaseModified"] is False and report["authorizedRemovals"]==0,
            "Wrong source review")
    group={};decisions=[]
    for k,i in sorted(ns):
        n=ns[k,i];r=n["record"];s=n["reviewedSource"];h=n["history"]
        require(h["sourceNameSeenInHistory"],"Exact named source missing")
        if k=="AP":
            require(actual[i]==r and r["place_type"]=="hamlet" and r["state_code"]=="IN-AP" and
                    s["type"]=="node" and s["distanceMetres"]==0,
                    "AP identity differs")
        change=None
        if k=="AP" and i in HISTORICAL:
            old,new,node,version=HISTORICAL[i]
            require(r["name"]==old and s["id"]==node,"Wrong restoration identity")
            v=[v for v in h["versions"] if v["version"]==version]
            require(len(v)==1 and v[0]["visible"] and v[0]["sameStoredPoint"] and
                    v[0]["latitude"]==r["latitude"] and v[0]["longitude"]==r["longitude"] and
                    v[0]["tags"]["name"]==new and v[0]["tags"]["place"]=="hamlet",
                    "Historical name/point/role differs")
            require(h["versions"][-1]["sameStoredPoint"] and
                    " ".join(h["versions"][-1]["tags"]["name"].split())==old,
                    "Latest source label differs")
            status="restored_exact_historical_osm_display_name_not_official_spelling"
            why=["Earlier named version on exact same node and coordinate. Restore historical source spelling for display, not a claim of current official naming.",h["url"],f"OSM version {version}"]
            change={"name":new}
        elif k=="AP" and i in CORROBORATED:
            old,new,node,urls=CORROBORATED[i]
            require(r["name"]==old and s["id"]==node and n["proposedLabelForReview"]==new and
                    h["versions"][-1]["sameStoredPoint"] and
                    " ".join(h["versions"][-1]["tags"]["name"].split())==old,
                    "Source label differs")
            status="corroborated_native_display_name_suffix_removed"
            why=["Exact source node; native name component corroborated in same-mandal village or school directories. The opaque suffix is not independently verified as a place-name component. No claim that it is a confirmed Mappls code.",h["url"],*urls]
            change={"name":new}
        elif k=="KL" and i in RETAIN_KL:
            require(s["type"]=="node" and s["distanceMetres"]==0 and
                    h["versions"][0]["timestamp"].startswith("2014-") and
                    h["versions"][0]["sameStoredPoint"] and
                    h["versions"][0]["tags"]["name"]==r["name"],
                    "Historical numeric locality differs")
            if i in (1199,1201):
                require(n["disposition"]=="retain_corroborated_local_numeric_name" and n["independentSources"],"Missing government evidence")
                status="retain_independently_corroborated_numbered_locality"
                why=["Historic exact source and independent Kerala government naming evidence.",h["url"],*n["independentSources"]]
            else:
                status="retain_longstanding_numbered_locality_independent_identity_not_verified"
                why=["Exact dated 2014 OSM locality, unchanged name. Numbered locality naming is corroborated in the region, but independent confirmation of this exact location remains incomplete.",h["url"]]
                if n.get("regionalReferenceOnly"):why.append(n["regionalReferenceOnly"])
        elif (k,i)==("AP",35793):
            status="retain_unverified_opaque_suffix"
            why=["Only one source version; no independent native-name corroboration. A six-character suffix alone cannot authorize a rename.",h["url"]]
        elif (k,i)==("GJ",3748):
            status="retain_unverified_numeric_polygon_identity"
            why=["Numeric relation has no earlier native name; no verified identity of the stored town polygon. A nearby named point does not prove polygon identity.",h["url"]]
        else:
            raise ValueError("Unexpected residual name scope")
        if change:
            group[i]=(r,change,why)
        decisions.append({"packId":k,"record":r,"status":status,"changes":change or {},"reasons":why})
    require(set(group)==set(HISTORICAL)|set(CORROBORATED) and len(decisions)==14,"Wrong staged scope")
    return group,decisions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","prior-candidate-dir","source-review","output-dir"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args();prior=a.prior_candidate_dir
    mp=prior/"manifest.json";bp=a.release_dir/"manifest.json";pq=prior/"publication-review.json"
    dp=prior/"targeted-dispositions.json";np=prior/"remaining-name-review.json"
    require(not a.output_dir.exists(),"Choose fresh output directory")
    require(tuple(map(sha256,(mp,bp,pq,dp,np,a.source_review)))==
            (MANIFEST,PREDECESSOR,QA,DISPOSITIONS,NAMES,REPORT),"Wrong pinned input")
    manifest=read(mp);base={e["id"]:e for e in read(bp)["packs"]};old={e["id"]:e for e in manifest["packs"]}
    prev=read(pq);already={k for k in old if old[k]!=base[k]}
    require(len(old)==len(base)==36 and old.keys()==base.keys() and
            len(already)==28 and already==set(prev["changedPackIds"]) and "AP" in already,
            "Wrong cumulative bundle")
    report=read(a.source_review);disps=read(dp);review=read(np)
    require(report["sourceManifestSha256"]==MANIFEST and report["priorDispositionsSha256"]==DISPOSITIONS,
            "Wrong report baseline")
    require({identity(q) for q in report["nameReview"]}=={identity(q) for q in review},"Wrong residual identities")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".remaining-names-") as tmp:
        root=Path(tmp);dest=root/"candidate";dest.mkdir()
        for k,e in old.items():
            verify_archive((prior if k in already else a.release_dir)/f"{k}.db.gz",e)
        source=prior/"AP.db.gz";db=root/"ap-name-review.db"
        with gzip.open(source,"rb") as inp,db.open("wb") as out:shutil.copyfileobj(inp,out)
        require(db.stat().st_size==old["AP"]["uncompressedBytes"],"Wrong DB size")
        with closing(read_db(db)) as c:
            integrity(c);group,decisions=plan(report,rows(c))
        db.unlink()
        entry,packqa=stage_one("AP",source,old["AP"],base["AP"],group,root,dest)
        updates={k:old[k] for k in already};updates["AP"]=entry
        for k in sorted(already-{"AP"}):
            shutil.copyfile(prior/f"{k}.db.gz",dest/f"{k}.db.gz")
        manifest["packs"]=[updates.get(e["id"],e) for e in manifest["packs"]]
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        by={identity(d):d for d in decisions}
        for d in disps:
            z=by.get(identity(d))
            if z:
                d["remainingNameDisposition"]=z["status"];d["remainingNameChanges"]=z["changes"]
                d["remainingNameReasons"]=z["reasons"]
        write(dest/"targeted-dispositions.json",disps)
        write(dest/"remaining-source-name-decisions.json",decisions)
        unresolved=[d for d in decisions if not d["changes"] and d["status"]!="retain_independently_corroborated_numbered_locality"]
        write(dest/"remaining-name-review.json",unresolved)
        result={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":MANIFEST,
                "priorQASha256":QA,"sourceReviewSha256":REPORT,
                "candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(updates),"unchangedPackCount":36-len(updates),
                "followupChangedPackIds":["AP"],"followupChangedRecords":len(group),
                "historicalSourceNameRestorations":len(HISTORICAL),"corroboratedSuffixCleanups":len(CORROBORATED),
                "numberedKeralaNamesRetained":len(RETAIN_KL),"unverifiedNameRecordsRetained":len(unresolved),
                "historicBhimRowsRetained":22,"removedRecords":0,
                "settlementCoordinatesUnchanged":True,"allGeometryAndRTreeUnchanged":True,
                "nameDecisionsSha256":sha256(dest/"remaining-source-name-decisions.json"),
                "dispositionsSha256":sha256(dest/"targeted-dispositions.json"),
                "remainingNameReportSha256":sha256(dest/"remaining-name-review.json"),
                "referenceSources":[YERRAPPA,*CHERUKUMALLU,"https://api.openstreetmap.org/api/0.6"],
                "packQA":{"AP":packqa},"entries":updates,"reviewOnly":True,
                "releasePublished":False,"releaseReady":False,
                "note":"Four name-only corrections. Historical names are not official spelling determinations. Unverified names, Rajasthan membership, and geometry overlaps retained; no new removal or boundary authorization."}
        write(dest/"publication-review.json",result);dest.rename(a.output_dir)
    print("PASS AP: 4 name-only corrections; all geometry, coordinates, and other rows unchanged")
    print(json.dumps({k:v for k,v in result.items() if k not in ("packQA","entries")},indent=2,ensure_ascii=False))


if __name__=="__main__":main()

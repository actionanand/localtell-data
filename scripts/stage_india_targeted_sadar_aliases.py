#!/usr/bin/env python3
"""Normalize the two corroborated UP tehsil display aliases, preserving real city names."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import tempfile

from apply_india_name_corrections import read_db, integrity, require
from stage_uttarakhand_final_names import rows
from stage_india_targeted_formatting import PREDECESSOR, read, write, verify_archive
from stage_india_targeted_semantic import REFERENCE_QA
from stage_india_targeted_membership_representatives import current, stage_one
from state_tools import sha256

MEMBERSHIP = "36fb2f1e218a7c345a1b9818d956a3e432197ef39ec754c4fabdfe463dc2f618"
MEMBERSHIP_QA = "9d2be08477beb9f9291619f65b4494058c87fe3c71abe60fef963602bb0a8f0e"
MEMBERSHIP_DISPOSITIONS = "bc46d0c0943fef865a08e3f3fd6e3972690b6ab27ebf8ddd0ae2968af7149878"
MEMBERSHIP_CHANGES = "095bd9fe17d07a8df9401297610019463d60ec94634cf0784b86b0a961369f89"
PRAYAGRAJ = "https://prayagraj.nic.in/allahabad-sadar/"
PRAYAGRAJ_TEHSILS = "https://prayagraj.nic.in/tehsil/"
AYODHYA = "https://ayodhya.nic.in/tehsil/"
AYODHYA_HIST = "https://www.mha.gov.in/sites/default/files/2022-09/Ayodhya_Act1993_1%5B1%5D.pdf#page=5"
AYODHYA_AMSIN = "https://elegalix.allahabadhighcourt.in/elegalix/WebDownloadOriginalHCJudgmentDocument.do?translatedJudgmentID=20276"
KAKKUR = "https://kakkurpanchayat.lsgkerala.gov.in/en/node/30"
SOURCES = [PRAYAGRAJ,PRAYAGRAJ_TEHSILS,AYODHYA,AYODHYA_HIST,AYODHYA_AMSIN,KAKKUR,
           "https://lgdirectory.gov.in/downloadDirectory.do",
           "https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data"]
ALIASES = {
    "Allahabad": ("Prayagraj",5578,"890",{
        35,763,764,765,766,767,768,769,770,771,772,773,774,775,788,789,790,791,
        793,794,954,1670,2758,2759,2760,2761,2762,2764,2906,2907,4742,4743,4746,4747,5578},
        [PRAYAGRAJ,PRAYAGRAJ_TEHSILS]),
    "Faizabad": ("Ayodhya",5540,"905",{
        185,187,452,1581,1582,1593,1598,1599,2537,2850,2911,2912,2913,2914,2915,
        2916,2917,2918,2919,2920,2921,2922,2923,2924,2925,4571,5200,5540},
        [AYODHYA,AYODHYA_HIST,AYODHYA_AMSIN]),
}
DISPLAY = "Sadar"

def current_row(q,d):
    return dict(current(q,d),**d.get("followupChanges",{}))

def planned_changes(r,owner):
    changes={"sub_district":DISPLAY}
    if r["id"]==owner:
        require(r["place_type"]=="administrative_boundary" and r["admin_level"]=="6" and
                r["name"]==r["sub_district"],"Not the reviewed administrative owner")
        changes["name"]=DISPLAY
    return changes

def plan(db_rows,ref,disps):
    by={(q["packId"],q["record"]["id"]):q for q in ref["records"]}
    ds={(d["packId"],d["record"]["id"]):d for d in disps}
    require(len(by)==len(ds)==755 and by.keys()==ds.keys(),"Wrong evidence set")
    group={}
    for old,(district,owner,code,ids,sources) in ALIASES.items():
        matching={i for i,r in db_rows.items() if r["sub_district"]==old and r["district"]==district}
        require(matching==ids,f"{district}: exact scoped alias inventory changed; review first")
        for i in sorted(ids):
            q=by["UP",i];d=ds["UP",i];r=current_row(q,d)
            require(r==db_rows[i] and r["state_code"]=="IN-UP" and r["sub_district"]==old and r["district"]==district and
                    q["insideActualStateGate"] and d["dispositions"]["name"]==
                    "retain_source_alias_pending_official_identity_review","Reviewed alias identity differs")
            require(any(z["id"]==owner and z["name"]==old and z["admin_level"]=="6" for z in q["actualContainingAdminRecords"]),
                    "Missing reviewed stored owner")
            refs=q["referenceSubdistricts"]
            require(len(refs)==1 and refs[0]["district"]==district and refs[0]["subdistrictCode"]==code and refs[0]["subdistrict"]==old,
                    "Historical LGD identity differs")
            require(any(z[1]==district and z[2]==code and z[3]==old for z in q["lgdDistrictSubdistrictInventory"]),
                    "Missing roster alias")
            if i==owner:require(q["ownRepresentativeInside"] and q["ownedGeometryIds"],"Owner ring not corroborated")
            group[i]=(r,planned_changes(r,owner),[f"Official {district} district administration uses Sadar for this tehsil. LGD {code} retains the historical alias {old}. Display only, not official gazette rename or membership/geometry change.",*sources])
    require(len(group)==63 and group[185][0]["name"]=="Faizabad" and "name" not in group[185][1],"Scope or city preservation differs")
    return group

def retained_decisions(ref,disps):
    by={(q["packId"],q["record"]["id"]):q for q in ref["records"]}
    ds={(q["packId"],q["record"]["id"]):q for q in disps}
    q=by["MH",14260]
    matches=[m for e in q["lgdNameEvidence"] for m in e["matches"] if
             m["village_code"]=="535050" and m["village_name"]=="Ahmednagar" and m["district_name"]=="Nagpur" and m["subdistrict_name"]=="Katol"]
    require(len(matches)==1 and q["record"]["name"]=="Ahmednagar","Wrong distinct village identity")
    ds["MH",14260]["finalNameDisposition"]="retain_verified_distinct_village_name"
    ds["MH",14260]["finalNameEvidence"]=["LGD 535050: Ahmednagar village, Katol, Nagpur. Not the renamed Ahilyanagar city/district."]
    q=by["KL",1197]
    require(q["record"]["name"]=="11/4" and q["record"]["district"]=="Kozhikode" and
            any(z["id"]==2854008109 and z["distanceMetres"]==0 for z in q["osm"]["exactNameMatches"]),"Wrong local numeric label identity")
    ds["KL",1197]["finalNameDisposition"]="retain_corroborated_local_numeric_name"
    ds["KL",1197]["finalNameEvidence"]=["Kakkur Panchayat tourism page explicitly names Kakkur 11/4; exact historic survey OSM node. Numeric name is not automatically invalid.",KAKKUR]
    for d in disps:
        if d["packId"]=="UP" and d["record"]["id"]==185:
            d["retainedSettlementNameReason"]="Faizabad city record is distinct from the tehsil label; no city rename or merger authorized."
    return disps

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for a in ("release-dir","prior-candidate-dir","reference-review","output-dir"):
        ap.add_argument("--"+a,type=Path,required=True)
    a=ap.parse_args();prior=a.prior_candidate_dir
    mp=prior/"manifest.json";bp=a.release_dir/"manifest.json";pq=prior/"publication-review.json"
    dp=prior/"targeted-dispositions.json";cp=prior/"membership-representative-changes.json"
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    require(tuple(map(sha256,(mp,bp,pq,dp,cp,a.reference_review)))==
            (MEMBERSHIP,PREDECESSOR,MEMBERSHIP_QA,MEMBERSHIP_DISPOSITIONS,MEMBERSHIP_CHANGES,REFERENCE_QA),"Wrong pinned inputs")
    ref=read(a.reference_review);disps=read(dp);manifest=read(mp)
    base={e["id"]:e for e in read(bp)["packs"]};old={e["id"]:e for e in manifest["packs"]}
    require(len(base)==len(old)==36 and base.keys()==old.keys(),"Wrong pack catalog")
    already={k for k in old if old[k]!=base[k]};prev=read(pq)
    require(len(already)==28 and already==set(prev["changedPackIds"]) and "UP" in already,"Wrong prior bundle")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".sadar-") as tmp:
        root=Path(tmp);dest=root/"candidate";dest.mkdir()
        # Verify exact candidate AND unchanged live baseline archives; do not modify any source.
        for k,e in old.items():verify_archive((prior if k in already else a.release_dir)/f"{k}.db.gz",e)
        up=prior/"UP.db.gz";db=root/"up-review.db"
        with gzip.open(up,"rb") as inp,db.open("wb") as out:shutil.copyfileobj(inp,out)
        require(db.stat().st_size==old["UP"]["uncompressedBytes"],"Wrong database size")
        with closing(read_db(db)) as c:
            integrity(c);group=plan(rows(c),ref,disps)
        print("Verified 63 exact historical alias records and both owner rings",flush=True)
        entry,qa=stage_one("UP",up,old["UP"],base["UP"],group,root,dest)
        updates={k:old[k] for k in already};updates["UP"]=entry
        for k in sorted(already-{"UP"}):shutil.copyfile(prior/f"{k}.db.gz",dest/f"{k}.db.gz")
        manifest["packs"]=[updates.get(e["id"],e) for e in manifest["packs"]]
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        changes=[{"packId":"UP","original":r,"changes":c,"reasons":why} for i,(r,c,why) in sorted(group.items())]
        write(dest/"sadar-alias-changes.json",changes)
        for d in disps:
            if d["packId"]=="UP" and d["record"]["id"] in group:
                r,c,why=group[d["record"]["id"]]
                d["sadarChanges"]=c;d["sadarReasons"]=why
                d["finalNameDisposition"]="official_tehsil_display_alias_normalized"
        retained_decisions(ref,disps)
        write(dest/"targeted-dispositions.json",disps)
        # Preserve every unresolved row and distinguish affirmative retention from uncertainty.
        unresolved=[{"packId":d["packId"],"record":d["record"],"status":d["dispositions"]["name"]}
            for d in disps if d["dispositions"].get("name") in
            {"unresolved_name_identity_preserved","formatting_corrected_opaque_suffix_unresolved","retain_source_alias_pending_official_identity_review"}
            and "finalNameDisposition" not in d]
        write(dest/"remaining-name-review.json",unresolved)
        result={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":MEMBERSHIP,
            "priorQASha256":MEMBERSHIP_QA,"referenceReviewSha256":REFERENCE_QA,
            "candidateManifestSha256":sha256(dest/"manifest.json"),
            "changedPackIds":sorted(updates),"unchangedPackCount":36-len(updates),
            "followupChangedPackIds":["UP"],"subdistrictDisplayChanges":63,"adminOwnerNameChanges":2,
            "distinctFaizabadCityNamePreserved":True,"removedRecords":0,"settlementCoordinatesUnchanged":True,
            "allGeometryAndRTreeUnchanged":True,"remainingUncertainNameRecords":len(unresolved),
            "nameDecisions":dict(Counter(d.get("finalNameDisposition") for d in disps if "finalNameDisposition" in d)),
            "changesSha256":sha256(dest/"sadar-alias-changes.json"),
            "dispositionsSha256":sha256(dest/"targeted-dispositions.json"),
            "remainingNameReportSha256":sha256(dest/"remaining-name-review.json"),
            "referenceSources":SOURCES,"packQA":{"UP":qa},"entries":updates,
            "reviewOnly":True,"releasePublished":False,"releaseReady":False,
            "note":"Official district tehsil display alias normalization; not a legal rename determination. All remaining ambiguous labels, boundaries, role flags and locality identities retained."}
        write(dest/"publication-review.json",result)
        dest.rename(a.output_dir)
    print(json.dumps({k:v for k,v in result.items() if k not in ("entries","packQA")},indent=2,ensure_ascii=False))

if __name__=="__main__":main()

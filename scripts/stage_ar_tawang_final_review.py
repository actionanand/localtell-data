#!/usr/bin/env python3
"""Apply final corroborated Tawang labels and hierarchy fields; no geometry edits."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from check_india_name_lookup import lookup
from review_ar_tawang_reconciliation import read, write, circle
from stage_ar_tawang_hierarchy import TARGETS as PRIOR_HIERARCHY, verify_reference
from stage_ar_tawang_name_fallbacks import TARGETS as PRIOR_NAME, FALLBACK, LIVE_ARCHIVE, LIVE_MANIFEST, CONTROLS
from stage_uttarakhand_final_names import rows, table, SCHEMA, winning_id, expected_lookup
from state_tools import sha256, gzip_deterministic, gzip_matches

ARCHIVE="1e0599de8b2d1ca4eb108f64532e41e08f3cd2d455bb1b8a1d3f987312977a06"
MANIFEST="6e4405b632147c30fa4c4898575cc0ef2aa08d5ab6ef7a580170f2b7c52f74ee"
QA="9493caba8918b22e8e3ed284a9f9a60a548c799076be63e1ee3365200ae886f0"
REMAINING="3e1210a0367f06b2fc41e65cd8af595a22a65a9336031045df8237c15a25178f"
REVIEW="fd76000102f6c63408ab244f9638e2e38f61392a322a635fcb80805f0f3833d5"
LGD="6c185a3d3e9d8cc0fb3588bdf16e5660fac2f28b1eec96dac611b9d233cc0dc7"
CENSUS="https://censusindia.gov.in/nada/index.php/catalog/6436/study-description"
HANDBOOK="https://censusindia.gov.in/nada/index.php/catalog/182/download/378/DH_2011_1201_PART_A_DCHB_TAWANG.pdf"
GAZETTE="https://printing.arunachal.gov.in/uploads/pdf/6a2126d8371ce_1780557528.pdf#page=22"
SVAMITVA="https://svamitva.nic.in/svamitva_audit/manageORIDataTransferhome.html?districtCode=238&stateCode=12&tehsilCode=6557&type=3"
# name, old circle, corrected circle, Census village code, exact current LGD name,
# Census circle code and referenced historical name.
MEMBERS={
    61:("Sakyur","Tawang Circle","Lumla Circle","261402","Sakyur","01557","Sakyur"),
    375:("Jangda","Thingbu Circle","Lhou Circle","261584","Jangda","01562","Jangda"),
    1685:("Jamkhar","Tawang Circle","Kitpi Circle","261538","Jamkhar","01560","Jamkhar (Shemghar)"),
    1686:("Singsore Ani Gompa","Tawang Circle","Lhou Circle","261571","Singsore Ani Gompa","01562","Singsore Ani Gompa"),
    1689:("Bomja","Jang ADC","Bongkhar Circle","261605","Bomja","01564","Bomja"),
    2069:("Sanghar","Lumla Circle","Dudunghar Circle","261434","Sanghar","01558","Sanghar"),
    2163:("Mirba","Jang ADC","Mukto Circle","261591","Mirba","01563","Mirba"),
    2162:("Tsewkhar","Kitpi Circle","Lhou Circle","261562","Tsewkhar/Dhpd Colony","01562","Tsewkhar/DHPD colony"),
}
SEAT=33
WITHHOLD={2019,2074,2113,2114,2115}
YUSER=1986
# Distinct residual classes after this review; all are preserved in QA evidence.
PRIOR_SEVEN={43,1676,1677,1678,1687,1986,1987}
NEW_SEVEN=set(MEMBERS)-{2162}
SPATIAL_ONLY={201,380,1465}
MISSING_REF={356,1460,1462,1468}
ALL=set(MEMBERS)|{SEAT,YUSER}|WITHHOLD


def evidence(review_path,remaining_path,lgd_path):
    require((sha256(review_path),sha256(remaining_path),sha256(lgd_path))==(REVIEW,REMAINING,LGD),
            "Pinned reviewed inputs differ")
    report=read(review_path); reviewed=verify_reference(report,True)
    res=read(remaining_path); by={x["record"]["id"]:x for x in res}
    require(len(by)==len(res)==28 and set(by)==set(MEMBERS)|{SEAT}|WITHHOLD|PRIOR_SEVEN|SPATIAL_ONLY|MISSING_REF,
            "Residual scope changed")
    require(all(x["evidence"]==reviewed[i] for i,x in by.items()),"Residual evidence differs")
    roster=read(lgd_path); require(len(roster)==233,"LGD roster differs")
    plans={}
    for i,(name,old,new,code,lgd_name,circle_code,census_name) in MEMBERS.items():
        x=by[i]; r=x["record"]; e=x["evidence"]
        require((r["name"],r["sub_district"],r["district"],r["state_code"])==(name,old,"Tawang district","IN-AR"),
                f"Reviewed row differs: {i}")
        matches=[v for v in roster if v["census2011Code"]==code]
        require(len(matches)==1,f"Nonunique code: {i}")
        m=matches[0]; s=m["source"]
        require(m["villageName"]==lgd_name and circle(m["subdistrict"])==circle(new)
                and s["state_code"]=="12" and s["district_code"]=="238" and s["village_status"]=="Inhabitant",
                f"LGD evidence differs: {i}")
        if i==2162:
            require(e["referenceCircleKeys"]==["lhou"],"Tsewkhar geometry support changed")
        else:
            require(e["lgdExactOrReviewedAlias"]==[m],f"Exact LGD name support changed: {i}")
        refs=[CENSUS,HANDBOOK]
        if i==1689: refs.append(SVAMITVA)
        plans[i]={"record":r,"newSubDistrict":new,"newName":name,"method":"Census_and_LGD_membership",
                  "censusVillageCode":code,"censusCircleCode":circle_code,"censusName":census_name,
                  "lgdEvidence":m,"referenceEvidence":e,"references":refs}
    x=by[SEAT]; r=x["record"]
    require(r["name"]=="Lhou" and r["sub_district"]=="Kitpi Circle" and
            x["evidence"]["referenceCircleKeys"]==["lhou"],"Lhou evidence changed")
    plans[SEAT]={"record":r,"newSubDistrict":"Lhou Circle","newName":"Lhou",
                  "method":"gazetted_circle_headquarters_and_polygon","referenceEvidence":x["evidence"],
                  "references":[GAZETTE,"https://tawang.nic.in/directory/"]}
    for i in WITHHOLD:
        x=by[i]; r=x["record"]; e=x["evidence"]
        require(r["name"].startswith("Administrative area: ") and r["district"]=="Tawang district" and
                r["state_code"]=="IN-AR" and not e["lgdExactOrReviewedAlias"] and
                len(e["referenceCircleKeys"])==1 and circle(r["sub_district"])!=e["referenceCircleKeys"][0],
                f"Uncertain fallback evidence changed: {i}")
        plans[i]={"record":r,"newSubDistrict":None,"newName":FALLBACK,
                  "method":"verified_district_only_uncertain_circle","referenceEvidence":e}
    x=by[YUSER]; r=x["record"]; m=x["evidence"]["lgdExactCensus2011CodeMatches"]
    require(r["name"]=="User" and r["sub_district"]=="Dudunghar Circle" and len(m)==1 and
            m[0]["villageName"]=="Yuser" and m[0]["census2011Code"]=="261423","Yuser evidence changed")
    plans[YUSER]={"record":r,"newSubDistrict":r["sub_district"],"newName":"Yuser","method":"verified_Census_LGD_spelling",
                  "referenceEvidence":x["evidence"],"references":[CENSUS,HANDBOOK,"https://tawang.nic.in/village-panchayats/"]}
    return reviewed,by,plans


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate-dir","review-report","remaining-report","lgd-roster","output-dir"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args(); require(not a.output_dir.exists(),"Choose fresh output directory")
    reviewed,residual,plans=evidence(a.review_report,a.remaining_report,a.lgd_roster)
    root=a.candidate_dir; original=root/"AR.db"; manifest=read(root/"manifest.json")
    require(sha256(root/"manifest.json")==MANIFEST and sha256(root/"AR.db.gz")==ARCHIVE and
            gzip_matches(original,root/"AR.db.gz") and sha256(root/"tawang-hierarchy-correction-report.json")==QA,
            "Pinned validated hierarchy candidate differs")
    entry=next(x for x in manifest["packs"] if x["id"]=="AR")
    require(entry["version"]==7 and entry["sha256"]==ARCHIVE and len(manifest["packs"])==36,"Manifest differs")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-final-review-",dir=a.output_dir.parent) as tmp:
        dest=Path(tmp)/"candidate"; dest.mkdir(); db=dest/"AR.db"
        with closing(read_db(original)) as before:
            integrity(before); old=rows(before)
            require(len(old)==2779 and len(table(before,"place_geometry"))==374,"Original counts differ")
            for i,x in reviewed.items():
                r=x["record"]
                expect=dict(r,name=FALLBACK if i in PRIOR_NAME else r["name"],
                            sub_district=PRIOR_HIERARCHY[i][2] if i in PRIOR_HIERARCHY else r["sub_district"])
                require(old[i]==expect,f"Previous candidate row differs: {i}")
            require(all(old[i]==v["record"] for i,v in plans.items()),"Plan rows differ from candidate")
            require(next(x for x in before.execute("PRAGMA table_info(place)") if x[1]=="sub_district")[3]==0,
                    "Subdistrict column cannot represent unknown membership")
            expected={i:dict(r,name=plans[i]["newName"],sub_district=plans[i]["newSubDistrict"])
                      if i in plans else r for i,r in old.items()}
            require(sum(expected[i]!=r for i,r in old.items())==15,"Wrong change count")
            nulls=sum(r["sub_district"] is None for r in old.values())
            print("[15%] Fifteen evidence-pinned records verified",flush=True)
            shutil.copyfile(original,db)
            with closing(sqlite3.connect(db)) as after:
                after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
                with after:
                    for i,v in plans.items():
                        require(after.execute("UPDATE place SET name=?,sub_district=? WHERE id=? AND name=? AND sub_district=?",
                            (v["newName"],v["newSubDistrict"],i,old[i]["name"],old[i]["sub_district"])).rowcount==1,
                            f"Update failed: {i}")
                integrity(after)
                require(rows(after)==expected and before.execute(SCHEMA).fetchall()==after.execute(SCHEMA).fetchall(),
                        "Unreviewed row/schema change")
                for kind,name,*_ in before.execute(SCHEMA):
                    if kind=="table" and name!="place":
                        require(table(before,name)==table(after,name),f"Unexpected table change: {name}")
                require(sum(x["sub_district"] is None for x in rows(after).values())==nulls+5,
                        "Unexpected unknown subdistrict count")
                require(all(expected[i]["name"]==FALLBACK for i in PRIOR_NAME),"Prior fallback altered")
                print("[50%] Nine circle corrections, five district-only fallbacks, one verified spelling; all geometry unchanged",flush=True)
                count=0; checks=[]
                for i,r in old.items():
                    y,x=r["latitude"],r["longitude"]
                    if y is None or x is None: continue
                    require(winning_id(before,y,x)==winning_id(after,y,x),f"Lookup winner changed: {i}")
                    count+=1
                tests=[(f"AR:{i}",old[i]["latitude"],old[i]["longitude"]) for i in sorted(ALL|set(PRIOR_NAME)|set(PRIOR_HIERARCHY))]+CONTROLS
                for label,y,x in tests:
                    winner=winning_id(before,y,x)
                    require(winner==winning_id(after,y,x),f"Winner changed: {label}")
                    first,last=lookup(original,y,x).strip(),lookup(db,y,x).strip()
                    require(first==expected_lookup(first,winner,old) and last==expected_lookup(first,winner,expected),
                            f"Unexpected display: {label}")
                    if label.endswith("outside"):
                        require(winner is None and last=="resolution_method: outside_pack","Outside control failed")
                    checks.append({"label":label,"winnerId":winner,"before":first,"after":last})
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                        "--expected-pack-id","AR","--expected-state-code","IN-AR"],check=True)
        archive=dest/"AR.db.gz"; gzip_deterministic(db,archive)
        require(gzip_matches(db,archive),"Gzip round trip failed")
        entry.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
        require([x for x in manifest["packs"] if x["id"]!="AR"]==[x for x in read(root/"manifest.json")["packs"] if x["id"]!="AR"],
                "Other pack entries changed")
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest); write(dest/"changes.json",list(plans.values()))
        write(dest/"coordinate-regressions.json",checks)
        classes={"confirmed_roster_membership_spatial_conflict":PRIOR_SEVEN|NEW_SEVEN,
                 "spatial_only_no_corroboration":SPATIAL_ONLY,"reference_coverage_missing":MISSING_REF,
                 "circle_withheld_district_retained":WITHHOLD}
        out=[]
        for category,ids in classes.items():
            for i in sorted(ids):
                out.append({"category":category,"record":expected[i],"referenceEvidence":residual[i]["evidence"]})
        require(len(out)==26,"Residual disposition count differs")
        write(dest/"reference-disposition.json",out)
        qa={"packId":"AR","candidateVersion":7,"publishedPredecessorVersion":6,
            "publishedPredecessorSha256":LIVE_ARCHIVE,"publishedPredecessorManifestSha256":LIVE_MANIFEST,
            "sourceSha256":ARCHIVE,"sourceManifestSha256":MANIFEST,"candidateSha256":sha256(archive),
            "candidateManifestSha256":sha256(dest/"manifest.json"),"entry":entry,"completeReviewSha256":REVIEW,
            "remainingInputSha256":REMAINING,"priorQASha256":QA,"lgdRosterSha256":LGD,
            "records":2779,"geometryRows":374,"changedRecords":15,"unchangedRecords":2764,"removedRecords":0,
            "additionalMembershipCorrections":9,"totalMembershipCorrections":19,"districtOnlyFallbacks":5,
            "additionalNameChanges":3,"verifiedSpellingChanges":1,
            "referenceDispositions":{k:len(v) for k,v in classes.items()},
            "representativeIdentityChecks":count,"coordinateRegressions":len(checks),
            "changesReportSha256":sha256(dest/"changes.json"),"referenceDispositionSha256":sha256(dest/"reference-disposition.json"),
            "coordinateReportSha256":sha256(dest/"coordinate-regressions.json"),
            "allGeometryAndRTreeUnchanged":True,"schemaAndOtherRowsUnchanged":True,
            "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"reviewOnly":True,
            "releasePublished":False,"releaseReady":False,
            "note":"No further evidence-backed changes identified within the reviewed scope. Spatial conflicts remain and must not be described as resolved. Repeat nationwide display-script gate and review before publishing."}
        write(dest/"tawang-final-review-qa.json",qa); print(json.dumps(qa,indent=2,ensure_ascii=False),flush=True)
        dest.rename(a.output_dir)


if __name__=="__main__": main()

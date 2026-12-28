#!/usr/bin/env python3
"""Stage only ten corroborated Tawang village membership corrections on AR v7."""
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
from review_ar_tawang_reconciliation import ARCHIVE as GEOMETRY_ARCHIVE, MANIFEST as GEOMETRY_MANIFEST, CIRCLES, read, write, circle
from stage_ar_tawang_name_fallbacks import TARGETS as NAME_TARGETS, FALLBACK, LIVE_ARCHIVE, LIVE_MANIFEST, CONTROLS
from stage_uttarakhand_final_names import rows, table, SCHEMA, winning_id, expected_lookup
from state_tools import sha256, gzip_deterministic, gzip_matches

ARCHIVE = "401c248d380e8a94a6a9589ea8df3a8716d9fff476ce70bf9c9c1719fe7cf376"
MANIFEST = "353280459e3badf965d9e27b78ab7cb7e6f94c9b57aea085b6add937afd114a9"
REVIEW = "e06160824312dddda815f60fd8f3529292e60a82883b20d43723cb80b1efc8fe"
BOUNDARY_INPUT = "342fd020fd0fb3a0195c7b04112b84cbc81023e32b60cc39223a7f19abc7d09f"
LGD_INPUT = "a7278f5c276e913aba80f60d4369ec6631315c14eb3d19d6c5f1fd9e69d0cbd9"
LGD_META = "50e7a59cde7aa1eff46c85d05342bd55969f8889dadddfa0dd1652a86bd530aa"
# name, old circle, new circle, Census village code
HISTORICAL = {
    43:("Gispu","Zemithang Circle","Lumla Circle","261415"),
    1676:("Muktur","Lumla Circle","Dudunghar Circle","261443"),
    1677:("Chelengdung","Lumla Circle","Dudunghar Circle","261428"),
    1678:("Pamdung","Lumla Circle","Dudunghar Circle","261432"),
    1687:("Tseretse","Kitpi Circle","Lhou Circle","261580"),
    1986:("User","Lumla Circle","Dudunghar Circle","261423"),
    1987:("Marmey","Lumla Circle","Dudunghar Circle","261422"),
}
CONCORDANT = {
    32:("Bomdir","Tawang Circle","Kitpi Circle","261528"),
    2112:("Beghar","Tawang Circle","Kitpi Circle","261541"),
    2116:("Khrimu","Tawang Circle","Kitpi Circle","261547"),
}
TARGETS=HISTORICAL|CONCORDANT


def verify_reference(r,complete=False):
    b=r["sources"]["boundary"]; l=r["sources"]["lgd"]
    require(r["packId"]=="AR" and r["candidateVersion"]==7 and
            r["candidateSha256"]==GEOMETRY_ARCHIVE and r["candidateManifestSha256"]==GEOMETRY_MANIFEST and
            r["reviewOnly"] and not r["databaseModified"] and not r["releasePublished"] and
            not r["sourceErrors"],"Wrong reference provenance")
    require(b["inputSha256"]==BOUNDARY_INPUT and l["inputSha256"]==LGD_INPUT and
            l["metadataSha256"]==LGD_META and l["snapshotGeneratedAt"]=="2026-05-25T10:12:47.864334+00:00" and
            r["summary"]["lgdVillageCount"]==233 and r["summary"]["settlementCount"]==154,
            "Reference input changed")
    if complete:
        require(set(b["matchedCircles"])==set(CIRCLES.values()) and not b["missingCircles"] and
                r["summary"]["referenceCircleCount"]==10 and l["circleCounts"].get("tawang")==74,
                "Full Tawang circle normalization required")
    else:
        require(b["missingCircles"]==["tawang"] and r["summary"]["referenceCircleCount"]==9 and
                l["circleCounts"].get("tawanghq")==74,"Wrong original review")
    by={x["record"]["id"]:x for x in r["settlementComparisons"]}
    require(len(by)==len(r["settlementComparisons"])==154,"Settlement scope changed")
    h={x["record"]["id"]:x for x in r["historicalDisagreements"]}
    require(set(h)==set(HISTORICAL),"Historical identities changed")
    for i,(name,old,new,code) in TARGETS.items():
        x=by[i]; rec=x["record"]
        require((rec["name"],rec["sub_district"],rec["district"],rec["state_code"])==
                (name,old,"Tawang district","IN-AR"),f"Source identity differs: {i}")
        if i in HISTORICAL:
            require(h[i]["record"]==rec and h[i]["censusVillageCode"]==code and h[i]["censusCircle"]==new,
                    f"Historical reference differs: {i}")
            matches=x["lgdExactCensus2011CodeMatches"]
            method="historical_Census_and_LGD_code"
        else:
            matches=x["lgdExactOrReviewedAlias"]
            require(x["referenceCircleKeys"]==[circle(new)],f"Nonunique polygon corroboration: {i}")
            method="unique_LGD_name_and_BharatMaps_polygon"
        require(len(matches)==1,f"Nonunique LGD identity: {i}")
        m=matches[0]; src=m["source"]
        require(m["census2011Code"]==code and m["circleKey"]==circle(new) and
                circle(m["subdistrict"])==circle(new) and src["state_code"]=="12" and
                src["district_code"]=="238" and src["village_status"]=="Inhabitant",
                f"LGD evidence differs: {i}")
        if i in CONCORDANT: require(m["villageName"]==name,f"LGD name differs: {i}")
    return by


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate-dir","original-review","complete-review","output-dir"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    require(not a.output_dir.exists(),"Choose fresh output directory")
    require(sha256(a.original_review)==REVIEW,"Wrong reviewed evidence hash")
    old_ref=verify_reference(read(a.original_review))
    updated=read(a.complete_review); reviewed=verify_reference(updated,True)
    require({i:x["record"] for i,x in old_ref.items()}=={i:x["record"] for i,x in reviewed.items()},
            "Rerun affected source identities")
    root=a.candidate_dir; original=root/"AR.db"; manifest=read(root/"manifest.json")
    require(sha256(root/"manifest.json")==MANIFEST and sha256(root/"AR.db.gz")==ARCHIVE and
            gzip_matches(original,root/"AR.db.gz"),"Pinned name candidate differs")
    entry=next(x for x in manifest["packs"] if x["id"]=="AR")
    require(entry["version"]==7 and entry["sha256"]==ARCHIVE and len(manifest["packs"])==36,
            "Manifest differs")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-hierarchy-stage-",dir=a.output_dir.parent) as tmp:
        dest=Path(tmp)/"candidate"; dest.mkdir(); db=dest/"AR.db"
        with closing(read_db(original)) as before:
            integrity(before); old=rows(before)
            require(len(old)==2779 and len(table(before,"place_geometry"))==374,"Original counts differ")
            for i,x in reviewed.items():
                rec=x["record"]; expect=dict(rec,name=FALLBACK if i in NAME_TARGETS else rec["name"])
                require(old[i]==expect,f"Candidate settlement differs: {i}")
            require(all(old[i]["name"]==FALLBACK for i in NAME_TARGETS),"Prior names missing")
            expected={i:dict(r,sub_district=TARGETS[i][2] if i in TARGETS else r["sub_district"]) for i,r in old.items()}
            print("[15%] Complete ten-circle reference and ten corroborated rows verified",flush=True)
            shutil.copyfile(original,db)
            with closing(sqlite3.connect(db)) as after:
                after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
                with after:
                    for i,(_,old_circle,new_circle,_) in TARGETS.items():
                        require(after.execute("UPDATE place SET sub_district=? WHERE id=? AND sub_district=?",
                                              (new_circle,i,old_circle)).rowcount==1,f"Update failed: {i}")
                integrity(after)
                require(rows(after)==expected and before.execute(SCHEMA).fetchall()==after.execute(SCHEMA).fetchall(),
                        "Unreviewed place/schema change")
                for kind,name,*_ in before.execute(SCHEMA):
                    if kind=="table" and name!="place":
                        require(table(before,name)==table(after,name),f"Unexpected table change: {name}")
                print("[50%] Ten hierarchy fields corrected; all coordinates and geometry unchanged",flush=True)
                count=0
                for i,r in old.items():
                    y,x=r["latitude"],r["longitude"]
                    if y is None or x is None: continue
                    require(winning_id(before,y,x)==winning_id(after,y,x),f"Lookup winner changed: {i}")
                    count+=1
                checks=[]
                tests=[(f"AR:{i}",old[i]["latitude"],old[i]["longitude"]) for i in sorted(set(TARGETS)|set(NAME_TARGETS))]+CONTROLS
                for label,y,x in tests:
                    winner=winning_id(before,y,x)
                    require(winner==winning_id(after,y,x),f"Winner changed: {label}")
                    first,last=lookup(original,y,x).strip(),lookup(db,y,x).strip()
                    require(first==expected_lookup(first,winner,old) and last==expected_lookup(first,winner,expected),
                            f"Wrong lookup display: {label}")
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
        write(dest/"manifest.json",manifest)
        changes=[{"record":old[i],"newSubDistrict":TARGETS[i][2],"censusVillageCode":TARGETS[i][3],
                  "method":"historical_Census_and_LGD_code" if i in HISTORICAL else "unique_LGD_name_and_BharatMaps_polygon",
                  "referenceEvidence":reviewed[i]} for i in sorted(TARGETS)]
        write(dest/"changes.json",changes); write(dest/"coordinate-regressions.json",checks)
        # Explicitly inventory the evidence that remains in conflict AFTER the staged row edits.
        unresolved=[]
        for i,x in reviewed.items():
            current=circle(expected[i]["sub_district"])
            keys=x["referenceCircleKeys"]; names=x["lgdCircleKeys"]; codes=x["lgdCensusCodeCircleKeys"]
            flags=[]
            if len(keys)!=1: flags.append("nonunique_or_missing_reference_geometry")
            elif keys[0]!=current: flags.append("reference_polygon_disagrees")
            if len(x["lgdExactOrReviewedAlias"])==1 and names!=[current]: flags.append("LGD_name_disagrees")
            if len(x["lgdExactCensus2011CodeMatches"])==1 and codes!=[current]: flags.append("LGD_Census_code_disagrees")
            if flags: unresolved.append({"record":expected[i],"flags":flags,"evidence":x})
        write(dest/"remaining-reference-disagreements.json",unresolved)
        qa={"packId":"AR","sourceVersion":7,"candidateVersion":7,"publishedPredecessorVersion":6,
            "publishedPredecessorSha256":LIVE_ARCHIVE,"publishedPredecessorManifestSha256":LIVE_MANIFEST,
            "sourceSha256":ARCHIVE,"sourceManifestSha256":MANIFEST,"candidateSha256":sha256(archive),
            "candidateManifestSha256":sha256(dest/"manifest.json"),"entry":entry,
            "originalReviewSha256":REVIEW,"completeReviewSha256":sha256(a.complete_review),
            "records":2779,"geometryRows":374,"changedRecords":10,"unchangedRecords":2769,"removedRecords":0,
            "historicalCensusAndLGDChanges":7,"LGDAndSpatialChanges":3,
            "preservedPriorNameFallbacks":15,"historicalCodeAssignmentDisagreementsRemaining":0,
            "remainingReferenceDisagreementRecords":len(unresolved),"referenceCircles":10,"lgdVillages":233,
            "representativeIdentityChecks":count,"coordinateRegressions":len(checks),
            "changesReportSha256":sha256(dest/"changes.json"),"remainingReportSha256":sha256(dest/"remaining-reference-disagreements.json"),
            "coordinateReportSha256":sha256(dest/"coordinate-regressions.json"),"allGeometryAndRTreeUnchanged":True,
            "schemaAndOtherRowsUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,
            "reviewOnly":True,"releasePublished":False,"releaseReady":False,
            "note":"Official village membership fields only; geographic reference conflicts, including the seven historical settlement coordinates, remain. No coordinate or boundary changes."}
        write(dest/"tawang-hierarchy-correction-report.json",qa)
        print(json.dumps(qa,indent=2,ensure_ascii=False),flush=True)
        dest.rename(a.output_dir)


if __name__=="__main__": main()

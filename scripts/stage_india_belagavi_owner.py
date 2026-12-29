#!/usr/bin/env python3
"""Remove only the proven foreign level-6 administrative representation in MH."""
import argparse
from contextlib import ExitStack,closing
from datetime import datetime,timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require,integrity
from stage_uttarakhand_final_names import SCHEMA,SHADOWS,table,rows,winning_id
from state_tools import sha256,gzip_deterministic,gzip_matches
from review_india_priority_full_sources import PUBLISHED,CANDIDATE,QA,SOI,OFFICIAL_BELAGAVI

REPORT="f5346aee7476e3e4953ed79236cab299559f22fd9d7c1103e84d443fac519b70"
MH_ID=34191
KA_ID=25402
MH_RINGS={488,489}
KA_RINGS={355,356}
OSM_ID=3773898
OFFICIAL_KOLHAPUR="https://kolhapur.gov.in/en/tehsil/"


def validate_evidence(d):
    require(d["candidateManifestSha256"]==CANDIDATE and d["soiReferenceSha256"]==SOI and
            d["reviewOnly"] and not d["databaseModified"] and not d["releasePublished"] and
            not d["sourceErrors"] and d["authorizedRemovals"]==0,"Wrong review or incomplete source evidence")
    b=d["belagavi"];a,c=b["maharashtraOwner"],b["karnatakaOwner"]
    require((a["id"],a["name"],a["place_type"],a["admin_level"],a["district"],a["sub_district"],a["state_code"])==
            (MH_ID,"Belagavi taluku","administrative_boundary","6","Kolhapur","Chandgad","IN-MH") and
            (c["id"],c["name"],c["place_type"],c["admin_level"],c["district"],c["sub_district"],c["state_code"])==
            (KA_ID,"Belagavi taluku","administrative_boundary","6","Belagavi","Belagavi taluku","IN-KA"),
            "Cross-pack administrative identities differ")
    require(b["sameRepresentative"] and (a["latitude"],a["longitude"])==(c["latitude"],c["longitude"]) and
            set(b["mhGeometryIds"])==MH_RINGS and set(b["kaGeometryIds"])==KA_RINGS and
            not b["exactStoredRingMultiset"],"Reviewed cross-pack shape identity differs")
    require(b["mhOwnerInsideKAReferenceKm2"]>0.99*b["geometryComparison"]["oldKm2"] and
            b["mhOwnerInsideMHReferenceKm2"]<4 and b["mhOwnerInsideRetainedMHStateGateKm2"]>0 and
            b["mhAreaWithoutAlternativeLevel6Km2"]==0 and
            b["geometryComparison"]["overlapKm2"]>0.99*b["geometryComparison"]["oldKm2"],
            "Insufficient foreign identity or remaining home area coverage")
    require(b["kaCounterpartSettlementCount"]==157 and not b["mhOtherRowsAssignedBelagavi"] and
            b["stateGateAndSettlementWinnerInputsUnchangedByAdminOnlyRemoval"],"Unexpected settlement impact")
    h=b["mhRecordsInOwner"]
    require(len(h)==1 and (h[0]["record"]["id"],h[0]["record"]["name"],h[0]["record"]["district"],
            h[0]["record"]["sub_district"],h[0]["record"]["state_code"])==(2087,"Dhamne","Kolhapur","Chandgad","IN-MH") and
            h[0]["hasMatchingDistrict"] and h[0]["hasMatchingSubdistrict"] and
            h[0]["alternativeAdminIds"]==[34160,34187,34210],"Unexpected Dhamne coverage")
    src=d["sourceResults"]["MH"]
    require(len(src)==1,"Unexpected OSM source count")
    s=src[0];tags=s["tags"]
    require((s["ownerId"],s["sourceType"],s["sourceId"],s["outerRingCount"],s["innerRingCount"])==
            (MH_ID,"relation",OSM_ID,2,0) and tags.get("name")=="Belagavi taluku" and
            tags.get("admin_level")=="6" and tags.get("boundary")=="administrative" and
            tags.get("ref:LGD:subdistrict")=="5438","Uncorroborated source identity")
    require(not s["settlementRepresentativesAdded"] and not s["settlementRepresentativesLost"] and
            s["geometryComparison"]["overlapKm2"]>0.99*s["geometryComparison"]["oldKm2"] and
            s["fullSourceInsideSOIKm2"]<4 and s["fullSourceOutsideSOIKm2"]>1000 and
            {g["geometryId"] for g in s["storedRingMatches"]}==MH_RINGS and
            any(g["exactSourceOrBuilderRing"] for g in s["storedRingMatches"]),"Source geometry differs")
    q=b["kaComparedWithFullSource"]
    require(q["oldOutsideNewKm2"]<0.03 and q["newOutsideOldKm2"]<0.01 and
            q["overlapKm2"]>0.9999*q["newKm2"],"Karnataka source counterpart not sufficiently corroborated")
    return b,s


def remove_owner(before,after,expected_owner):
    old=rows(before)
    require(old.get(MH_ID)==expected_owner and expected_owner["name"]=="Belagavi taluku" and
            expected_owner["state_code"]=="IN-MH" and expected_owner["place_type"]=="administrative_boundary" and
            expected_owner["admin_level"]=="6","Not the approved non-state administrative row")
    require({r[0] for r in before.execute("SELECT id FROM place_geometry WHERE place_id=?",(MH_ID,))}==MH_RINGS,
            "Unexpected ring owner inventory")
    after.execute("PRAGMA foreign_keys=ON")
    after.execute("PRAGMA secure_delete=ON")
    with after:
        for g in sorted(MH_RINGS):
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(g,)).rowcount==1,"Wrong RTree removal")
            require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(g,MH_ID)).rowcount==1,
                    "Wrong owned ring removal")
        require(after.execute("DELETE FROM place WHERE id=? AND name=? AND place_type='administrative_boundary' AND admin_level='6' AND state_code='IN-MH'",
                (MH_ID,expected_owner["name"])).rowcount==1,"Wrong administrative row removal")
    integrity(after)
    schema=before.execute(SCHEMA).fetchall()
    require(schema==after.execute(SCHEMA).fetchall(),"Schema changed")
    for kind,t,*_ in schema:
        if kind!="table" or t in SHADOWS:continue
        expected=table(before,t)
        if t in ("place","place_geometry","place_geometry_rtree"):
            excluded={MH_ID} if t=="place" else MH_RINGS
            expected=[v for v in expected if v[0] not in excluded]
        require(table(after,t)==expected,"Unexpected logical table change: "+t)
    require(rows(after)=={i:r for i,r in old.items() if i!=MH_ID},"Retained record changed")
    # Auxiliary RTree shadow contents may legitimately reorganize, but the
    # logical virtual index and every retained geography are exactly compared.


def main():
    from check_india_name_lookup import lookup
    from review_india_admin_source_ways import read,write
    from review_india_residual_removal_safety import Pack
    from review_india_priority_full_sources import source_details,belagavi_review
    from review_india_cross_state_districts import reference_for
    from review_bihar_foreign_boundaries import feature_list
    from stage_india_targeted_formatting import verify_archive
    from stage_india_admin_open_ways import geometry_inventory
    a=argparse.ArgumentParser(description=__doc__)
    for k in ("release-dir","prior-candidate-dir","full-review-dir","soi-states","output-dir"):
        a.add_argument("--"+k,type=Path,required=True)
    x=a.parse_args();c=x.prior_candidate_dir
    rp=x.full_review_dir/"india-priority-full-source-review.json"
    paths=(x.release_dir/"manifest.json",c/"manifest.json",c/"publication-review.json",rp,x.soi_states)
    require(tuple(map(sha256,paths))==(PUBLISHED,CANDIDATE,QA,REPORT,SOI),"Wrong pinned inputs")
    require(not x.output_dir.exists(),"Choose a fresh output directory")
    report=read(rp);b,s=validate_evidence(report)
    m=read(paths[1]);base={e["id"]:e for e in read(paths[0])["packs"]};entries={e["id"]:e for e in m["packs"]}
    prior=read(paths[2]);changed={k for k in entries if entries[k]!=base[k]}
    require(len(entries)==len(base)==36 and set(entries)==set(base) and len(changed)==28 and
            changed==set(prior["changedPackIds"]) and {"MH","KA"}<=changed and not prior["releasePublished"],
            "Wrong cumulative candidate")
    for k,e in entries.items():verify_archive((c if k in changed else x.release_dir)/f"{k}.db.gz",e)
    raw=x.full_review_dir/"MH-full-osm.json"
    require(sha256(raw)==s["rawResponseSha256"],"Wrong full OSM response")
    data=read(raw)
    require(not data.get("remark") and data.get("osm3s",{}).get("timestamp_osm_base")==s["osmBaseTimestamp"],
            "Incomplete source response")
    features=feature_list(x.soi_states)
    refs={k:reference_for(features,entries[k]["name"]) for k in ("MH","KA")}
    x.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=x.output_dir.parent,prefix=".belagavi-owner-") as td,ExitStack() as stack:
        root=Path(td);out=root/"candidate";out.mkdir()
        mh=Pack(stack,root,c,entries["MH"]);ka=Pack(stack,root,c,entries["KA"])
        source,fresh=source_details(mh,MH_ID,"relation",OSM_ID,data,refs["MH"])
        fresh.update(rawResponseSha256=sha256(raw),osmBaseTimestamp=data["osm3s"]["timestamp_osm_base"])
        require(fresh==s and belagavi_review(mh,ka,refs,source)==b,"Source or coverage proof changed")
        invalid_before=geometry_inventory(mh.conn,mh.rows)[1]
        require(not invalid_before and not geometry_inventory(ka.conn,ka.rows)[1],"Invalid baseline polygons")
        # Exact continuous area coverage, not the rounded square-km figure alone.
        local=mh.area({MH_ID}).intersection(mh.area(mh.state_ids))
        retained=mh.area({i for i in mh.admin-{MH_ID} if mh.rows[i]["admin_level"]=="6" and mh.raw[i]})
        require(local.difference(retained).area==0,"Uncovered Maharashtra level-6 area")
        old=root/"MH.db";db=root/"MH-after.db";shutil.copyfile(old,db)
        checks=[]
        with closing(sqlite3.connect(db)) as after:
            remove_owner(mh.conn,after,b["maharashtraOwner"])
            require(not geometry_inventory(after,rows(after))[1],"Unexpected invalid geometry")
            # The source resolver uses state level-4 and settlement-only inputs;
            # the logical comparisons already prove those unchanged everywhere.
            r=b["mhRecordsInOwner"][0]["record"];owner=b["maharashtraOwner"]
            pt=local.representative_point()
            points=[("Dhamne",r["latitude"],r["longitude"]),("old owner representative",owner["latitude"],owner["longitude"]),
                    ("local overlap interior",pt.y,pt.x),("Mumbai control",19.076,72.8777),("outside control",0.,0.)]
            for label,y,lng in points:
                w=winning_id(mh.conn,y,lng)
                before=lookup(old,y,lng).strip();new=lookup(db,y,lng).strip()
                require(w==winning_id(after,y,lng) and before==new,"Unexpected lookup change: "+label)
                if label=="outside control":require(w is None,"Unexpected outside lookup")
                if label=="Mumbai control":require(w is not None,"Interior lookup failed")
                checks.append({"label":label,"latitude":y,"longitude":lng,"winnerId":w,"before":before,"after":new})
            n=after.execute("SELECT count(*) FROM place").fetchone()[0]
            g=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
            require(n==len(mh.rows)-1 and g==len(mh.rings)-2,"Wrong removal counts")
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                        "--expected-pack-id","MH","--expected-state-code","IN-MH"],check=True)
        arc=out/"MH.db.gz";gzip_deterministic(db,arc);require(gzip_matches(db,arc),"Gzip round trip failed")
        updates=dict(entries)
        # An already modified unpublished pack keeps its candidate version.
        require(entries["MH"]["version"]==base["MH"]["version"]+1,"Unexpected candidate version")
        updates["MH"]=dict(entries["MH"],sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
        for k in sorted(changed-{"MH"}):shutil.copyfile(c/f"{k}.db.gz",out/f"{k}.db.gz")
        for k in sorted(changed):verify_archive(out/f"{k}.db.gz",updates[k])
        m["packs"]=[updates[e["id"]] for e in m["packs"]]
        m["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(out/"manifest.json",m)
        for name in ("targeted-dispositions.json","remaining-source-name-decisions.json","remaining-name-review.json",
                     "hierarchy-role-review.json","narbal-ward-changes.json"):
            shutil.copyfile(c/name,out/name)
        write(out/"belagavi-owner-change.json",b);write(out/"coordinate-regressions.json",checks)
        dispositions={"JK":{"status":"retain_both_real_tehsils","storedOverlapKm2":report["overlaps"]["JK"]["storedOverlapKm2"],
                            "fullSourceOverlapKm2":report["overlaps"]["JK"]["fullSourceOverlapKm2"],"settlements":37},
                      "RJ":{"status":"retain_conflicting_memberships_and_geometry","storedOverlapKm2":report["overlaps"]["RJ"]["storedOverlapKm2"],
                            "fullSourceOverlapKm2":report["overlaps"]["RJ"]["fullSourceOverlapKm2"],"settlements":46,
                            "reason":"Full Beawar source has two interior holes; 46 retained settlement assignments conflict, including corroborated LGD membership. No flat-ring substitution."},
                      "otherOwners":report["retainedOtherOwnerCases"]}
        write(out/"priority-owner-dispositions.json",dispositions)
        qa={"sourceManifestSha256":PUBLISHED,"priorCandidateManifestSha256":CANDIDATE,"priorQASha256":QA,
            "fullSourceReviewSha256":REPORT,"candidateManifestSha256":sha256(out/"manifest.json"),
            "changedPackIds":sorted(changed),"unchangedPackCount":36-len(changed),"followupChangedPackIds":["MH"],
            "removedAdministrativePlaceIds":[MH_ID],"removedGeometryIds":sorted(MH_RINGS),
            "removedSettlementRecords":0,"retainedKarnatakaOwnerId":KA_ID,"retainedKarnatakaSettlementCount":157,
            "retainedDhamneId":2087,"mhRecords":n,"mhGeometryRows":g,"allOtherRowsAndLogicalGeometriesUnchanged":True,
            "allSettlementCoordinatesAndNamesUnchanged":True,"stateGateUnchanged":True,
            "karnatakaArchiveUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,
            "coordinateRegressions":len(checks),"coordinateReportSha256":sha256(out/"coordinate-regressions.json"),
            "changesReportSha256":sha256(out/"belagavi-owner-change.json"),"dispositionsSha256":sha256(out/"priority-owner-dispositions.json"),
            "referenceSources":[OFFICIAL_BELAGAVI,OFFICIAL_KOLHAPUR],
            "entries":{k:updates[k] for k in sorted(changed)},"reviewOnly":True,"releaseReady":False,"releasePublished":False,
            "note":"Only the misplaced MH administrative representation was removed. No genuine district, tehsil, settlement or state boundary was removed or clipped. Outstanding source and membership conflicts explicitly retained."}
        write(out/"publication-review.json",qa)
        out.rename(x.output_dir)
    print(json.dumps({k:v for k,v in qa.items() if k!="entries"},indent=2))


if __name__=="__main__":main()

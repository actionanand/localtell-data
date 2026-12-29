#!/usr/bin/env python3
"""Stage corroborated memberships, one exact typo and five admin-only points."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing, ExitStack
from datetime import datetime, timezone
import gzip
import itertools
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import read_db, integrity, require
from check_india_name_lookup import lookup
from stage_uttarakhand_final_names import rows, winning_id, expected_lookup
from stage_india_targeted_formatting import PREDECESSOR, read, write, verify_archive
from stage_india_targeted_semantic import REFERENCE_QA, format_row
from state_tools import sha256, gzip_deterministic, gzip_matches

SEMANTIC = "bda301e71a3dc296a80c2a163aba04036a5816b4ef0ef3041d6877abd3e16098"
SEMANTIC_QA = "cd597d79f6d728b537bb45f1f467f482acb9892b287b6ba3b42734d126fafd6c"
DISPOSITIONS = "5de11f11343a679a3c96f89a27b4845365fc9ce5be9c96af6d1073bca82e0ee6"
COVERAGE = "7932817c90ee8f63de577a3d9fbd6d3a74fd287ce176772753b1b6ef0f23a2c1"
SOI_HASH = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
REP_IDS = {"DH": {38,39,46}, "MH":{34550}, "TR":{134}}
BEAWAR = {11929:96396,13545:96403,13546:96404,13551:96395,15425:96420,15426:96416,
          15430:96409,15431:96402,15433:96401,15435:96399,15468:96428,15471:96424,
          15472:96415,15473:96414,15478:96421,25256:96407,25258:96417,25259:96423,
          25260:96425,25261:96427,33574:96394,33685:96397,33705:96418,33706:96419}
CENSUS = "https://censusindia.gov.in/nada/index.php/catalog/1044/download/3190/DH_2011_0825_PART_A_DCHB_RAJSAMAND.pdf"
KATTATHI = "https://pudukkottai.nic.in/karambakudi-block/"
WADWAN = "https://cdn.s3waas.gov.in/s31141938ba2c2b13f5505d7c424ebae5f/uploads/2026/07/17837678675753.pdf#page=143"
JILLELLAPALLY = "https://peddapallideo.com/download/image/26-06-2024-1719406854-Peddapalli%20District%20-%20Clear%20%26%20Long%20Standing%20Vacancies%20as%20on%2026.06.2024%20%28without%20Zero%20enrollment%20Schools%29.pdf#page=11"
AMBAD = "https://jalna.gov.in/en/about-district/administrative-setup/subdivision-blocks/"
ETMADPUR = "https://agra.nic.in/tehsil/"
NADIAD = "https://kheda.nic.in/about-district/"
SOURCES = [CENSUS,KATTATHI,WADWAN,JILLELLAPALLY,AMBAD,ETMADPUR,NADIAD,
    "https://lgdirectory.gov.in/downloadDirectory.do",
    "https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data",
    "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts",
    "https://overpass-api.de/api/interpreter"]
TYPO = "Nadlad City Taluka"
CORRECT = "Nadiad City Taluka"

def current(q,d):
    return dict(format_row(q),**d["changes"])

def lgd(q,code,district,subdistrict):
    matches=[v for e in q["lgdNameEvidence"] for v in e["matches"]
             if v["census_2011_code"]==str(code) and v["district_name"]==district
             and v["subdistrict_name"]==subdistrict and v["village_name"].casefold()==q["record"]["name"].casefold()]
    require(len(matches)==1,"Exact LGD village identity differs")
    return matches[0]

def group_plan(ref,disps):
    by={(q["packId"],q["record"]["id"]):q for q in ref["records"]}
    ds={(q["packId"],q["record"]["id"]):q for q in disps}
    require(len(by)==len(ds)==755 and by.keys()==ds.keys(),"Wrong evidence set")
    groups=defaultdict(dict)
    def put(k,i,changes,why):
        q=by[k,i];r=current(q,ds[k,i])
        require(q["insideActualStateGate"] and r["state_code"]=="IN-"+k and
                all(r[f]!=v for f,v in changes.items()),"Unexpected source membership")
        groups[k][i]=(r,changes,why)
    for i,c in BEAWAR.items():
        q=by["RJ",i];r=q["record"]
        require((r["district"],r["sub_district"])==("Beawar","Bhim Tehsil") and
                len(q["referenceSubdistricts"])==1 and
                (q["referenceSubdistricts"][0]["district"],q["referenceSubdistricts"][0]["subdistrict"])==("Rajsamand","Bhim"),
                "Old Bhim identity differs")
        lgd(q,c,"Beawar","Beawar")
        require(any(z["name"]=="Beawar" and z["admin_level"]=="5" for z in q["actualContainingAdminRecords"]),"No stored Beawar district")
        put("RJ",i,{"sub_district":"Beawar Tehsil"},[f"Historical Bhim Census village {c}, current LGD Beawar district/tehsil, retained coordinate.",CENSUS])
    for i in (6587,22426):
        q=by["TN",i];lgd(q,639661,"Pudukkottai","Karambakudi")
        require(q["record"]["district"]=="Thanjavur" and q["record"]["sub_district"]=="Karambakudi taluk" and
                any(z["name"]=="Karambakudi taluk" and z["district"]=="Pudukkottai" for z in q["actualContainingAdminRecords"]),"Kattathi parent differs")
        put("TN",i,{"district":"Pudukkottai"},["LGD 639661 and district panchayat roster, both existing representations retained.",KATTATHI])
    q=by["JK",4219];lgd(q,628,"Budgam","Narbal")
    require(any(z["name"]=="Narbal Tehsil" for z in q["actualContainingAdminRecords"]),"No Narbal parent")
    put("JK",4219,{"sub_district":"Narbal Tehsil"},["LGD 628, district document and stored Narbal boundary.",WADWAN])
    q=by["TS",9507]
    require(any(z["name"]=="Mutharam_Manthani mandal" for z in q["actualContainingAdminRecords"]) and
            len(q["referenceSubdistricts"])==1 and q["referenceSubdistricts"][0]["subdistrictCode"]=="4406" and
            any(z["id"]==5609081526 and z["distanceMetres"]==0 for z in q["osm"]["exactNameMatches"]),
            "Jillellapally identity differs")
    put("TS",9507,{"sub_district":"Mutharam_Manthani mandal"},["Exact OSM node, matching stored and reference mandal, district education roster.",JILLELLAPALLY])
    for k,i,name,url in [("MH",34398,"Ambad",AMBAD),("UP",5358,"Etmadpur",ETMADPUR)]:
        q=by[k,i];r=q["record"]
        require(r["name"]==name and r["place_type"]=="town" and r["admin_level"]=="6" and
                r["sub_district"] is None and q["ownRepresentativeInside"] and q["ownedGeometryIds"],"Dual-role town differs")
        put(k,i,{"sub_district":name},["Existing town with level-6 ring; official tehsil roster. Preserve town role.",url])
    require(sum(map(len,groups.values()))==30,"Wrong membership scope")
    return groups,by,ds

def typo_plan(pack,by,ds):
    q=by["GJ",89];r=current(q,ds["GJ",89])
    owners=[z for z in q["actualContainingAdminRecords"] if z["id"]==4038]
    require(len(owners)==1 and owners[0]==pack.rows[4038] and r==pack.rows[89] and
            ["450","Kheda","6531","Nadiad City"] in q["lgdDistrictSubdistrictInventory"],"Nadiad owner/roster differs")
    result={}
    for i,r in pack.rows.items():
        changes={f:CORRECT for f in ("name","sub_district") if r[f]==TYPO}
        if changes:
            require(r["district"]=="Kheda" and r["state_code"]=="IN-GJ" and
                    ("name" not in changes or i==4038),"Unexpected typo identity; review before editing")
            result[i]=(r,changes,["Exact source typo, official Nadiad City taluka and LGD subdistrict 6531; not a membership reassignment.",NADIAD])
    require({89,4038}<=result.keys(),"Missing reviewed typo rows")
    return result

def rep_plan(pack,coverage,by,ds,ref):
    from review_india_targeted_admin_coverage import review_point
    k=pack.code;result={}
    for e in coverage["representativeExceptions"][k]:
        i=e["record"]["id"];q=by[k,i];r=current(q,ds[k,i])
        require(r==pack.rows[i]==e["record"] and r["place_type"]=="administrative_boundary","Representative identity differs")
        now=review_point(pack,i,ref,q)
        v=e["candidateRepresentative"];n=now["candidateRepresentative"]
        require(not e["oldInsideOwn"] and not now["oldInsideOwn"] and not now["oldInsideActualGate"] and
                n is not None and v is not None and n["insideOwnActualCanonicalAndSOI"] and
                n["containingAdminIds"]==v["containingAdminIds"] and
                all(abs(n[f]-v[f])<1e-10 for f in ("latitude","longitude")),"Representative preview differs")
        result[i]=(r,{f:n[f] for f in ("latitude","longitude")},["Administrative representative only, inside existing own geometry, actual and canonical state gate and pinned SOI. No settlement or polygon changed."])
    require(set(result)==REP_IDS[k],"Wrong representative scope")
    return result

def approved_fields(k,i,c,r):
    if set(c)&{"latitude","longitude"}:
        require(i in REP_IDS.get(k,set()) and set(c)=={"latitude","longitude"} and
                r["place_type"]=="administrative_boundary","Settlement coordinate changes forbidden")
    else:
        require(set(c)<={"name","district","sub_district"},"Unapproved field")

def verify_logical(before,after,replacements,version,k):
    schema="SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    objects=before.execute(schema).fetchall()
    require(objects==after.execute(schema).fetchall(),"Schema changed")
    sentinel=object()
    for kind,t,_,_ in objects:
        if kind!="table":continue
        ident='"'+t.replace('"','""')+'"'
        cols=[v[1] for v in before.execute(f"PRAGMA table_info({ident})")]
        sql=f"SELECT * FROM {ident} ORDER BY "+",".join(str(i+1) for i in range(len(cols)))
        for old,actual in itertools.zip_longest(before.execute(sql),after.execute(sql),fillvalue=sentinel):
            require(old is not sentinel and actual is not sentinel,"Row count changed "+t)
            expected=list(old)
            if t=="place":
                for field,val in replacements.get(old[cols.index("id")],{}).items():
                    approved_fields(k,old[cols.index("id")],replacements[old[cols.index("id")]],dict(zip(cols,old)))
                    expected[cols.index(field)]=val
            elif t=="pack_meta" and old[cols.index("key")]=="pack_version":
                expected[cols.index("value")]=str(version)
            require(tuple(expected)==actual,f"Unexpected {t} change: {old[0]}")

def stage_one(k,source,entry,base,group,root,dest):
    verify_archive(source,entry)
    old=root/f"{k}-before.db";db=root/f"{k}-after.db"
    with gzip.open(source,"rb") as inp,old.open("wb") as out:shutil.copyfileobj(inp,out)
    require(old.stat().st_size==entry["uncompressedBytes"],"Wrong raw DB size")
    shutil.copyfile(old,db)
    version=base["version"]+1
    require(entry["version"] in (base["version"],version),"Unexpected pack version")
    replacements={i:c for i,(_,c,_) in group.items()}
    with closing(read_db(old)) as before,closing(sqlite3.connect(db)) as after:
        integrity(before); original=rows(before)
        require(all(original[i]==r for i,(r,_,_) in group.items()),"Reviewed identity changed")
        meta=dict(before.execute("SELECT key,value FROM pack_meta"))
        require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==(k,str(entry["version"]),"3"),"Wrong pack metadata")
        after.execute("PRAGMA foreign_keys=ON");after.execute("PRAGMA secure_delete=ON")
        with after:
            for i,c in sorted(replacements.items()):
                approved_fields(k,i,c,original[i])
                require(after.execute("UPDATE place SET "+",".join(f"{f}=?" for f in c)+" WHERE id=?",(*c.values(),i)).rowcount==1,"Update failed")
            require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",(str(version),str(entry["version"]))).rowcount==1,"Version update failed")
        integrity(after);verify_logical(before,after,replacements,version,k)
        actual=rows(after); require(actual=={i:dict(r,**replacements.get(i,{})) for i,r in original.items()},"Unexpected place change")
        regressions=[]
        for i,(r,change,_) in sorted(group.items()):
            points=[(r["latitude"],r["longitude"])]
            if "latitude" in change:points.append((change["latitude"],change["longitude"]))
            for y,x in points:
                w=winning_id(before,y,x)
                require(w==winning_id(after,y,x),"Lookup winner changed")
                prior=lookup(old,y,x).strip();result=lookup(db,y,x).strip()
                require(result==expected_lookup(prior,w,actual),"Unexpected lookup result")
                regressions.append({"id":i,"latitude":y,"longitude":x,"winnerId":w,"before":prior,"after":result})
        geom_count=before.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0]
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                    "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
    arc=dest/f"{k}.db.gz";gzip_deterministic(db,arc)
    require(gzip_matches(db,arc),"Gzip round trip failed")
    new=dict(entry,version=version,sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
    old.unlink();db.unlink()
    return new,{"sourceEntry":entry,"entry":new,"records":len(original),"changedRecords":len(group),
                "removedRecords":0,"geometryRows":geom_count,"allOtherRowsSchemaGeometryAndRTreeUnchanged":True,
                "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"coordinateRegressions":regressions}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("release-dir","prior-candidate-dir","reference-review","coverage-report","soi-states","output-dir"):
        p.add_argument("--"+a,type=Path,required=True)
    a=p.parse_args();prior=a.prior_candidate_dir
    mp=prior/"manifest.json";bp=a.release_dir/"manifest.json";pq=prior/"publication-review.json";dp=prior/"targeted-dispositions.json"
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    require(tuple(map(sha256,(mp,bp,pq,dp,a.reference_review,a.coverage_report,a.soi_states)))==
            (SEMANTIC,PREDECESSOR,SEMANTIC_QA,DISPOSITIONS,REFERENCE_QA,COVERAGE,SOI_HASH),"Wrong pinned input")
    ref=read(a.reference_review);disps=read(dp);cov=read(a.coverage_report)
    groups,by,ds=group_plan(ref,disps)
    require(not cov["referenceErrors"] and set(cov["representativeExceptions"])==set(REP_IDS),"Incomplete representative evidence")
    manifest=read(mp);base={e["id"]:e for e in read(bp)["packs"]};old={e["id"]:e for e in manifest["packs"]}
    already={k for k in old if old[k]!=base[k]}
    require(len(old)==len(base)==36 and len(already)==25 and already==set(read(pq)["changedPackIds"]),"Wrong prior bundle")
    from review_india_targeted_admin_coverage import dh_reference
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    from review_india_residual_removal_safety import Pack
    features=feature_list(a.soi_states)
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".membership-") as tmp:
        root=Path(tmp);dest=root/"candidate";dest.mkdir()
        for k in sorted(set(REP_IDS)|{"GJ"}):
            source=a.prior_candidate_dir if k in already else a.release_dir
            with ExitStack() as stack:
                pack=Pack(stack,root,source,old[k])
                if k=="GJ": groups[k].update(typo_plan(pack,by,ds))
                else:
                    reference=dh_reference(features)[0] if k=="DH" else reference_for(features,old[k]["name"])
                    groups[k].update(rep_plan(pack,cov,by,ds,reference))
        final=already|set(groups);updates={};qa={}
        for k in sorted(final):
            source=(a.prior_candidate_dir if k in already else a.release_dir)/f"{k}.db.gz"
            verify_archive(source,old[k])
            if k in groups:
                updates[k],qa[k]=stage_one(k,source,old[k],base[k],groups[k],root,dest)
                print(f"PASS {k}: {len(groups[k])} reviewed rows; no removals or geometry changes",flush=True)
            else:shutil.copyfile(source,dest/source.name);updates[k]=old[k]
        manifest["packs"]=[updates.get(e["id"],e) for e in manifest["packs"]]
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        changes=[{"packId":k,"original":r,"changes":c,"reasons":why} for k,vs in sorted(groups.items()) for i,(r,c,why) in sorted(vs.items())]
        write(dest/"membership-representative-changes.json",changes)
        # Retain all prior findings, including reference conflicts: membership correction is not a boundary repair.
        done={(z["packId"],z["original"]["id"]):z for z in changes}
        for d in disps:
            z=done.get((d["packId"],d["record"]["id"]))
            if z:
                d["followupChanges"]=z["changes"]
                d["followupReasons"]=z["reasons"]
                d["followupStatus"]=("administrative_representative_corrected" if "latitude" in z["changes"] else
                  "exact_typo_corrected" if z["packId"]=="GJ" else "membership_corrected_geometry_unchanged")
        write(dest/"targeted-dispositions.json",disps)
        result={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":SEMANTIC,
                "priorQASha256":SEMANTIC_QA,"referenceReviewSha256":REFERENCE_QA,"coverageReportSha256":COVERAGE,
                "soiReferenceSha256":SOI_HASH,"candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(final),"unchangedPackCount":36-len(final),"followupChangedPackIds":sorted(groups),
                "followupChangedRecords":len(changes),"membershipCorrectedRecords":30,"adminRepresentativeCorrections":5,
                "exactTypoCorrectedRecords":len(groups["GJ"]),"removedRecords":0,"settlementCoordinatesUnchanged":True,
                "allGeometryAndRTreeUnchanged":True,"changesSha256":sha256(dest/"membership-representative-changes.json"),
                "dispositionsSha256":sha256(dest/"targeted-dispositions.json"),"referenceSources":SOURCES,
                "packQA":qa,"entries":updates,"reviewOnly":True,"releasePublished":False,"releaseReady":False,
                "note":"Membership and exact spelling only, plus administrative representatives. Older reference overlaps and uncovered areas remain; no boundary or settlement coordinate change."}
        write(dest/"publication-review.json",result)
        dest.rename(a.output_dir)
    print(json.dumps({k:v for k,v in result.items() if k not in ("entries","packQA")},indent=2,ensure_ascii=False))
if __name__=="__main__":main()

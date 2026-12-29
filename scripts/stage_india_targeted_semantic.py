#!/usr/bin/env python3
"""Stage only explicitly reviewed Indian display and membership corrections."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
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
from stage_india_targeted_formatting import (PREDECESSOR, CANDIDATE, EVIDENCE, FLAGS,
    clean_name, read, write, verify_archive)
from review_india_targeted_names_hierarchy import admin_key, key
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import SETTLEMENT_TYPES

FORMAT_MANIFEST = "4ad32a43f2c9c09ff83c2938a2f58bf1a0379d5e9571eafb4f3c2e4a80610286"
FORMAT_QA = "f7fa66b69d8f39d208a1b4de391e0c670bdfac0688b84e7b75468f061bff7d24"
REFERENCE_QA = "7a126ac5aed6c6fe8e95030a0f65d23c97f9642c0b5a22e8aa7753cb3f8ab89f"
FALLBACKS = {
    "AP": [10669,34882], "HP":[13337], "MH":[3632,32540,32570,32571,32572],
    "ML":[122,128,149,185], "OD":[5945], "PB":[3259], "RJ":[13908],
    "TS":[*range(14665,14675),14920], "UP":[4958],
}
GENERIC = {"hamlet","village","railway station","none","city","---","locality"}
# Exact IDs only: postal/address contamination or a locally verified alternate name.
NAMES = {
    ("AP",36399):("Thondur","LGD village 595968; local reference; nearby same-name OSM node 134.4 m (not asserted identical)."),
    ("AP",36422):("Radhakrishna Nagar రాధాకృష్ణ నగర్","Original bilingual label retained before address; exact-coordinate OSM 14056063927 now Radhakrishna Nagar."),
    ("AS",902):("Rājgarh","Exact OSM node 12101473809, name:en Rajgarh, source:name SOI; retain diacritic."),
    ("ML",148):("Mawkdok","Exact node 5355287501 name:en and name:hi Mawkdok; state government village list."),
    ("TN",21692):("Sengalmedu","Exact address node; TNPSC document confirms locality and Dharmapuri PIN 635205."),
    ("TS",15046):("Kodair","Exact address node, LGD village 576156 and local reference."),
    ("WB",4828):("Narayanpur","LGD village 319781, Bhatar, retained village ring."),
    ("WB",4829):("Kumarun","Exact source way and Bhatar location; West Bengal polling station list and PHED village list."),
    ("WB",4830):("Bamunara","LGD village 319783, Bhatar, retained village ring."),
    ("WB",4831):("Amarun","LGD village 319855, Bhatar, retained village ring; no exact current OSM identity recovered."),
}
# Village membership, NOT geometry edits. Keep established district aliases and
# use the locally matching LGD subdistrict spelling unless existing pack suffix
# is required for consistency. Homonyms in different subdistricts are held if
# existing assignment is also supported by the roster.
HIERARCHY = {}
def membership(pack, ids, fields, reason):
    for i in ids:
        HIERARCHY[pack,i]=(fields,reason)
membership("AP",[1876,1920,1921,1969,3080,10798],{"district":"Krishna"},
           "LGD village membership, Bapulapadu reference, stored Krishna polygon and current Krishna district official village list.")
membership("AP",[3762],{"district":"Krishna"},
           "Bapulapadu field, independent LGD Bapulapadu spatial reference and stored parent Bapulapadu all agree; official mandal belongs to Krishna. Settlement roster name not recovered.")
membership("AP",[23837],{"sub_district":"Dumbriguda"},"LGD village 583930 and both stored and reference subdistrict; distinguish other Borrapalem in Ananthagiri.")
membership("GJ",[1113,1114,1581,3000],{"sub_district":"Jamnagar Rural"},"LGD village identities and unique rural reference resolve city/rural overlap; no polygon changes.")
membership("JH",[6207],{"sub_district":"Pathna"},"Local LGD village 359381 and stored/reference Pathna agree; retain Sahibganj district spelling.")
membership("KA",[17876,17878],{"sub_district":"Malavalli taluk"},"LGD village 614682/614681, Mandya, Malavalli reference and stored Malavalli polygon.")
membership("MH",[7715],{"sub_district":"Amgaon Taluka"},"LGD village 537966 and Amgaon reference/containing polygon agree.")
membership("MH",[22140],{"sub_district":"Vaijapur"},"LGD village 549043 and Vaijapur reference/containing polygon; retain current Chhatrapati Sambhajinagar district name.")
membership("MP",[8788,8799],{"district":"Bhind","sub_district":"Lahar Tahsil"},"LGD villages 453610/453615; Lahar reference and stored Bhind/Lahar polygons.")
membership("MN",[1200],{"district":"Kangpokpi","sub_district":"Kangchup Geljang Subdivision"},"Exact source node 13151850441 county Kangpokpi; LGD village 268801 in Kangchup Geljang; actual containing polygons corroborate; older spatial reference Saitu-Gamphazol retained as conflict, not rewritten.")
membership("OD",[3666],{"sub_district":"Bargarh"},"LGD village 380635 and Bargarh reference and actual subdistrict; stored Bargarh Sadar is descriptive alias.")
membership("RJ",[16560],{"district":"Bhilwara"},"LGD village 95320, Kareda reference and actual Kareda/Bhilwara polygons.")
membership("TN",[4920],{"district":"Pudukkottai","sub_district":"Viralimalai"},"LGD village 639209, unique spatial reference and district official Komangalam village panchayat list; existing Illuppur ring is not changed.")
membership("WB",[3654],{"sub_district":"Diamond Harbour - I"},"LGD village 334348 and both stored/reference subdistrict agree.")
SOURCES = [
    "https://lgdirectory.gov.in/downloadDirectory.do",
    "https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data",
    "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts",
    "https://overpass-api.de/api/interpreter",
    "https://krishna.ap.gov.in/new_villages/",
    "https://krishna.ap.gov.in/about_district/administrative-setup/new_mandals/",
    "https://megbiodiversity.nic.in/sites/default/files/east-khasi-hills.pdf",
    "https://mbda.gov.in/sites/default/files/updated-draftvdv-advbatch-iv-khasi-jaintia-region.pdf",
    "https://tnpsc.gov.in/Document/BulletinEnglish/CESE_OTD130.pdf",
    "https://cdn.s3waas.gov.in/s3cf67355a3333e6e143439161adc2d82e/uploads/2021/08/2021082345.pdf#page=10",
    "https://maps.wbphed.gov.in/house_hold-2020/swajal-gp-school-awc/s-335",
    "https://pudukkottai.nic.in/viralimalai-block/",
    "https://tnrd.tn.gov.in/databases/dist_blk_vill_hab_new.pdf",
    "https://www.eci.gov.in/",
]
DIST_ALIAS = {"spsrnellore":"sripottisriramulunellore",
              "aurangabad":"chhatrapatisambhajinagar",
              "sahebganj":"sahibganj",
              "24paraganassouth":"south24parganas",
              "gondia":"gondiya"}
def district_key(s):
    k=admin_key(s); return DIST_ALIAS.get(k,k)

def format_row(q):
    r=dict(q["record"])
    if FLAGS.intersection(q["flags"].get("nameReview",[])):
        r["name"]=clean_name(r["name"])
    return r

def fallback(q):
    r=q["record"]
    require(r["name"].casefold() in GENERIC and not q["ownedGeometryIds"], "Not an approved placeholder point")
    exact=[e for e in q["osm"]["exactNameMatches"] if e["type"]=="node" and e["distanceMetres"]==0
           and e["tags"].get("name")==r["name"]]
    require(len(exact)==1,"Exact placeholder node not recovered")
    require(not any(v.casefold() not in GENERIC|{"शहर"} for k,v in exact[0]["tags"].items()
                    if k=="alt_name" or k.startswith("name:") and not k.startswith("name:source")),
            "Potential actual local name; stop")
    ref=q["referenceSubdistricts"]
    d=r["district"]
    require(len(ref)==1 and district_key(ref[0]["district"])==district_key(d) and
            any(a["admin_level"]=="5" and district_key(a["name"])==district_key(d)
                for a in q["actualContainingAdminRecords"]),"District fallback lacks independent support")
    return "Administrative area: "+d+("" if d.lower().endswith(" district") else " district")

def plan(report):
    require(report["sourceManifestSha256"]==CANDIDATE and report["evidenceSha256"]==EVIDENCE and
            report["rowCount"]==755 and report["osmReviewedCount"]==128 and not report["osmErrors"] and
            report["reviewOnly"] and not report["databaseModified"],"Wrong source review")
    by={(q["packId"],q["record"]["id"]):q for q in report["records"]}
    require(len(by)==755,"Duplicate evidence")
    groups=defaultdict(dict)
    for k,i in sorted({(k,i) for k,ids in FALLBACKS.items() for i in ids}|set(NAMES)|set(HIERARCHY)):
        q=by[k,i]; r=format_row(q); changes={}; reasons=[]
        require(r["place_type"] in SETTLEMENT_TYPES and r["state_code"]=="IN-"+k and q["insideActualStateGate"],"Not an in-pack settlement")
        if i in FALLBACKS.get(k,[]):
            changes["name"]=fallback(q); reasons.append("Exact generic source node with no verified proper local name; district display fallback, not a settlement name.")
        if (k,i) in NAMES:
            n,why=NAMES[k,i]; changes["name"]=n; reasons.append(why)
        if (k,i) in HIERARCHY:
            v,why=HIERARCHY[k,i];changes.update(v);reasons.append(why)
        require(all(r[f]!=v for f,v in changes.items()),"No-op field")
        groups[k][i]=(r,changes,reasons)
    require(sum(map(len,groups.values()))==61 and len(groups)==17,"Semantic scope differs")
    return groups

def verify_logical(before,after,replacements,version):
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
                    require(field in {"name","district","sub_district"},"Unapproved field")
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
                require(set(c)<={"name","district","sub_district"},"Unapproved field")
                require(after.execute("UPDATE place SET "+",".join(f"{f}=?" for f in c)+" WHERE id=?",(*c.values(),i)).rowcount==1,"Update failed")
            require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",(str(version),str(entry["version"]))).rowcount==1,"Version update failed")
        integrity(after);verify_logical(before,after,replacements,version)
        actual=rows(after); require(actual=={i:dict(r,**replacements.get(i,{})) for i,r in original.items()},"Unexpected place change")
        regressions=[]
        for i,(r,change,_) in sorted(group.items()):
            y,x=r["latitude"],r["longitude"];w=winning_id(before,y,x)
            require(w is not None and w==winning_id(after,y,x),"Lookup winner changed")
            prior=lookup(old,y,x).strip();result=lookup(db,y,x).strip()
            require(result==expected_lookup(prior,w,actual),"Unexpected lookup result")
            regressions.append({"id":i,"winnerId":w,"before":prior,"after":result})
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

def dispositions(report,groups):
    out=[]
    for q in report["records"]:
        k=q["packId"];r=q["record"];i=r["id"]; flags=q["flags"]; n=flags.get("nameReview",[]);h=flags.get("hierarchyReview",[])
        status={}; changes=groups.get(k,{}).get(i)
        if n:
            if (k,i) in NAMES or i in FALLBACKS.get(k,[]):status["name"]="corrected"
            elif "possible_foreign_label:name" in n and r["name"].startswith("China "):status["name"]="retain_local_Indian_name_not_country_reference"
            elif "previous_foreign_name_candidate:name" in n:status["name"]="retain_local_same_name_not_foreign_identity"
            elif k=="KA" and r["name"].startswith("Camp"):status["name"]="retain_local_named_camp"
            elif k=="AP" and i in {6942,35793,35883,35984}:status["name"]="formatting_corrected_opaque_suffix_unresolved"
            elif set(n)<=FLAGS:status["name"]="formatting_corrected"
            elif "legacy_name_candidate:sub_district" in n or "legacy_name_candidate:name" in n:status["name"]="retain_source_alias_pending_official_identity_review"
            else:status["name"]="unresolved_name_identity_preserved"
        if any("polygon" in f for f in h):
            refs=q.get("referenceSubdistricts",[])
            if (k,i) in HIERARCHY:
                status["spatialHierarchy"]="membership_corrected_boundary_unchanged"
            elif len(refs)!=1:
                status["spatialHierarchy"]="no_unique_reference_preserved"
            else:
                d=district_key(refs[0]["district"])==district_key(r["district"])
                sub=admin_key(refs[0]["subdistrict"])==admin_key(r["sub_district"])
                status["spatialHierarchy"]=("both_fields_agree_reference_overlap_preserved" if d and sub else
                   "district_agrees_subdistrict_reference_differs" if d else
                   "subdistrict_agrees_district_reference_differs" if sub else "both_reference_fields_differ")
        if {"unexpected_admin_level","settlement_has_admin_level"}.intersection(h):
            status["adminMetadata"]="role_flag_not_automatic_error_requires_owner_review"
        if flags.get("coverageReview"):status["coverage"]="representative_coverage_requires_review"
        if q["isCoincidentGroupMember"]:status["coincidence"]="preserved_no_removal_authorized"
        out.append({"packId":k,"record":r,"flags":flags,"dispositions":status,"changes":changes[1] if changes else {},
                    "reasons":changes[2] if changes else []})
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("release-dir","prior-candidate-dir","reference-review","output-dir"):p.add_argument("--"+a,type=Path,required=True)
    a=p.parse_args();mp=a.prior_candidate_dir/"manifest.json";bp=a.release_dir/"manifest.json";pq=a.prior_candidate_dir/"publication-review.json"
    require(not a.output_dir.exists(),"Choose fresh output directory")
    require((sha256(mp),sha256(bp),sha256(pq),sha256(a.reference_review))==(FORMAT_MANIFEST,PREDECESSOR,FORMAT_QA,REFERENCE_QA),"Wrong pinned inputs")
    report=read(a.reference_review);groups=plan(report); prior=read(pq)
    manifest=read(mp);base={e["id"]:e for e in read(bp)["packs"]};old={e["id"]:e for e in manifest["packs"]}
    already={k for k in old if old[k]!=base[k]}
    require(len(old)==len(base)==36 and already==set(prior["changedPackIds"]) and len(already)==21,"Wrong prior cumulative bundle")
    final=already|set(groups)
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output_dir.parent,prefix=".semantic-") as temp:
        root=Path(temp);dest=root/"candidate";dest.mkdir();updates={};qa={}
        for k in sorted(final):
            source=(a.prior_candidate_dir if k in already else a.release_dir)/f"{k}.db.gz"
            verify_archive(source,old[k])
            if k in groups:
                updates[k],qa[k]=stage_one(k,source,old[k],base[k],groups[k],root,dest)
                print(f"PASS {k}: {len(groups[k])} reviewed records; no removals or geometry edits",flush=True)
            else:shutil.copyfile(source,dest/source.name);updates[k]=old[k]
        manifest["packs"]=[updates.get(e["id"],e) for e in manifest["packs"]]
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        write(dest/"semantic-changes.json",[{"packId":k,"original":r,"changes":c,"reasons":why}
              for k,vs in sorted(groups.items()) for i,(r,c,why) in sorted(vs.items())])
        disp=dispositions(report,groups);write(dest/"targeted-dispositions.json",disp)
        cnt=Counter(f"{f}:{v}" for d in disp for f,v in d["dispositions"].items())
        write(dest/"publication-review.json",result:={"sourceManifestSha256":PREDECESSOR,"priorCandidateManifestSha256":FORMAT_MANIFEST,
              "priorQASha256":FORMAT_QA,"referenceReviewSha256":REFERENCE_QA,"candidateManifestSha256":sha256(dest/"manifest.json"),
              "changedPackIds":sorted(final),"unchangedPackCount":36-len(final),"semanticChangedPackIds":sorted(groups),
              "semanticChangedRecords":sum(map(len,groups.values())),"nameFallbacks":sum(map(len,FALLBACKS.values())),
              "verifiedNameChanges":len(NAMES),"membershipChangedRecords":len(HIERARCHY),"semanticRemovedRecords":0,
              "semanticChangesSha256":sha256(dest/"semantic-changes.json"),"dispositionsSha256":sha256(dest/"targeted-dispositions.json"),
              "dispositionCounts":dict(cnt),"referenceSources":SOURCES,"semanticPackQA":qa,"entries":updates,
              "reviewOnly":True,"releasePublished":False,"releaseReady":False,
              "note":"Exact evidence-backed field changes only. Unresolved owner, hierarchy, name and coverage findings remain explicitly listed; no boundary or coordinate changes."})
        dest.rename(a.output_dir)
    print(json.dumps({k:v for k,v in result.items() if k not in ("entries","semanticPackQA")},indent=2,ensure_ascii=False))

if __name__=="__main__":main()

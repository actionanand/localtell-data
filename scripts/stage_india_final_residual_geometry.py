#!/usr/bin/env python3
"""Resolve only the five reviewed residual invalid rings, with no settlement loss.

Cross-state level-6 objects have independently identified true owners in the
neighbor pack. Genuine Baladiya/Chorasi retain coverage, names and coordinates.
Only five Rajasthan settlement subdistrict fields may change.
"""
import argparse
from contextlib import ExitStack,closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require,integrity
from build_geographic_pack import bbox
from review_india_admin_source_ways import read,write,ring_fingerprint
from review_india_residual_removal_safety import Pack,MANIFEST,REPORT,SOI,verify_items,parity_area
from review_india_final_residual_hierarchy import (DISTRICTS,SOURCE_CODES,key,admin_key,code,roster,load_boundaries,owner_review)
from stage_india_residual_special_topology import SPECIAL,continuity_checks,ring_hits
from stage_india_residual_numeric_topology import parts,exact_angular_area,MAX_SCALE,LIMIT
from stage_india_admin_open_ways import geometry_inventory
from stage_india_residual_source_rings import actual_owner_hits
from stage_uttarakhand_final_names import rows,table,SCHEMA,SHADOWS,winning_id
from state_tools import sha256,gzip_deterministic,gzip_matches
from test_locality_lookup import contains,parse_ring,SETTLEMENT_TYPES

PRIOR="10e796e484b14dad1ad4a5c4abfd3bac6d34ba7d097b5679c07a54f0b8f7baa2"
PRIOR_QA="c92df110b90137a1b620441680599ed347b5a9ef084557e2517321a1265ecb92"
LGD_REVIEW="9aee8c22cc7bbbc2217b9a3807078be0cc2b951cf2ae83d8d544cfbdbf79f4ee"
BALADIYA_REVIEW="7bd757876cb9ce4934762b17f8c7c475247fa7312eb567212324d531f0cc289a"
# owner id -> (invalid geometry, exact name, parent district, actual other pack, LGD code, local alternative owner)
REMOVE={
 "CG":{5203:(212,"Raidih","Jashpur","JH","2716",5118)},
 "RJ":{36704:(438,"Chachaura Tahsil","Jhalawar","MP","3683",36629),
       36763:(498,"Neemuch Nagar Tehsil","Pratapgarh","MP","7035",36562)},
}
REPAIR={3605:(121,"બળધિયા (Baladiya)","village",None,{121}),
        3992:(663,"Chorasi Taluka","administrative_boundary","6",{662,663,664})}
# settlement id -> (old field, new field, exact stable LGD village code or None,
# local subdistrict code, verified local stored admin id, name)
ASSIGN={
 20115:("Chachaura Tahsil","Manoharthana Tehsil","104814","681",36629,"Semlihat"),
 20116:("Chachaura Tahsil","Manoharthana Tehsil","104813","681",36629,"Maharajpura"),
 20117:("Chachaura Tahsil","Manoharthana Tehsil","104812","681",36629,"Kanwa"),
 20120:("Chachaura Tahsil","Manoharthana Tehsil",None,"681",36629,"Ghorakhera Ka Pura"),
 22466:("Neemuch Nagar Tehsil","Chhoti Sadri Tehsil","108365","698",36562,"Achari"),
}
EXPECTED={"CG":1,"GJ":2,"RJ":2}


def actual_review_matches(actual,prior):
    """Allow the previously repaired GJ state shape to differ, not identities."""
    for field in ("record","geometryIds","invalidGeometryIds","sourceLGDSubdistrictCode",
        "sourceLGDIdentities","sourceBoundaryAttributes","localNamedSubdistrictCodeMatches",
        "localOfficialSubdistrictOverlaps","retainedStoredSubdistricts","affectedRecords"):
        require(actual[field]==prior[field],f"Fresh LGD/stored evidence differs: {field}")


def foreign_plan(p,neighbor,i,spec,review,refs,home):
    from shapely.geometry import Point
    from shapely.ops import unary_union
    from review_india_cross_state_districts import area_km2
    gid,name,district,other,lgdcode,localid=spec;r=p.rows[i]
    require(r["name"]==name and r["place_type"]=="administrative_boundary" and r["admin_level"]=="6"
            and r["district"]==district and r["state_code"]=="IN-"+p.code and set(p.raw[i])=={gid},
            "Wrong foreign administrative object")
    identity=review["sourceLGDIdentities"]
    require(len(identity)==1 and key(identity[0][0])==key(neighbor.name)
            and admin_key(identity[0][2])==admin_key(name) and code(identity[0][3])==lgdcode
            and not review["localNamedSubdistrictCodeMatches"],"Foreign LGD identity not verified")
    require(other==neighbor.code and lgdcode in refs,"No foreign reference")
    candidates=[v for v in neighbor.rows.values() if v["place_type"]=="administrative_boundary" and
        v["admin_level"]=="6" and admin_key(v["name"])==admin_key(name) and
        admin_key(v["district"])==admin_key(identity[0][1]) and v["state_code"]=="IN-"+other]
    require(len(candidates)==1,"No unique correct neighboring pack owner")
    counterpart=candidates[0];cid=counterpart["id"]
    invalid=geometry_inventory(neighbor.conn,neighbor.rows)[1]
    require(neighbor.raw.get(cid) and not set(neighbor.raw[cid])&invalid,"Correct neighboring polygon is missing/invalid")
    stored=neighbor.area({cid});ref=refs[lgdcode]
    require(stored.is_valid and ref.is_valid and area_km2(stored.intersection(ref))/area_km2(ref)>=.90,
            "Correct neighboring owner poorly matches LGD boundary")
    local=p.rows[localid]
    require(local["place_type"]=="administrative_boundary" and local["admin_level"]=="6"
            and local["district"]==district and local["state_code"]=="IN-"+p.code and p.raw.get(localid)
            and not set(p.raw[localid])&geometry_inventory(p.conn,p.rows)[1],
            "Missing valid local alternative owner")
    region=p.area({i});homearea=region.intersection(home[p.code])
    localrefs=[v["code"] for v in review["localOfficialSubdistrictOverlaps"]]
    require(len(localrefs)==1 and admin_key(review["localOfficialSubdistrictOverlaps"][0]["attributes"][0]["subdistrict"])==
            admin_key(local["name"]),"Home area has no corroborated local subdistrict")
    localshape=refs[localrefs[0]]
    # The invalid object cannot be legitimate local coverage, but ensure
    # essentially all its home-state area has an independently named local
    # reference. A small reference mismatch is logged, never filled.
    unreferenced=area_km2(homearea.difference(localshape))
    require(unreferenced<=.01,"Significant home area lacks corroborating local reference")
    others={v["id"] for v in review["retainedStoredSubdistricts"]}
    require(localid in others and others<=p.admin-{i},"Missing retained administrative coverage")
    retained=unary_union([p.area({j}) for j in others])
    existing_gap=area_km2(homearea.difference(retained))
    affected=review["affectedRecords"]
    expected={j for j,v in ASSIGN.items() if v[0]==name} if p.code=="RJ" else set()
    require({v["record"]["id"] for v in affected}==expected,"Unaudited affected record")
    for a in affected:
        z=a["record"];j=z["id"];old,new,vc,sc,lid,n=ASSIGN[j]
        require(p.rows[j]==z and z["name"]==n and z["sub_district"]==old
                and z["place_type"] in SETTLEMENT_TYPES and new==local["name"] and lid==localid
                and a["assignedToQuestionedOwner"] and a["insideQuestionedOwner"]
                and a["containingSOIStates"]==[p.code] and
                [v["code"] for v in a["containingReferenceSubdistricts"]]==[sc]
                and local in a["containingStoredAdminRecords"],"Local membership not established")
        y,x=z["latitude"],z["longitude"]
        require(actual_owner_hits(p.conn,localid,y,x) and localshape.covers(Point(x,y))
                and home[p.code].covers(Point(x,y)),"Actual local geometry/reference disagrees")
        matches=a["exactLGDMatches"]
        if vc is not None:
            require(len(matches)==1 and code(matches[0]["village_code"])==vc
                    and code(matches[0]["subdistrict_code"])==sc
                    and admin_key(matches[0]["subdistrict_name"])==admin_key(new),"Exact LGD village identity differs")
        else:
            # Ghorakhera Ka Pura: no exact roster identity; no fuzzy renaming.
            # Only geographic membership, from both independent local LGD
            # boundary and retained client geometry, is used.
            require(j==20120 and not matches,"Unexpected spatial-only correction")
    return {"removedRecord":r,"geometryId":gid,"sourceLGDIdentity":identity[0],
            "correctNeighborOwner":counterpart,"correctNeighborGeometryIds":sorted(neighbor.raw[cid]),
            "correctNeighborSourceOverlapKm2":area_km2(stored.intersection(ref)),
            "correctNeighborReferenceKm2":area_km2(ref),"localAlternative":local,
            "oldParityAreaKm2":area_km2(region),"oldHomeAreaKm2":area_km2(homearea),
            "homeAreaWithoutLocalReferenceKm2":unreferenced,
            "preexistingHomeAreaWithoutRetainedSubdistrictGeometryKm2":existing_gap,
            "affectedRecords":affected,"settlementAssignments":sorted(expected)}


def genuine_plan(p,i,review,refs,baladiya_review):
    from shapely.geometry import Point
    gid,name,typ,level,owned=REPAIR[i];r=p.rows[i]
    require((r["name"],r["place_type"],r["admin_level"],r["state_code"])==(name,typ,level,"IN-GJ")
            and set(p.raw[i])==owned,"Wrong genuine owner")
    require(review["invalidGeometryIds"]==[gid],"Wrong invalid geometry")
    if i==3605:
        [a]=review["affectedRecords"];[lgd]=a["exactLGDMatches"]
        require(a["record"]==r and code(lgd["village_code"])=="506907" and code(lgd["subdistrict_code"])=="3726"
                and a["containingSOIStates"]==["GJ"] and [v["code"] for v in a["containingReferenceSubdistricts"]]==["3726"]
                and refs["3726"].covers(Point(r["longitude"],r["latitude"])),"Baladiya identity unconfirmed")
        b=verify_baladiya(p,baladiya_review)
        source={"identityLGDCode":"506907","localSubdistrictCode":"3726",
                "reviewedSameDisplayOverlap":b["overlappingVillageRings"],
                "reviewedLookupWinnerChanges":b["lookupWinnerChanges"],
                "overlapReviewSha256":BALADIYA_REVIEW,"sourceGeometryNotIndependentlyVerified":True}
    else:
        require(review["sourceLGDIdentities"]==[["Gujarat","Surat","Chorasi","3938"]]
                and review["localNamedSubdistrictCodeMatches"]==["3938"] and len(review["affectedRecords"])==7
                and review["sourceReferenceOverlapKm2"]/review["sourceReferenceAreaKm2"]>=.90,
                "Genuine Chorasi relation identity not corroborated")
        source={"identityLGDCode":"3938","referenceAreaKm2":review["sourceReferenceAreaKm2"],
                 "referenceOverlapKm2":review["sourceReferenceOverlapKm2"],"retainedOtherGeometryIds":[662,664],
                 "sourceExtentDisagreementsRemain":True,"affectedRecords":review["affectedRecords"]}
    raws,evidence=parts(p.rings[gid][1])
    return gid,raws,dict(evidence,record=r,geometryId=gid,sourceEvidence=source,originalRingSha256=ring_fingerprint(p.raw[i][gid]))


def apply(before,after,pack,repairs,removals,assign,version,new_version):
    old=rows(before);expected=dict(old);geoms={g:(i,raw) for g,i,raw in table(before,"place_geometry")}
    original_ids=set(geoms);new_ids=set();deleted=set();replaced=set();next_id=max(original_ids,default=0)+1;mapping={}
    require(set(removals)==set(REMOVE.get(pack,{})) and set(assign)==(set(ASSIGN) if pack=="RJ" else set())
            and set(repairs)==({121,663} if pack=="GJ" else set()),"Wrong exact stage scope")
    for i,gid in removals.items():
        spec=REMOVE[pack][i];r=old[i]
        require(gid==spec[0] and r["name"]==spec[1] and r["district"]==spec[2] and r["state_code"]=="IN-"+pack
                and r["place_type"]=="administrative_boundary" and r["admin_level"]=="6"
                and {g for g,(j,_) in geoms.items() if j==i}=={gid},"Unapproved removal")
    for i,new in assign.items():
        spec=ASSIGN[i];require(old[i]["sub_district"]==spec[0] and new==spec[1] and old[i]["name"]==spec[-1]
                and old[i]["place_type"] in SETTLEMENT_TYPES and old[i]["state_code"]=="IN-RJ","Unapproved hierarchy change")
    for gid,(i,raws) in repairs.items():
        spec=REPAIR[i];r=old[i]
        require(gid==spec[0] and (r["name"],r["place_type"],r["admin_level"],r["state_code"])==
                (spec[1],spec[2],spec[3],"IN-GJ") and {g for g,(j,_) in geoms.items() if j==i}==spec[4]
                and raws,"Unapproved geometry replacement")
    after.execute("PRAGMA foreign_keys=ON");after.execute("PRAGMA secure_delete=ON")
    with after:
        for i,gid in sorted(removals.items()):
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Missing RTree")
            require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(gid,i)).rowcount==1,"Missing ring")
            require(after.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Missing foreign administrative row")
            expected.pop(i);geoms.pop(gid);deleted.add(gid)
        for i,new in sorted(assign.items()):
            require(after.execute("UPDATE place SET sub_district=? WHERE id=? AND sub_district=?",(new,i,ASSIGN[i][0])).rowcount==1,
                    "Hierarchy changed before update")
            expected[i]=dict(expected[i],sub_district=new)
        for gid,(i,raws) in sorted(repairs.items()):
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Missing RTree")
            require(after.execute("UPDATE place_geometry SET geometry=? WHERE id=? AND place_id=?",(raws[0],gid,i)).rowcount==1,"Missing ring")
            mapping[gid]=[];replaced.add(gid)
            for j,raw in enumerate(raws):
                g=gid if j==0 else next_id
                if j:
                    next_id+=1;new_ids.add(g);after.execute("INSERT INTO place_geometry VALUES (?,?,?)",(g,i,raw))
                after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(g,*bbox(parse_ring(raw))))
                mapping[gid].append(g);geoms[g]=(i,raw)
        require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
                (str(new_version),str(version))).rowcount==1,"Version mismatch")
    integrity(after)
    require(rows(after)==expected and before.execute(SCHEMA).fetchall()==after.execute(SCHEMA).fetchall(),"Unrelated row or schema change")
    require(table(after,"place_geometry")==[(g,*v) for g,v in sorted(geoms.items())],"Unrelated geometry changed")
    a={v[0]:v[1:] for v in table(after,"place_geometry_rtree")};b={v[0]:v[1:] for v in table(before,"place_geometry_rtree")}
    require(a.keys()==geoms.keys() and {g:v for g,v in a.items() if g not in replaced|new_ids}==
            {g:v for g,v in b.items() if g not in replaced|deleted},"Unrelated RTree changed")
    for g in replaced|new_ids:
        lo,hi,west,east=bbox(parse_ring(geoms[g][1]));u,v,w,z=a[g]
        require(u<=lo<=hi<=v and w<=west<=east<=z and
                all(abs(x-y)<.0001 for x,y in zip(a[g],(lo,hi,west,east))),"Bad updated RTree")
    for typ,n,*_ in before.execute(SCHEMA):
        if typ!="table" or n in SHADOWS|{"place","place_geometry","place_geometry_rtree"}:continue
        want=table(before,n)
        if n=="pack_meta":want=[(k,str(new_version) if k=="pack_version" else v) for k,v in want]
        require(want==table(after,n),f"Other table changed: {n}")
    return mapping


def same_display_switch(old,new):
    """Only the pinned, direction-specific Baladiya pair may switch IDs."""
    if old is None or new is None or (old["id"],new["id"])!=(3604,3605):
        return False
    if old["name"]!="બળધિયા (Baladiya)" or old["state_code"]!="IN-GJ" or old["place_type"]!="village":
        return False
    ignore={"id","latitude","longitude"}
    return {k:v for k,v in old.items() if k not in ignore}=={k:v for k,v in new.items() if k not in ignore}


def verify_baladiya(p,review,after=None):
    from review_india_baladiya_and_ghora_khera import review_baladiya
    expected=review["baladiya"]
    actual=json.loads(json.dumps(review_baladiya(p,staged=after),ensure_ascii=False))
    require(actual==expected,"Fresh Baladiya overlap/lookup evidence differs")
    require(actual["continuityError"] is None and actual.get("repairPreviewError") is None
            and actual["lookupCoordinatesTested"]==1105 and actual["lookupWinnerChangeCount"]==14
            and actual["positiveAreaOverlapCount"]==actual["relativeRankInversionCount"]==1
            and actual["sourceRingSha256"]=="60be86a215c99dd831b19b222b1ab6edeb764068e0edb2f574c9f42774a92b21",
            "Baladiya repair scope differs")
    [overlap]=actual["overlappingVillageRings"]
    require(overlap["geometryId"]==120 and overlap["geometrySha256"]==
            "634b526ff66e00d19bc72b0344f9897f1a784d82a7400db851a555897b42ed21"
            and 0<overlap["oldOverlapAreaUpperBoundKm2"]<=0.000000546
            and same_display_switch(overlap["competingRecord"],actual["record"]),
            "Not exclusively the approved same-display overlap")
    require(len(actual["lookupWinnerChanges"])==14,"Missing complete winner changes")
    for c in actual["lookupWinnerChanges"]:
        old,new=c["oldWinner"],c["newWinner"]
        require(same_display_switch(old,new) and old==p.rows[3604] and new==p.rows[3605],
                "Unapproved display change")
        y,x=c["latitude"],c["longitude"]
        require(actual_owner_hits(p.conn,3604,y,x),"Original winner not a polygon lookup")
        if after is not None:
            require(actual_owner_hits(after,3605,y,x),"New winner not a polygon lookup")
    return actual


def verify_name_source(review,raw_path):
    osm=review["osm"];require(not review["osmError"] and not review["osmSkipped"] and
        sha256(raw_path)==osm["responseSha256"],"Wrong nearby raw source evidence")
    raw=read(raw_path)
    require(not raw.get("remark") and raw.get("osm3s",{}).get("timestamp_osm_base")==osm["osmBaseTimestamp"],
            "Incomplete nearby source evidence")
    nodes=[v for v in raw["elements"] if v.get("type")=="node" and v.get("id")==8221520041]
    [node]=nodes
    r=review["ghoraKhera"]["target"]
    require(r["id"]==20120 and r["name"]==ASSIGN[20120][-1] and (node["lat"],node["lon"])==
            (r["latitude"],r["longitude"]) and node["tags"]["name"]==r["name"] and node["tags"]["place"]=="village",
            "Ghorakhera name-and-coordinate evidence differs")
    # The local spelling is corroborated by the exact mapped source. Revenue
    # village identity remains separate; no rename or fuzzy code assignment.
    return {"sourceNodeId":node["id"],"sourceTags":node["tags"],"record":r,
            "namePreserved":True,"osmResponseSha256":osm["responseSha256"],
            "osmBaseTimestamp":osm["osmBaseTimestamp"]}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","special-review-dir","prior-candidate-dir","hierarchy-review",
              "soi-states","lgd-boundaries","lgd-parquet","lgd-metadata","baladiya-review","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args();require(not args.output_dir.exists(),"Choose fresh candidate directory")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    mp=args.release_dir/"manifest.json";rp=args.source_review_dir/"india-residual-geometry-review.json"
    sp=args.special_review_dir/"india-residual-special-review.json";pm=args.prior_candidate_dir/"manifest.json"
    pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(mp,rp,sp,pm,pq,args.hierarchy_review,args.soi_states,args.baladiya_review)))==
            (MANIFEST,REPORT,SPECIAL,PRIOR,PRIOR_QA,LGD_REVIEW,SOI,BALADIYA_REVIEW),"Wrong pinned evidence")
    original=read(mp);prior=read(pm);prev=read(pq);review=read(rp);special=read(sp);lgd_report=read(args.hierarchy_review)
    bal_review=read(args.baladiya_review)
    require(bal_review["candidateManifestSha256"]==PRIOR and bal_review["hierarchyReviewSha256"]==LGD_REVIEW,"Wrong follow-up scope")
    name_evidence=verify_name_source(bal_review,args.baladiya_review.parent/"nearby-osm.json")
    base={e["id"]:e for e in original["packs"]};pre={e["id"]:e for e in prior["packs"]}
    changed={k for k in pre if pre[k]!=base[k]}
    require(changed==set(prev["changedPackIds"]) and len(base)==len(pre)==36 and prev["remainingInvalidPolygons"]==5
            and prev["invalidPolygonsEliminatedSinceBaseline"]==70,"Wrong prior disposition")
    targets={(o["packId"],o["record"]["id"]):o for o in special["owners"]}
    reviewed={(o["packId"],o["record"]["id"]):o for o in lgd_report["owners"]}
    require(set(reviewed)=={(k,i) for k,v in REMOVE.items() for i in v}|{("GJ",i) for i in REPAIR},"Wrong review scope")
    originals={(p["packId"],o["placeId"]):o for p in review["packs"] for o in p["candidateOwners"]}
    reports={p["packId"]:p for p in review["packs"]}
    states={key(base[k]["name"]):k for k in DISTRICTS};states["chattisgarh"]="CG"
    lgd=roster(args.lgd_parquet,args.lgd_metadata,states);refs,meta=load_boundaries(args.lgd_boundaries,states,lgd)
    features=feature_list(args.soi_states);home={k:reference_for(features,base[k]["name"]) for k in DISTRICTS}
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".final-residual-",dir=args.output_dir.parent) as temp,ExitStack() as stack:
        root=Path(temp);scratch=root/"before";scratch.mkdir();dest=root/"candidate";dest.mkdir()
        updates={};qa={}
        for k in sorted(changed):
            f=args.prior_candidate_dir/f"{k}.db.gz"
            require(prev["entries"][k]==pre[k] and sha256(f)==pre[k]["sha256"],"Prior archive mismatch")
            shutil.copytree(args.prior_candidate_dir/k,dest/k);shutil.copyfile(f,dest/f.name);updates[k]=pre[k]
        packs={k:Pack(stack,scratch,args.prior_candidate_dir if k in changed else args.release_dir,pre[k])
               for k in ("CG","GJ","RJ","JH","MP")}
        # All five plans must be verified before any database write.
        plans={};evidence={}
        for k in EXPECTED:
            p=packs[k];ids=REPAIR if k=="GJ" else REMOVE[k]
            verify_items(p,reports[k],[originals[k,i] for i in ids],args.source_review_dir)
            require(len(geometry_inventory(p.conn,p.rows)[1])==EXPECTED[k],"Unexpected invalid count")
            repair={};remove={};assign={};proof=[]
            for i in ids:
                print(f"Verifying {k}/{i}: {p.rows[i]['name']}",flush=True)
                fresh=owner_review(p,i,targets[k,i],refs,meta,lgd,home)
                # JSON report canonicalizes tuple identities into arrays.
                fresh=json.loads(json.dumps(fresh,ensure_ascii=False));actual_review_matches(fresh,reviewed[k,i])
                if k=="GJ":
                    gid,raws,ev=genuine_plan(p,i,fresh,refs,bal_review);repair[gid]=(i,raws);proof.append(ev)
                else:
                    spec=REMOVE[k][i];ev=foreign_plan(p,packs[spec[3]],i,spec,fresh,refs,home);remove[i]=spec[0]
                    assign.update({j:ASSIGN[j][1] for j in ev["settlementAssignments"]});proof.append(ev)
                    print(f"  {spec[3]} counterpart {ev['correctNeighborOwner']['id']}; home reference gap {ev['homeAreaWithoutLocalReferenceKm2']} km²; preexisting stored gap {ev['preexistingHomeAreaWithoutRetainedSubdistrictGeometryKm2']} km²",flush=True)
            plans[k]=(repair,remove,assign);evidence[k]=proof
        for k,(repair,remove,assign) in plans.items():
            p=packs[k];db=dest/f"{k}.db";arc=dest/f"{k}.db.gz";shutil.copyfile(scratch/f"{k}.db",db)
            version=pre[k]["version"]+(k not in changed)
            with closing(sqlite3.connect(db)) as after:
                mapping=apply(p.conn,after,k,repair,remove,assign,pre[k]["version"],version)
                now=rows(after);require(not geometry_inventory(after,now)[1],"Residual invalid polygons remain")
                checks=[continuity_checks(p,after,gid,parts) for gid,parts in mapping.items()]
                bal=verify_baladiya(p,bal_review,after) if k=="GJ" else None
                balchecks=bal["lookupCoordinatesTested"] if bal else 0
                reg=[]
                # Only the five reviewed hierarchy fields may affect the
                # displayed result. State gate + all settled rows/shapes
                # except Baladiya partition are identical.
                for i in sorted(assign):
                    r=p.rows[i];y,x=r["latitude"],r["longitude"]
                    require(actual_owner_hits(after,ASSIGN[i][4],y,x),"Local coverage lost")
                    w1,w2=winning_id(p.conn,y,x),winning_id(after,y,x)
                    require(w1==w2,"Affected village coordinate lookup identity changed")
                    reg.append({"id":i,"winnerId":w2,"representativeResolvesToOwnId":w2==i,"name":r["name"],"before":r["sub_district"],"after":now[i]["sub_district"]})
                for i in remove:
                    r=p.rows[i];y,x=r["latitude"],r["longitude"]
                    require(winning_id(p.conn,y,x)==winning_id(after,y,x),"Cross-state artifact representative lookup changed")
                n=len(now);m=len(table(after,"place_geometry"))
            subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                            "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
            gzip_deterministic(db,arc);require(gzip_matches(db,arc),"Gzip mismatch")
            entry=dict(pre[k],version=version,sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
            updates[k]=entry;folder=dest/k/"final-residual";folder.mkdir(parents=True)
            write(folder/"changes.json",{"evidence":evidence[k],"replacedGeometryIds":mapping,"removedAdminObjects":remove,
                                         "updatedSubdistricts":assign})
            write(folder/"coverage-review.json",{"ringChecks":checks,"baladiyaLookupChecks":balchecks,"baladiyaReviewedWinnerChanges":bal["lookupWinnerChanges"] if bal else [],"hierarchyLookupChecks":reg})
            if k=="RJ":write(folder/"ghorakhera-name-source.json",name_evidence)
            qa[k]={"entry":entry,"records":n,"geometryRows":m,"invalidPolygonsEliminated":EXPECTED[k],"remainingInvalidPolygons":0,
                   "genuineSettlementsRemoved":0,"removedWrongPackAdministrativeOwners":sorted(remove),
                   "repairedGeometryIds":sorted(repair),"updatedSettlementSubdistricts":assign,
                   "unchangedAllOtherLogicalRowsAndRTree":True,"stateGeometryUnchanged":True,
                   "representativeChecks":sum(v["representativesChecked"] for v in checks),
                   "gridSamples":sum(v["gridSamples"] for v in checks),"nearEdgeSamples":sum(v["nearEdgeSamples"] for v in checks),
                   "baladiyaLookupChecks":balchecks,"baladiyaSameDisplayWinnerSwitches":14 if bal else 0,"unapprovedLookupWinnerSwitches":0,"hierarchyLookupChecks":len(reg),
                   "geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                   "changesSha256":sha256(folder/"changes.json"),"coverageReviewSha256":sha256(folder/"coverage-review.json")}
            print(f"PASS {k}: {EXPECTED[k]} invalid polygons resolved; no genuine settlement removed",flush=True)
        manifest=dict(prior,packs=[updates.get(e["id"],e) for e in prior["packs"]]);write(dest/"manifest.json",manifest)
        require(set(updates)==changed|{"CG"},"Changed-pack scope differs")
        result={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PRIOR,"priorQASha256":PRIOR_QA,
                "lgdReviewSha256":LGD_REVIEW,"baladiyaReviewSha256":BALADIYA_REVIEW,"ghorakheraNameSource":name_evidence,"candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(updates),"unchangedPackCount":36-len(updates),"entries":updates,"packQA":qa,
                "invalidPolygonsEliminatedSinceBaseline":75,"remainingInvalidPolygonsWithinReviewedScope":0,
                "additionalGenuineSettlementRowsRemoved":0,"additionalIncorrectCrossStateAdminRowsRemoved":3,
                "additionalSettlementSubdistrictCorrections":5,"reviewOnly":True,"releasePublished":False,"releaseReady":False,
                "note":"Five residual ring findings resolved; not nationwide certification until fresh 36-pack rescreen. Existing genuine geographic extent/roster discrepancies remain independently documented."}
        write(dest/"publication-review.json",result);require(sha256(mp)==MANIFEST,"Baseline changed")
        dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)


if __name__=="__main__":main()

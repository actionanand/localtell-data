#!/usr/bin/env python3
"""Stage verified historical open-way artifacts and coverage-equivalent topology repairs.

This does not adopt current OSM boundaries, holes, hierarchy or place coordinates.
All unconfirmed or cross-state identities are explicitly deferred.
"""
import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, integrity
from build_geographic_pack import bbox
from review_india_admin_source_ways import read, write, classify_sources, ring_fingerprint
from review_india_residual_removal_safety import Pack, MANIFEST, REPORT, SOI, verify_items, parity_area
from review_india_residual_full_relations import relation_source
from review_india_residual_special_cases import non_geometric_members
from review_india_residual_state_replacement import encode_preview_ring
from stage_india_admin_open_ways import geometry_inventory
from stage_india_residual_source_rings import FULL, actual_owner_hits
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS, winning_id
from screen_india_packs import norm
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains, parse_ring, SETTLEMENT_TYPES

PRIOR="1a07b4101a35799b1a9ff31163596202835bf9f4fa14f946e381e05b5419ce67"
PRIOR_QA="b7836569179e1edfd55a1fb7838f193b7c96658be8418a17c1027c3440b31429"
SPECIAL="9420889f20cbb4b799548602b1ce998509cd23ea8659fedf1a2e06dc03da3c38"
HISTORY_DATE="2026-09-27T10:11:38Z"
# Confirmed genuine administrative identities. Geometry is equivalent to the
# previous client parity area, NOT a substitution of the current source shape.
REPAIR={
 "GA": {1194:(40,11251493)},
 "GJ": {3756:(272,1949080),3790:(421,8271162),3873:(523,9656807)},
 "MP": {31129:(147,1982960)},
 "PB": {7944:(264,1942686),7960:(281,9513166)},
 "PY": {101:(8,107001),103:(24,5335580)},
 "RJ": {36427:(128,1942920),36458:(167,9510594),36566:(281,9639007)},
}
LA={1251:(16,754046400),1252:(17,754090661),1253:(18,754090662),
    1254:(19,754090665),1280:(45,1327828454),1281:(46,1327828455)}
HOLD={
 ("CG",5203):"Cross-state Raidih source; establish local administrative coverage before any deletion.",
 ("GJ",3605):"Baladiya is a genuine settlement record; no exact current/historical source geometry; retain.",
 ("GJ",3992):"Chorasi Taluka source member assembly ambiguous; no guessed closure.",
 ("RJ",36704):"Chachaura source is cross-state; four Rajasthan settlement assignments need verified alternatives.",
 ("RJ",36763):"Neemuch Nagar source is cross-state; one Rajasthan settlement assignment needs verified alternative.",
}
# Tiny floating-point overlay noise only; no intentional geographic area delta.
MAX_DIFF_KM2=1e-8


def polygons(g):
    if g.geom_type=="Polygon":return [g]
    require(g.geom_type=="MultiPolygon","Parity geometry is not polygonal")
    return list(g.geoms)


def same_area(a,b):
    from review_india_cross_state_districts import area_km2
    require(a.is_valid and b.is_valid and not a.is_empty and not b.is_empty,"Invalid/empty equivalent area")
    loss=area_km2(a.difference(b));gain=area_km2(b.difference(a))
    require(loss<=MAX_DIFF_KM2 and gain<=MAX_DIFF_KM2,
            f"Coverage difference exceeds numerical tolerance: {loss}/{gain} km2")
    return loss,gain


def parity_parts(ring):
    """Convert old even/odd interior to valid, nonoverlapping, hole-free rings."""
    from shapely.geometry import Polygon, LineString
    from shapely.ops import split, unary_union
    original=Polygon([(x,y) for y,x in ring])
    require(not original.is_valid,"Expected invalid source ring")
    old=parity_area(ring)
    require(old.is_valid and not old.is_empty and old.area>0,"Unusable parity interior")
    todo=polygons(old);done=[]
    while todo:
        g=todo.pop()
        if not g.interiors:done.append(g);continue
        hole=Polygon(g.interiors[0]);q=hole.representative_point()
        lo,_,hi,_=g.bounds
        # Partition across the hole, never fill or discard it. A non-reducing
        # split is rejected rather than guessed or recursively retried.
        pieces=polygons_from_collection(split(g,LineString([(lo-1,q.y),(hi+1,q.y)])))
        require(len(pieces)>1 and sum(len(v.interiors) for v in pieces)<len(g.interiors),
                "Could not partition holes without altering area")
        same_area(g,unary_union(pieces));todo.extend(pieces)
    done.sort(key=lambda g:(-g.area,g.bounds,g.wkb_hex))
    require(len(done)>0 and all(g.is_valid and g.area>0 and not g.interiors for g in done),"Invalid component")
    raws=[encode_preview_ring([(y,x) for x,y in g.exterior.coords],True) for g in done]
    back=[Polygon([(x,y) for y,x in parse_ring(raw)]) for raw in raws]
    union=unary_union(back); loss,gain=same_area(old,union)
    require(all(g.is_valid and not g.interiors and g.area>0 for g in back),"Serialized polygon invalid")
    require(abs(sum(g.area for g in back)-union.area)<=1e-12,"Positive-area overlap between replacement parts")
    return raws,{"removedAreaKm2":loss,"addedAreaKm2":gain,"components":len(raws),
                 "oldParityHoleCount":sum(len(g.interiors) for g in polygons(old))}


def polygons_from_collection(g):
    result=list(g.geoms)
    require(result and all(v.geom_type=="Polygon" and v.is_valid and not v.is_empty and v.area>0 for v in result),
            "Split produced nonpolygonal remnants")
    return result


def confirmed_relation(p, o, raw_files, relation_id):
    r=o["record"];d=next(v for v in o["relationDiagnostics"] if v["relationId"]==relation_id)
    require(r["place_type"]=="administrative_boundary" and r["admin_level"] in ("4","5","6")
            and d.get("sourceGeometryValid") and not d.get("error") and not d["unresolvedNestedMembers"]
            and not d["missingWayIds"],"Unconfirmed source relation")
    require(d["sourceSha256"] in raw_files,"Missing raw relation source")
    data=read(raw_files[d["sourceSha256"]]);require(not data.get("remark"),"Incomplete source response")
    filtered,ignored,unresolved=non_geometric_members(data,relation_id)
    require(ignored==d["nonGeometricSubareas"] and not unresolved,"Source role changes")
    rel,g,outer,inner=relation_source(filtered,relation_id);tags=rel["tags"]
    require(tags==d["tags"] and tags.get("name")==r["name"] and tags.get("boundary")=="administrative"
            and tags.get("admin_level")==r["admin_level"] and len(outer)==d["outerRingCount"]
            and len(inner)==d["innerRingCount"],"Source name/role or component drift")
    # Ensure the stored owner is corroborated by the source; do not require
    # new hole membership or newer cross-border extent to match the old pack.
    comparison=d["sourceFullOwnerComparison"]
    require(comparison["ownerPointCovered"] and comparison["intersectionKm2"]/
            comparison["oldParityAreaKm2"]>=0.9,"Insufficient corroboration of existing owner")
    return d


def historical_identity(p,o,gid,way,history,history_sha):
    r=o["record"];i=r["id"]
    require(p.code=="LA" and r["place_type"]=="administrative_boundary" and r["admin_level"]=="5"
            and p.raw[i].keys()=={gid} and o["invalidGeometryIds"]==[gid]
            and o["historicalQueryDate"]==HISTORY_DATE and o["historicalSourceSha256"]==history_sha,
            "Wrong historical artifact scope")
    ev=classify_sources(r,p.raw[i],history["elements"])
    require(ev==o["historicalSourceEvidence"] and ev["allOwnedRingsUniqueOpenSourceMatches"]
            and ev["uniqueExactOpenSourceGeometryIds"]==[gid] and not ev["exactNameRelations"],
            "Historical open-way match not reproduced")
    matches=ev["ringMatches"][str(gid)]
    require(len(matches)==1 and matches[0]["osmId"]==way and matches[0]["openGeometry"]
            and matches[0]["completeGeometry"] and matches[0]["tags"].get("name")==r["name"]
            and matches[0]["tags"].get("boundary")=="administrative" and
            matches[0]["tags"].get("admin_level")=="5","Wrong historical way role")
    require(not any(norm(z[k])==norm(r["name"]) for z in p.rows.values() if z["id"]!=i
                    for k in ("district","sub_district")),"A retained row uses this descriptor as hierarchy")
    return matches[0]


def apply(before,after,repair,remove,version,new_version):
    """Replace only explicitly reviewed rings; delete only LA artifact rows."""
    old=rows(before);expected={g:(i,raw) for g,i,raw in table(before,"place_geometry")}
    original_ids=set(expected);new_ids=set();deleted=set();replaced=set();next_id=max(original_ids,default=0)+1
    require(not (set(remove)&{i for i,_ in repair.values()}),"Conflicting changes")
    for i,gid in remove.items():
        require(old[i]["state_code"]=="IN-LA" and old[i]["admin_level"]=="5" and
                old[i]["place_type"]=="administrative_boundary" and LA.get(i,(None,))[0]==gid
                and {g for g,(j,_) in expected.items() if j==i}=={gid},"Unapproved deletion")
    after.execute("PRAGMA foreign_keys=ON");after.execute("PRAGMA secure_delete=ON")
    mapping={}
    with after:
        for i,gid in sorted(remove.items()):
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Missing RTree")
            require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(gid,i)).rowcount==1,"Missing ring")
            require(after.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Missing artifact")
            expected.pop(gid);deleted.add(gid)
        for gid,(i,raws) in sorted(repair.items()):
            require(expected[gid][0]==i and old[i]["place_type"]=="administrative_boundary" and raws
                    and REPAIR.get(old[i]["state_code"].removeprefix("IN-"),{}).get(i,(None,))[0]==gid,
                    "Wrong repair scope")
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"Missing RTree")
            require(after.execute("UPDATE place_geometry SET geometry=? WHERE id=? AND place_id=?",(raws[0],gid,i)).rowcount==1,
                    "Missing ring")
            replaced.add(gid);mapping[gid]=[]
            for j,raw in enumerate(raws):
                g=gid if j==0 else next_id
                if j:
                    next_id+=1;new_ids.add(g)
                    after.execute("INSERT INTO place_geometry(id,place_id,geometry) VALUES (?,?,?)",(g,i,raw))
                after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(g,*bbox(parse_ring(raw))))
                expected[g]=(i,raw);mapping[gid].append(g)
        require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
                (str(new_version),str(version))).rowcount==1,"Version mismatch")
    integrity(after)
    require(before.execute(SCHEMA).fetchall()==after.execute(SCHEMA).fetchall(),"Schema changed")
    require(table(after,"place_geometry")==[(g,*v) for g,v in sorted(expected.items())],"Unexpected geometry changes")
    a={r[0]:r[1:] for r in table(after,"place_geometry_rtree")};b={r[0]:r[1:] for r in table(before,"place_geometry_rtree")}
    require(a.keys()==expected.keys() and {g:v for g,v in a.items() if g not in replaced|new_ids}==
            {g:v for g,v in b.items() if g not in replaced|deleted},"Unrelated RTree changed")
    for g in replaced|new_ids:
        lo,hi,west,east=bbox(parse_ring(expected[g][1]));u,v,w,z=a[g]
        require(u<=lo<=hi<=v and w<=west<=east<=z and
                all(abs(x-y)<0.0001 for x,y in zip(a[g],(lo,hi,west,east))),"Wrong RTree bounds")
    for typ,n,*_ in before.execute(SCHEMA):
        if typ!="table" or n in SHADOWS|{"place_geometry","place_geometry_rtree"}:continue
        want=table(before,n)
        if n=="place":want=[r for r in want if r[0] not in remove]
        elif n=="pack_meta":want=[(k,str(new_version) if k=="pack_version" else v) for k,v in want]
        require(want==table(after,n),f"Unexpected table change {n}")
    return mapping


def ring_hits(conn, ids, y,x):
    marks=",".join("?" for _ in ids)
    with closing(conn.execute(
        f"""SELECT g.geometry FROM place_geometry_rtree r JOIN place_geometry g ON g.id=r.id
            WHERE g.id IN ({marks}) AND r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?""",
        (*ids,y,y,x,x))) as cur:
        return any(contains(parse_ring(raw),y,x) for (raw,) in cur)


def continuity_checks(p,after,gid,parts):
    """Check actual serialized per-ring parity at all nearby representatives, plus grid/edges."""
    before=p.rings[gid][1];lo,hi,west,east=bbox(before)
    # All finite representative coordinates, not just settlements.
    reps=[r for r in p.rows.values() if r["latitude"] is not None and r["longitude"] is not None
          and lo<=r["latitude"]<=hi and west<=r["longitude"]<=east]
    points={(r["latitude"],r["longitude"]) for r in reps}
    grid={(lo+(hi-lo)*y/30,west+(east-west)*x/30) for y in range(31) for x in range(31)}
    # Sample both sides of selected old edges at two small, non-zero offsets;
    # exact-boundary floating-point conventions are not survey accuracy.
    edge=set()
    step=max(1,(len(before)-1)//120)
    for j in range(0,len(before)-1,step):
        y,x=before[j];v,w=before[j+1]
        dy,dx=v-y,w-x
        length=(dy*dy+dx*dx)**0.5
        if not length:continue
        for epsilon in (1e-7,1e-6):
            for sign in (-1,1):
                edge.add(((y+v)/2+sign*epsilon*dx/length,(x+w)/2-sign*epsilon*dy/length))
    # Read actual RTree rows/serialized ring bytes for each sample. A single
    # mismatch aborts this pack. This also proves unchanged state acceptance at
    # the sampled points; settlement shapes and ranking inputs are untouched.
    for y,x in sorted(points|grid|edge):
        require(ring_hits(p.conn,[gid],y,x)==ring_hits(after,parts,y,x),
                f"Coverage regression {p.code}:{gid} at ({y},{x})")
    return {"geometryId":gid,"representativesChecked":len(reps),"gridSamples":len(grid),
            "nearEdgeSamples":len(edge),"uniqueCoordinates":len(points|grid|edge)}


def ladakh_checks(p,after,remove):
    affected=[];gaps=[];n=0
    remaining=rows(after)
    require(all(remaining[z["id"]]==z for z in p.settlements),"Settlement record changed")
    for z in p.settlements:
        y,x=z["latitude"],z["longitude"];hits=p.hits(y,x);hit=hits&remove.keys()
        if not hit:continue
        rest=hits-remove.keys()
        for i in rest:
            require(actual_owner_hits(after,i,y,x),"Unrelated owner lost")
        require(not any(actual_owner_hits(after,i,y,x) for i in hit),"Artifact still contains settlement")
        # Actual resolver result, not only geometry row preservation.
        require(winning_id(p.conn,y,x)==winning_id(after,y,x),"Named lookup changed")
        n+=1
        district_matches=[i for i in rest if i in p.admin and p.rows[i]["admin_level"]=="5" and
                          norm(p.rows[i]["name"])==norm(z["district"])]
        item={"record":z,"removedFalseContainmentIds":sorted(hit),"retainedDistrictMatches":sorted(district_matches)}
        affected.append(item)
        if not district_matches:gaps.append(item)
    # The artifacts never implement the level-4 state gate or settlement
    # polygons; no place membership displayed by the current resolver is lost.
    require(n==31,"Unexpected historical artifact settlement impact")
    return {"affectedSettlementCount":n,"namedLookupRegressions":n,"affectedSettlements":affected,
            "preexistingMissingVerifiedDistrictGeometry":gaps}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","full-relation-review-dir","special-review-dir",
              "prior-candidate-dir","soi-states","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args();require(not args.output_dir.exists(),"Choose fresh output directory")
    from shapely.errors import GEOSException
    mp=args.release_dir/"manifest.json";rp=args.source_review_dir/"india-residual-geometry-review.json"
    fr=args.full_relation_review_dir/"india-residual-full-relation-review.json"
    sp=args.special_review_dir/"india-residual-special-review.json"
    pm=args.prior_candidate_dir/"manifest.json";pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(mp,rp,fr,sp,pm,pq,args.soi_states)))==
            (MANIFEST,REPORT,FULL,SPECIAL,PRIOR,PRIOR_QA,SOI),"Wrong pinned inputs")
    prior=read(pm);old=read(mp);prev=read(pq);review=read(rp);special=read(sp)
    base={e["id"]:e for e in old["packs"]};pre={e["id"]:e for e in prior["packs"]}
    require(len(base)==len(pre)==36 and pre.keys()==base.keys(),"Wrong pack inventory")
    old_changed={k for k in pre if pre[k]!=base[k]}
    require(old_changed==set(prev["changedPackIds"]) and prev["remainingInvalidPolygons"]==23
            and prev["sourceRingsReplaced"]==22,"Wrong prior candidate")
    targets={(o["packId"],o["record"]["id"]):o for o in special["owners"]}
    expected={(k,i) for k,v in REPAIR.items() for i in v}|{("LA",i) for i in LA}|set(HOLD)
    require(set(targets)==expected and len(targets)==23 and not special["sourceErrors"]
            and not special["referenceErrors"],"Wrong special review scope")
    originals={(p["packId"],v["placeId"]):v for p in review["packs"] for v in p["candidateOwners"]}
    reports={p["packId"]:p for p in review["packs"]}
    raw_files={sha256(f):f for f in args.full_relation_review_dir.glob("*-relations-*.json")}
    history_path=args.special_review_dir/"LA-historical-osm.json";history_sha=sha256(history_path)
    history=read(history_path);require(not history.get("remark"),"Incomplete historical source")
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".special-stage-",dir=args.output_dir.parent) as temp,ExitStack() as stack:
        root=Path(temp);scratch=root/"before";scratch.mkdir();dest=root/"candidate";dest.mkdir()
        updates={};qa={};deferred=[{"packId":k,"placeId":i,"reason":v} for (k,i),v in sorted(HOLD.items())]
        for k in sorted(old_changed):
            f=args.prior_candidate_dir/f"{k}.db.gz"
            require(prev["entries"][k]==pre[k] and sha256(f)==pre[k]["sha256"],"Prior staged archive mismatch")
            shutil.copytree(args.prior_candidate_dir/k,dest/k);shutil.copyfile(f,dest/f.name)
            updates[k]=pre[k]
        for k in sorted(set(REPAIR)|{"LA"}):
            ids=LA if k=="LA" else REPAIR[k]
            print(f"Staging {k}: {len(ids)} confirmed candidates",flush=True)
            p=Pack(stack,scratch,args.prior_candidate_dir if k in old_changed else args.release_dir,pre[k])
            verify_items(p,reports[k],[originals[k,i] for i in ids],args.source_review_dir)
            old_invalid=geometry_inventory(p.conn,p.rows)[1]
            require(len(old_invalid)==sum(1 for (code,i) in targets if code==k),"Wrong residual invalid count")
            repair={};remove={};evidence=[];checks=[]
            db=dest/f"{k}.db";arc=dest/f"{k}.db.gz";trial=root/f"{k}.trial.gz"
            try:
                for i,(gid,source) in sorted(ids.items()):
                    o=targets[k,i];require(o["record"]==p.rows[i] and o["invalidGeometryIds"]==[gid]
                                           and gid in old_invalid,"Target identity drift")
                    if k=="LA":
                        ev=historical_identity(p,o,gid,source,history,history_sha);remove[i]=gid
                        evidence.append({"record":p.rows[i],"removedGeometryId":gid,"historicalWay":ev,
                                         "historicalSourceSha256":history_sha});continue
                    d=confirmed_relation(p,o,raw_files,source)
                    raws,ev=parity_parts(p.rings[gid][1]);repair[gid]=(i,raws)
                    evidence.append(dict(ev,record=p.rows[i],geometryId=gid,sourceRelationId=source,
                                         sourceSha256=d["sourceSha256"],sourceHoleReview=d["holeReview"],
                                         sourceComponentDelta=d["bestComponentDelta"],
                                         originalRingSha256=ring_fingerprint(p.raw[i][gid])))
                shutil.copyfile(scratch/f"{k}.db",db)
                version=pre[k]["version"]+(k not in old_changed)
                with closing(sqlite3.connect(db)) as after:
                    mapping=apply(p.conn,after,repair,remove,pre[k]["version"],version)
                    new_invalid=geometry_inventory(after,rows(after))[1]
                    require(new_invalid==old_invalid-set(repair)-set(remove.values()),"Unexpected remaining invalid rings")
                    for gid,parts in mapping.items():checks.append(continuity_checks(p,after,gid,parts))
                    impact=ladakh_checks(p,after,remove) if remove else None
                    n=len(rows(after));m=len(table(after,"place_geometry"))
                subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                                "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
                gzip_deterministic(db,trial);require(gzip_matches(db,trial),"Gzip round trip failed")
            except (ValueError,GEOSException,subprocess.CalledProcessError) as ex:
                for i,(gid,_) in ids.items():deferred.append({"packId":k,"placeId":i,"geometryId":gid,
                                                             "reason":f"Pack held: {ex}"})
                db.unlink(missing_ok=True);trial.unlink(missing_ok=True)
                print(f"HOLD {k}: {ex}",flush=True);continue
            trial.replace(arc)
            entry=dict(pre[k],version=version,sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
            updates[k]=entry;proof=dest/k/"special-topology";proof.mkdir(parents=True)
            write(proof/"changes.json",{"sourceEvidence":evidence,"replacementGeometryIds":mapping,"removedArtifacts":remove})
            write(proof/"coverage-review.json",{"checks":checks,"ladakhImpact":impact})
            qa[k]={"entry":entry,"records":n,"geometryRows":m,"invalidRingsBefore":len(old_invalid),"invalidRingsAfter":len(new_invalid),
                   "equivalentTopologyRepairs":len(repair),"historicalOpenWayArtifactsRemoved":len(remove),
                   "settlementRowsAndCoordinatesUnchanged":True,"unrelatedLogicalRowsAndRTreeUnchanged":True,
                   "stateCoverageEquivalentAtTestedPoints":True,"representativeChecks":sum(v["representativesChecked"] for v in checks),
                   "gridSamples":sum(v["gridSamples"] for v in checks),"nearEdgeSamples":sum(v["nearEdgeSamples"] for v in checks),
                   "affectedLadakhSettlements":impact["affectedSettlementCount"] if impact else 0,
                   "ladakhDistrictGeometryGaps":len(impact["preexistingMissingVerifiedDistrictGeometry"]) if impact else 0,
                   "geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                   "changesSha256":sha256(proof/"changes.json"),"coverageReviewSha256":sha256(proof/"coverage-review.json")}
            print(f"PASS {k}: {len(repair)} topology repairs, {len(remove)} historical artifacts; {len(new_invalid)} invalid remain",flush=True)
        fixed=sum(v["equivalentTopologyRepairs"]+v["historicalOpenWayArtifactsRemoved"] for v in qa.values())
        require(fixed+len(deferred)==23,"Incomplete residual dispositions")
        manifest=dict(prior,packs=[updates.get(e["id"],e) for e in prior["packs"]]);write(dest/"manifest.json",manifest)
        result={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PRIOR,"priorQASha256":PRIOR_QA,
                "specialReviewSha256":SPECIAL,"candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(updates),"unchangedPackCount":36-len(updates),"entries":updates,"packQA":qa,
                "equivalentTopologyRepairs":sum(v["equivalentTopologyRepairs"] for v in qa.values()),
                "historicalOpenWayArtifactsRemoved":sum(v["historicalOpenWayArtifactsRemoved"] for v in qa.values()),
                "invalidPolygonsEliminatedSinceBaseline":52+fixed,"remainingInvalidPolygons":23-fixed,
                "additionalGenuineSettlementRowsRemoved":0,"deferred":deferred,
                "reviewOnly":True,"releasePublished":False,"releaseReady":False,
                "note":"Topology equivalence, not authoritative new boundaries. Existing source hole/extent disagreements remain; unconfirmed owners preserved. Validate on WSL before any publication."}
        write(dest/"publication-review.json",result);require(sha256(mp)==MANIFEST,"Baseline manifest changed")
        dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)


if __name__=="__main__":main()

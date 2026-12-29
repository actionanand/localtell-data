#!/usr/bin/env python3
"""Stage only 22 reviewed non-state source-component replacements, no place removal."""
import argparse
from collections import Counter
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
from review_india_admin_source_ways import read, write, ring_fingerprint
from review_india_residual_removal_safety import Pack, MANIFEST, REPORT, SOI, verify_items, parity_area
from review_india_residual_full_relations import scope, EXPECTED, relation_source, review_relation, review_way
from review_india_residual_state_replacement import encode_preview_ring
from stage_india_admin_open_ways import geometry_inventory
from stage_uttarakhand_final_names import rows, table, SCHEMA, SHADOWS, DISPLAY, winning_id
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains, parse_ring, SETTLEMENT_TYPES
from validate_geographic_pack import parse_ring as validate_ring

FULL="329e8275201fe13643737caa48d506c169c7977180982e142a348925444b34b7"
PREVIOUS="ede84e60d8fe7c1311fb1e98d897eeefcd038058a245cf377516247cd2327606"
PREVIOUS_QA="f292ea96111d1ecd5e8743ad5ad60a7198c6d9ac1925e012fcd5132092f04b2d"
# place ID: (stored geometry ID, verified source type, OSM ID, component index)
PLAN={
 "BR":{1589:(13,"way",333285205,0),1599:(23,"relation",21860173,0)},
 "GA":{1180:(19,"relation",1997193,0),1189:(35,"relation",10090776,0)},
 "GJ":{3766:(339,"relation",1952514,0),3783:(402,"relation",8269591,0)},
 "LD":{13:(5,"relation",9576283,3),14:(36,"relation",10088357,2)},
 "MH":{34196:(494,"relation",7964375,0)},
 "MP":{31121:(137,"relation",1982903,0),31224:(248,"relation",9687316,0),
       31293:(324,"relation",9695258,0),31386:(421,"relation",9701287,0),
       31387:(422,"relation",9701288,0),31416:(460,"relation",9704366,0),
       31569:(627,"relation",16718477,0),31572:(631,"relation",16718658,0)},
 "PB":{8018:(339,"relation",9894878,0)},
 "PY":{105:(43,"relation",10088305,0)},
 "TS":{15772:(732,"relation",9841163,0),15777:(737,"relation",9842323,0),15778:(738,"relation",9842347,0)}}


def approved_evidence(t,s,spec):
    gid,typ,ident,component=spec; r=t["record"];tags=s["tags"]
    require(t["invalidGeometryIds"]==[gid] and s.get(typ+"Id")==ident and
            s.get("sourceGeometryValid") and not s.get("error") and not s.get("innerRingCount") and
            s.get("ownerPointCovered") and tags.get("name")==r["name"],"Source role/identity/validity differs")
    if r["place_type"]=="administrative_boundary":
        require(r["admin_level"] in ("5","6") and tags.get("boundary")=="administrative" and
                tags.get("admin_level")==r["admin_level"],"Non-state administrative role required")
    else:
        require(r["place_type"] in SETTLEMENT_TYPES and tags.get("place")==r["place_type"],"Settlement role differs")
    count=s.get("outerRingCount",1)
    require(count==len(t["storedRingEvidence"]),"Component counts differ")
    best=s["invalidStoredRingComparison"][0]
    require(best["geometryId"]==gid and best["bestSourceComponents"] and
            best["bestSourceComponents"][0]["sourceComponent"]==component,"Target component identity differs")
    b=best["bestSourceComponents"][0]
    # Exact closed-source replay is stronger evidence for small islands and
    # Bodhgaya. Otherwise require exceptionally close entire owner & component
    # overlap, exact name/role, complete membership and unchanged reps.
    threshold=0.98 if b["exactSerializationMatch"] else 0.9985
    require(s["intersectionKm2"]/max(s["sourceAreaKm2"],s["oldParityAreaKm2"])>=threshold and
            b["overlapKm2"]/max(b["sourceComponentKm2"],best["oldParityAreaKm2"])>=threshold,
            "Old/source geometry overlap insufficient")
    require(all(s["diagnosticRepresentativeCounts"].get(k,0)==0 for k in ("lost","added")),
            "Source representative membership differs")
    return b


def actual_owner_hits(conn,i,y,x):
    with closing(conn.execute("""SELECT g.geometry FROM place_geometry_rtree r
         JOIN place_geometry g ON r.id=g.id WHERE g.place_id=? AND
         r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?""",(i,y,y,x,x))) as cur:
        return any(contains(parse_ring(raw),y,x) for (raw,) in cur)


def source_plan(p,t,s,src,spec,home):
    from shapely.geometry import Polygon
    from review_india_cross_state_districts import area_km2
    gid,typ,ident,component=spec; b=approved_evidence(t,s,spec);i=t["record"]["id"]
    if typ=="way":
        v=[e for e in src["elements"] if e["type"]=="way" and e["id"]==ident]
        require(len(v)==1,"Missing source way")
        w=v[0];require(review_way(p,t,w,home)==s,"Pinned way review differs")
        n=w["nodes"];g=w["geometry"]
        require(n[0]==n[-1] and g[0]==g[-1] and len(n)==len(g),"Source way is not closed")
        ring=[(q["lat"],q["lon"]) for q in g]
    else:
        r,_,outer,inner=relation_source(src,ident)
        require(not inner and len(outer)==len(p.raw[i]),"Not a complete hole-free relation")
        actual=review_relation(p,t,ident,src,home)
        require(actual=={k:v for k,v in s.items() if k not in ("sourceSha256","osmBaseTimestamp")},
                "Pinned relation review differs")
        ring=outer[component]
    from build_geographic_pack import format_geometry
    require(ring_fingerprint(format_geometry(ring))==b["fullRingSha256"],"Replacement component fingerprint differs")
    # Preserve source coordinate values exactly, not another simplification.
    raw=encode_preview_ring(ring,True);new=Polygon([(x,y) for y,x in validate_ring(raw)])
    require(new.is_valid and new.area>0 and not new.is_empty,"Replacement polygon invalid")
    for g in p.raw[i]:
        if g==gid:continue
        other=parity_area(p.rings[g][1])
        require(area_km2(new.intersection(other))==0,"Replacement overlaps another retained component")
    old=parity_area(p.rings[gid][1])
    return raw,{"sourceKind":typ,"sourceId":ident,"sourceComponent":component,
        "exactStoredSerializationMatch":b["exactSerializationMatch"],"sourceRingSha256":b["fullRingSha256"],
        "replacementSha256":ring_fingerprint(raw),"oldParityAreaKm2":area_km2(old),"replacementAreaKm2":area_km2(new),
        "lostAreaKm2":area_km2(old.difference(new)),"addedAreaKm2":area_km2(new.difference(old))}


def apply_replacements(before,after,changes,version,new_version):
    """Every place row and unrelated geometry/RTree entry remains identical."""
    from shapely.geometry import Polygon
    old=rows(before);expected={g:(p,raw) for g,p,raw in table(before,"place_geometry")}
    require(changes and set(changes)<=expected.keys(),"Unknown geometry IDs")
    for g,(i,raw) in changes.items():
        require(expected[g][0]==i and old[i]["admin_level"]!="4","State/owner change forbidden")
        original=Polygon([(x,y) for y,x in validate_ring(expected[g][1])])
        new=Polygon([(x,y) for y,x in validate_ring(raw)])
        require(not original.is_valid and new.is_valid and not new.is_empty and new.area>0,"Invalid replacement scope")
    after.execute("PRAGMA foreign_keys=ON");after.execute("PRAGMA secure_delete=ON")
    with after:
        for g,(i,raw) in sorted(changes.items()):
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(g,)).rowcount==1,"Missing RTree")
            require(after.execute("UPDATE place_geometry SET geometry=? WHERE id=? AND place_id=?",(raw,g,i)).rowcount==1,
                    "Wrong replacement target")
            after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(g,*bbox(parse_ring(raw))))
            expected[g]=(i,raw)
        require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?",
            (str(new_version),str(version))).rowcount==1,"Version metadata differs")
    integrity(after);require(before.execute(SCHEMA).fetchall()==after.execute(SCHEMA).fetchall(),"Schema changed")
    require(table(after,"place_geometry")==[(g,*v) for g,v in sorted(expected.items())],"Unrelated geometry changed")
    rt={r[0]:r[1:] for r in table(after,"place_geometry_rtree")}
    oldrt={r[0]:r[1:] for r in table(before,"place_geometry_rtree")}
    require(rt.keys()==expected.keys() and {g:b for g,b in rt.items() if g not in changes}==
            {g:b for g,b in oldrt.items() if g not in changes},"Unrelated RTree changed")
    for g,(_,raw) in changes.items():
        a,b,c,d=bbox(parse_ring(raw));w,x,y,z=rt[g]
        require(w<=a<=b<=x and y<=c<=d<=z and all(abs(j-k)<0.0001 for j,k in zip(rt[g],(a,b,c,d))),
                "Wrong replacement RTree bounds")
    for typ,name,*_ in before.execute(SCHEMA):
        if typ!="table" or name in SHADOWS|{"place_geometry","place_geometry_rtree"}:continue
        want=table(before,name)
        if name=="pack_meta":want=[(k,str(new_version) if k=="pack_version" else v) for k,v in want]
        require(want==table(after,name),f"Unreviewed table change {name}")


def check_points(p,after,changes):
    """Actual RTree membership; no change at any relevant stored representative."""
    summaries=[]
    for gid,(i,raw) in sorted(changes.items()):
        pts=p.rings[gid][1]+parse_ring(raw)
        lo,hi,west,east=bbox(pts); r=p.rows[i]
        settlement=r["place_type"] in SETTLEMENT_TYPES
        def view(ident):
            return tuple(p.rows[ident][k] for k in DISPLAY) if ident is not None else None
        def within(y,x):return lo<=y<=hi and west<=x<=east
        reps=[z for z in p.settlements if within(z["latitude"],z["longitude"])]
        # Include the actual owner representative even when administrative.
        if r["latitude"] is not None and r["id"] not in {v["id"] for v in reps}:reps.append(r)
        for z in reps:
            y,x=z["latitude"],z["longitude"]
            require(actual_owner_hits(p.conn,i,y,x)==actual_owner_hits(after,i,y,x),
                    f"Representative owner membership changed: {i}/{z['id']}")
            if settlement:
                require(view(winning_id(p.conn,y,x))==view(winning_id(after,y,x)),
                        f"Named lookup changed at representative {z['id']}")
        changed=[]; lookup_changes=[]
        for iy in range(21):
            for ix in range(21):
                y=lo+(hi-lo)*iy/20;x=west+(east-west)*ix/20
                old,new=actual_owner_hits(p.conn,i,y,x),actual_owner_hits(after,i,y,x)
                if old!=new:changed.append({"latitude":y,"longitude":x,"before":old,"after":new})
                if settlement:
                    a,b=winning_id(p.conn,y,x),winning_id(after,y,x)
                    if view(a)!=view(b):
                        require(i in (a,b) and old!=new,"Unrelated or ranking-only lookup change")
                        lookup_changes.append({"latitude":y,"longitude":x,"beforeWinner":p.rows.get(a),"afterWinner":p.rows.get(b)})
        summaries.append({"geometryId":gid,"ownerId":i,"representativesChecked":len(reps),
                          "gridSamples":441,"changedMembershipSamples":changed,"changedNamedLookups":lookup_changes})
    return summaries


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","full-relation-review-dir","prior-candidate-dir","soi-states","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args();require(not args.output_dir.exists(),"Choose new output directory")
    from shapely.errors import GEOSException
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    mp=args.release_dir/"manifest.json";rp=args.source_review_dir/"india-residual-geometry-review.json"
    fr=args.full_relation_review_dir/"india-residual-full-relation-review.json"
    pm=args.prior_candidate_dir/"manifest.json";pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(mp,rp,fr,pm,pq,args.soi_states)))==(MANIFEST,REPORT,FULL,PREVIOUS,PREVIOUS_QA,SOI),
            "Wrong pinned evidence")
    original=read(mp);prior=read(pm);previous=read(pq);full=read(fr);review=read(rp)
    base={e["id"]:e for e in original["packs"]};pre={e["id"]:e for e in prior["packs"]}
    require(len(base)==len(pre)==36 and base.keys()==pre.keys(),"Wrong manifest pack IDs")
    source_owners={(o["packId"],o["record"]["id"]):o for o in full["owners"]}
    groups=scope(review);old_reports={p["packId"]:p for p in review["packs"]}
    require(len(source_owners)==45 and sum(map(len,PLAN.values()))==22,"Wrong reviewed scope")
    features=feature_list(args.soi_states);refs={k:reference_for(features,base[k]["name"]) for k in PLAN}
    raw_files={sha256(f):f for f in args.full_relation_review_dir.glob("*-relations-*.json")}
    # Fail closed if any selected source archive or response is missing.
    for k,plans in PLAN.items():
        for i,(gid,typ,ident,c) in plans.items():
            t=source_owners[k,i];s=next(v for v in t[typ+"Reviews"] if v.get(typ+"Id")==ident) if typ=="relation" else next(v for v in t["closedWayReviews"] if v.get("wayId")==ident)
            approved_evidence(t,s,(gid,typ,ident,c))
            if typ=="relation":require(s["sourceSha256"] in raw_files,"Missing pinned raw relation")
    changed_before=set(previous["changedPackIds"]);require(changed_before=={k for k in pre if pre[k]!=base[k]},"Wrong prior candidate scope")
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".source-ring-stage-",dir=args.output_dir.parent) as tmp,ExitStack() as stack:
        root=Path(tmp);scratch=root/"original";scratch.mkdir();dest=root/"candidate";dest.mkdir()
        updates={};qa={};deferred=[]
        for k in sorted(changed_before):
            f=args.prior_candidate_dir/f"{k}.db.gz"
            require(previous["entries"][k]==pre[k] and sha256(f)==pre[k]["sha256"],"Prior archive mismatch")
            shutil.copytree(args.prior_candidate_dir/k,dest/k)
            if k not in PLAN:shutil.copyfile(f,dest/f.name)
            updates[k]=pre[k]
        for k,plans in sorted(PLAN.items()):
            print(f"Staging {k}: {len(plans)} source-backed rings",flush=True)
            p=Pack(stack,scratch,args.prior_candidate_dir if k in changed_before else args.release_dir,pre[k])
            originals={t["placeId"]:t for t in groups[k]}
            verify_items(p,old_reports[k],[originals[i] for i in plans],args.source_review_dir)
            old_invalid=geometry_inventory(p.conn,p.rows)[1]
            require(len(old_invalid)==EXPECTED[k],"Unexpected invalid ring count")
            changes={};evidence=[]
            raw_way=read(args.source_review_dir/f"{k}-osm.json")
            for i,spec in sorted(plans.items()):
                gid,typ,ident,c=spec;t=source_owners[k,i]
                s=next(v for v in t["relationReviews" if typ=="relation" else "closedWayReviews"] if v.get(typ+"Id")==ident)
                src=read(raw_files[s["sourceSha256"]]) if typ=="relation" else raw_way
                try:
                    if typ=="relation":require(src.get("osm3s",{}).get("timestamp_osm_base")==s["osmBaseTimestamp"] and not src.get("remark"),"Wrong relation timestamp")
                    raw,ev=source_plan(p,t,s,src,spec,refs[k])
                    changes[gid]=(i,raw);evidence.append(dict(ev,geometryId=gid,record=t["record"]))
                except (ValueError,GEOSException) as ex:
                    deferred.append({"packId":k,"placeId":i,"geometryId":gid,"reason":str(ex)})
                    print(f"  HOLD {i}: {ex}",flush=True)
            # A failed actual check defers the whole pack rather than allowing
            # a partial transaction or unverified geometry to escape.
            db=dest/f"{k}.db";arc=dest/f"{k}.db.gz"
            try:
                require(changes,"No accepted source changes")
                shutil.copyfile(scratch/f"{k}.db",db)
                version=pre[k]["version"] if k in changed_before else pre[k]["version"]+1
                with closing(sqlite3.connect(db)) as after:
                    apply_replacements(p.conn,after,changes,pre[k]["version"],version)
                    new_invalid=geometry_inventory(after,rows(after))[1]
                    require(new_invalid==old_invalid-set(changes),"Unexpected remaining invalid identities")
                    checks=check_points(p,after,changes)
                subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                                "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
                gzip_deterministic(db,arc);require(gzip_matches(db,arc),"Gzip round trip failed")
            except (ValueError,GEOSException,subprocess.CalledProcessError) as ex:
                for gid,(i,_) in changes.items():deferred.append({"packId":k,"placeId":i,"geometryId":gid,"reason":f"Pack validation: {ex}"})
                db.unlink(missing_ok=True);arc.unlink(missing_ok=True)
                if k in changed_before:shutil.copyfile(args.prior_candidate_dir/f"{k}.db.gz",arc)
                print(f"HOLD {k}: {ex}",flush=True);continue
            entry=dict(pre[k],version=version,sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
            updates[k]=entry;proof=dest/k/"source-ring-correction";proof.mkdir(parents=True)
            write(proof/"changes.json",evidence);write(proof/"lookup-review.json",checks)
            qa[k]={"entry":entry,"replacedGeometryIds":sorted(changes),"invalidRingsBefore":len(old_invalid),"invalidRingsAfter":len(new_invalid),
                   "allPlaceRowsUnchanged":True,"stateGateUnchanged":True,"allOtherLogicalRowsAndRTreeUnchanged":True,
                   "representativeChecks":sum(v["representativesChecked"] for v in checks),"gridSamples":sum(v["gridSamples"] for v in checks),
                   "changedNamedGridLookups":sum(len(v["changedNamedLookups"]) for v in checks),"geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                   "changesSha256":sha256(proof/"changes.json"),"lookupReviewSha256":sha256(proof/"lookup-review.json")}
            print(f"PASS {k}: {len(changes)} source rings; {len(new_invalid)} invalid remain",flush=True)
        fixed=sum(len(v["replacedGeometryIds"]) for v in qa.values())
        require(fixed+len(deferred)==22 and fixed>0,"Candidate correction scope incomplete")
        m=dict(prior,packs=[updates.get(e["id"],e) for e in prior["packs"]]);write(dest/"manifest.json",m)
        result={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PREVIOUS,"priorQASha256":PREVIOUS_QA,
                "fullRelationReviewSha256":FULL,"candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":sorted(updates),"unchangedPackCount":36-len(updates),"entries":updates,"packQA":qa,
                "plannedSourceRings":22,"sourceRingsReplaced":fixed,"deferred":deferred,
                "invalidPolygonsEliminatedSinceBaseline":30+fixed,"remainingInvalidPolygons":45-fixed,
                "additionalPlaceRowsRemoved":0,"reviewOnly":True,"releasePublished":False,
                "note":"Only approved non-state source components. No state, hole, foreign assignment, or ambiguous geometry replacement."}
        write(dest/"publication-review.json",result);require(sha256(mp)==MANIFEST,"Baseline changed")
        dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)

if __name__=="__main__":main()

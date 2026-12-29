#!/usr/bin/env python3
"""Read-only follow-up on the blocked Baladiya repair and Ghora Khera variants."""
import argparse
from contextlib import ExitStack, closing, nullcontext
import json
from pathlib import Path
import sqlite3
import tempfile

from apply_india_name_corrections import require
from build_geographic_pack import bbox
from review_india_admin_source_ways import read, write, fetch, ENDPOINT, ring_fingerprint
from review_india_final_residual_hierarchy import key
from review_india_residual_removal_safety import Pack, MANIFEST, parity_area
from stage_india_final_residual_geometry import PRIOR, PRIOR_QA, LGD_REVIEW
from stage_india_residual_numeric_topology import parts, exact_angular_area, MAX_SCALE
from stage_india_residual_special_topology import continuity_checks
from stage_uttarakhand_final_names import winning_id
from state_tools import sha256
from test_locality_lookup import contains, parse_ring, distance_meters

BAL=3605
RING=121
GHORA=20120
RADIUS=30000
VARIANTS=("Ghorakhera Ka Pura","Ghora Khera Ka Pura","Ghora Khera","Ghorakhera",
          "Ghoda Khera","Ghora Khera Pura","Ghodakhera","Gorya Khera","Goraya Khera")


def name_variant(s):
    n=key(s)
    return n in {key(v) for v in VARIANTS} or (
        any(key(v) in n for v in ("ghor","ghod","gory","goray","gora","घोड","घोड़","घोर"))
        and any(key(v) in n for v in ("kher","खेर","खेड","खेड़")))


def priority_key(conn,g):
    row=conn.execute("""SELECT ((r.max_lat-r.min_lat)*(r.max_lng-r.min_lng)),g.place_id,g.id
             FROM place_geometry_rtree r JOIN place_geometry g ON r.id=g.id WHERE g.id=?""",(g,)).fetchone()
    require(row is not None,"Missing geometry ranking")
    return tuple(row)


def nearby(packs,target):
    y,x=target["latitude"],target["longitude"];out=[];similar=[]
    for k in ("RJ","MP"):
        for r in packs[k].settlements:
            d=distance_meters(y,x,r["latitude"],r["longitude"])
            item={"packId":k,"record":r,"distanceMetres":round(d,2)}
            if d<=RADIUS:out.append(item)
            if name_variant(r["name"]) and (d<=RADIUS or key(r["name"]) in {key(v) for v in VARIANTS}):
                similar.append(item)
    ordering=lambda v:(v["distanceMetres"],v["packId"],v["record"]["id"])
    return {"nearestSettlementRecords":sorted(out,key=ordering)[:40],
            "allLocalVariantRecords":sorted(similar,key=ordering),"nearbyRecordCount":len(out)}


def sample_geometry(g):
    """Interior and boundary probes from every overlap component, not just global grid."""
    if g.is_empty:return set()
    if hasattr(g,"geoms"):
        return {p for v in g.geoms for p in sample_geometry(v)}
    if g.geom_type=="Point":return {(g.y,g.x)}
    point=g.representative_point()
    result={(point.y,point.x)}
    if g.geom_type in ("LineString","LinearRing"):
        for f in (0,.25,.5,.75,1):
            p=g.interpolate(f,normalized=True);result.add((p.y,p.x))
        return result
    from shapely.geometry import Point
    a,b,c,d=g.bounds
    for iy in range(11):
        for ix in range(11):
            y=b+(d-b)*iy/10;x=a+(c-a)*ix/10
            if g.covers(Point(x,y)):result.add((y,x))
    return result


def review_baladiya(p, staged=None):
    from shapely.geometry import Polygon
    r=p.rows[BAL];require(r["name"]=="બળધિયા (Baladiya)" and set(p.raw[BAL])=={RING},"Wrong Baladiya identity")
    ring=p.rings[RING][1];old=parity_area(ring);oldkey=priority_key(p.conn,RING)
    report={"record":r,"geometryId":RING,"sourceRingSha256":ring_fingerprint(p.raw[BAL][RING]),
            "oldRankingKey":oldkey,"oldRTreeBounds":p.rtree[RING]}
    # This is a private in-memory simulation, not a candidate or on-disk DB edit.
    try:raws,numeric=parts(ring)
    except Exception as e:
        return dict(report,repairPreviewError=str(e),authorizedReplacement=False)
    with (closing(sqlite3.connect(":memory:")) if staged is None else nullcontext(staged)) as after:
        next_id=max(p.rings)+1;ids=[];shapes={}
        if staged is None:
            p.conn.backup(after)
            with after:
                after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(RING,))
                for n,raw in enumerate(raws):
                    gid=RING if n==0 else next_id+n-1
                    if n==0:after.execute("UPDATE place_geometry SET geometry=? WHERE id=?",(raw,gid))
                    else:after.execute("INSERT INTO place_geometry VALUES (?,?,?)",(gid,BAL,raw))
                    after.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(gid,*bbox(parse_ring(raw))))
        for n,raw in enumerate(raws):
            gid=RING if n==0 else next_id+n-1
            require(after.execute("SELECT place_id,geometry FROM place_geometry WHERE id=?",(gid,)).fetchone()==(BAL,raw),
                    "Actual candidate differs from preview part")
            coords=parse_ring(raw)
            ids.append(gid);shapes[gid]=Polygon([(x,y) for y,x in coords])
        require({g for g, in after.execute("SELECT id FROM place_geometry WHERE place_id=?",(BAL,))}==set(ids),
                "Unexpected Baladiya geometry inventory")
        lo,hi,west,east=bbox(ring)
        # Full area plus all old/new bounding boxes, using actual RTree keys.
        points={(lo+(hi-lo)*iy/30,west+(east-west)*ix/30) for iy in range(31) for ix in range(31)}
        for z in p.rows.values():
            y,x=z["latitude"],z["longitude"]
            if y is not None and x is not None and lo<=y<=hi and west<=x<=east:points.add((y,x))
        for (y,x),(v,w) in zip(ring,ring[1:]):
            dy,dx=v-y,w-x;length=(dy*dy+dx*dx)**.5
            if length:
                for eps in (1e-7,1e-6):
                    for sign in (-1,1):points.add(((y+v)/2+sign*eps*dx/length,(x+w)/2-sign*eps*dy/length))
        overlap=[];inversions=0;positive=0
        for other,(pid,rr) in p.rings.items():
            if pid==BAL or p.rows[pid]["place_type"]!=r["place_type"]:continue
            l,h,w,e=p.rtree[other]
            if h<lo or l>hi or e<west or w>east:continue
            competing=parity_area(rr);inter=old.intersection(competing)
            if inter.is_empty and all(v.disjoint(competing) for v in shapes.values()):continue
            old_area=float(exact_angular_area(inter)*MAX_SCALE)
            if old_area>0:positive+=1
            points.update(sample_geometry(inter))
            otherkey=priority_key(p.conn,other);before=oldkey<otherkey
            pieces=[]
            for gid,shape in shapes.items():
                hit=shape.intersection(competing)
                if hit.is_empty:continue
                newkey=priority_key(after,gid);change=(newkey<otherkey)!=before
                if change:inversions+=1
                points.update(sample_geometry(hit))
                pieces.append({"geometryId":gid,"intersectionAreaUpperBoundKm2":float(exact_angular_area(hit)*MAX_SCALE),
                    "rankingKey":newkey,"baladiyaPreviouslyRankedFirst":before,
                    "baladiyaWouldRankFirst":newkey<otherkey,"relativeRankInversion":change})
            overlap.append({"competingRecord":p.rows[pid],"geometryId":other,
                "geometrySha256":ring_fingerprint(p.raw[pid][other]),"competingRankingKey":otherkey,
                "oldOverlapAreaUpperBoundKm2":old_area,"parts":pieces})
        try:
            continuity=continuity_checks(p,after,RING,ids);continuity_error=None
        except ValueError as e:
            continuity=None;continuity_error=str(e)
        changes=[]
        for y,x in sorted(points):
            a,b=winning_id(p.conn,y,x),winning_id(after,y,x)
            if a!=b:changes.append({"latitude":y,"longitude":x,"oldWinner":p.rows.get(a),"newWinner":p.rows.get(b)})
        return dict(report,repairPreview=numeric,previewPartIds=ids,previewPartRankingKeys={g:priority_key(after,g) for g in ids},
            overlappingVillageRings=overlap,positiveAreaOverlapCount=positive,relativeRankInversionCount=inversions,
            continuity=continuity,continuityError=continuity_error,lookupCoordinatesTested=len(points),
            lookupWinnerChangeCount=len(changes),lookupWinnerChanges=changes[:100],
            relativeRankingPreserved=inversions==0,
            allSampledLookupsPreserved=not changes,authorizedReplacement=False,
            note="Pairwise ordering on overlapping serialized parts is a conservative gate. A rank inversion needs further review even if samples show no change.")


def osm_review(out):
    query=('[out:json][timeout:60];('
           'nwr(around:10000,24.2288072,76.9048977)[place][name];'
           'nwr(around:30000,24.2288072,76.9048977)[name~"ghor|ghod|gory|goray|घोड़|घोड़|घोर",i];'
           'nwr(around:5000,23.09173015,69.60275705897138)[place][name];'
           ');out center;')
    raw=fetch(query);path=out/"nearby-osm.json";write(path,raw)
    rj=[];gj=[]
    for e in raw["elements"]:
        c=e.get("center",e)
        if "lat" not in c or "lon" not in c:continue
        y,x=c["lat"],c["lon"]
        d=distance_meters(24.2288072,76.9048977,y,x)
        b=distance_meters(23.09173015,69.60275705897138,y,x)
        item={"type":e["type"],"id":e["id"],"tags":e.get("tags",{}),"latitude":y,"longitude":x,
              "distanceMetres":round(min(d,b),2)}
        if d<=RADIUS:rj.append(item)
        elif b<=5000:gj.append(item)
    return {"source":ENDPOINT,"query":query,"responseSha256":sha256(path),
        "osmBaseTimestamp":raw.get("osm3s",{}).get("timestamp_osm_base"),"rajasthanMadhyaPradesh":sorted(rj,key=lambda p:p["distanceMetres"]),
        "gujarat":sorted(gj,key=lambda p:p["distanceMetres"])}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","prior-candidate-dir","hierarchy-review","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    a.add_argument("--skip-osm",action="store_true")
    args=a.parse_args();require(not args.output_dir.exists(),"Choose a fresh output directory")
    mp=args.release_dir/"manifest.json";pm=args.prior_candidate_dir/"manifest.json"
    pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(mp,pm,pq,args.hierarchy_review)))==(MANIFEST,PRIOR,PRIOR_QA,LGD_REVIEW),"Wrong pinned evidence")
    base={e["id"]:e for e in read(mp)["packs"]};pre={e["id"]:e for e in read(pm)["packs"]}
    review=read(args.hierarchy_review)
    evidence=next(v for o in review["owners"] for v in o["affectedRecords"] if o["packId"]=="RJ" and v["record"]["id"]==GHORA)
    args.output_dir.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="baladiya-review-") as tmp,ExitStack() as stack:
        packs={k:Pack(stack,Path(tmp),args.prior_candidate_dir if pre[k]!=base[k] else args.release_dir,pre[k]) for k in ("GJ","RJ","MP")}
        require(packs["RJ"].rows[GHORA]==evidence["record"],"Wrong target village")
        print("Checking Baladiya overlap and actual lookup winners...",flush=True)
        bal=review_baladiya(packs["GJ"])
        for o in bal.get("overlappingVillageRings",[]):
            print(json.dumps({"competitor":o["competingRecord"],"geometryId":o["geometryId"],
                             "overlapUpperBoundKm2":o["oldOverlapAreaUpperBoundKm2"],"parts":o["parts"]},ensure_ascii=False),flush=True)
        print("Checking regional name variants...",flush=True)
        ghora=dict(nearby(packs,evidence["record"]),target=evidence["record"],
                   checkedVariants=VARIANTS,lgdEvidence=evidence,
                   normalizedSpacingEquivalent=key(VARIANTS[0])==key(VARIANTS[1]),authorizedRename=False)
    osm=None;error=None
    if not args.skip_osm:
        print("Checking nearby OSM names...",flush=True)
        try:osm=osm_review(args.output_dir)
        except Exception as e:error=str(e)
    result={"candidateManifestSha256":PRIOR,"hierarchyReviewSha256":LGD_REVIEW,
            "baladiya":bal,"ghoraKhera":ghora,"osm":osm,"osmError":error,"osmSkipped":args.skip_osm,
            "reviewOnly":True,"databaseModified":False,"releasePublished":False,
            "note":"Source archives unchanged. Geometry preview uses an in-memory DB only; no replacement or rename authorized."}
    write(args.output_dir/"baladiya-ghora-khera-review.json",result)
    print(json.dumps({"positiveAreaOverlapCount":bal.get("positiveAreaOverlapCount"),"relativeRankInversionCount":bal.get("relativeRankInversionCount"),
        "lookupCoordinatesTested":bal.get("lookupCoordinatesTested"),"lookupWinnerChangeCount":bal.get("lookupWinnerChangeCount"),
        "continuityError":bal.get("continuityError"),"repairPreviewError":bal.get("repairPreviewError"),
        "nearbyVariantCount":len(ghora["allLocalVariantRecords"]),"osmError":error,
        "report":str(args.output_dir/"baladiya-ghora-khera-review.json")},ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":main()

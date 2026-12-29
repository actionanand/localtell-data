#!/usr/bin/env python3
"""Read-only targeted evidence for the 23 complex residual polygons."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import re
import subprocess
import tempfile

from apply_india_name_corrections import require
from review_india_admin_source_ways import read,write,fetch,query_for,classify_sources,ENDPOINT
from review_india_residual_removal_safety import Pack,MANIFEST,REPORT,SOI,verify_items,parity_area
from review_india_residual_full_relations import relation_source,compare_owner,scope
from stage_india_residual_source_rings import FULL,PREVIOUS,PREVIOUS_QA,PLAN,actual_owner_hits
from state_tools import sha256

MISSING={("GJ",3605),*(("LA",i) for i in (1251,1252,1253,1254,1280,1281))}
FOREIGN={("CG",5203),("RJ",36704),("RJ",36763)}
LOCAL_MASK={("RJ",36427),("RJ",36458),("RJ",36566)}
NESTED={("GJ",3756),("PB",7944),("PB",7960)}
HOLES={("GJ",3790),("GJ",3873),("MP",31129),("PY",101),("PY",103),("RJ",36427)}


def non_geometric_members(data, ident):
    """Ignore only explicit subarea relations; never drop boundary members."""
    from copy import deepcopy
    result=deepcopy(data)
    matches=[e for e in result["elements"] if e["type"]=="relation" and e["id"]==ident]
    require(len(matches)==1,"Missing source relation")
    rel=matches[0]
    refs=[m for m in rel["members"] if m["type"]=="relation"]
    ignored=[m for m in refs if m.get("role")=="subarea"]
    unresolved=[m for m in refs if m.get("role")!="subarea"]
    rel["members"]=[m for m in rel["members"] if not (m["type"]=="relation" and m.get("role")=="subarea")]
    return result,ignored,unresolved


def actual_places(p,i,region):
    from shapely.geometry import Point
    from shapely.prepared import prep
    g=prep(region);out=[]
    for r in p.settlements:
        y,x=r["latitude"],r["longitude"]
        if g.covers(Point(x,y)):out.append({"record":r,"currentOwnerContains":actual_owner_hits(p.conn,i,y,x)})
    return out


def diagnose(p,t,s,data,home,refs):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from shapely.errors import GEOSException
    from review_india_cross_state_districts import area_km2
    ident=s["relationId"];i=t["record"]["id"]
    d={"relationId":ident,"sourceSha256":s.get("sourceSha256")}
    try:
        filtered,ignored,unresolved=non_geometric_members(data,ident)
        rel=next(e for e in filtered["elements"] if e["type"]=="relation" and e["id"]==ident)
        ways={e["id"]:e for e in filtered["elements"] if e["type"]=="way"}
        member=[m for m in rel["members"] if m["type"]=="way"]
        missing=[m["ref"] for m in member if m["ref"] not in ways or not ways[m["ref"]].get("geometry") or
                 len(ways[m["ref"]].get("nodes",[]))!=len(ways[m["ref"]].get("geometry",[]))]
        endpoints={}
        for role in ("outer","inner"):
            ids=Counter()
            for m in member:
                if m["role"] not in ((role,"") if role=="outer" else (role,)) or m["ref"] in missing:continue
                n=ways[m["ref"]]["nodes"]
                if n and n[0]!=n[-1]:ids.update((n[0],n[-1]))
            endpoints[role]={str(n):c for n,c in ids.items() if c!=2}
        d.update(tags=rel.get("tags",{}),nonGeometricSubareas=ignored,unresolvedNestedMembers=unresolved,
            missingWayIds=missing,ambiguousEndpointDegrees=endpoints)
        if unresolved:return dict(d,error="Boundary/nested members require full recursive source review")
        rel,source,outer,inner=relation_source(filtered,ident)
        old=p.area({i});d.update(sourceGeometryValid=True,outerRingCount=len(outer),innerRingCount=len(inner),
            sourceFullOwnerComparison=compare_owner(p,t,source,home,outer))
        holes=[]
        for j,ring in enumerate(inner):
            h=Polygon([(x,y) for y,x in ring])
            hits=actual_places(p,i,h)
            holes.append({"component":j,"areaKm2":area_km2(h),"insideHomeSOIKm2":area_km2(h.intersection(home)),
                "currentlyCoveredByOwnerKm2":area_km2(h.intersection(old)),"homePackSettlementRepresentatives":hits})
        d["holeReview"]=holes
        # Actual full-owner source area deltas are diagnostic, not authority
        # to expand the state gate or undo previous clipped/partitioned rings.
        gid=t["invalidGeometryIds"][0];bad=parity_area(p.rings[gid][1])
        comps=[Polygon([(x,y) for y,x in ring]) for ring in outer]
        j=max(range(len(comps)),key=lambda j:bad.intersection(comps[j]).area)
        selected=comps[j].intersection(source);extra=selected.difference(bad);lost=bad.difference(selected)
        d["bestComponentDelta"]={"sourceComponent":j,"oldAreaKm2":area_km2(bad),
            "sourceComponentAreaKm2":area_km2(selected),"sourceExtraKm2":area_km2(extra),
            "oldAreaMissingFromSourceKm2":area_km2(lost),
            "extraInsideHomeSOIKm2":area_km2(extra.intersection(home)),
            "lostInsideHomeSOIKm2":area_km2(lost.intersection(home)),
            "extraInsideOtherSOIKm2":{k:area_km2(extra.intersection(g)) for k,g in refs.items() if k!=p.code and extra.intersects(g)}}
        d["storedOwnerSettlementRepresentatives"]=actual_places(p,i,old) if (p.code,i) in FOREIGN|MISSING else []
    except (ValueError,KeyError,GEOSException) as ex:d["error"]=str(ex)
    return d


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","full-relation-review-dir","prior-candidate-dir","soi-states","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    a.add_argument("--historical-osm-date",help="Release publication timestamp ISO UTC; historical search aid only")
    args=a.parse_args();require(not args.output_dir.exists(),"Choose a fresh output directory")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    from shapely.errors import GEOSException
    mp=args.release_dir/"manifest.json";rp=args.source_review_dir/"india-residual-geometry-review.json"
    fr=args.full_relation_review_dir/"india-residual-full-relation-review.json"
    pm=args.prior_candidate_dir/"manifest.json";pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(mp,rp,fr,pm,pq,args.soi_states)))==(MANIFEST,REPORT,FULL,PREVIOUS,PREVIOUS_QA,SOI),"Wrong pinned evidence")
    if args.historical_osm_date:require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",args.historical_osm_date),"Invalid UTC timestamp")
    base={e["id"]:e for e in read(mp)["packs"]};pre={e["id"]:e for e in read(pm)["packs"]}
    original=read(rp);groups=scope(original);reports={p["packId"]:p for p in original["packs"]}
    remaining=[o for o in read(fr)["owners"] if o["record"]["id"] not in PLAN.get(o["packId"],{})]
    require(len(remaining)==23,"Unexpected special-case scope")
    features=feature_list(args.soi_states)
    needed={o["packId"] for o in remaining}|{"MP","JH","TN","HR","KA","MH","HP","JK","PB","GJ"}
    refs={};referrors=[]
    for k in needed:
        try:refs[k]=reference_for(features,base[k]["name"])
        except ValueError as e:referrors.append({"packId":k,"error":str(e)})
    require(all(o["packId"] in refs for o in remaining),"Missing home state reference")
    raw_files={sha256(f):f for f in args.full_relation_review_dir.glob("*-relations-*.json")}
    args.output_dir.mkdir(parents=True)
    result=[];history_errors=[]
    with tempfile.TemporaryDirectory(prefix="residual-special-") as tmp,ExitStack() as stack:
        for k in sorted({o["packId"] for o in remaining}):
            print(f"Reviewing {k} special cases...",flush=True)
            p=Pack(stack,Path(tmp),args.prior_candidate_dir if pre[k]!=base[k] else args.release_dir,pre[k])
            items=[o for o in remaining if o["packId"]==k];ids={o["record"]["id"] for o in items}
            verify_items(p,reports[k],[t for t in groups[k] if t["placeId"] in ids],args.source_review_dir)
            history=None;history_sha=None
            missing=[o for o in items if (k,o["record"]["id"]) in MISSING]
            if args.historical_osm_date and missing:
                query=query_for([{"status":"retained_for_source_review","name":o["record"]["name"],
                    "geometryEvidence":o["storedRingEvidence"]} for o in missing])
                query=query.replace("[out:json]","[out:json][date:"+json.dumps(args.historical_osm_date)+"]",1)
                try:
                    history=fetch(query);path=args.output_dir/f"{k}-historical-osm.json";write(path,history)
                    history_sha=sha256(path)
                except (ValueError,subprocess.CalledProcessError) as ex:history_errors.append({"packId":k,"error":getattr(ex,"stderr",None) or str(ex)})
            for o in items:
                r=o["record"];i=r["id"];key=k,i;reasons=[]
                if r["admin_level"]=="4":reasons.append("state_gate")
                if key in MISSING:reasons.append("no_usable_current_identity")
                if key in FOREIGN:reasons.append("cross_state_assignment")
                if key in LOCAL_MASK:reasons.append("shared_ring_previously_clipped_or_partial")
                if key in NESTED:reasons.append("nested_relation")
                if key in HOLES:reasons.append("source_holes")
                if key==("GJ",3992):reasons.append("ambiguous_member_assembly")
                require(reasons,"Unclassified special case")
                d={"packId":k,"record":r,"invalidGeometryIds":o["invalidGeometryIds"],"reasons":reasons,
                    "relationDiagnostics":[],"authorizedRemoval":False,"authorizedReplacement":False}
                if key in MISSING and history is not None:
                    d["historicalSourceSha256"]=history_sha
                    d["historicalSourceEvidence"]=classify_sources(r,p.raw[i],history["elements"])
                    d["historicalQueryDate"]=args.historical_osm_date
                for s in o["relationReviews"]:
                    source=raw_files.get(s.get("sourceSha256"))
                    if not source:
                        d["relationDiagnostics"].append({"relationId":s["relationId"],"error":"No pinned source file"});continue
                    d["relationDiagnostics"].append(diagnose(p,o,s,read(source),refs[k],refs))
                if key in MISSING:
                    try:d["existingParityAreaSettlementRepresentatives"]=actual_places(p,i,p.area({i}))
                    except (ValueError,GEOSException) as e:d["error"]=str(e)
                result.append(d)
    write(args.output_dir/"india-residual-special-review.json",
        {"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PREVIOUS,
         "fullRelationReviewSha256":FULL,"soiSha256":SOI,"count":len(result),"historicalQueryDate":args.historical_osm_date,
         "source":ENDPOINT,"sourceErrors":history_errors,"referenceErrors":referrors,"owners":result,
         "reviewOnly":True,"databaseModified":False,"releasePublished":False,"authorizedRemovalCount":0,
         "note":"Diagnostic only. Historical release timestamp is an investigation anchor, not confirmed OSM extraction date."})
    print(f"Read-only special review complete: {len(result)} owners; {len(history_errors)} historical source errors",flush=True)

if __name__=="__main__":main()

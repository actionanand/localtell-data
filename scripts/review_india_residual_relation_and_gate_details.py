#!/usr/bin/env python3
"""Read-only per-ring state loss and complete source relation identity review."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile

from apply_india_name_corrections import require
from build_geographic_pack import assemble_rings, format_geometry, simplify_ring
from review_india_admin_source_ways import read, write, TOLERANCE
from review_india_residual_removal_safety import (MANIFEST, REPORT, SOI, Pack,
    NEIGHBORS, RELATIONS, category, classify_report, verify_items, relation_preview, in_box, parity_area)
from stage_india_verified_residual_admin_artifacts import SAFETY
from state_tools import sha256
from test_locality_lookup import contains, parse_ring


def per_gate(p, items, packs, refs, old):
    from shapely.ops import unary_union
    from review_india_cross_state_districts import area_km2
    ids={t["placeId"] for t in items}
    require(ids==set(old["candidateIds"]) and len(p.canonical)==1
            and ids<=p.state_ids-p.canonical,"Invalid gate target set")
    require(all(len(v.canonical)==1 for v in packs.values()),"Ambiguous neighbor canonical boundaries")
    retained=p.area(p.state_ids-ids)
    areas={i:p.area({i}) for i in ids}
    group=unary_union(list(areas.values())).difference(retained)
    require(abs(area_km2(group)-old["gateLossAreaKm2"])<=0.00000001,"Group gate loss changed")
    confirmed_neighbors=unary_union([packs[k].area(packs[k].canonical).intersection(refs[k])
                                     for k in packs if k!=p.code])
    result=[]
    for t in items:
        i=t["placeId"]
        # Worst case: every questioned ring is absent. This prevents the
        # misleading inference that individually redundant overlapping rings
        # can all be deleted together.
        worst=group.intersection(areas[i])
        alone=areas[i].difference(unary_union([retained]+[a for j,a in areas.items() if j!=i]))
        home=area_km2(worst.intersection(refs[p.code]))
        not_confirmed=area_km2(worst.difference(confirmed_neighbors))
        samples=[s for s in old["gateLossSamples"] if i in s["beforeGateIds"]]
        changes=[s for s in old["gateChangedRepresentatives"] if i in s["beforeGateIds"]]
        conflicts=[s for s in samples+changes if p.code in s["insideSOI"]
                   or not any(k in s["insideSOI"] and v for k,v in s["neighborGateIds"].items())]
        same_pack=[s for s in changes if s.get("sourcePack")==p.code]
        result.append({"placeId":i,"name":t["record"]["name"],"geometryIds":[g["geometryId"] for g in t["geometryEvidence"]],
                       "individualGateLossKm2":area_km2(alone),"worstCaseCombinedGateLossKm2":area_km2(worst),
                       "worstCaseLossInHomeSOIKm2":home,"worstCaseLossWithoutNeighborCorroborationKm2":not_confirmed,
                       "worstCaseLossBySOIKm2":{k:area_km2(worst.intersection(ref)) for k,ref in refs.items()},
                       "lossSampleCount":len(samples),"conflictingSampleOrRepresentativeCount":len(conflicts),
                       "gateChangedRepresentatives":changes,"samePackGateLossCount":len(same_pack),
                       "candidateForExplicitReview":home==not_confirmed==0 and not conflicts and not same_pack,
                       "authorizedRemoval":False})
    return result


def relation_rings(data, ident):
    rel=[e for e in data["elements"] if e["type"]=="relation" and e["id"]==ident]
    require(len(rel)==1,"Relation identity differs")
    r=rel[0]
    ways={}; endpoints={}
    for e in data["elements"]:
        if e["type"]!="way": continue
        n=e.get("nodes",[]); g=e.get("geometry",[])
        if len(n)<2 or len(n)!=len(g) or any("lat" not in v or "lon" not in v for v in g): continue
        ways[e["id"]]=[(v["lat"],v["lon"]) for v in g]
        endpoints[e["id"]]=(n[0],n[-1])
    require(not any(m["type"]=="relation" or (m["type"]=="way" and m["role"] not in ("outer",""))
                    for m in r["members"]),"Cannot represent nested relations or holes safely")
    refs=[m["ref"] for m in r["members"] if m["type"]=="way"]
    rings=assemble_rings(refs,ways,endpoints)
    require(bool(rings),"Incomplete relation outer chains")
    return r,refs,rings


def inspect_relation(p,t,prior,relation_evidence,path):
    from shapely.geometry import Polygon, MultiPolygon, Point
    from shapely.ops import unary_union
    from review_india_cross_state_districts import area_km2
    ident=relation_evidence["relationId"]
    require(sha256(path)==relation_evidence["sourceSha256"],"Wrong raw relation evidence")
    data=read(path)
    require(not data.get("remark") and data.get("osm3s",{}).get("timestamp_osm_base")==relation_evidence["osmBaseTimestamp"],
            "Incomplete relation response")
    preview=relation_preview(data,ident)
    require(all(preview[k]==relation_evidence[k] for k in preview),"Relation evidence changed")
    rel,refs,rings=relation_rings(data,ident)
    r=t["record"]; match=t["sourceEvidence"]["ringMatches"]
    member_ids=[v[0]["osmId"] for v in match.values()]
    require(rel["tags"]["name"]==r["name"] and set(member_ids)<=set(refs),"Source way not part of same-name relation")
    # Preserve the unabridged closed source geometry at schema-v3 precision.
    raw=[format_geometry(v) for v in rings]
    quantized=[parse_ring(v) for v in raw]
    polys=[Polygon([(x,y) for y,x in v]) for v in quantized]
    require(all(g.is_valid and not g.is_empty and g.area>0 for g in polys),"Invalid quantized source ring")
    joined=MultiPolygon(polys)
    require(joined.is_valid and not joined.is_empty,"Invalid combined source geometry")
    simplified=[]
    for ring in rings:
        simple=simplify_ring(ring,TOLERANCE)
        if simple:
            poly=Polygon([(x,y) for y,x in parse_ring(format_geometry(simple))])
            if poly.is_valid and not poly.is_empty and poly.area>0: simplified.append(poly)
    simp=MultiPolygon(simplified) if len(simplified)==len(polys) else None
    if simp is not None and not simp.is_valid: simp=None
    original=p.area({r["id"]})
    # Any peer must be examined, not assumed to be a duplicate because of name.
    peers=[]
    for z in prior["sameNameStoredPeers"]:
        j=z["id"]; require(p.rows[j]==z,"Stored peer changed")
        area=p.area({j})
        peers.append({"record":z,"geometryIds":sorted(p.raw[j]),"geometryCount":len(p.raw[j]),
                      "allStoredRingsValid":all(Polygon([(x,y) for y,x in p.rings[g][1]]).is_valid for g in p.raw[j]),
                      "areaKm2":area_km2(area),"sourceRelationOverlapKm2":area_km2(area.intersection(joined)),
                      "sourceRelationMissingFromPeerKm2":area_km2(joined.difference(area)),
                      "peerOutsideSourceRelationKm2":area_km2(area.difference(joined)),
                      "equalsFullSourceGeometry":area.equals(joined),
                      "equalsBuilderSimplifiedSourceGeometry":bool(simp is not None and area.equals(simp)),
                      "pointCoveredByFullRelation":bool(joined.covers(Point(z["longitude"],z["latitude"]))) if z["latitude"] is not None else None})
    west,south,east,north=joined.union(original).bounds
    samples=[]
    counts=Counter()
    for z in p.settlements:
        y,x=z["latitude"],z["longitude"]
        if not in_box(y,x,(south,west,north,east)): continue
        before=r["id"] in p.hits(y,x)
        after=any(contains(v,y,x) for v in quantized)
        if before or after:
            counts["oldContained"]+=int(before); counts["relationContained"]+=int(after)
            if before!=after:
                counts["changedContainment"]+=1
                if r["place_type"]!="administrative_boundary": samples.append({"record":z,"oldFalseRingContains":before,"sourceRelationContains":after})
    return {"packId":p.code,"record":r,"matchedMemberWayIds":member_ids,"relationId":ident,
            "memberWayIds":refs,"relationSourceSha256":sha256(path),"tags":rel["tags"],
            "quantizedFullRelationRings":raw,"validOuterRingCount":len(polys),"hasHoles":False,
            "originalFalseAreaKm2":area_km2(original),"fullRelationAreaKm2":area_km2(joined),
            "oldAreaOutsideRelationKm2":area_km2(original.difference(joined)),
            "relationAreaMissingFromOldKm2":area_km2(joined.difference(original)),
            "ownerPointCoveredByRelation":any(contains(v,r["latitude"],r["longitude"]) for v in quantized),
            "sameNamePeerGeometryEvidence":peers,"settlementContainmentCounts":dict(counts),
            "settlementContainmentChanges":samples,
            "note":"No replacement or deduplication authorized; verify identity and actual lookup impacts before staging."}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","safety-review-dir","soi-states","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args()
    require(not args.output_dir.exists(),"Choose a fresh output directory")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    mp=args.release_dir/"manifest.json"; rp=args.source_review_dir/"india-residual-geometry-review.json"
    sp=args.safety_review_dir/"india-residual-removal-safety.json"
    require((sha256(mp),sha256(rp),sha256(sp),sha256(args.soi_states))==(MANIFEST,REPORT,SAFETY,SOI),"Wrong pinned baseline")
    original=read(rp); safety=read(sp); _,groups=classify_report(original)
    entries={e["id"]:e for e in read(mp)["packs"]}
    origpacks={v["packId"]:v for v in original["packs"]}
    need={k for v in NEIGHBORS.values() for k in v}|{"HR"}
    features=feature_list(args.soi_states)
    refs={k:reference_for(features,entries[k]["name"]) for k in need if k!="HR"}
    args.output_dir.mkdir(parents=True)
    gates={}; relations=[]
    with tempfile.TemporaryDirectory(prefix="residual-relation-gate-") as tmp,ExitStack() as stack:
        packs={k:Pack(stack,Path(tmp),args.release_dir,entries[k]) for k in sorted(need)}
        for k in ("KL","TN"):
            items=[t for t in groups[k] if category(t)=="state_gate"]
            verify_items(packs[k],origpacks[k],items,args.source_review_dir)
            gates[k]=per_gate(packs[k],items,{j:packs[j] for j in NEIGHBORS[k]},
                              {j:refs[j] for j in NEIGHBORS[k]},safety["stateGateReviews"][k])
            print(k,json.dumps([{x:v[x] for x in ("placeId","worstCaseLossInHomeSOIKm2",
                        "worstCaseLossWithoutNeighborCorroborationKm2","candidateForExplicitReview")} for v in gates[k]]),flush=True)
        for (k,i),ident in RELATIONS.items():
            t=next(t for t in groups[k] if t["placeId"]==i)
            verify_items(packs[k],origpacks[k],[t],args.source_review_dir)
            prior=next(v for v in safety["otherOpenWayReviews"] if v["packId"]==k and v["record"]["id"]==i)
            rel=next(v for v in safety["relationReviews"] if v["relationId"]==ident)
            require(rel["allMemberChainsAssembled"] and not rel["innerWayIds"] and not rel["unsupportedMembers"],"Incomplete relation")
            result=inspect_relation(packs[k],t,prior,rel,args.safety_review_dir/f"{k}-{ident}-relation-osm.json")
            relations.append(result)
            print(k,i,json.dumps({x:result[x] for x in ("ownerPointCoveredByRelation","fullRelationAreaKm2","settlementContainmentCounts")}),flush=True)
    result={"sourceManifestSha256":MANIFEST,"sourceReviewSha256":REPORT,"safetyReviewSha256":SAFETY,"soiSha256":SOI,
            "stateGateDetails":gates,"relationDetails":relations,"authorizedRemovalCount":0,
            "reviewOnly":True,"databaseModified":False,"releasePublished":False}
    write(args.output_dir/"india-residual-relation-gate-details.json",result)

if __name__=="__main__": main()

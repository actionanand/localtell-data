#!/usr/bin/env python3
"""Diagnostic local state gate alternatives and Gurugram district identity; no DB writes."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile

from apply_india_name_corrections import require
from build_geographic_pack import format_geometry
from review_india_admin_source_ways import read,write
from review_india_residual_removal_safety import (Pack, MANIFEST, REPORT, SOI, NEIGHBORS,
    verify_items, classify_report, category, in_box)
from review_india_residual_relation_and_gate_details import inspect_relation
from review_india_residual_geometry import polygon_parts
from stage_india_residual_settlement_relations import DETAILS
from stage_india_verified_residual_admin_artifacts import SAFETY
from screen_india_packs import norm
from state_tools import sha256
from test_locality_lookup import parse_ring,contains


def encode_preview_ring(points, roundtrip_precision=False):
    if not roundtrip_precision:
        return format_geometry(points)
    # Serialize the actual binary64 coordinates without seven-decimal rounding.
    # This is only a numerical preview, not additional survey accuracy.
    return ";".join(f"{float(y)!r},{float(x)!r}" for y,x in points)


def preview_state(p, items, neighbors, refs, prior, roundtrip_precision=False, ring_sink=None):
    from shapely.geometry import Polygon, Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    from review_india_cross_state_districts import area_km2
    ids={t["placeId"] for t in items}
    require(ids==set(prior["candidateIds"]) and len(p.canonical)==1 and ids<=p.state_ids-p.canonical,
            "State target scope differs")
    require(all(len(v.canonical)==1 for v in neighbors.values()),"Missing canonical neighbor")
    retained=p.area(p.state_ids-ids)
    loss=p.area(ids).difference(retained)
    require(abs(area_km2(loss)-prior["gateLossAreaKm2"])<=1e-8,"Gate loss reproduction differs")
    neighbor_agreement=unary_union([v.area(v.canonical).intersection(refs[k]) for k,v in neighbors.items() if k!=p.code])
    home=loss.intersection(refs[p.code])
    confirmed_foreign=loss.intersection(neighbor_agreement).difference(refs[p.code])
    uncertain=loss.difference(unary_union([home,confirmed_foreign]))
    # A diagnostic continuity patch, NOT an authoritative new boundary:
    # retain all home-reference and unresolved prior lookup coverage.
    preserve=loss.difference(confirmed_foreign)
    parts,nonpoly=polygon_parts(preserve)
    rounded=[]; failures=[]; rings=[]
    for i,g in enumerate(parts):
        if g.interiors:
            failures.append({"part":i,"areaKm2":area_km2(g),"reason":"hole not supported in schema-v3"}); continue
        raw=encode_preview_ring([(y,x) for x,y in g.exterior.coords],roundtrip_precision)
        try:
            r=parse_ring(raw); q=Polygon([(x,y) for y,x in r])
            require(q.is_valid and not q.is_empty and q.area>0,"rounded ring invalid")
            rounded.append(q); rings.append(raw)
        except ValueError as e:
            failures.append({"part":i,"areaKm2":area_km2(g),"reason":str(e)})
    if ring_sink is not None: ring_sink.extend(rings)
    patch=unary_union(rounded)
    combined=retained.union(patch)
    before=p.area(p.state_ids)
    actual_loss=before.difference(combined)
    added=combined.difference(before)
    boxes=[g["bbox"] for t in items for g in t["geometryEvidence"]]
    home_ref=prep(refs[p.code]); foreign={k:prep(refs[k]) for k in neighbors if k!=p.code}
    parsed=[parse_ring(raw) for raw in rings]
    def compare(y,x):
        old=p.hits(y,x)&p.state_ids
        new=bool(old-ids) or any(contains(v,y,x) for v in parsed)
        if bool(old)==new: return None
        q=Point(x,y)
        return {"latitude":y,"longitude":x,"before":bool(old),"previewAfter":new,
                "insideHomeSOI":home_ref.covers(q),
                "neighborCorroboration":[k for k,ref in foreign.items() if ref.covers(q) and
                   neighbors[k].hits(y,x)&neighbors[k].canonical]}
    changes=[]; samplechanges=[]; tested=Counter(); visited=set()
    for k,v in neighbors.items():
        for r in v.settlements:
            tested[k]+=1
            y,x=r["latitude"],r["longitude"]
            if not any(in_box(y,x,b) for b in boxes):continue
            result=compare(y,x)
            if result: changes.append(dict(result,sourcePack=k,record=r))
    for b in boxes:
        for iy in range(21):
            for ix in range(21):
                y=b[0]+(b[2]-b[0])*iy/20; x=b[1]+(b[3]-b[1])*ix/20
                key=(round(y,9),round(x,9))
                if key in visited:continue
                visited.add(key)
                result=compare(y,x)
                if result:samplechanges.append(result)
    conflicts=[v for v in changes+samplechanges if v["previewAfter"] or v["insideHomeSOI"]
               or not v["neighborCorroboration"] or v.get("sourcePack")==p.code]
    return {"canonicalOwnerIds":sorted(p.canonical),"candidateIds":sorted(ids),"gateLossKm2":area_km2(loss),
            "homeReferenceSupportKm2":area_km2(home),"confirmedNeighborOnlyKm2":area_km2(confirmed_foreign),
            "uncertainCoverageKm2":area_km2(uncertain),"preservationPreviewKm2":area_km2(preserve),
            "polygonPartCount":len(parts),"nonPolygonParts":nonpoly,"unrepresentableParts":failures,
            "quantizedRingCount":len(rings),"missingFromPreservationPreviewKm2":area_km2(preserve.difference(patch)),
            "outsidePreservationPreviewKm2":area_km2(patch.difference(preserve)),
            "previewLostHomeSOIKm2":area_km2(actual_loss.intersection(refs[p.code])),
            "previewLossOutsideConfirmedNeighborKm2":area_km2(actual_loss.difference(confirmed_foreign)),
            "previewAddedAreaKm2":area_km2(added),"settlementRepresentativesScanned":dict(tested),
            "changedRepresentativeGates":changes,"gridSamples":len(visited),"changedGridGates":samplechanges,
            "conflictingGateChanges":conflicts,"authorizedRemoval":False,
            "note":"Only a compatibility preview; unresolved coverage has not been certified. Quantization, holes, sampling and source disagreement must be addressed before any replacement."}


def review_gurgaon(p, d):
    from shapely.geometry import Polygon, Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    from review_india_cross_state_districts import area_km2
    raw=[parse_ring(v) for v in d["quantizedFullRelationRings"]]
    relation=unary_union([Polygon([(x,y) for y,x in v]) for v in raw])
    aliases={norm(d["record"]["name"]),norm(d["tags"]["official_name"])}
    peers=[]
    for i,r in p.rows.items():
        if r["place_type"]!="administrative_boundary" or r["admin_level"]!="5" or norm(r["name"]) not in aliases:
            continue
        area=p.area({i})
        peers.append({"record":r,"geometryIds":sorted(p.raw[i]),
                      "allStoredRingsValid":all(Polygon([(x,y) for y,x in p.rings[g][1]]).is_valid for g in p.raw[i]),
                      "areaKm2":area_km2(area),"sourceOverlapKm2":area_km2(relation.intersection(area)),
                      "sourceMissingFromOwnerKm2":area_km2(relation.difference(area)),
                      "ownerOutsideSourceKm2":area_km2(area.difference(relation)),
                      "repInsideSourceRelation":bool(relation.covers(Point(r["longitude"],r["latitude"]))) if r["latitude"] is not None and r["longitude"] is not None else None})
    containment=Counter(); disagreed=[]; prepared=prep(relation)
    for r in p.settlements:
        if prepared.covers(Point(r["longitude"],r["latitude"])):
            containment[r["district"]]+=1
            if norm(r["district"]) not in aliases:disagreed.append(r)
    return {"sourceRelationId":d["relationId"],"sourceAreaKm2":area_km2(relation),
            "candidateOwners":peers,"sourceRelationSettlementDistrictCounts":dict(containment),
            "sourceRelationSettlementDistrictDisagreements":disagreed,"authorizedRemoval":False}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","safety-review-dir","relation-details","soi-states","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    a.add_argument("--roundtrip-precision",action="store_true",help="Preview full binary64 serialization, without DB writes")
    args=a.parse_args(); require(not args.output_dir.exists(),"Choose fresh output directory")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    mp=args.release_dir/"manifest.json"; rp=args.source_review_dir/"india-residual-geometry-review.json"
    sp=args.safety_review_dir/"india-residual-removal-safety.json"
    require((sha256(mp),sha256(rp),sha256(sp),sha256(args.relation_details),sha256(args.soi_states))==
            (MANIFEST,REPORT,SAFETY,DETAILS,SOI),"Wrong pinned inputs")
    original=read(rp); safety=read(sp); detail=read(args.relation_details); _,groups=classify_report(original)
    entries={e["id"]:e for e in read(mp)["packs"]}; reports={p["packId"]:p for p in original["packs"]}
    need={k for v in NEIGHBORS.values() for k in v}|{"HR"}
    features=feature_list(args.soi_states); refs={k:reference_for(features,entries[k]["name"]) for k in need if k!="HR"}
    args.output_dir.mkdir(parents=True)
    result={}
    with tempfile.TemporaryDirectory(prefix="residual-state-replacement-") as tmp,ExitStack() as stack:
        packs={k:Pack(stack,Path(tmp),args.release_dir,entries[k]) for k in sorted(need)}
        for k in ("KL","TN"):
            items=[t for t in groups[k] if category(t)=="state_gate"]
            verify_items(packs[k],reports[k],items,args.source_review_dir)
            result[k]=preview_state(packs[k],items,{j:packs[j] for j in NEIGHBORS[k]},
                                    {j:refs[j] for j in NEIGHBORS[k]},safety["stateGateReviews"][k],args.roundtrip_precision)
            print(k,json.dumps({x:result[k][x] for x in ("homeReferenceSupportKm2","confirmedNeighborOnlyKm2",
                      "uncertainCoverageKm2","quantizedRingCount","previewLostHomeSOIKm2",
                      "previewAddedAreaKm2","previewLossOutsideConfirmedNeighborKm2")}),flush=True)
        p=packs["HR"]; t=next(t for t in groups["HR"] if t["placeId"]==2472)
        d=next(t for t in detail["relationDetails"] if t["record"]["id"]==2472)
        prior=next(t for t in safety["otherOpenWayReviews"] if t["record"]["id"]==2472 and t["packId"]=="HR")
        rel=next(t for t in safety["relationReviews"] if t["relationId"]==3577685)
        verify_items(p,reports["HR"],[t],args.source_review_dir)
        require(inspect_relation(p,t,prior,rel,args.safety_review_dir/"HR-3577685-relation-osm.json")==d,"District source evidence differs")
        gurgaon=review_gurgaon(p,d)
        print("HR",json.dumps({"candidateOwners":len(gurgaon["candidateOwners"]),
              "districtCounts":gurgaon["sourceRelationSettlementDistrictCounts"]}),flush=True)
    write(args.output_dir/"india-residual-state-replacement-review.json",
          {"manifestSha256":MANIFEST,"detailsSha256":DETAILS,"soiSha256":SOI,"statePreview":result,
           "gurugramDistrictReview":gurgaon,"reviewOnly":True,"databaseModified":False,
           "releasePublished":False,"authorizedRemovalCount":0,
           "coordinatePrecision":"binary64-roundtrip" if args.roundtrip_precision else "generator-seven-decimal"})

if __name__=="__main__":main()

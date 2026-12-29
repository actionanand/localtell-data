#!/usr/bin/env python3
"""Read-only full-source diagnostic for the 45 remaining non-state-patch rings."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import tempfile

from apply_india_name_corrections import require
from build_geographic_pack import assemble_rings, format_geometry, simplify_ring
from review_india_admin_source_ways import read, write, fetch, ENDPOINT, TOLERANCE, ring_fingerprint
from review_india_residual_removal_safety import Pack, MANIFEST, REPORT, SOI, verify_items, category, parity_area
from stage_india_residual_state_replacements import PRIOR_MANIFEST, PRIOR_QA
from stage_india_admin_open_ways import geometry_inventory
from state_tools import sha256
from test_locality_lookup import parse_ring

EXPECTED={"BR":2,"CG":1,"GA":3,"GJ":7,"LA":6,"LD":2,"MH":1,"MP":9,"PB":3,"PY":3,"RJ":5,"TS":3}


def scope(report):
    result={}
    for p in report["packs"]:
        items=[t for t in p["candidateOwners"] if category(t)=="unconfirmed" and
               any(g["screenedInvalid"] for g in t["geometryEvidence"]) and
               not (p["packId"]=="BR" and t["placeId"]==1690)]
        if items:result[p["packId"]]=items
    require({k:sum(g["screenedInvalid"] for t in v for g in t["geometryEvidence"])
             for k,v in result.items()}==EXPECTED,"Unresolved inventory changed")
    return result


def relation_source(data, ident):
    """Assemble complete role-aware geometry; no forced closing or make-valid."""
    from shapely.geometry import Polygon, MultiPolygon
    from shapely.validation import explain_validity
    found=[e for e in data["elements"] if e["type"]=="relation" and e["id"]==ident]
    require(len(found)==1,"Missing or duplicate relation")
    rel=found[0]; members=rel["members"]
    require(not any(m["type"]=="relation" for m in members),"Nested member relation; needs separate review")
    require(all(m["role"] in ("","outer","inner") for m in members if m["type"]=="way"),
            "Unsupported member way roles")
    ways={};ends={}
    for e in data["elements"]:
        if e["type"]!="way":continue
        n=e.get("nodes",[]);g=e.get("geometry",[])
        if len(n)<2 or len(n)!=len(g) or any("lat" not in v or "lon" not in v for v in g):continue
        ways[e["id"]]=[(v["lat"],v["lon"]) for v in g];ends[e["id"]]=n[0],n[-1]
    outer=[m["ref"] for m in members if m["type"]=="way" and m["role"] in ("","outer")]
    inner=[m["ref"] for m in members if m["type"]=="way" and m["role"]=="inner"]
    require(not set(outer)&set(inner),"Conflicting member roles")
    outer_rings=assemble_rings(outer,ways,ends); inner_rings=assemble_rings(inner,ways,ends) if inner else []
    require(outer_rings and (not inner or inner_rings),"Incomplete or ambiguous ring assembly")
    shells=[Polygon([(x,y) for y,x in r]) for r in outer_rings]
    holes=[Polygon([(x,y) for y,x in r]) for r in inner_rings]
    require(all(g.is_valid and not g.is_empty and g.area>0 for g in shells+holes),
            "Invalid full source rings: "+str([explain_validity(g) for g in shells+holes if not g.is_valid])[:800])
    assigned=[[] for _ in shells]
    for g in holes:
        owners=[i for i,s in enumerate(shells) if s.contains(g)]
        require(len(owners)==1,"Ambiguous or uncovered inner ring")
        assigned[owners[0]].append(list(g.exterior.coords))
    polys=[Polygon(list(s.exterior.coords),assigned[i]) for i,s in enumerate(shells)]
    whole=MultiPolygon(polys)
    require(whole.is_valid and not whole.is_empty,"Invalid full source multipolygon: "+explain_validity(whole))
    return rel,whole,outer_rings,inner_rings


def owner_geometry_evidence(t):
    """Read the raw screening owner or its normalized full-relation report form."""
    raw=t.get("geometryEvidence")
    stored=t.get("storedRingEvidence")
    require(raw is not None or stored is not None,"Missing owner geometry evidence")
    require(raw is None or stored is None or raw==stored,"Conflicting owner geometry evidence")
    evidence=raw if raw is not None else stored
    require(isinstance(evidence,list) and bool(evidence),"Empty owner geometry evidence")
    return evidence


def ring_diagnostics(p,t,source_rings,source):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from review_india_cross_state_districts import area_km2
    # Report best component overlap for each invalid ring, not deletion authority.
    shapes=[];invalid_simplified=0
    for ring in source_rings:
        raw=format_geometry(ring);s=simplify_ring(ring,TOLERANCE)
        g=Polygon([(x,y) for y,x in ring])
        simp=Polygon([(x,y) for y,x in parse_ring(format_geometry(s))]) if s else None
        if simp is None or not simp.is_valid:invalid_simplified+=1
        shapes.append((g,ring_fingerprint(raw),ring_fingerprint(format_geometry(s)) if s else None))
    results=[]
    for e in owner_geometry_evidence(t):
        if not e["screenedInvalid"]:continue
        gid=e["geometryId"];orig=parity_area(p.rings[gid][1])
        overlaps=[]
        for j,(g,raw_sha,simp_sha) in enumerate(shapes):
            if not orig.intersects(g):continue
            inter=area_km2(orig.intersection(g))
            if inter or e["geometrySha256"] in (raw_sha,simp_sha):
                overlaps.append({"sourceComponent":j,"overlapKm2":inter,
                    "sourceComponentKm2":area_km2(g),"fullRingSha256":raw_sha,
                    "builderSimplifiedRingSha256":simp_sha,"exactSerializationMatch":e["geometrySha256"] in (raw_sha,simp_sha)})
        results.append({"geometryId":gid,"oldParityAreaKm2":area_km2(orig),
            "sourceOverlapKm2":area_km2(orig.intersection(source)),
            "bestSourceComponents":sorted(overlaps,key=lambda z:z["overlapKm2"],reverse=True)[:5]})
    return {"invalidStoredRingComparison":results,"sourceComponentsInvalidAfterBuilderSimplification":invalid_simplified}


def compare_owner(p,t,source,home,source_rings):
    from shapely.geometry import Point
    from shapely.prepared import prep
    from review_india_cross_state_districts import area_km2
    owner=t["record"];old=p.area({owner["id"]})
    a,b=prep(old),prep(source);counts=Counter();examples=[]
    for r in p.settlements:
        q=Point(r["longitude"],r["latitude"])
        x,y=a.covers(q),b.covers(q)
        counts["oldCovered"]+=int(x);counts["sourceCovered"]+=int(y)
        if x!=y:
            counts["lost" if x else "added"]+=1
            if len(examples)<20:examples.append({"record":r,"old":x,"source":y})
    return {"oldParityAreaKm2":area_km2(old),"sourceAreaKm2":area_km2(source),
        "intersectionKm2":area_km2(old.intersection(source)),"oldOutsideSourceKm2":area_km2(old.difference(source)),
        "sourceOutsideOldKm2":area_km2(source.difference(old)),
        "sourceInsideHomeSOIKm2":area_km2(source.intersection(home)) if home is not None else None,
        "sourceOutsideHomeSOIKm2":area_km2(source.difference(home)) if home is not None else None,
        "ownerPointCovered":bool(source.covers(Point(owner["longitude"],owner["latitude"]))) if owner["latitude"] is not None else None,
        "diagnosticRepresentativeCounts":dict(counts),"changedRepresentativeExamples":examples,
        **ring_diagnostics(p,t,source_rings,source)}


def review_relation(p,t,ident,data,home):
    from shapely.errors import GEOSException
    result={"relationId":ident}
    try:
        rel,source,outer,inner=relation_source(data,ident)
        tags=rel.get("tags",{});result.update(tags=tags,outerRingCount=len(outer),innerRingCount=len(inner),
            sourceGeometryValid=True,flatSchemaCanRepresentHoles=not inner,
            exactName=tags.get("name")==t["record"]["name"],
            sourceAdminLevelMatches=tags.get("admin_level")==t["record"]["admin_level"])
        result.update(compare_owner(p,t,source,home,outer))
    except (ValueError,KeyError,RuntimeError,GEOSException) as ex:
        result["error"]=str(ex)
    return result


def review_way(p,t,way,home):
    from shapely.geometry import Polygon
    from shapely.validation import explain_validity
    i=way["id"];g=way.get("geometry",[]);n=way.get("nodes",[])
    r={"wayId":i,"tags":way.get("tags",{}),"nodeCount":len(n)}
    if len(n)<4 or len(n)!=len(g) or n[0]!=n[-1] or g[0]!=g[-1]:
        return dict(r,error="Not a proven closed full source ring")
    points=[(v["lat"],v["lon"]) for v in g]
    poly=Polygon([(x,y) for y,x in points])
    r.update(sourceGeometryValid=bool(poly.is_valid and not poly.is_empty and poly.area>0),validityReason=explain_validity(poly))
    if r["sourceGeometryValid"]:r.update(compare_owner(p,t,poly,home,[points]))
    return r


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","prior-candidate-dir","soi-states","output-dir"):
        a.add_argument("--"+n,type=Path,required=True)
    a.add_argument("--skip-fetch",action="store_true",help="Review stored exact-way evidence only")
    args=a.parse_args();require(not args.output_dir.exists(),"Choose fresh output directory")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    src=args.release_dir/"manifest.json";rp=args.source_review_dir/"india-residual-geometry-review.json"
    pm=args.prior_candidate_dir/"manifest.json";pq=args.prior_candidate_dir/"publication-review.json"
    require(tuple(map(sha256,(src,rp,args.soi_states,pm,pq)))==(MANIFEST,REPORT,SOI,PRIOR_MANIFEST,PRIOR_QA),"Wrong pinned inputs")
    old={e["id"]:e for e in read(src)["packs"]};prior={e["id"]:e for e in read(pm)["packs"]}
    report=read(rp);groups=scope(report);reports={p["packId"]:p for p in report["packs"]}
    features=feature_list(args.soi_states);refs={};reference_errors=[]
    for k in groups:
        try:refs[k]=reference_for(features,old[k]["name"])
        except ValueError as ex:
            refs[k]=None;reference_errors.append({"packId":k,"error":str(ex)})
    args.output_dir.mkdir(parents=True)
    result=[];errors=[]
    with tempfile.TemporaryDirectory(prefix="residual-full-relations-") as tmp,ExitStack() as stack:
        for code,items in sorted(groups.items()):
            print(f"Reviewing {code}: {len(items)} remaining source owners",flush=True)
            p=Pack(stack,Path(tmp),args.prior_candidate_dir if prior[code]!=old[code] else args.release_dir,prior[code])
            require(len(geometry_inventory(p.conn,p.rows)[1])==EXPECTED[code],"Unexpected remaining invalid inventory")
            verify_items(p,reports[code],items,args.source_review_dir)
            data=read(args.source_review_dir/f"{code}-osm.json")
            ways={e["id"]:e for e in data["elements"] if e["type"]=="way"}
            refs_ids=sorted({r["osmId"] for t in items for r in t["sourceEvidence"]["exactNameRelations"]})
            rel_sources={}
            # At most three relation IDs per request, with per-batch failure
            # isolation; a missing source is never grounds for deletion.
            if not args.skip_fetch:
                for start in range(0,len(refs_ids),3):
                    ids=refs_ids[start:start+3]; path=args.output_dir/f"{code}-relations-{start//3+1}.json"
                    query=f"[out:json][timeout:80];rel(id:{','.join(map(str,ids))})->.r;.r out body;way(r.r);out body geom;"
                    try:
                        d=fetch(query);write(path,d);stamp=d.get("osm3s",{}).get("timestamp_osm_base")
                        require(stamp is not None,"Missing OSM source timestamp")
                        for ident in ids:rel_sources[ident]=(d,path,stamp)
                    except (ValueError,subprocess.CalledProcessError) as ex:
                        errors.append({"packId":code,"relationIds":ids,"error":getattr(ex,"stderr",None) or str(ex)})
            from shapely.errors import GEOSException
            for t in items:
                d={"packId":code,"record":t["record"],"invalidGeometryIds":[g["geometryId"] for g in t["geometryEvidence"] if g["screenedInvalid"]],
                    "storedRingEvidence":t["geometryEvidence"],"exactNameRelationEvidence":t["sourceEvidence"]["exactNameRelations"],
                    "exactNameWayEvidence":t["sourceEvidence"]["exactNameWays"],"closedWayReviews":[],"relationReviews":[],
                    "authorizedRemoval":False,"authorizedReplacement":False}
                for w in sorted({m["osmId"] for v in t["sourceEvidence"]["ringMatches"].values() for m in v if not m["openGeometry"]}):
                    try:
                        d["closedWayReviews"].append(review_way(p,t,ways[w],refs[code]))
                    except (ValueError,KeyError,GEOSException) as ex:
                        d["closedWayReviews"].append({"wayId":w,"error":str(ex)})
                for rel in t["sourceEvidence"]["exactNameRelations"]:
                    ident=rel["osmId"]
                    if ident not in rel_sources:
                        d["relationReviews"].append({"relationId":ident,"error":"Source request skipped or failed"});continue
                    raw,path,stamp=rel_sources[ident]
                    d["relationReviews"].append(dict(review_relation(p,t,ident,raw,refs[code]),
                        sourceSha256=sha256(path),osmBaseTimestamp=stamp))
                result.append(d)
                print(f"  {t['placeId']} {t['record']['name']}: {len(d['closedWayReviews'])} closed-way / {len(d['relationReviews'])} relation reviews",flush=True)
    result={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PRIOR_MANIFEST,"sourceReviewSha256":REPORT,
        "soiSha256":SOI,"source":ENDPOINT,"remainingInvalidRingCount":sum(EXPECTED.values()),"ownerCount":len(result),
        "relationFetchSkipped":args.skip_fetch,"sourceErrors":errors,"referenceErrors":reference_errors,"owners":result,"reviewOnly":True,
        "databaseModified":False,"releasePublished":False,"authorizedRemovalCount":0,
        "note":"Relation/closed-way source comparisons are diagnostic. Exact name alone is not identity; source holes, geometry changes, hierarchy and true boundary membership must be reviewed. Representative counts use Shapely, not the client resolver."}
    write(args.output_dir/"india-residual-full-relation-review.json",result)
    print(json.dumps({k:v for k,v in result.items() if k!="owners"},indent=2),flush=True)

if __name__=="__main__":main()

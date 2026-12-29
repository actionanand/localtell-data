#!/usr/bin/env python3
"""Retry only the four held GA/GJ rings using conservative angular area bounds.

The previous equal-area CRS check measures straight projected chords rather
than the client lon/lat edges. Keep the same 0.01 m² tolerance, evaluating a
rigorous upper bound on surface area of the actual lon/lat overlay instead.
No newly sourced outline, metadata change, or place deletion is authorized.
"""
import argparse
from contextlib import ExitStack, closing
from fractions import Fraction
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require
from review_india_admin_source_ways import read,write,ring_fingerprint
from review_india_residual_removal_safety import Pack, MANIFEST, REPORT, SOI, verify_items, parity_area
from review_india_residual_state_replacement import encode_preview_ring
from stage_india_admin_open_ways import geometry_inventory
from stage_india_residual_source_rings import FULL
from stage_india_residual_special_topology import (SPECIAL, REPAIR, polygons, polygons_from_collection,
    confirmed_relation, apply, continuity_checks)
from stage_uttarakhand_final_names import rows,table
from state_tools import sha256,gzip_deterministic,gzip_matches
from test_locality_lookup import parse_ring

PRIOR="000275e41c1fd4c2d2587d926569c5cf719e138b9cedd96a8f029f42dc5cf453"
PRIOR_QA="374fa39e8b77cbf5003b70ca6e16dc16be6c411efc8e8225a5b5f070fab940d9"
TARGET={k:REPAIR[k] for k in ("GA","GJ")}
LIMIT=Fraction(1,100_000_000) # km² = 0.01 m²
# WGS84 ellipsoid surface area per square degree is less than 12500 km²
# everywhere (each metric scale <= 111.7 km/degree). Conservative,
# independent of a projected vertex chord or the latitude of a sliver.
MAX_SCALE=12500


def exact_ring_area(coords):
    """Exact rational shoelace of the binary64 lon/lat vertices."""
    pts=[(Fraction(x),Fraction(y)) for x,y in coords]
    require(pts and pts[0]==pts[-1],"Not a closed overlay ring")
    x0,y0=pts[0]
    return abs(sum((x-x0)*(v-y0)-(u-x0)*(y-y0)
                   for (x,y),(u,v) in zip(pts,pts[1:])))/2


def exact_angular_area(g):
    if g.is_empty:return Fraction(0)
    if g.geom_type=="Polygon":
        area=exact_ring_area(g.exterior.coords)-sum(exact_ring_area(h.coords) for h in g.interiors)
        require(area>=0,"Invalid exact polygon area")
        return area
    if g.geom_type in ("MultiPolygon","GeometryCollection"):
        return sum((exact_angular_area(v) for v in g.geoms),Fraction(0))
    require(g.geom_type in ("Point","MultiPoint","LineString","MultiLineString","LinearRing"),"Unsupported overlay shape")
    return Fraction(0)


def equivalent(a,b):
    from review_india_cross_state_districts import area_km2
    require(a.is_valid and b.is_valid and not a.is_empty and not b.is_empty,"Invalid equivalent area")
    result={}
    for name,d in (("loss",a.difference(b)),("gain",b.difference(a))):
        require(d.is_valid,"Invalid overlay difference")
        angular=exact_angular_area(d)
        bound=angular*MAX_SCALE
        result[name]={"angularAreaDeg2":float(angular),"conservativeUpperBoundKm2":float(bound),
                      "projectedChordAreaKm2":area_km2(d),"upperBoundNumerator":bound.numerator,
                      "upperBoundDenominator":bound.denominator}
        require(bound<=LIMIT,f"Actual angular {name} bound {float(bound):.12g} km² exceeds 0.01 m²")
    return result


def parts(ring):
    from shapely.geometry import Polygon, LineString
    from shapely.ops import split, unary_union
    original=Polygon([(x,y) for y,x in ring])
    require(not original.is_valid,"Expected invalid original")
    old=parity_area(ring)
    require(old.is_valid and not old.is_empty and old.area>0,"Invalid parity area")
    todo=polygons(old);done=[];splits=[]
    while todo:
        g=todo.pop()
        if not g.interiors:done.append(g);continue
        q=Polygon(g.interiors[0]).representative_point();lo,_,hi,_=g.bounds
        ps=polygons_from_collection(split(g,LineString([(lo-1,q.y),(hi+1,q.y)])))
        require(len(ps)>1 and sum(len(p.interiors) for p in ps)<len(g.interiors),"Hole partition failed")
        splits.append(equivalent(g,unary_union(ps)));todo.extend(ps)
    done.sort(key=lambda g:(-g.area,g.bounds,g.wkb_hex))
    raws=[encode_preview_ring([(y,x) for x,y in g.exterior.coords],True) for g in done]
    back=[Polygon([(x,y) for y,x in parse_ring(raw)]) for raw in raws]
    require(back and all(g.is_valid and not g.is_empty and g.area>0 and not g.interiors for g in back),"Invalid serialized polygons")
    union=unary_union(back);delta=equivalent(old,union)
    # Enforce same total threshold on any double-covered area, not a
    # relative tolerance that could become large for a state-size polygon.
    overlap=(sum((exact_angular_area(g) for g in back),Fraction(0))-exact_angular_area(union))*MAX_SCALE
    require(abs(overlap)<=LIMIT,"Parts overlap or union differs beyond tolerance")
    return raws,{"components":len(raws),"oldParityHoleCount":sum(len(g.interiors) for g in polygons(old)),
                 "partitionChecks":splits,"serializedUnionDifference":delta,"overlapAreaBoundKm2":float(overlap)}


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
    require(tuple(map(sha256,(mp,rp,fr,sp,pm,pq,args.soi_states)))==(MANIFEST,REPORT,FULL,SPECIAL,PRIOR,PRIOR_QA,SOI),
            "Wrong pinned inputs")
    original=read(mp);prior=read(pm);prev=read(pq);review=read(rp);special=read(sp)
    base={e["id"]:e for e in original["packs"]};pre={e["id"]:e for e in prior["packs"]}
    changed={k for k in pre if pre[k]!=base[k]};require(len(base)==len(pre)==36 and changed==set(prev["changedPackIds"])
            and prev["remainingInvalidPolygons"]==9 and prev["invalidPolygonsEliminatedSinceBaseline"]==66,
            "Wrong prior disposition")
    targets={(o["packId"],o["record"]["id"]):o for o in special["owners"]}
    originals={(p["packId"],o["placeId"]):o for p in review["packs"] for o in p["candidateOwners"]}
    reports={p["packId"]:p for p in review["packs"]}
    raw_files={sha256(f):f for f in args.full_relation_review_dir.glob("*-relations-*.json")}
    deferred=[o for o in prev["deferred"] if o["packId"] not in TARGET or o["placeId"] not in TARGET[o["packId"]]]
    require(len(deferred)==5,"Wrong held case count")
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".numeric-topology-",dir=args.output_dir.parent) as temp,ExitStack() as stack:
        root=Path(temp);scratch=root/"before";scratch.mkdir();dest=root/"candidate";dest.mkdir()
        updates={};qa={}
        for k in sorted(changed):
            arc=args.prior_candidate_dir/f"{k}.db.gz"
            require(prev["entries"][k]==pre[k] and sha256(arc)==pre[k]["sha256"],"Bad prior archive")
            shutil.copytree(args.prior_candidate_dir/k,dest/k);shutil.copyfile(arc,dest/arc.name);updates[k]=pre[k]
        for k,plans in TARGET.items():
            print(f"Reviewing {k} four-ring numerical retry: {len(plans)} target(s)",flush=True)
            p=Pack(stack,scratch,args.prior_candidate_dir,pre[k])
            verify_items(p,reports[k],[originals[k,i] for i in plans],args.source_review_dir)
            old_invalid=geometry_inventory(p.conn,p.rows)[1]
            require(len(old_invalid)==len(plans)+(2 if k=="GJ" else 0),"Unexpected residual rings")
            repair={};proof=[]
            for i,(gid,source) in plans.items():
                try:
                    o=targets[k,i];require(p.rows[i]==o["record"] and o["invalidGeometryIds"]==[gid] and gid in old_invalid,"Identity drift")
                    relation=confirmed_relation(p,o,raw_files,source)
                    raws,ev=parts(p.rings[gid][1]);repair[gid]=(i,raws)
                    proof.append(dict(ev,record=p.rows[i],geometryId=gid,sourceRelationId=source,
                        sourceSha256=relation["sourceSha256"],originalRingSha256=ring_fingerprint(p.raw[i][gid])))
                    print(f"  {i}: {json.dumps(ev['serializedUnionDifference'])}",flush=True)
                except (ValueError,GEOSException) as ex:
                    deferred.append({"packId":k,"placeId":i,"geometryId":gid,"reason":str(ex)})
                    print(f"HOLD {k}/{i}: {ex}",flush=True)
            if not repair:continue
            db=dest/f"{k}.db";trial=root/f"{k}.trial.gz"
            try:
                shutil.copyfile(scratch/f"{k}.db",db)
                with closing(sqlite3.connect(db)) as after:
                    mapping=apply(p.conn,after,repair,{},pre[k]["version"],pre[k]["version"])
                    new_invalid=geometry_inventory(after,rows(after))[1]
                    require(new_invalid==old_invalid-set(repair),"Unexpected invalid identities")
                    checks=[continuity_checks(p,after,gid,parts) for gid,parts in mapping.items()]
                    n=len(rows(after));m=len(table(after,"place_geometry"))
                subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                                "--expected-pack-id",k,"--expected-state-code","IN-"+k],check=True)
                gzip_deterministic(db,trial);require(gzip_matches(db,trial),"Gzip round-trip failed")
            except (ValueError,GEOSException,subprocess.CalledProcessError) as ex:
                for gid,(i,_) in repair.items():
                    deferred.append({"packId":k,"placeId":i,"geometryId":gid,"reason":f"Actual pack check: {ex}"})
                db.unlink(missing_ok=True);trial.unlink(missing_ok=True);print(f"HOLD {k}: {ex}",flush=True);continue
            trial.replace(dest/f"{k}.db.gz");arc=dest/f"{k}.db.gz"
            entry=dict(pre[k],sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
            updates[k]=entry;folder=dest/k/"numeric-topology";folder.mkdir()
            write(folder/"changes.json",{"evidence":proof,"replacementGeometryIds":mapping})
            write(folder/"coverage-review.json",checks)
            qa[k]={"entry":entry,"records":n,"geometryRows":m,"invalidRingsBefore":len(old_invalid),
                "invalidRingsAfter":len(new_invalid),"repairedGeometryIds":sorted(repair),
                "allPlaceRowsUnchanged":True,"unrelatedGeometryAndRTreeUnchanged":True,
                "representativeChecks":sum(v["representativesChecked"] for v in checks),
                "gridSamples":sum(v["gridSamples"] for v in checks),"nearEdgeSamples":sum(v["nearEdgeSamples"] for v in checks),
                "angularAreaUpperBoundToleranceKm2":float(LIMIT),"actualCoverageChecksPassed":True,
                "geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                "changesSha256":sha256(folder/"changes.json"),"coverageReviewSha256":sha256(folder/"coverage-review.json")}
            print(f"PASS {k}: {len(repair)} topology repairs; {len(new_invalid)} invalid remain",flush=True)
        fixed=sum(len(v["repairedGeometryIds"]) for v in qa.values());require(fixed+len(deferred)==9,"Disposition mismatch")
        manifest=dict(prior,packs=[updates[e["id"]] if e["id"] in updates else e for e in prior["packs"]]);write(dest/"manifest.json",manifest)
        result={"sourceManifestSha256":MANIFEST,"priorCandidateManifestSha256":PRIOR,"priorQASha256":PRIOR_QA,
                "candidateManifestSha256":sha256(dest/"manifest.json"),"changedPackIds":sorted(updates),
                "unchangedPackCount":36-len(updates),"entries":updates,"packQA":qa,"additionalTopologyRepairs":fixed,
                "invalidPolygonsEliminatedSinceBaseline":66+fixed,"remainingInvalidPolygons":9-fixed,"deferred":deferred,
                "additionalPlaceRowsRemoved":0,"reviewOnly":True,"releasePublished":False,"releaseReady":False,
                "note":"Same 0.01 m² numerical threshold, conservative upper bound on exact angular overlay area; no boundary replacement."}
        write(dest/"publication-review.json",result);require(sha256(mp)==MANIFEST,"Baseline drift");dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)


if __name__=="__main__":main()

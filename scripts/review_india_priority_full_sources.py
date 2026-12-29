#!/usr/bin/env python3
"""Compare the three outstanding high-impact boundary cases with full source geometry."""
import argparse
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile

PUBLISHED="95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab"
CANDIDATE="c99cea794893aa5d7fe7fcf3a97974299c5a14c8dafb197128e30fba8808aee6"
QA="64f34e67d46a4e1aaeeb6596a44b39c15776b8fc11f7511a2ecebbafe45021a8"
OWNER="62b44897f5fcd6d0f02b5025ebc93be3559507c2555942971848b5f6e68d152a"
SOI="4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
TARGETS={"JK":{4687:("way",1413214338),4801:("relation",10389354)},
         "MH":{34191:("relation",3773898)},
         "RJ":{36453:("relation",1950134),36794:("relation",16700983)}}
PAIR_IDS={"JK":(4687,4801),"RJ":(36453,36794)}
OFFICIAL_BELAGAVI="https://belagavi.nic.in/en/tehsil/"


def query_for_sources(targets):
    rel=sorted({i for typ,i in targets.values() if typ=="relation"})
    way=sorted({i for typ,i in targets.values() if typ=="way"})
    q="[out:json][timeout:80];"
    if rel:q+="rel(id:"+",".join(map(str,rel))+")->.r;.r out body;way(r.r);out body geom;"
    if way:q+="way(id:"+",".join(map(str,way))+");out body geom;"
    return q


def exact_geometry_multiset(left,right):
    return bool(left) and Counter(left.values())==Counter(right.values())


def verify_owner(pack,item):
    from apply_india_name_corrections import require
    from review_india_admin_source_ways import ring_fingerprint
    i=item["record"]["id"]
    require(pack.rows[i]==item["record"],"Reviewed owner changed")
    require({g["geometryId"]:g["geometrySha256"] for g in item["geometryEvidence"]}==
            {g:ring_fingerprint(raw) for g,raw in pack.raw[i].items()},"Reviewed geometry changed")


def full_source(data,typ,ident):
    from apply_india_name_corrections import require
    from review_india_residual_full_relations import relation_source
    from shapely.geometry import Polygon
    if typ=="relation":
        return relation_source(data,ident)
    ways=[w for w in data["elements"] if w["type"]=="way" and w["id"]==ident]
    require(len(ways)==1,"Source way missing or duplicated")
    w=ways[0]; nodes=w.get("nodes",[]); geometry=w.get("geometry",[])
    require(len(nodes)==len(geometry)>=4 and nodes[0]==nodes[-1] and geometry[0]==geometry[-1],
            "Incomplete or open way")
    ring=[(v["lat"],v["lon"]) for v in geometry]
    poly=Polygon([(x,y) for y,x in ring])
    require(poly.is_valid and not poly.is_empty and poly.area>0,"Invalid source way")
    return w,poly,[ring],[]


def compare(old,new):
    from review_india_cross_state_districts import area_km2
    return {"oldKm2":area_km2(old),"newKm2":area_km2(new),
            "overlapKm2":area_km2(old.intersection(new)),
            "oldOutsideNewKm2":area_km2(old.difference(new)),
            "newOutsideOldKm2":area_km2(new.difference(old)),
            "topologicallyEqual":old.equals(new)}


def source_details(pack,i,typ,ident,data,home):
    from apply_india_name_corrections import require
    from build_geographic_pack import format_geometry,simplify_ring
    from review_india_admin_source_ways import TOLERANCE,ring_fingerprint
    from review_india_cross_state_districts import area_km2
    from shapely.geometry import Point
    from shapely.prepared import prep
    obj,source,outer,inner=full_source(data,typ,ident)
    tags=obj.get("tags",{})
    owner=pack.rows[i]
    require(tags.get("name")==owner["name"] and tags.get("admin_level")==owner["admin_level"] and
            tags.get("boundary")=="administrative","Current source identity differs")
    old=pack.area({i}); a,b=prep(old),prep(source)
    variants=set()
    for ring in outer:
        for order in (ring,list(reversed(ring))):
            variants.add(format_geometry(order))
            simple=simplify_ring(order,TOLERANCE)
            if simple:variants.add(format_geometry(simple))
    added=[];lost=[]
    for r in pack.settlements:
        pt=Point(r["longitude"],r["latitude"]); x,y=a.covers(pt),b.covers(pt)
        if x!=y:(lost if x else added).append(r)
    return source,{"ownerId":i,"sourceType":typ,"sourceId":ident,"tags":tags,
        "outerRingCount":len(outer),"innerRingCount":len(inner),
        "geometryComparison":compare(old,source),
        "fullSourceInsideSOIKm2":area_km2(source.intersection(home)),
        "fullSourceOutsideSOIKm2":area_km2(source.difference(home)),
        "storedRingMatches":[{"geometryId":g,"sha256":ring_fingerprint(raw),
                              "exactSourceOrBuilderRing":raw in variants} for g,raw in sorted(pack.raw[i].items())],
        "settlementRepresentativesAdded":added,"settlementRepresentativesLost":lost}


def pair_review(pack,prior,source):
    from shapely.geometry import Point
    from review_india_cross_state_districts import area_km2
    ids=PAIR_IDS[pack.code]; a,b=(pack.area({i}) for i in ids)
    result={"ownerIds":list(ids),"storedOverlapKm2":area_km2(a.intersection(b)),"settlements":[]}
    if set(source)==set(ids):
        result["fullSourceOverlapKm2"]=area_km2(source[ids[0]].intersection(source[ids[1]]))
    for entry in prior["affectedRecords"]:
        r=pack.rows[entry["record"]["id"]]
        if not all(r[k]==entry["record"][k] for k in ("id","name","latitude","longitude","state_code")):
            raise ValueError("Overlap settlement identity changed")
        p=Point(r["longitude"],r["latitude"])
        result["settlements"].append({"record":r,"previousHierarchy":{k:entry["record"][k] for k in ("district","sub_district")},
            "storedOwnerIds":sorted(pack.hits(p.y,p.x)&set(ids)),
            "fullSourceOwnerIds":sorted(i for i,g in source.items() if g.covers(p)) if set(source)==set(ids) else None,
            "priorLGDNameEvidence":entry.get("priorLGDNameEvidence",[])})
    return result


def belagavi_review(mh,ka,refs,source):
    from apply_india_name_corrections import require
    from review_india_cross_state_districts import area_km2
    from shapely.geometry import Point
    i,j=34191,25402
    a,b=mh.rows[i],ka.rows[j]
    require(a["name"]==b["name"]=="Belagavi taluku" and a["admin_level"]==b["admin_level"]=="6" and
            a["place_type"]==b["place_type"]=="administrative_boundary" and a["state_code"]=="IN-MH" and
            b["state_code"]=="IN-KA" and b["district"]=="Belagavi" and b["sub_district"]=="Belagavi taluku",
            "Unexpected Belagavi counterpart")
    old,home=mh.area({i}),ka.area({j})
    hit=[]
    for r in mh.rows.values():
        if r["id"]==i or r["latitude"] is None or r["longitude"] is None:continue
        y,x=r["latitude"],r["longitude"]
        if not old.covers(Point(x,y)):continue
        owners=mh.hits(y,x)
        if i not in owners:continue
        alternatives=[mh.rows[n] for n in sorted((owners&mh.admin)-{i})]
        hit.append({"record":r,"alternativeAdminIds":[z["id"] for z in alternatives],
            "hasMatchingDistrict":any(z["admin_level"]=="5" and z["name"]==r["district"] for z in alternatives),
            "hasMatchingSubdistrict":any(z["admin_level"]=="6" and z["name"]==r["sub_district"] for z in alternatives)})
    assigned=[r for r in mh.rows.values() if r["id"]!=i and r["sub_district"]==a["name"]]
    local=old.intersection(mh.area(mh.state_ids))
    alternatives=mh.area({n for n in mh.admin-{i} if mh.rows[n]["admin_level"]=="6" and mh.raw[n]})
    result={"maharashtraOwner":a,"karnatakaOwner":b,"sameRepresentative":(a["latitude"],a["longitude"])==(b["latitude"],b["longitude"]),
        "exactStoredRingMultiset":exact_geometry_multiset(mh.raw[i],ka.raw[j]),"geometryComparison":compare(old,home),
        "mhGeometryIds":sorted(mh.raw[i]),"kaGeometryIds":sorted(ka.raw[j]),
        "mhOwnerInsideKAReferenceKm2":area_km2(old.intersection(refs["KA"])),
        "mhOwnerInsideMHReferenceKm2":area_km2(old.intersection(refs["MH"])),
        "mhOwnerInsideRetainedMHStateGateKm2":area_km2(local),
        "mhAreaWithoutAlternativeLevel6Km2":area_km2(local.difference(alternatives)),
        "mhRecordsInOwner":hit,"mhOtherRowsAssignedBelagavi":assigned,
        "kaCounterpartSettlementCount":sum(j in ka.hits(r["latitude"],r["longitude"]) for r in ka.settlements if home.covers(Point(r["longitude"],r["latitude"]))),
        "stateGateAndSettlementWinnerInputsUnchangedByAdminOnlyRemoval":i not in mh.state_ids and i not in {r["id"] for r in mh.settlements},
        "officialAdministrativeIdentitySource":OFFICIAL_BELAGAVI}
    if source is not None:result["kaComparedWithFullSource"]=compare(home,source)
    return result


def main():
    from apply_india_name_corrections import require
    from review_india_admin_source_ways import fetch,read,write
    from review_india_residual_removal_safety import Pack
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    from state_tools import sha256
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("release-dir","candidate-dir","owner-review","soi-states","output-dir"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    paths=(a.release_dir/"manifest.json",a.candidate_dir/"manifest.json",a.candidate_dir/"publication-review.json",a.owner_review,a.soi_states)
    require(tuple(map(sha256,paths))==(PUBLISHED,CANDIDATE,QA,OWNER,SOI),"Wrong pinned input")
    require(not a.output_dir.exists(),"Choose fresh output directory")
    old,latest=({e["id"]:e for e in read(path)["packs"]} for path in paths[:2])
    prior=read(a.owner_review)
    features=feature_list(a.soi_states)
    refs={k:reference_for(features,latest[k]["name"]) for k in ("JK","MH","KA","RJ")}
    a.output_dir.mkdir(parents=True)
    result={"candidateManifestSha256":CANDIDATE,"ownerReviewSha256":OWNER,"soiReferenceSha256":SOI,
        "sourceResults":{},"sourceErrors":[],"overlaps":{},"retainedOtherOwnerCases":[],
        "reviewOnly":True,"databaseModified":False,"releasePublished":False,"authorizedRemovals":0}
    with tempfile.TemporaryDirectory(prefix="priority-full-") as td,ExitStack() as stack:
        packs={k:Pack(stack,Path(td),a.candidate_dir if latest[k]!=old[k] else a.release_dir,latest[k])
               for k in ("JK","MH","KA","RJ")}
        for k,targets in TARGETS.items():
            pack=packs[k]; items={t["record"]["id"]:t for t in prior["ownerReview"][k]}
            for item in items.values():verify_owner(pack,item)
            for i,item in items.items():
                if i not in targets:result["retainedOtherOwnerCases"].append({"packId":k,"record":item["record"],
                    "reason":"Closed source geometry; non-revenue identity not yet independently established"})
            print(f"Reviewing {k}: {len(targets)} complete OSM sources",flush=True)
            source={}; result["sourceResults"][k]=[]
            try:
                data=fetch(query_for_sources(targets)); path=a.output_dir/f"{k}-full-osm.json";write(path,data)
            except Exception as exc:
                data=None;result["sourceErrors"].append({"packId":k,"error":str(exc)})
            if data is not None:
                for i,(typ,ident) in targets.items():
                    try:
                        source[i],details=source_details(pack,i,typ,ident,data,refs[k])
                        details["rawResponseSha256"]=sha256(path)
                        details["osmBaseTimestamp"]=data.get("osm3s",{}).get("timestamp_osm_base")
                        result["sourceResults"][k].append(details)
                    except Exception as exc:
                        result["sourceErrors"].append({"packId":k,"ownerId":i,"error":str(exc)})
            if k in PAIR_IDS:result["overlaps"][k]=pair_review(pack,prior["overlapDetails"][k],source)
            if k=="MH":result["belagavi"]=belagavi_review(pack,packs["KA"],refs,source.get(34191))
        # UP was reviewed separately; do not touch its legitimate-looking closed features.
        result["retainedOtherOwnerCases"] += [{"packId":"UP","record":t["record"],
            "reason":"Closed source geometry; actual administrative role still unverified"} for t in prior["ownerReview"]["UP"]]
    write(a.output_dir/"india-priority-full-source-review.json",result)
    b=result["belagavi"]
    print(json.dumps({"overlaps":{k:{f:v.get(f) for f in ("storedOverlapKm2","fullSourceOverlapKm2")}
                       for k,v in result["overlaps"].items()},
        "belagavi":{"exactStoredRingMultiset":b["exactStoredRingMultiset"],
            "geometryComparison":b["geometryComparison"],"mhOtherRowsAssignedBelagavi":len(b["mhOtherRowsAssignedBelagavi"]),
            "mhRecordsInOwner":len(b["mhRecordsInOwner"]),"kaCounterpartSettlementCount":b["kaCounterpartSettlementCount"],
            "mhAreaWithoutAlternativeLevel6Km2":b["mhAreaWithoutAlternativeLevel6Km2"]},
        "sourceErrors":result["sourceErrors"],"authorizedRemovals":0},indent=2))
    print(f"Read-only review: {a.output_dir/'india-priority-full-source-review.json'}",flush=True)


if __name__=="__main__":main()

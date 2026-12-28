#!/usr/bin/env python3
"""Read-only review of AR v6's six Tawang boundary descriptors and one duplicate."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from shapely.geometry import Point, Polygon
from shapely.prepared import prep
from shapely.validation import explain_validity
from shapely.ops import unary_union

from apply_india_name_corrections import require, read_db, integrity
from stage_uttarakhand_final_names import rows
from test_locality_lookup import contains, parse_ring
from screen_india_packs import get_hits, norm
from state_tools import sha256, gzip_matches

MANIFEST = "b65b263f4c655a97a458f30630b13f0b57a3640f19f650a90ee73a4014e4a251"
ARCHIVE = "1a317c966d682fc221ba5e7877394c2bf0b11fb9144242ed023e12a7ed843426"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
SUMMARY = "c179d8490d290b015ae3cb2e06571cdc3b5950d7371d400e47a64ccc0076e719"
TARGETS = {i: i-2181 for i in range(2190,2196)}
PAIR = (2136,2137)
ENDPOINT = "https://overpass-api.de/api/interpreter"
OFFICIAL = ["https://tawang.nic.in/about-district/", "https://tawang.nic.in/directory/",
            "https://tawang.nic.in/subdivision-blocks/", "https://tawang.nic.in/tawang-district-map/"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def scope(priority, summary):
    p = next(p for p in priority["packs"] if p["packId"]=="AR")
    s = next(p for p in summary["packs"] if p["packId"]=="AR")
    targets = {v["record"]["id"]:v for v in p["adminCandidates"]}
    require(set(targets)==set(TARGETS) and all(v["reason"]=="boundary_descriptor" and
            [g["geometryId"] for g in v["geometryEvidence"]]==[TARGETS[i]]
            and v["affectedHierarchyRows"]==0 for i,v in targets.items()),"Wrong Tawang descriptor evidence")
    require(s["reasonCounts"]["hierarchyReview:overlapping_sub_district_polygons"]==7 and
            s["geometryExamples"]==[{"geometryId":9,"placeId":2190,"reasons":["invalid_polygon"]},
                                    {"geometryId":10,"placeId":2191,"reasons":["invalid_polygon"]}] and
            s["coincidentCoordinateGroups"]==1,"Unexpected AR findings")
    pair={v["id"]:v for v in s["examplesByReason"]["coincident_settlement_coordinates"]["records"]}
    require(set(pair)==set(PAIR),"Unexpected duplicate pair")
    return targets,pair


def inspect(db, targets, pair):
    with closing(read_db(db)) as conn:
        integrity(conn)
        records=rows(conn)
        meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
        require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==("AR","6","3")
                and len(records)==2786,"Wrong candidate DB")
        require(all(records[i]==v["record"] for i,v in targets.items()) and
                all(records[i]==v for i,v in pair.items()),"Reviewed rows changed")
        rings={}; raw={}; owned=defaultdict(list); admin={}; invalid=[]
        for gid,pid,text in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
            ring=parse_ring(text); polygon=Polygon([(x,y) for y,x in ring])
            raw[gid]=text; rings[gid]=polygon; owned[pid].append(gid)
            if not polygon.is_valid or polygon.is_empty or polygon.area<=0:
                invalid.append({"geometryId":gid,"placeId":pid,"reason":explain_validity(polygon)})
            if records[pid]["place_type"]=="administrative_boundary":
                admin[gid]=(pid,ring,prep(polygon) if polygon.is_valid else None)
        require(len(rings)==380 and {v["geometryId"] for v in invalid}=={9,10},"Unexpected geometry inventory")
        require(all(owned[i]==[gid] for i,gid in TARGETS.items()),"Unexpected extra descriptor geometry")
        # Reproduce the original scanner's seven flags from actual candidate rows.
        overlaps=[]; residual=[]; hits_by_id={}
        points=defaultdict(list)
        for i,r in records.items():
            if r["place_type"]=="administrative_boundary": continue
            y,x=r["latitude"],r["longitude"]
            require(y is not None and x is not None,"Missing settlement coordinate")
            hits=get_hits(conn,y,x,admin)
            hits_by_id[i]=hits
            levels={l:{norm(records[j]["name"]) for j in hits if records[j]["admin_level"]==l}
                    for l in ("4","5","6")}
            if len(levels["6"])>1:
                remaining=[j for j in hits if j not in TARGETS]
                valid=[j for j in remaining if records[j]["admin_level"]=="6"]
                item={"record":r,"containingAdministrativePolygons":[records[j] for j in hits],
                      "withoutDescriptors":[records[j] for j in remaining],
                      "remainingSubDistrictIds":valid,
                      "storedSubDistrictStillCorroborated":norm(r["sub_district"]) in
                          {norm(records[j]["name"]) for j in valid}}
                overlaps.append(item)
                if len({norm(records[j]["name"]) for j in valid})!=1 or not item["storedSubDistrictStillCorroborated"]:
                    residual.append(i)
            points[(y,x)].append(i)
        require(len(overlaps)==7,"Outstanding hierarchy count differs")
        require([sorted(v) for v in points.values() if len(v)>1]==[list(PAIR)],"Coincident coordinates changed")
        genuine={i:r for i,r in records.items() if r["place_type"]=="administrative_boundary" and
                 r["admin_level"]=="6" and r["district"]=="Tawang district" and i not in TARGETS}
        require(genuine,"Missing genuine Tawang circles")
        genuine_union=unary_union([rings[g] for i in genuine for g in owned[i] if rings[g].is_valid])
        descriptors=[]
        for i,gid in TARGETS.items():
            r=records[i]; polygon=rings[gid]
            # Invalid forced polygons have no defensible area. Do not repair
            # them as a substitute for evidence of what the source represents.
            assignment={f:[j for j,v in records.items() if j!=i and v[f]==r["name"]]
                        for f in ("district","sub_district")}
            contained=[j for j,h in hits_by_id.items() if i in h]
            descriptors.append({"record":r,"geometryId":gid,
                "storedRing":raw[gid],"storedRingSha256":hashlib.sha256(raw[gid].encode()).hexdigest(),
                "polygonValid":polygon.is_valid,"validityReason":explain_validity(polygon),
                "storedRingVertexCount":len(parse_ring(raw[gid])),
                "otherHierarchyAssignments":assignment,"containedSettlementIds":contained,
                "validPolygonAreaSqDegrees":polygon.area if polygon.is_valid else None,
                "validPolygonOutsideGenuineCirclesSqDegrees":polygon.difference(genuine_union).area if polygon.is_valid else None})
        duplicates=[]
        for i in PAIR:
            duplicates.append({"record":records[i],"geometryIds":owned[i],
                               "geometryEvidence":[{"geometryId":g,"sha256":hashlib.sha256(raw[g].encode()).hexdigest(),
                                                    "storedRing":raw[g]} for g in owned[i]]})
        logical_equal={k:v for k,v in records[PAIR[0]].items() if k!="id"}=={k:v for k,v in records[PAIR[1]].items() if k!="id"}
    return descriptors,overlaps,residual,invalid,list(genuine.values()),duplicates,logical_equal


def fetch(descriptors, duplicates):
    # Exact descriptor names and a tight Tawang window, not a country-wide query.
    queries=[f'way["name"={json.dumps(x["record"]["name"])}](27.45,91.60,27.70,92.00);'
             for x in descriptors]
    r=duplicates[0]["record"]
    queries.append(f'nwr(around:100,{r["latitude"]},{r["longitude"]})["name"={json.dumps(r["name"])}];')
    query="[out:json][timeout:60];("+ "".join(queries)+");out body geom;"
    result=subprocess.run(["curl","--get","--fail","--silent","--show-error","--max-time","120","--retry","2",
                           "-A","LocalTell-Geographic-Boundary-Review/1.0","-H","Accept: application/json",
                           "--data-urlencode","data="+query,ENDPOINT],check=True,capture_output=True,text=True)
    d=json.loads(result.stdout)
    require(not d.get("remark"),"Incomplete Overpass response")
    return d


def sequence_match(stored, coords):
    # Compare the exact input sequence, ignoring orientation and the extra
    # terminal point used to close an originally open line as a polygon.
    ring=parse_ring(stored)
    if len(ring)<4 or not coords: return False
    seq=ring[:-1] if ring[0]==ring[-1] else ring
    return coords==seq or coords==seq[::-1]


def source_objects(descriptors, duplicates, response):
    elements=response["elements"]
    for v in descriptors:
        name=v["record"]["name"]
        matches=[]
        for obj in elements:
            if obj.get("type")!="way" or obj.get("tags",{}).get("name")!=name: continue
            coords=[(g["lat"],g["lon"]) for g in obj.get("geometry",[]) if g and "lat" in g and "lon" in g]
            ids=obj.get("nodes",[])
            matches.append({"osmId":obj["id"],"tags":obj["tags"],"nodeCount":len(ids),
                            "completeGeometry":len(coords)==len(ids) and len(ids)>1,
                            "isClosedWay":ids[0]==ids[-1] if ids else None,
                            "sourceSequenceMatchesForcedStoredRing":sequence_match(v["storedRing"],coords)})
        v["osmExactNameWays"]=matches
    r=duplicates[0]["record"]
    return [x for x in elements if x.get("tags",{}).get("name")==r["name"]]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ("candidate-dir","priority-evidence","screening-summary","output-dir"):
        ap.add_argument("--"+n,type=Path,required=True)
    ap.add_argument("--osm-json",type=Path,help="Reuse an exact raw Overpass response if previously downloaded")
    a=ap.parse_args()
    require(not a.output_dir.exists(),"Choose a fresh review directory")
    manifest=a.candidate_dir/"manifest.json"; archive=a.candidate_dir/"AR.db.gz"; db=a.candidate_dir/"AR.db"
    require(sha256(manifest)==MANIFEST and sha256(archive)==ARCHIVE and gzip_matches(db,archive)
            and sha256(a.priority_evidence)==PRIORITY and sha256(a.screening_summary)==SUMMARY,
            "Wrong candidate or original screening evidence")
    targets,pair=scope(read(a.priority_evidence),read(a.screening_summary))
    print("Reviewing six Tawang descriptors, seven overlap findings and one coincident pair...",flush=True)
    descriptors,overlaps,residual,invalid,genuine,duplicates,equal=inspect(db,targets,pair)
    print("Checking actual OSM source ways and duplicate candidates...",flush=True)
    response=read(a.osm_json) if a.osm_json else fetch(descriptors,duplicates)
    require(not response.get("remark"),"Incomplete OSM response")
    sources=source_objects(descriptors,duplicates,response)
    a.output_dir.mkdir(parents=True)
    raw=a.output_dir/"ar-remaining-osm.json"
    write(raw,response)
    report={"packId":"AR","sourceVersion":6,"sourceSha256":ARCHIVE,"sourceManifestSha256":MANIFEST,
            "priorityEvidenceSha256":PRIORITY,"screeningSummarySha256":SUMMARY,
            "osmResponseSha256":sha256(raw),"osmBaseTimestamp":response.get("osm3s",{}).get("timestamp_osm_base"),
            "retrievedUtc":datetime.now(timezone.utc).isoformat(),"officialReferences":OFFICIAL,"osmSource":ENDPOINT,
            "invalidPolygonFindings":invalid,"descriptors":descriptors,
            "genuineTawangCircleRecords":genuine,"overlappingSettlementRecords":overlaps,
            "residualHierarchyIdsWithoutDescriptors":residual,
            "coincidentPair":duplicates,"pairLogicalFieldsIdenticalExceptId":equal,"pairOsmSourceObjects":sources,
            "reviewOnly":True,"databaseModified":False,"releasePublished":False}
    write(a.output_dir/"ar-remaining-geometry-review.json",report)
    for v in descriptors:
        print(json.dumps({"placeId":v["record"]["id"],"name":v["record"]["name"],"geometryId":v["geometryId"],
                          "polygonValid":v["polygonValid"],"osmWays":v["osmExactNameWays"],
                          "containedSettlements":v["containedSettlementIds"]},ensure_ascii=False),flush=True)
    print(json.dumps({"overlapRows":len(overlaps),"residualWithoutDescriptors":residual,
                      "coincidentPair":list(PAIR),"identicalExceptId":equal,
                      "pairGeometryIds":[v["geometryIds"] for v in duplicates]},ensure_ascii=False),flush=True)
    print(f"Read-only evidence: {a.output_dir}; no database changes",flush=True)


if __name__=="__main__":
    main()

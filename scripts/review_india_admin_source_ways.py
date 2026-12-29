#!/usr/bin/env python3
"""Target previously screened suspect administrative objects; do not modify packs."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from build_geographic_pack import close_ring, simplify_ring, format_geometry
from check_india_display_scripts import matching_archive
from screen_india_packs import get_hits, norm, Polygon, prep
from stage_uttarakhand_final_names import rows
from state_tools import sha256
from test_locality_lookup import parse_ring, contains

MANIFEST = "be947bfb642e56ee4f4d893d14a928a564703828c7d00bcec36f3432a6c72e72"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
CATEGORIES = {"boundary_descriptor", "non_district_feature", "non_revenue_feature",
              "duplicate_district_objects", "duplicate_or_variant_district_objects"}
EXPECTED = {"AP":6,"AR":6,"GJ":3,"HP":12,"KA":2,"KL":15,"LA":6,
            "MH":1,"ML":3,"MN":3,"OD":1,"PB":1,"TN":5,"UP":1,"WB":2}
ALREADY_REMOVED = {"AR":set(range(2190,2196)), "KA":{25228}, "MH":{33834}}
ENDPOINT = "https://overpass-api.de/api/interpreter"
TOLERANCE = 0.00015
IDENTITY = ("id","name","place_type","admin_level","latitude","longitude","state_code")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def scope(priority):
    require(priority["reviewOnly"] and not priority["databaseModified"],"Expected read-only original evidence")
    groups = {p["packId"]:[a for a in p["adminCandidates"] if a["reason"] in CATEGORIES]
              for p in priority["packs"]}
    groups = {p:a for p,a in groups.items() if a}
    require({p:len(a) for p,a in groups.items()}==EXPECTED,"Unexpected original candidate scope")
    for p,items in groups.items():
        require(len({a["record"]["id"] for a in items})==len(items),"Duplicate candidate identity")
    return groups


def ring_fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def source_shapes(element):
    # Reproduce the generator's close/simplify operations at the default
    # tolerance; match the exact serialized 7-decimal ring, not proximity.
    nodes = element.get("nodes",[])
    geometry = element.get("geometry",[])
    if not isinstance(nodes,list) or len(nodes)<2 or len(nodes)!=len(geometry):
        return None, {}
    try:
        coords = [(float(p["lat"]),float(p["lon"])) for p in geometry]
        if not all(math.isfinite(y) and math.isfinite(x) and -90<=y<=90 and -180<=x<=180
                   for y,x in coords): return None,{}
    except (KeyError,TypeError,ValueError):
        return None,{}
    open_geometry = nodes[0]!=nodes[-1] and coords[0]!=coords[-1]
    result = {}
    for suffix,seq in (("forward",coords),("reverse",coords[::-1])):
        full = close_ring(seq)
        if full is None: continue
        result[format_geometry(full)] = "full_"+suffix
        simplified = simplify_ring(full,TOLERANCE)
        if simplified:
            result.setdefault(format_geometry(simplified),"builder_simplified_"+suffix)
    return open_geometry,result


def classify_sources(record, owned, elements):
    matched = defaultdict(list)
    exact_ways=[]; relations=[]
    for e in elements:
        if e.get("tags",{}).get("name")!=record["name"]: continue
        if e.get("type")=="relation":
            relations.append({"osmId":e["id"],"tags":e.get("tags",{})})
            continue
        if e.get("type")!="way": continue
        is_open,shapes=source_shapes(e)
        m={"osmId":e["id"],"tags":e.get("tags",{}),
           "nodeCount":len(e.get("nodes",[])),
           "completeGeometry":is_open is not None,"openGeometry":is_open}
        exact_ways.append(m)
        for gid,raw in owned.items():
            method=shapes.get(raw)
            if method:
                matched[gid].append(dict(m,matchMethod=method))
    # An exact open source way is a candidate, not release authorization.
    open_ids=[]
    for gid in owned:
        matches=matched[gid]
        if len(matches)==1 and matches[0]["openGeometry"] is True:
            open_ids.append(gid)
    return {"exactNameWays":exact_ways,"exactNameRelations":relations,
            "ringMatches":{str(g):matched[g] for g in owned},
            "uniqueExactOpenSourceGeometryIds":open_ids,
            "allOwnedRingsUniqueOpenSourceMatches":bool(owned) and set(open_ids)==set(owned)}


def inspect(conn, pack, entry, candidates):
    integrity(conn)
    meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
    require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==
            (pack,str(entry["version"]),"3"),f"Wrong DB metadata: {pack}")
    records=rows(conn)
    raw={}; owned=defaultdict(dict); geoms={}
    for gid,pid,t in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
        require(pid in records,"Missing geometry owner")
        raw[gid]=t; owned[pid][gid]=t
        if records[pid]["place_type"]=="administrative_boundary":
            pts=parse_ring(t)
            poly=Polygon([(x,y) for y,x in pts]) if Polygon else None
            geoms[gid]=(pid,pts,prep(poly) if poly is not None and poly.is_valid and not poly.is_empty else None)
    settlements=[r for r in records.values() if r["place_type"]!="administrative_boundary"
                 and r["latitude"] is not None and r["longitude"] is not None]
    out=[]
    for old in candidates:
        prior=old["record"]; i=prior["id"]
        base={"placeId":i,"name":prior["name"],"reason":old["reason"],
              "priorRecord":prior,"priorGeometryIds":[x["geometryId"] for x in old["geometryEvidence"]]}
        if i not in records:
            require(not any(g in raw and g in owned.get(i,{}) for g in base["priorGeometryIds"]),
                    f"Orphan geometry for absent {pack}:{i}")
            out.append(dict(base,status="absent_from_current_pack")); continue
        r=records[i]
        require(all(r[k]==prior[k] for k in IDENTITY),f"Candidate identity changed: {pack}:{i}")
        require(i not in ALREADY_REMOVED.get(pack,set()),f"Previously removed object reappeared: {pack}:{i}")
        field={"5":"district","6":"sub_district"}[r["admin_level"]]
        assignment=[s["id"] for s in settlements if norm(s[field])==norm(r["name"])]
        found=set(); rings=[]
        for gid,t in owned[i].items():
            pts=geoms[gid][1]
            lo,hi=min(y for y,x in pts),max(y for y,x in pts)
            west,east=min(x for y,x in pts),max(x for y,x in pts)
            hits=[s["id"] for s in settlements if lo<=s["latitude"]<=hi and west<=s["longitude"]<=east
                  and contains(pts,s["latitude"],s["longitude"])]
            found.update(hits)
            rings.append({"geometryId":gid,"geometrySha256":ring_fingerprint(t),
                          "vertexCount":len(pts),"bbox":[lo,west,hi,east],
                          "polygonValid":geoms[gid][2] is not None if Polygon else None,
                          "containedSettlementIds":hits})
        out.append(dict(base,status="retained_for_source_review",record=r,
                        geometryEvidence=rings,hierarchyField=field,
                        assignedSettlementIds=assignment,containedSettlementIds=sorted(found),
                        geometryIdsUnchanged=set(owned[i])==set(base["priorGeometryIds"])))
    return out,records,owned,geoms


def query_for(items):
    by_name=defaultdict(list)
    for t in items:
        if t["status"]!="retained_for_source_review": continue
        for g in t["geometryEvidence"]:
            by_name[t["name"]].append(g["bbox"])
    ways=[]; rels=[]
    for n,boxes in sorted(by_name.items()):
        bbox=(max(-90,min(b[0] for b in boxes)-0.02),max(-180,min(b[1] for b in boxes)-0.02),
              min(90,max(b[2] for b in boxes)+0.02),min(180,max(b[3] for b in boxes)+0.02))
        region="("+",".join(f"{x:.7f}" for x in bbox)+")"
        tag='["name"='+json.dumps(n,ensure_ascii=False)+']'
        ways.append("way"+tag+region+";")
        rels.append("rel"+tag+region+";")
    if not ways: return None
    return "[out:json][timeout:60];("+"".join(ways)+");out body geom;("+"".join(rels)+");out tags center;"


def fetch(query):
    result=subprocess.run(["curl","--get","--fail","--silent","--show-error",
        "--max-time","100","--retry","1","--retry-delay","2",
        "-A","LocalTell geographic QA (https://github.com/actionanand/localtell-data)",
        "-H","Accept: application/json","--data-urlencode","data="+query,ENDPOINT],
        check=True,capture_output=True,text=True)
    d=json.loads(result.stdout)
    require(not d.get("remark") and isinstance(d.get("elements"),list),"Incomplete Overpass response")
    return d


def impacts(conn, records, geoms, candidates):
    open_owners={t["placeId"] for t in candidates if t.get("sourceEvidence",{}).get("allOwnedRingsUniqueOpenSourceMatches")}
    affected={i for t in candidates if t["placeId"] in open_owners
              for field in ("assignedSettlementIds","containedSettlementIds") for i in t[field]}
    def view(ids):
        return [{"id":i,"name":records[i]["name"],"level":records[i]["admin_level"]} for i in ids]
    result=[]
    for i in sorted(affected):
        r=records[i]; y,x=r["latitude"],r["longitude"]
        if y is None or x is None: continue
        hits=get_hits(conn,y,x,geoms)
        remaining=[j for j in hits if j not in open_owners]
        result.append({"record":r,"storedContainingAdministrativePolygons":view(hits),
                      "withoutExactOpenWayCandidates":view(remaining)})
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("manifest","archive-root","priority-evidence","output-dir"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    require(Polygon is not None,"Install Shapely for topology evidence")
    require(sha256(a.manifest)==MANIFEST and sha256(a.priority_evidence)==PRIORITY,"Wrong pinned evidence or current published manifest")
    manifest=read(a.manifest); entries={e["id"]:e for e in manifest["packs"]}
    require(len(entries)==len(manifest["packs"])==36,"Wrong manifest catalog")
    target=scope(read(a.priority_evidence))
    cache=defaultdict(list)
    for f in a.archive_root.rglob("*.db.gz"):
        if f.is_file(): cache[f.name].append(f)
    a.output_dir.mkdir(parents=True)
    result=[]; failures=[]
    for pack,candidates in sorted(target.items()):
        e=entries[pack]; archive=matching_archive(e,cache[pack+".db.gz"])
        print(f"Reviewing {pack} v{e['version']}: {len(candidates)} previous candidates...",flush=True)
        with tempfile.TemporaryDirectory(prefix=f"admin-source-{pack}-") as tmp:
            db=Path(tmp)/"pack.db"
            with gzip.open(archive,"rb") as src,db.open("wb") as dest: shutil.copyfileobj(src,dest)
            require(db.stat().st_size==e["uncompressedBytes"],"Unexpected uncompressed size")
            with closing(read_db(db)) as conn:
                items,records,owned,geoms=inspect(conn,pack,e,candidates)
                query=query_for(items); raw_path=None; err=None; elements=[]; timestamp=None
                if query:
                    query_path=a.output_dir/f"{pack}-overpass-query.txt"
                    query_path.write_text(query+"\n",encoding="utf-8")
                    try:
                        response=fetch(query)
                    except (subprocess.CalledProcessError,ValueError) as ex:
                        err=getattr(ex,"stderr",None) or str(ex)
                        failures.append({"packId":pack,"error":err})
                    else:
                        raw_path=a.output_dir/f"{pack}-osm.json"; write(raw_path,response)
                        elements=response["elements"];timestamp=response.get("osm3s",{}).get("timestamp_osm_base")
                for item in items:
                    if item["status"]=="retained_for_source_review":
                        if err is not None:
                            item["sourceEvidenceUnavailable"]=True
                        else:
                            item["sourceEvidence"]=classify_sources(item["record"],owned[item["placeId"]],elements)
                affected=impacts(conn,records,geoms,items)
        open_count=sum(bool(t.get("sourceEvidence",{}).get("allOwnedRingsUniqueOpenSourceMatches")) for t in items)
        absent=sum(t["status"]=="absent_from_current_pack" for t in items)
        result.append({"packId":pack,"sourceVersion":e["version"],"sourceSha256":e["sha256"],
            "previousCandidateCount":len(items),"absentCandidateCount":absent,
            "fullyMatchedOpenSourceOwnerCount":open_count,"affectedSettlementCount":len(affected),
            "sourceError":err,"osmBaseTimestamp":timestamp,"osmResponseSha256":sha256(raw_path) if raw_path else None,
            "candidates":items,"affectedSettlements":affected})
        print(f"  {absent} absent; {open_count} exact open-source owner candidates; {len(affected)} affected settlement rows"
              +(" (source unavailable)" if err else ""),flush=True)
    require(sha256(a.manifest)==MANIFEST and sha256(a.priority_evidence)==PRIORITY,"Input drift")
    report={"manifestSha256":MANIFEST,"priorityEvidenceSha256":PRIORITY,"checkedUtc":datetime.now(timezone.utc).isoformat(),
            "source":ENDPOINT,"generatorSimplificationTolerance":TOLERANCE,"packCount":len(result),
            "previousCandidateCount":sum(p["previousCandidateCount"] for p in result),
            "absentCandidateCount":sum(p["absentCandidateCount"] for p in result),
            "fullyMatchedOpenSourceOwnerCount":sum(p["fullyMatchedOpenSourceOwnerCount"] for p in result),
            "affectedSettlementCount":sum(p["affectedSettlementCount"] for p in result),
            "sourceErrors":failures,"packs":result,"reviewOnly":True,"databaseModified":False,"releasePublished":False,
            "note":"Exact stored ring match to current OSM way (including generator simplification) is source evidence, not automatic removal authority. Closed ways and relation tags alone do not prove legitimate or illegitimate polygon geometry. Current source absence is not historical absence."}
    write(a.output_dir/"india-admin-source-review.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="packs"},indent=2),flush=True)
    if failures:
        print("Some source requests failed; review is partial and must not be treated as complete.",flush=True)
    print(f"Read-only report: {a.output_dir/'india-admin-source-review.json'}",flush=True)


if __name__=="__main__":
    main()

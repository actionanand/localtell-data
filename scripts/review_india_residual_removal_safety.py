#!/usr/bin/env python3
"""Read-only review of exact open-way matches, especially state gates.

Do not repair, delete, or publish any geometry. Compare client point-in-ring
coverage with and without the questioned rings, and record independent state
reference agreement. Retrieve full relation membership for real-place matches.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from build_geographic_pack import assemble_rings
from review_india_admin_source_ways import classify_sources, fetch, read, write, ring_fingerprint
from review_india_residual_geometry import MANIFEST, SUMMARY
from stage_uttarakhand_final_names import rows
from state_tools import sha256
from test_locality_lookup import contains, parse_ring, SETTLEMENT_TYPES
from screen_india_packs import norm

REPORT = "4270f07332c818af12c07c9823029dc4af1f00ea6e1ef347b63c8cb2084327eb"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
EXACT_PACKS = {"TN", "KL", "HR", "MH"}
NEIGHBORS = {"TN": ("TN", "KL", "KA", "AP", "PY"),
             "KL": ("KL", "TN", "KA", "PY")}
RELATIONS = {("TN",22144):9628858, ("HR",2442):3730390, ("HR",2472):3577685}
COUNTS = {"state_gate":21, "lower_admin_no_same_name_relation":5,
          "lower_admin_with_relation":1, "settlement":2, "unconfirmed":46}


def category(item):
    if not item.get("sourceEvidence", {}).get("allOwnedRingsUniqueOpenSourceMatches"):
        return "unconfirmed"
    r = item["record"]
    if r["place_type"] != "administrative_boundary": return "settlement"
    if r["admin_level"] == "4": return "state_gate"
    if r["admin_level"] not in {"5", "6"}: return "unconfirmed"
    return ("lower_admin_with_relation" if item["sourceEvidence"]["exactNameRelations"]
            else "lower_admin_no_same_name_relation")


def classify_report(report):
    counts=Counter()
    groups=defaultdict(list)
    inventory=[]
    for p in report["packs"]:
        for t in p["candidateOwners"]:
            role=category(t)
            count=sum(g["screenedInvalid"] for g in t["geometryEvidence"])
            counts[role]+=count
            inventory.append({"packId":p["packId"],"record":t["record"],"category":role,
                              "invalidGeometryIds":[g["geometryId"] for g in t["geometryEvidence"] if g["screenedInvalid"]]})
            if role!="unconfirmed": groups[p["packId"]].append(t)
    require(dict(counts)==COUNTS and set(groups)==EXACT_PACKS,"Exact residual review scope differs")
    return inventory,groups


class Pack:
    def __init__(self, stack, directory, base, entry):
        self.entry=entry; self.code=entry["id"]; self.name=entry["name"]
        archive=base/f"{self.code}.db.gz"
        require(sha256(archive)==entry["sha256"] and archive.stat().st_size==entry["compressedBytes"],
                f"{self.code}: archive mismatch")
        path=directory/f"{self.code}.db"
        with gzip.open(archive,"rb") as src,path.open("wb") as dst: shutil.copyfileobj(src,dst)
        require(path.stat().st_size==entry["uncompressedBytes"],"Wrong DB size")
        self.conn=stack.enter_context(closing(read_db(path))); integrity(self.conn)
        meta=dict(self.conn.execute("SELECT key,value FROM pack_meta"))
        require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==
                (self.code,str(entry["version"]),"3"),"Wrong pack metadata")
        self.rows=rows(self.conn)
        self.raw=defaultdict(dict); self.rings={}
        for gid,pid,raw in self.conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
            require(pid in self.rows and gid not in self.rings,"Bad geometry owner")
            self.raw[pid][gid]=raw; self.rings[gid]=(pid,parse_ring(raw))
        self.rtree={r[0]:r[1:] for r in self.conn.execute("SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree")}
        require(self.rtree.keys()==self.rings.keys(),"Geometry/RTree mismatch")
        self.admin={i for i,r in self.rows.items() if r["place_type"]=="administrative_boundary"}
        self.state_ids={i for i in self.admin if self.rows[i]["admin_level"]=="4"}
        self.canonical={i for i in self.state_ids if norm(self.rows[i]["name"])==norm(self.name)}
        self.settlements=[r for r in self.rows.values() if r["place_type"] in SETTLEMENT_TYPES
                          and r["latitude"] is not None and r["longitude"] is not None]
        self.faces={}
    def hits(self,y,x):
        return {self.rings[g][0] for (g,) in self.conn.execute(
            "SELECT id FROM place_geometry_rtree WHERE min_lat<=? AND max_lat>=? AND min_lng<=? AND max_lng>=?",
            (y,y,x,x)) if contains(self.rings[g][1],y,x)}
    def area(self,owners):
        from shapely.ops import unary_union
        values=[]
        for i in owners:
            for gid in self.raw[i]:
                if gid not in self.faces: self.faces[gid]=parity_area(self.rings[gid][1])
                values.append(self.faces[gid])
        return unary_union(values)


def parity_area(ring):
    """Diagnostic even/odd polygonal interior, not an asserted real boundary."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import polygonize, unary_union
    points=[(x,y) for y,x in ring]
    p=Polygon(points)
    if p.is_valid and not p.is_empty and p.area>0: return p
    faces=list(polygonize(unary_union(LineString(points))))
    return unary_union([f for f in faces if contains(ring,f.representative_point().y,f.representative_point().x)])


def in_box(y,x,box):
    south,west,north,east=box
    return south<=y<=north and west<=x<=east


def verify_items(p, report, items, source_dir):
    raw_path=source_dir/f"{p.code}-osm.json"
    require(not report["sourceError"] and sha256(raw_path)==report["osmResponseSha256"],"Wrong raw OSM evidence")
    response=read(raw_path)
    require(not response.get("remark") and response.get("osm3s",{}).get("timestamp_osm_base")==report["osmBaseTimestamp"],
            "Incomplete source evidence")
    for t in items:
        i=t["placeId"]
        require(p.rows[i]==t["record"] and set(p.raw[i])=={g["geometryId"] for g in t["geometryEvidence"]},
                "Stored owner identity differs")
        for g in t["geometryEvidence"]:
            ident=g["geometryId"]
            require(ring_fingerprint(p.raw[i][ident])==g["geometrySha256"] and list(p.rtree[ident])==g["rtreeBounds"],
                    "Stored ring or RTree changed")
        require(classify_sources(t["record"],p.raw[i],response["elements"])==t["sourceEvidence"],
                "Raw source match differs from report")


def state_review(p, items, packs, refs):
    from shapely.geometry import Point
    from shapely.prepared import prep
    from review_india_cross_state_districts import area_km2
    ids={t["placeId"] for t in items}
    require(len(p.canonical)==1 and ids<=p.state_ids-p.canonical,"Canonical state gate cannot be removed")
    retained=p.state_ids-ids
    require(retained and not p.area(retained).is_empty,"No retained state gate")
    potential=p.area(ids)
    loss=potential.difference(p.area(retained))
    prepared={k:prep(refs[k]) for k in packs}
    boxes=[g["bbox"] for t in items for g in t["geometryEvidence"]]
    def point_report(y,x):
        old=p.hits(y,x)&p.state_ids
        return {"latitude":y,"longitude":x,"beforeGateIds":sorted(old),"afterGateIds":sorted(old-ids),
                "canonicalGate":bool(old&p.canonical),
                "insideSOI":[k for k,ref in prepared.items() if ref.covers(Point(x,y))],
                "neighborGateIds":{k:sorted(v.hits(y,x)&v.state_ids) for k,v in packs.items() if k!=p.code}}
    checked=Counter(); affected=[]; changes=[]; same_state_loss=[]
    for k,v in packs.items():
        for r in v.settlements:
            checked[k]+=1
            y,x=r["latitude"],r["longitude"]
            if not any(in_box(y,x,b) for b in boxes): continue
            before=p.hits(y,x)&p.state_ids
            if before&ids:
                q=dict(point_report(y,x),sourcePack=k,record=r)
                affected.append(q)
                if not q["afterGateIds"]:
                    changes.append(q)
                    if k==p.code: same_state_loss.append(q)
    # Grid points are diagnostic only; continuous area loss is reported too.
    samples=Counter(); lost_samples=[]
    visited=set()
    for b in boxes:
        for iy in range(21):
            for ix in range(21):
                y=b[0]+(b[2]-b[0])*iy/20; x=b[1]+(b[3]-b[1])*ix/20
                key=(round(y,9),round(x,9))
                if key in visited: continue
                visited.add(key); samples["tested"]+=1
                before=p.hits(y,x)&p.state_ids
                if before&ids:
                    samples["insideTarget"]+=1
                    if not (before-ids):
                        q=point_report(y,x); lost_samples.append(q)
                        samples["gateLoss"]+=1
                        if p.code in q["insideSOI"]: samples["gateLossInsideHomeSOI"]+=1
    return {"candidateIds":sorted(ids),"canonicalOwnerIds":sorted(p.canonical),
            "retainedCanonicalGeometryIds":sorted(g for i in p.canonical for g in p.raw[i]),
            "targetAreaKm2":area_km2(potential),"gateLossAreaKm2":area_km2(loss),
            "gateLossInsideSOIKm2":{k:area_km2(loss.intersection(ref)) for k,ref in refs.items()},
            "gateLossInsideNeighborCanonicalKm2":{k:area_km2(loss.intersection(v.area(v.canonical)))
               for k,v in packs.items() if k!=p.code and len(v.canonical)==1},
            "settlementRepresentativesScanned":dict(checked),"affectedRepresentativeCount":len(affected),
            "gateChangedRepresentatives":changes,"samePackGateLossCount":len(same_state_loss),
            "sampleCounts":dict(samples),"gateLossSamples":lost_samples,
            "targetRepresentativeChecks":[dict(point_report(t["record"]["latitude"],t["record"]["longitude"]),placeId=t["placeId"]) for t in items],
            "authorizedRemoval":False}


def other_review(p,t):
    r=t["record"]; i=r["id"]; role=category(t)
    boxes=[g["bbox"] for g in t["geometryEvidence"]]
    contained=[]; assigned=[]; loss=[]
    field={"5":"district","6":"sub_district"}.get(r["admin_level"]) if r["place_type"]=="administrative_boundary" else None
    for z in p.settlements:
        y,x=z["latitude"],z["longitude"]
        is_assigned=bool(field and norm(z[field])==norm(r["name"]))
        if is_assigned: assigned.append(z)
        if not is_assigned and not any(in_box(y,x,b) for b in boxes): continue
        hits=p.hits(y,x)
        if i in hits: contained.append(z)
        if field and i in hits:
            remaining={j for j in hits-{i} if j in p.admin and p.rows[j]["admin_level"]==r["admin_level"]}
            if not remaining or (is_assigned and not any(norm(p.rows[j]["name"])==norm(z[field]) for j in remaining)):
                loss.append({"record":z,"remainingSameLevelOwners":sorted(remaining)})
    peers=[z for z in p.rows.values() if z["id"]!=i and norm(z["name"])==norm(r["name"])]
    return {"record":r,"category":role,"containedSettlements":contained,"assignedSettlements":assigned,
            "possibleHierarchyCoverageLoss":loss,"sameNameStoredPeers":peers,
            "relationCandidates":t["sourceEvidence"]["exactNameRelations"],"authorizedRemoval":False}


def relation_preview(data, ident):
    from shapely.geometry import Polygon
    from shapely.validation import explain_validity
    rel=[e for e in data["elements"] if e["type"]=="relation" and e["id"]==ident]
    require(len(rel)==1,"Relation missing or ambiguous")
    r=rel[0]; ways={}; endpoints={}
    for w in data["elements"]:
        if w["type"]!="way": continue
        ns=w.get("nodes",[]); geometry=w.get("geometry",[])
        if len(ns)<2 or len(ns)!=len(geometry) or any("lat" not in n or "lon" not in n for n in geometry): continue
        ways[w["id"]]=[(n["lat"],n["lon"]) for n in geometry]
        endpoints[w["id"]]=(ns[0],ns[-1])
    members=r.get("members",[])
    outer=[m["ref"] for m in members if m["type"]=="way" and m["role"] in ("outer","")]
    inner=[m["ref"] for m in members if m["type"]=="way" and m["role"]=="inner"]
    unsupported=[m for m in members if (m["type"]=="relation" or
        (m["type"]=="way" and m["role"] not in ("outer","","inner")))]
    o=assemble_rings(outer,ways,endpoints); h=assemble_rings(inner,ways,endpoints) if inner else []
    def inspect(rings):
        result=[]
        for ring in rings:
            p=Polygon([(x,y) for y,x in ring])
            result.append({"vertices":len(ring),"valid":p.is_valid and not p.is_empty and p.area>0,
                           "validityReason":explain_validity(p)})
        return result
    return {"relationId":ident,"tags":r.get("tags",{}),"outerWayIds":outer,"innerWayIds":inner,
            "unsupportedMembers":unsupported,"missingWayIds":sorted(set(outer+inner)-ways.keys()),
            "allMemberChainsAssembled":bool(o) and (not inner or bool(h)) and not unsupported,
            "outerRings":inspect(o),"innerRings":inspect(h),
            "note":"Geometry assembly evidence only; identity, nesting, holes and lookup impact must be reviewed before reconstruction."}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for name in ("release-dir","source-review-dir","soi-states","output-dir"): a.add_argument("--"+name,type=Path,required=True)
    a.add_argument("--skip-relation-fetch",action="store_true")
    args=a.parse_args()
    require(not args.output_dir.exists(),"Choose a fresh output directory")
    import shapely
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    require(sha256(args.soi_states)==SOI,"Wrong SOI reference")
    manifest=args.release_dir/"manifest.json"
    report_path=args.source_review_dir/"india-residual-geometry-review.json"
    require(sha256(manifest)==MANIFEST and sha256(report_path)==REPORT,"Wrong pinned review/baseline")
    report=read(report_path)
    require(report["manifestSha256"]==MANIFEST and report["screeningSummarySha256"]==SUMMARY
            and report["reviewOnly"] and not report["databaseModified"],"Invalid report")
    inventory,groups=classify_report(report)
    entries={e["id"]:e for e in read(manifest)["packs"]}
    by_pack={p["packId"]:p for p in report["packs"]}
    needed=EXACT_PACKS|{k for v in NEIGHBORS.values() for k in v}
    features=feature_list(args.soi_states)
    args.output_dir.mkdir(parents=True)
    gates={}; others=[]; relation_results=[]
    with tempfile.TemporaryDirectory(prefix="residual-removal-safety-") as tmp, ExitStack() as stack:
        packs={k:Pack(stack,Path(tmp),args.release_dir,entries[k]) for k in sorted(needed)}
        refs={k:reference_for(features,entries[k]["name"]) for k in sorted(needed & {"TN","KL","KA","AP","PY"})}
        for k,items in sorted(groups.items()):
            p=packs[k]; verify_items(p,by_pack[k],items,args.source_review_dir)
            gate=[t for t in items if category(t)=="state_gate"]
            if gate:
                print(f"Reviewing {k}: {len(gate)} noncanonical level-4 rings...",flush=True)
                gates[k]=state_review(p,gate,{j:packs[j] for j in NEIGHBORS[k]},{j:refs[j] for j in NEIGHBORS[k]})
                print(json.dumps({x:gates[k][x] for x in ("gateLossAreaKm2","gateLossInsideSOIKm2","samePackGateLossCount","sampleCounts")}),flush=True)
            for t in items:
                if category(t)!="state_gate": others.append(dict(other_review(p,t),packId=k))
    for (k,i),ident in RELATIONS.items():
        if args.skip_relation_fetch: break
        query=f"[out:json][timeout:60];rel(id:{ident})->.r;.r out body;way(r.r);out body geom;"
        path=args.output_dir/f"{k}-{ident}-relation-osm.json"
        try:
            d=fetch(query); write(path,d)
            evidence=relation_preview(d,ident)
            relation_results.append(dict(evidence,packId=k,placeId=i,sourceSha256=sha256(path),osmBaseTimestamp=d.get("osm3s",{}).get("timestamp_osm_base")))
        except (subprocess.CalledProcessError,ValueError,RecursionError) as ex:
            relation_results.append({"packId":k,"placeId":i,"relationId":ident,"error":getattr(ex,"stderr",None) or str(ex)})
    result={"manifestSha256":MANIFEST,"reviewSha256":REPORT,"soiSha256":SOI,"shapelyVersion":shapely.__version__,
            "categoryCounts":COUNTS,"inventory":inventory,"stateGateReviews":gates,"otherOpenWayReviews":others,
            "relationReviews":relation_results,"relationFetchSkipped":args.skip_relation_fetch,
            "identicalStoredGroupsDeferred":report["identicalStoredGroups"],"reviewOnly":True,"databaseModified":False,
            "releasePublished":False,"authorizedRemovalCount":0}
    path=args.output_dir/"india-residual-removal-safety.json"; write(path,result)
    print(f"Read-only removal safety evidence: {path}",flush=True)

if __name__=="__main__": main()

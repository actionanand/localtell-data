#!/usr/bin/env python3
"""Read-only exact identity, local roster and spatial review of the final targeted evidence."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import json
from pathlib import Path
import re
import tempfile
import unicodedata

from apply_india_name_corrections import require
from extract_tawang_lgd_snapshot import PARQUET_SHA, SOURCE_CSV_SHA, GENERATED_AT, COMMIT, COLUMNS, SOURCE
from review_india_residual_removal_safety import Pack, SOI
from review_india_final_residual_hierarchy import BOUNDARY_SHA, METADATA_SHA, code
from stage_india_targeted_formatting import CANDIDATE, EVIDENCE, FLAGS, read, write
from state_tools import sha256
from test_locality_lookup import contains

SPATIAL={"overlapping_district_polygons","overlapping_sub_district_polygons",
         "district_polygon_disagreement","sub_district_polygon_disagreement"}
MISMATCH={"district_polygon_disagreement","sub_district_polygon_disagreement"}
LEVELS={"settlement_has_admin_level","unexpected_admin_level"}
SOURCES=[
 "https://lgdirectory.gov.in/downloadDirectory.do",
 "https://github.com/vanga/india-local-government-directory/tree/"+COMMIT+"/data",
 "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts",
 "https://wiki.openstreetmap.org/wiki/India/Administrative_Boundaries",
 "https://ayodhya.nic.in/tehsil/",
 "https://prayagraj.nic.in/tehsil/",
 "https://localbodies.up.nic.in/DLBGO/1311%20%2004-12-2025.pdf",
 "https://dilrmp.gov.in/dilrmpold/PhyscialComponent/CLR/village-level/4061",
 "https://pmay-urban.gov.in/uploads/planning-developments/62c55024d6bcd-Planning%20Areas_.pdf",
 "https://ejalshakti.gov.in/JJM/JJMReports/profiles/schemeProfile.aspx?SchemeId=UuewvanIIhCqKVfrFgokBg%3D%3D",
 "https://belgaum.cantt.gov.in/contact-us/",
 "https://centraltibetanreliefcommittee.net/index.php/7975-2/",
 "https://overpass-api.de/api/interpreter",
]


def key(s):
    return "".join(c for c in unicodedata.normalize("NFKC",str(s or "")).casefold().replace("&"," and ")
                   if c.isalnum() or unicodedata.category(c).startswith("M"))


def admin_key(s):
    return key(re.sub(r"\b(?:district|tehsil|tahsil|taluka|taluk|mandal|circle|subdivision|subdistrict)\b",
                      "",str(s or ""),flags=re.I))


def name_options(r):
    n=r["name"]; out={n}
    if n.startswith("China "):
        out.add("Chinna "+n[6:])
    if re.search(r"\b\d{6}\s*$",n):
        # Explicitly query text before address suffix, never use as automatic rename.
        out.add(n.split(",")[0].strip() if "," in n else re.sub(r"\s*\d{6}\s*$","",n).strip())
    if r.get("state_code")=="IN-AP" and r.get("id") in {6942,35793,35883,35984}:
        out.add(n.rsplit("  ",1)[0])
    return sorted(out)


def select(e):
    rows={(q["packId"],q["record"]["id"]):dict(q) for q in e["rows"]}
    require(len(rows)==735,"Unexpected priority identities")
    for q in e["coverageOutsideState"]:
        rows.setdefault((q["packId"],q["record"]["id"]),dict(q))
    duplicate_keys=set()
    for g in e["coincidentGroups"]:
        for r in g["records"]:
            k=(g["packId"],r["id"]);duplicate_keys.add(k)
            if k in rows:
                require(rows[k]["record"]==r,"Coincident record differs")
            else:
                rows[k]={"packId":k[0],"record":r,"flags":{}}
    return rows,duplicate_keys


def state_map(entries):
    states={key(e["name"]):k for k,e in entries.items()}
    states.update({key(n):k for k,ns in {
      "CG":["Chattisgarh"],"DL":["NCT of Delhi","Delhi NCT"],
      "OD":["Orissa"],"UK":["Uttaranchal"],"PY":["Pondicherry"],
      "DH":["Dadra & Nagar Haveli and Daman & Diu","Dadra and Nagar Haveli","Daman and Diu"],
      "AN":["Andaman and Nicobar"],"JK":["Jammu & Kashmir"],
      "TN":["Tamilnadu"]}.items() for n in ns})
    return states


def check_source(p,m):
    require(sha256(p)==PARQUET_SHA and sha256(m)==METADATA_SHA,"Unexpected LGD files")
    v=read(m)
    require((v["parquet_sha256"],v["source_csv_sha256"],v["generated_at"],v["source_url"])==
            (PARQUET_SHA,SOURCE_CSV_SHA,GENERATED_AT,SOURCE),"Unexpected LGD metadata")


def lgd_roster(path, selected, states, refs):
    import duckdb
    names=defaultdict(set); districts=defaultdict(set)
    for k,q in selected.items():
        r=q["record"]
        names[k[0]].update(key(s) for s in name_options(r) if s)
        districts[k[0]].add(admin_key(r["district"]))
        for h in q.get("containingAdministrativePolygons",[]):
            if h["level"]=="5":
                districts[k[0]].add(admin_key(h["name"]))
        for h in refs[k]:
            districts[k[0]].add(admin_key(h["district"]))
    direct=defaultdict(list); inventory=defaultdict(set); totals=Counter()
    all_states=defaultdict(set)
    with duckdb.connect(":memory:") as conn:
        cur=conn.execute("SELECT "+", ".join(COLUMNS)+" FROM read_parquet(?)",[str(path)])
        while True:
            batch=cur.fetchmany(20000)
            if not batch:break
            for v in batch:
                k=states.get(key(v[1]))
                if k not in names:continue
                nk=key(v[7]);dk=admin_key(v[3])
                all_states[k].add(str(v[1]))
                if dk in districts[k]:
                    inventory[k,dk].add((str(v[2]),str(v[3]),str(v[4]),str(v[5])))
                if nk in names[k]:
                    q=dict(zip(COLUMNS,[None if x is None else str(x) for x in v]))
                    totals[k,nk]+=1
                    # Retain all hits up to a safe report size. Totals preserve
                    # ambiguity even if many same-name villages exist.
                    if len(direct[k,nk])<50:direct[k,nk].append(q)
    return direct,totals,inventory,{k:sorted(v) for k,v in all_states.items()}


def ref_hits(path,selected,states):
    from shapely.geometry import Point,shape
    from shapely import make_valid
    from shapely.strtree import STRtree
    require(sha256(path)==BOUNDARY_SHA,"Wrong pinned subdistrict geometry source")
    bystate=defaultdict(list)
    for k,q in selected.items():
        r=q["record"];y,x=r["latitude"],r["longitude"]
        if y is not None and x is not None:bystate[k[0]].append((k,Point(x,y)))
    trees={c:STRtree([p for _,p in v]) for c,v in bystate.items()}
    result={k:[] for k in selected}
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():continue
            z=json.loads(line);p=z["properties"];c=states.get(key(p.get("stname")))
            if c not in trees:continue
            g=shape(z["geometry"])
            # Both level-6 containment and reference validity are descriptive.
            # An invalid reference is never used as authority to edit a pack.
            hit=trees[c].query(g)
            if not len(hit):continue
            valid=g.is_valid
            if not valid:g=make_valid(g)
            for i in hit:
                k,point=bystate[c][int(i)]
                if g.covers(point):
                    result[k].append({"state":p.get("stname"),"district":p.get("dtname"),
                      "subdistrict":p.get("sdtname"),"stateCode":code(p.get("state_lgd")),
                      "districtCode":code(p.get("dist_lgd")),"subdistrictCode":code(p.get("subdt_lgd")),
                      "originalReferenceValid":valid})
    return result


def source_scope(q, duplicate):
    a=set(q["flags"].get("nameReview",[])); b=set(q["flags"].get("hierarchyReview",[]))
    # Query source objects only if semantic name/identity or independent
    # membership evidence is needed. Do not requery all 281 level flags.
    if q["record"]["place_type"]=="administrative_boundary":return False
    if duplicate or a.intersection({"generic:name","possible_foreign_label:name","possible_postal_code:name",
                                    "long_label:name","legacy_name_candidate:name","previous_foreign_name_candidate:name"}):
        return True
    if a&FLAGS and len(name_options(q["record"]))>1:return True
    return bool(b&MISMATCH) and q["packId"]!="AR"


def osm_review(selected, duplicate_keys):
    from review_india_osm_names import fetch,review_row,ENDPOINT
    targets=[(k,q) for k,q in sorted(selected.items()) if source_scope(q,k in duplicate_keys)]
    result={}; errors=[];stamps=[]
    for start in range(0,len(targets),12):
        batch=targets[start:start+12]
        src=[dict(q["record"],packId=k[0]) for k,q in batch]
        try:
            elements,stamp=fetch(src,http_get=True)
            stamps.append({"rows":[list(k) for k,_ in batch],"osmBaseTimestamp":stamp,
                           "elementCount":len(elements)})
            for (k,_),r in zip(batch,src):
                result[k]=review_row(r,elements)
        except Exception as exc:
            err=str(exc)
            if getattr(exc,"stderr",None):err+=": "+str(exc.stderr)
            errors.append({"rows":[list(k) for k,_ in batch],"error":err})
        print(f"OSM: {min(start+12,len(targets))}/{len(targets)} targeted rows; {len(errors)} source errors",flush=True)
    return result,errors,stamps,len(targets)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for s in ("scan-dir","evidence","soi-states","lgd-boundaries","lgd-parquet","lgd-metadata","output"):
        ap.add_argument("--"+s,type=Path,required=True)
    ap.add_argument("--osm",action="store_true",help="Retrieve selected exact-name and nearby OSM source evidence")
    a=ap.parse_args()
    require(not a.output.exists(),"Choose fresh output path")
    require(sha256(a.scan_dir/"manifest.json")==CANDIDATE and sha256(a.evidence)==EVIDENCE and
            sha256(a.soi_states)==SOI,"Wrong pinned candidate or reference")
    check_source(a.lgd_parquet,a.lgd_metadata)
    evidence=read(a.evidence);selected,duplicate_keys=select(evidence)
    entries={e["id"]:e for e in read(a.scan_dir/"manifest.json")["packs"]}
    states=state_map(entries)
    spatial={k:q for k,q in selected.items() if set(q["flags"].get("hierarchyReview",[]))&SPATIAL
             or q["flags"].get("nameReview") or k in duplicate_keys
             or "outside_stored_state_polygon" in q["flags"].get("coverageReview",[])}
    print(f"Reviewing {len(selected)} distinct evidence rows, {len(spatial)} focused spatial/name/identity rows",flush=True)
    refs=ref_hits(a.lgd_boundaries,spatial,states)
    print("LGD boundary candidate intersections collected",flush=True)
    roster,totals,inventory,state_names=lgd_roster(a.lgd_parquet,spatial,states,refs)
    print("LGD exact/explicit variant names and parent rosters collected",flush=True)
    # SOI confirms the five administrative representative exceptions only.
    from shapely.geometry import Point
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    features=feature_list(a.soi_states);home={}
    outside_keys={(q["packId"],q["record"]["id"]) for q in evidence["coverageOutsideState"]}
    soi_errors={}
    for k in sorted({k[0] for k in outside_keys}):
        try:home[k]=reference_for(features,entries[k]["name"])
        except Exception as exc:soi_errors[k]=str(exc)
    rows_out=[]
    with tempfile.TemporaryDirectory(prefix="targeted-evidence-") as tmp:
        for c in sorted({k[0] for k in selected}):
            with ExitStack() as stack:
                p=Pack(stack,Path(tmp),a.scan_dir,entries[c])
                for k,q in sorted(selected.items()):
                    if k[0]!=c:continue
                    r=q["record"];i=k[1]
                    require(p.rows[i]==r,f"{c}/{i}: source record differs")
                    y,x=r["latitude"],r["longitude"]
                    hits=p.hits(y,x) if y is not None and x is not None else set()
                    owned=sorted(p.raw[i])
                    v={"packId":c,"record":r,"flags":q["flags"],"isCoincidentGroupMember":k in duplicate_keys,
                       "ownedGeometryIds":owned,"ownRepresentativeInside":any(contains(p.rings[g][1],y,x) for g in owned)
                          if y is not None and x is not None else None,
                       "actualContainingAdminRecords":[p.rows[j] for j in sorted(hits&p.admin)],
                       "insideActualStateGate":bool(hits&p.state_ids)}
                    if "containingAdministrativePolygons" in q:
                        old={z["id"] for z in q["containingAdministrativePolygons"]}
                        require(old==hits&p.admin,f"{c}/{i}: stored containing evidence differs")
                    if k in spatial:
                        v["referenceSubdistricts"]=refs[k]
                        opts=name_options(r)
                        v["lgdNameEvidence"]=[{"query":s,"matchCount":totals[c,key(s)],
                                               "matches":roster[c,key(s)]} for s in opts]
                        ds={admin_key(r["district"])}|{admin_key(h["district"]) for h in refs[k]}
                        ds|={admin_key(p.rows[j]["name"]) for j in hits&p.admin if p.rows[j]["admin_level"]=="5"}
                        v["lgdDistrictSubdistrictInventory"]=[list(z) for d in sorted(ds) for z in sorted(inventory[c,d])]
                    if k in outside_keys:
                        v["insideHomeSOIReference"]=home[c].covers(Point(x,y)) if c in home else None
                    rows_out.append(v)
            (Path(tmp)/f"{c}.db").unlink()
            print(f"Verified {c} record identities and ownership",flush=True)
    source,errors,stamps,n=osm_review(selected,duplicate_keys) if a.osm else ({},[],[],0)
    for v in rows_out:
        k=(v["packId"],v["record"]["id"])
        if k in source:v["osm"]=source[k]
    counts=Counter()
    for v in rows_out:
        if set(v["flags"].get("hierarchyReview",[]))&LEVELS:
            counts["levelFlags"]+=1
        if set(v["flags"].get("hierarchyReview",[]))&SPATIAL:
            counts["spatialFlags"]+=1
        if v["flags"].get("nameReview"):counts["nameFlags"]+=1
        if v.get("referenceSubdistricts"):counts["hasReferenceSubdistrict"]+=1
    result={"sourceManifestSha256":CANDIDATE,"evidenceSha256":EVIDENCE,
            "lgdParquetSha256":PARQUET_SHA,"lgdMetadataSha256":METADATA_SHA,
            "lgdBoundarySha256":BOUNDARY_SHA,"soiSha256":SOI,"lgdSnapshotGeneratedAt":GENERATED_AT,
            "referenceSources":SOURCES,"lgdStateNames":state_names,"rowCount":len(rows_out),
            "counts":dict(counts),"osmRequested":a.osm,"osmTargetCount":n,
            "osmReviewedCount":len(source),"osmBaseTimestamps":stamps,"osmErrors":errors,
            "soiErrors":soi_errors,"records":rows_out,"coincidentGroups":evidence["coincidentGroups"],
            "reviewOnly":True,"databaseModified":False,"authorizedRemovals":0,
            "note":"Exact or variant roster matches, source tags, and point containment are evidence only. Missing matches, geography conflicts and shared coordinates do not authorize renaming, moving or deleting records."}
    write(a.output,result)
    print(json.dumps({k:v for k,v in result.items() if k in ("rowCount","counts","osmTargetCount","osmReviewedCount","osmErrors","soiErrors")},indent=2))
    print("Read-only evidence:",a.output,flush=True)


if __name__=="__main__":main()

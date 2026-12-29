#!/usr/bin/env python3
"""Read-only LGD and stored-coverage review for the five remaining identity cases."""
import argparse
from collections import defaultdict
from contextlib import ExitStack
from difflib import get_close_matches
import json
from pathlib import Path
import re
import tempfile
import unicodedata

from apply_india_name_corrections import require
from extract_tawang_lgd_snapshot import (PARQUET_SHA,SOURCE_CSV_SHA,GENERATED_AT,COMMIT,COLUMNS,SOURCE)
from review_india_admin_source_ways import read,write
from review_india_residual_removal_safety import Pack,MANIFEST,SOI,parity_area
from stage_india_residual_numeric_topology import PRIOR,PRIOR_QA
from stage_india_residual_special_topology import SPECIAL,HOLD
from state_tools import sha256
from test_locality_lookup import contains,SETTLEMENT_TYPES

BOUNDARY_SHA="342fd020fd0fb3a0195c7b04112b84cbc81023e32b60cc39223a7f19abc7d09f"
METADATA_SHA="50e7a59cde7aa1eff46c85d05342bd55969f8889dadddfa0dd1652a86bd530aa"
DISTRICTS={
 "CG":{"jashpur"},"JH":{"gumla"},"GJ":{"kachchh","kutch","kachchh district","surat"},
 "RJ":{"jhalawar","pratapgarh"},"MP":{"guna","neemuch"},
}
# LGD codes supplied by actual source relation tags, not inferred from names.
SOURCE_CODES={("CG",5203):"2716",("GJ",3992):"3938",("RJ",36704):"3683",("RJ",36763):"7035"}
# Explicit English alias already stored in a genuine bilingual place name.
BALADIYA=3605
REF_SOURCES=[
 "https://lgdirectory.gov.in/downloadDirectory.do",
 "https://github.com/vanga/india-local-government-directory/tree/"+COMMIT+"/data",
 "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts",
 "https://gumla.nic.in/subdivision/raidih/",
 "https://jashpur.nic.in/en/subdivision-blocks/",
 "https://guna.nic.in/en/tehsil/",
 "https://neemuch.nic.in/en/revenue-administration/",
 "https://kachchh.nic.in/village-panchayats/",
 "https://surat.nic.in/taluka/",
]


def key(v):
    return "".join(ch for ch in unicodedata.normalize("NFKC",str(v or "")).casefold() if ch.isalnum())


def admin_key(v):
    return key(re.sub(r"\b(district|tehsil|tahsil|taluka|taluk|subdistrict|block)\b"," ",str(v or ""),flags=re.I))


def code(v):
    return str(v).split(".")[0].lstrip("0") if v is not None else ""


def roster(path,metadata_path,states):
    require(sha256(path)==PARQUET_SHA and sha256(metadata_path)==METADATA_SHA,"Wrong LGD snapshot files")
    m=read(metadata_path)
    require((m["parquet_sha256"],m["source_csv_sha256"],m["generated_at"],m["source_url"])==
            (PARQUET_SHA,SOURCE_CSV_SHA,GENERATED_AT,SOURCE),"Unexpected LGD metadata")
    import duckdb
    names=sorted({n for v in DISTRICTS.values() for n in v})
    marks=",".join("?" for _ in names)
    with duckdb.connect(":memory:") as conn:
        result=conn.execute("SELECT "+", ".join(COLUMNS)+" FROM read_parquet(?) WHERE LOWER(TRIM(district_name)) IN ("+marks+") ORDER BY state_code,district_code,subdistrict_code,village_code",
                            [str(path),*names]).fetchall()
    out=defaultdict(list)
    for row in result:
        r=dict(zip(COLUMNS,[None if v is None else str(v) for v in row]))
        k=states.get(key(r["state_name"]))
        if k and r["district_name"].strip().casefold() in DISTRICTS[k]:out[k].append(r)
    require(set(out)==set(DISTRICTS) and all(out[k] for k in out),"Incomplete selected LGD roster")
    return out


def load_boundaries(path,states,villages):
    from shapely.geometry import shape
    from shapely.ops import unary_union
    from shapely import make_valid
    require(sha256(path)==BOUNDARY_SHA,"Wrong LGD boundary snapshot")
    refs=defaultdict(list);meta=defaultdict(list)
    district_codes={k:{code(r["district_code"]) for r in v} for k,v in villages.items()}
    wanted=set(SOURCE_CODES.values())
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():continue
            obj=json.loads(line);p=obj["properties"];k=states.get(key(p.get("stname")))
            i=code(p.get("subdt_lgd"))
            if not i or not (i in wanted or (k in district_codes and code(p.get("dist_lgd")) in district_codes[k])):continue
            raw=shape(obj["geometry"])
            g=raw if raw.is_valid else make_valid(raw)
            polys=[g] if g.geom_type=="Polygon" else [v for v in g.geoms if v.geom_type in ("Polygon","MultiPolygon")]
            g=unary_union(polys)
            require(g.is_valid and not g.is_empty,"Unusable selected LGD boundary")
            refs[i].append(g);meta[i].append({"state":p.get("stname"),"district":p.get("dtname"),
                "subdistrict":p.get("sdtname"),"stateCode":p.get("state_lgd"),"districtCode":p.get("dist_lgd"),
                "subdistrictCode":i,"originalGeometryValid":raw.is_valid})
    return {i:unary_union(v) for i,v in refs.items()},meta


def identity_candidates(r,local):
    name="Baladiya" if r["id"]==BALADIYA and r["state_code"]=="IN-GJ" else r["name"]
    rows=[v for v in local if admin_key(v["district_name"])==admin_key(r["district"]) or
          {admin_key(v["district_name"]),admin_key(r["district"])}=={"kachchh","kutch"}]
    exact=[v for v in rows if key(v["village_name"])==key(name)]
    options=get_close_matches(key(name),sorted({key(v["village_name"]) for v in rows}),n=5,cutoff=.73)
    near=[v for v in rows if key(v["village_name"]) in options] if not exact else []
    return exact,near


def owner_review(p,i,t,refs,meta,lgd,home_refs):
    from shapely.geometry import Point
    from shapely.ops import unary_union
    from review_india_cross_state_districts import area_km2
    r=p.rows[i];expected={662,663,664} if (p.code,i)==("GJ",3992) else set(t["invalidGeometryIds"])
    require(r==t["record"] and set(p.raw[i])==expected and set(t["invalidGeometryIds"])<=expected,"Owner identity changed")
    region=p.area({i});require(region.is_valid and not region.is_empty,"Empty target parity")
    admin=r["place_type"]=="administrative_boundary";local=lgd[p.code]
    pts=[]
    for z in p.rows.values():
        if z["id"]==i:continue
        assigned=admin and admin_key(z["sub_district"])==admin_key(r["name"])
        inside=z["latitude"] is not None and z["longitude"] is not None and any(
            contains(p.rings[g][1],z["latitude"],z["longitude"]) for g in p.raw[i])
        if assigned or (inside and z["place_type"] in SETTLEMENT_TYPES):
            pts.append((z,assigned,inside))
    if not admin:pts.append((r,False,True))
    localcodes={code(v["subdistrict_code"]) for v in local}
    parentcodes={code(v["subdistrict_code"]) for v in local if admin_key(v["district_name"])==admin_key(r["district"])
                 or {admin_key(v["district_name"]),admin_key(r["district"])}=={"kachchh","kutch"}}
    candidates={j:g for j,g in refs.items() if j in parentcodes and g.intersects(region)}
    overlaps=[{"code":j,"attributes":meta[j],"intersectionKm2":area_km2(region.intersection(g)),
               "referenceAreaKm2":area_km2(g)} for j,g in sorted(candidates.items())]
    other=[j for j,z in p.rows.items() if j!=i and z["place_type"]=="administrative_boundary"
           and z["admin_level"]=="6" and admin_key(z["district"])==admin_key(r["district"])
           and p.raw.get(j) and p.area({j}).intersects(region)]
    retained=unary_union([p.area({j}) for j in other])
    records=[]
    for z,assigned,inside in pts:
        exact,near=identity_candidates(z,local) if z["place_type"] in SETTLEMENT_TYPES else ([],[])
        point=Point(z["longitude"],z["latitude"]) if z["latitude"] is not None and z["longitude"] is not None else None
        hits=sorted(p.hits(point.y,point.x)&p.admin) if point is not None else []
        codes=[j for j in sorted(parentcodes&refs.keys()) if point is not None and refs[j].covers(point)]
        records.append({"record":z,"assignedToQuestionedOwner":assigned,"insideQuestionedOwner":inside,
            "exactLGDMatches":exact,"unconfirmedSimilarLGDNames":near,
            "containingReferenceSubdistricts":[{"code":j,"attributes":meta[j]} for j in codes],
            "containingStoredAdminRecords":[p.rows[j] for j in hits if j!=i],
            "containingSOIStates":[k for k,g in home_refs.items() if point is not None and g.covers(point)]})
    source_code=SOURCE_CODES.get((p.code,i));source_rows=[v for vs in lgd.values() for v in vs if code(v["subdistrict_code"])==source_code]
    source_identities=sorted({(v["state_name"],v["district_name"],v["subdistrict_name"],v["subdistrict_code"]) for v in source_rows})
    source_shape=refs.get(source_code)
    return {"packId":p.code,"record":r,"geometryIds":sorted(p.raw[i]),"questionedParityAreaKm2":area_km2(region),
        "invalidGeometryIds":t["invalidGeometryIds"],"invalidRingParityAreaKm2":area_km2(unary_union([parity_area(p.rings[g][1]) for g in t["invalidGeometryIds"]])),
        "questionedAreaInHomeSOIKm2":area_km2(region.intersection(home_refs[p.code])),
        "sourceLGDSubdistrictCode":source_code,"sourceLGDIdentities":source_identities,
        "sourceBoundaryAttributes":meta.get(source_code,[]),
        "sourceReferenceAreaKm2":area_km2(source_shape) if source_shape is not None else None,
        "sourceReferenceOverlapKm2":area_km2(region.intersection(source_shape)) if source_shape is not None else None,
        "localNamedSubdistrictCodeMatches":sorted({code(v["subdistrict_code"]) for v in local if admin_key(v["subdistrict_name"])==admin_key(r["name"])}),
        "localOfficialSubdistrictOverlaps":overlaps,
        "retainedStoredSubdistricts":[p.rows[j] for j in other],
        "oldAreaWithoutRetainedSubdistrictPolygonKm2":area_km2(region.difference(retained)),
        "oldAreaWithoutLocalReferenceSubdistrictKm2":area_km2(region.difference(unary_union(list(candidates.values())))),
        "affectedRecords":records,"authorizedRemoval":False,"authorizedReplacement":False}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","prior-candidate-dir","special-review-dir","soi-states","lgd-boundaries","lgd-parquet","lgd-metadata","output"):
        a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();require(not a.output.exists(),"Choose fresh output path")
    from review_bihar_foreign_boundaries import feature_list
    from review_india_cross_state_districts import reference_for
    mp=a.release_dir/"manifest.json";pm=a.prior_candidate_dir/"manifest.json";pq=a.prior_candidate_dir/"publication-review.json"
    sp=a.special_review_dir/"india-residual-special-review.json"
    require(tuple(map(sha256,(mp,pm,pq,sp,a.soi_states)))==(MANIFEST,PRIOR,PRIOR_QA,SPECIAL,SOI),"Wrong pinned evidence")
    base={e["id"]:e for e in read(mp)["packs"]};pre={e["id"]:e for e in read(pm)["packs"]}
    states={key(base[k]["name"]):k for k in DISTRICTS}
    states["chattisgarh"]="CG"
    lgd=roster(a.lgd_parquet,a.lgd_metadata,states)
    refs,meta=load_boundaries(a.lgd_boundaries,states,lgd)
    print(f"Selected LGD roster: {sum(map(len,lgd.values()))} villages; {len(refs)} subdistrict references",flush=True)
    features=feature_list(a.soi_states);home_refs={k:reference_for(features,base[k]["name"]) for k in DISTRICTS}
    targets={(o["packId"],o["record"]["id"]):o for o in read(sp)["owners"]}
    results=[]
    with tempfile.TemporaryDirectory(prefix="final-hierarchy-review-") as tmp,ExitStack() as stack:
        for k in ("CG","GJ","RJ"):
            p=Pack(stack,Path(tmp),a.prior_candidate_dir if pre[k]!=base[k] else a.release_dir,pre[k])
            for j,i in HOLD:
                if j!=k:continue
                print(f"Reviewing {k}: {p.rows[i]['name']}",flush=True)
                v=owner_review(p,i,targets[k,i],refs,meta,lgd,home_refs);results.append(v)
                print(json.dumps({"packId":k,"placeId":i,"sourceLGDIdentities":v["sourceLGDIdentities"],
                    "affectedRecords":len(v["affectedRecords"]),"localOfficialSubdistrictOverlaps":len(v["localOfficialSubdistrictOverlaps"])},ensure_ascii=False),flush=True)
    require(len(results)==5,"Unexpected review scope")
    write(a.output,{"sourceManifestSha256":MANIFEST,"candidateManifestSha256":PRIOR,"candidateQASha256":PRIOR_QA,
        "specialReviewSha256":SPECIAL,"soiSha256":SOI,"lgdBoundarySha256":BOUNDARY_SHA,"lgdParquetSha256":PARQUET_SHA,
        "lgdMetadataSha256":METADATA_SHA,"lgdSnapshotGeneratedAt":GENERATED_AT,"references":REF_SOURCES,
        "selectedRosterCounts":{k:len(v) for k,v in lgd.items()},"selectedBoundaryCount":len(refs),
        "owners":results,"reviewOnly":True,"databaseModified":False,"authorizedRemovalCount":0,
        "note":"LGD mirror snapshot and geometry references are evidence, not deletion authority. Exact names and current coordinates need independent confirmation; similar names are suggestions only."})
    print(f"Read-only five-owner review: {a.output}",flush=True)


if __name__=="__main__":main()

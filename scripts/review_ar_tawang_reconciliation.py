#!/usr/bin/env python3
"""Read-only Tawang v7 reference comparison. No geometry or label edits."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

from apply_india_name_corrections import require, read_db, integrity
from stage_uttarakhand_final_names import rows
from state_tools import sha256, gzip_matches
from test_locality_lookup import parse_ring

ARCHIVE = "6322c5e367ca50f98e1ddb980e59a0c166e0159fba607ae992863654a561e413"
MANIFEST = "3864554fe3279b6511475b2d317271e1e1627e538d1791d1e561b4b8edf7507f"
INVENTORY = "c51dafaa6047097371227a198c041cb67a4205f4af6339170b064310005b041e"
QA = "0cd32f93167c6edbc9c27d354a80dc036b7dd86a013aa8dfa2e8fc1e83312661"
BHARAT = "https://mapservice.gov.in/gismapservice/rest/services/BharatMapService/Admin_Boundary_Village/MapServer/2"
MIRROR = "https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts"
LGD = "https://lgdirectory.gov.in/downloadDirectory.do"
OGD = "https://data.gov.in/catalog/local-government-directory-lgd"
OSM = "https://overpass-api.de/api/interpreter"
CIRCLES = {2370:"mukto",2371:"jang",2372:"thingbu",2373:"lhou",2374:"kitpi",2375:"tawang",
           2376:"bongkhar",2377:"lumla",2378:"dudunghar",2379:"zemithang"}
# Only previous reviewed Census variants, not automatic fuzzy matches.
ALIASES = {1677:"Chellengdung",1687:"Surbu/Tseretse",1986:"Yuser",1987:"Marmay"}
# These are candidates needing exact original tags, not confirmed foreign names.
NAME_REVIEW = {56,59,*range(2105,2119),2164,2165}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def norm(s):
    return re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKC",str(s)).casefold())


def circle(s):
    a = norm(s)
    for suffix in ("circle","adc","eac","co","subdistrict","tehsil"):
        if a.endswith(suffix): a=a[:-len(suffix)]
    return {"lungla":"lumla","dudunagar":"dudunghar","dudhnagar":"dudunghar",
            "bongkha":"bongkhar","tawanghq":"tawang","tawangheadquarters":"tawang"}.get(a,a)


# Match explicit attribute names, not arbitrary property values or spatial proximity.
STATE = ("State Name (In English)","stateNameEnglish","stateName","state","stname","st_nm","stnameeng","stnameengl","stname_english","st_name","s_name","stname_en")
DISTRICT = ("District Name (In English)","districtNameEnglish","districtName","district","dtname","distname","dt_nm","district_name_eng","dtnameeng","dt_name","d_name","dist_name","districtnameeng")
SUB = ("Sub-District Name (In English)","subdistrictNameEnglish","subdistrictName","subdistrict","subdistname","subdtname","sdtname","sdt_nm",
       "tehsilName","tehsil","talukName","taluk","sub_district_name","subdisname","sub_district","sdname","sd_nm","sdtnameeng","sub_dist","sub_dist_name","subdist","subd_name","subdistrictnameeng","sdt_name","sdtname_en")
VILLAGE = ("Village Name (In English)","villageNameEnglish","villageName","village","village_name_eng","villagenameenglish")
VCODE = ("villageCode","lgdVillageCode","village_lgd_code")
SCODE = ("subdistrictCode","subdistrict_lgd_code","lgdSubdistrictCode","subdistrict_code")
CENSUS2011 = ("census_2011_code","Census 2011 Code","Census 2011 Village Code","Census Village Code 2011")


def attr(props,keys):
    by={norm(k):v for k,v in props.items()}
    return next((str(by[norm(k)]).strip() for k in keys if by.get(norm(k)) not in (None,"")),None)


def is_tawang(props):
    d=attr(props,DISTRICT); s=attr(props,STATE)
    return bool(d and norm(d) in ("tawang","tawangdistrict") and
                (not s or norm(s)=="arunachalpradesh"))


def fetch(url,params,path):
    command=["curl","--get","--fail","--silent","--show-error","--location","--retry","1",
             "--connect-timeout","15","--max-time","90","-A","LocalTell-ReadOnly-Reference-Review/1.0"]
    for k,v in params.items(): command+=["--data-urlencode",f"{k}={v}"]
    result=subprocess.run(command+[url,"-o",str(path)],capture_output=True,text=True)
    if result.returncode: raise ValueError(result.stderr.strip() or "Reference request failed")
    return read(path)


def reference_features(path):
    # Both ArcGIS GeoJSON and the known mirror's feature-per-line format.
    # Do not read a nationwide JSONL archive into memory.
    with path.open(encoding="utf-8-sig") as f:
        first=f.readline()
        if not first: raise ValueError("Empty boundary file")
        try: obj=json.loads(first)
        except json.JSONDecodeError: obj=None
        if isinstance(obj,dict) and obj.get("type")=="Feature":
            yield obj
            for line in f:
                if line.strip(): yield json.loads(line)
        else:
            obj=json.loads(first+f.read())
            require(obj.get("type")=="FeatureCollection" and not obj.get("exceededTransferLimit"),"Not a complete GeoJSON feature collection")
            yield from obj["features"]


def load_boundaries(path):
    from shapely.geometry import shape
    from shapely.ops import unary_union
    groups=defaultdict(list); retained=[]; schemas=Counter(); unknown=[]
    for f in reference_features(path):
        p=f.get("properties") or {}
        schemas[",".join(sorted(p))]+=1
        if not is_tawang(p): continue
        key=circle(attr(p,SUB) or "")
        if key not in CIRCLES.values():
            unknown.append(p); continue
        retained.append(f)
        g=shape(f["geometry"])
        require(g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty,
                f"Invalid source reference for {key}")
        require(90<g.bounds[0]<g.bounds[2]<94 and 26<g.bounds[1]<g.bounds[3]<29,
                f"Reference coordinate system or extent not WGS84 Tawang: {key}")
        groups[key].append(g)
    refs={k:unary_union(v) for k,v in groups.items()}
    return refs,retained,{"attributeSchemas":dict(schemas),"unrecognizedTawangFeatures":unknown,
                          "matchedCircles":sorted(refs),"missingCircles":sorted(set(CIRCLES.values())-set(refs))}


def load_lgd(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        prefix=f.read(4096); f.seek(0)
        dialect=csv.Sniffer().sniff(prefix,delimiters=",;\t")
        reader=csv.DictReader(f,dialect=dialect)
        require(reader.fieldnames and all(any(norm(h)==norm(k) for h in reader.fieldnames for k in names)
                for names in (STATE,DISTRICT,SUB,VILLAGE,VCODE)),
                f"LGD CSV missing required fields: {reader.fieldnames}")
        result=[]
        for p in reader:
            if not is_tawang(p) or norm(attr(p,STATE))!="arunachalpradesh": continue
            v=attr(p,VILLAGE); s=attr(p,SUB); c=attr(p,VCODE)
            require(v and s and c,"Incomplete Tawang LGD row")
            result.append({"villageName":v,"villageCode":c,"subdistrict":s,"subdistrictCode":attr(p,SCODE),
                           "circleKey":circle(s),"census2011Code":attr(p,CENSUS2011),"source":p})
    require(len(result)>=100,"Incomplete Tawang LGD roster (expected district-wide export)")
    return result


def stored_polygons(conn,records):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    owned=defaultdict(list)
    for pid,raw in conn.execute("SELECT place_id,geometry FROM place_geometry"):
        if pid not in CIRCLES and not (records[pid]["name"] in ("Tawang district","Arunachal Pradesh")
                                       and records[pid]["place_type"]=="administrative_boundary"): continue
        g=Polygon([(x,y) for y,x in parse_ring(raw)])
        require(g.is_valid and not g.is_empty,f"Unexpected invalid retained polygon {pid}")
        owned[pid].append(g)
    by={pid:unary_union(v) for pid,v in owned.items()}
    require(set(CIRCLES)<=by.keys(),"Stored circle coverage missing")
    districts=[i for i in by if records[i]["name"]=="Tawang district" and records[i]["admin_level"]=="5"]
    states=[i for i in by if records[i]["name"]=="Arunachal Pradesh" and records[i]["admin_level"]=="4"]
    require(len(districts)==len(states)==1,"Stored district/state scope differs")
    return {k:by[i] for i,k in CIRCLES.items()},by[districts[0]],by[states[0]]


def compare(inv,stored,district,state,refs,lgd):
    from shapely.geometry import Point
    from shapely.ops import unary_union, transform
    from pyproj import Transformer
    project=Transformer.from_crs("EPSG:4326","EPSG:6933",always_xy=True).transform
    def area(g): return round(transform(project,g).area/1e6,8)
    def dist(g,p): return round(transform(project,g).distance(transform(project,p)),4)
    byname=defaultdict(list); bycode=defaultdict(list)
    historical={x["record"]["id"]:x for x in inv["historicalDisagreements"]}
    for row in lgd:
        byname[norm(row["villageName"])].append(row)
        code=row.get("census2011Code")
        if code and re.fullmatch(r"[0-9]{6}",code):
            bycode[code].append(row)
    result=[]
    for x in inv["tawangSettlementInventory"]:
        r=x["record"]; i=r["id"]; p=Point(r["longitude"],r["latitude"])
        key=circle(r["sub_district"])
        matches=byname[norm(r["name"])]
        if not matches and i in ALIASES: matches=byname[norm(ALIASES[i])]
        hit=[k for k,g in refs.items() if g.covers(p)]
        lgd_keys=sorted({v["circleKey"] for v in matches})
        history=historical.get(i)
        code_matches=bycode[history["censusVillageCode"]] if history else []
        code_keys=sorted({v["circleKey"] for v in code_matches})
        result.append({"record":r,"storedCircleKey":key,"referenceCircleKeys":hit,
                       "lgdExactOrReviewedAlias":matches,"lgdCircleKeys":lgd_keys,
                       "historicalCensusVillageCode":history["censusVillageCode"] if history else None,
                       "lgdExactCensus2011CodeMatches":code_matches,"lgdCensusCodeCircleKeys":code_keys,
                       "storedVsLGDCensusCodeDisagreement":len(code_matches)==1 and code_keys!=[key],
                       "referenceVsLGDCensusCodeDisagreement":len(code_matches)==1 and len(hit)==1 and hit!=code_keys,
                       "storedVsReferenceDisagreement":len(hit)==1 and hit[0]!=key,
                       "storedVsLGDDisagreement":len(matches)==1 and lgd_keys!=[key],
                       "referenceVsLGDDisagreement":len(matches)==1 and len(hit)==1 and hit!=lgd_keys,
                       "referenceCircleDistanceMetres":{k:dist(g,p) for k,g in refs.items() if k in {key,*lgd_keys,*code_keys,*hit}}})
    comparison=[]
    for k,g in refs.items():
        old=stored[k]
        comparison.append({"circle":k,"referenceAreaKm2":area(g),"storedAreaKm2":area(old),
                           "referenceOutsideStoredCircleKm2":area(g.difference(old)),
                           "storedOutsideReferenceKm2":area(old.difference(g)),
                           "referenceOutsideStoredDistrictKm2":area(g.difference(district)),
                           "referenceOutsideStoredStateKm2":area(g.difference(state))})
    cross=[]
    for k,g in refs.items():
        for k2,h in refs.items():
            if k<k2: 
                overlap=area(g.intersection(h))
                if overlap>0: cross.append({"circles":[k,k2],"intersectionKm2":overlap})
    return result,comparison,cross


def osm_review(inv,out):
    candidates={x["record"]["id"]:x["record"] for x in inv["tawangSettlementInventory"] if x["record"]["id"] in NAME_REVIEW}
    require(set(candidates)==NAME_REVIEW,"Name review scope changed")
    statements=[]
    for p in candidates.values():
        statements.append(f'node(around:30,{p["latitude"]},{p["longitude"]})["place"];')
    query="[out:json][timeout:45];("+"".join(statements)+");out body;"
    raw=out/"tawang-osm-source-nodes.json"
    obj=fetch(OSM,{"data":query},raw)
    require(not obj.get("remark") and isinstance(obj.get("elements"),list),"Incomplete OSM response")
    results=[]
    for i,p in sorted(candidates.items()):
        exact=[x for x in obj["elements"] if x.get("type")=="node" and x.get("lat")==p["latitude"] and x.get("lon")==p["longitude"]]
        results.append({"record":p,"exactCoordinateNodes":exact})
    return {"source":OSM,"sha256":sha256(raw),"osmBaseTimestamp":obj.get("osm3s",{}).get("timestamp_osm_base"),"records":results}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate-dir",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,required=True)
    p.add_argument("--boundary-reference",type=Path,help="Local LGD/BharatMaps GeoJSON or GeoJSONL mirror")
    p.add_argument("--lgd-villages",type=Path,help="Official current Arunachal Pradesh LGD village roster CSV")
    p.add_argument("--lgd-source",default=LGD,help="Provenance URL of supplied LGD roster or mirror")
    p.add_argument("--lgd-source-metadata",type=Path,help="Optional metadata of the supplied roster snapshot")
    p.add_argument("--skip-osm",action="store_true")
    a=p.parse_args()
    require(not a.output_dir.exists(),"Choose fresh output dir")
    root=a.candidate_dir; db=root/"AR.db"; inv_path=root/"tawang-circle-reference-review.json"; qa=root/"geometry-correction-report.json"
    require(sha256(root/"manifest.json")==MANIFEST and sha256(root/"AR.db.gz")==ARCHIVE and gzip_matches(db,root/"AR.db.gz")
            and sha256(inv_path)==INVENTORY and sha256(qa)==QA,"Wrong pinned v7 candidate or reports")
    inv=read(inv_path); report=read(qa)
    require(report["candidateSha256"]==ARCHIVE and report["geographicValidatorPassed"] and report["geometryRows"]==374
            and report["records"]==2779 and report["historicalCircleReferenceDisagreements"]==7,"Prior QA differs")
    with closing(read_db(db)) as conn:
        integrity(conn); records=rows(conn)
        require(len(records)==2779 and {i for i,r in records.items() if r["district"]=="Tawang district"
                and r["place_type"]!="administrative_boundary"}=={x["record"]["id"] for x in inv["tawangSettlementInventory"]}
                and all(records[x["record"]["id"]]==x["record"] for x in inv["tawangSettlementInventory"])
                and all(records[x["id"]]==x for x in inv["genuineCircleRecords"]),"Stored scope differs")
        stored,district,state=stored_polygons(conn,records)
    a.output_dir.mkdir(parents=True)
    out=a.output_dir; errors={}
    refs={}; boundary={"source":BHARAT,"matchedCircles":[],"missingCircles":sorted(CIRCLES.values())}
    try:
        if a.boundary_reference:
            source=a.boundary_reference; boundary["source"]=MIRROR
        else:
            source=out/"bharatmaps-tawang-query.geojson"
            l,b,r,t=district.bounds
            fetch(BHARAT+"/query",{"where":"1=1","geometry":f"{l},{b},{r},{t}","geometryType":"esriGeometryEnvelope",
                  "inSR":"4326","outSR":"4326","spatialRel":"esriSpatialRelIntersects","outFields":"*",
                  "returnGeometry":"true","f":"geojson"},source)
        boundary["inputSha256"]=sha256(source)
        refs,features,meta=load_boundaries(source)
        boundary.update(meta)
        if features:
            extract=out/"tawang-circle-boundaries.geojson"
            write(extract,{"type":"FeatureCollection","features":features})
            boundary["extractSha256"]=sha256(extract)
    except Exception as exc:
        errors["boundary"]=str(exc)
    print("Reference circles:",sorted(refs),flush=True)
    lgd=[]; roster={"source":a.lgd_source,"officialSource":LGD,"ogdCatalog":OGD,"provided":bool(a.lgd_villages)}
    try:
        if a.lgd_villages:
            roster["inputSha256"]=sha256(a.lgd_villages)
            if a.lgd_source_metadata:
                meta=read(a.lgd_source_metadata)
                roster.update(metadataSha256=sha256(a.lgd_source_metadata),
                              snapshotGeneratedAt=meta.get("generated_at"),
                              snapshotSourceURL=meta.get("source_url"),
                              upstreamSourceCsvSha256=meta.get("source_csv_sha256"))
            lgd=load_lgd(a.lgd_villages)
            write(out/"tawang-lgd-villages.json",lgd)
            roster.update(records=len(lgd),circleCounts=dict(Counter(v["circleKey"] for v in lgd)),
                          extractSha256=sha256(out/"tawang-lgd-villages.json"))
    except Exception as exc:
        errors["lgd"]=str(exc)
    if not a.skip_osm:
        try: write(out/"tawang-name-source-review.json",osm_review(inv,out))
        except Exception as exc: errors["osm"]=str(exc)
    comparisons,area,cross=compare(inv,stored,district,state,refs,lgd)
    summary={"settlementCount":len(comparisons),"referenceCircleCount":len(refs),"lgdVillageCount":len(lgd),
             "exactOrAliasLGDMatches":sum(bool(x["lgdExactOrReviewedAlias"]) for x in comparisons),
             "referenceUnambiguousMatches":sum(len(x["referenceCircleKeys"])==1 for x in comparisons),
             "storedVsReferenceDisagreements":sum(x["storedVsReferenceDisagreement"] for x in comparisons),
             "storedVsLGDDisagreements":sum(x["storedVsLGDDisagreement"] for x in comparisons),
             "referenceVsLGDDisagreements":sum(x["referenceVsLGDDisagreement"] for x in comparisons),
             "historicalCensusCodeUniqueLGDMatches":sum(len(x["lgdExactCensus2011CodeMatches"])==1 for x in comparisons),
             "storedVsLGDCensusCodeDisagreements":sum(x["storedVsLGDCensusCodeDisagreement"] for x in comparisons),
             "referenceVsLGDCensusCodeDisagreements":sum(x["referenceVsLGDCensusCodeDisagreement"] for x in comparisons)}
    value={"packId":"AR","candidateVersion":7,"candidateSha256":ARCHIVE,"candidateManifestSha256":MANIFEST,
           "priorInventorySha256":INVENTORY,"priorQASha256":QA,"checkedUtc":datetime.now(timezone.utc).isoformat(),
           "reviewOnly":True,"databaseModified":False,"releasePublished":False,"summary":summary,
           "sources":{"boundary":boundary,"lgd":roster},"sourceErrors":errors,"circleAreaComparisons":area,
           "referenceCircleOverlaps":cross,"historicalDisagreements":inv["historicalDisagreements"],
           "settlementComparisons":comparisons,
           "note":"Exact/previously reviewed alias name and historical Census-code matches are evidence, not automatic assignments. No boundary or label changes authorized."}
    write(out/"tawang-reconciliation-review.json",value)
    print(json.dumps({"summary":summary,"sourceErrors":errors,"boundary":boundary,"lgd":roster},indent=2,ensure_ascii=False),flush=True)


if __name__=="__main__": main()

#!/usr/bin/env python3
"""Read-only AR candidate review using NGA GNS and/or Overture Places."""
import argparse
import csv
import gzip
import io
import json
import math
from pathlib import Path
import shutil
import sqlite3
import tempfile
import zipfile
from collections import Counter

from audit_india_names import classify, sha256
from test_locality_lookup import contains, parse_ring, distance_meters

GNS_URL = "https://geonames.nga.mil/geonames/GNSData/"
OVERTURE_URL = "https://docs.overturemaps.org/guides/places/"
RADIUS = 2000
APPROX_LIMIT = 150


def progress(pct, message):
    print(f"[{pct:5.1f}%] {message}", flush=True)


def latin(name):
    return isinstance(name, str) and bool(name.strip()) and any(c.isalpha() for c in name) and not classify(name)


def valid_location(lat, lon):
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180


def bbox(rows):
    # Margin exceeds the 2 km review radius at Arunachal latitudes.
    return (min(r["longitude"] for r in rows)-0.05, min(r["latitude"] for r in rows)-0.05,
            max(r["longitude"] for r in rows)+0.05, max(r["latitude"] for r in rows)+0.05)


def in_bbox(lat, lon, box):
    return box[0] <= lon <= box[2] and box[1] <= lat <= box[3]


def load_gns(path, box):
    candidates = {}
    recognized = 0
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir() or not info.filename.lower().endswith((".txt", ".tsv", ".csv")):
                continue
            with z.open(info) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, delimiter="\t")
                if not reader.fieldnames:
                    continue
                keys = {k.strip().upper(): k for k in reader.fieldnames}
                def column(*options):
                    return next((keys[k] for k in options if k in keys), None)
                lat_k, lon_k = column("LAT","LATITUDE"), column("LONG","LON","LONGITUDE")
                fc, nm = column("FC","FEATURE_CLASS","FEATURE_CLASSIFICATION"), column("FULL_NAME_RO","FULL_NAME","NAME","FULL_NAME_ND_RO")
                fid = column("UFI","FEATURE_ID","GEONAME_ID")
                if not all((lat_k, lon_k, fc, nm, fid)):
                    continue
                recognized += 1
                def value(r,*options):
                    return (r.get(column(*options)) or "").strip()
                for r in reader:
                    if value(r,"FC","FEATURE_CLASS","FEATURE_CLASSIFICATION") not in ("P","Populated Place"):
                        continue
                    try:
                        lat, lon = float(r[lat_k]), float(r[lon_k])
                    except (TypeError, ValueError):
                        continue
                    if not valid_location(lat,lon) or not in_bbox(lat,lon,box):
                        continue
                    name = (r[nm] or "").strip()
                    if not latin(name):
                        continue
                    country = value(r,"CC1","COUNTRY_CODE","COUNTRY","COUNTRY_CODE_1")
                    language = value(r,"LC","LANGUAGE_CODE","LANGUAGE")
                    # Country file is only a lead; reject explicit non-Indian or Chinese aliases.
                    if country and country.upper() not in ("IN","IND","INDIA"):
                        continue
                    if language.lower().split("-")[0] in ("zh","zho","chi","cmn","yue"):
                        continue
                    feature = (r[fid] or "").strip()
                    if not feature:
                        continue
                    c = dict(source="NGA-GNS", sourceId=feature, name=name, latitude=lat, longitude=lon,
                             country=country, language=language,
                             featureCode=value(r,"DSG","FEATURE_DESIGNATION_CODE","FEATURE_DESIGNATION"),
                             nameType=value(r,"NT","NAME_TYPE","NAME_TYPE_CODE"),
                             admin1=value(r,"ADM1","ADMIN1","ADMIN1_CODE"), admin2=value(r,"ADM2","ADMIN2","ADMIN2_CODE"),
                             sourceNameId=value(r,"UNI","NAME_ID"), reference=GNS_URL, candidateKind="settlement_lead")
                    candidates[(feature,name,lat,lon)] = c
    if not recognized:
        raise ValueError("Unrecognized NGA country file headers; inspect official schema before proceeding")
    return list(candidates.values()), recognized


def load_overture(path, box):
    contents = json.loads(path.read_text(encoding="utf-8"))
    if contents.get("type") != "FeatureCollection" or not isinstance(contents.get("features"),list):
        raise ValueError("Expected Overture GeoJSON FeatureCollection")
    candidates = []
    for f in contents["features"]:
        geom, p = f.get("geometry") or {}, f.get("properties") or {}
        if geom.get("type") != "Point":
            continue
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            continue
        lon, lat = coords[:2]
        if not valid_location(lat,lon) or not in_bbox(lat,lon,box):
            continue
        names = p.get("names") or {}
        if isinstance(names,str):
            names = json.loads(names)
        name = names.get("primary")
        if not latin(name):
            continue
        addresses = p.get("addresses") or []
        if isinstance(addresses,str):
            addresses = json.loads(addresses)
        if not isinstance(addresses,list):
            raise ValueError("Unexpected Overture addresses schema")
        # Keep administrative context only: no email, phone or personal contact details.
        admin = [{k:a.get(k) for k in ("locality","region","country","postcode")} for a in addresses if isinstance(a,dict)]
        countries = {str(a.get("country")).upper() for a in admin if a.get("country")}
        if countries and countries - {"IN","IND","INDIA"}:
            continue
        taxonomy = p.get("taxonomy") or p.get("categories") or {}
        if isinstance(taxonomy,str):
            taxonomy = json.loads(taxonomy)
        category = p.get("basic_category") or taxonomy.get("primary")
        source_id = p.get("id") or f.get("id")
        if not source_id:
            continue
        sources = p.get("sources") or []
        if isinstance(sources,str):
            sources = json.loads(sources)
        observations = [{k:s.get(k) for k in ("dataset","record_id","license","version","update_time")} for s in sources if isinstance(s,dict)]
        candidates.append(dict(source="Overture-Places",sourceId=source_id,name=name,latitude=lat,longitude=lon,
                               category=category,addresses=admin,sourceRecords=observations,
                               confidence=p.get("confidence"),reference=OVERTURE_URL,
                               candidateKind="poi_context_only"))
    return candidates


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger",type=Path,required=True)
    ap.add_argument("--baseline",type=Path,required=True,help="Original pinned AR v3 .db.gz")
    ap.add_argument("--gns-zip",type=Path)
    ap.add_argument("--overture",type=Path,help="Overture Places GeoJSON")
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    if not (args.gns_zip or args.overture):
        ap.error("Provide at least one data source")
    if args.output.exists():
        ap.error("Choose a new report path")
    ledger=json.loads(args.ledger.read_text(encoding="utf-8"))
    rows=ledger["records"]
    assert ledger["packId"]=="AR" and ledger["sourceVersion"]==3 and ledger["reviewOnly"] is True
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate ledger identities")
    if sha256(args.baseline)!=ledger["sourceSha256"]:
        raise ValueError("Original v3 archive checksum mismatch")
    progress(0,"Verified original AR baseline")
    with tempfile.TemporaryDirectory(prefix="ar-open-review-") as temp:
        p=Path(temp)/"AR.db"
        with gzip.open(args.baseline,"rb") as inp,p.open("wb") as out:
            shutil.copyfileobj(inp,out)
        with sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True) as conn:
            extents=[parse_ring(r[0]) for r in conn.execute("""SELECT g.geometry FROM place_geometry g
              JOIN place p ON p.id=g.place_id WHERE p.place_type='administrative_boundary'
              AND p.admin_level='4' AND p.state_code='IN-AR'""")]
            original={r[0]:r[1:] for r in conn.execute("SELECT id,name,latitude,longitude FROM place")}
            for row in rows:
                if original.get(row["id"])!=(row["name"],row["latitude"],row["longitude"]):
                    raise ValueError(f"Original ledger name/coordinate mismatch: {row['id']}")
    if not extents:
        raise ValueError("No AR state extent")
    box=bbox(rows)
    all_sources={}
    metadata={}
    if args.gns_zip:
        progress(10,"Reading NGA country file")
        values,members=load_gns(args.gns_zip,box)
        all_sources["NGA-GNS"]=values
        metadata["NGA-GNS"]={"sha256":sha256(args.gns_zip),"recognizedMembers":members,"withinBoundingBox":len(values),"reference":GNS_URL}
    if args.overture:
        progress(25,"Reading Overture Places")
        values=load_overture(args.overture,box)
        all_sources["Overture-Places"]=values
        metadata["Overture-Places"]={"sha256":sha256(args.overture),"withinBoundingBox":len(values),"reference":OVERTURE_URL}
    for key,values in all_sources.items():
        all_sources[key]=[c for c in values if any(contains(r,c["latitude"],c["longitude"]) for r in extents)]
        metadata[key]["withinStoredStateExtent"]=len(all_sources[key])
    progress(40,f"Comparing {len(rows)} outstanding identities")
    results=[]
    counts={k:Counter() for k in all_sources}
    for i,row in enumerate(rows,1):
        result={"recordId":row["id"],"originalName":row["name"],"latitude":row["latitude"],
                "longitude":row["longitude"],"district":row["district"],"subdistrict":row["sub_district"],
                "reviewCategory":row["reviewCategory"],"sources":{},"status":"REVIEW_ONLY"}
        for key,values in all_sources.items():
            found=[]
            for c in values:
                d=distance_meters(row["latitude"],row["longitude"],c["latitude"],c["longitude"])
                if d<=RADIUS:
                    found.append({**c,"distanceMetres":round(d,2),"within150m":d<=APPROX_LIMIT})
            found.sort(key=lambda c:(c["distanceMetres"],c["sourceId"],c["name"]))
            near=[c for c in found if c["within150m"]]
            further=[c for c in found if not c["within150m"]]
            result["sources"][key]={"within150m":near,"additionalNearestWithin2km":further[:5],
                                    "totalWithin2km":len(found)}
            for threshold in (25,50,150,500,1000,2000):
                if any(c["distanceMetres"]<=threshold for c in found):
                    counts[key][str(threshold)]+=1
        results.append(result)
        if i%20==0 or i==len(rows):
            progress(40+55*i/len(rows),f"Checked {i}/{len(rows)}")
    summary={k:{str(t):counts[k][str(t)] for t in (25,50,150,500,1000,2000)} for k in counts}
    report={"packId":"AR","reviewOnly":True,"automaticApprovals":0,"sourceSha256":ledger["sourceSha256"],
            "inputLedgerSha256":sha256(args.ledger),"recordsChecked":len(rows),"boundingBox":box,
            "sourceMetadata":metadata,"recordsWithACandidateWithinMetres":summary,
            "warnings":["Distances are leads, not exact identity proof. Overture Places are POI context only.",
                        "Same-state containment is checked; district/circle and Indian settlement identity need separate evidence.",
                        "GNS spelling/country conventions are not authoritative Indian names; cross-check official Indian sources.",
                        "No database, ledger or release changed."],"records":results}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    progress(100,"Candidate report complete. No data modified.")
    print(json.dumps(summary,indent=2))

if __name__=="__main__":
    main()

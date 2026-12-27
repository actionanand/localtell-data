#!/usr/bin/env python3
"""Read-only Ladakh geographic review of the six flagged points against SOI Ladakh."""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import tempfile
from contextlib import closing

from shapely.geometry import Point, shape
from shapely.ops import transform
from pyproj import Transformer
from review_bihar_foreign_boundaries import feature_list, repaired
from apply_india_name_corrections import require, read_db
from audit_india_names import COLUMNS
from state_tools import sha256
from test_locality_lookup import parse_ring, contains
from check_india_name_lookup import lookup

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","mapping","soi-states","output"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists(),"Choose a fresh review output")
    m=json.loads(a.mapping.read_text())
    require(m["packId"]=="LA" and m["sourceVersion"]==3,"Wrong mapping")
    manifest=a.release_dir/"manifest.json"
    require(sha256(manifest)==m["sourceManifestSha256"],"Manifest checksum mismatch")
    entry=next(x for x in json.loads(manifest.read_text())["packs"] if x["id"]=="LA")
    arc=a.release_dir/"LA.db.gz"
    require(entry["version"]==3 and entry["sha256"]==m["sourceSha256"]==sha256(arc),"Archive checksum mismatch")
    features=feature_list(a.soi_states)
    refs={}
    for state in ("Ladakh",):
        matches=[f for f in features if any(isinstance(v,str) and v.strip().casefold()==state.casefold()
                                           for v in f.get("properties",{}).values())]
        require(len(matches)==1,f"Expected one SOI feature for {state}")
        g=repaired(shape(matches[0]["geometry"]))
        require(not g.is_empty,f"Empty geometry for {state}")
        refs[state]=g
    require(refs["Ladakh"].covers(Point(77.5771,34.1526)) and not refs["Ladakh"].covers(Point(77.1734,31.1048)),"Reference controls failed")
    project=Transformer.from_crs("EPSG:4326","EPSG:32643",always_xy=True).transform
    projected={k:transform(project,g) for k,g in refs.items()}
    results=[]
    with tempfile.TemporaryDirectory(prefix="la-boundary-review-") as tmp:
        db=Path(tmp)/"LA.db"
        with gzip.open(arc,"rb") as src,db.open("wb") as dst: shutil.copyfileobj(src,dst)
        with closing(read_db(db)) as conn:
            require(conn.execute("SELECT count(*) FROM place").fetchone()[0]==m["expectedRecords"],"Unexpected row count")
            la_rings=conn.execute("""SELECT g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id
                WHERE p.place_type='administrative_boundary' AND p.admin_level='4'""").fetchall()
            require(la_rings,"No stored state rings")
            for item in m["changes"]+m["pendingGeographicReview"]:
                row=item["original"]
                data=conn.execute("SELECT "+",".join(COLUMNS)+" FROM place WHERE id=?",(row["id"],)).fetchone()
                require(data is not None and dict(zip(COLUMNS,data))==row,"Reviewed row identity mismatch")
                lat,lon=row["latitude"],row["longitude"]
                point=Point(lon,lat); pp=Point(*project(lon,lat))
                admin_sql="""SELECT p.id,p.name,p.admin_level,g.geometry FROM place_geometry_rtree r
                    JOIN place_geometry g ON r.id=g.id JOIN place p ON p.id=g.place_id
                    WHERE p.place_type='administrative_boundary' AND r.min_lat<=? AND r.max_lat>=?
                    AND r.min_lng<=? AND r.max_lng>=?"""
                hits={(i,n,k) for i,n,k,ring in conn.execute(admin_sql,(lat,lat,lon,lon)) if contains(parse_ring(ring),lat,lon)}
                results.append({"id":row["id"],"name":row["name"],"latitude":lat,"longitude":lon,
                    "storedDistrict":row["district"],"storedSubDistrict":row["sub_district"],
                    "containingAdministrativePolygons":[{"id":i,"name":n,"level":k} for i,n,k in sorted(hits)],
                    "baselineLookup":lookup(db,lat,lon).strip(),"insideStoredLA":any(contains(parse_ring(r[0]),lat,lon) for r in la_rings),
                    "insideSOI":{k:g.covers(point) for k,g in refs.items()},
                    "distanceToSOIBoundaryMetres":{k:round(g.boundary.distance(pp),2) for k,g in projected.items()}})
    report={"packId":"LA","reviewOnly":True,"sourceSha256":m["sourceSha256"],"reference":"https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states","referenceSha256":sha256(a.soi_states),"records":results,"note":"Reference and stored polygon comparison only; not a determination of sovereignty, actual administration, or exact locality identity."}
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()

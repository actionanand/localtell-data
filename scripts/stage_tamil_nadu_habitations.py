#!/usr/bin/env python3
"""Stage two locally confirmed habitation points and rebind the complete Tamil pilot.
Never publish or modify a source archive.
"""
import argparse
import csv
from collections import Counter
from contextlib import closing
import math
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

import stage_tamil_pilot as pilot
from validate_runtime_catalog import validate_localized_names_manifest

# User-confirmed representative reference pins, not surveyed settlement polygons.
ADDITIONS = (
    (22693, "Swamyvilai", "சுவாமிவிளை", "Kalkulam", 8.1823899, 77.3551527, 18054),
    (22694, "Nainaputhoor", "நைனாபுதூர்", "Agastheeswaram", 8.1033789, 77.4444009, 21037),
)
# Exact, locally confirmed Tamil spelling override of the earlier OSM label.
OSARAVILAI_ID = 21037
OSARAVILAI_OLD = "ஓசறவிளை"
OSARAVILAI_NEW = "ஒசரவிளை"
TYPES = ("neighbourhood", "suburb", "locality", "hamlet", "village", "town", "city")
TYPE_SQL = ",".join("'%s'" % t for t in TYPES)
FIELDS = pilot.FIELDS
require = pilot.require
TN_SHA = "fe7fd4bd09765cfe9e829bd4293dde3d20b605770e65a80cfb4628fdeb0e81dc"


def distance(a, b):
    p, q = math.radians(a[0]), math.radians(b[0])
    d = math.sin((q-p)/2)**2 + math.cos(p)*math.cos(q)*math.sin(math.radians(b[1]-a[1])/2)**2
    return 2*6371000*math.asin(math.sqrt(min(1, d)))


def offset(point, north, east):
    return (point[0]+math.degrees(north/6371000),
            point[1]+math.degrees(east/(6371000*math.cos(math.radians(point[0])))))


def parse(raw):
    return [tuple(map(float, x.split(","))) for x in raw.split(";")]


def contains(points, point):
    # Same ray-cast as Android's PointInPolygon.
    y, x = point
    return sum((a[0]>y) != (b[0]>y) and x <
               (b[1]-a[1])*(y-a[0])/(b[0]-a[0])+a[1]
               for a,b in zip(points, points[1:])) % 2 == 1


def containing(conn, point):
    y,x = point
    for i, gid, kind, level, name, raw in conn.execute("""
        SELECT p.id,g.id,p.place_type,p.admin_level,p.name,g.geometry
        FROM place_geometry_rtree r JOIN place_geometry g ON g.id=r.id
        JOIN place p ON p.id=g.place_id
        WHERE min_lat<=? AND max_lat>=? AND min_lng<=? AND max_lng>=?
        """, (y,y,x,x)):
        points = parse(raw)
        if contains(points, point):
            area = ((max(t[0] for t in points)-min(t[0] for t in points)) *
                    (max(t[1] for t in points)-min(t[1] for t in points)))
            yield i,gid,kind,level,name,area


def lookup(conn, point):
    """Mirror current Android state gate, polygon ranking and top-16 nearest fallback."""
    polygons = list(containing(conn, point))
    if not any(t[2:4] == ("administrative_boundary","4") for t in polygons):
        return None,None
    settlements = [t for t in polygons if t[2] in TYPES]
    if settlements:
        return min(settlements,key=lambda t:(TYPES.index(t[2]),t[5],t[1],t[0]))[0],"polygon"
    y,x = point
    rows = conn.execute(f"""
        SELECT id,latitude,longitude FROM place
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND lower(place_type) IN ({TYPE_SQL})
        ORDER BY ((latitude-?)*(latitude-?))+((longitude-?)*(longitude-?)),id LIMIT 16
        """,(y,y,x,x))
    best = min(rows, key=lambda r:(distance(point,(r[1],r[2])),r[0]), default=None)
    return (best[0],"nearest-place") if best else (None,None)


def snapshots(conn):
    return {t: conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in
            ("place","place_geometry","place_geometry_rtree","place_geometry_rtree_rowid",
             "place_geometry_rtree_node","place_geometry_rtree_parent","pack_meta")}


def schema(conn):
    return conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY name").fetchall()


def inventory(conn):
    return [tuple(r) for r in conn.execute("SELECT place_id,field,name,source_kind FROM localized_place_name ORDER BY place_id,field")]


def stage_base(old, new):
    orig = snapshots(old)
    require(len(orig["place"]) == 22653 and len(orig["place_geometry"]) == 1023,
            "Unexpected reviewed source counts")
    require(max(r[0] for r in orig["place"]) == 22692, "Unexpected source ID range")
    existing = {r[0]:r for r in orig["place"]}
    with new:
        for i,name,ta,taluk,y,x,nearest in ADDITIONS:
            require(i not in existing and not old.execute("SELECT 1 FROM place WHERE name=? COLLATE NOCASE OR (latitude=? AND longitude=?)",
                        (name,y,x)).fetchone(), "Habitation already exists")
            polygons = list(containing(old,(y,x)))
            admins = {(r[3],r[4]) for r in polygons if r[2]=="administrative_boundary"}
            require({("4","Tamil Nadu"),("5","Kanniyakumari"),("6",taluk)} <= admins,
                    "Source point outside reviewed hierarchy")
            require(lookup(old,(y,x)) == (nearest,"nearest-place"),"Source lookup differs")
            new.execute("INSERT INTO place VALUES (?,?,?,NULL,?,?,?,?,?,?)",
                        (i,name,"hamlet",taluk,"Kanniyakumari","Tamil Nadu","IN-TN",y,x))
        new.execute("UPDATE pack_meta SET value='8' WHERE key='pack_version' AND value='7'")
    final = snapshots(new)
    require(schema(old)==schema(new),"Schema changed")
    require(final["place"][:len(orig["place"])]==orig["place"] and
            len(final["place"])==len(orig["place"])+2,"Existing place changed")
    require(all(final[t]==orig[t] for t in orig if t not in ("place","pack_meta")),
            "Existing geometry or RTree changed")
    require(dict(final["pack_meta"]) == (dict(orig["pack_meta"]) | {"pack_version":"8"}),"Wrong base metadata")
    require(new.execute("PRAGMA integrity_check").fetchone()[0]=="ok", "Base integrity failed")


def spatial_checks(old, new):
    results=[]
    for i,name,ta,taluk,y,x,nearest in ADDITIONS:
        point=(y,x)
        require(lookup(new,point)==(i,"nearest-place"),"New point does not resolve")
        neighbors=sorted(
            [(distance(point,(r[2],r[3])),r) for r in old.execute(f"""
                SELECT id,name,latitude,longitude FROM place
                WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND lower(place_type) IN ({TYPE_SQL})
                """)],key=lambda t:(t[0],t[1][0]))[:12]
        require(neighbors[0][1][0]==nearest,"Unexpected nearest control")
        controls=[]
        for d,(nid,nname,ny,nx) in neighbors:
            before=lookup(old,(ny,nx)); after=lookup(new,(ny,nx))
            require(before==after, "Existing representative lookup changed")
            controls.append(dict(placeId=nid,name=nname,distanceMetres=round(d),winner=after[0]))
        require(controls[0]["winner"]==nearest, "Nearest prior village no longer resolves to itself")
        # Neighborhood grids are samples, not a claimed boundary.
        near=[offset(point,n,e) for n in (-100,0,100) for e in (-100,0,100)]
        require(all(lookup(new,p)==(i,"nearest-place") for p in near),"100 m neighborhood test failed")
        old_point=neighbors[0][1][2:]
        old_near=[offset(old_point,n,e) for n in (-100,0,100) for e in (-100,0,100)]
        require(all(lookup(old,p)==lookup(new,p)==(nearest,"nearest-place") for p in old_near),
                "Nearby prior village control changed")
        counts=Counter()
        for n in range(-1000,1001,100):
            for e in range(-1000,1001,100):
                p=offset(point,n,e)
                before,after=lookup(old,p),lookup(new,p)
                if before==after:
                    counts["unchanged"]+=1
                else:
                    require(after[0]==i and before[1]==after[1]=="nearest-place",
                            "Unexpected lookup/ranking change")
                    counts["newHabitationNearest"]+=1
        results.append(dict(placeId=i,name=name,tamil=ta,latitude=y,longitude=x,taluk=taluk,
                            existingNeighborControls=controls,nearNewPointChecks=len(near),
                            nearExistingVillageChecks=len(old_near),gridCounts=dict(counts),
                            representativePointSource="user_confirmed_reference_pin"))
    return results


def correct_osaravilai(conn, rows):
    """Change one exact name field, leaving all base fields and other names intact."""
    row = rows[OSARAVILAI_ID]
    require((row["name"],row["place_type"],row["admin_level"],row["sub_district"],row["district"],
             row["state"],row["state_code"],row["latitude"],row["longitude"]) ==
            ("Osaravilai","village",None,"Agastheeswaram","Kanniyakumari",
             "Tamil Nadu","IN-TN",8.0999349,77.4510371), "Osaravilai base identity differs")
    require(pilot.tamil_name(OSARAVILAI_NEW)==OSARAVILAI_NEW,"Invalid corrected Tamil spelling")
    cursor=conn.execute("""UPDATE localized_place_name
        SET name=?,source_kind='reviewed_transliteration'
        WHERE place_id=? AND field='name' AND name=? AND source_kind='verified_name'""",
        (OSARAVILAI_NEW,OSARAVILAI_ID,OSARAVILAI_OLD))
    require(cursor.rowcount==1,"Prior Osaravilai Tamil label differs")
    return (OSARAVILAI_ID,"name",OSARAVILAI_NEW,"reviewed_transliteration")


def stage(base_dir, prior, output):
    base, bases=pilot.verified_manifest(base_dir)
    require(bases["TN"]["version"]==7 and bases["TN"]["sha256"]==TN_SHA,"TN source identity mismatch")
    require(not output.exists(),"Choose a fresh output directory")
    # Revalidate the entire previous Tamil inventory (not just its compressed hashes),
    # so this works with the same logically verified candidate made on different hosts.
    pilot.verify(base_dir,pilot.EVIDENCE,pilot.ADMIN_EVIDENCE,prior)
    names=pilot.read_json(prior/"IN.json")
    original_report=pilot.read_json(prior/"review.json")
    require(original_report["candidateManifestSha256"]==pilot.sha256(prior/"IN.json") and
            original_report["baseManifestSha256"]==pilot.MANIFEST_SHA and
            not original_report["published"],"Prior review identity differs")
    old_names=next(p for p in names["packs"] if p["packId"]=="TN")
    py_names=next(p for p in names["packs"] if p["packId"]=="PY")
    require(original_report["packs"]["TN"]["entry"]==old_names and
            original_report["packs"]["PY"]["entry"]==py_names,"Prior QA entries differ")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        work=Path(directory)
        dest=work/"candidate";dest.mkdir()
        old_db=work/"old.db";new_db=work/"TN.db"
        old_entry=bases["TN"].copy()
        pilot.verify_archive(base_dir/"TN.db.gz",old_entry["sha256"],old_entry["compressedBytes"],
                             old_entry["uncompressedBytes"],old_db)
        shutil.copyfile(old_db,new_db)
        with closing(sqlite3.connect(old_db.resolve().as_uri()+"?mode=ro",uri=True)) as old, closing(sqlite3.connect(new_db)) as new:
            stage_base(old,new)
            spatial=spatial_checks(old,new)
            rows={r[0]:dict(zip(("id","name","place_type","admin_level","sub_district","district","state","state_code","latitude","longitude"),r))
                  for r in new.execute("SELECT * FROM place")}
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(new_db),
                        "--expected-pack-id","TN","--expected-state-code","IN-TN"],check=True)
        target=dest/"TN.db.gz"
        pilot.gzip_file(new_db,target)
        new_entry=old_entry | dict(version=8,sha256=pilot.sha256(target),compressedBytes=target.stat().st_size,
                                  uncompressedBytes=new_db.stat().st_size)
        roundtrip=work/"tn-roundtrip.db"
        pilot.verify_archive(target,new_entry["sha256"],new_entry["compressedBytes"],new_entry["uncompressedBytes"],roundtrip)
        require(pilot.sha256(roundtrip)==pilot.sha256(new_db),"Base gzip roundtrip differs")
        base["packs"]=[new_entry if p["id"]=="TN" else p for p in base["packs"]]
        pilot.write_json(dest/"manifest.json",base)
        old_side=work/"names-old.db";new_side=work/"names.db"
        pilot.verify_archive(prior/Path(old_names["downloadUrl"]).name,old_names["sha256"],old_names["compressedBytes"],
                             old_names["uncompressedBytes"],old_side)
        shutil.copyfile(old_side,new_side)
        filename="TN-ta-base-v8-names-v1.db.gz"
        entry=old_names | dict(basePackVersion=8,basePackSha256=new_entry["sha256"],
                                downloadUrl=old_names["downloadUrl"].rsplit("/",1)[0]+"/"+filename)
        with closing(sqlite3.connect(old_side.resolve().as_uri()+"?mode=ro",uri=True)) as old, closing(sqlite3.connect(new_side)) as new:
            before=inventory(old); additions=[]
            require(len(before)==90323,"Unexpected prior Tamil inventory count")
            require(dict(old.execute("SELECT key,value FROM pack_meta"))==pilot.meta_for(old_names),"Prior Tamil metadata differs")
            with new:
                for i,name,ta,taluk,y,x,nearest in ADDITIONS:
                    require(pilot.tamil_name(ta)==ta,"Invalid local spelling")
                    require(not old.execute("SELECT 1 FROM localized_place_name WHERE field='name' AND name=?",(ta,)).fetchone(),
                            "Tamil label already exists")
                    # Existing independently reviewed administrative translations.
                    for field in ("sub_district","district","state"):
                        require(rows[i][field]==rows[nearest][field],"Parent identity differs")
                    parents=old.execute("SELECT field,name,source_kind FROM localized_place_name WHERE place_id=? AND field!='name'",(nearest,)).fetchall()
                    require(len(parents)==3 and all(k=="verified_name" for _,_,k in parents),"Parent translations not verified")
                    # Locally supplied spelling is not represented as an official Tamil source.
                    additions.append((i,"name",ta,"reviewed_transliteration"))
                    additions.extend((i,f,n,k) for f,n,k in parents)
                new.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",additions)
                corrected=correct_osaravilai(new,rows)
                new.executemany("UPDATE pack_meta SET value=? WHERE key=?",[(v,k) for k,v in pilot.meta_for(entry).items()])
            expected=sorted([corrected if r[:2]==corrected[:2] else r for r in before]+additions)
            require(inventory(new)==expected,"Unexpected old Tamil field change")
        pilot.validate_sidecar(new_side,entry,expected,rows)
        required={(i,f) for i,r in rows.items() for f in FIELDS if isinstance(r[f],str) and r[f].strip()}
        require({(i,f) for i,f,_,_ in expected}==required,"Tamil field coverage differs")
        target=dest/filename
        pilot.gzip_file(new_side,target)
        entry.update(sha256=pilot.sha256(target),compressedBytes=target.stat().st_size,uncompressedBytes=new_side.stat().st_size)
        roundtrip=work/"names-roundtrip.db"
        pilot.verify_archive(target,entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],roundtrip)
        pilot.validate_sidecar(roundtrip,entry,expected,rows)
        names["packs"]=[entry if p["packId"]=="TN" else p for p in names["packs"]]
        require(validate_localized_names_manifest(names,"IN",base)==2,"Invalid names/base manifest binding")
        pilot.write_json(dest/"IN.json",names)
        for file in (Path(py_names["downloadUrl"]).name,"PY-transliteration-review.tsv","TN-transliteration-review.tsv"):
            shutil.copyfile(prior/file,dest/file)
        for code in ("TN","PY"):
            filename2=code+"-transliteration-review.tsv"
            require(pilot.sha256(dest/filename2)==original_report["packs"][code]["transliterationReviewSha256"],"Prior review TSV changed")
        with (dest/"TN-transliteration-review.tsv").open("a",encoding="utf-8",newline="") as f:
            writer=csv.writer(f,delimiter="\t",lineterminator="\n")
            for i,name,ta,taluk,*_ in ADDITIONS:
                writer.writerow(("TN",i,"name",name,ta,"Kanniyakumari",taluk,"reviewed_transliteration","user_confirmed_local_spelling"))
            writer.writerow(("TN",OSARAVILAI_ID,"name","Osaravilai",OSARAVILAI_NEW,"Kanniyakumari",
                             "Agastheeswaram","reviewed_transliteration","user_confirmed_local_spelling"))
        # Keep the QA contract useful for subsequent review without changing documentation.
        r=original_report["packs"]["TN"]
        r.update(baseRecords=len(rows),sidecarRows=len(expected),settlements=r["settlements"]+2,
                 settlementsWithTamilName=r["settlementsWithTamilName"]+2,
                 sourceKindCounts=dict(Counter(k for _,_,_,k in expected)),
                 primaryNameKindCounts=dict(Counter(k for _,f,_,k in expected if f=="name")),
                 transliterationReviewSha256=pilot.sha256(dest/"TN-transliteration-review.tsv"),entry=entry)
        for f in FIELDS:
            r["fieldCoverage"][f]=dict(translated=sum(1 for _,field,_,_ in expected if field==f),
                                      populatedBase=sum(1 for _,field in required if field==f),missing=0)
        r["sources"]["user_confirmed_local_spelling"]=3
        r["sources"]["osm_node"]-=1
        r["sources"]["official_state"]+=2;r["sources"]["official_district"]+=2;r["sources"]["official_taluk"]+=2
        original_report.update(
            previousBaseManifestSha256=pilot.MANIFEST_SHA,baseManifestSha256=pilot.sha256(dest/"manifest.json"),
            previousNamesManifestSha256=pilot.sha256(prior/"IN.json"),candidateManifestSha256=pilot.sha256(dest/"IN.json"),
            previousBaseEntry=old_entry,newBaseEntry=new_entry,addedRecords=2,removedRecords=0,
            existingRecordsUnchanged=22653,allGeometryRTreeAndSchemaUnchanged=True,spatialChecks=spatial,
            correctedExistingTamilNames=[dict(placeId=OSARAVILAI_ID,field="name",old=OSARAVILAI_OLD,
                                              new=OSARAVILAI_NEW,source="user_confirmed_local_spelling")],
            reviewOnly=True,published=False)
        pilot.write_json(dest/"review.json",original_report)
        dest.rename(output)
    print("PASS: TN v8 staged; 22655 places, 1023 unchanged geometries, 90331 Tamil fields")
    print("PASS: both new names and nearby existing villages resolved, other old records preserved")
    print("PASS: Osaravilai Tamil spelling corrected to",OSARAVILAI_NEW)
    print("Review directory:",output)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir",required=True,type=Path)
    p.add_argument("--prior-candidate-dir",required=True,type=Path)
    p.add_argument("--output-dir",required=True,type=Path)
    a=p.parse_args()
    stage(a.base_dir,a.prior_candidate_dir,a.output_dir)


if __name__=="__main__":
    main()

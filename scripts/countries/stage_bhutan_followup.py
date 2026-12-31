#!/usr/bin/env python3
"""Apply source-specific Bhutan locality corrections to an exact v1 review candidate.

This never modifies v1, production configuration, district boundaries, or a release.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from audit_bangladesh_boundaries import ROOT, polygons
from build_geographic_pack import bbox
from country_tools import load_country
from stage_bangladesh_candidate import canonical_sha
from stage_bhutan_review import require
from smoke_country import lookup

EVIDENCE_SHA = "90597248428422ea2a5704e63036c9213879002b2492f52d21d1d4b7d22875d6"


def snapshot(db):
    """Return complete logical content and independently verify RTree."""
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            and not db.execute("PRAGMA foreign_key_check").fetchall(), "SQLite integrity failure")
    meta = db.execute("SELECT * FROM pack_meta ORDER BY key").fetchall()
    places = db.execute("SELECT * FROM place ORDER BY id").fetchall()
    geometry = db.execute("SELECT * FROM place_geometry ORDER BY id").fetchall()
    index = db.execute("SELECT * FROM place_geometry_rtree ORDER BY id").fetchall()
    require(len(index) == len(geometry), "RTree count mismatch")
    for (gid, _, encoded), (rid, lo_lat, hi_lat, lo_lon, hi_lon) in zip(geometry,index):
        a,b,c,d = bbox([tuple(map(float,p.split(","))) for p in encoded.split(";")])
        require(rid == gid and lo_lat <= a <= b <= hi_lat and lo_lon <= c <= d <= hi_lon,
                "RTree bound mismatch")
    require(all(row[-2] is not None and row[-1] is not None for row in places), "missing place coordinate")
    return meta,places,geometry,index


def summary(state):
    meta, places, geometry, _ = state
    normalized = [[*r[:-2], format(r[-2],".7f"), format(r[-1],".7f")] for r in places]
    return {"settlements":len(places)-1,"geometryRows":len(geometry),
            "logicalSha256":canonical_sha([meta,normalized,geometry])}


def expected_row(rows, decision):
    original = decision["source"]
    matches = [r for r in rows if r[0] == decision["placeId"]]
    require(len(matches)==1,"missing reviewed source row")
    row=matches[0]
    require(row[1]==original["displayName"] and row[2]==original["placeType"]
            and row[7]==decision["pack"] and
            all(abs(a-b)<=1e-7 for a,b in zip(row[-2:],original["point"])),
            "reviewed source row changed")
    return row


def apply_actions(db, state, code, evidence):
    from shapely.geometry import Point
    meta, places, geometry, index = state
    expected={r[0]:r for r in places}
    for item in evidence["renames"]:
        if item["pack"] != code:
            continue
        old=expected_row(places,item)
        expected[old[0]]=(old[0],item["displayName"],*old[2:])
        db.execute("UPDATE place SET name=? WHERE id=?", (item["displayName"],old[0]))
    for item in evidence["withheld"]:
        if item["pack"] != code:
            continue
        old=expected_row(places,item)
        require(not any(g[1]==old[0] for g in geometry), "cannot withhold a geometry-bearing row")
        db.execute("DELETE FROM place WHERE id=?", (old[0],))
        del expected[old[0]]
    item=evidence["sengphu"]
    if code==item["pack"]:
        lat,lon=item["reference"]["point"]
        admins=[r for r in places if r[2]=="administrative_boundary" and r[3]=="4" and r[7]==code]
        require(len(admins)==1,"missing district for Sengphu")
        adm=admins[0]
        extent=polygons([[tuple(map(float,p.split(","))) for p in g[2].split(";")]
                         for g in geometry if g[1]==adm[0]],code)
        require(extent.contains(Point(lon,lat)),"Sengphu reference point outside district")
        require(not any("sengphu" in r[1].casefold() for r in places),"duplicate Sengphu row")
        new=(max(expected)+1,item["displayName"],"village",None,None,None,adm[6],code,lat,lon)
        db.execute("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",new)
        expected[new[0]]=new
    if list(sorted(expected.values()))==places:
        return state
    db.execute("INSERT INTO pack_meta VALUES (?,?)",("review_followup_evidence_sha256",EVIDENCE_SHA))
    after=snapshot(db)
    require(after[1]==list(sorted(expected.values())) and after[2:]==(geometry,index),
            "unexpected row/geometry/RTree modification")
    require(after[0]==sorted(meta+[("review_followup_evidence_sha256",EVIDENCE_SHA)]),
            "unexpected metadata modification")
    db.commit()
    return after


def build(candidate,out,evidence,review):
    require(canonical_sha(evidence)==EVIDENCE_SHA,"follow-up evidence drift")
    require(review["status"]=="review-only; publication blocked" and
            review["sourceSha256"]==evidence["sourceSha256"] and
            review["inputsSha256"]==evidence["inputsSha256"] and
            review["indiaManifestSha256"]==evidence["indiaManifestSha256"],
            "unexpected baseline review")
    received=json.loads((candidate/"review-report.json").read_text(encoding="utf-8"))
    require(received["databases"]==review["databases"] and received["status"]==review["status"],
            "baseline review report differs from reviewed contents")
    require({p.stem for p in candidate.glob("*.db")}==set(review["databases"]),"unexpected baseline DB set")
    dbs={}
    for code,expected in sorted(review["databases"].items()):
        src=candidate/f"{code}.db"
        with closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            state=snapshot(db)
        require(summary(state)==expected and dict(state[0]).get("review_only")=="true",
                f"baseline DB mismatch: {code}")
        target=out/src.name
        shutil.copy2(src,target)
        with closing(sqlite3.connect(target)) as db:
            after=apply_actions(db,state,code,evidence)
        with closing(sqlite3.connect(target.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            require(snapshot(db)==after,"saved candidate differs")
        dbs[code]=summary(after)
        print(f"PASS {code}: {dbs[code]['settlements']} settlements; unchanged source geometry/RTree",flush=True)
    expected_changed={"BT-11","BT-32","BT-44","BT-TY"}
    require({c for c,d in dbs.items() if d!=review["databases"][c]}==expected_changed,
            "unexpected changed district set")
    require(sum(d["settlements"] for d in dbs.values())==1193,"unexpected settlement count")
    # Re-run all previously reviewed district and exclusion witnesses, plus the
    # restored government village point. District footprints are byte-for-byte unchanged.
    tests=list(review["lookups"])
    seng=evidence["sengphu"]
    lat,lon=seng["reference"]["point"]
    tests.append({"label":"Sengphu standardized village point","lat":lat,"lon":lon,
                  "expectedPackId":seng["pack"],"expectedName":seng["displayName"]})
    for test in tests:
        actual=[]
        for code in sorted(dbs):
            result=lookup(out/f"{code}.db",test)
            method=result.get("resolution_method")
            require(method in {"outside_pack","polygon","nearest_place_fallback"},"lookup returned unknown method")
            if method!="outside_pack":
                require(result.get("state_code")==code,"lookup pack mismatch")
                if test.get("expectedName"):
                    require(result.get("name")==test["expectedName"] and method=="nearest_place_fallback",
                            "Sengphu point did not resolve through nearest place")
                actual.append(code)
        require(actual==([test["expectedPackId"]] if test["expectedPackId"] else []),
                f"district coverage changed: {test['label']}")
        print(f"PASS lookup {test['label']}: {actual or 'outside all Bhutan packs'}",flush=True)
    return {"status":"review-only; publication blocked","baselineInputsSha256":review["inputsSha256"],
            "sourceSha256":review["sourceSha256"],"indiaManifestSha256":review["indiaManifestSha256"],
            "followupEvidenceSha256":EVIDENCE_SHA,"districtCount":20,"settlements":1193,
            "renamed":2,"withheld":2,"restoredPointOnly":1,
            "changedPacks":sorted(expected_changed),"unchangedPacks":sorted(set(dbs)-expected_changed),
            "zeroStoredIndiaOverlap":True,"zeroStoredDistrictOverlap":True,
            "unassignedNationalAreaKm2Approx":review["unassignedNationalAreaKm2Approx"],
            "districtGeometryUnchanged":True,"lookups":tests,"databases":dbs}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--inspection-root",type=Path,default=Path.home()/"localtell-osm-work/countries/bhutan/inspection")
    args=p.parse_args()
    root=args.inspection_root.resolve()
    candidate,out=args.candidate.resolve(),args.output.resolve()
    require(candidate.is_relative_to(root) and out.is_relative_to(root)
            and candidate!=root and out!=root and not out.exists() and not out.is_relative_to(candidate),
            "use distinct review-only inspection directories")
    config=load_country(ROOT/"config/countries/bhutan.json",allow_draft=True)
    require(config["status"]=="draft" and not config["packs"] and not config["requiredPackIds"], "Bhutan must remain disabled")
    evidence=json.loads((ROOT/"documentation/reviews/bhutan-followup-evidence.json").read_text(encoding="utf-8"))
    baseline=json.loads((ROOT/"documentation/reviews/bhutan-review-report.json").read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        target=Path(temp)/"candidate"; target.mkdir()
        report=build(candidate,target,evidence,baseline)
        (target/"review-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        target.rename(out)
    print(f"PASS: 20 follow-up review databases; no production changes: {out}")


if __name__=="__main__":
    main()

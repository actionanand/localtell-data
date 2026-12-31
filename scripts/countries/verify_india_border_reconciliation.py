#!/usr/bin/env python3
"""Independent before/after verification of review-only border archives."""
import argparse
from collections import Counter
from contextlib import ExitStack, closing
import json
from pathlib import Path
import sqlite3
import tempfile

from shapely.geometry import Point
from shapely.ops import unary_union

import reconcile_india_border_points as stage

ROOT = Path(__file__).resolve().parents[2]

def verify(args):
    expected = json.loads((ROOT/"documentation/reviews/india-border-reconciliation-report.json").read_text())
    observed = json.loads((args.candidate/"reconciliation-report.json").read_text())
    assert expected == observed and observed["reviewOnly"] and observed["publicationBlocked"]
    assert stage.sha256(args.prior/"review-report.json") == stage.PRIOR_SHA
    assert stage.sha256(args.base/"manifest.json") == stage.MANIFEST_SHA
    assert stage.sha256(args.catalog) == stage.NAMES_SHA
    registry_path = args.candidate/"india-reviewed-points.json"
    assert stage.sha256(registry_path) == observed["pointRegistrySha256"]
    assert registry_path.read_bytes() == (ROOT/"config/india-reviewed-points.json").read_bytes()
    points = json.loads(registry_path.read_text())["points"]
    assert Counter(p["mode"] for p in points) == {"name":10,"region":9,"withhold":10}
    assert {(p["sourcePack"],p["sourceId"]) for p in points} == {
        (p["pack"],p["placeId"]) for p in observed["decisions"] if p["decision"]!="representative"}
    ref=stage.reference(args.reference)
    prior=json.loads((args.prior/"review-report.json").read_text())
    base={e["id"]:e for e in json.loads((args.base/"manifest.json").read_text())["packs"]}
    names={(e["packId"],e["language"]):e for e in json.loads(args.catalog.read_text())["packs"]}
    pe={k:v["archive"] for k,v in prior["candidates"].items()}
    pn={(n["packId"],n["language"]):n for n in prior["sidecars"]}
    final_names={(n["packId"],n["language"]):n for n in observed["sidecars"]}
    assert len(observed["candidates"])==8 and len(final_names)==16
    changes={"PB":{3004},"GJ":{962,3774,3875,3979},"HP":{14570},"HR":{2685}}
    names_changes={"PB":{3004},"GJ":{962,3774},"HR":{2685}}
    with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
        root=Path(td)
        def load(path,e):
            dest=root/f"{len(list(root.iterdir()))}.db"
            stage.unpack(path,e,dest)
            db=stack.enter_context(closing(sqlite3.connect(dest)))
            stage.db_integrity(db)
            return db
        tables={}; side_before={}; side_after={}
        for k,e in observed["candidates"].items():
            olde=pe.get(k,base[k])
            old=load(args.prior/olde["file"] if k in pe else args.base/f"{k}.db.gz",olde)
            new=load(args.candidate/e["file"],e)
            stage.metadata(new,e)
            old_rows={r[0]:r for r in stage.table(old,"place")}
            new_rows={r[0]:r for r in stage.table(new,"place")}
            assert {i for i in set(old_rows)|set(new_rows) if old_rows.get(i)!=new_rows.get(i)}==changes.get(k,set())
            assert len(new_rows)==e["placeRows"]
            assert dict(new.execute("SELECT * FROM pack_meta"))["territorial_boundary_review_only"]=="true"
            tables[k]=(old,new)
            removed={r[0] for r in stage.table(old,"place_geometry") if k=="GJ" and r[1] in (962,3774)}
            for table in ("place_geometry","place_geometry_rtree"):
                assert stage.table(new,table)==[r for r in stage.table(old,table) if r[0] not in removed]
            if k=="HR":
                rings=old.execute("""SELECT g.id,g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id
                        WHERE p.place_type='administrative_boundary' AND p.admin_level='4' ORDER BY g.id""").fetchall()
                assert stage.table(new,"locality_lookup_gate")==rings
            else:
                assert stage.table(old,"locality_lookup_gate")==stage.table(new,"locality_lookup_gate")
            for lang in ("ta","sa"):
                n=pn.get((k,lang),names[k,lang])
                b=load(args.prior/n["file"] if k in pe else args.names/n["downloadUrl"].rsplit("/",1)[1],n)
                fin=final_names[k,lang]
                a=load(args.candidate/fin["file"],fin)
                assert fin["basePackVersion"]==e["version"] and fin["basePackSha256"]==e["sha256"]
                assert dict(a.execute("SELECT * FROM pack_meta"))==stage.meta_for(fin)
                rows=lambda db:{(r[0],r[1]):r[2:] for r in stage.table(db,"localized_place_name")}
                br,ar=rows(b),rows(a)
                assert set(ar)==stage.fields(new)
                assert len(ar)==fin["localizedRows"]
                assert {i for i,f in set(br)|set(ar) if br.get((i,f))!=ar.get((i,f))}==names_changes.get(k,set())
                side_before[k,lang]=br;side_after[k,lang]=ar
            print(f"PASS {k}: independent row, geometry, gate, archive and Tamil/Sanskrit comparison",flush=True)
        for key,c in observed["representativeCorrections"].items():
            k,i=key.split(":");i=int(i);old,new=tables[k]
            oldr,newr=stage.row(old,i),stage.row(new,i)
            assert oldr[:8]==newr[:8] and list(oldr[8:])==c["previous"] and list(newr[8:])==c["revised"]
            point=Point(newr[9],newr[8])
            assert ref[k].contains(point)
            for sql in ("SELECT geometry FROM place_geometry WHERE place_id="+str(i),"SELECT geometry FROM locality_lookup_gate"):
                assert unary_union([stage.parity_polygon(r[0]) for r in new.execute(sql)]).contains(point)
        pb=tables["PB"][0];hr=tables["HR"][1]
        assert stage.row(pb,3004)[8:]==stage.row(hr,2685)[8:]
        assert stage.row(hr,2685)[4:8]==("Guhla","Kaithal","Haryana","IN-HR")
        for lang in ("ta","sa"):
            assert side_before["PB",lang][3004,"name"]==side_after["HR",lang][2685,"name"]
            for field,value in (("sub_district","Guhla"),("district","Kaithal"),("state","Haryana")):
                ids={r[0] for r in tables["HR"][0].execute(f"SELECT id FROM place WHERE {field}=?",(value,))}
                assert {side_before["HR",lang][i,field][0] for i in ids}=={side_after["HR",lang][2685,field][0]}
        dh=load(args.base/"DH.db.gz",base["DH"])
        g=tables["GJ"][0]
        for a,b in ((962,18),(3774,41)):
            assert stage.row(g,a)[1:5]==stage.row(dh,b)[1:5] and stage.row(g,a)[8:]==stage.row(dh,b)[8:]
            assert g.execute("SELECT geometry FROM place_geometry WHERE place_id=? ORDER BY geometry",(a,)).fetchall()==dh.execute("SELECT geometry FROM place_geometry WHERE place_id=? ORDER BY geometry",(b,)).fetchall()
        for p in points:
            row=stage.row(dh if p["pack"]=="DH" else tables[p["pack"]][1],p["id"])
            assert (row[1],row[6],row[8],row[9])==(p["name"],p["stateName"],p["latitude"],p["longitude"])
            assert row[7]=="IN-"+p["pack"]
    print("PASS: 32 dispositions; 24 archives; exact field coverage; no activation")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ("base","catalog","names","prior","reference","candidate"):
        parser.add_argument("--"+flag,type=Path,required=True)
    verify(parser.parse_args())

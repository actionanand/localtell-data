#!/usr/bin/env python3
"""Review-only reconciliation of the 32 pinned border follow-up representatives.

No territory geometry is expanded to accommodate a named point. A separate,
bounded, source-backed point policy is shared with the app. The old published
manifest/catalogs are immutable inputs. Every candidate stays review-only.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from shapely.geometry import Point
from shapely.ops import unary_union

from stage_india_priority_boundary import (
    MANIFEST_SHA, NAMES_SHA, SOURCE_SHA, archive_entry, db_integrity, gate,
    json_write, metadata, table,
)
from stage_india_border_followup import reference, TARGETS
from stage_india_local_border_corrections import parity_polygon
from stage_tamil_pilot import gzip_file, meta_for, require, sha256, verify_archive
from stage_wb_enclave_correction import parts

PRIOR_SHA="2aa65b342c220c4891324a1c75842163ce14bf7196f22b1a0daf493b9366f9cc"
DECISIONS_SHA="6cd3416e2f9b8be57678f933bbfd759ecb2ae7eb8625e11c579ca47d004d0403"
CHANGED={"PB","GJ","HP","HR"}
FIELDS=("name","sub_district","district","state")


def unpack(arc,entry,dst):
    verify_archive(arc,entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],dst)


def row(db,id):
    r=db.execute("SELECT * FROM place WHERE id=?",(id,)).fetchone()
    require(r is not None,f"Missing place {id}")
    return r


def fields(db):
    return {(r[0],f) for r in db.execute("SELECT id,name,sub_district,district,state FROM place")
            for f,v in zip(FIELDS,r[1:]) if v and v.strip()}


def remove(db,id):
    ids=db.execute("SELECT id FROM place_geometry WHERE place_id=?",(id,)).fetchall()
    db.executemany("DELETE FROM place_geometry_rtree WHERE id=?",ids)
    db.execute("DELETE FROM place_geometry WHERE place_id=?",(id,))
    db.execute("DELETE FROM place WHERE id=?",(id,))


def representative(db,id,ref):
    old=Point(row(db,id)[9],row(db,id)[8])
    prior=unary_union([parity_polygon(r[0]) for r in db.execute(
        "SELECT geometry FROM place_geometry WHERE place_id=?",(id,))])
    old_gate=unary_union([parity_polygon(r[0]) for r in db.execute("SELECT geometry FROM locality_lookup_gate")])
    inside=prior.intersection(ref).intersection(old_gate)
    pieces=parts(inside)
    require(bool(pieces),"No valid administrative representative")
    p=max(pieces,key=lambda x:x.area).representative_point()
    require(prior.contains(p) and ref.contains(p) and old_gate.contains(p),"Representative outside accepted polygon")
    db.execute("UPDATE place SET latitude=?,longitude=? WHERE id=?",(p.y,p.x,id))
    return {"previous":[old.y,old.x],"revised":[p.y,p.x]}


def exact_label(db,base,value,field):
    # Source exact hierarchy value from accepted existing HR localized fields.
    ids=[r[0] for r in base.execute(f"SELECT id FROM place WHERE {field}=?",(value,))]
    values=set()
    for i in ids:
        result=db.execute("SELECT name,source_kind FROM localized_place_name WHERE place_id=? AND field=?",(i,field)).fetchone()
        if result: values.add(result)
    require(len({v[0] for v in values})==1,f"Ambiguous translated hierarchy: {field} {value}")
    # Prefer verified attestation when identical text has multiple provenance types.
    return sorted(values,key=lambda v:(v[1]!="verified_name",v[1]))[0]


def build(args):
    require(not args.output.exists(),"Choose a fresh output directory")
    require(sha256(args.base/"manifest.json")==MANIFEST_SHA and sha256(args.catalog)==NAMES_SHA,"Live inputs changed")
    require(sha256(args.prior/"review-report.json")==PRIOR_SHA and sha256(args.decisions)==DECISIONS_SHA,"Review inputs changed")
    prior=json.loads((args.prior/"review-report.json").read_text())
    decisions=json.loads(args.decisions.read_text())
    ref=reference(args.reference)
    base={e["id"]:e for e in json.loads((args.base/"manifest.json").read_text())["packs"]}
    live_names={(e["packId"],e["language"]):e for e in json.loads(args.catalog.read_text())["packs"]}
    pe={k:v["archive"] for k,v in prior["candidates"].items()}
    pn={(n["packId"],n["language"]):n for n in prior["sidecars"]}
    expected={(k,x["placeId"]):(x["name"],x["latitude"],x["longitude"])
              for k,v in prior["candidates"].items() for x in v["newlyOutsideExistingRepresentatives"]}
    require(len(expected)==32 and len(decisions["points"])==32,"Wrong review inventory")
    require({(x["pack"],x["placeId"]):(x["name"],x["latitude"],x["longitude"]) for x in decisions["points"]}==expected,"Decision provenance differs")
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); release=root/"release"; release.mkdir()
        dbs={}; old={}; side={}; originals={}
        from contextlib import ExitStack
        with ExitStack() as stack:
            def connect(p): return stack.enter_context(closing(sqlite3.connect(p)))
            for k in (*TARGETS,"HR","DH"):
                e=pe.get(k,base[k])
                p=root/f"{k}.db"
                unpack((args.prior/e["file"]) if k in pe else args.base/f"{k}.db.gz",e,p)
                dbs[k]=connect(p);metadata(dbs[k],e)
                old[k]={"place":table(dbs[k],"place"),"geometry":table(dbs[k],"place_geometry"),"rtree":table(dbs[k],"place_geometry_rtree")}
                for lang in ("ta","sa"):
                    n=pn.get((k,lang),live_names[k,lang])
                    sp=root/f"{k}-{lang}.db"
                    unpack(args.prior/n["file"] if k in pe else args.names/n["downloadUrl"].rsplit("/",1)[1],n,sp)
                    d=side[k,lang]=connect(sp);db_integrity(d)
                    require(dict(d.execute("SELECT * FROM pack_meta"))==meta_for(n),"Prior sidecar identity changed")
                    require({(r[0],r[1]) for r in table(d,"localized_place_name")}==fields(dbs[k]),"Prior name field coverage differs")
                    originals[k,lang]=table(d,"localized_place_name")
            # Ensure the 32 exact canonical rows match their pinned review before any edit.
            for q in decisions["points"]:
                r=row(dbs[q["pack"]],q["placeId"])
                require((r[1],r[2],r[8],r[9])==(q["name"],q["type"],q["latitude"],q["longitude"]),"Canonical decision identity mismatch")
            # HR changes only this row; preserve original HR footprint, with a distinct mode.
            p,h=dbs["PB"],dbs["HR"];r=row(p,3004)
            require(not p.execute("SELECT 1 FROM place_geometry WHERE place_id=3004").fetchone(),"Unexpected transferred geometry")
            require(not h.execute("SELECT 1 FROM place WHERE lower(name) IN ('garhi nazir','garhi najir')").fetchone(),"HR already has village")
            new_id=h.execute("SELECT MAX(id)+1 FROM place").fetchone()[0]
            require(new_id==2685 and ref["HR"].covers(Point(r[9],r[8])),"HR destination identity/reference mismatch")
            h.execute("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",(new_id,r[1],r[2],r[3],"Guhla","Kaithal","Haryana","IN-HR",r[8],r[9]))
            for lang in ("ta","sa"):
                source,dest=side["PB",lang],side["HR",lang]
                translated=source.execute("SELECT name,source_kind FROM localized_place_name WHERE place_id=3004 AND field='name'").fetchone()
                require(translated is not None,"Missing transferred translated name")
                dest.execute("INSERT INTO localized_place_name VALUES (?,?,?,?)",(new_id,"name",*translated))
                for f,v in (("sub_district","Guhla"),("district","Kaithal"),("state","Haryana")):
                    dest.execute("INSERT INTO localized_place_name VALUES (?,?,?,?)",(new_id,f,*exact_label(dest,h,v,f)))
            remove(p,3004)
            # Dadra exact duplicate in GJ; DH remains byte-identical.
            g,d=dbs["GJ"],dbs["DH"]
            for a,b in [(962,18),(3774,41)]:
                x,y=row(g,a),row(d,b)
                require(x[1:5]==y[1:5] and x[8:]==y[8:],"Dadra identity differs")
                ss=lambda db,id:db.execute("SELECT geometry FROM place_geometry WHERE place_id=? ORDER BY geometry",(id,)).fetchall()
                require(ss(g,a)==ss(d,b),"Dadra geometry differs")
                remove(g,a)
            for lang in ("ta","sa"):
                side["PB",lang].execute("DELETE FROM localized_place_name WHERE place_id=3004")
                side["GJ",lang].execute("DELETE FROM localized_place_name WHERE place_id IN (962,3774)")
            corrections={}; points=[]
            for q in decisions["points"]:
                k,i,mode=q["pack"],q["placeId"],q["decision"]
                if mode=="representative":
                    corrections[f"{k}:{i}"]=representative(dbs[k],i,ref[k]);continue
                target,id=(("HR",new_id) if mode=="transfer" else ("DH",18) if mode=="deduplicate" else (k,i))
                r=row(dbs[target],id)
                require(r[8:]==(q["latitude"],q["longitude"]),"Reviewed point shifted")
                require(r[7]=="IN-"+target,"Wrong point owner")
                if mode not in ("withhold",):
                    _,original,_=gate(dbs[target])
                    # Exception source is prior locality coverage. HR transfer is a
                    # corrected owner, supported by the earlier PB footprint and ref.
                    if target=="HR":
                        require(ref["HR"].covers(Point(r[9],r[8])),"Transferred point not in HR reference")
                    elif target=="DH":
                        require(original.covers(Point(r[9],r[8])),"DH point no longer inside original map")
                    else:
                        original=unary_union([parity_polygon(x[0]) for x in dbs[target].execute("SELECT geometry FROM locality_lookup_gate")])
                        require(original.covers(Point(r[9],r[8])),"Exception not in original locality gate")
                points.append({"sourcePack":k,"sourceId":i,"pack":target,"id":id,"name":r[1],"stateName":r[6],
                               "latitude":r[8],"longitude":r[9],"mode":"name" if mode in ("transfer","deduplicate","name") else mode})
            require(len(points)==29,"Missing point disposition")
            registry={"schema":1,"radiusMetres":decisions["radiusMetres"],"referenceSha256":SOURCE_SHA,"points":points}
            json_write(release/"india-reviewed-points.json",registry)
            # HR variant retains its existing geographic geometry: no blanket HR
            # state revision, which would introduce additional unrelated conflicts.
            h.execute("CREATE TABLE locality_lookup_gate(id INTEGER PRIMARY KEY, geometry TEXT NOT NULL)")
            h.execute("INSERT INTO locality_lookup_gate SELECT g.id,g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id WHERE p.place_type='administrative_boundary' AND p.admin_level='4'")
            h.executemany("INSERT INTO pack_meta VALUES (?,?)",[
                ("territorial_boundary_mode","original-boundary-with-reviewed-points"),
                ("territorial_boundary_reference_sha256",SOURCE_SHA),
                ("territorial_boundary_review_only","true")])
            result={"reviewOnly":True,"publicationBlocked":True,"sourceSha256":SOURCE_SHA,
                    "baseManifestSha256":MANIFEST_SHA,"namesCatalogSha256":NAMES_SHA,
                    "priorReviewSha256":PRIOR_SHA,"decisionsSha256":DECISIONS_SHA,
                    "pointRegistrySha256":sha256(release/"india-reviewed-points.json"),
                    "decisions":decisions["points"],"representativeCorrections":corrections,
                    "transferred":{"from":"PB:3004","to":f"HR:{new_id}"},"deduplicated":{"GJ:962":"DH:18","GJ:3774":"DH:41"},
                    "candidates":{},"sidecars":[]}
            expected_changed={"PB":{3004},"GJ":{962,3774,3875,3979},"HP":{14570},"HR":{new_id}}
            for k in (*TARGETS,"HR","DH"):
                db=dbs[k]; before={r[0]:r for r in old[k]["place"]};after={r[0]:r for r in table(db,"place")}
                delta={i for i in set(before)|set(after) if before.get(i)!=after.get(i)}
                require(delta==expected_changed.get(k,set()),f"Unexpected canonical change {k}: {delta}")
                removed_geom={r[0] for r in old[k]["geometry"] if k=="GJ" and r[1] in (962,3774)}
                require(table(db,"place_geometry")==[r for r in old[k]["geometry"] if r[0] not in removed_geom],"Unexpected geometry change")
                require(table(db,"place_geometry_rtree")==[r for r in old[k]["rtree"] if r[0] not in removed_geom],"Unexpected RTree change")
                if k=="DH":
                    for lang in ("ta","sa"):require(table(side[k,lang],"localized_place_name")==originals[k,lang],"DH translations changed")
                    continue
                e=pe.get(k,base[k]);version=e["version"]+(k in CHANGED)
                if k in CHANGED:
                    db.execute("UPDATE pack_meta SET value=? WHERE key='pack_version'",(str(version),));db.commit();db_integrity(db)
                    arc=release/f"{k}-review-v{version}.db.gz";gzip_file(root/f"{k}.db",arc)
                else:
                    arc=release/e["file"];shutil.copyfile(args.prior/e["file"],arc)
                entry={"id":k,"version":version,**archive_entry(arc,root/f"{k}.db")}
                result["candidates"][k]={**entry,"placeRows":len(after),"changedIds":sorted(delta)}
                for lang in ("ta","sa"):
                    n=pn.get((k,lang),live_names[k,lang]);s=side[k,lang]
                    old_rows={(r[0],r[1]):r for r in originals[k,lang]};new_rows={(r[0],r[1]):r for r in table(s,"localized_place_name")}
                    allowed={(i,f) for i in ({"PB":{3004},"GJ":{962,3774},"HR":{new_id}}.get(k,set())) for f in FIELDS}
                    require(all(i in allowed for i in set(old_rows)|set(new_rows) if old_rows.get(i)!=new_rows.get(i)),"Unexpected localized text change")
                    require(set(new_rows)==fields(db),"Final localized field coverage differs")
                    v=n["version"]+(k in CHANGED)
                    offer={"packId":k,"language":lang,"version":v,"basePackVersion":version,"basePackSha256":entry["sha256"]}
                    sp=root/f"{k}-{lang}.db"
                    if k in CHANGED:
                        s.executemany("UPDATE pack_meta SET value=? WHERE key=?",[(v,key) for key,v in meta_for(offer).items()])
                        s.commit();db_integrity(s)
                        sa=release/f"{k}-{lang}-review-base-v{version}-names-v{v}.db.gz";gzip_file(sp,sa)
                    else:
                        sa=release/n["file"];shutil.copyfile(args.prior/n["file"],sa)
                    require(dict(s.execute("SELECT * FROM pack_meta"))==meta_for(offer),"Final sidecar mismatch")
                    result["sidecars"].append({**offer,**archive_entry(sa,sp),"localizedRows":len(new_rows)})
                print(f"PASS {k}: exact intended canonical changes {sorted(delta)}, both language fields and archive bindings",flush=True)
            # Independent archive-level re-open and verify generated registry row identities.
            for k,e in result["candidates"].items():
                p=root/f"check-{k}.db";unpack(release/e["file"],e,p)
                with closing(sqlite3.connect(p)) as check:
                    metadata(check,e)
                    require(table(check,"place")==table(dbs[k],"place"),"Packaged canonical rows differ")
                    for lang in ("ta","sa"):
                        n=next(y for y in result["sidecars"] if (y["packId"],y["language"])==(k,lang))
                        ns=root/f"check-{k}-{lang}.db";unpack(release/n["file"],n,ns)
                        with closing(sqlite3.connect(ns)) as nc:
                            db_integrity(nc)
                            require(dict(nc.execute("SELECT * FROM pack_meta"))==meta_for(n),"Packaged name metadata differs")
                            require(table(nc,"localized_place_name")==table(side[k,lang],"localized_place_name"),"Packaged name text differs")
            json_write(release/"reconciliation-report.json",result)
            (release/"SHA256SUMS").write_text("".join(f"{sha256(p)}  {p.name}\n" for p in sorted(release.iterdir())),encoding="utf-8")
        shutil.copytree(release,args.output)
    print("PASS 32 dispositions, 8 review-only bases, 16 sidecars; no publication or activation")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("base","catalog","names","prior","reference","decisions","output"):
        p.add_argument("--"+flag,type=Path,required=True)
    build(p.parse_args())

#!/usr/bin/env python3
"""Build a qualified review registry from exact v3/JK-LA archives; no DB edits or publication."""
import argparse
from collections import Counter
from contextlib import ExitStack, closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unicodedata

from shapely.geometry import Point
from shapely.ops import unary_union
from pyproj import Geod
from shapely.ops import nearest_points

import reconcile_india_border_points as prior
from stage_wb_enclave_correction import parts

ROOT = Path(__file__).resolve().parents[2]
V3 = "cf1607d2f79a48b1945936d28cda9c3f19d3ff7f08d4c5d36612ded13e41115a"
JKLA = "1a1e60df374ee1b5a8a54b31fecbf4370e6c7f3cbbe52b4ef6a52cd7c7359f7b"
REGISTRY = "c371ad820d370468c52b94203fa97d61dc4a461bbcc55bf130b3867e0d1e838b"
PREFIX = {
    "en": "Unconfirmed locality — source map area: ",
    "ta": "உறுதிப்படுத்தப்படாத இடம் — மூல வரைபடப் பகுதி: ",
    "sa": "अप्रमाणितं स्थानम् — मूलमानचित्रस्य क्षेत्रम्: ",
}
ISHNEYA = {
    "en": "Ishneya area (exact location unconfirmed) — source map area: ",
    "ta": "இஷ்நெய பகுதி (துல்லியமான இடம் உறுதியாகவில்லை) — மூல வரைபடப் பகுதி: ",
    "sa": "इश्नेय क्षेत्रम् (यथार्थस्थानम् अप्रमाणितम्) — मूलमानचित्रस्य क्षेत्रम्: ",
}
def read(path): return json.loads(path.read_text(encoding="utf-8"))
def checked(cond, msg): prior.require(cond,msg)

def build(args):
    checked(prior.sha256(args.v3/"reconciliation-report.json")==V3, "Incorrect v3 report")
    checked(prior.sha256(args.jkla/"review-report.json")==JKLA, "Incorrect JK/LA report")
    checked(prior.sha256(args.v3/"india-reviewed-points.json")==REGISTRY,"Wrong v3 registry")
    checked(prior.sha256(ROOT/"config/india-reviewed-points.json")==REGISTRY,"Wrong committed v3 registry")
    v3,jkla=read(args.v3/"reconciliation-report.json"),read(args.jkla/"review-report.json")
    reg=read(args.v3/"india-reviewed-points.json")
    evidence=read(ROOT/"config/india-border-source-area-evidence.json")["records"]
    decisions={(r["pack"],r["id"]):r for r in evidence}
    checked(len(decisions)==len(evidence)==11, "Expected 10 original + Zoji La")
    checked({(p["pack"],p["id"]) for p in reg["points"] if p["mode"]=="withhold"} | {("LA",11)}==set(decisions),"Wrong source area inventory")
    ref=prior.reference(args.reference)
    geod=Geod(ellps="WGS84")
    bases={**v3["candidates"],**{k:v["archive"] for k,v in jkla["candidates"].items()}}
    names={(v["packId"],v["language"]):v for v in v3["sidecars"]+jkla["sidecars"]}
    checked(len(bases)==10 and len(names)==20,"Missing review archives")
    report={"reviewOnly":True,"publicationBlocked":True,"priorReportSha256":V3,"jklaReportSha256":JKLA,
            "referenceSha256":prior.SOURCE_SHA,"archives":[],"records":[],"stateWitnesses":[]}
    with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
        root=Path(t); dbs={}; name_dbs={}
        def open_archive(path,e):
            f=root/(path.stem+".db")
            prior.unpack(path,e,f)
            db=stack.enter_context(closing(sqlite3.connect(f)))
            prior.db_integrity(db)
            report["archives"].append({"file":path.name,"sha256":e["sha256"],"compressedBytes":e["compressedBytes"]})
            return db
        for k,e in sorted(bases.items()):
            src=args.jkla if k in ("JK","LA") else args.v3
            b=dbs[k]=open_archive(src/e["file"],e)
            prior.metadata(b,e)
            checked(dict(b.execute("SELECT * FROM pack_meta"))["territorial_boundary_review_only"]=="true", "Unexpected active pack")
            expected=prior.fields(b)
            for lang in ("ta","sa"):
                n=names[k,lang]; db=name_dbs[k,lang]=open_archive(src/n["file"],n)
                checked(n["basePackVersion"]==e["version"] and n["basePackSha256"]==e["sha256"],"Mismatched name archive")
                checked(dict(db.execute("SELECT * FROM pack_meta"))==prior.meta_for(n),"Wrong name metadata")
                rows=prior.table(db,"localized_place_name")
                checked({(r[0],r[1]) for r in rows}==expected,"Name coverage changed")
            print(f"PASS {k}: base, Tamil and Sanskrit exact hashes, identity, SQLite and field coverage",flush=True)
        report["canonicalRows"]=sum(b.execute("SELECT COUNT(*) FROM place").fetchone()[0] for b in dbs.values())
        report["localizedFields"]=sum(b.execute("SELECT COUNT(*) FROM localized_place_name").fetchone()[0] for b in name_dbs.values())
        la=prior.row(dbs["LA"],11)
        reg["points"].append({"sourcePack":"LA","sourceId":11,"pack":"LA","id":11,"name":la[1],"stateName":la[6],"latitude":la[8],"longitude":la[9],"mode":"withhold"})
        for point in reg["points"]:
            key=(point["pack"],point["id"])
            if key not in decisions: continue
            k,i=key; b=dbs[k]; row=prior.row(b,i)
            checked((row[1],row[6],row[7],row[8],row[9])==(point["name"],point["stateName"],"IN-"+k,point["latitude"],point["longitude"]),"Source point mismatch")
            p=Point(row[9],row[8])
            old=unary_union([prior.parity_polygon(r[0]) for r in b.execute("SELECT geometry FROM locality_lookup_gate")])
            checked(old.covers(p),"Source point outside original locality gate")
            containing=[]
            for field,level,value in [("district","5",row[5]),("sub_district","6",row[4])]:
                if value is None:continue
                g=[prior.parity_polygon(r[0]) for r in b.execute("SELECT g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id WHERE p.admin_level=? AND p.name=?",(level,value))]
                if g and unary_union(g).covers(p):containing.append(field)
            checked(k=="LA" or set(containing)=={"district","sub_district"},"Source administrative geometry does not support context")
            labels={}
            for lang in ("en","ta","sa"):
                fields=dict(zip(("sub_district","district","state"),row[4:7])) if lang=="en" else dict(name_dbs[k,lang].execute("SELECT field,name FROM localized_place_name WHERE place_id=?",(i,)))
                if k=="LA":
                    pass_name=row[1] if lang=="en" else fields["name"]
                    labels[lang]={"en":f"{pass_name} — Jammu and Kashmir / Ladakh boundary area; source map: Ladakh",
                                 "ta":f"{pass_name} — ஜம்மு காஷ்மீர் / லடாக் எல்லைப் பகுதி; மூல வரைபடம்: {fields['state']}",
                                 "sa":f"{pass_name} — जम्मू-कश्मीर / लद्दाख् सीमाक्षेत्रम्; मूलमानचित्रम्: {fields['state']}"}[lang]
                else:
                    context=", ".join(fields[f] for f in ("sub_district","district","state"))
                    labels[lang]=(ISHNEYA if decisions[key]["status"]=="attested-area" else PREFIX)[lang]+context
                checked(unicodedata.is_normalized("NFC",labels[lang]) and not any(ord(c)<32 for c in labels[lang]),"Invalid label")
            owners=sorted(k2 for k2,g in ref.items() if g.covers(p))
            nearest=nearest_points(p,ref[k])[1]
            distance=round(abs(geod.inv(p.x,p.y,nearest.x,nearest.y)[2]))
            point.update({"mode":"source-area","sourceSubDistrict":row[4],"sourceDistrict":row[5],"sourceLabels":labels})
            report["records"].append({**decisions[key],"originalName":row[1],"sourceDistrict":row[5],
                "sourceSubDistrict":row[4],"sourceState":row[6],"referenceOwners":owners,
                "distanceFromOwnReferenceMetres":distance,"sourcePolygonContext":containing,"labels":labels})
            print(f"PASS {k}:{i}: {decisions[key]['status']}; exact original record, original gate, qualified labels",flush=True)
        for k,g in sorted(ref.items()):
            p=max(parts(g),key=lambda p:p.area).representative_point()
            report["stateWitnesses"].append({"pack":k,"latitude":round(p.y,7),"longitude":round(p.x,7)})
        checked(Counter(p["mode"] for p in reg["points"])=={"name":10,"region":9,"source-area":11},"Unexpected disposition counts")
    reg["schema"]=2
    reg["stateWitnesses"]=report["stateWitnesses"]
    report["archiveCount"]=len(report["archives"])
    args.output.mkdir(parents=True,exist_ok=False)
    prior.json_write(args.output/"india-reviewed-points-v4.json",reg)
    report["registrySha256"]=prior.sha256(args.output/"india-reviewed-points-v4.json")
    prior.json_write(args.output/"india-state-witnesses.json",report["stateWitnesses"])
    prior.json_write(args.output/"source-area-review.json",report)
    print(f"PASS {len(report['archives'])} unchanged archives; {report['canonicalRows']} canonical rows, {report['localizedFields']} localized fields; 11 source-area decisions, 36 state witnesses. No publication.")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("v3","jkla","reference","output"):p.add_argument("--"+k,type=Path,required=True)
    build(p.parse_args())

#!/usr/bin/env python3
"""Read the actual app assets and sample exact reference interiors/edges; no map edits."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import random
import sys

from shapely.geometry import Point
from stage_india_border_followup import reference
from stage_wb_enclave_correction import parts
from stage_tamil_pilot import require, sha256

def audit(app, ref_path):
    root=Path(__file__).resolve().parents[2]
    source=app/"app/src/main/assets/geography/india-reviewed-points.json"
    require(source.read_bytes()==(root/"config/india-reviewed-points-v4.json").read_bytes(),"App/data point registry differs")
    # Use the app's independent host-side implementation; the Android runtime
    # itself is verified separately by the app's instrumentation tests.
    spec=importlib.util.spec_from_file_location("app_india_guidance",app/"scripts/test_india_priority_guidance.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.IndiaPriorityTest.setUpClass()
    app_reader=module.IndiaPriorityTest()
    ref=reference(ref_path)
    witnesses=json.loads(source.read_text())["stateWitnesses"]
    require(len(witnesses)==36 and {r["pack"] for r in witnesses}==set(ref),"Incomplete state reference")
    for row in witnesses:
        require(app_reader.identify(row["latitude"],row["longitude"],20)==("IN","IN-"+row["pack"]),
            f"State recommendation failed {row['pack']}")
    rng=random.Random(20261231)
    total=Counter()
    states={}
    for code,g in sorted(ref.items()):
        largest=max(parts(g),key=lambda p:p.area)
        samples=[]
        a,b,c,d=largest.bounds
        while len(samples)<8:
            p=Point(rng.uniform(a,c),rng.uniform(b,d))
            if largest.contains(p):samples.append(p)
        samples += [largest.exterior.interpolate(i/8,normalized=True) for i in range(8)]
        counts=Counter()
        for p in samples:
            result=app_reader.identify(p.y,p.x,20)
            kind=("uncertain" if result is None else "foreign" if result[0]!="IN"
                else "India-country-only" if result[1] is None else "state")
            counts[kind]+=1
        require(counts["foreign"]==0,f"Foreign suggestion inside/at reference {code}")
        total.update(counts);states[code]=dict(counts)
        print(f"PASS {code}: 16 sampled reference points, no foreign suggestion",flush=True)
    return {"stateWitnesses":len(witnesses),"samples":sum(total.values()),"counts":dict(total),
            "states":states,"registrySha256":sha256(source),"referenceArchiveSha256":sha256(ref_path),
            "method":"8 seeded interior and 8 edge points on largest polygon per state; app Python asset reader, 20 m accuracy; sampling is not exhaustive"}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--app",type=Path,required=True);p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    require(not a.report.exists(),"Choose a fresh report path")
    result=audit(a.app.resolve(),a.reference)
    a.report.write_text(json.dumps(result,indent=2)+"\n")
    print(f"PASS {result['stateWitnesses']} state witnesses, {result['samples']} samples: {result['counts']}")

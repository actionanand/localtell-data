#!/usr/bin/env python3
"""Independently verify split reviewed assets, coverage, and exact-base names."""
import argparse
import json
from pathlib import Path
import numpy as np
from verify_marine_pack import decode, compare_cells, lookup
from build_marine_pack import sha256
from split_marine_pack import OLD_SHA, valid_label, PACK_ID

def verify(candidate,prior):
    manifest=json.loads((candidate/"manifest-marine.json").read_text())
    assert manifest["id"]==PACK_ID and manifest["schemaVersion"]==2 and manifest["reviewOnly"] is True
    base=manifest["base"]
    file=candidate/"world-marine-v2.ltwz"
    assert sha256(file)==base["sha256"] and file.stat().st_size==base["bytes"]
    assert sha256(prior/"world-marine-v1.ltwz")==OLD_SHA
    old,_,_=decode(prior/"world-marine-v1.ltwz")
    old_cells=np.load(prior/"review-cells.npz",allow_pickle=False)["labels"]
    old_info=json.loads((prior/"review-report.json").read_text())["labelInfo"]
    assert compare_cells(old,old_cells,old_info)==int((old_cells>0).sum())
    features,grid,_=decode(file,magic=b"LTW2")
    detector,dgrid,_=decode(candidate/"marine-water.ltwz")
    cells=np.load(candidate/"review-cells.npz",allow_pickle=False)
    info=json.loads((candidate/"index-labels.json").read_text())
    assert np.array_equal(old_cells>0,cells["labels"]>0)
    assert np.array_equal(old_cells>0,cells["detection"]>0)
    expected=int((old_cells>0).sum())
    assert compare_cells(features,cells["labels"],info)==expected
    assert compare_cells(detector,cells["detection"],{1:("SEA",None),2:("OCEAN",None)})==expected
    versions={offer["version"] for offer in manifest["names"].values()}
    assert versions in ({1},{2}), "Unexpected language revision"
    version=next(iter(versions))
    names={}
    identities={}
    for kind,labels,_,_ in features:
        if labels:
            assert identities.setdefault(labels[0],(kind,labels[1]))==(kind,labels[1])
    assert all(not labels for _,labels,_,_ in detector)
    assert len(identities)==253
    for lang in ("ta","sa"):
        offer=manifest["names"][lang]
        p=candidate/f"world-marine-{lang}-v{version}.json"
        assert sha256(p)==offer["sha256"] and p.stat().st_size==offer["bytes"]
        value=json.loads(p.read_text())
        assert value["id"]==PACK_ID and value["language"]==lang and value["schemaVersion"]==1
        assert value["baseSha256"]==offer["baseSha256"]==base["sha256"] and value["version"]==offer["version"]
        names[lang]=value["names"]
        assert set(names[lang])<=set(identities) and all(valid_label(v,lang) for v in names[lang].values())
    if version==1:
        assert len(names["ta"])==103 and len(names["sa"])==37
    else:
        from verify_complete_marine_names import verify as verify_complete
        assert set(names["ta"])==set(names["sa"])==set(identities)
        verify_complete(candidate,quiet=True)
    evidence=json.loads((candidate/"names-evidence.json").read_text())
    assert len(evidence)==len(identities) and len({row["id"] for row in evidence})==len(identities)
    for row in evidence:
        assert row["english"]==identities[row["id"]][1]
        for lang in names:
            assert row["languages"][lang]["label"]==names[lang].get(row["id"])
    witnesses=json.loads((candidate/"witness-results.json").read_text())
    assert len(witnesses)==38
    for w in witnesses:
        args=(w["latitude"],w["longitude"],w.get("accuracy",10))
        r=lookup(features,grid,*args)
        d=lookup(detector,dgrid,*args)
        assert (r is not None)==(d is not None)==w["detected"]
        assert (r[1][1] if r and r[1] else r[0] if r else None)==w["actual"]
        for lang,key in (("ta","tamil"),("sa","sanskrit")):
            assert (names[lang].get(r[1][0]) if r and r[1] else None)==w[key]
        if w["expect"]=="land":assert r is None
        elif w["expect"]=="marine":assert r is not None
        elif w["expect"]!="observe":assert w["actual"]==w["expect"]
    print(f"PASS: {expected:,} unchanged water cells; 253 English areas; {len(names['ta'])} Tamil and {len(names['sa'])} Sanskrit candidates; 38 witnesses; no activation")

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Do not use Python -O")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--prior",type=Path,required=True)
    a=p.parse_args(); verify(a.candidate,a.prior)

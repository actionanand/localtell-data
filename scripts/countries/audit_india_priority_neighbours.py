#!/usr/bin/env python3
"""Check released Nepal/Bhutan footprints against the two India boundary layers.

Read-only, no clipping or publication. Positive overlaps are evidence of source
disagreement, not automatic authority over a disputed region.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

from shapely.geometry import shape
from shapely.ops import unary_union

from stage_india_priority_boundary import gate, km2, reference, polygonal
from stage_tamil_pilot import read_json, require, sha256, verify_archive

EXPECTED = {
    "NP":("d0f503e3c37d9eb5fa5434bd1f9fa7fb790e3033cd2cb331523f9fadb3fba33c",7),
    "BT":("fe0d2b18e19aebd6fd6ea18e005a4a3ff268807723cac564e555ce43ee1ed2cd",20),
}


def audit(reference_path, exclusion_path, neighbours, output):
    _,_,_,national=reference(reference_path)
    exclusion=shape(read_json(exclusion_path)["geometry"])
    require(exclusion.is_valid and national.difference(exclusion).area < 1e-12,
            "Exclusion does not include reference")
    result={"reviewOnly":True,"referenceSha256":sha256(reference_path),
            "exclusionSha256":sha256(exclusion_path),"countries":{}}
    for code,root in neighbours.items():
        digest,count=EXPECTED[code]
        m=root/f"manifest-{code}.json"
        require(sha256(m)==digest,f"Changed {code} release manifest")
        data=read_json(m)
        require(data["countryCode"]==code and len(data["packs"])==count,"Foreign release identity")
        shapes={}; report=[]
        with tempfile.TemporaryDirectory() as tmp:
            for e in data["packs"]:
                raw=Path(tmp)/f"{e['id']}.db"
                verify_archive(root/f"{e['id']}.db.gz",e["sha256"],e["compressedBytes"],e["uncompressedBytes"],raw)
                with closing(sqlite3.connect(raw)) as db:
                    require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"Foreign sqlite integrity")
                    rows,g,invalid=gate(db)
                    require(not invalid,"Invalid foreign stored rings")
                    shapes[e["id"]]=g
                report.append({"packId":e["id"],"archiveSha256":e["sha256"],
                               "referenceOverlapKm2":round(km2(g.intersection(national)),6),
                               "conservativeExclusionOverlapKm2":round(km2(g.intersection(exclusion)),6)})
        union=polygonal(unary_union(list(shapes.values())))
        result["countries"][code]={"manifestSha256":digest,"packs":report,
                                    "referenceUnionOverlapKm2":round(km2(union.intersection(national)),6),
                                    "conservativeExclusionUnionOverlapKm2":round(km2(union.intersection(exclusion)),6)}
    require(not output.exists(),"Choose a new review report")
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("PASS: 27 foreign archives checked; no country data changed")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("reference","exclusion","nepal","bhutan","output"):
        p.add_argument("--"+flag,type=Path,required=True)
    a=p.parse_args()
    audit(a.reference,a.exclusion,{"NP":a.nepal,"BT":a.bhutan},a.output)


if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Synthetic tests for read-only nationwide India screening."""
from collections import Counter
from contextlib import redirect_stdout
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import screen_india_packs as screen

IDS = "AN AP AR AS BR CG CH DH DL GA GJ HP HR JH JK KA KL LA LD MH ML MN MP MZ NL OD PB PY RJ SK TN TR TS UK UP WB".split()


def row(name, **changes):
    return dict({"id":1,"name":name,"place_type":"village","admin_level":None,
                 "sub_district":"Fixture Tehsil","district":"Fixture District","state":"Fixture State",
                 "state_code":"IN-CH","latitude":20.0,"longitude":75.0},**changes)


class ScreeningTest(unittest.TestCase):
    def flags(self, name, **kwargs):
        return screen.label_review(row(name,**kwargs),"CH",{"fixture state"},Counter(),Counter())

    def test_named_localities_and_scripts(self):
        for name in ("Sector 26E","Sector 38 West","Jirkatang Camp No. 7",
                     "Kwate-tu-Kwage","गाँव (Gaon)","Administrative area: Fixture District"):
            f=self.flags(name)
            self.assertFalse(any(f.values()),(name,f))
        for name in ("CAMP 2","Naval coastal battery","unknown village","1234"):
            self.assertIn("generic:name",self.flags(name)["nameReview"])
        self.assertIn("possible_foreign_label:name",self.flags("地名 (Place)")["nameReview"])
        self.assertIn("possible_unrelated_text:name",self.flags("Village weather forecast")["nameReview"])
        self.assertFalse(any(self.flags("गाँव").values()))
        self.assertIn("fallback_district_disagreement",
                      self.flags("Administrative area: Other district")["hierarchyReview"])
        self.assertIn("missing:sub_district", self.flags("Village A",sub_district=None)["coverageReview"])

    def test_full_fixture_and_failed_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            config={"packs":[]}
            entries=[]
            for pack in IDS:
                state="State "+pack
                config["packs"].append({"id":pack,"enabled":True,"name":state,"region":"test","displayOrder":1})
                p=root/f"{pack}.db"
                db=sqlite3.connect(p)
                db.executescript("""
                    CREATE TABLE pack_meta (key TEXT PRIMARY KEY, value TEXT);
                    CREATE TABLE place (id INTEGER PRIMARY KEY, name TEXT, place_type TEXT,
                       admin_level TEXT, sub_district TEXT,district TEXT,state TEXT,state_code TEXT,
                       latitude REAL,longitude REAL);
                    CREATE TABLE place_geometry (id INTEGER PRIMARY KEY,place_id INTEGER,geometry TEXT);
                    CREATE VIRTUAL TABLE place_geometry_rtree using rtree(id,min_lat,max_lat,min_lng,max_lng);
                """)
                db.executemany("INSERT INTO pack_meta VALUES (?,?)",
                               [("pack_id",pack),("pack_version","3"),("schema_version","3"),("pack_name",state)])
                values=[
                    (1,"Realplace","village",None,"Fixture Tehsil","Fixture District",state,"IN-"+pack,20,75),
                    (2,state,"administrative_boundary","4",None,None,state,"IN-"+pack,20,75),
                    (3,"Fixture District","administrative_boundary","5",None,"Fixture District",state,"IN-"+pack,20,75),
                    (4,"Fixture Tehsil","administrative_boundary","6","Fixture Tehsil","Fixture District",state,"IN-"+pack,20,75),
                ]
                if pack == "SK":
                    values.append((5,"中国","locality",None,"Fixture Tehsil","Fixture District",state,"IN-"+pack,20.2,75.1))
                if pack == "AN":
                    values.append((5,"Village Two","village",None,None,"Fixture District",state,"IN-"+pack,20.1,75.1))
                if pack == "HP":
                    values.append((5,"गाँव","village",None,"Fixture Tehsil","Fixture District",state,"IN-"+pack,20.3,75.3))
                db.executemany("INSERT INTO place VALUES (?,?,?,?,?,?,?,?,?,?)",values)
                for gid, pid in enumerate((2,3,4),1):
                    db.execute("INSERT INTO place_geometry VALUES (?,?,?)",(gid,pid,"19,74;19,76;21,76;21,74;19,74"))
                    db.execute("INSERT INTO place_geometry_rtree VALUES (?,?,?,?,?)",(gid,19,21,74,76))
                db.commit()
                db.close()
                raw=p.read_bytes()
                dest=root/f"{pack}.db.gz"
                dest.write_bytes(gzip.compress(raw))
                entries.append({"id":pack,"version":3,"sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),
                                "compressedBytes":dest.stat().st_size,"uncompressedBytes":len(raw)})
                p.unlink()
            (root/"manifest.json").write_text(json.dumps({"schemaVersion":2,"packs":entries}))
            with redirect_stdout(io.StringIO()):
                summary=screen.run(root,root/"result",config)
            self.assertTrue(summary["complete"])
            self.assertEqual(summary["screenedPackCount"],36)
            self.assertEqual(summary["targetedPacks"],["SK"])
            self.assertEqual(summary["coverageOnlyPacks"],["AN"])
            self.assertEqual(summary["nativeOnlyPacks"],["HP","SK"])
            self.assertEqual(len(summary["noActionableFlagsPacks"]),33)
            item=json.loads((root/"result"/"SK"/"review-candidates.jsonl").read_text())
            self.assertIn("possible_foreign_label:name",item["flags"]["nameReview"])
            (root/"SK.db.gz").unlink()
            with redirect_stdout(io.StringIO()):
                summary=screen.run(root,root/"failure",config)
            self.assertFalse(summary["complete"])
            self.assertEqual(summary["screenedPackCount"],35)
            self.assertEqual(summary["errors"][0]["packId"],"SK")


if __name__ == "__main__":
    unittest.main()

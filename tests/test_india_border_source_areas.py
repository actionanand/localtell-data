"""Regression invariants for the independently verified source-area register."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

class IndiaBorderSourceAreasTest(unittest.TestCase):
    def test_only_withheld_points_change_and_zoji_la_added(self):
        before=json.loads((ROOT/"config/india-reviewed-points.json").read_text())
        after=json.loads((ROOT/"config/india-reviewed-points-v4.json").read_text())
        a={(p["pack"],p["id"]):p for p in before["points"]}
        b={(p["pack"],p["id"]):p for p in after["points"]}
        self.assertEqual(set(b)-set(a),{("LA",11)})
        self.assertEqual(Counter(p["mode"] for p in b.values()),{"name":10,"region":9,"source-area":11})
        for k,p in a.items():
            if p["mode"]!="withhold":
                self.assertEqual(p,b[k])
            else:
                self.assertEqual(p,{**{f:b[k][f] for f in p},"mode":"withhold"})
                self.assertEqual(b[k]["mode"],"source-area")
        self.assertEqual(before["referenceSha256"],after["referenceSha256"])
        self.assertEqual(before["radiusMetres"],after["radiusMetres"])

    def test_report_matches_exact_registry_and_localized_context(self):
        raw=(ROOT/"config/india-reviewed-points-v4.json").read_bytes()
        registry=json.loads(raw)
        report=json.loads((ROOT/"documentation/reviews/india-border-source-area-review.json").read_text())
        self.assertEqual(report["registrySha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(report["archiveCount"],30)
        self.assertEqual(report["canonicalRows"],89717)
        self.assertEqual(report["localizedFields"],715636)
        self.assertTrue(report["reviewOnly"] and report["publicationBlocked"])
        self.assertEqual(len(registry["stateWitnesses"]),36)
        self.assertEqual(len({r["pack"] for r in registry["stateWitnesses"]}),36)
        record={(r["pack"],r["id"]):r for r in report["records"]}
        for point in registry["points"]:
            if point["mode"]=="source-area":
                r=record[point["pack"],point["id"]]
                self.assertEqual(point["sourceLabels"],r["labels"])
                self.assertEqual(set(r["labels"]),{"en","ta","sa"})
                self.assertTrue(all(r["labels"].values()))
                if r["pack"]!="LA":
                    self.assertEqual(set(r["sourcePolygonContext"]),{"district","sub_district"})

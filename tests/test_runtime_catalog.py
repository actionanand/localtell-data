import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_runtime_catalog import validate_catalog


class RuntimeCatalogTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / "catalog/countries.json").read_text(encoding="utf-8"))

    def test_published_and_staged_sources(self):
        nepal = next(item for item in self.doc["countries"] if item["countryCode"] == "NP")
        nepal["enabled"] = False
        self.assertNotIn("NP", validate_catalog(self.doc))
        nepal["enabled"] = True
        self.assertIn("NP", validate_catalog(self.doc))
        self.assertIn("IN", validate_catalog(self.doc))

    def test_invalid_country_sources_rejected(self):
        for change in (
            lambda d: d["countries"][0].update(enabled=False),
            lambda d: d["countries"][2].update(manifestUrl="https://evil.example/manifest-NP.json"),
            lambda d: d["countries"].append(copy.deepcopy(d["countries"][0])),
            lambda d: d["countries"][2].update(layout="regions"),
            lambda d: d["countries"][2].update(enabled="true"),
        ):
            bad = copy.deepcopy(self.doc)
            change(bad)
            with self.assertRaises(ValueError):
                validate_catalog(bad)

    def test_nepal_announcement_contract(self):
        doc = json.loads((ROOT / "announcements/home.json").read_text(encoding="utf-8"))
        entries = doc["announcements"]
        self.assertEqual(len(entries), len({item["id"] for item in entries}))
        for item in entries:
            self.assertIs(type(item["enabled"]), bool)
        nepal = next((item for item in entries if item["id"] == "nepal-support-2026-12"), None)
        if nepal is not None:
            self.assertEqual("feature", nepal["type"])
            self.assertEqual("offline_data", nepal["action"])


if __name__ == "__main__":
    unittest.main()

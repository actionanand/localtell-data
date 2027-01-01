import gzip
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("export_myanmar_review", ROOT / "scripts/countries/export_myanmar_review.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class MyanmarReviewTest(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(review.CONFIG.read_text(encoding="utf-8"))

    def test_draft_only(self):
        review.require_draft(self.config)
        for delta in ({"status":"finalized"}, {"packs":[{}]}, {"requiredPackIds":["MM-01"]}, {"strictGeometry":False}, {"countryCode":"CN"}):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                review.require_draft(dict(self.config, **delta))

    def test_source_pin(self):
        review.require_digest("a"*64, "a"*64)
        for invalid in ("b"*64, "a"*63, "A"*64):
            with self.assertRaises(ValueError):
                review.require_digest(invalid, "a"*64)

    def test_raw_native_names_and_issues_retained(self):
        features = [{"osm_id": 1, "name": "ရန်ကုန်", "place_type": "city", "name_candidates": {"name":"ရန်ကုန်"}, "geometry_issue": None},
                    {"osm_id": 2, "place_type": "administrative_boundary", "admin_level":"4", "geometry_issue":"missing ring", "rings":[]}]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "review.json.gz"
            review.write_review(out, self.config, "a"*64, 123, features, 1, "geographic")
            with gzip.open(out, "rt", encoding="utf-8") as stream:
                result = json.load(stream)
            self.assertEqual(result["features"], features)
            self.assertEqual(result["status"], "review-only; publication blocked")
            self.assertEqual(result["featureCounts"], {"city":1,"4":1})
            with self.assertRaises(FileExistsError):
                review.write_review(out, self.config, "a"*64, 123, features, 1, "geographic")

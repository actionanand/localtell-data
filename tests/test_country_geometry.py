"""Regression coverage for the opt-in schema-v3 reviewed geometry path."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts" / "countries"), str(ROOT / "scripts")]
from country_geometry import hole_cover
from country_tools import load_country
from build_country_geographic_pack import CountryCollector
from test_locality_lookup import contains


@unittest.skipUnless(importlib.util.find_spec("shapely"), "optional reviewed-geometry build dependency")
class CountryGeometryTests(unittest.TestCase):
    def test_donut_preserves_hole_and_interior_seams(self):
        from shapely.geometry import Polygon, Point
        from shapely.ops import unary_union
        outer = [(0,0),(0,8),(8,8),(8,0),(0,0)]
        inner = [(2,2),(2,6),(6,6),(6,2),(2,2)]
        rings, review = hole_cover([outer], [inner])
        source = Polygon([(x,y) for y,x in outer], [[(x,y) for y,x in inner]])
        self.assertTrue(unary_union([Polygon([(x,y) for y,x in r]) for r in rings]).equals(source))
        self.assertGreater(review["internalSeamGuards"], 0)
        self.assertFalse(any(contains(r,4,4) for r in rings))
        for i in range(1,32):
            for j in range(1,32):
                lat, lon = i/4, j/4
                if source.contains(Point(lon,lat)):
                    self.assertTrue(any(contains(r,lat,lon) for r in rings), (lat,lon))
        self.assertEqual((rings,review),hole_cover([outer],[inner]))

    def test_reject_outside_hole_and_duplicate_hole(self):
        outer = [(0,0),(0,8),(8,8),(8,0),(0,0)]
        inner = [(2,2),(2,6),(6,6),(6,2),(2,2)]
        outside = [(12,12),(12,13),(13,13),(13,12),(12,12)]
        for holes in ([outside], [inner,inner], []):
            with self.assertRaises(ValueError):
                hole_cover([outer],holes)


class CountryOptInTests(unittest.TestCase):
    def test_scoped_island_identity(self):
        tags = {"place":"island","name":"Test Island"}
        cfg = {"reviewedIslandLocalities":{"node:123":{"sourceType":"island","sourceTag":"name","name":"Test Island","boundaryCode":"MV-01"}}}
        self.assertIsNone(CountryCollector.feature_tags(tags))
        self.assertIsNone(CountryCollector.feature_tags(tags,cfg,identity="node:124"))
        self.assertEqual("locality",CountryCollector.feature_tags(tags,cfg,identity="node:123")["place_type"])
        with self.assertRaises(ValueError):
            CountryCollector.feature_tags(dict(tags,name="Changed"),cfg,identity="node:123")

    def test_neighbour_drafts_cannot_build(self):
        for slug in ("bhutan", "pakistan", "bangladesh"):
            path = ROOT / "config/countries" / f"{slug}.json"
            cfg = load_country(path, allow_draft=True)
            self.assertEqual("draft", cfg["status"])
            self.assertEqual([], cfg["packs"])
            with self.assertRaises(ValueError):
                load_country(path)

    def test_reviewed_config_requires_pinned_source(self):
        cfg = load_country(ROOT / "config/countries/maldives.json")
        self.assertEqual({"6599423":"MV-26"},cfg["reviewedHoleRelations"])
        self.assertEqual(656,len(cfg["reviewedIslandLocalities"]))
        cfg.pop("sourceSha256")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"bad.json"
            path.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):
                load_country(path)


if __name__ == "__main__":
    unittest.main()

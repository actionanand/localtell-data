import os
import subprocess
import sqlite3
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_geographic_pack as pack


def feature(name, kind, level=None, iso=None, ring=None, point=None):
    return pack.prepare_feature({"name": name, "place_type": kind, "admin_level": level,
        "iso": iso, "rings": [ring] if ring else [], "point": point})


STATE = [(8, 77), (8, 79), (11, 79), (11, 77), (8, 77)]
DISTRICT = [(8, 77), (8, 78), (9, 78), (9, 77), (8, 77)]
TALUK = [(8, 77), (8, 77.5), (8.5, 77.5), (8.5, 77), (8, 77)]


class GeographicPackTests(unittest.TestCase):
    def test_indian_hierarchy_and_state_filter(self):
        features = [feature("Tamil Nadu", "administrative_boundary", "4", "IN-TN", STATE),
                    feature("Kanniyakumari", "administrative_boundary", "5", ring=DISTRICT),
                    feature("Kalkulam", "administrative_boundary", "6", ring=TALUK),
                    feature("TN village", "village", point=(8.2, 77.2)),
                    feature("Kerala village", "village", point=(8.2, 76.2))]
        filtered, _ = pack.filter_for_state(features, "IN-TN")
        self.assertEqual({item["name"] for item in filtered}, {"Tamil Nadu", "Kanniyakumari", "Kalkulam", "TN village"})
        self.assertEqual(pack.hierarchy((8.2, 77.2), filtered), {"state": "Tamil Nadu", "district": "Kanniyakumari", "sub_district": "Kalkulam", "state_code": "IN-TN"})

    def test_concave_representative_and_simplification(self):
        ring = [(0, 0), (0, 4), (1, 4), (1, 1), (4, 1), (4, 0), (0, 0)]
        point = pack.interior_point(ring)
        self.assertTrue(pack.contains(ring, *point))
        simplified = pack.simplify_ring(ring, 0.00015)
        self.assertEqual(simplified[0], simplified[-1]); self.assertGreaterEqual(len(set(simplified[:-1])), 3)

    def test_state_boundary_must_exist(self):
        with self.assertRaisesRegex(ValueError, "state boundary"):
            pack.filter_for_state([feature("Elsewhere", "village", point=(8, 77))], "IN-TN")

    def test_admin_boundary_with_place_state_is_normalized(self):
        result = pack.OSMCollector.feature_tags({"name": "Maharashtra", "place": "state", "boundary": "administrative", "admin_level": "4", "ISO3166-2": "IN-MH"})
        self.assertIsNotNone(result)
        self.assertEqual("administrative_boundary", result["place_type"])
        self.assertEqual("4", result["admin_level"])
        self.assertEqual("IN-MH", result["iso"])

    def test_foreign_level_four_boundary_is_excluded(self):
        target_ring = [(10, 70), (10, 80), (20, 80), (20, 70), (10, 70)]
        target = feature("Karnataka", "administrative_boundary", "4", "IN-KA", target_ring)
        # Deliberately give the foreign state a representative point inside KA.
        foreign = feature("Maharashtra", "administrative_boundary", "4", "IN-MH", point=(15, 75))
        village = feature("Karnataka village", "village", point=(15, 75))
        filtered, _ = pack.filter_for_state([target, foreign, village], "IN-KA")
        self.assertEqual({"Karnataka", "Karnataka village"}, {item["name"] for item in filtered})

    def test_polygon_priority_and_nearest_excludes_admin(self):
        state = feature("Tamil Nadu", "administrative_boundary", "4", "IN-TN", STATE)
        district = feature("Kanniyakumari", "administrative_boundary", "5", ring=DISTRICT)
        village = feature("Village", "village", ring=[(8.1, 77.1), (8.1, 77.4), (8.4, 77.4), (8.4, 77.1), (8.1, 77.1)])
        neighbourhood = feature("Neighbourhood", "neighbourhood", ring=[(8.15, 77.15), (8.15, 77.25), (8.25, 77.25), (8.25, 77.15), (8.15, 77.15)])
        outside = feature("Fallback town", "town", point=(10.5, 80.5))
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "TN.db")
            pack.create_database(database, "TN", "Tamil Nadu", 3, [state, district, village, neighbourhood, outside], 0.00015)
            helper = os.path.join(os.path.dirname(__file__), "..", "scripts", "test_locality_lookup.py")
            polygon = subprocess.check_output([sys.executable, helper, database, "--lat", "8.2", "--lon", "77.2"], text=True)
            nearest = subprocess.check_output([sys.executable, helper, database, "--lat", "8.8", "--lon", "77.8"], text=True)
            outside_pack = subprocess.check_output([sys.executable, helper, database, "--lat", "10.45", "--lon", "80.45"], text=True)
        self.assertIn("name: Neighbourhood", polygon)
        self.assertIn("resolution_method: polygon", polygon)
        self.assertIn("name: Village", nearest)
        self.assertIn("resolution_method: nearest_place_fallback", nearest)
        self.assertEqual("resolution_method: outside_pack\n", outside_pack)

    def test_admin_levels_are_persisted_and_tn_extent_validates(self):
        features = [feature("Tamil Nadu", "administrative_boundary", "4", "IN-TN", STATE),
                    feature("Kanniyakumari", "administrative_boundary", "5", ring=DISTRICT),
                    feature("Kalkulam", "administrative_boundary", "6", ring=TALUK),
                    feature("Village", "village", point=(8.2, 77.2))]
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "TN.db")
            pack.create_database(database, "TN", "Tamil Nadu", 3, features, 0.00015)
            connection = sqlite3.connect(database)
            try:
                levels = dict(connection.execute("SELECT name, admin_level FROM place"))
            finally:
                connection.close()
            validator = os.path.join(os.path.dirname(__file__), "..", "scripts", "validate_geographic_pack.py")
            result = subprocess.run([sys.executable, validator, database, "--expected-state-code", "IN-TN", "--expected-pack-id", "TN"], text=True, capture_output=True, check=False)
        self.assertEqual({"Tamil Nadu": "4", "Kanniyakumari": "5", "Kalkulam": "6", "Village": None}, levels)
        self.assertEqual(0, result.returncode, result.stderr)

    def test_validator_rejects_unsupported_type_and_foreign_level_four(self):
        target = feature("Karnataka", "administrative_boundary", "4", "IN-KA", STATE)
        foreign = feature("Maharashtra", "administrative_boundary", "4", "IN-MH", DISTRICT)
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "KA.db")
            pack.create_database(database, "KA", "Karnataka", 3, [target, foreign], 0.00015)
            validator = os.path.join(os.path.dirname(__file__), "..", "scripts", "validate_geographic_pack.py")
            foreign_result = subprocess.run([sys.executable, validator, database, "--expected-state-code", "IN-KA", "--expected-pack-id", "KA"], text=True, capture_output=True, check=False)
            connection = sqlite3.connect(database)
            try:
                connection.execute("UPDATE place SET place_type='state', state_code='IN-KA' WHERE name='Maharashtra'")
                connection.commit()
            finally:
                connection.close()
            type_result = subprocess.run([sys.executable, validator, database, "--expected-state-code", "IN-KA", "--expected-pack-id", "KA"], text=True, capture_output=True, check=False)
        self.assertNotEqual(0, foreign_result.returncode)
        self.assertIn("foreign level-4", foreign_result.stderr)
        self.assertNotEqual(0, type_result.returncode)
        self.assertIn("unsupported place types", type_result.stderr)


class SourceClosureTests(unittest.TestCase):
    """Exercise collection, assembly and SQLite output without a real PBF."""

    @staticmethod
    def node(ref, point):
        location = SimpleNamespace(valid=lambda: point is not None,
                                   lat=point[0] if point else None,
                                   lon=point[1] if point else None)
        return SimpleNamespace(ref=ref, location=location, id=ref,
                               tags={"name": "Village node", "place": "village"})

    def way(self, collector, ident, refs, points, name=None, level="5", tags=None):
        nodes = [self.node(ref, point) for ref, point in zip(refs, points)]
        tags = tags if tags is not None else (
            {"boundary": "administrative", "admin_level": level, "name": name} if name else {})
        collector.way(SimpleNamespace(id=ident, nodes=nodes, tags=tags))

    @staticmethod
    def relation(collector, ident, refs, level="5", iso=None, extra=()):
        members = [SimpleNamespace(type="w", ref=ref, role="outer") for ref in refs]
        tags = {"name": "Genuine relation", "type": "boundary",
                "boundary": "administrative", "admin_level": level}
        if iso:
            tags["ISO3166-2"] = iso
        collector.relation(SimpleNamespace(id=ident, members=members + list(extra), tags=tags))

    def test_source_ring_never_forces_closure_or_skips_invalid_vertices(self):
        self.assertIsNone(pack.source_ring(DISTRICT[:-1]))
        self.assertIsNone(pack.interior_point(DISTRICT[:-1]))
        self.assertIsNone(pack.source_ring([DISTRICT[0], None] + DISTRICT[1:]))
        self.assertIsNone(pack.source_ring([(0, 0), (0, 1), (0, 0), (0, 0)]))
        self.assertEqual(DISTRICT, pack.source_ring(DISTRICT))
        # Historical exact source review must still reproduce old forced rings.
        self.assertEqual(DISTRICT, pack.close_ring(DISTRICT[:-1]))
        self.assertEqual(pack.simplify_ring(DISTRICT, 0.00015),
                         pack.simplify_ring(DISTRICT[:-1], 0.00015))
        self.assertEqual([], feature("Open boundary", "administrative_boundary", "5",
                                     ring=DISTRICT[:-1])["rings"])

    def test_open_way_is_not_a_place_area_but_is_available_to_relation(self):
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12, 13], DISTRICT[:-1], "Open district boundary")
        self.assertEqual([], c.way_features)
        self.assertEqual(1, c.skipped_way_areas)
        self.assertEqual(DISTRICT[:-1], c.ways[1])
        self.assertEqual((10, 13), c.way_endpoints[1])
        self.relation(c, 100, [1])
        self.assertEqual([], c.relation_features)
        self.assertEqual(1, c.skipped_relation_rings)
        self.way(c, 2, [13, 10], [DISTRICT[3], DISTRICT[0]])
        self.relation(c, 101, [1, 2])
        self.assertEqual([DISTRICT], c.relation_features[0]["rings"])
        self.assertEqual(1, c.skipped_relation_rings)

    def test_closed_way_and_settlement_node_retained(self):
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12, 13, 10], DISTRICT, "Closed district")
        self.way(c, 2, [20, 21, 22, 23, 20], TALUK,
                 tags={"name": "Village area", "place": "village"})
        c.node(self.node(50, (8.2, 77.2)))
        self.assertEqual(["Closed district", "Village area"], [f["name"] for f in c.way_features])
        self.assertEqual([(8.2, 77.2)], [f["point"] for f in c.places])
        self.assertEqual(0, c.skipped_way_areas)

    def test_coincident_coordinates_do_not_close_distinct_source_nodes(self):
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12, 13, 14], DISTRICT, "Distinct endpoint IDs")
        self.assertEqual([], c.way_features)
        self.relation(c, 101, [1])
        self.assertEqual([], c.relation_features)
        self.assertEqual(1, c.skipped_relation_rings)

    def test_missing_location_cannot_bridge_a_gap_or_form_a_partial_relation(self):
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12, 13, 10],
                 [DISTRICT[0], None] + DISTRICT[2:], "Incomplete closed way")
        self.assertNotIn(1, c.ways)
        self.assertEqual([], c.way_features)
        self.way(c, 2, [20, 21, 22, 23, 20], DISTRICT, "Valid closed member")
        self.relation(c, 101, [2, 1], level="4", iso="IN-TN")
        self.assertEqual([], c.relation_features)
        self.assertEqual(1, c.skipped_relation_rings)
        with self.assertRaisesRegex(ValueError, "state boundary"):
            pack.find_state(c.relation_features, "IN-TN")

    def test_reverse_and_multiple_complete_rings(self):
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12], DISTRICT[:3])
        self.way(c, 2, [10, 13, 12], [DISTRICT[0], DISTRICT[3], DISTRICT[2]])
        second = [(10, 77), (10, 78), (11, 78), (11, 77), (10, 77)]
        self.way(c, 3, [20, 21, 22, 23, 20], second)
        self.relation(c, 101, [1, 3, 2])
        self.assertEqual([DISTRICT, second], c.relation_features[0]["rings"])
        self.assertEqual(0, c.skipped_relation_rings)

    def test_duplicate_ambiguous_and_nested_outer_members_are_rejected(self):
        ways = {1: DISTRICT[:3], 2: [DISTRICT[2], DISTRICT[3], DISTRICT[0]],
                3: [DISTRICT[0], DISTRICT[2]]}
        self.assertEqual([], pack.assemble_rings([1, 1, 2], ways))
        self.assertEqual([], pack.assemble_rings([1, 2, 3], ways))
        self.assertEqual([], pack.assemble_rings([1, 2, 99], ways))
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12, 13, 10], DISTRICT)
        self.relation(c, 101, [1], extra=(SimpleNamespace(type="r", ref=500, role="outer"),))
        self.assertEqual([], c.relation_features)
        self.assertEqual(1, c.skipped_relation_rings)

    def test_false_district_cannot_override_real_hierarchy_in_generated_database(self):
        c = pack.OSMCollector()
        self.way(c, 1, [10, 11, 12, 13, 10], STATE, tags={
            "name": "Tamil Nadu", "boundary": "administrative", "admin_level": "4",
            "ISO3166-2": "IN-TN"})
        self.way(c, 2, [20, 21, 22, 23, 20], DISTRICT, "Genuine district")
        self.way(c, 3, [30, 31, 32, 33], TALUK[:-1], "False district")
        c.node(self.node(50, (8.2, 77.2)))
        features = c.way_features + c.places
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "TN.db")
            pack.build_pack_from_features(features, database, "TN", "Tamil Nadu", "IN-TN", 3)
            with sqlite3.connect(database) as db:
                self.assertEqual([("Village node", "Genuine district")],
                                 db.execute("SELECT name, district FROM place WHERE place_type='village'").fetchall())
                self.assertEqual(0, db.execute("SELECT COUNT(*) FROM place WHERE name='False district'").fetchone()[0])
                self.assertEqual(2, db.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0])
                self.assertEqual(2, db.execute("SELECT COUNT(*) FROM place_geometry_rtree").fetchone()[0])


if __name__ == "__main__":
    unittest.main()

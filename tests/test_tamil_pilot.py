"""Names-only pilot validation and source identity regression tests."""
from contextlib import closing
import gzip
import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from stage_tamil_pilot import (SCHEMA, tamil_name, embedded_name, prepare_rows, ring_set,
                             meta_for, validate_sidecar, verify_archive, sha256, gzip_file)
from collect_tamil_pilot_evidence import match_pack, area_rings, same_rings


def village(i=1, district="Kanniyakumari"):
    return {"id": i, "name": "Thirparappu", "place_type": "village", "admin_level": None,
            "district": district, "sub_district": "Thiruvattar", "state": "Tamil Nadu",
            "state_code": "IN-TN", "latitude": 8.3950009, "longitude": 77.2630865}


def node(i=245580820):
    return {"type": "node", "id": i, "lat": 8.3950009, "lon": 77.2630865,
            "tags": {"name": "Thirparappu", "place": "village", "name:ta": "திற்பரப்பு"}}


class TamilPilotTest(unittest.TestCase):
    def test_name_and_script(self):
        self.assertEqual("திற்பரப்பு", tamil_name(" திற்பரப்பு "))
        self.assertEqual("கல்லடிக்குட்டை", embedded_name("Kalladikuttai - கல்லடிக்குட்டை"))
        self.assertEqual("பெரியக்கோட்டை", embedded_name("பெரியக்கோட்டை (Periyakottai)"))
        for bad in ("தமிழ்中文", "தமிழ் latin", "தமிழ்;மற்றது", "தமிழ்\u200c", "தமிழ்\n", "A", "123", ""):
            # surrounding whitespace is normalized, interior controls are not.
            if bad == "தமிழ்\n":
                self.assertEqual("தமிழ்", tamil_name(bad))
            else:
                self.assertIsNone(tamil_name(bad), bad)

    def test_exact_node_and_ambiguity(self):
        rows={1:village()}
        good=match_pack(rows, {}, {("node", 1):node()})
        self.assertEqual(1,len(good["names"]))
        for changed in ({**node(),"lat":8.3951},
                        {**node(),"tags":{**node()["tags"],"name":"Other"}},
                        {**node(),"tags":{**node()["tags"],"place":"town"}}):
            self.assertFalse(match_pack(rows, {}, {("node", 1):changed})["names"])
        self.assertFalse(match_pack({1:village(),2:village(2)}, {}, {("node",1):node()})["names"])
        self.assertFalse(match_pack(rows, {}, {("node",1):node(),("node",2):node(2)})["names"])
        self.assertFalse(match_pack(rows, {1:["fake ring"]}, {("node",1):node()})["names"])

    def test_pinned_identity_and_parent_scope(self):
        rows={1:village(),2:village(2,"Tenkasi")}
        proof=match_pack({1:rows[1]}, {}, {("node",1):node()})
        admin=[{"district":"Kanniyakumari","base":"Thiruvattar","tamil":"திருவட்டார்"}]
        names,sources=prepare_rows("TN",rows,{},proof,admin)
        self.assertIn((1,"name","திற்பரப்பு","verified_name"),names)
        self.assertIn((1,"sub_district","திருவட்டார்","verified_name"),names)
        self.assertNotIn((2,"sub_district"),sources)
        self.assertEqual("official_taluk",sources[1,"sub_district"])
        evidence=proof["names"][0]
        with self.assertRaises(ValueError):
            prepare_rows("TN",{1:{**rows[1],"latitude":8.4}}, {}, proof)
        with self.assertRaises(ValueError):
            prepare_rows("TN",rows,{},{"names":[{**evidence,"sourceCoordinate":[8.4,77.2630865]}]})
        with self.assertRaises(ValueError):
            prepare_rows("TN",rows,{},{"names":[evidence,evidence]})
        with self.assertRaises(ValueError):
            prepare_rows("TN",rows,{},{"names":[]},admin+admin)

    def test_area_closure_and_full_match(self):
        a="8,77;8,78;9,78;8,77"
        b="8,78;8,77;9,78;8,78"
        self.assertEqual(ring_set([a]),ring_set([b]))
        self.assertTrue(same_rings(ring_set([a]),[set(ring_set([b]))]))
        self.assertFalse(same_rings(ring_set([a]),[set(ring_set([b])),set(ring_set([b]))]))
        e={"type":"way","nodes":[1,2,3,4],
           "geometry":[{"lat":8,"lon":77},{"lat":8,"lon":78},{"lat":9,"lon":78},{"lat":8,"lon":77}]}
        self.assertFalse(area_rings(e))
        self.assertEqual(1,len(area_rings({**e,"nodes":[1,2,3,1]})))

    def test_asset_integrity_and_schema(self):
        entry={"packId":"TN","language":"ta","version":1,"basePackVersion":7,"basePackSha256":"a"*64}
        expected=[(1,"name","திற்பரப்பு","verified_name")]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); db=root/"names.db"; archive=root/"names.db.gz"
            with closing(sqlite3.connect(db)) as c:
                c.executescript(SCHEMA)
                c.executemany("INSERT INTO pack_meta VALUES (?,?)",meta_for(entry).items())
                c.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",expected)
                c.commit()
            validate_sidecar(db,entry,expected,{1})
            gzip_file(db,archive)
            verify_archive(archive,sha256(archive),archive.stat().st_size,db.stat().st_size,root/"roundtrip")
            with self.assertRaises(ValueError):
                verify_archive(archive,"0"*64,archive.stat().st_size,db.stat().st_size,root/"bad")
            with self.assertRaises(ValueError):
                verify_archive(archive,sha256(archive),archive.stat().st_size,db.stat().st_size-1,root/"small")
            with self.assertRaises(ValueError):
                validate_sidecar(db,{**entry,"basePackVersion":8},expected,{1})
            with self.assertRaises(ValueError):
                validate_sidecar(db,entry,expected,{2})
            with closing(sqlite3.connect(db)) as c:
                c.execute("CREATE TABLE extra (id INTEGER)")
                c.commit()
            with self.assertRaises(ValueError):
                validate_sidecar(db,entry,expected,{1})


if __name__ == "__main__":
    unittest.main()

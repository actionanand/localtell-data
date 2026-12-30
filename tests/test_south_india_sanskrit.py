import sys
from contextlib import closing
import sqlite3
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sanskrit_transliteration as tr
import stage_south_india_sanskrit as sa
import stage_tamil_pilot as pilot
import publish_south_india_sanskrit as pub


def row(i, name, sub=None):
    return {"id": i, "name": name, "sub_district": sub,
            "district": "Chennai", "state": "Tamil Nadu",
            "place_type": "village", "admin_level": None, "state_code": "IN-TN",
            "latitude": 13.0, "longitude": 80.0}


class SanskritCoverageTests(unittest.TestCase):
    def test_reviewed_examples(self):
        for code, raw, field, expected in (
            ("TN", "Chennai", "name", "चेन्नै"),
            ("TN", "Tamil Nadu", "state", "तमिल-नाडुः"),
            ("KL", "Kerala", "state", "केरलम्"),
            ("KA", "Karnataka", "state", "कर्णाटकम्"),
            ("AP", "Visakhapatnam", "district", "विशाखपट्नम्"),
            ("LD", "Lakshadweep", "state", "लक्षद्वीपम्"),
        ):
            row = {"state": {"TN": "Tamil Nadu", "AP": "Andhra Pradesh"}.get(code)}
            self.assertEqual(tr.decide(raw, code, field=field, row=row).name, expected)

    def test_native_bilingual_numeric_and_opaque_labels(self):
        for code, raw in (
            ("TN", "புதுப்பட்டி (Puduppatti)"), ("KL", "തിരുവനന്തപുരം"),
            ("KA", "ಬೆಂಗಳೂರು"), ("AP", "విశాఖపట్నం"), ("TS", "P&T Colony"),
            ("KL", "11/2"), ("TN", "Ariyakoshts̆rī"), ("LD", "Kiltān"),
        ):
            value, _ = tr.render(raw, code)
            self.assertEqual(tr.valid_name(value), value)
        self.assertEqual(tr.render("11/2", "KL")[0], "संख्या 11/2")
        self.assertEqual(tr.render("ಬೆಂಗಳೂರು (Bengaluru)", "KA")[0], "बेङ्गळूरु")
        self.assertIsNone(tr.valid_name("தமிழ்"))
        self.assertIsNone(tr.valid_name("चेन्नै Chennai"))
        self.assertIsNone(tr.valid_name("54"))
        with self.assertRaises(ValueError):
            tr.render("Unknown ☃", "TN")

    def test_every_nonblank_field_and_primary_name(self):
        rows = {1: row(1, "Swamyvilai", None), 2: row(2, "Nainaputhoor", "Kalkulam"),
                3: row(3, "11/2", " ")}
        names, reasons = sa.complete("TN", rows, {}, [])
        self.assertEqual(len(names), 10)
        self.assertEqual(len(reasons), 10)
        self.assertEqual({x[0] for x in names if x[1] == "name"}, set(rows))
        for tampered in (names[:-1], names + names[:1], names + [(4,"name","ग्रामः","generated_transliteration")]):
            with self.assertRaises(ValueError):
                sa.assert_coverage(rows, tampered)
        with self.assertRaises(ValueError):
            sa.complete("TN", {1: row(1, " ")}, {}, [])

    def test_pinned_source_has_exact_owner_only(self):
        evidence = pilot.read_json(sa.EVIDENCE)["nodes"]
        self.assertEqual(pilot.sha256(sa.EVIDENCE), sa.EVIDENCE_SHA)
        for item in evidence:
            code, i = item["packId"], item["placeId"]
            rows = {i: item["base"]}
            names, reasons = sa.complete(code, rows, {}, [item])
            expected = {("KL", 3): ("कोल्लम्", "verified_name"),
                        ("KL", 850): ("गुरुवायूर्", "reviewed_transliteration"),
                        ("PY", 1): ("पुदुच्चेरिः", "verified_name"),
                        ("KA", 12485): ("बेंगलूरु", "verified_name")}
            self.assertIn((i, "name", *expected[code, i]), names)
            self.assertIn("Compared legacy evidence", reasons[i, "name"])
            with self.assertRaises(ValueError):
                sa.complete(code, {i:{**item["base"],"latitude":0}}, {}, [item])
            with self.assertRaises(ValueError):
                sa.complete(code, rows, {i:["ring"]}, [item])

    def test_sqlite_exact_base_identity_and_deleted_field(self):
        rows = {1: row(1, "Swamyvilai")}
        names, _ = sa.complete("TN", rows, {}, [])
        entry = sa.sidecar_entry({"id":"TN", "version":8, "sha256":"a"*64})
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "names.db"
            with closing(sqlite3.connect(db)) as out, out:
                out.executescript(pilot.SCHEMA)
                out.executemany("INSERT INTO pack_meta VALUES (?,?)", pilot.meta_for(entry).items())
                out.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", names)
            pilot.validate_sidecar(db, entry, names, rows, name_validator=tr.valid_name)
            with self.assertRaises(ValueError):
                pilot.validate_sidecar(db, {**entry,"basePackSha256":"b"*64}, names, rows, name_validator=tr.valid_name)
            with closing(sqlite3.connect(db)) as out, out:
                out.execute("DELETE FROM localized_place_name WHERE field='name'")
            with self.assertRaises(ValueError):
                pilot.validate_sidecar(db, entry, names, rows, name_validator=tr.valid_name)

    def test_snapshot_not_eligible_for_production(self):
        self.assertNotEqual(sa.LIVE_MANIFEST_SHA, sa.SNAPSHOT_MANIFEST_SHA)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with patch.object(sa, "sha256", return_value=sa.SNAPSHOT_MANIFEST_SHA):
                with self.assertRaisesRegex(ValueError, "Base manifest changed"):
                    sa.inputs(p, p / "IN.json")

    def test_publication_refuses_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with patch.object(sa, "verify", return_value={"snapshotReview": True}), patch.object(pub, "gh") as gh:
                with self.assertRaisesRegex(ValueError, "cannot be published"):
                    pub.publish(p, p, p, p / "output")
                gh.assert_not_called()

    def test_publication_never_uploads_existing_languages_or_bases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate = root / "candidate"
            candidate.mkdir()
            bases = {c: {"id": c, "version": v, "sha256": "a"*64} for c,(v,_,_) in sa.PACKS.items()}
            old = {"schemaVersion": 1, "countryCode": "IN", "packs": [
                {"packId": c, "language": "ta", "downloadUrl": f"https://example.com/{c}-ta.db.gz", "sha256": "b"*64}
                for c in bases]}
            new = [{**sa.sidecar_entry(base), "sha256": "c"*64} for base in bases.values()]
            combined = {**old, "packs": old["packs"] + new}
            prior = root / "prior.json"
            pilot.write_json(prior, old)
            pilot.write_json(candidate / "IN.json", combined)
            names = {sa.filename(e) for e in new}
            info = json.dumps({"isDraft": True, "assets": [{"name": n} for n in names]})
            report = {"snapshotReview": False, "totalPlaces": 111061, "totalLocalizedFields": 443953}
            with patch.object(sa, "verify", return_value=report), patch.object(sa, "inputs", return_value=(None,bases,old,None)), \
                    patch.object(pub, "live_catalog", return_value=old), patch.object(pub, "check_files"), \
                    patch.object(pub, "download") as download, patch.object(pub, "release_exists", return_value=False), \
                    patch.object(pub, "gh", side_effect=lambda *a: info if a[:2]==("release","view") else "") as gh:
                out = root / "receipt"
                pub.publish(root, prior, candidate, out)
                cmds = [c.args for c in gh.call_args_list]
                self.assertEqual([c[1] for c in cmds], ["create", "view", "edit"])
                self.assertTrue(all(c[2] == sa.RELEASE_TAG for c in cmds))
                self.assertEqual({Path(x).name for x in cmds[0] if isinstance(x, Path)}, names)
                self.assertNotIn("--clobber", cmds[0])
                self.assertEqual(pilot.read_json(out / "IN.json"), combined)
                self.assertFalse(pilot.read_json(out / "publication-receipt.json")["catalogPublished"])
                self.assertEqual(sum(c.args[0] == pub.BASE_TAG for c in download.call_args_list), 3)
                self.assertEqual(sum(c.args[0] == pub.TAMIL_TAG for c in download.call_args_list), 2)

    def test_inventory(self):
        self.assertEqual(sum(p[1] for p in sa.PACKS.values()), 111061)
        self.assertEqual(sum(p[2] for p in sa.PACKS.values()), 443953)
        self.assertEqual(set(sa.PACKS), {"TN","PY","KL","KA","AP","TS","LD"})


if __name__ == "__main__":
    unittest.main()

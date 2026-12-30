from contextlib import closing
import csv
import gzip
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_india_sanskrit as audit
import sanskrit_name_policy as policy
from sanskrit_transliteration import decide, render_regional
from stage_tamil_pilot import SCHEMA, gzip_file, meta_for, read_json, sha256, write_json
from west_india_transliteration import render as render_west


class SanskritPolicyTest(unittest.TestCase):
    def test_internal_and_terminal_halants_with_two_spellings(self):
        decision = decide("લખપત (Lakhpat)", "GJ")
        self.assertEqual(decision.name, "लख्पत्")
        self.assertEqual(decision.classification, policy.GENERATED)
        result = decide("अमरकानन (Amarkanan)", "MP")
        self.assertTrue(result.name.endswith("न्"))
        # The canonical native label leaves these schwas implicit.
        undecided = decide("चित्रोड", "MP", previous="चित्रोड")
        self.assertEqual((undecided.name, undecided.classification), ("चित्रोड", policy.MANUAL))

    def test_preserve_native_vowels_and_explicit_final_consonants(self):
        for code, native, expected in (
            ("KA", "ಕರ್ನಾಟಕ", "कर्नाटक"),
            ("KA", "ಮೈಸೂರು", "मैसूरु"),
            ("AP", "చెన్న", "चेन्न"),
            ("KL", "തൊട്ടിനാട്ട് (Thottinatt)", "तोट्टिनाट्ट्"),
            ("KL", "കൊല്ലം", "कोल्लम्"),
            ("TN", "நகர் (Nagar)", "नगर्"),
            ("KA", "ಬೆಂಗಳೂರು (Bengaluru)", "बेङ्गळूरु"),
        ):
            with self.subTest(native=native):
                self.assertEqual(decide(native, code).name, expected)

    def test_attestation_is_exact_and_not_inherited_by_boundaries(self):
        city = {"id": 74, "latitude": 23.1885131, "longitude": 75.7716562,
                "place_type": "city", "district": "Ujjain"}
        self.assertEqual(render_regional("Ujjain", "MP", row=city)[:2],
                         ("उज्जयिनी", "verified_name"))
        district = {"place_type": "administrative_boundary", "admin_level": "5",
                     "district": "Ujjain", "state": "Madhya Pradesh"}
        self.assertEqual(render_regional("Ujjain", "MP", row=district)[:2],
                         ("उज्जैन्", "reviewed_transliteration"))
        self.assertEqual(decide("Kerala", "KL", field="state").classification, policy.ATTESTED)
        self.assertNotEqual(decide("Ujjain", "UK", row=city).classification, policy.ATTESTED)

    def test_unverified_sanskrit_roots_are_phonetic(self):
        for label in ("Ganeshpur", "Ramnagar", "Guru Nagar"):
            decision = decide(label, "MP")
            self.assertTrue(decision.name.endswith("र्"))
            self.assertNotEqual(decision.classification, policy.ATTESTED)
        self.assertEqual(decide("Kottayam", "KL").name[-2:], "म्")
        example = decide("অমরকানন (Amarkanan)", "WB", row={
            "id": 1128, "latitude": 23.3939714, "longitude": 87.110119, "place_type": "village",
            "district": "Bankura", "sub_district": "Gangajalghati",
        })
        self.assertEqual(example.name, "अमर्कानन्")
        self.assertEqual(example.classification, policy.REVIEWED)

    def test_single_display_keeps_real_qualifier(self):
        self.assertEqual(decide("Bengaluru (Bengaluru)", "KA").name, decide("Bengaluru", "KA").name)
        self.assertEqual(decide("ಬೆಂಗಳೂರು (Bengaluru)", "KA").name, "बेङ्गळूरु")
        self.assertTrue(decide("Nallur (001)", "TN").name.endswith("(001)"))
        state = decide("Chhattisgarh", "CG", field="state", previous="छत्तीसगढप्रदेशः (छत्तीस्गढ्)")
        self.assertEqual(state.name, "छत्तीसगढ़ः")
        qualified = "ફુલાય (Fulay (Bhuj))"
        prior = "फुलाय (फुलाय् (भुज्))"
        self.assertEqual(decide(qualified, "GJ", previous=prior).name, "फुलाय् (भुज्)")
        new = decide(qualified, "GJ")
        self.assertEqual(new.name, "फुलाय् (भुज्)")
        self.assertEqual(new.classification, policy.MANUAL)

    def test_admin_role_depends_on_context(self):
        result = decide("Karaikal Taluk", "PY", field="sub_district", previous="कारैक्काल् तालुक")
        self.assertEqual(result.name, "कारैक्काल् उपजनपदः")
        self.assertEqual(result.classification, policy.MANUAL)
        self.assertEqual(decide("Mandal", "GJ").name, "मन्दल्")
        self.assertEqual(decide("Nagar", "GJ").name, "नगर्")
        self.assertEqual(decide("11/2", "KL").name, "संख्या 11/2")

    def test_tamil_outputs(self):
        self.assertEqual(render_west("Gujarat", "GJ", "ta")[0], "குஜராத்")
        self.assertEqual(render_west("Nagpur", "MH", "ta")[0], "நாக்பூர்")
        self.assertEqual(render_west("Sundar Taluka", "GJ", "ta")[0].split()[-1], "வட்டம்")

    def test_stage_discovers_offers_verifies_and_only_versions_changed_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inputs = root / "inputs"
            inputs.mkdir()
            bases, offers = [], []
            for code, state, old in (
                ("CG", "Chhattisgarh", "छत्तीसगढप्रदेशः (छत्तीस्गढ्)"),
                ("KA", "Unmapped state", "अन्मप्पेद् स्ताते"),
            ):
                db = root / f"{code}.db"
                with closing(sqlite3.connect(db)) as con, con:
                    con.executescript("""
                        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT, sub_district TEXT,
                            district TEXT,state TEXT,state_code TEXT,place_type TEXT,admin_level TEXT,
                            latitude REAL,longitude REAL);
                    """)
                    con.executemany("INSERT INTO pack_meta VALUES (?,?)", (
                        ("schema_version", "3"), ("pack_id", code), ("pack_version", "1")))
                    con.execute("INSERT INTO place VALUES (1,?,?,?,?,?,?,?,?,?)",
                                ("Test", None, "", state, "IN-" + code, "town", None, 1.0, 1.0))
                base = inputs / (db.name + ".gz")
                gzip_file(db, base)
                bases.append({"id": code, "version": 1, "sha256": sha256(base),
                              "compressedBytes": base.stat().st_size, "uncompressedBytes": db.stat().st_size})
                for lang in ("ta", "sa"):
                    entry = {"packId": code, "language": lang, "version": 1, "basePackVersion": 1,
                             "basePackSha256": sha256(base)}
                    filename = f"{code}-{lang}-base-v1-names-v1.db.gz"
                    entry["downloadUrl"] = ("https://github.com/actionanand/localtell-data/releases/download/"
                                            "localized-names-in-v1/" + filename)
                    sidecar = root / f"{code}-{lang}.db"
                    with closing(sqlite3.connect(sidecar)) as out, out:
                        out.executescript(SCHEMA)
                        out.executemany("INSERT INTO pack_meta VALUES (?,?)", meta_for(entry).items())
                        out.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", (
                            (1, "name", "टेस्ट्" if lang == "sa" else "டெஸ்ட்", "generated_transliteration"),
                            (1, "state", old if lang == "sa" else "தமிழ்", "generated_transliteration")))
                    archive = inputs / filename
                    gzip_file(sidecar, archive)
                    entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                                 uncompressedBytes=sidecar.stat().st_size)
                    offers.append(entry)
            write_json(inputs / "manifest.json", {"packs": bases})
            write_json(inputs / "IN.json", {"schemaVersion": 1, "countryCode": "IN", "packs": offers})
            candidate = root / "candidate"
            audit.run(inputs, candidate, "localized-names-in-v7")
            report = audit.run(inputs, candidate, "localized-names-in-v7", verify=True)
            self.assertEqual(report["fieldsReviewed"], 4)
            self.assertEqual(report["changedFields"], 1)
            self.assertEqual(report["unchangedTamilEntries"], 2)
            new = read_json(candidate / "IN.json")["packs"]
            self.assertEqual([e for e in new if e["language"] == "ta"],
                             [e for e in offers if e["language"] == "ta"])
            self.assertEqual({e["packId"]: e["version"] for e in new if e["language"] == "sa"},
                             {"CG": 2, "KA": 1})
            with gzip.open(candidate / "CG-sa-audit.tsv.gz", "rt", encoding="utf-8") as stream:
                reviewed = list(csv.DictReader(stream, delimiter="\t"))
            self.assertEqual(reviewed[1]["previous_sanskrit"], "छत्तीसगढप्रदेशः (छत्तीस्गढ्)")
            self.assertEqual(reviewed[1]["proposed_sanskrit"], "छत्तीसगढ़ः")
            self.assertIn("duplicate_alias", reviewed[1]["corrections"])
            with (candidate / "CG-sa-base-v1-names-v2.db.gz").open("ab") as stream:
                stream.write(b"corrupt")
            with self.assertRaisesRegex(ValueError, "size/digest"):
                audit.run(inputs, candidate, "localized-names-in-v7", verify=True)


if __name__ == "__main__":
    unittest.main()

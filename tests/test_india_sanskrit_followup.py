from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from check_india_names_publication import check_handoff
import sanskrit_name_policy as policy
from sanskrit_transliteration import decide
from stage_east_india_languages import PACKS
from stage_tamil_pilot import sha256, write_json


class QualifierAndOwnerTest(unittest.TestCase):
    def test_native_duplicate_and_distinguishing_qualifiers(self):
        for source, expected in (
            ("நல்லூர் (Nallur)", "नल्लूर्"),
            ("நல்லூர் (East)", "नल्लूर् (पूर्व)"),
            ("நல்லூர் (Temple)", "नल्लूर् (मन्दिरम्)"),
            ("நல்லூர் Temple", "नल्लूर् (मन्दिरम्)"),
            ("நல்லூர் (001)", "नल्लूर् (001)"),
            ("நல்லூர் (District)", "नल्लूर् (जनपदः)"),
            ("நல்லூர் (Nallur (East))", "नल्लूर् (पूर्व)"),
            ("நல்லூர் (Nallur Ward 4)", "नल्लूर् (प्रभागः 4)"),
        ):
            with self.subTest(source=source):
                self.assertEqual(decide(source, "TN").name, expected)
                self.assertEqual(decide(source, "TN", previous="नल्लूर्").name, expected)

    def test_ambiguous_qualifier_survives_and_is_flagged(self):
        for previous in (None, "नल्लूर्", "नल्लूर् (नल्लुर्)"):
            with self.subTest(previous=previous):
                result = decide("நல்லூர் (Nallur (Hilltop))", "TN", previous=previous)
                self.assertEqual(result.name, "नल्लूर् (हिल्ल्तोप्)")
                self.assertEqual(result.classification, policy.MANUAL)
        result = decide("વાડી (Patal)", "GJ", previous="वाडी")
        self.assertIn("पतल्", result.name)
        self.assertEqual(result.classification, policy.MANUAL)

    def test_mixed_prefix_and_numeric_suffix_are_preserved(self):
        result = decide("IFFCO કોલોની", "GJ", previous="आइ.एफ्.एफ्.सी.ओ आवासक्षेत्रम्")
        self.assertEqual(result.name, "आइ.एफ्.एफ्.सी.ओ आवासक्षेत्रम्")
        result = decide("நல்லூர் (Nallur 2)", "TN", previous="नल्लूर्")
        self.assertEqual(result.name, "नल्लूर् (2)")

    def test_exact_city_and_village_owners(self):
        city = {"id": 17, "latitude": 11.6645348, "longitude": 92.7390448,
                "place_type": "city", "district": "South Andaman"}
        village = {"id": 1128, "latitude": 23.3939714, "longitude": 87.110119,
                   "place_type": "village", "district": "Bankura", "sub_district": "Gangajalghati"}
        for code, name, owner, classification in (
            ("AN", "Sri Vijaya Puram", city, policy.ATTESTED),
            ("WB", "অমরকানন (Amarkanan)", village, policy.REVIEWED),
        ):
            with self.subTest(name=name):
                self.assertEqual(decide(name, code, row=owner).classification, classification)
                for mismatch in (None, {**owner, "id": 999}, {**owner, "latitude": 0},
                                 {**owner, "district": "Unrelated"},
                                 {**owner, "place_type": "administrative_boundary"}):
                    self.assertIsNone(policy.evidence_for(name, code, "name", mismatch))
        self.assertIsNone(policy.evidence_for("অমরকানন (Amarkanan)", "WB", "name",
                                             {**village, "sub_district": "Unrelated"}))

    def test_subdivision_and_district_have_independent_owners(self):
        tehsil = {"state": "Andaman and Nicobar Islands", "district": "South Andaman"}
        label = "Sri Vijaya Puram Tehsil"
        result = decide(label, "AN", field="sub_district", row=tehsil)
        self.assertEqual(result.classification, policy.REVIEWED)
        self.assertTrue(result.name.endswith(" उपजनपदः"))
        self.assertNotEqual(decide(label, "AN", field="sub_district",
                                   row={**tehsil, "district": "Nicobar"}).classification, policy.REVIEWED)
        self.assertIsNone(policy.evidence_for("Chennai", "TN", "district", {"state": "Karnataka"}))


class PublicationHandoffTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.base = self.root / "manifest.json"
        self.live = self.root / "live.json"
        self.revisions = self.root / "revisions"
        self.east = self.root / "east"
        self.revisions.mkdir()
        self.east.mkdir()
        self.base_sha = "a" * 64
        write_json(self.base, {"packs": [{"id": c, "version": 1, "sha256": self.base_sha}
                                        for c in ("AN", *PACKS)]})
        self.prior = {"schemaVersion": 1, "countryCode": "IN", "packs": [
            self.offer("AN", "ta", 1, "localized-names-in-v3"),
            self.offer("AN", "sa", 1, "localized-names-in-v3"),
        ]}
        write_json(self.live, self.prior)
        self.revision_doc = {**self.prior, "packs": [self.prior["packs"][0],
                             self.offer("AN", "sa", 2, "localized-names-in-v7", self.revisions)]}
        write_json(self.revisions / "IN.json", self.revision_doc)
        write_json(self.revisions / "review.json", self.review(
            self.revisions, "candidateCatalogSha256", priorCatalogSha256=sha256(self.live),
            candidateReleaseTag="localized-names-in-v7",
            packs=[{"packId": "AN", "candidateNamesVersion": 2, "previousNamesVersion": 1}],
        ))
        self.eastern_offers = [self.offer(c, lang, 1, "localized-names-in-v6", self.east)
                               for c in PACKS for lang in ("ta", "sa")]
        self.write_east(self.revision_doc, sha256(self.revisions / "IN.json"))

    def offer(self, code, lang, version, tag, staged=None):
        filename = f"{code}-{lang}-base-v1-names-v{version}.db.gz"
        entry = {"packId": code, "language": lang, "version": version, "basePackVersion": 1,
                 "basePackSha256": self.base_sha, "sha256": "b" * 64, "compressedBytes": 1,
                 "uncompressedBytes": 1, "downloadUrl":
                 f"https://github.com/actionanand/localtell-data/releases/download/{tag}/{filename}"}
        if staged:
            archive = staged / filename
            archive.write_bytes(filename.encode("ascii"))
            entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size)
        return entry

    def review(self, directory, candidate_key, **extra):
        return {candidate_key: sha256(directory / "IN.json"), "baseManifestSha256": sha256(self.base),
                "published": False, "reviewOnly": True, **extra}

    def write_east(self, parent, digest):
        write_json(self.east / "IN.json", {**parent, "packs": parent["packs"] + self.eastern_offers})
        write_json(self.east / "review.json", self.review(
            self.east, "candidateNamesManifestSha256", priorNamesManifestSha256=digest,
            releaseTag="localized-names-in-v6",
        ))

    def test_revision_then_east_preserves_existing_offers(self):
        self.assertEqual(len(check_handoff(self.base, self.live, self.revisions)), 1)
        self.live.write_bytes((self.revisions / "IN.json").read_bytes())
        self.assertEqual(len(check_handoff(self.base, self.live, self.east, revisions=self.revisions)), 8)
        self.live.write_bytes((self.east / "IN.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "drops live offers"):
            check_handoff(self.base, self.live, self.revisions)

    def test_earlier_east_candidate_cannot_roll_back_live_sanskrit(self):
        self.write_east(self.prior, sha256(self.live))
        self.live.write_bytes((self.revisions / "IN.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "Stale Eastern"):
            check_handoff(self.base, self.live, self.east, revisions=self.revisions)

    def test_east_rejects_tamil_or_sanskrit_mutation_even_with_correct_parent(self):
        self.live.write_bytes((self.revisions / "IN.json").read_bytes())
        for language in ("ta", "sa"):
            altered = deepcopy(self.revision_doc)
            next(e for e in altered["packs"] if e["language"] == language)["sha256"] = "d" * 64
            self.write_east(altered, sha256(self.live))
            with self.assertRaisesRegex(ValueError, "must preserve all prior offers"):
                check_handoff(self.base, self.live, self.east, revisions=self.revisions)


if __name__ == "__main__":
    unittest.main()

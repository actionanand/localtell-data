"""Publication safety checks for the Central India names release."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publish_central_india_languages as pub
from stage_tamil_pilot import sha256


class CentralPublicationTest(unittest.TestCase):
    def test_receipt_pins_candidate_and_coverage(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "IN.json"
            path.write_text("candidate", encoding="utf-8")
            review = {"candidateNamesManifestSha256": sha256(path),
                      "totalPlacesPerLanguage": 56944, "totalFieldsPerLanguage": 227765,
                      "missingPlaces": 0, "missingFields": 0,
                      "existingOffersUnchanged": True, "baseDatabasesModified": False}
            receipt = pub.receipt(review, path)
            self.assertEqual(receipt["verifiedCombinedArchives"], 32)
            self.assertFalse(receipt["catalogPublished"])
            with self.assertRaises(ValueError):
                pub.receipt({**review, "missingFields": 1}, path)
            path.write_text("modified", encoding="utf-8")
            with self.assertRaises(ValueError):
                pub.receipt(review, path)

    def test_live_catalog_change_stops_before_download(self):
        with patch.object(pub, "live_catalog", return_value={"changed": True}), \
             patch.object(pub, "download") as download:
            with self.assertRaises(ValueError):
                pub.check_live({}, Path("unused"))
            download.assert_not_called()

    def test_public_release_verification_rejects_draft(self):
        document = {"packs": [{"downloadUrl": "https://example.org/tag/test.db.gz"}]}
        with patch.object(pub, "release_info", return_value={"isDraft": True}), \
             patch.object(pub, "download") as download:
            with self.assertRaises(ValueError):
                pub.verify_groups(document, Path("unused"))
            download.assert_not_called()


if __name__ == "__main__":
    unittest.main()

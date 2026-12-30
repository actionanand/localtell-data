"""Combined catalog and safe draft-resume regression tests."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publish_west_and_revised_sanskrit as pub
import stage_west_india_languages as west
import stage_sanskrit_names_revision as south
from stage_tamil_pilot import sha256


class CombinedPublicationTest(unittest.TestCase):
    def manifests(self):
        bases = {code: {"id": code, "version": 1, "sha256": "a"*64}
                 for code in set(west.PACKS) | set(south.PACKS)}
        base = {"packs": list(bases.values())}
        def offer(code, lang, tag, version=1):
            entry = {**west.offer(bases[code], lang), "version": version,
                     "sha256": "b"*64, "compressedBytes": 1, "uncompressedBytes": 1}
            entry["downloadUrl"] = f"https://github.com/actionanand/localtell-data/releases/download/{tag}/{west.filename(entry)}"
            return entry
        old = {"schemaVersion": 1, "countryCode": "IN",
               "packs": [offer(c, l, "localized-names-in-v1" if l == "ta" else "localized-names-in-v2")
                         for c in south.PACKS for l in west.LANGUAGES]}
        western = {**old, "packs": old["packs"] + [offer(c, l, west.RELEASE_TAG)
                                                  for c in west.PACKS for l in west.LANGUAGES]}
        revised = {**old, "packs": [e if e["language"] == "ta" else
                   offer(e["packId"], "sa", south.RELEASE_TAG, 2) for e in old["packs"]]}
        return base, old, western, revised

    def test_merge_preserves_tamil_and_all_new_offers(self):
        base, old, western, revised = self.manifests()
        result = pub.combined_manifest(base, old, western, revised)
        self.assertEqual(result["packs"], revised["packs"] + western["packs"][14:])
        self.assertEqual(len(result["packs"]), 24)
        self.assertEqual(sum(e["language"] == "ta" for e in result["packs"]), 12)

    def test_reject_changed_old_tamil_or_missing_revision(self):
        base, old, western, revised = self.manifests()
        changed = deepcopy(revised)
        changed["packs"][0]["sha256"] = "c"*64
        with self.assertRaises(ValueError):
            pub.combined_manifest(base, old, western, changed)
        changed = deepcopy(revised)
        changed["packs"][1] = old["packs"][1]
        with self.assertRaises(ValueError):
            pub.combined_manifest(base, old, western, changed)

    def test_reject_extra_or_incomplete_public_release(self):
        _, _, western, _ = self.manifests()
        entry = deepcopy(western["packs"][-1])
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            asset = root / west.filename(entry)
            asset.write_bytes(b"x")
            entry["sha256"] = sha256(asset)
            for assets in ([], [{"name": "unexpected"}]):
                with patch.object(pub, "release_info", return_value={"isDraft": False, "assets": assets}), \
                     patch.object(pub, "gh") as gh:
                    with self.assertRaises(ValueError):
                        pub.prepare_release(west.RELEASE_TAG, [entry], root, root, "Test")
                    gh.assert_not_called()

    def test_partial_draft_uploads_only_missing_assets(self):
        _, _, western, _ = self.manifests()
        entries = deepcopy(western["packs"][-2:])
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for entry in entries:
                asset = root / west.filename(entry)
                asset.write_bytes(b"x")
                entry["sha256"] = sha256(asset)
            names = [west.filename(e) for e in entries]
            def download(_tag, directory, filenames):
                directory.mkdir()
                for n in filenames:
                    (directory / n).write_bytes((root / n).read_bytes())
            partial = {"isDraft": True, "assets": [{"name": names[0]}]}
            complete = {"isDraft": True, "assets": [{"name": name} for name in names]}
            with patch.object(pub, "release_info", side_effect=[partial, complete]), \
                 patch.object(pub, "download", side_effect=download), patch.object(pub, "gh") as gh:
                pub.prepare_release(west.RELEASE_TAG, entries, root, root, "Test")
                gh.assert_called_once_with("release", "upload", west.RELEASE_TAG, "--repo", pub.REPO, root / names[1])

    def test_existing_file_mismatch_rejected_before_upload(self):
        _, _, western, _ = self.manifests()
        entry = deepcopy(western["packs"][-1])
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            asset = root / west.filename(entry)
            asset.write_bytes(b"x")
            entry["sha256"] = sha256(asset)
            def download(_tag, directory, names):
                directory.mkdir()
                for n in names:
                    (directory / n).write_bytes(b"y")
            with patch.object(pub, "release_info", return_value={"isDraft": True, "assets": [{"name": asset.name}]}), \
                 patch.object(pub, "download", side_effect=download), patch.object(pub, "gh") as gh:
                with self.assertRaises(ValueError):
                    pub.prepare_release(west.RELEASE_TAG, [entry], root, root, "Test")
                gh.assert_not_called()


if __name__ == "__main__":
    unittest.main()

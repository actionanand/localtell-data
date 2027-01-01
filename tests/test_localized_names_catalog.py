"""Contract tests for optional localized names metadata; no live download needed."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_runtime_catalog import (
    LOCALIZED_MANIFEST_ROOT,
    TERRITORIAL_BASE_URL, TERRITORIAL_NAMES_URL, TERRITORIAL_FIELDS,
    validate_catalog,
    validate_catalog_language_manifests,
    validate_localized_names_manifest,
)


def example(country="IN", pack_id="TN", language="ta"):
    entry = {
        "packId": pack_id,
        "language": language,
        "version": 1,
        "basePackVersion": 7,
        "basePackSha256": "a" * 64,
        "downloadUrl": (
            f"https://github.com/actionanand/localtell-data/releases/download/"
            f"localized-names-{country.lower()}-v1/{pack_id}-{language}-base-v7-names-v1.db.gz"
        ),
        "sha256": "b" * 64,
        "compressedBytes": 1000,
        "uncompressedBytes": 4096,
    }
    doc = {"schemaVersion": 1, "countryCode": country, "packs": [entry]}
    base = {"schemaVersion": 3, "countryCode": country,
            "packs": [{"id": pack_id, "version": 7, "sha256": "a" * 64}]}
    return doc, base


class LocalizedNamesCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "catalog/countries.json").read_text(encoding="utf-8"))
        # Legacy fixtures exercise the original contract, even after optional activation.
        for item in self.catalog["countries"]:
            for field in TERRITORIAL_FIELDS:
                item.pop(field, None)

    def test_empty_manifest_and_legacy_projection(self):
        legacy = copy.deepcopy(self.catalog)
        for item in legacy["countries"]:
            item.pop("localizedNamesManifestUrl", None)
        self.assertEqual([item["countryCode"] for item in self.catalog["countries"] if item["enabled"]],
                         validate_catalog(legacy))
        self.assertEqual(validate_catalog(legacy), validate_catalog(self.catalog))
        # The original empty API is a test fixture, not a permanent assertion
        # about the live manifest. Future publications use --base-manifest.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "catalog/localized-names"
            folder.mkdir(parents=True)
            referenced = [item["countryCode"] for item in self.catalog["countries"]
                          if "localizedNamesManifestUrl" in item]
            for code in referenced:
                (folder / f"{code}.json").write_text(
                    json.dumps({"schemaVersion": 1, "countryCode": code, "packs": []}), encoding="utf-8")
            self.assertEqual(dict.fromkeys(referenced, 0), validate_catalog_language_manifests(self.catalog, root))

    def test_territorial_pair_is_strict_and_india_only(self):
        catalog = copy.deepcopy(self.catalog)
        india = catalog["countries"][0]
        india[TERRITORIAL_FIELDS[0]] = TERRITORIAL_BASE_URL
        india[TERRITORIAL_FIELDS[1]] = TERRITORIAL_NAMES_URL
        self.assertEqual(validate_catalog(self.catalog), validate_catalog(catalog))
        for key in TERRITORIAL_FIELDS:
            bad = copy.deepcopy(catalog)
            bad["countries"][0].pop(key)
            with self.assertRaises(ValueError):
                validate_catalog(bad)
        bad = copy.deepcopy(catalog)
        for key in TERRITORIAL_FIELDS:
            bad["countries"][1][key] = bad["countries"][0].pop(key)
        with self.assertRaises(ValueError):
            validate_catalog(bad)
        # IN-territorial-v1 is the CLI input key, never a country code.
        bad = copy.deepcopy(self.catalog)
        fake = copy.deepcopy(bad["countries"][0])
        fake.update(countryCode="IN-territorial-v1", countryName="Invalid", layout="flat",
                    manifestUrl=TERRITORIAL_BASE_URL.replace("manifest.json", "manifest-IN-territorial-v1.json"),
                    localizedNamesManifestUrl=TERRITORIAL_NAMES_URL)
        bad["countries"].append(fake)
        with self.assertRaises(ValueError):
            validate_catalog(bad)
        doc, base = example()
        row = doc["packs"][0]
        row["downloadUrl"] = row["downloadUrl"].replace("localized-names-in-v1", "cell-data-v3-territorial-v1").replace("-base-v", "-territorial-base-v")
        self.assertEqual(1, validate_localized_names_manifest(doc, "IN", base))
        for suffix in ("?x=1", "#x", "/"):
            bad = copy.deepcopy(doc)
            bad["packs"][0]["downloadUrl"] += suffix
            with self.assertRaises(ValueError):
                validate_localized_names_manifest(bad, "IN", base)
        doc["countryCode"] = "LK"
        base["countryCode"] = "LK"
        with self.assertRaises(ValueError):
            validate_localized_names_manifest(doc, "LK", base)

    def test_soi_pair_and_archive_are_strict(self):
        catalog = copy.deepcopy(self.catalog)
        india = catalog["countries"][0]
        india[TERRITORIAL_FIELDS[0]] = "https://github.com/actionanand/localtell-data/releases/download/cell-data-v3-border-soi-v1/manifest.json"
        india[TERRITORIAL_FIELDS[1]] = "https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/IN-soi-v1.json"
        self.assertEqual(validate_catalog(self.catalog), validate_catalog(catalog))
        india[TERRITORIAL_FIELDS[1]] = TERRITORIAL_NAMES_URL
        with self.assertRaises(ValueError):
            validate_catalog(catalog)
        doc, base = example()
        row = doc["packs"][0]
        row["downloadUrl"] = row["downloadUrl"].replace("localized-names-in-v1", "localized-names-in-border-soi-v1")
        self.assertEqual(1, validate_localized_names_manifest(doc, "IN", base))
        row["downloadUrl"] += "?x=1"
        with self.assertRaises(ValueError):
            validate_localized_names_manifest(doc, "IN", base)

    def test_country_pointer_exactly_bound_to_country(self):
        for wrong in (None, "", LOCALIZED_MANIFEST_ROOT + "LK.json",
                      LOCALIZED_MANIFEST_ROOT + "IN.json?x=1",
                      "https://evil.example/IN.json",
                      LOCALIZED_MANIFEST_ROOT + "../IN.json"):
            with self.subTest(wrong=wrong):
                bad = copy.deepcopy(self.catalog)
                bad["countries"][0]["localizedNamesManifestUrl"] = wrong
                with self.assertRaises(ValueError):
                    validate_catalog(bad)

    def test_any_existing_or_future_country_can_use_names_manifest(self):
        for country, pack_id in (("IN", "TN"), ("LK", "LK-1"), ("NP", "NP-3"), ("ZZ", "ZZ-1")):
            for lang in ("ta", "sa"):
                with self.subTest(country=country, language=lang):
                    doc, base = example(country, pack_id, lang)
                    self.assertEqual(1, validate_localized_names_manifest(doc, country, base))

    def test_reference_file_must_exist_and_match_country(self):
        catalog = copy.deepcopy(self.catalog)
        catalog["countries"][1]["localizedNamesManifestUrl"] = LOCALIZED_MANIFEST_ROOT + "LK.json"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "catalog/localized-names"
            folder.mkdir(parents=True)
            (folder / "IN.json").write_text('{"schemaVersion":1,"countryCode":"IN","packs":[]}')
            with self.assertRaises(ValueError):
                validate_catalog_language_manifests(catalog, root)
            (folder / "LK.json").write_text('{"schemaVersion":1,"countryCode":"IN","packs":[]}')
            with self.assertRaises(ValueError):
                validate_catalog_language_manifests(catalog, root)
            (folder / "LK.json").write_text('{"schemaVersion":1,"countryCode":"LK","packs":[]}')
            self.assertEqual({"IN": 0, "LK": 0}, validate_catalog_language_manifests(catalog, root))

    def test_nonempty_manifest_requires_exact_base_identity(self):
        doc, base = example()
        with self.assertRaises(ValueError):
            validate_localized_names_manifest(doc, "IN")
        for field, value in (("version", 8), ("sha256", "c" * 64), ("id", "KA")):
            bad_base = copy.deepcopy(base)
            bad_base["packs"][0][field] = value
            with self.assertRaises(ValueError):
                validate_localized_names_manifest(doc, "IN", bad_base)
        bad_base = copy.deepcopy(base)
        bad_base["countryCode"] = "LK"
        with self.assertRaises(ValueError):
            validate_localized_names_manifest(doc, "IN", bad_base)
        # Legacy India manifests do not require countryCode at the root.
        base.pop("countryCode")
        self.assertEqual(1, validate_localized_names_manifest(doc, "IN", base))

    def test_reject_invalid_manifest_root(self):
        doc, base = example()
        for change in ({"schemaVersion": 2}, {"schemaVersion": True}, {"countryCode": "LK"},
                       {"packs": {}}, {"packs": [None]}, {"packs": [{}] * 1001}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    validate_localized_names_manifest({**doc, **change}, "IN", base)

    def test_reject_invalid_entry_fields(self):
        doc, base = example()
        for field, value in (
            ("version", True), ("version", 0), ("version", 2**63),
            ("basePackVersion", 8), ("basePackSha256", "c" * 64),
            ("sha256", "not-a-digest"), ("sha256", "A" * 64),
            ("compressedBytes", -1), ("uncompressedBytes", 1.5),
            ("language", "en"), ("language", "xx"), ("packId", "../TN"),
            ("downloadUrl", "https://evil.example/TN.db.gz"),
            ("downloadUrl", doc["packs"][0]["downloadUrl"] + "?redirect=1"),
            ("downloadUrl", doc["packs"][0]["downloadUrl"].replace("base-v7", "base-v8")),
            ("downloadUrl", doc["packs"][0]["downloadUrl"].replace("localized-names-in", "localized-names-lk")),
        ):
            with self.subTest(field=field, value=value):
                bad = copy.deepcopy(doc)
                bad["packs"][0][field] = value
                with self.assertRaises(ValueError):
                    validate_localized_names_manifest(bad, "IN", base)

    def test_unique_pack_language_identity(self):
        doc, base = example()
        doc["packs"].append(copy.deepcopy(doc["packs"][0]))
        with self.assertRaises(ValueError):
            validate_localized_names_manifest(doc, "IN", base)
        doc["packs"][1] = example(language="sa")[0]["packs"][0]
        self.assertEqual(2, validate_localized_names_manifest(doc, "IN", base))


if __name__ == "__main__":
    unittest.main()

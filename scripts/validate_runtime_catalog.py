"""Validate static runtime country sources, coverage and translations before publishing."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
LOCALIZED_MANIFEST_LIMIT = 512 * 1024
LOCALIZED_ENTRY_LIMIT = 1000
LOCALIZED_LANGUAGES = frozenset(("ta", "sa"))
MAX_SIGNED_LONG = 2**63 - 1
PACK_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
SHA256 = re.compile(r"[0-9a-f]{64}")
LOCALIZED_MANIFEST_ROOT = "https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/"
TERRITORIAL_BASE_URL = "https://github.com/actionanand/localtell-data/releases/download/cell-data-v3-territorial-v1/manifest.json"
TERRITORIAL_NAMES_URL = LOCALIZED_MANIFEST_ROOT + "IN-territorial-v1.json"
SOI_BASE_URL = "https://github.com/actionanand/localtell-data/releases/download/cell-data-v3-border-soi-v1/manifest.json"
SOI_NAMES_URL = LOCALIZED_MANIFEST_ROOT + "IN-soi-v1.json"
TERRITORIAL_FIELDS = ("indiaTerritorialManifestUrl", "indiaTerritorialLocalizedNamesManifestUrl")



def validate_catalog(doc):
    if type(doc.get("schemaVersion")) is not int or doc["schemaVersion"] != 1:
        raise ValueError("unsupported schemaVersion")
    entries = doc.get("countries")
    if not isinstance(entries, list) or not 1 <= len(entries) <= 250:
        raise ValueError("invalid country count")
    codes, urls = set(), set()
    for item in entries:
        code, name, kind, layout, url, enabled = (
            item[key] for key in ("countryCode", "countryName", "packType", "layout", "manifestUrl", "enabled")
        )
        if not re.fullmatch(r"[A-Z]{2}", code) or code in codes:
            raise ValueError(f"invalid or duplicate country: {code}")
        if not name.strip() or len(name.strip()) > 100 or any(ord(ch) < 32 or 127 <= ord(ch) <= 159 for ch in name):
            raise ValueError(f"invalid country name: {code}")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", kind) or type(enabled) is not bool:
            raise ValueError(f"invalid pack type or enabled flag: {code}")
        manifest = "manifest.json" if code == "IN" else f"manifest-{code}.json"
        parts = urlsplit(url)
        if (parts.scheme != "https" or parts.netloc != "github.com" or parts.query or parts.fragment
                or not re.fullmatch(r"/actionanand/localtell-data/releases/download/[A-Za-z0-9][A-Za-z0-9._-]{0,100}/" + re.escape(manifest), parts.path)
                or url in urls or "?" in url or "#" in url):
            raise ValueError(f"untrusted or duplicate manifest URL: {code}")
        if "localizedNamesManifestUrl" in item:
            expected = f"{LOCALIZED_MANIFEST_ROOT}{code}.json"
            if item["localizedNamesManifestUrl"] != expected:
                raise ValueError(f"untrusted localized names manifest URL: {code}")
        if any(field in item for field in TERRITORIAL_FIELDS):
            if (code != "IN" or (item.get(TERRITORIAL_FIELDS[0]), item.get(TERRITORIAL_FIELDS[1])) not in ((TERRITORIAL_BASE_URL, TERRITORIAL_NAMES_URL), (SOI_BASE_URL, SOI_NAMES_URL))
                    or "localizedNamesManifestUrl" not in item):
                raise ValueError(f"invalid territorial manifest pair: {code}")
        if code == "IN":
            if not enabled or name.strip() != "India" or kind != "state_ut" or layout != "regions":
                raise ValueError("India must remain enabled and regional")
        elif layout != "flat":
            raise ValueError(f"only India supports regions: {code}")
        codes.add(code)
        urls.add(url)
    if "IN" not in codes:
        raise ValueError("India source is required")
    return [item["countryCode"] for item in entries if item["enabled"]]


def _positive_long(value):
    return type(value) is int and 1 <= value <= MAX_SIGNED_LONG


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def validate_localized_names_manifest(doc, country_code, base_manifest=None):
    """Check a country-scoped names-only manifest; nonempty data needs a verified base manifest.

    The caller supplies the exact published/staged base manifest to bind names to a
    specific geographic archive. This does not validate the future SQLite assets.
    """
    if (not isinstance(doc, dict) or type(doc.get("schemaVersion")) is not int
            or doc["schemaVersion"] != 1):
        raise ValueError("unsupported localized names schemaVersion")
    if not _matches(re.compile(r"[A-Z]{2}"), country_code) or doc.get("countryCode") != country_code:
        raise ValueError("localized names country mismatch")
    packs = doc.get("packs")
    if not isinstance(packs, list) or len(packs) > LOCALIZED_ENTRY_LIMIT:
        raise ValueError("invalid localized names pack count")
    if not packs:
        return 0
    if not isinstance(base_manifest, dict) or not isinstance(base_manifest.get("packs"), list):
        raise ValueError(f"verified base manifest required for nonempty localized names: {country_code}")
    if base_manifest.get("countryCode", "IN") != country_code:
        raise ValueError("base manifest country mismatch")
    bases = {}
    for base in base_manifest["packs"]:
        if not isinstance(base, dict) or not _matches(PACK_ID, base.get("id")) or base["id"] in bases:
            raise ValueError("invalid or duplicate base pack ID")
        if not _positive_long(base.get("version")) or not _matches(SHA256, base.get("sha256")):
            raise ValueError("invalid base pack version or digest")
        bases[base["id"]] = base
    identities, urls = set(), set()
    for item in packs:
        if not isinstance(item, dict):
            raise ValueError("invalid localized names entry")
        pack_id = item.get("packId")
        language = item.get("language")
        if not _matches(PACK_ID, pack_id) or not isinstance(language, str) or language not in LOCALIZED_LANGUAGES:
            raise ValueError("invalid localized names pack ID or language")
        identity = (pack_id, language)
        if identity in identities:
            raise ValueError("duplicate localized names pack and language")
        identities.add(identity)
        for field in ("version", "basePackVersion", "compressedBytes", "uncompressedBytes"):
            if not _positive_long(item.get(field)):
                raise ValueError(f"invalid localized names {field}: {identity}")
        for field in ("basePackSha256", "sha256"):
            if not _matches(SHA256, item.get(field)):
                raise ValueError(f"invalid localized names {field}: {identity}")
        base = bases.get(pack_id)
        if base is None or (base["version"], base["sha256"]) != (item["basePackVersion"], item["basePackSha256"]):
            raise ValueError(f"localized names base identity mismatch: {identity}")
        url = item.get("downloadUrl")
        filename = f"{pack_id}-{language}-base-v{item['basePackVersion']}-names-v{item['version']}.db.gz"
        pattern = (r"https://github\.com/actionanand/localtell-data/releases/download/"
                   + re.escape(f"localized-names-{country_code.lower()}-v")
                   + r"[1-9][0-9]{0,18}/" + re.escape(filename))
        territorial_pattern = (r"https://github\.com/actionanand/localtell-data/releases/download/"
                               + r"cell-data-v3-territorial-v[1-9][0-9]{0,18}/"
                               + re.escape(f"{pack_id}-{language}-territorial-base-v{item['basePackVersion']}-names-v{item['version']}.db.gz"))
        trusted = isinstance(url, str) and (re.fullmatch(pattern, url) or
                   (country_code == "IN" and (re.fullmatch(territorial_pattern, url) or url == "https://github.com/actionanand/localtell-data/releases/download/localized-names-in-border-soi-v1/" + filename)))
        if not trusted or url in urls:
            raise ValueError(f"untrusted or duplicate localized names download URL: {identity}")
        urls.add(url)
    return len(packs)


def validate_catalog_language_manifests(doc, root, base_manifests=None):
    """Validate referenced local JSON documents, even for disabled countries."""
    validate_catalog(doc)
    base_manifests = base_manifests or {}
    counts = {}
    for item in doc["countries"]:
        if "localizedNamesManifestUrl" not in item:
            continue
        code = item["countryCode"]
        path = root / "catalog/localized-names" / f"{code}.json"
        if not path.is_file() or path.stat().st_size > LOCALIZED_MANIFEST_LIMIT:
            raise ValueError(f"missing or oversized localized names manifest: {code}")
        counts[code] = validate_localized_names_manifest(
            json.loads(path.read_text(encoding="utf-8")), code, base_manifests.get(code))
    if any(TERRITORIAL_FIELDS[0] in item for item in doc["countries"]):
        india = next(item for item in doc["countries"] if item["countryCode"] == "IN")
        code = "IN-soi-v1" if india[TERRITORIAL_FIELDS[1]] == SOI_NAMES_URL else "IN-territorial-v1"
        path = root / "catalog/localized-names" / f"{code}.json"
        if not path.is_file() or path.stat().st_size > LOCALIZED_MANIFEST_LIMIT:
            raise ValueError("missing or oversized territorial localized names manifest")
        territorial_base = base_manifests.get(code)
        count = validate_localized_names_manifest(json.loads(path.read_text(encoding="utf-8")), "IN", territorial_base)
        if count != 72 or len(territorial_base["packs"]) != 36:
            raise ValueError("territorial manifest requires exact 36 x 2 language coverage")
        counts[code] = count
    return counts


def validate_localized_text(doc, field, limit):
    localized = doc.get(field)
    if not isinstance(localized, dict):
        raise ValueError(f"missing localized {field}")
    for language in ("en", "ta", "sa"):
        value = localized.get(language)
        if not isinstance(value, str) or not value.strip() or len(value.encode("utf-16-le")) // 2 > limit:
            raise ValueError(f"missing or invalid {field}/{language}")


def validate_announcement_translations(doc):
    if not isinstance(doc, dict) or type(doc.get("schemaVersion")) is not int or doc["schemaVersion"] != 1:
        raise ValueError("unsupported announcement schemaVersion")
    if not isinstance(doc.get("announcements"), list):
        raise ValueError("missing announcements")
    for item in doc["announcements"]:
        if not isinstance(item, dict) or type(item.get("enabled")) is not bool:
            raise ValueError("invalid announcement")
        if item["enabled"]:
            validate_localized_text(item, "title", 120)
            validate_localized_text(item, "message", 600)


def validate_coverage(doc):
    if not isinstance(doc, dict) or type(doc.get("schemaVersion")) is not int or doc["schemaVersion"] != 1:
        raise ValueError("unsupported coverage schemaVersion")
    if type(doc.get("enabled")) is not bool:
        raise ValueError("invalid coverage enabled flag")
    if not doc["enabled"]:
        return
    validate_localized_text(doc, "title", 120)
    validate_localized_text(doc, "message", 1200)
    email = doc.get("contactEmail")
    if email is not None and email != "" and (
        not isinstance(email, str) or len(email) > 254
        or not re.fullmatch(r"[A-Za-z0-9._+\-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}", email)
    ):
        raise ValueError("invalid optional coverage email")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-manifest", metavar="CC=PATH", action="append", default=[],
                        help="verified base manifest for a country with published localized packs; repeat as needed")
    parser.add_argument("--catalog", choices=("countries.json", "countries-soi-v1.json"), default="countries.json")
    args = parser.parse_args()
    bases = {}
    for spec in args.base_manifest:
        code, sep, filename = spec.partition("=")
        if not sep or (not re.fullmatch(r"[A-Z]{2}", code) and code not in ("IN-territorial-v1", "IN-soi-v1")) or code in bases or not filename:
            parser.error("use a unique --base-manifest CC=PATH for each country")
        bases[code] = json.loads(Path(filename).read_text(encoding="utf-8"))
    path = ROOT / "catalog" / args.catalog
    if path.stat().st_size > 64 * 1024:
        raise ValueError("catalog exceeds client limit")
    doc = json.loads(path.read_text(encoding="utf-8"))
    enabled = validate_catalog(doc)
    print("Valid country catalog; enabled:", ", ".join(enabled))
    for code, count in validate_catalog_language_manifests(doc, ROOT, bases).items():
        print(f"Valid localized names manifest: {code} ({count} published language packs)")
    coverage = ROOT / "coverage/info.json"
    if coverage.stat().st_size > 64 * 1024:
        raise ValueError("coverage exceeds client limit")
    validate_coverage(json.loads(coverage.read_text(encoding="utf-8")))
    print("Valid coverage information (en, ta, sa)")
    announcements = ROOT / "announcements/home.json"
    if announcements.stat().st_size > 64 * 1024:
        raise ValueError("announcements exceed client limit")
    validate_announcement_translations(json.loads(announcements.read_text(encoding="utf-8")))
    print("Valid enabled announcement translations (en, ta, sa)")


if __name__ == "__main__":
    main()

"""Validate static runtime country sources, coverage and translations before publishing."""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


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
    path = ROOT / "catalog/countries.json"
    if path.stat().st_size > 64 * 1024:
        raise ValueError("catalog exceeds client limit")
    enabled = validate_catalog(json.loads(path.read_text(encoding="utf-8")))
    print("Valid country catalog; enabled:", ", ".join(enabled))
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

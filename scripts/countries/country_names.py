"""Source-backed geographic naming; no translation or invented spellings."""
import hashlib
import json
import re
import unicodedata
from collections import Counter

POLICY_VERSION = "osm-latin-v1"
DEFAULT_KEYS = ("name:en", "int_name", "name", "official_name:en", "name:latin", "alt_name:en")
REVIEW_KEYS = DEFAULT_KEYS + ("official_name", "alt_name", "short_name", "loc_name", "name:ne", "name:rom", "name:en-Latn")
FIELDS = ("name", "sub_district", "district", "state")


def is_latin(value):
    if not isinstance(value, str) or not value.strip():
        return False
    value = unicodedata.normalize("NFC", value)
    if any(ch.isdecimal() and ch not in "0123456789" for ch in value):
        return False
    letters = [ch for ch in value if ch.isalpha()]
    return bool(letters) and all("LATIN" in unicodedata.name(ch, "") for ch in letters) and not any(
        unicodedata.category(ch).startswith("M") and not unicodedata.name(ch, "").startswith("COMBINING ")
        for ch in value
    )


def enabled_policy(config):
    return config.get("naming", {}).get("requireLatin") is True


def policy_hash(config):
    if not enabled_policy(config):
        return None
    return hashlib.sha256(json.dumps(
        [POLICY_VERSION, config["naming"]], sort_keys=True, ensure_ascii=False
    ).encode("utf-8")).hexdigest()


def validate_config(config):
    naming = config.get("naming", {})
    for kind in ("administrative", "settlement"):
        keys = naming.get(kind)
        if not isinstance(keys, list) or not keys or any(key not in DEFAULT_KEYS for key in keys):
            raise ValueError("invalid geographic naming source tag priority")
    overrides = naming.get("reviewedOverrides", {})
    if not isinstance(overrides, dict):
        raise ValueError("reviewedOverrides must be an object")
    for identity, entry in overrides.items():
        if (not re.fullmatch(r"(node|way|relation):[1-9][0-9]*", identity)
                or not isinstance(entry, dict)
                or entry.get("sourceTag") not in REVIEW_KEYS
                or not is_latin(entry.get("name"))):
            raise ValueError(f"invalid source-backed naming override: {identity}")


def choose(tags, keys):
    """Reject mixed or non-Latin names; preserve unresolved source text for review."""
    candidates = {key: value for key in REVIEW_KEYS if (value := tags.get(key))}
    for key in keys:
        value = candidates.get(key)
        if is_latin(value) and ";" not in value:
            return value.strip(), key, candidates
    original = candidates.get("name") or next((candidates[key] for key in DEFAULT_KEYS if key in candidates), None)
    return original, "unresolved", candidates


def apply_override(feature, identity, config):
    override = config.get("naming", {}).get("reviewedOverrides", {}).get(identity)
    if override is None:
        return
    original = feature["name_candidates"].get(override["sourceTag"], "")
    value = override["name"]
    # A reviewed existing complete name or contiguous source fragment, not a translation.
    if not is_latin(value) or value not in original or ";" in value:
        raise ValueError(f"reviewed name absent from pinned source: {identity}")
    feature["name"] = value
    feature["name_source"] = "reviewed:" + override["sourceTag"]


def write_report(output, pack, config, features):
    counts = Counter()
    unresolved = []
    for feature in features:
        source = feature.get("name_source", "unresolved")
        if not is_latin(feature.get("name")) or source == "unresolved":
            counts["unresolved"] += 1
            unresolved.append({
                "osmType": feature.get("osm_type"), "osmId": feature.get("osm_id"),
                "placeType": feature["place_type"], "adminLevel": feature.get("admin_level"),
                "name": feature.get("name"), "coordinates": feature.get("point"),
                "district": feature.get("review_district"),
                "sourceTags": feature.get("name_candidates", {}),
            })
        else:
            counts[source] += 1
    report = {"packId": pack["id"], "sourceSha256": config["sourceSha256"],
              "namingPolicy": policy_hash(config), "total": len(features),
              "counts": dict(sorted(counts.items())), "unresolved": unresolved}
    path = output.parent / f"naming-review-{pack['id']}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Naming {pack['id']}: {dict(counts)}; report={path}", flush=True)


def validate_db_names(db, expected_policy):
    meta = dict(db.execute("SELECT key,value FROM pack_meta"))
    if meta.get("naming_policy") != expected_policy:
        raise ValueError("stale or missing naming policy; rebuild the database")
    counts = Counter()
    for row in db.execute("SELECT name,sub_district,district,state FROM place"):
        for field, value in zip(FIELDS, row):
            if (field == "name" or value is not None) and (not is_latin(value) or ";" in value):
                counts[field] += 1
    if counts:
        raise ValueError(f"unresolved geographic names: {dict(counts)}; review naming-review pack JSON")

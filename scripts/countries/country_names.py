"""Source-backed names and explicitly reviewed bilingual Nepal fallbacks."""
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter

POLICY_VERSION = "osm-latin-bilingual-v2"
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


def bilingual_label(entry):
    return f"{entry['latinName']} ({entry['originalName']})"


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
    bilingual = naming.get("bilingualOverrides", {})
    if not isinstance(bilingual, dict) or (bilingual and config.get("countryCode") != "NP"):
        raise ValueError("bilingual overrides are currently Nepal-only")
    for identity, entry in bilingual.items():
        if (not re.fullmatch(r"(node|way|relation):[1-9][0-9]*", identity)
                or identity in overrides or not isinstance(entry, dict)
                or not is_latin(entry.get("latinName")) or ";" in entry["latinName"]
                or not isinstance(entry.get("originalName"), str)
                or is_latin(entry["originalName"]) or not any(c.isalpha() for c in entry["originalName"])
                or entry.get("packId") not in config.get("requiredPackIds", [])
                or entry.get("placeType") not in {"city", "town", "village", "hamlet", "locality", "suburb", "neighbourhood"}
                or entry.get("method") not in {"ai-romanization", "source-supported"}):
            raise ValueError(f"invalid bilingual naming override: {identity}")
        coords = entry.get("coordinates")
        if (not isinstance(coords, list) or len(coords) != 2
                or not all(isinstance(n, (int, float)) and math.isfinite(n) for n in coords)
                or not (-90 <= coords[0] <= 90 and -180 <= coords[1] <= 180)):
            raise ValueError(f"invalid bilingual coordinates: {identity}")
        if entry["method"] == "source-supported" and not isinstance(entry.get("evidence"), dict):
            raise ValueError(f"missing source evidence: {identity}")

    exclusions = naming.get("excludedNonNames", {})
    if not isinstance(exclusions, dict) or (exclusions and config.get("countryCode") != "NP"):
        raise ValueError("non-name exclusions are currently Nepal-only")
    for identity, entry in exclusions.items():
        if (not re.fullmatch(r"node:[1-9][0-9]*", identity)
                or identity in overrides or identity in bilingual or not isinstance(entry, dict)
                or not isinstance(entry.get("originalName"), str)
                or not re.fullmatch(r"[?0-9]+", entry["originalName"])
                or entry.get("placeType") != "locality"
                or entry.get("packId") not in config.get("requiredPackIds", [])
                or not is_latin(entry.get("district")) or not entry.get("reason")):
            raise ValueError(f"invalid non-name exclusion: {identity}")
        coords = entry.get("coordinates")
        if (not isinstance(coords, list) or len(coords) != 2
                or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in coords)
                or not (-90 <= coords[0] <= 90 and -180 <= coords[1] <= 180)):
            raise ValueError(f"invalid non-name exclusion coordinates: {identity}")


def exclude_non_names(features, pack, config):
    """Retain only reviewed, exact non-name exceptions; fail closed on source drift."""
    exclusions = config.get("naming", {}).get("excludedNonNames", {})
    expected = {identity for identity, entry in exclusions.items() if entry["packId"] == pack["id"]}
    retained, excluded, seen = [], [], set()
    for feature in features:
        identity = f"{feature.get('osm_type')}:{feature.get('osm_id')}"
        entry = exclusions.get(identity)
        if entry is None:
            retained.append(feature)
            continue
        point = feature.get("point")
        if (identity not in expected or identity in seen
                or feature.get("place_type") != entry["placeType"]
                or feature.get("name_source") != "unresolved"
                or feature.get("name") != entry["originalName"]
                or feature.get("name_candidates", {}).get("name") != entry["originalName"]
                or not point or any(abs(a-b) > 1e-7 for a,b in zip(point, entry["coordinates"]))):
            raise ValueError(f"non-name exclusion no longer matches source or pack: {identity}")
        seen.add(identity)
        excluded.append({"osmType": feature["osm_type"], "osmId": feature["osm_id"], **entry})
    if seen != expected:
        raise ValueError(f"missing reviewed non-name exclusions in {pack['id']}: {sorted(expected-seen)}")
    return retained, excluded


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
        entry = config.get("naming", {}).get("bilingualOverrides", {}).get(identity)
        if entry is None:
            return
        if (feature.get("name_source") != "unresolved"
                or feature.get("name") != entry["originalName"]
                or feature.get("name_candidates", {}).get("name") != entry["originalName"]
                or feature.get("place_type") != entry["placeType"]):
            raise ValueError(f"bilingual fallback no longer matches unresolved source: {identity}")
        feature["name"] = bilingual_label(entry)
        feature["name_source"] = "reviewed:bilingual:" + entry["method"]
        return
    original = feature["name_candidates"].get(override["sourceTag"], "")
    value = override["name"]
    # A reviewed existing complete name or contiguous source fragment, not a translation.
    if not is_latin(value) or value not in original or ";" in value:
        raise ValueError(f"reviewed name absent from pinned source: {identity}")
    feature["name"] = value
    feature["name_source"] = "reviewed:" + override["sourceTag"]


def write_report(output, pack, config, features, excluded=()):
    counts = Counter()
    unresolved = []
    bilingual = []
    for feature in features:
        source = feature.get("name_source", "unresolved")
        if source.startswith("reviewed:bilingual:"):
            counts[source] += 1
            bilingual.append({"osmType": feature.get("osm_type"), "osmId": feature.get("osm_id"),
                              "name": feature["name"], "coordinates": feature.get("point"), "method": source})
        elif not is_latin(feature.get("name")) or source == "unresolved":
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
              "counts": dict(sorted(counts.items())), "unresolved": unresolved, "bilingual": bilingual, "excludedNonNames": list(excluded)}
    if config.get("reviewedIslandLocalities"):
        report["reviewedIslandLocalities"] = [
            {"osmType": f["osm_type"], "osmId": f["osm_id"], "sourceType": f["source_place_type"],
             "name": f["name"], "source": f["name_source"], "coordinates": f["point"]}
            for f in features if f.get("source_place_type")]
    path = output.parent / f"naming-review-{pack['id']}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Naming {pack['id']}: {dict(counts)}; report={path}", flush=True)


def validate_db_names(db, expected_policy, config=None):
    meta = dict(db.execute("SELECT key,value FROM pack_meta"))
    if meta.get("naming_policy") != expected_policy:
        raise ValueError("stale or missing naming policy; rebuild the database")
    if config is not None and policy_hash(config) != expected_policy:
        raise ValueError("naming policy and config differ")
    approved = {
        identity: entry for identity, entry in (config or {}).get("naming", {}).get("bilingualOverrides", {}).items()
        if entry["packId"] == meta.get("pack_id")
    }
    by_label = {}
    for identity, entry in approved.items():
        by_label.setdefault(bilingual_label(entry), []).append((identity, entry))
    seen = Counter()
    counts = Counter()
    query = "SELECT name,sub_district,district,state"
    if approved:
        query += ",place_type,latitude,longitude,state_code"
    for row in db.execute(query + " FROM place"):
        for field, value in zip(FIELDS, row):
            if (field != "name" and value is None) or (is_latin(value) and ";" not in value):
                continue
            if field == "name" and value in by_label and approved:
                kind, lat, lon, state = row[4:]
                matching = [identity for identity, entry in by_label[value]
                            if entry["placeType"] == kind and lat is not None and lon is not None
                            and state == entry["packId"]
                            and abs(lat - entry["coordinates"][0]) <= 1e-7
                            and abs(lon - entry["coordinates"][1]) <= 1e-7]
                if len(matching) == 1:
                    seen[matching[0]] += 1
                    continue
            counts[field] += 1
    if counts:
        raise ValueError(f"unresolved geographic names: {dict(counts)}; review naming-review pack JSON")
    if any(seen[identity] != 1 for identity in approved):
        raise ValueError("missing or duplicate approved bilingual names; review source identity and coordinates")

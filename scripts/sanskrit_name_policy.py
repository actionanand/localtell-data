"""Shared evidence, alias, and orthography rules for Sanskrit display names."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata as ud

ATTESTED = "Attested Sanskrit name"
REVIEWED = "Reviewed phonetic transliteration"
GENERATED = "Generated phonetic transliteration"
MANUAL = "Requires manual review"
SOURCE_KIND = {
    ATTESTED: "verified_name",
    REVIEWED: "reviewed_transliteration",
    GENERATED: "generated_transliteration",
    MANUAL: "generated_transliteration",
}
EVIDENCE = Path(__file__).resolve().parents[1] / "config/india-sanskrit-names.json"
SCRIPT_MAP = str.maketrans({"़": "", "ऴ": "ळ", "ऱ": "र", "ऩ": "न",
                            "ऑ": "ओ", "ऍ": "ए", "ॉ": "ो", "ॅ": "े",
                            "ऎ": "ए", "ऒ": "ओ", "ॆ": "े", "ॊ": "ो"})
TERMS = {
    "district": "जनपदः", "subdistrict": "उपजनपदः", "taluk": "उपजनपदः",
    "taluka": "उपजनपदः", "tehsil": "उपजनपदः", "tahsil": "उपजनपदः",
    "tahsīl": "उपजनपदः", "mandal": "उपजनपदः",
    "village": "ग्रामः", "town": "नगरम्", "city": "नगरम्",
    "colony": "आवासक्षेत्रम्", "layout": "आवासक्षेत्रम्",
    "sector": "विभागः", "block": "खण्डः", "ward": "प्रभागः",
    "road": "मार्गः", "street": "वीथी", "camp": "शिबिरम्",
    "urban": "नगरक्षेत्रम्", "rural": "ग्रामक्षेत्रम्",
    "railway": "रेलमार्गः", "market": "आपणः", "park": "उद्यानम्",
    "island": "द्वीपः", "islands": "द्वीपसमूहः", "bay": "उपसागरः",
    "beach": "समुद्रतटः", "fort": "दुर्गः", "jetty": "नौकाघट्टः",
    "point": "स्थलम्", "gate": "द्वारम्", "valley": "उपत्यका",
    "north": "उत्तर", "south": "दक्षिण", "east": "पूर्व",
    "west": "पश्चिम", "central": "मध्य",
}
QUALIFIER_TERMS = {
    **TERMS,
    "temple": "मन्दिरम्", "old": "पुरातन", "new": "नव",
    "part": "भागः", "upper": "ऊर्ध्व", "lower": "अधः",
    "hill": "गिरिः", "station": "स्थानकम्", "bridge": "सेतुः",
    "subdivision": "उपविभागः", "m.corp.": "महानगरपालिका", "municipal corporation": "महानगरपालिका",
    "old location": "पुरातनस्थलम्",
}
ADMIN_ROLES = {
    "district": {"district"},
    "sub_district": {"subdistrict", "taluk", "taluka", "tehsil", "tahsil", "tahsīl", "mandal"},
}
ADMIN_SUFFIX = re.compile(
    r"^(.+?)[ _]+(district|subdistrict|taluk|taluka|tehsil|tahsil|tahsīl|mandal)$", re.I
)
LATIN = r"[A-Za-zÀ-žḀ-ỿ]"
NATIVE = r"[\u0900-\u0d7f]"
NATIVE_LABEL = re.compile(rf"(?:{NATIVE}|[\s\d.,'’–-])+")


@dataclass(frozen=True)
class Decision:
    name: str
    classification: str
    reason: str
    source: str = ""
    spelling: str = ""


@dataclass(frozen=True)
class SourceLabel:
    primary: str
    alias: str = ""
    qualifier: str = ""
    ambiguous: bool = False


def key(value):
    return " ".join(ud.normalize("NFC", value).casefold().split())


def orthography(value):
    return ud.normalize("NFC", ud.normalize("NFD", value).translate(SCRIPT_MAP))


@lru_cache(maxsize=1)
def reviewed_evidence():
    records = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    index = {}
    for item in records:
        for field in item["fields"]:
            selector = item["pack"], field, key(item["canonical"])
            scope = {"name": {"id", "latitude", "longitude", "place_type", "district"},
                     "district": {"state"}, "sub_district": {"state", "district"}, "state": set()}[field]
            if not scope <= item.get("owner", {}).keys() or selector in index:
                raise ValueError(f"Missing or duplicate geographical evidence scope: {selector!r}")
            index[selector] = item
    return index


def evidence_for(raw, code, field, row=None):
    """Require the recorded owner for names and the recorded administrative parent for hierarchy fields."""
    item = reviewed_evidence().get((code, field, key(raw)))
    if not item or any(row is None or row.get(k) != v for k, v in item.get("owner", {}).items()):
        return None
    if field == "state" and row and row.get("state") and key(row["state"]) != key(raw):
        return None
    return Decision(item["display"], ATTESTED if item.get("attested") else REVIEWED,
                    item["reason"], item["source"], item["spelling"])


def administrative_parts(raw, field, place_type=None):
    match = ADMIN_SUFFIX.fullmatch(raw)
    role_field = "sub_district" if field == "name" and place_type in {"sub_district", "tehsil", "taluk"} else field
    if match:
        proper, role = match[1], key(match[2])
        if role in ADMIN_ROLES.get(role_field, ()) or (field == "name" and role == "district"):
            return proper, TERMS[role]
    return raw, ""


def known_qualifier(value):
    words = key(value)
    return (words in QUALIFIER_TERMS
            or bool(re.fullmatch(r"(?:north|south)[ -](?:east|west)", words))
            or bool(re.fullmatch(r"[0-9]+(?:[ ./-][0-9]+)*[A-Za-z]?", value))
            or bool(re.fullmatch(r"(?:[A-Z]\.?\s*){1,3}", value))
            or all(word in QUALIFIER_TERMS or word.isdecimal() for word in words.split()))


def compare_spellings(primary, other, same_name):
    nested = re.fullmatch(r"(.+?)\s*\((.+)\)", other)
    if nested and same_name(primary, nested[1].strip()):
        tail = nested[2].strip()
        return SourceLabel(primary, nested[1].strip(), tail, not known_qualifier(tail))
    if known_qualifier(other):
        return SourceLabel(primary, qualifier=other)
    if same_name(primary, other):
        return SourceLabel(primary, other)
    if re.search(NATIVE, primary):
        for split in re.finditer(r"\s+", other):
            prefix, tail = other[:split.start()], other[split.end():]
            if known_qualifier(tail) and same_name(primary, prefix):
                return SourceLabel(primary, prefix, tail)
    return SourceLabel(primary, qualifier=other, ambiguous=True)


def single_source(raw, same_name):
    """Remove corroborated duplicates and retain distinguishing qualifiers."""
    clean = ud.normalize("NFC", raw.strip()).translate(
        str.maketrans({"\u200c": "", "\u200d": "", "\u2060": ""}))
    pair = re.fullmatch(r"(.+?)\s*\((.+)\)", clean)
    if pair:
        primary, other = (part.strip() for part in pair.groups())
        if not re.search(r"[^\W\d_]", primary):
            return SourceLabel(clean)
        if key(primary) == key(other):
            return SourceLabel(primary, other)
        if re.fullmatch(r"[\u0600-\u06ff ]+", primary) and re.fullmatch(r"[A-Za-zÀ-ž .'-]+", other):
            # Use the supplied reading for scripts the converter cannot render.
            return SourceLabel(other, ambiguous=True)
        if "(" not in primary and ")" not in primary:
            return compare_spellings(primary, other, same_name)
        return SourceLabel(clean, ambiguous=True)
    separated = re.fullmatch(r"(.+?)\s*(?:\|| / | - )\s*(.+)", clean)
    if separated and key(separated[1]) == key(separated[2]):
        return SourceLabel(separated[1].strip(), separated[2].strip())
    if re.search(NATIVE, clean) and re.search(LATIN, clean):
        split = separated or re.fullmatch(rf"({NATIVE}.*?)\s+({LATIN}.*)", clean) or re.fullmatch(
            rf"({LATIN}.*?)\s+({NATIVE}.*)", clean)
        if split:
            first, second = (v.strip() for v in split.groups())
            if NATIVE_LABEL.fullmatch(first) and not re.search(NATIVE, second):
                return compare_spellings(first, second, same_name)
            if NATIVE_LABEL.fullmatch(second) and not re.search(NATIVE, first):
                comparison = compare_spellings(second, first, same_name)
                if comparison.alias:
                    return comparison
                # Preserve source order when the Latin prefix could govern
                # the native name (for example, an administrative label).
                return SourceLabel(clean, ambiguous=True)
    return SourceLabel(clean, ambiguous=bool(separated and ("|" in clean or " / " in clean)))

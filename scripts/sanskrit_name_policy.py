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
            index.setdefault(selector, []).append(item)
    return index


def evidence_for(raw, code, field, row=None):
    """Check attestation against a state field or the specific named feature."""
    items = reviewed_evidence().get((code, field, key(raw)), ())
    for item in items:
        if any(row is None or row.get(k) != v for k, v in item.get("owner", {}).items()):
            continue
        return Decision(item["display"], ATTESTED if item.get("attested") else REVIEWED,
                        item["reason"], item["source"], item["spelling"])
    return None


def administrative_parts(raw, field, place_type=None):
    match = ADMIN_SUFFIX.fullmatch(raw)
    role_field = "sub_district" if field == "name" and place_type in {"sub_district", "tehsil", "taluk"} else field
    if match:
        proper, role = match[1], key(match[2])
        if role in ADMIN_ROLES.get(role_field, ()) or (field == "name" and role == "district"):
            return proper, TERMS[role]
    return raw, ""


def single_source(raw):
    """Return one primary source spelling and any removed alternative."""
    clean = ud.normalize("NFC", raw.strip()).translate(
        str.maketrans({"\u200c": "", "\u200d": "", "\u2060": ""}))
    # On a bilingual row the native spelling takes priority. Preserve
    # identifiers such as (R), (001) and (East) in the single display name.
    pair = re.fullmatch(r"(.+?)\s*\((.+)\)", clean)
    if pair:
        primary, other = (part.strip() for part in pair.groups())
        if re.fullmatch(r"[\u0600-\u06ff ]+", primary) and re.fullmatch(r"[A-Za-zÀ-ž .'-]+", other):
            return other, primary
        if (NATIVE_LABEL.fullmatch(primary) and re.search(NATIVE, primary)
                and re.search(LATIN, other) and not re.search(NATIVE, other)):
            return primary, other
        if key(primary) == key(other):
            return primary, other
        letters = re.sub(r"[\W_]", "", other)
        qualifier = (any(c.isdigit() for c in other) or
                     (letters.isascii() and letters.isupper() and len(letters) <= 3) or
                     key(other) in {"north", "south", "east", "west", "urban", "rural", "new", "old",
                                    "village", "part", "old location"})
        if not qualifier and not re.search(r"[()]", primary) and re.search(r"[^\W\d_]", primary):
            return primary, other
    bilingual = re.fullmatch(r"(.+?)\s*(?:\|| / | - )\s*(.+)", clean)
    if bilingual:
        first, second = (part.strip() for part in bilingual.groups())
        if key(first) == key(second):
            return first, second
        if bool(re.search(NATIVE, first)) != bool(re.search(NATIVE, second)):
            native, roman = (first, second) if re.search(NATIVE, first) else (second, first)
            if NATIVE_LABEL.fullmatch(native) and re.search(LATIN, roman):
                return native, roman
    if re.search(NATIVE, clean) and re.search(LATIN, clean):
        for pattern in (rf"(.+?)\s+({NATIVE}.+)", rf"({NATIVE}.+?)\s+(.+)"):
            for match in re.finditer(pattern, clean):
                a, b = match.groups()
                native, roman = (a, b) if re.search(NATIVE, a) else (b, a)
                if (NATIVE_LABEL.fullmatch(native) and re.search(LATIN, roman)
                        and not re.search(NATIVE, roman) and len(roman.strip()) > 2):
                    return native.strip(), roman.strip()
    return clean, ""

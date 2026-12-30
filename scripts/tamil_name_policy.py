"""Conservative Tamil display qualifier rules (India only).

Do not change native proper-name roots, infer an abbreviation's expansion,
or treat accented words as English qualifiers. The historical sidecars are
revised using exact, checksum-bound row evidence, not wholesale regeneration.
"""
import re
import unicodedata as ud


TERMS = {
    "north": "வடக்கு", "south": "தெற்கு", "east": "கிழக்கு", "west": "மேற்கு",
    "new": "புதிய", "old": "பழைய", "upper": "மேல்", "lower": "கீழ்",
    "phase": "கட்டம்", "part": "பகுதி", "block": "பகுதி",
    "ward": "வார்டு", "temple": "கோயில்",
}
PHONETIC = {
    "new": ("நேவ்",), "old": ("ஓல்த்",), "upper": ("உப்பேர்",),
    "lower": ("லோவேர்",), "phase": ("பஸே",), "part": ("பர்த்",),
    "block": ("ப்லோச்க்",), "ward": ("வர்ட்",),
    "temple": ("தெம்ப்லே", "தேம்ப்லே"), "west": ("வேஸ்ட்",),
    "east": ("ஈஸ்ட்",), "north": ("நார்த்",), "south": ("சவுத்",),
}
ROMAN_NUMERALS = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5",
                  "VI": "6", "VII": "7", "VIII": "8", "IX": "9", "X": "10"}
TA_TOKEN = r"[\u0b80-\u0bff]"
# Use Unicode-letter boundaries; never match Partāpur, Newāda, etc.
def has_word(raw, word):
    raw = ud.normalize("NFC", raw)
    return re.search(r"(?<![^\W\d_])" + re.escape(word) + r"(?![^\W\d_])", raw, re.I) is not None


def valid_name(name, *, legacy=False):
    if not isinstance(name, str) or not name or name != name.strip() or not ud.is_normalized("NFC", name):
        return None
    if not any(0x0B85 <= ord(c) <= 0x0BB9 and ud.category(c).startswith("L") for c in name):
        return None
    if any(not (0x0B80 <= ord(c) <= 0x0BFF and ud.category(c)[0] in "LMN"
                or c in " .,-/()'’–—+!?&:;[]" or c.isascii() and c.isdecimal()) for c in name):
        return None
    if not legacy and re.search(r"(?<![\u0b95-\u0bb9])[\u0bbe-\u0bcc\u0bcd]", name):
        return None
    return name


def translate_qualifiers(raw, display):
    """Only replace a recognized Tamil phonetic token backed by an English word."""
    for word, alternatives in PHONETIC.items():
        if not has_word(raw, word):
            continue
        for old in alternatives:
            display = re.sub(r"(?<!" + TA_TOKEN + ")" + old + r"(?!" + TA_TOKEN + ")",
                             TERMS[word], display)
    # Roman numerals are identifiers only beside a known numbered role.
    # Translate the matching Tamil letter/phonetic reading, not unrelated initials.
    for role in ("phase", "ward", "block", "part"):
        label = TERMS[role]
        for numeral, digit in ROMAN_NUMERALS.items():
            if re.search(r"(?<![^\W\d_])" + role + r"[ -]+" + numeral + r"(?![^\W\d_])",
                         raw, re.I):
                forms = {"I": ("ஐ", "ஐ."), "II": ("ஈ", "ஐ.ஐ", "ஐ.ஐ."),
                         "III": ("ஐ.ஐ.ஐ", "ஐ.ஐ.ஐ.")}.get(numeral, ())
                for form in sorted(forms, key=len, reverse=True):
                    display = re.sub(re.escape(label) + r"[ -]+" + re.escape(form) + r"(?!" + TA_TOKEN + ")",
                                     label + " " + digit, display)
            if role == "ward" and re.search(r"(?<![^\W\d_])" + numeral + r"[ -]+ward(?![^\W\d_])", raw, re.I):
                form = ".".join(["ஐ"] * len(numeral)) if set(numeral) == {"I"} else None
                if form:
                    display = re.sub(r"(?<!" + TA_TOKEN + ")" + re.escape(form) + r"\.?[ -]+" + label,
                                     digit + "ஆம் " + label, display)
    return display


def render_qualified_native(raw):
    """Retain an intact Tamil name followed by a standalone English qualifier."""
    match = re.fullmatch(r"([\u0b80-\u0bff][\u0b80-\u0bff 0-9.\-]*?)\s*\(([A-Za-z]+)\)", raw.strip())
    if not match:
        return None
    stem, word = match.groups()
    if word.casefold() not in TERMS or not valid_name(stem):
        return None
    return stem + " (" + TERMS[word.casefold()] + ")"


def alias_identifiers(alias):
    """Conservative disambiguators when a Roman alias is removed."""
    return re.findall(r"(?<![\w])\d+(?![\w])", alias), [
        word for word in ("north", "south", "east", "west", "new", "old", "upper", "lower")
        if has_word(alias, word)]

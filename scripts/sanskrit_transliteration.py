"""Sanskrit-display proper names in Devanagari, not official-name determinations.

Prefer exact reviewed conventional spellings, otherwise transliterate the original
label (never the generated Tamil sidecar). Romanized Indian names are ambiguous;
preserve source provenance and make generated approximations auditable.
"""
import re
import unicodedata as ud

import sanskrit_name_policy as policy

# Longest suffix first. Regional spellings recover frequent retroflex and long
# vowel conventions that ordinary Latin labels do not explicitly encode.
SUFFIXES = {
    "TN":{"patti":"paṭṭi","patty":"paṭṭi","palayam":"pāḷaiyam","palaiyam":"pāḷaiyam",
          "pakkam":"pākkam","pudur":"pudūr","pudhur":"pudūr","puthur":"puttūr",
          "puthoor":"puttūr","kottai":"kōṭṭai","pettai":"pēṭṭai","vilai":"viḷai",
          "kudi":"kuḍi","kulam":"kuḷam","palli":"paḷḷi","pally":"paḷḷi",
          "medu":"mēḍu","kadu":"kāḍu","thurai":"turai","nallur":"nallūr",
          "kuzhi":"kuḻi","malai":"malai","ur":"ūr","puram":"puram"},
    "KL":{"puzha":"puḻa","kkad":"kkāḍ","kad":"kāḍ","kode":"kōḍ",
          "palli":"paḷḷi","pally":"paḷḷi","kulam":"kuḷam","kunnu":"kunnu",
          "kottam":"kōṭṭam","puram":"puram","oor":"ūr","ur":"ūr"},
    "KA":{"halli":"haḷḷi","hatti":"haṭṭi","kere":"kere","gere":"gere",
          "kote":"kōṭe","katte":"kaṭṭe","doddi":"doḍḍi","gudi":"guḍi",
          "pura":"pura","palya":"pāḷya","nagar":"nagar","ur":"ūr"},
    "AP":{"palle":"palle","palli":"palli","pally":"palli","palem":"pālem",
          "peta":"pēṭa","pet":"pēṭ","gudem":"gūḍem","guda":"gūḍa",
          "konda":"koṇḍa","gunta":"guṇṭa","kota":"kōṭa","wada":"vāḍa",
          "vada":"vāḍa","pudi":"pūḍi","padu":"pāḍu","reddy":"reḍḍi",
          "patnam":"paṭṇam","tanda":"tāṇḍā","puram":"puram","ur":"ūr"},
}
SUFFIXES["PY"]=SUFFIXES["TN"]
SUFFIXES["TS"]=SUFFIXES["AP"]
SUFFIXES["LD"]={}
INITIALS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "ए बी सी डी ई एफ् जी एच् आइ जे के एल् एम् एन् ओ पी क्यू आर् एस् टी यू वी डब्ल्यू एक्स् वाई ज़ेड्".split()))
VOWELS = {"a":("अ",""),"ā":("आ","ा"),"i":("इ","ि"),"ī":("ई","ी"),
          "u":("उ","ु"),"ū":("ऊ","ू"),"r̥":("ऋ","ृ"),"ṛ":("ऋ","ृ"),
          "e":("ए","े"),"ē":("ए","े"),"o":("ओ","ो"),"ō":("ओ","ो"),
          "ai":("ऐ","ै"),"au":("औ","ौ"),"ô":("ऑ","ॉ")}
CONSONANTS = {"k":"क","kh":"ख","g":"ग","gh":"घ","ṅ":"ङ","c":"च","ch":"च","chh":"छ",
    "j":"ज","jh":"झ","ñ":"ञ","ṭ":"ट","ṭh":"ठ","ḍ":"ड","ḍh":"ढ","ṇ":"ण",
    "t":"त","th":"त","d":"द","dh":"ध","n":"न","p":"प","ph":"फ","b":"ब","bh":"भ",
    "m":"म","y":"य","r":"र","l":"ल","v":"व","w":"व","ś":"श","sh":"श","ṣ":"ष",
    "s":"स","h":"ह","f":"फ़","z":"ज़","q":"क़","x":"क्स","ḷ":"ळ","ḻ":"ऴ","ṟ":"ऱ",
    "zh":"ऴ","ng":"ङ्ग","nj":"ञ्ज","jñ":"ज्ञ","ksh":"क्ष","tr":"त्र","gy":"ज्ञ"}
# Accent-only Latin letters normalize without dropping meaningful IAST marks.
ACCENTS = str.maketrans({"é":"e","è":"e","á":"a","à":"ā","ó":"o","í":"i","ú":"u","ü":"u","ö":"o","ï":"i","ç":"s","ã":"ā"})
TOKENS = sorted(VOWELS.keys()|CONSONANTS.keys()|{"ṃ","ṁ","ḥ"},key=lambda x:(-len(x),x))
NATIVE_BASES = {0x0B80:0x0B80, 0x0C00:0x0C00,0x0C80:0x0C80,0x0D00:0x0D00}
CHILLU = dict(zip("ൺൻർൽൾൿ",("ण्","न्","र्","ल्","ळ्","क्")))

def key(value):
    return " ".join(ud.normalize("NFC",value).casefold().split())

def valid_name(value):
    if not isinstance(value,str) or not value or value!=value.strip() or len(value)>240 or not ud.is_normalized("NFC",value):
        return None
    if not any(ud.name(c,"").startswith("DEVANAGARI LETTER") for c in value):
        return None
    for c in value:
        if c in " 0123456789.,:;-/–—()[]&'’+!?" or ud.name(c,"").startswith("DEVANAGARI"):
            if ud.category(c)[0] != "C": continue
        return None
    # An orphan dependent vowel or halant cannot begin a word.
    if re.search(r"(?<![\u0900-\u097f])[\u093a-\u094d]",value):
        return None
    return value

def native_kind(c):
    return next((b for b in NATIVE_BASES if b<=ord(c)<b+128),None)

def native_word(raw):
    """Map native Brahmic graphemes directly, preserving vowel signs and virama."""
    out=[]
    for c in ud.normalize("NFC",raw):
        if c in CHILLU:
            out.append(CHILLU[c]);continue
        base=native_kind(c)
        if base is None: raise ValueError(f"Unknown native character {c!r}")
        offset=ord(c)-base
        # Tamil aytham, independent alveolar n, native short e/o.
        if base==0x0B80 and offset==3: target="ः"
        elif base==0x0B80 and offset==0x29: target="न"
        elif offset in (0x0e,0x12,0x46,0x4a): target={0x0e:"ए",0x12:"ओ",0x46:"े",0x4a:"ो"}[offset]
        else: target=chr(0x0900+offset)
        if not ud.name(target,"").startswith("DEVANAGARI"):
            raise ValueError(f"Unmapped native character {c!r}")
        out.append(target)
    return "".join(out)

def roman_word(word, code):
    raw=word
    if raw.isascii() and raw.isalpha() and (len(raw)==1 or raw.isupper() and len(raw)<=5 and
            (not any(c in "AEIOU" for c in raw) or raw in {"AP","GP","BHEL","HITEC","NTR","YSR","RTC","RFP","RF","HP","NH","AD","BC","SC","ST","VSP","RMC"})):
        return ".".join(INITIALS[c] for c in raw.upper())
    k=key(raw)
    w=k.replace("s̆","ś").translate(ACCENTS)
    w=w.replace("aa","ā").replace("ee","ī").replace("ii","ī").replace("oo","ū").replace("uu","ū")
    w=w.replace("thth","tt").replace("tth","tt").replace("dhdh","dd")
    # Source spelling hints apply to the entire word's suffix, not an
    # arbitrary substring; never invent or drop a root.
    suffixes = SUFFIXES.get(code, {})
    for ending in sorted(suffixes,key=lambda v:(-len(v),v)):
        if w.endswith(ending):
            w=w[:-len(ending)]+suffixes[ending]
            break
    # A Latin 'ng' before k/g is a nasal, not a second g.
    w=re.sub(r"ng(?=[kg])","ṅ",w)
    units=[];i=0
    while i<len(w):
        token=next((t for t in TOKENS if w.startswith(t,i)),None)
        if token is None:raise ValueError(f"Unmapped Roman sequence {raw!r}: {w[i:]!r}")
        units.append(token);i+=len(token)
    out=[];pending=False
    for unit in units:
        if unit in VOWELS:
            independent,dependent=VOWELS[unit]
            out.append(dependent if pending else independent)
            pending=False
        elif unit in CONSONANTS:
            if pending:out.append("्")
            out.append(CONSONANTS[unit]);pending=True
        else:
            # Anusvara/visarga belong to the preceding vowel; implicit a
            # remains when they follow a consonant.
            out.append({"ṃ":"ं","ṁ":"ं","ḥ":"ः"}[unit]);pending=False
    if pending:out.append("्")
    return "".join(out)

# These scripts retain final vowels written as an inherent vowel. The
# northern scripts can omit schwas in speech and need pronunciation evidence.
SOUTH_SCRIPTS = re.compile(r"[\u0b80-\u0d7f]")
NATIVE_WORD = re.compile(r"[\u0900-\u0d7f]+")
CONSONANT_UNIT = re.compile(r"([क-हळ])([\u093e-\u094d]?)")
ROMAN_WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-žḀ-ỿ\u0300-\u036f]+")
SEPARATORS = str.maketrans({"_":" ", "#":" ", ">":" ", "&":" एवं ", ":":" - ",
                           ";":" - ", "\\":" ", "|":" - ", "@":" - ", '"':"",
                           "`":"", "{":"(", "}":")", "[":"(", "]":")"})


NASAL_STOPS = {c: nasal for group, nasal in (
    ("कखगघ", "ङ्"), ("चछजझ", "ञ्"), ("टठडढ", "ण्"), ("तथदध", "न्"), ("पफबभ", "म्")
) for c in group}
TAMIL_STOPS = {"क": "ग", "ट": "ड", "त": "द", "प": "ब"}
TAMIL_EQUIVALENTS = str.maketrans("गडदबसशषळणङञ", "कटतपचचचलननन")


def native_spelling(value, roman="", code=""):
    parts = []
    for char in ud.normalize("NFC", value):
        offset = ord(char)
        if native_kind(char):
            parts.append(native_word(char))
        elif "\u0900" <= char <= "\u097f":
            parts.append(char)
        elif 0x0980 <= offset <= 0x09FF:
            parts.append({"ৎ": "त्", "ৱ": "व", "য়": "य"}.get(char, chr(offset - 0x80)))
        elif 0x0A80 <= offset <= 0x0AFF:
            parts.append(chr(offset - 0x180))
        elif 0x0B00 <= offset <= 0x0B7F:
            parts.append({"ଵ": "व"}.get(char, chr(offset - 0x200)))
        else:
            parts.append(char)
    output = policy.orthography("".join(parts).replace("ेा", "ो").replace("ेौ", "ौ"))
    output = re.sub(r"ं(?=[क-भ])",
                    lambda m: NASAL_STOPS.get(output[m.end()], "ं"), output)
    if any("\u0c00" <= ch <= "\u0d7f" for ch in value):
        output = re.sub(r"ं(?=\W|$)", "म्", output)
    if any("\u0b80" <= ch <= "\u0bff" for ch in value):
        output = tamil_voicing(output, roman, code)
    return output


def tamil_voicing(native, roman, code):
    """Resolve Tamil stop allophones from their environments and corroborating letters."""
    units = list(CONSONANT_UNIT.finditer(native))
    hint = ""
    if roman and all(re.fullmatch(r"[A-Za-zÀ-ž ]+", word) for word in roman.split()):
        hint = "".join(m[1] for word in roman.split() for m in
                       CONSONANT_UNIT.finditer(policy.orthography(roman_word(word, code))))
    aligned = "".join(m[1] for m in units).translate(TAMIL_EQUIVALENTS) == hint.translate(TAMIL_EQUIVALENTS)
    chars = list(native)
    for i, unit in enumerate(units):
        c, start = unit[1], unit.start()
        left = native[:start]
        if c == "च" and aligned and hint[i] in "सश":
            chars[start] = hint[i]
        elif c in TAMIL_STOPS:
            voiced = TAMIL_STOPS[c]
            after_nasal = any(left.endswith(nasal) for nasal in NASAL_STOPS.values())
            after_vowel = bool(left and not left.endswith(("्", " ")) and unit[2] != "्")
            if after_nasal or (aligned and hint[i] == voiced) or (after_vowel and not aligned):
                chars[start] = voiced
    return "".join(chars)


def with_supported_halants(native, roman, code):
    """Use a paired Latin spelling only where the consonant sequences agree."""
    native_matches = list(CONSONANT_UNIT.finditer(native))
    roman_matches = list(CONSONANT_UNIT.finditer(policy.orthography(roman_word(roman, code))))
    equivalent = str.maketrans("टठडढणषळङञ", "तथदधनशलनन")
    if [m[1].translate(equivalent) for m in native_matches] != [
        m[1].translate(equivalent) for m in roman_matches
    ]:
        return native, False
    pending = {a.end() for a, b in zip(native_matches, roman_matches)
               if not a[2] and b[2] == "्" and native[a.end():a.end()+1] not in ("ं", "ँ", "ः")}
    native = "".join(c + ("्" if i in pending else "") for i, c in enumerate(native, 1))
    return native, True


SPELLING_EQUIVALENTS = str.maketrans({
    "्": "", "ा": "", "ी": "ि", "ू": "ु", "ण": "न", "ळ": "ल",
    "ङ": "न", "ञ": "न", "ट": "त", "ड": "द", "ढ": "ध",
})


def same_native_name(primary, alternate, code):
    """Compare the full native and Roman reading after predictable spelling differences."""
    if (not NATIVE_WORD.search(primary) or ROMAN_WORD.search(primary)
            or NATIVE_WORD.search(alternate) or not ROMAN_WORD.search(alternate)
            or not re.fullmatch(r"[A-Za-zÀ-žḀ-ỿ .’'-]+", alternate)):
        return False
    try:
        native = native_spelling(primary, alternate, code)
        roman = transcription(alternate, code)
    except ValueError:
        return False

    def comparable(value):
        return re.sub(r"[ .’'-]+", "", value.translate(SPELLING_EQUIVALENTS))

    return comparable(native) == comparable(roman)


def transcription(raw, code, *, qualifier=False):
    terms = policy.QUALIFIER_TERMS if qualifier else policy.TERMS
    if qualifier and policy.key(raw) in terms:
        return terms[policy.key(raw)]
    value = raw.translate(SEPARATORS)
    parts = []
    cursor = 0
    for match in ROMAN_WORD.finditer(value):
        parts.append(value[cursor:match.start()])
        word = match[0]
        if any(ud.name(c, "").startswith("LATIN") for c in word):
            term = policy.key(word)
            # These English descriptors can stand independently in label text.
            # Nagar and Mandal require identity or administrative context.
            if term in {"and", "of"}:
                out = {"and": "एवं", "of": "सम्बद्ध"}[term]
            elif term in terms and (qualifier or term != "mandal"):
                out = terms[term]
            else:
                out = roman_word(word, code)
            parts.append(out)
        else:
            parts.append(word)
        cursor = match.end()
    parts.append(value[cursor:])
    return policy.orthography(native_spelling(" ".join("".join(parts).split()).strip(" ./-")))


def decide(raw, code, *, field="name", row=None, previous=None, native_evidence=None):
    place_type = row.get("place_type") if row else None
    entity_field = field
    if field == "name" and place_type == "administrative_boundary":
        entity_field = {"4": "state", "5": "district", "6": "sub_district"}.get(
            str(row.get("admin_level")), field
        )
    reviewed = policy.evidence_for(raw, code, field, row)
    if entity_field != field:
        entity_evidence = policy.evidence_for(raw, code, entity_field, row)
        if entity_evidence and (not reviewed or entity_evidence.classification == policy.ATTESTED):
            reviewed = entity_evidence
    if reviewed:
        return reviewed
    proper, role = policy.administrative_parts(raw, entity_field, place_type)
    reviewed = policy.evidence_for(proper, code, entity_field, row)
    if role and reviewed:
        return policy.Decision(reviewed.name + " " + role, reviewed.classification,
                               reviewed.reason + " Translate the explicit administrative role.",
                               reviewed.source, reviewed.spelling)

    label = policy.single_source(proper, lambda a, b: same_native_name(a, b, code))
    primary, alternate = label.primary, label.alias
    native = bool(NATIVE_WORD.search(primary))
    mixed = native and bool(ROMAN_WORD.search(primary))
    native_alternate = bool(alternate and native and not NATIVE_WORD.search(alternate))
    exact_duplicate = bool(alternate and policy.key(primary) == policy.key(alternate))
    qualifier = (" (" + transcription(label.qualifier, code, qualifier=True) + ")"
                 if label.qualifier else "")
    # A coordinate-matched local spelling can supply the whole name. Company
    # identifiers and numeric qualifiers must still survive substitution.
    reading = native_evidence[0] if native_evidence else ""
    identifiers = re.findall(r"\d+", primary)
    if native_evidence and not (
        native or qualifier or label.ambiguous or any(identifier not in reading for identifier in identifiers)
        or any(token in policy.TERMS for token in policy.key(primary).split())
    ):
        alternate = primary
        primary, source = native_evidence
        native = True
    else:
        source = "Canonical base field"

    if re.fullmatch(r"\d+(?:/\d+)*", primary):
        return policy.Decision("संख्या " + primary, policy.GENERATED,
                               "Preserve the numeric identifier.", source, primary)
    if native and not mixed:
        name = native_spelling(primary, alternate, code)
        displayed_pair = bool(
            native_alternate and previous and (
                "(" in previous or " / " in previous
                or len(previous.split()) >= len(primary.split()) + len(alternate.split())
            )
        )
        if not SOUTH_SCRIPTS.search(primary):
            aligned = False
            if (native_alternate and len(primary.split()) == len(alternate.split())
                    and all(re.fullmatch(r"[A-Za-zÀ-ž]+", word) for word in alternate.split())):
                try:
                    aligned_words = [with_supported_halants(native_spelling(a), b, code)
                                     for a, b in zip(primary.split(), alternate.split())]
                except ValueError:
                    aligned_words = []
                aligned = bool(aligned_words) and all(match for _, match in aligned_words)
                if aligned:
                    name = " ".join(word for word, _ in aligned_words)
            if not aligned and any(not unit[2] for unit in CONSONANT_UNIT.finditer(name)):
                if previous:
                    old_primary = previous
                    reason = "Native spelling is available. Inherent vowels need local pronunciation evidence."
                    if qualifier:
                        if "(" in previous:
                            old_primary = previous.split("(", 1)[0].strip()
                        else:
                            old_primary = name
                        old_primary += qualifier + (" " + role if role else "")
                        reason += " Preserve the distinguishing qualifier."
                    elif displayed_pair and "(" in previous:
                        old_primary = previous.split("(", 1)[0].strip()
                        reason += " Remove the duplicate Roman rendering."
                    return policy.Decision(old_primary, policy.MANUAL, reason, source, primary)
                return policy.Decision(name + qualifier + (" " + role if role else ""), policy.MANUAL,
                                       "Check pronunciation where native spelling leaves inherent vowels unspecified.",
                                       source, primary)
        new = name + qualifier + (" " + role if role else "")
        if valid_name(new) and (not previous or not re.search(r"[A-Za-z]", primary)):
            reason = "Transliterate the native spelling, retaining explicit consonants and vowels."
            if displayed_pair:
                reason += " Remove the duplicate Roman rendering."
            if qualifier:
                reason += " Preserve the distinguishing qualifier."
            if label.ambiguous:
                reason += " Confirm the ambiguous qualifier."
            return policy.Decision(new, policy.MANUAL if label.ambiguous else policy.GENERATED,
                                   reason, source, primary)

    if previous:
        if qualifier:
            prior = re.fullmatch(r"(.*?)\s*\(([^()]*)\)(.*)", previous)
            if prior and (label.ambiguous or prior[2].strip() == qualifier[2:-1]):
                tail = prior[3]
                if role and tail.strip() in {"मण्डलम्", "तालुक", "तालुका", "तालुक्", "तहसील", "तहसील्"}:
                    tail = " " + role
                return policy.Decision(previous[:prior.start(3)] + tail, policy.MANUAL,
                                       "Preserve the distinguishing qualifier.", source, raw)
            stem = prior[1].rstrip() if prior else transcription(primary, code)
            new = stem + qualifier + (" " + role if role else "")
            if valid_name(new):
                return policy.Decision(new, policy.MANUAL, "Preserve the distinguishing qualifier.",
                                       source, raw)
        if native and source != "Canonical base field":
            return policy.Decision(previous, policy.MANUAL, "Check conflicting native spelling and canonical label.", source, primary)
        if exact_duplicate and "(" in previous:
            clean = previous.split("(", 1)[0].strip()
            if valid_name(clean):
                return policy.Decision(clean, policy.MANUAL,
                                       "Remove the repeated alias. Pronunciation still needs native evidence.",
                                       source, raw)
        if role:
            match = re.search(r"\s+(तालुक[ा्]?|तहसील्?|मण्डलम्|जनपद|तह्सील्?)$", previous)
            if match and match[1] != role:
                return policy.Decision(previous[:match.start()] + " " + role, policy.MANUAL,
                                       "Translate the explicit administrative role. Check the proper name locally.",
                                       source, raw)
        reason = ("The canonical label mixes scripts and needs a native reading." if mixed else
                  "Only a Romanized base label is available. Check vowels, consonants and any unsupported grammatical ending.")
        if alternate:
            reason += " Confirm whether the parenthetical is an alias or identifies the place."
        return policy.Decision(previous, policy.MANUAL, reason, source, raw)

    if re.fullmatch(r"[^\W\d_]+", primary) and policy.key(primary) == "mandal":
        name = roman_word(primary, code)
    else:
        name = transcription(primary, code)
    name += qualifier + (" " + role if role else "")
    if not valid_name(name):
        raise ValueError(f"Unmappable Sanskrit label: {raw!r}")
    reason = "Generated from the available spelling. Pronunciation requires local evidence."
    if label.ambiguous:
        reason += " Confirm the ambiguous qualifier or alternative in the canonical label."
    elif native:
        reason += " Native and Roman material requires review."
    return policy.Decision(name, policy.MANUAL if label.ambiguous or native else policy.GENERATED,
                           reason, source, primary)


def render(raw, code):
    decision = decide(raw, code)
    return decision.name, decision.reason


def render_regional(raw, code, *, field="name", row=None):
    decision = decide(raw, code, field=field, row=row)
    reason = decision.classification + ". " + decision.reason
    if decision.source not in ("", "Canonical base field"):
        reason += " " + decision.source
    return decision.name, policy.SOURCE_KIND[decision.classification], reason

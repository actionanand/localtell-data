"""Review-only Northern India Tamil and Sanskrit names.

Both languages start from the canonical field or an explicit, owner-scoped
source reading. Generated spellings are not attested names.
"""
import re
import unicodedata as ud
from functools import lru_cache
import sanskrit_transliteration as sa
import sanskrit_name_policy as policy
import tamil_name_policy as ta
import west_india_transliteration as phonetics

PACKS = {"RJ", "PB", "HR", "HP", "CH", "DL", "JK", "LA"}
SOI_SA = "https://surveyofindia.gov.in/UserFiles/files/Polmap-sanskrit-21-03-2025%281%29.pdf"
SOI_TA = "https://surveyofindia.gov.in/UserFiles/files/POL_MAP_4M_TAMIL.pdf"
# State/UT labels visually checked against the main labels or the UT index
# on the Survey of India political maps. Delhi is a conventional reading:
# the red map point identifies the capital, not an independent UT attestation.
STATES = {
    "RJ": ("Rajasthan", "ராஜஸ்தான்", "राजस्थानम्", True),
    "PB": ("Punjab", "பஞ்சாப்", "पंजाबः", True),
    "HR": ("Haryana", "ஹரியானா", "हरियाणा", True),
    "HP": ("Himachal Pradesh", "இமாச்சல பிரதேசம்", "हिमाचलप्रदेशः", True),
    "CH": ("Chandigarh", "சண்டிகர்", "चंडीगढः", True),
    "DL": ("Delhi", "டெல்லி", "दिल्ली", False),
    "JK": ("Jammu and Kashmir", "ஜம்மு மற்றும் காஷ்மீர்", "जम्मू कश्मीरम्", True),
    "LA": ("Ladakh", "லடாக்", "लद्दाखः", True),
}
# Only exact administrative-owner entries from the printed district index.
DISTRICTS_SA = {
    ("RJ", "Alwar"): "अलवरः", ("RJ", "Ajmer"): "अजमेरः",
    ("RJ", "Chittorgarh"): "चित्तौडगढः", ("RJ", "Udaipur"): "उदयपुरम्",
    ("PB", "Kapurthala"): "कपूरथला", ("PB", "Malerkotla"): "मलेर कोटला",
    ("PB", "Sahibzada Ajit Singh Nagar"): "साहिबजादा अजीत सिंह नगरम्",
}
# Native-only Urdu labels: bound to exact pack, ID, native field, type,
# hierarchy and coordinates by the pinned base manifest + row ID. These
# are provisional readings, NOT Sanskrit attestations. Londi's external
# administrative hierarchy conflicts with the base; retain and flag it.
URDU_DISTINCT = {
    "دار الانوار": "Dār al Anvār", "دار البرکات": "Dār al Barakāt",
    "دار الرحمت": "Dār al Rahmat", "دار السعة": "Dār al Saat",
    "دار العلوم": "Dār al Ulūm", "دار الفضل": "Dār al Fazl",
    "دار الیسر": "Dār al Yusr", "محلہ باب الابواب": "Mohallā Bāb al Abvāb",
    
}
URDU_ONLY = {
    2525: ("پنسر", "Pānsar", "https://villageinfo.in/jammu-and-kashmir/kathua/hiranagar/pansar/"),
    2812: ("بوبیاں", "Bobiyān", "https://villageinfo.in/jammu-and-kashmir/kathua/hiranagar/bobiya/"),
    2813: ("لونڈی", "Loṇḍī", "https://villageinfo.in/jammu-and-kashmir/kathua/hiranagar/londi/"),
    3095: ("شانی", "Shānī", ""),
    3096: ("نجوال", "Najvāl", ""),
    4003: ("سنجوان", "Sunjvān", "https://mapcarta.com/N12151442867"),
    4228: ("سن پاہ", "Sonpāh", "https://mapcarta.com/N12851705755"),
    4391: ("محلہ کماں خان", "Mohallā Kamān Khān", ""),
}
# Native / Roman pairs where the original Roman alias omits part of the
# native label, or the native spelling needs explicit phonetic reading.
PAIRS = {
    "गोदारों की ढाणीयां (Godaron Ki Dhaniya / Godron Ki Dhaniya)": "Godāron Kī Ḍhāṇiyān",
    "चोलूखन (Cholookhan)": "Cholūkhan",
    "तेजारण नगर (Tejaran Nagar)": "Tejāraṇ Nagar",
    "पचकुई - Pachkui": "Pachkuī",
    "श्योराणो की ढाणियां (Sheorano Ki Dhaniya)": "Shyorāṇo Kī Ḍhāṇiyān",
    "Duhra ਦੂਹੜਾ": "Dūhaḍā",
    "ਖਾਨਪੁਰ (Khanpur)": "Khānpur",
    "ਦਾਉਕੇ (Dauke)": "Dāuke",
    "ਭਰਥਲਾ (Bharthala)": "Bharthalā",
    "ਮੋਰੋਂ (Moron)": "Moron",
    "ਰਾਜਾ ਥਲ (Raja Thal)": "Rājā Thal",
    "ਸਕੋਲ (Sakol)": "Sakol",
    "ਹਰੀਪੁਰ ਹਿੰਦੂਆਂ (Haripur Hinduan)": "Harīpur Hindūān",
    "उमरी (Umri)": "Umrī",
    "खानपुर घाटी (Khanpur Ghati)": "Khānpur Ghāṭī",
    "खेरली कलान (Kherli Kalan)": "Kherlī Kalān",
    "गुजर नंगला (Gujar Nangla)": "Gujar Nanglā",
    "पोंदरी (Pondri)": "Pondrī",
    "बनारसी (Banarsi)": "Banārsī",
    "बसाई (Basai)": "Basāī",
    "महूं (Mahoon)": "Mahūn",
    "मारोरा (Marora)": "Mārorā",
    "मोह्लाका (Mohlaka)": "Mohlākā",
    "रन्याला पटकपुर (Ranyala Patakpur)": "Ranyālā Paṭakpur",
    "रीठठ (Rithath)": "Rīṭhaṭh",
    "शेखपुर (Shekhpur)": "Shekhpur",
    "सुखपुरी (Sukhpuri)": "Sukhpurī",
    "ਬਲਾਣਾ ਪੁਆਧ (Balana)": "Balāṇā Puādh",
    "ਭੜੀ ਪੁਆਧ (Bhari)": "Bhaḍī Puādh",
    "गिल्डिंग (Gilding)": "Gilḍing",
    "चरंग (Charang)": "Charang",
    "बलमुई (Balmui)": "Balmuī",
    "मोरङ (Morang)": "Morang",
}
# Preserve native / Roman paired labels with a canonical Roman reading;
# never assume those aliases are verified equivalent.
TERMS_TA = {
    **ta.TERMS, "central": "மத்திய", "outer": "வெளிப்புற",
    "district": "மாவட்டம்", "tehsil": "வட்டம்", "tahsil": "வட்டம்",
    "subdistrict": "வட்டம்", "subdivision": "உட்பிரிவு",
    "rural": "ஊரகம்", "urban": "நகர்ப்பகுதி",
    "sector": "பிரிவு", "colony": "குடியிருப்பு", "village": "கிராமம்",
    "road": "சாலை", "street": "தெரு", "camp": "முகாம்",
    "administrative": "நிர்வாக", "area": "பகுதி", "level": "நிலை",
    "station": "நிலையம்", "railway": "ரயில்வே", "market": "சந்தை",
    "park": "பூங்கா", "fort": "கோட்டை", "bridge": "பாலம்",
    "civil": "சிவில்", "mohalla": "குடியிருப்பு", "vertical": "செங்குத்து", "stone": "கல்",
    "and": "மற்றும்", "no": "எண்", "number": "எண்", "phase": "கட்டம்",
    "hill": "மலை", "valley": "பள்ளத்தாக்கு", "gate": "வாயில்",
    "panchayat": "ஊராட்சி", "km": "கி.மீ.", "to": "வரை",
}
TERMS_SA = {**policy.QUALIFIER_TERMS, "outer": "बाह्य", "phase": "चरणः",
    "administrative": "प्रशासन", "area": "क्षेत्रम्", "level": "स्तरः",
    "mohalla": "आवासक्षेत्रम्", "vertical": "ऊर्ध्व", "stone": "शिला",
    "and": "एवं", "no": "संख्या", "number": "संख्या", "panchayat": "पञ्चायत्",
    "km": "कि.मी.", "to": "पर्यन्तम्"}
NUM = re.compile(r"(?i)\b(phase|part|ward|block|sector)[ -]+(I|II|III|IV|V|VI|VII|VIII|IX|X)\b")
ROMAN = re.compile(r"[A-Za-zÀ-ÖØ-öø-žḀ-ỿ\u0300-\u036f]+")
ARABIC = re.compile(r"[\u0600-\u06ff]")
# Shared spelling hints, no grammatical endings or Hindi schwa deletion.
SUFFIXES = {"garh":"gaḍh","pur":"pur","puri":"purī","abad":"ābād",
            "nagar":"nagar","kalan":"kalān","khurd":"khurd","ganj":"gañj",
            "wala":"vālā","wali":"vālī","khera":"kheḍā","kheri":"kheḍī",
            "patti":"paṭṭī","dhani":"ḍhāṇī","singh":"siṃh"}
INITIALS = phonetics.INITIALS[0]
COMMON_READINGS = {
    "delhi": ("டெல்லி", "दिल्ली"), "jaipur": ("ஜெய்ப்பூர்","जय्पुर्"),
    "amritsar": ("அமிர்தசரஸ்","अमृत्सर्"), "chandigarh": ("சண்டிகர்","चण्डीगढ्"),
    "shimla": ("சிம்லா","शिम्ला"), "jammu": ("ஜம்மு","जम्मू"),
    "kashmir": ("காஷ்மீர்","काश्मीर्"), "srinagar": ("ஸ்ரீநகர்","श्रीनगर्"),
    "leh": ("லே","लेह्"), "ladakh": ("லடாக்","लद्दाख्"),
    "patiala": ("பாட்டியாலா","पटियाला"), "ludhiana": ("லூதியானா","लुधियाना"),
    "jalandhar": ("ஜலந்தர்","जलन्धर्"), "gurugram": ("குருகிராம்","गुरुग्राम्"),
    "kargil": ("கார்கில்","कार्गिल्"), "jodhpur": ("ஜோத்பூர்","जोध्पुर्"),
    "bikaner": ("பிகானேர்","बीकानेर्"), "udaipur": ("உதய்பூர்","उदय्पुर्"),
    "ajmer": ("அஜ்மீர்","अज्मेर्"), "kota": ("கோட்டா","कोटा"),
    "nallur": ("நல்லூர்","नल्लूर्"), "moti": ("மோதி","मोती"), "bagh": ("பாக்","बाग्"),
}
# Red city point labels only, with the complete feature identity pinned to
# the actual geography snapshot. Never apply these based on label alone.
CITY_SA = {
    ("RJ",158): ("Jaipur","Jaipur",26.9154576,75.8189817,"जयपुरम्"),
    ("HP",41): ("Shimla","Shimla",31.1040393,77.1707923,"शिमला"),
    ("JK",31): ("Srinagar","Srinagar",34.0747444,74.8204443,"श्रीनगरम्"),
    ("LA",5): ("Leh","Leh district",34.1642029,77.5848133,"लेहः"),
}
CITY_TA = {
    ("RJ",158): ("Jaipur","Jaipur",26.9154576,75.8189817,"ஜெய்ப்பூர்"),
    ("HP",41): ("Shimla","Shimla",31.1040393,77.1707923,"சிம்லா"),
    ("JK",31): ("Srinagar","Srinagar",34.0747444,74.8204443,"ஸ்ரீநகர்"),
    ("JK",101): ("Jammu","Jammu district",32.7185614,74.8580917,"ஜம்மு"),
    ("LA",5): ("Leh","Leh district",34.1642029,77.5848133,"லே"),
}



def validate(name, lang):
    return ta.valid_name(name) if lang == "ta" else sa.valid_name(name)


@lru_cache(maxsize=65536)
def word(raw, lang):
    terms = TERMS_TA if lang == "ta" else TERMS_SA
    key = raw.casefold()
    if key in terms:
        return terms[key]
    if key in COMMON_READINGS:
        return COMMON_READINGS[key][0 if lang=="ta" else 1]
    # Preserve surveyed letter identifiers and initials; single-letter
    # identifiers and all-uppercase acronyms are never inferred expansions.
    if raw.isascii() and raw.isalpha() and (len(raw)==1 or
            raw.isupper() and len(raw)<=5 and not set(raw)&set("AEIOU")):
        return ".".join(INITIALS[ord(c)-65] if lang=="ta" else sa.INITIALS[c] for c in raw.upper())
    w = key.replace("ṙ","r")
    w = w.replace("aa","ā").replace("ee","ī").replace("oo","ū").replace("ii","ī").replace("uu","ū")
    for ending in sorted(SUFFIXES, key=len, reverse=True):
        if w.endswith(ending):
            w = w[:-len(ending)] + SUFFIXES[ending]
            break
    if lang == "sa":
        return policy.orthography(sa.roman_word(w, ""))
    w = w.translate(phonetics.DIACRITICS).replace("ṃ","m").replace("ṁ","m")
    w = re.sub(r"n(?=[kg])","ṅ",w)
    w = re.sub(r"n(?=[ṭḍ])","ṇ",w)
    w = re.sub(r"n(?=ch|j)","ñ",w)
    out, pending = [], False
    while w:
        token = next((t for t in phonetics.TOKENS if w.startswith(t)), None)
        if not token:
            raise ValueError(f"Unsupported Roman sequence {raw!r}: {w!r}")
        w = w[len(token):]
        if token in phonetics.VOWELS:
            _,_,ind,dep = phonetics.VOWELS[token]
            out.append(dep if pending else ind)
            pending = False
        else:
            if pending:
                out.append("்")
            out.append(phonetics.CONS[token][1])
            pending = True
    if pending:
        out.append("்")
    return "".join(out)


def roman_label(value, lang):
    value = NUM.sub(lambda m: m[1]+" "+ta.ROMAN_NUMERALS[m[2].upper()], value)
    # Preserve symbol significance in display rather than silently dropping
    # it. Unusual canonical labels remain in the manual review TSV.
    symbols = {"@":" / ", "#":" - ", "`":"'", "&":" and ", "_":" ",
               "%":" சதவீதம் " if lang=="ta" else " प्रतिशत ",
               "§":" பிரிவு " if lang=="ta" else " विभागः "}
    value = value.translate(str.maketrans(symbols))
    def convert(match):
        token=match[0]
        if token.isascii() and token.isupper() and len(token)<=5 and (
                re.search(r"[0-9][ -]*$",value[:match.start()]) or
                re.match(r"[ -]*[0-9]",value[match.end():])):
            return ".".join(INITIALS[ord(c)-65] if lang=="ta" else sa.INITIALS[c] for c in token)
        return word(token,lang)
    value = ROMAN.sub(convert, value)
    value = " ".join(value.split()).strip()
    if re.fullmatch(r"[\d /.-]+", value):
        value = ("எண் " if lang=="ta" else "संख्या ") + value
    return ud.normalize("NFC", value)


def render(raw, code, lang, *, field="name", row=None):
    if code not in PACKS or lang not in {"ta","sa"}:
        raise ValueError("Unsupported Northern pack/language")
    row = row or {}
    raw = ud.normalize("NFC", raw.strip())
    state, tamil, sanskrit, attested = STATES[code]
    admin = row.get("place_type") == "administrative_boundary"
    admin_level = str(row.get("admin_level"))
    if raw == state and row.get("state") == state and (field=="state" or
            field=="name" and admin and admin_level=="4"):
        result = tamil if lang=="ta" else sanskrit
        kind = "verified_name" if attested else "reviewed_transliteration"
        source = SOI_TA if lang=="ta" else SOI_SA
        reason = ("Attested current administrative label. " if kind=="verified_name" else
                  "Conventional reading; capital point is not independent UT attestation. ")+source
        return result, kind, reason
    if (lang=="sa" and row.get("state")==state and row.get("district")==raw
        and (field=="district" or field=="name" and admin and admin_level=="5")
        and (code,raw) in DISTRICTS_SA):
        return DISTRICTS_SA[code,raw], "verified_name", "Attested district index label. "+SOI_SA
    city = (CITY_TA if lang=="ta" else CITY_SA).get((code,row.get("id")))
    if (city and field=="name" and row.get("state")==state and
            row.get("place_type")=="city" and
            (raw,row.get("district"),row.get("latitude"),row.get("longitude"))==city[:4]):
        return city[4], "verified_name", "Attested city point label. "+(SOI_TA if lang=="ta" else SOI_SA)
    reading = raw
    reason = "Requires manual review. Generated from canonical Roman spelling; pronunciation not independently confirmed."
    if raw in PAIRS:
        reading = PAIRS[raw]
        reason = "Requires manual review. Native/Roman pair inspected; check exact native pronunciation, retained qualifiers and vowels."
    elif ARABIC.search(raw):
        pair = re.fullmatch(r"[\u0600-\u06ff ]+\s*\(([^()]*)\)",raw)
        if pair:
            reading = pair[1]
            native = raw[:raw.index("(")].strip()
            if native=="محلہ اسمتھی":
                reading = "Mohallā Smithī"
                reason = "Requires manual review. Preserve native locality descriptor beside the paired name."
            elif native in URDU_DISTINCT:
                reading += " ("+URDU_DISTINCT[native]+")"
                reason = "Requires manual review. Canonical alternate appears distinct; retain its provisional reading pending equivalence review."
            else:
                reason = "Requires manual review. Use canonical paired Roman label; confirm native/alias equivalence."
        elif code=="JK" and field=="name" and row.get("id") in URDU_ONLY:
            native, reading, source = URDU_ONLY[row["id"]]
            if native != raw:
                raise ValueError("Native-only name identity differs")
            reason = "Requires manual review. Provisional native reading; confirm exact feature and pronunciation. "+source
        else:
            raise ValueError(f"Unreviewed Arabic-script canonical label: {raw!r}")
    elif (qualified := ta.render_qualified_native(raw)) is not None:
        if lang=="ta":
            return qualified, "generated_transliteration", "Requires manual review. Preserve native Tamil and translated qualifier."
        return sa.render_regional(raw,code,field=field,row=row)
    elif any(c.isalpha() and not ud.name(c,"").startswith("LATIN") for c in raw):
        raise ValueError(f"Unreviewed native canonical label: {raw!r}")
    # Exact repeated identical Roman alias only; all ambiguous qualifiers
    # or alternate names are retained as part of one localized field.
    pair = re.fullmatch(r"(.+?)\s*\((.+)\)",reading)
    if pair and policy.key(pair[1])==policy.key(pair[2]):
        reading = pair[1]
    result = roman_label(reading,lang)
    if validate(result,lang) != result:
        raise ValueError(f"Invalid {lang} label {raw!r} -> {result!r}")
    return result, "generated_transliteration", reason

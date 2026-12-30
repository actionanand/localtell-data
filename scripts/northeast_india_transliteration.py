"""North-East India names-only display rules, not a pronunciation dictionary."""
import re
import unicodedata as ud
from functools import lru_cache

import north_india_transliteration as north
import sanskrit_name_policy as policy
import sanskrit_transliteration as sa
import tamil_name_policy as ta
import west_india_transliteration as phonetics

PACKS = {"AS", "AR", "MN", "ML", "MZ", "NL", "SK", "TR"}
STATES = {
    "AS": ("Assam", "அசாம்", "असमः"),
    "AR": ("Arunachal Pradesh", "அருணாச்சலப் பிரதேசம்", "अरुणाचल प्रदेशः"),
    "MN": ("Manipur", "மணிப்பூர்", "मणिपुरम्"),
    "ML": ("Meghalaya", "மேகாலயா", "मेघालयम्"),
    "MZ": ("Mizoram", "மிசோரம்", "मिजोरमः"),
    "NL": ("Nagaland", "நாகாலாந்து", "नागालेण्डम्"),
    "SK": ("Sikkim", "சிக்கிம்", "सिक्किमम्"),
    "TR": ("Tripura", "திரிபுரா", "त्रिपुरा"),
}
# Visually inspected red city point labels, not blanket name overrides.
CITY_SA = {
    ("AS", 124): ("Dispur", "Kamrup Metropolitan", "town", 26.1409355, 91.7910265, "दिसपुरम्"),
    ("AR", 5): ("Itanagar", "Papum Pare", "city", 27.0979659, 93.6237291, "इटानगरम्"),
    ("NL", 60): ("Kohima", "Kohima", "city", 25.6618755, 94.1019156, "कोहीमा"),
}
# Provisional source readings for prominent places. Not attestations.
READINGS = {
    ("AS", "guwahati"): "Guvāhāṭī", ("AS", "dispur"): "Dispur",
    ("AS", "dibrugarh"): "Ḍibrūgaḍh", ("AS", "silchar"): "Silchar",
    ("AS", "tezpur"): "Tezpur", ("AS", "nagaon"): "Nagāon",
    ("AR", "itanagar"): "Īṭānagar", ("AR", "tawang"): "Tāvāṅ",
    ("MN", "imphal"): "Imphāl", ("ML", "shillong"): "Shillōṅ",
    ("MZ", "aizawl"): "Aizōl", ("NL", "kohima"): "Kohīmā",
    ("NL", "dimapur"): "Dīmāpur", ("SK", "gangtok"): "Gaṅṭok",
    ("TR", "agartala"): "Agartalā",
    ("ML", "sohra"): "Sohrā",
}
# Familiar display approximations; never mark these as attested on their own.
DISPLAY_READINGS = {
    ("AS","guwahati"): ("குவாஹாட்டி","गुवाहाटी"),
    ("AS","dibrugarh"): ("திப்ருகர்","डिब्रूगढ्"),
    ("AS","silchar"): ("சில்சர்","सिल्चर्"),
    ("AS","tezpur"): ("தேஜ்பூர்","तेज्पुर्"),
    ("AS","dispur"): ("திஸ்பூர்","दिस्पुर्"),
    ("AR","itanagar"): ("இடாநகர்","इटानगर्"),
    ("AR","tawang"): ("தவாங்","तावाङ्"),
    ("MN","imphal"): ("இம்பால்","इम्फाल्"),
    ("ML","shillong"): ("ஷில்லாங்","शिल्लोङ्"),
    ("MZ","aizawl"): ("ஐஜோல்","ऐजोल्"),
    ("NL","kohima"): ("கோஹிமா","कोहीमा"),
    ("NL","dimapur"): ("திமாபூர்","दीमापुर्"),
    ("SK","gangtok"): ("காங்டோக்","गाङ्टोक्"),
    ("TR","agartala"): ("அகர்தலா","अगरतला"),
}
SOHRA_SOURCE = "https://invest.meghalaya.gov.in/InvestibleProject.aspx"

# Exact source pairs in the checksum-pinned base, not unrestricted aliases.
PAIRS = {
    ("AS", "Bɑːgichɑː Ali (Garden Street) Area"): "Bāgichā Ali (Garden Street) Area",
    ("AS", "Dakhin Udaipur, Hojai, দখিন উদয়পুর"): "South Udaipur, Hojai",
    ("AS", "ریلوے کالونی (Railway Colony)"): "Railway Colony",
    ("AS", "উজান বজাৰ (Uzan Bazaar)"): "Uzān Bazaar",
    ("AS", "কোমোৰাগুৰি জুবিন চাৰিআলি (Komoraguri Zubeen Chariali)"): "Komoraguri Zubeen Chariali",
    ("AS", "খানাপাৰা (Khanapara)"): "Khānāpārā",
    ("AS", "গণেশগুৰি (Ganeshguri)"): "Gaṇeshguri",
    ("AS", "চান্দমাৰী (Chandmari)"): "Chāndmārī",
    ("AS", "জয়্গুখ্ব গাঁও (Joygorkha Village)"): "Joygorkha Village",
    ("AS", "টারজান গাঁও (Tarajan Village)"): "Tarajan Village",
    ("AS", "দেন্কা গাঁও (Denka Village)"): "Denka Village",
    ("AS", "না-মাতাপুং গাঁও (Na-Matapung Village)"): "Nā-Mātāpuṅ Village",
    ("AS", "নাৰেঙ্গী (Narengi)"): "Nāreṅgī",
    ("AS", "পল্টন বজাৰ (Paltan Bazaar)"): "Palṭan Bazaar",
    ("AS", "বেলতলা (Beltola)"): "Beltolā",
    ("AS", "ভাঙাগড় (Bhangagarh)"): "Bhāṅgāgaḍh",
    ("AS", "মায়ং (Mayang)"): "Māyāṅ",
    ("TR", "পশ্চিম কালাজরি R.F. পার্ট (Paschim Kalajari R.F. Part / West Kalajari R.F. Part)"): "West Kalajari R.F. Part",
}
PAIRS = {(c, ud.normalize("NFC", raw)): reading for (c, raw), reading in PAIRS.items()}
DIRECTION_PAIRS = {
    ("AR", "chumi gyatse (n)"): "Chumi Gyatse (North)",
    ("AR", "chumi gyatse (s)"): "Chumi Gyatse (South)",
    ("NL", "ongpangkong (n)"): "Ongpangkong (North)",
    ("NL", "ongpangkong (s)"): "Ongpangkong (South)",
}
# English descriptive tokens only, not generic replacements inside names.
TERMS_TA = {**north.TERMS_TA, "circle": "வட்டம்", "region": "வட்டாரம்",
    "hills": "மலைகள்", "garden": "தோட்டம்", "bazaar": "சந்தை", "bazar": "சந்தை",
    "point": "இடம்", "airfield": "விமானத் தளம்", "refinery": "சுத்திகரிப்பு ஆலை",
    "defunct": "செயல்படாத", "mile": "மைல்", "including": "உட்பட",
    "town": "நகரம்", "city": "நகரம்", "railway": "இரயில்வே",
    "forest": "காடு", "reserve": "பாதுகாக்கப்பட்ட", "river": "ஆறு",
    "centre": "மையம்", "center": "மையம்", "extension": "விரிவாக்கம்"}
TERMS_SA = {**north.TERMS_SA, "circle": "मण्डलम्", "region": "प्रदेशः",
    "hills": "गिरयः", "garden": "उद्यानम्", "bazaar": "आपणः", "bazar": "आपणः",
    "point": "स्थलम्", "airfield": "विमानक्षेत्रम्", "refinery": "शोधनागारम्",
    "defunct": "निष्क्रियम्", "mile": "मील्", "including": "सहितम्",
    "railway": "रेलमार्गः", "forest": "वनम्", "reserve": "आरक्षित",
    "river": "नदी", "centre": "केन्द्रम्", "center": "केन्द्रम्",
    "extension": "विस्तारः", "street": "वीथी", "market": "आपणः"}
PHRASES = {
    "administrative area": ("நிர்வாகப் பகுதி", "प्रशासनक्षेत्रम्"),
    "approximate nearby": ("தோராயமான அருகிலுள்ள இடம்", "समीपस्थम् अनुमानितं स्थलम्"),
    "hydro-electric": ("நீர்மின்", "जलविद्युत्"),
    "railway colony": ("இரயில்வே குடியிருப்பு", "रेलमार्गावासक्षेत्रम्"),
}
ACRONYMS = set("HQ ADC EAC SDO PHC CADC PWD IRB VIP ITC RF NV BOC NK IB KK TS VK AG GB".split())
# Case-insensitive Roman numerals only at suffix positions. A leading
# initial (V. Haipijang), or a single letter in brackets, is not a number.
SUFFIX_NUM = re.compile(r"(?i)(?<=\S)([ -]+)(I|II|III|IV|V|VI|VII|VIII|IX|X)(?=\s*(?:$|\)|\(|&|/|,))")
AFTER_PART = re.compile(r"(?i)\b(part|phase|ward|block|sector)[ -]*(I|II|III|IV|V|VI|VII|VIII|IX|X)\b")
AFTER_AND = re.compile(r"(?i)([0-9]\s*[&/]\s*)(I|II|III|IV|V|VI|VII|VIII|IX|X)(?=\s*(?:$|\)|\(|,))")
ROMAN = north.ROMAN
ACCENTS = str.maketrans({"á":"ā","à":"ā","â":"ā","ê":"ē","î":"ī","ô":"ō","û":"ū",
                        "é":"e","è":"e","í":"i","ó":"o","ú":"u","ï":"i","ĩ":"i",
                        "ü":"u","ö":"o","ã":"ā"})
# Regional default takes spelling seriously; does not insert Sanskrit
# nominative endings or apply Hindi schwa deletion. Sanskrit cannot
# represent all NE phonemic contrasts (tone, vowel quality, etc.).
VOWELS = {**phonetics.VOWELS, "e":("ए","े","எ","ெ"), "o":("ओ","ो","ஒ","ொ")}
CONS = {**phonetics.CONS, "th":("थ","த"), "ng":("ङ्ग","ங்க"),
        "ḻ":("ळ","ழ"), "ṟ":("र","ற")}
TOKENS = sorted(VOWELS.keys() | CONS.keys(),key=lambda x:(-len(x),x))


def validate(value, lang):
    return north.validate(value, lang)


def initials(raw, lang):
    result=".".join(phonetics.INITIALS[lang=="sa"][ord(c)-65] for c in raw.upper())
    return policy.orthography(result) if lang=="sa" else result


@lru_cache(maxsize=65536)
def word(raw, code, lang):
    key = raw.casefold()
    terms = TERMS_TA if lang=="ta" else TERMS_SA
    if (code,key) in DISPLAY_READINGS:
        return DISPLAY_READINGS[code,key][lang=="sa"]
    if key in terms and key not in {"no","number"}:
        return terms[key]
    if raw.isascii() and raw.isalpha() and (len(raw)==1 or raw in ACRONYMS):
        return initials(raw, lang)
    w = READINGS.get((code,key),key).casefold().translate(ACCENTS)
    w = w.replace("aa","ā").replace("ee","ī").replace("oo","ū").replace("ii","ī").replace("uu","ū")
    # Mizo aw has a rounded back vowel; Khasi/Mizo ng is a velar nasal.
    # For the other packs only resolve final ng or an obvious nasal cluster;
    # retain medial ng as an approximation unless a source reading says otherwise.
    if code=="MZ":
        w = w.replace("āw","ō").replace("aw","ō")
    if code in {"MZ","ML"}:
        w = w.replace("ng","ṅ")
    else:
        w = re.sub(r"ng(?=$|[kgpbtdmnlsrh])","ṅ",w)
    w = re.sub(r"n(?=[kg])","ṅ",w)
    w = re.sub(r"n(?=[ṭḍ])","ṇ",w)
    w = re.sub(r"n(?=ch|j)","ñ",w)
    out, pending = [], False
    virama = "்" if lang=="ta" else "्"
    while w:
        token = next((t for t in TOKENS if w.startswith(t)),None)
        if token is None:
            raise ValueError(f"Unmapped Roman sequence {raw!r}: {w!r}")
        w=w[len(token):]
        if token in VOWELS:
            si,sd,ti,td=VOWELS[token]
            out.append((td if pending else ti) if lang=="ta" else (sd if pending else si))
            pending=False
        else:
            if pending:out.append(virama)
            c=CONS[token][lang=="ta"]
            # Tamil alveolar nasal is conventional at a word end or medially
            # after a vowel, not at the beginning.
            if lang=="ta" and token=="n" and out and not pending:c="ன"
            out.append(c);pending=True
    if pending:out.append(virama)
    result="".join(out)
    return policy.orthography(result) if lang=="sa" else ud.normalize("NFC",result)


def roman_label(value, code, lang):
    if code=="AS":
        value=re.sub(r"(?i)\bpt(?=\b|[-.])","Part",value)
    value=AFTER_PART.sub(lambda m:m[1]+" "+ta.ROMAN_NUMERALS[m[2].upper()],value)
    value=SUFFIX_NUM.sub(lambda m:m[1]+ta.ROMAN_NUMERALS[m[2].upper()],value)
    value=AFTER_AND.sub(lambda m:m[1]+ta.ROMAN_NUMERALS[m[2].upper()],value)
    value=re.sub(r"(?i)\b(\d+)(?:st|nd|rd|th)(?=\s*mile\b)",
                 lambda m:m[1]+(" ஆம்" if lang=="ta" else " क्रमाङ्कः"),value)
    # Number marker only when a numeric identifier follows. Mizo No-aotlah
    # contains a proper-name component, not the English abbreviation.
    value=re.sub(r"(?i)\b(?:no\.?|number)(?=\s*\d)",
                 "எண் " if lang=="ta" else "संख्या ",value)
    # Never erase the distance or ID number. The unit/descriptor remains.
    value=value.translate(str.maketrans({"&":" and ","_":" ","@":" / ","#":" - ","`":"'"}))
    for phrase, names in PHRASES.items():
        value=re.sub(r"(?i)\b"+re.escape(phrase)+r"\b",names[lang=="sa"],value)
    value=ROMAN.sub(lambda m:word(m[0],code,lang),value)
    value=" ".join(value.split())
    if re.fullmatch(r"[\d /.-]+",value):
        value=("எண் " if lang=="ta" else "संख्या ")+value
    return ud.normalize("NFC",value)


def render(raw, code, lang, *, field="name", row=None):
    if code not in PACKS or lang not in {"ta","sa"}:
        raise ValueError("Unsupported North-East pack/language")
    row=row or {}
    raw=ud.normalize("NFC",raw.strip())
    state,tamil,sanskrit=STATES[code]
    if (raw==state and row.get("state")==state and
            (field=="state" or field=="name" and row.get("place_type")=="administrative_boundary"
             and str(row.get("admin_level"))=="4")):
        return (tamil if lang=="ta" else sanskrit), "verified_name", "Attested state label. "+(north.SOI_TA if lang=="ta" else north.SOI_SA)
    city=CITY_SA.get((code,row.get("id")))
    if (lang=="sa" and city and field=="name" and row.get("state")==state and
            (raw,row.get("district"),row.get("place_type"),row.get("latitude"),row.get("longitude"))==city[:5]):
        return city[5],"verified_name","Attested city point label. "+north.SOI_SA
    reading=PAIRS.get((code,raw),raw)
    reason="Requires manual review. Generated from canonical spelling; exact local phonemes and tone are not independently confirmed."
    if (code=="ML" and field=="name" and row.get("id")==5 and
            row.get("state")==state and row.get("district")=="East Khasi Hills" and
            row.get("sub_district")=="Shella Bholaganj" and row.get("place_type")=="town" and
            (row.get("latitude"),row.get("longitude"))==(25.2777336,91.7292416) and
            raw=="Sohra (Cherrapunji)"):
        reading="Sohra"
        reason="Requires manual review. Government of Meghalaya confirms the same place; retain native Sohra, verify pronunciation. "+SOHRA_SOURCE
    elif reading!=raw:
        reason="Requires manual review. Inspected canonical native/Roman pair; confirm pronunciation and alias equivalence."
    elif (code,raw.casefold()) in DIRECTION_PAIRS:
        reading=DIRECTION_PAIRS[code,raw.casefold()]
        reason="Requires manual review. Paired directional qualifiers retained; verify pronunciation."
    elif any(c.isalpha() and not ud.name(c,"").startswith("LATIN") for c in raw):
        raise ValueError(f"Unreviewed native canonical label: {raw!r}")
    pair=re.fullmatch(r"(.+?)\s*\((.+)\)",reading)
    if pair and policy.key(pair[1])==policy.key(pair[2]):
        reading=pair[1]
    result=roman_label(reading,code,lang)
    if validate(result,lang)!=result:
        raise ValueError(f"Invalid {lang} label {raw!r} -> {result!r}")
    return result,"generated_transliteration",reason

"""Sanskrit display orthography shared across Indian localized-name packs.

Not a Hindi translation or a blanket rename to ancient Sanskrit toponyms.
Use familiar Sanskrit names/terms, explicit virama for retained terminal
consonants, and approximations in the Sanskrit sound inventory for foreign
proper names. Never change base identities or treat a transliteration as
independently verified Sanskrit evidence.
"""
import re
import unicodedata as ud

# Precisely scoped spelling decisions. Modern identities are retained; compounds
# are Sanskritized only where their roots are recognizable. Based on Sanskrit
# orthography described in Cambridge Introduction to Sanskrit, ch. 1, and the
# project decision to write Gujarāt explicitly as गुजरात्.
EXACT = {
    "gujarat": "गुजरात्", "maharashtra": "महाराष्ट्रम्", "goa": "गोवा",
    "andaman and nicobar islands": "अण्डमान् एवं निकोबार् द्वीपसमूहः",
    "andaman": "अण्डमान्", "nicobar": "निकोबार्",
    "north and middle andaman": "उत्तर-मध्य-अण्डमान्",
    "south andaman": "दक्षिण-अण्डमान्", "car nicobar": "कार् निकोबार्",
    "great nicobar": "बृहत् निकोबार्", "little andaman": "लघु अण्डमान्",
    "sri vijaya puram": "श्रीविजयपुरम्", "sri vijaya puram tehsil": "श्रीविजयपुरम् उपजनपदः",
    "daman": "दमन्", "diu": "दीव्", "simbor": "सिम्बोर्",
    "dadra and nagar haveli and daman and diu": "दादरा एवं नगर हवेली तथा दमन् एवं दीव्",
    "dadra and nagar haveli": "दादरा एवं नगर हवेली",
    "ahmedabad": "अहमदाबाद्", "surat": "सूरत्", "rajkot": "राजकोट्",
    "anand": "आणन्द्", "botad": "बोटाद्", "dahod": "दाहोद्", "dang": "डाङ्ग्",
    "bharuch": "भरूच्", "kutch": "कच्छ्", "patan": "पाटण्",
    "junagadh": "जूनागढ्", "porbandar": "पोरबन्दर्",
    "valsad": "वलसाड्", "vav-tharad": "वाव्-थराद्",
    "gandhinagar": "गान्धीनगरम्", "jamnagar": "जामनगरम्",
    "bhavnagar": "भावनगरम्", "surendranagar": "सुरेन्द्रनगरम्",
    "mahisagar": "महीसागर्", "panchmahal": "पञ्चमहल्",
    "devbhumi dwaraka": "देवभूमि द्वारका", "gir somnath": "गिर् सोमनाथः",
    "somnath": "सोमनाथः", "bhuj": "भुज्", "gandhidham": "गान्धीधाम",
    "ahilyanagar": "अहिल्यानगरम्", "ahilyanagar district": "अहिल्यानगरम् जनपदः",
    "mumbai": "मुम्बई", "mumbai city district": "मुम्बई नगरजनपदः",
    "mumbai suburban district": "मुम्बई उपनगरजनपदः",
    "chhatrapati sambhajinagar": "छत्रपति सम्भाजीनगरम्",
    "nagpur": "नागपुरम्", "chandrapur": "चन्द्रपुरम्",
    "solapur": "सोलापुरम्", "kolhapur": "कोल्हापुरम्", "pandharpur": "पण्ढरपुरम्",
    "ratnagiri": "रत्नागिरिः", "sindhudurg": "सिन्धुदुर्गम्",
    "jalgaon": "जलगाव्", "pimpalgaon": "पिम्पलगाव्", "borgaon": "बोरगाव्",
    "wadgaon": "वडगाव्", "dongargaon": "डोङ्गरगाव्", "malegaon": "मालेगाव्",
    "sawargaon": "सावरगाव्", "beed": "बीड्", "latur": "लातूर्",
    "nanded": "नान्देड्", "nandurbar": "नन्दुरबार्", "nashik": "नाशिक्",
    "palghar": "पालघर्", "raigad": "रायगड्", "washim": "वाशिम्",
    "yavatmal": "यवतमाळ्", "dharashiv": "धाराशिव्", "mahabaleshwar": "महाबलेश्वरः",
    "trimbakeshwar": "त्र्यम्बकेश्वरः", "sangameshwar": "सङ्गमेश्वरः",
    "tuljapur": "तुळजापुरम्", "akkalkot": "अक्कलकोट्",
    "kalyan": "कल्याण्", "panvel": "पनवेल्", "ganeshpur": "गणेशपुरम्",
    "gandhi": "गान्धी", "gandhi nagar": "गान्धीनगरम्",
    "shastri": "शास्त्री", "shastri nagar": "शास्त्रीनगरम्",
    "govind": "गोविन्द्", "govind nagar": "गोविन्दनगरम्",
    "krishna nagar": "कृष्णनगरम्", "vijay nagar": "विजयनगरम्",
    "north goa": "उत्तर-गोवा", "south goa": "दक्षिण-गोवा",
    "khanvel char rasta": "खानवेल् चतुष्पथः",
    "tamil nadu": "तमिळ् नाडु", "kerala": "केरलम्", "karnataka": "कर्णाटकम्",
    "andhra pradesh": "आन्ध्रप्रदेशः", "telangana": "तेलङ्गाणा",
    "lakshadweep": "लक्षद्वीपः", "puducherry": "पुदुच्चेरी",
    "bengaluru north": "उत्तर-बेङ्गळूरु", "bengaluru south": "दक्षिण-बेङ्गळूरु",
    "bengaluru urban": "बेङ्गळूरु नगरक्षेत्रम्",
    "mysuru district": "मैसूरु जनपदः",
    "east godavari": "पूर्व-गोदावरी", "west godavari": "पश्चिम-गोदावरी",
}

# Standalone descriptive terms rather than Hindi loan-word spellings.
# For example taluka and tehsil refer to a subdistrict in this dataset, while
# a genuine locality called Mandal must not be translated as an admin role.
# Generic role translation is separate from recognizing a proper name.
TERMS = {
    "district": "जनपदः", "subdistrict": "उपजनपदः", "taluk": "उपजनपदः",
    "taluka": "उपजनपदः", "tehsil": "उपजनपदः", "tahsil": "उपजनपदः",
    "village": "ग्रामः", "town": "नगरम्", "city": "नगरम्", "nagar": "नगरम्",
    "colony": "आवासक्षेत्रम्", "layout": "आवासक्षेत्रम्",
    "sector": "विभागः", "block": "खण्डः", "ward": "प्रभागः",
    "road": "मार्गः", "street": "वीथी", "camp": "शिबिरम्",
    "urban": "नगरक्षेत्रम्", "rural": "ग्रामक्षेत्रम्",
    "railway": "रेलमार्गः", "bazaar": "आपणः", "market": "आपणः",
    "housing": "आवासः", "estate": "परिसरः", "industrial": "औद्योगिक",
    "township": "आवासनगरम्", "society": "समूहः", "park": "उद्यानम्",
    "island": "द्वीपः", "islands": "द्वीपसमूहः", "bay": "उपसागरः",
    "beach": "समुद्रतटः", "fort": "दुर्गः", "jetty": "नौकाघट्टः",
    "point": "स्थलम्", "gate": "द्वारम्", "valley": "उपत्यका",
    "north": "उत्तरक्षेत्रम्", "south": "दक्षिणक्षेत्रम्",
    "east": "पूर्वक्षेत्रम्", "west": "पश्चिमक्षेत्रम्", "central": "मध्यभागः",
}

# Only replace output words as terminology when the original contains the
# corresponding source token (or a directly matching native common term).
# This avoids turning proper-name substrings into unrelated Sanskrit words.
LEGACY_TERMS = {
    "district": ("जनपद", "जनपदः"), "subdistrict": ("उपजनपदः",),
    "taluk": ("तालुक", "तालुका", "तालुक्"), "taluka": ("तालुक", "तालुका", "तालुक्"),
    "tehsil": ("तहसील", "तहसील्"), "tahsil": ("तहसील", "तहसील्"),
    "village": ("ग्रामः",), "town": ("नगरम्",), "city": ("नगर", "नगरम्"),
    "nagar": ("नगर", "नगर्", "नगरम्"),
    "colony": ("कॉलोनी", "कॉलनी", "कोलोनी", "कोलोन्य्", "कोलोन्य"),
    "layout": ("लेआउट्", "लेआउट"), "sector": ("सेक्टर्", "सेक्टर"),
    "block": ("ब्लॉक्", "ब्लॉक"), "ward": ("प्रभागः",),
    "road": ("मार्गः",), "street": ("वीथी",), "camp": ("शिबिरम्",),
    "urban": ("नगरीय", "नगरीयम्"), "rural": ("ग्रामीण", "ग्रामीणम्"),
    "railway": ("रेलवे",), "bazaar": ("बाज़ार", "बाजार", "बाज़ार्", "बाजार्"),
    "market": ("मार्केट्", "मार्केट"), "housing": ("आवास",), "estate": ("परिसर",),
    "industrial": ("औद्योगिक",), "township": ("आवासीय नगर",), "society": ("सोसायटी",),
    "park": ("उद्यानम्",), "island": ("द्वीपः",), "islands": ("द्वीपाः", "द्वीपसमूहः"),
    "bay": ("खाड़ी", "उपसागरः"), "beach": ("समुद्रतटः",), "fort": ("दुर्गः",),
    "jetty": ("घाट", "नौकास्थानम्"), "point": ("स्थलम्",), "gate": ("द्वारम्",),
    "valley": ("उपत्यका",), "north": ("उत्तर",), "south": ("दक्षिण",),
    "east": ("पूर्व",), "west": ("पश्चिम",), "central": ("मध्य",),
}
NATIVE_COMMON = {
    "कॉलनी": "आवासक्षेत्रम्", "कोलोनी": "आवासक्षेत्रम्", "कॉलोनी": "आवासक्षेत्रम्",
    "કોલોની": "आवासक्षेत्रम्", "पार्क": "उद्यानम्", "નગર": "नगरम्", "नगर": "नगरम्",
}
# Sanskrit equivalents for non-Sanskrit phonemes used in Devanagari imports.
# Retain ळ (retroflex lateral) for local proper names. Do not claim the resulting
# approximate transliteration preserves every foreign phoneme exactly.
SCRIPT_MAP = str.maketrans({"़": "", "ऴ": "ळ", "ऱ": "र", "ऩ": "न",
                            "ऑ": "ओ", "ऍ": "ए", "ॉ": "ो", "ॅ": "े",
                            "ऎ": "ए", "ऒ": "ओ", "ॆ": "े", "ॊ": "ो"})
ROMAN_FINAL = re.compile(r"[bcdfghjklmnpqrstvwxzṅñṇṭḍḷśṣ]$", re.I)
BARE_CONSONANT = re.compile(r"[क-हळ]$")
ROMAN_WORD = re.compile(r"[A-Za-zāīūṛēōṅñṇṭḍḷśṣ]+", re.I)


def key(value):
    return " ".join(ud.normalize("NFC", value).casefold().split())


def orthography(value):
    return ud.normalize("NFC", ud.normalize("NFC",value).translate(SCRIPT_MAP))


def word_override(raw):
    return EXACT.get(key(raw)) or TERMS.get(key(raw))


def contains_token(raw, token):
    return re.search(r"(?<![^\W\d_])" + re.escape(token) + r"(?![^\W\d_])", key(raw)) is not None


def substitute_words(value, old, new):
    return re.sub(r"(?<!\S)" + re.escape(old) + r"(?=$|[\s,.)/–-])", new, value)


def apply(raw, old, code, *, native_terminal=False):
    """Return a Sanskrit-first display spelling; independent source identity unchanged.

    Existing exact Sanskrit-source labels should be passed over by the caller.
    Native-terminal inference is for Marathi/Gujarati only; other Indic scripts
    can have real terminal inherent vowels. Roman spellings supply phonetic
    evidence, not a Sanskrit grammatical declension.
    """
    k = key(raw)
    explicit = word_override(k)
    if explicit is not None:
        return orthography(explicit)
    value = old
    # Keep numeric identifiers and translate English ordinal suffixes instead
    # of treating "st", "nd", "rd" and "th" as parts of a proper name.
    ordinal = re.match(r"^(\d+)(?:st|nd|rd|th)(?=\s)",k)
    if ordinal:
        number=ordinal[1]
        prefix=re.match(r"^"+re.escape(number)+r"[\u0900-\u097f]+(?=\s)",value)
        if prefix:
            value=number+"तम"+value[prefix.end():]
    # When source/output are aligned simple words, carry exact reviewed spelling
    # into compound labels and retain final consonants explicitly.
    src = k.split()
    dst = value.split()
    if len(src) == len(dst):
        out = []
        for a,b in zip(src,dst):
            override = word_override(a)
            if override is not None:
                b = override
            elif ROMAN_WORD.fullmatch(a) and ROMAN_FINAL.search(a) and BARE_CONSONANT.search(b):
                b += "्"
            out.append(b)
        value = " ".join(out)
    for word, alternatives in LEGACY_TERMS.items():
        if contains_token(k,word):
            for previous in alternatives:
                value = substitute_words(value, previous, TERMS[word])
    for token, term in NATIVE_COMMON.items():
        if token in re.split(r"[\s()/,]+",raw):
            alternatives = (("कॉलनी","कॉलोनी","कोलोनी") if term=="आवासक्षेत्रम्"
                            else ("पार्क",) if term=="उद्यानम्" else ("नगर",))
            for previous in alternatives:
                value = substitute_words(value, previous, term)
    value = orthography(value)
    # For a purely regional native label, Gujarati/Marathi final schwas are
    # commonly absent. Only infer a terminal virama on a bare final consonant
    # where native input has it and the label is not a reviewed Sanskrit form.
    # Roman aliases provide stronger final-consonant evidence.
    if native_terminal and code in {"GJ","MH"}:
        alias = re.search(r"\(([^()]*)\)$", raw)
        phonetic = alias[1].strip() if alias and ROMAN_FINAL.search(alias[1].strip()) else None
        native_tail = bool(re.search(r"[\u0a95-\u0ab9\u0915-\u0939]$",raw.strip()))
        if (phonetic or native_tail) and BARE_CONSONANT.search(value):
            value += "्"
    return value

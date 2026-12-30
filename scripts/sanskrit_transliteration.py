"""Sanskrit-display proper names in Devanagari, not official-name determinations.

Prefer exact reviewed conventional spellings, otherwise transliterate the original
label (never the generated Tamil sidecar). Romanized Indian names are ambiguous;
preserve source provenance and make generated approximations auditable.
"""
import re
import unicodedata as ud

# Reviewed regional display spellings; not a claim of an official Sanskrit name.
STATES_AND_DISTRICTS = {
    "Tamil Nadu":"तमिळ् नाडु", "Puducherry":"पुदुच्चेरी", "Kerala":"केरलम्",
    "Karnataka":"कर्णाटकम्", "Andhra Pradesh":"आन्ध्रप्रदेशः",
    "Telangana":"तेलङ्गाणा", "Lakshadweep":"लक्षद्वीपः",
    "Ariyalur":"अरियलूर्", "Chengalpattu":"चेङ्गल्पट्टु", "Chennai":"चेन्नै",
    "Coimbatore":"कोयम्बत्तूर्", "Cuddalore":"कडलूर्", "Dharmapuri":"धर्मपुरी",
    "Dindigul":"दिण्डिगुल्", "Erode":"ईरोड्", "Kallakurichi":"कळ्ळक्कुरिच्चि",
    "Kanchipuram":"काञ्चीपुरम्", "Kanniyakumari":"कन्याकुमारी", "Karur":"करूर्",
    "Krishnagiri":"कृष्णगिरि", "Madurai":"मदुरै", "Mayiladuthurai":"मयिलाडुतुरै",
    "Nagapattinam":"नागपट्टिनम्", "Namakkal":"नामक्कल्", "Nilgiris":"नीलगिरिः",
    "Perambalur":"पेरम्बलूर्", "Pudukkottai":"पुदुक्कोट्टै",
    "Ramanathapuram":"रामनाथपुरम्", "Ranipet":"राणीपेट्", "Salem":"सेलम्",
    "Sivagangai":"शिवगङ्गै", "Tenkasi":"तेन्काशि", "Thanjavur":"तञ्जावूर्",
    "Theni":"तेनि", "Thiruvallur":"तिरुवळ्ळूर्", "Thiruvarur":"तिरुवारूर्",
    "Thoothukudi":"तूत्तुक्कुडि", "Tiruchirappalli":"तिरुच्चिराप्पळ्ळि",
    "Tirunelveli":"तिरुनेल्वेलि", "Tirupattur":"तिरुप्पत्तूर्",
    "Tiruppur":"तिरुप्पूर्", "Tiruvannamalai":"तिरुवण्णामलै",
    "Vellore":"वेलूर्", "Viluppuram":"विऴुप्पुरम्", "Virudhunagar":"विरुदुनगर्",
    "Karaikal":"कारैक्काल्",
    "Alappuzha":"आलप्पुऴा", "Ernakulam":"एर्णाकुलम्", "Idukki":"इडुक्कि",
    "Kannur":"कण्णूर्", "Kasaragod":"कासरगोड्", "Kollam":"कोल्लम्",
    "Kottayam":"कोट्टयम्", "Kozhikode":"कोऴिक्कोड्", "Malappuram":"मलप्पुरम्",
    "Palakkad":"पालक्काड्", "Pathanamthitta":"पत्तनंतिट्टा",
    "Thiruvananthapuram":"तिरुवनन्तपुरम्", "Thrissur":"तृश्शूर्", "Wayanad":"वयनाड्",
    "Bagalkote":"बागलकोटे", "Ballari":"बळ्ळारि", "Belagavi":"बेळगावि",
    "Bengaluru North":"बेङ्गळूरु उत्तर", "Bengaluru South":"बेङ्गळूरु दक्षिण",
    "Bengaluru Urban":"बेङ्गळूरु नगरीय", "Bidar":"बीदर्",
    "Chamarajanagar":"चामराजनगरम्", "Chikkaballapura":"चिक्कबळ्ळापुर",
    "Chikkamagaluru":"चिक्कमगळूरु", "Chitradurga":"चित्रदुर्गम्",
    "Dakshina Kannada":"दक्षिण कन्नड", "Davanagere":"दावणगेरे", "Dharwad":"धारवाड्",
    "Gadag":"गदग्", "Hassan":"हासन्", "Haveri":"हावेरि", "Kalaburagi":"कलबुरगि",
    "Kodagu":"कोडगु", "Kolar":"कोलार्", "Koppal":"कोप्पळ्",
    "Mandya":"मण्ड्य", "Mysuru District":"मैसूरु जनपदः", "Raichur":"रायचूर्",
    "Shimoga":"शिमोगा", "Tumakuru":"तुमकूरु", "Udupi":"उडुपि",
    "Uttara Kannada":"उत्तर कन्नड", "Vijayanagara":"विजयनगरम्",
    "Vijayapura":"विजयपुरम्", "Yadgir":"यादगिरि",
    "Alluri Sitharama Raju":"अल्लूरि सीताराम राजु", "Anakapalli":"अनकापल्लि",
    "Anantapuram":"अनन्तपुरम्", "Annamayya":"अन्नमय्य", "Bapatla":"बापट्ल",
    "Chittoor":"चित्तूर्", "East Godavari":"पूर्व गोदावरी", "Eluru":"एलूरु",
    "Guntur":"गुण्टूर्", "Kakinada":"काकिनाडा", "Konaseema":"कोनसीमा",
    "Krishna":"कृष्णा", "Kurnool":"कर्नूल्", "Markapuram":"मार्कापुरम्",
    "NTR":"एन.टी.आर.", "Nandyal":"नन्द्याल्", "Palnadu":"पल्नाडु",
    "Parvathipuram Manyam":"पार्वतीपुरम् मान्यम्", "Polavaram":"पोलवरम्",
    "Prakasam":"प्रकाशम्", "Sri Potti Sriramulu Nellore":"श्री पोट्टि श्रीरामुलु नेल्लूर्",
    "Sri Sathya Sai":"श्री सत्य सायि", "Srikakulam":"श्रीकाकुलम्",
    "Tirupati":"तिरुपति", "Visakhapatnam":"विशाखापट्टणम्", "Vizianagaram":"विजयनगरम्",
    "West Godavari":"पश्चिम गोदावरी", "YSR Kadapa":"वाई.एस्.आर्. कडपा",
    "Adilabad":"आदिलाबाद्", "Bhadradri Kothagudem":"भद्राद्रि कोत्तगूडेम्",
    "Hanumakonda":"हनुमकोण्डा", "Hyderabad":"हैदराबाद्", "Jagtial":"जगित्याल्",
    "Jangaon":"जनगाम्", "Jayashankar Bhupalapally":"जयशङ्कर भूपालपल्लि",
    "Jogulamba Gadwal":"जोगुलाम्बा गद्वाल्", "Kamareddy":"कामारेड्डि",
    "Karimnagar":"करीमनगर्", "Khammam":"खम्मम्",
    "Kumuram Bheem Asifabad":"कुमुरम् भीम् आसिफाबाद्", "Mahabubabad":"महबूबाबाद्",
    "Mahabubnagar":"महबूबनगर्", "Mancherial":"मञ्चेरियाल्", "Medak":"मेडक्",
    "Medchal–Malkajgiri":"मेड्चल्–मल्काजगिरि", "Mulugu":"मुलुगु",
    "Nagarkurnool":"नागरकर्नूल्", "Nalgonda":"नल्गोण्डा", "Narayanpet":"नारायणपेट्",
    "Nirmal":"निर्मल्", "Nizamabad":"निजामाबाद्", "Peddapalli":"पेद्दपल्लि",
    "Rajanna Sircilla":"राजन्न सिरिसिल्ला", "Ranga Reddy":"रङ्गा रेड्डि",
    "Sangareddy":"सङ्गारेड्डि", "Siddipet":"सिद्दिपेट्", "Suryapet":"सूर्यापेट्",
    "Vikarabad":"विकाराबाद्", "Wanaparthy":"वनपर्ति", "Warangal":"वरङ्गल्",
    "Yadadri Bhuvanagiri":"यादाद्रि भुवनगिरि",
}
COMMON = {
    "Bengaluru":"बेङ्गळूरु", "Bangalore":"बेङ्गलूर्", "Mysuru":"मैसूरु",
    "Mysore":"मैसूर्", "Mangaluru":"मङ्गळूरु", "Mangalore":"मङ्गलूर्",
    "Hubballi":"हुब्बळ्ळि", "Hubli":"हुब्लि", "Shivamogga":"शिवमोग्ग",
    "Whitefield":"व्हाइट्फील्ड्", "Bidare Agrahara":"बिदरे अग्रहारम्",
    "Sujಞnahalli":"सुज्ञनहळ्ळि", "Srirangapatna":"श्रीरङ्गपट्टण",
    "Kochi":"कोच्चि", "Cochin":"कोच्चि", "Trivandrum":"तिरुवनन्तपुरम्",
    "Guruvayur":"गुरुवायूर्", "Guruvayoor":"गुरुवायूर्", "Munnar":"मून्नार्",
    "Vijayawada":"विजयवाडा", "Tirumala":"तिरुमल", "Amaravati":"अमरावती",
    "Nellore":"नेल्लूर्", "Secunderabad":"सिकन्दरबाद्", "Srisailam":"श्रीशैलम्",
    "Swamyvilai":"स्वामिविळै", "Nainaputhoor":"नैनापुदूर्", "Osaravilai":"ओसरविळै",
    "Rameswaram":"रामेश्वरम्", "Rameshwaram":"रामेश्वरम्", "Srirangam":"श्रीरङ्गम्",
    "Swamimalai":"स्वामिमलै", "Kanyakumari":"कन्याकुमारी", "Nagercoil":"नागरकोयिल्",
    "Kalkulam":"कल्कुलम्", "Agastheeswaram":"अगस्तीश्वरम्",
    "Pondicherry":"पाण्डीचेरी", "Mahé":"माहे", "Yanam":"यानम्",
    "Kavaratti":"कवरत्ति", "Agatti":"अगत्ति", "Amini":"अमिनि",
    "Andrott":"अन्द्रोत्त्", "Kadmat":"कडमत्", "Kalpeni":"कल्पेनि",
    "Kiltan":"किल्तान्", "Kiltān":"किल्तान्", "Minicoy":"मिनिकॉय्",
    "Bitra":"बित्रा", "Chetlat":"चेत्लत्", "Bangaram":"बङ्गारम्",
}
# Distinguish generic standalone words from proper-name roots, never translate
# parts of a proper name solely because they resemble an English word.
TERMS = {
    "north":"उत्तर", "south":"दक्षिण", "east":"पूर्व", "west":"पश्चिम",
    "central":"मध्य", "district":"जनपदः", "taluk":"तालुक", "taluka":"तालुक",
    "mandal":"मण्डलम्", "village":"ग्रामः", "town":"नगरम्", "city":"नगरम्",
    "urban":"नगरीय", "rural":"ग्रामीण", "ward":"प्रभागः", "panchayat":"पञ्चायत्",
    "nagar":"नगर्", "road":"मार्गः", "street":"वीथी", "colony":"कॉलोनी",
    "camp":"शिबिरम्", "island":"द्वीपः", "islands":"द्वीपाः",
    "sector":"सेक्टर्", "block":"ब्लॉक्", "layout":"लेआउट्",
    "sri":"श्री", "shri":"श्री", "krishna":"कृष्ण", "lakshmi":"लक्ष्मी",
    "ganesh":"गणेश", "ganapathi":"गणपति", "venkateswara":"वेङ्कटेश्वर",
    "ram":"राम्", "rama":"राम", "raja":"राजा", "shiva":"शिव",
    "siva":"शिव", "govinda":"गोविन्द", "saraswati":"सरस्वती",
}
REVIEWED = {ud.normalize("NFC", k).casefold():v for k,v in (STATES_AND_DISTRICTS|COMMON).items()}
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
ACCENTS = str.maketrans({"é":"e","è":"e","á":"a","à":"ā","ó":"o","í":"i","ú":"u","ü":"u"})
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

def roman_word(word,code):
    raw=word
    if raw.isascii() and raw.isalpha() and (len(raw)==1 or raw.isupper() and len(raw)<=5 and
            (not any(c in "AEIOU" for c in raw) or raw in {"AP","GP","BHEL","HITEC","NTR","YSR","RTC","RFP","RF","HP","NH","AD","BC","SC","ST","VSP","RMC"})):
        return ".".join(INITIALS[c] for c in raw.upper())
    k=key(raw)
    if k in REVIEWED:return REVIEWED[k]
    if k in TERMS:return TERMS[k]
    w=k.replace("s̆","ś").translate(ACCENTS)
    w=w.replace("aa","ā").replace("ee","ī").replace("ii","ī").replace("oo","ū").replace("uu","ū")
    w=w.replace("thth","tt").replace("tth","tt").replace("dhdh","dd")
    # Source spelling hints apply to the entire word's suffix, not an
    # arbitrary substring; never invent or drop a root.
    for ending in sorted(SUFFIXES[code],key=lambda v:(-len(v),v)):
        if w.endswith(ending):
            w=w[:-len(ending)]+SUFFIXES[code][ending]
            break
    # Common Sanskrit compound roots, only as phonetic spelling hints.
    for prefix, replacement in (("sriram","śrīrām"),("sri","śrī"),("shri","śrī"),
                                ("krishna","kṛṣṇa"),("lakshmi","lakṣmī"),("venkata","veṅkaṭa")):
        if w.startswith(prefix):w=replacement+w[len(prefix):];break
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

def render(value,code):
    value=ud.normalize("NFC",value.strip())
    k=key(value)
    if k in REVIEWED:return REVIEWED[k],"reviewed_regional_spelling"
    if re.fullmatch(r"\d+(?:/\d+)*",value):return "संख्या "+value,"numeric_label_preserved"
    # Preserve both explicit aliases: never discard a source label because
    # the other script looks similar.
    value=value.replace("\u200c","").replace("\u200d","")
    value=re.sub(r"[;@|\\]+"," / ",value).translate(str.maketrans({"_":" ",":":" - ","{":"(","}":")","[":"(","]":")",'"':"","\x60":""}))
    parts=[];word="";kind=None
    def flush():
        nonlocal word,kind
        if word:
            parts.append(native_word(word) if kind=="native" else roman_word(word,code) if kind=="roman" else word)
        word="";kind=None
    for c in value:
        nxt="native" if native_kind(c) else "roman" if ud.name(c,"").startswith("LATIN") or ud.category(c).startswith("M") else None
        if nxt:
            if kind!=nxt:flush();kind=nxt
            word+=c
        else:
            flush()
            if c.isspace():parts.append(" ")
            elif c=="&":parts.append(" एवं ")
            elif c.isascii() and (c.isdigit() or c in ".,-/()'!?+"):parts.append(c)
            elif c in "–—’":parts.append(c)
            else:raise ValueError(f"Unmapped label character {c!r}")
    flush()
    label=" ".join("".join(parts).split()).strip(" ./-")
    if not valid_name(label):raise ValueError(f"Invalid Sanskrit display label {label!r}")
    return label,"generated_native_or_roman_transliteration"

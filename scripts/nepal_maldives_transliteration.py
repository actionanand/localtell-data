"""Names-only display rules; canonical aliases and all original names stay in the base.

Roman spellings are pronunciation hints, not official Tamil/Sanskrit attestations.
Generated output must remain eligible for later speaker review.
"""
import re
import unicodedata as ud
from functools import lru_cache
from collections import Counter
import west_india_transliteration as phonetics
import sanskrit_name_policy as policy
import sanskrit_transliteration as sa
import tamil_name_policy as ta

ROMAN = re.compile(r"[A-Za-zÀ-ÖØ-öø-žḀ-ỿ\u0300-\u036f]+")
# Whole canonical tokens only, not substrings. Preserve identifiers.
TERMS = {
    "province": ("மாகாணம்", "प्रदेशः"), "district": ("மாவட்டம்","जनपदः"),
    "atoll": ("பவளத்தீவுக்கூட்டம்","प्रवालद्वीपसमूहः"),
    "island": ("தீவு","द्वीपः"), "north": ("வடக்கு","उत्तर"),
    "south": ("தெற்கு","दक्षिण"), "east": ("கிழக்கு","पूर्व"),
    "west": ("மேற்கு","पश्चिम"), "eastern": ("கிழக்கு","पूर्व"),
    "western": ("மேற்கு","पश्चिम"), "central": ("மத்திய","मध्य"),
    "city": ("நகரம்","नगरम्"), "town": ("நகரம்","नगरम्"),
    "village": ("கிராமம்","ग्रामः"), "ward": ("வார்டு","विभागः"),
    "no": ("எண்","संख्या"), "number": ("எண்","संख्या"),
    "new": ("புதிய","नव"), "old": ("பழைய","पुरातन"),
    "upper": ("மேல்","ऊर्ध्व"), "lower": ("கீழ்","अधः"),
    "market": ("சந்தை","आपणः"), "bridge": ("பாலம்","सेतुः"),
    "road": ("சாலை","मार्गः"), "temple": ("கோயில்","मन्दिरम्"),
    "and": ("மற்றும்","एवं"), "nepal": ("நேபாளம்","नेपालः"),
    "maldives": ("மாலத்தீவுகள்","मालद्वीपाः"),
}
# Explicit editorial phonetic choices, not historical/official attestation.
# Preserve the modern identity (e.g. do not replace Kathmandu with the
# name of a historical monument). Roman-based final consonants retain virama.
NP = {
    "kathmandu": ("காத்மாண்டு","काठमाण्डू"),
    "pokhara": ("பொக்ரா","पोखरा"),
    "lumbini": ("லும்பினி","लुम्बिनी"),
    "janakpur": ("ஜனக்பூர்","जनकपुर्"),
    "bhaktapur": ("பக்தபூர்","भक्तपुर्"),
    "lalitpur": ("லலித்பூர்","ललितपुर्"),
    "biratnagar": ("விராட்நகர்","विराटनगर्"),
    "birgunj": ("பீர்கஞ்ச்","वीरगञ्ज्"),
    "koshi": ("கோஷி","कोशी"), "madhesh": ("மதேஷ்","मधेश्"),
    "bagamati": ("பாக்மதி","बागमती"), "bagmati": ("பாக்மதி","बागमती"),
    "gandaki": ("கண்டகி","गण्डकी"), "karnali": ("கர்ணாலி","कर्णाली"),
    "sudurpashchim": ("சுதூர பஷ்சிம்","सुदूरपश्चिम्"),
    "gorkha": ("கோர்க்கா","गोर्खा"), "kapilvastu": ("கபிலவஸ்து","कपिलवस्तु"),
    "everest": ("எவரெஸ்ட்","एवरेस्ट्"),
    "hidden": ("மறைந்த","गुप्त"), "valley": ("பள்ளத்தாக்கு","उपत्यका"),
    "hillary": ("ஹிலரி","हिलरी"), "step": ("படி","सोपानम्"),
    "chowk": ("சௌக்","चौक्"), "chok": ("சௌக்","चौक्"),
    "tamang": ("தமாங்","तमाङ्"),
}
MV = {
    "malé":"மாலே", "male":"மாலே", "hulhumalé":"ஹுல்ஹுமாலே",
    "hulhulé":"ஹுல்ஹுலே", "vilimalé":"விலிமாலே", "vilimale'":"விலிமாலே",
    "addu":"அட்டு", "fuvahmulah":"ஃபுவமுலா",
    "maafushi":"மாஃபுஷி", "maldives":"மாலத்தீவுகள்",
}
# A separate native-language alias is already in the canonical database.
# Transliterate its complete Roman reading once; never discard a different
# Roman qualifier. Known non-Nepali duplicate aliases are explicit.
NON_NEPALI = {"Hidden Valley (Нidden Valley)":"Hidden Valley",
              "Hillary Step (希拉里台阶)":"Hillary Step"}

def numbers(s):
    return Counter(re.findall(r"[0-9]+", "".join(str(ud.decimal(c)) if c.isdecimal() else c for c in s)))

def roman_source(raw, country):
    raw=ud.normalize("NFC"," ".join(raw.split()))
    if raw in NON_NEPALI and country=="NP":
        return NON_NEPALI[raw], "canonical Roman, alternate-script alias preserved in base"
    if country=="NP" and any("\u0900"<=c<="\u097f" and c.isalpha() for c in raw):
        # first parenthesis containing a Devanagari grapheme; earlier Roman
        # parentheses (e.g. Basu) remain. Only terminal aliases are accepted.
        m=re.search(r"\(\s*[\u0900-\u097f]",raw)
        if not m or not raw.endswith(")"): raise ValueError("unrecognized native alias")
        latin=raw[:m.start()].strip()
        native=raw[m.start():]
        if numbers(latin)!=numbers(native): raise ValueError("native/roman numeric alias mismatch")
        return latin,"canonical Roman + native alias retained unchanged in base"
    return raw,"canonical Roman pronunciation approximation"

def vowel_tokens(country):
    return {**phonetics.VOWELS, "e":("ए","े","எ","ெ"), "o":("ओ","ो","ஒ","ொ")}

@lru_cache(maxsize=65536)
def word(raw,country,lang):
    key=raw.casefold()
    if key in TERMS: return TERMS[key][lang=="sa"]
    if country=="NP" and key in NP: return NP[key][lang=="sa"]
    if country=="MV" and key in MV: return MV[key]
    if len(raw)==1 and raw.isascii() and raw.isalpha() or (raw.isascii() and raw.isupper() and 1<len(raw)<=5):
        return ".".join(phonetics.INITIALS[0][ord(c)-65] if lang=="ta" else sa.INITIALS[c] for c in raw.upper())
    w=ud.normalize("NFC",key.replace("i\u0307","i")).replace("é","ē").translate(phonetics.DIACRITICS)
    w=w.replace("aa","ā").replace("ee","ī").replace("oo","ū").replace("ii","ī").replace("uu","ū")
    if country=="NP":
        # Nepali romanization commonly uses aspirates; preserve them in SA.
        w=re.sub("ng(?=$|[kg])","ṅ",w)
        w=re.sub("n(?=[kg])","ṅ",w)
        w=re.sub("n(?=ch|j)","ñ",w)
    else:
        # Dhivehi lh/ sh and dental digraphs, not Indian aspirates.
        # BGN/PCGN 1988 (2009 update): plain d/t are retroflex;
        # dh/th are dental; lh is retroflex lateral, gn palatal nasal.
        w=re.sub(r"dh|th|lh|gn|d|t",lambda m:{"dh":"d","th":"t","lh":"ḷ","gn":"ñ","d":"ḍ","t":"ṭ"}[m[0]],w)
        w=re.sub("ng(?=$|[kg])","ṅ",w)
    vowels=vowel_tokens(country)
    cons={**phonetics.CONS}
    if country=="NP": cons["th"]=("थ","த")
    tokens=sorted(vowels.keys()|cons.keys(),key=lambda x:(-len(x),x))
    out=[]; pending=False
    tamil=lang=="ta"; virama="்" if tamil else "्"
    while w:
        token=next((t for t in tokens if w.startswith(t)),None)
        if token is None: raise ValueError(f"Unmapped Roman sequence {raw!r}: {w!r}")
        w=w[len(token):]
        if token in vowels:
            si,sd,ti,td=vowels[token]
            out.append((td if pending else ti) if tamil else (sd if pending else si))
            pending=False
        else:
            if pending:out.append(virama)
            out.append(cons[token][tamil]);pending=True
    if pending:out.append(virama)
    val="".join(out)
    return ud.normalize("NFC",val) if tamil else policy.orthography(val)

def validate(name,lang):
    return ta.valid_name(name) if lang=="ta" else sa.valid_name(name)

@lru_cache(maxsize=65536)
def render(raw,country,lang):
    if (country,lang) not in {("NP","ta"),("NP","sa"),("MV","ta")}:
        raise ValueError("unsupported country/language")
    source,reason=roman_source(raw,country)
    value=source.translate(str.maketrans({"&":" and ","_":" ","\u2018":"'","\u2019":"'","\u200b":"","\u200d":"","\u00a0":" ","`":"'"}))
    # Canonical Latin labels may contain punctuation/diacritics. Fail closed
    # on unfamiliar characters; no dropping of arbitrary tokens or qualifiers.
    value=ROMAN.sub(lambda m:word(m[0],country,lang),value)
    value=ud.normalize("NFC"," ".join(value.split()))
    if re.fullmatch(r"[0-9 .,/()-]+",value):
        value=("எண் " if lang=="ta" else "संख्या ")+value
    if lang=="sa": value=policy.orthography(value)
    if validate(value,lang)!=value:raise ValueError(f"Invalid {lang} display {value!r} from {raw!r}")
    if numbers(source)!=numbers(value):raise ValueError("numeric identifiers changed")
    return value,reason

"""LK display names; native evidence is scoped; unconfirmed spellings stay provisional."""
from collections import Counter
from functools import lru_cache
import gzip
import json
from pathlib import Path
import re
import unicodedata as ud

import sanskrit_name_policy as policy
import sanskrit_transliteration as sa
import tamil_name_policy as ta
import west_india_transliteration as phonetics

EVIDENCE = Path(__file__).resolve().parents[1]/"config/sri-lanka-name-evidence.json.gz"
PACKS = {f"LK-{i}" for i in range(1,10)}
PROVINCE_SA = {
    "LK-1":"पश्चिम प्रदेशः", "LK-2":"मध्य प्रदेशः", "LK-3":"दक्षिण प्रदेशः",
    "LK-4":"उत्तर प्रदेशः", "LK-5":"पूर्व प्रदेशः", "LK-6":"उत्तरपश्चिम प्रदेशः",
    "LK-7":"उत्तरमध्य प्रदेशः", "LK-8":"ऊवा प्रदेशः", "LK-9":"सबरगमुव प्रदेशः",
}
# Road sign at the Elephant Pass causeway, corroborated by regional usage.
# Use only for this exact base place, not a railway station or other namesake.
ELEPHANT = ("LK-4",37,"Elephant Pass","Kilinochchi District","town",9.5248985,80.4055256)
ELEPHANT_SOURCE = "https://exploresrilanka.lk/northward-bound-elephant-pass/?pdf=4074#page=1"
ANURADHA = ("LK-7",6,"Anuradhapura","Anuradhapura District","city",8.334985,80.4106096)
ANURADHA_SOURCE = "https://www.wisdomlib.org/definition/anuradhapura"
# Sanskrit dictionary records the stem for the ancient capital. The modern
# city's name is continuous, but its point is not the historical monument.
# Use the regular neuter form as a provisional display, with scope caveat.
ROMAN = re.compile(r"[A-Za-zÀ-ÖØ-öø-žḀ-ỿ\u0300-\u036f]+")
TERMS = {
    "north":("வடக்கு","उत्तर"),"south":("தெற்கு","दक्षिण"),
    "east":("கிழக்கு","पूर्व"),"west":("மேற்கு","पश्चिम"),
    "central":("மத்திய","मध्य"),"upper":("மேல்","ऊर्ध्व"),"lower":("கீழ்","अधः"),
    "new":("புதிய","नव"),"old":("பழைய","पुरातन"),
    "district":("மாவட்டம்","जनपदः"),"province":("மாகாணம்","प्रदेशः"),
    "town":("நகரம்","नगरम्"),"city":("நகரம்","नगरम्"),
    "village":("கிராமம்","ग्रामः"),"colony":("குடியிருப்பு","आवासक्षेत्रम्"),
    "estate":("தோட்டம்","उद्यानक्षेत्रम्"),"garden":("தோட்டம்","उद्यानम्"),
    "junction":("சந்தி","मार्गसन्धिः"),"road":("சாலை","मार्गः"),"street":("தெரு","वीथी"),
    "division":("பிரிவு","विभागः"),"tract":("பிரிவு","खण्डः"),
    "part":("பகுதி","भागः"),"section":("பிரிவு","विभागः"),
    "gate":("வாயில்","द्वारम्"),"bridge":("பாலம்","सेतुः"),
    "mile":("மைல்","मील्"),"post":("மைற்கல்","चिह्नम्"),"milepost":("மைற்கல்","मीलचिह्नम्"),
    "acre":("ஏக்கர்","एकर्"),"canal":("கால்வாய்","कुल्या"),
    "forest":("காடு","वनम्"),"station":("நிலையம்","स्थानकम्"),
    "railway":("இரயில்வே","रेलमार्गः"),"temple":("கோயில்","मन्दिरम्"),
    "fort":("கோட்டை","दुर्गम्"),"camp":("முகாம்","शिबिरम्"),
    "zone":("மண்டலம்","मण्डलम्"),"group":("குழுமம்","समूहः"),
    "and":("மற்றும்","एवं"),"number":("எண்","संख्या"),"no":("எண்","संख्या"),
    "homes":("வீடுகள்","गृहाणि"),"country":("நாடு","देशः"),
    "container":("கொள்கலன்","पात्रम्"),"export":("ஏற்றுமதி","निर्यातः"),
    "processing":("செயலாக்கம்","प्रसंस्करणम्"),
}
PHRASES = {"mile post":("மைற்கல்","मीलचिह्नम्"),"new town":("புதிய நகரம்","नव नगरम्"),
           "south west":("தென் மேற்கு","दक्षिणपश्चिम"),"north west":("வட மேற்கு","उत्तरपश्चिम"),
           "south east":("தென் கிழக்கு","दक्षिणपूर्व"),"north east":("வட கிழக்கு","उत्तरपूर्व")}
# Translate source qualifiers into Sanskrit instead of transliterating their
# Tamil spelling. Handle only whole words, never arbitrary substrings.
TA_QUAL = {"வடக்கு":"उत्तर","வட":"उत्तर","தெற்கு":"दक्षिण","தென்":"दक्षिण",
           "கிழக்கு":"पूर्व","மேற்கு":"पश्चिम","மேல்":"ऊर्ध्व","கீழ்":"अधः",
           "மத்திய":"मध्य","புதிய":"नव","பழைய":"पुरातन","நகரம்":"नगरम्",
           "கிராமம்":"ग्रामः","சந்தி":"मार्गसन्धिः","சந்திப்பு":"मार्गसन्धिः",
           "தோட்டம்":"उद्यानक्षेत्रम्","பிரிவு":"विभागः","மாகாணம்":"प्रदेशः",
           "மாவட்டம்":"जनपदः","பகுதி":"भागः","குடியிருப்பு":"आवासक्षेत्रम्"}
SI_QUAL = {"උතුර":("வடக்கு","उत्तर"),"දකුණ":("தெற்கு","दक्षिण"),
           "නැගෙනහිර":("கிழக்கு","पूर्व"),"බටහිර":("மேற்கு","पश्चिम"),
           "ඉහළ":("மேல்","ऊर्ध्व"),"පහළ":("கீழ்","अधः"),
           "නව":("புதிய","नव"),"පැරණි":("பழைய","पुरातन"),
           "නගරය":("நகரம்","नगरम्"),"හන්දිය":("சந்தி","मार्गसन्धिः"),
           "වත්ත":("தோட்டம்","उद्यानक्षेत्रम्"),"කොටස":("பகுதி","भागः")}
ACRONYMS = {"IDH","WP","SP","NCT","BOI","RDA","CTB","SLTB"}
# Sinhala grapheme approximations. Al-lakuna => explicit halant/pulli.
# Sinhala does not have the same vowel inventory as Tamil/Sanskrit: æ,
# prenasalized stops and spoken schwa differences remain review items.
SI_CONS = dict(zip("කඛගඝඞඟචඡජඣඤඥඦටඨඩඪණඬතථදධනඳපඵබභමඹයරලවශෂසහළෆ",
    zip("क ख ग घ ङ ङ्ग च छ ज झ ञ ज्ञ ञ्ज ट ठ ड ढ ण ण्ड त थ द ध न न्द प फ ब भ म म्ब य र ल व श ष स ह ळ फ".split(),
        "க க க க ங ங்க ச ச ஜ ஜ ஞ ஜ்ஞ ஞ்ச ட ட ட ட ண ண்ட த த த த ந ந்த ப ப ப ப ம ம்ப ய ர ல வ ஷ ஷ ஸ ஹ ள ஃப".split())))
SI_VOWELS = dict(zip("අආඇඈඉඊඋඌඍඎඏඐඑඒඓඔඕඖ",
    zip("अ आ ए ए इ ई उ ऊ ऋ ॠ ऌ ॡ ए ए ऐ ओ ओ औ".split(),
        "அ ஆ எ ஏ இ ஈ உ ஊ ரி ரீ லி லீ எ ஏ ஐ ஒ ஓ ஔ".split())))
SI_SIGNS = dict(zip("්ාැෑිීුූෘෙේෛොෝෞෟෲෳ",
    zip("् ा े े ि ी ु ू ृ े े ै ो ो ौ ॢ ॄ ॣ".split(),
        "் ா ெ ே ி ீ ு ூ ்ரி ெ ே ை ொ ோ ௌ ்லி ்ரீ ்லீ".split())))
# Roman fallback: regional spelling approximation; th generally encodes a
# dental stop in local Roman forms, not a new Sanskrit aspirate. Preserve
# explicit IAST distinctions and no artificial grammatical endings.
CONS={**phonetics.CONS,"th":("त","த"),"ḻ":("ळ","ழ"),"ṟ":("र","ற")}
VOWELS={**phonetics.VOWELS,"e":("ए","े","எ","ெ"),"o":("ओ","ो","ஒ","ொ")}
TOKENS=sorted(CONS.keys()|VOWELS.keys(),key=lambda x:(-len(x),x))
ACCENTS=str.maketrans({"æ":"e","â":"ā","ê":"ē","î":"ī","ô":"ō","û":"ū","é":"e","è":"e","á":"ā",
                       "à":"ā","ï":"i","ü":"u","ö":"o","ã":"ā","í":"i","ó":"o","ú":"u"})
DIRECTION_VARIANTS={
    "north":("வடக்கு","வட "), "south":("தெற்கு","தென் "), "east":("கிழக்கு",), "west":("மேற்கு",),
    "upper":("மேல்","மேல"),"lower":("கீழ்","கீழ"),"new":("புதிய","புது"),"old":("பழைய",),
    "division":("பிரிவு",),"tract":("பிரிவு",),"colony":("குடியிருப்பு","கொலனி"),"estate":("தோட்டம்",),
    "junction":("சந்தி","சந்திப்பு"),"town":("நகரம்","நகர்"),
}
# Only terms with an explicit standalone qualifier are protected. If a
# source spelling loses a qualifier, retain canonical-derived rendering.
PROTECTED=set(DIRECTION_VARIANTS)
# Recurrent Tamil toponym endings actually seen in exact Northern/Eastern
# OSM Tamil pairs: kulam குளம், thurai துறை, tivu தீவு, ur ஊர்,
# kovil கோவில், odai ஓடை, chenai சேனை, pattu பற்று. Apply only as
# provisional phonetic hints to LK-4/LK-5 when no direct Tamil evidence exists.
TAMIL_SUFFIXES={"kudiyiruppu":"kuḍiyiruppu","thurai":"tuṟai","turai":"tuṟai",
                "theevu":"tīvu","thivu":"tīvu","tivu":"tīvu","kulam":"kuḷam",
                "kovil":"kōvil","koyil":"kōyil","chenai":"cēnai","odai":"ōḍai",
                "pattu":"paṟṟu","oor":"ūr","ur":"ūr"}

def tamil_suffix(raw,code):
    if code not in {"LK-4","LK-5"}:return None
    return next((s for s in sorted(TAMIL_SUFFIXES,key=len,reverse=True)
                 if raw.casefold().endswith(s)),None)



@lru_cache(maxsize=1)
def evidence():
    with gzip.open(EVIDENCE,"rt",encoding="utf-8") as f:return json.load(f)


def norm(s):
    return ud.normalize("NFC"," ".join(s.split()))


def validate(name,lang):
    return ta.valid_name(name) if lang=="ta" else sa.valid_name(name)


def ta_to_sa(value,roman=""):
    parts=[]
    for word in re.split(r"([ .,/();'’\-–—]+)",value):
        if not word:continue
        if word in TA_QUAL:parts.append(TA_QUAL[word])
        elif any(ud.name(c,"").startswith("TAMIL") for c in word):
            parts.append(sa.native_spelling(word,"",""))
        else:parts.append(word)
    return policy.orthography(norm("".join(parts)))


def sinhala(value,lang):
    out=[];value=norm(value).replace("\u200d","").replace("\u200c","")
    i=lang=="ta"
    # First map whole Sinhala descriptor tokens; remaining words are native
    # graphemes, not Roman or Hindi spelling.
    words=re.split(r"([ .,/();'’\-–—]+)",value)
    for word in words:
        if word in SI_QUAL:out.append(SI_QUAL[word][not i]);continue
        for j,c in enumerate(word):
            if c in SI_CONS:out.append(SI_CONS[c][i])
            elif c in SI_VOWELS:out.append(SI_VOWELS[c][i])
            elif c in SI_SIGNS:out.append(SI_SIGNS[c][i])
            elif c in "ංඁ":
                nxt=word[j+1:j+2]
                nasal=next(((a,b) for group,a,b in (("කඛගඝඟ","ங்","ङ्"),("චඡජඣ","ஞ்","ञ्"),
                           ("ටඨඩඪ","ண்","ण्"),("තථදධ","ந்","न्"),("පඵබභ","ம்","म्")) if nxt and nxt in group),("ம்","ं"))
                out.append(nasal[0 if i else 1])
            elif c=="ඃ":out.append("ஃ" if i else "ः")
            elif c in " .,-/()'’–—+!?&:;[]" or c.isascii() and c.isdecimal():out.append(c)
            else:raise ValueError(f"Unsupported Sinhala grapheme {c!r} in {value!r}")
    result=norm("".join(out))
    return result if i else policy.orthography(result)


def initials(raw,lang):
    out=".".join(phonetics.INITIALS[lang=="sa"][ord(c)-65] for c in raw.upper())
    return out if lang=="ta" else policy.orthography(out)


@lru_cache(maxsize=65536)
def roman_word(raw,lang,code=None):
    k=raw.casefold()
    if k in TERMS and k not in {"no","number"}:return TERMS[k][lang=="sa"]
    if raw.isascii() and raw.isalpha() and (len(raw)==1 or raw in ACRONYMS):
        return initials(raw,lang)
    suffix=tamil_suffix(k,code)
    if suffix:k=k[:-len(suffix)]+TAMIL_SUFFIXES[suffix]
    w=k.translate(ACCENTS).replace("aa","ā").replace("ee","ī").replace("oo","ū").replace("ii","ī").replace("uu","ū")
    w=re.sub(r"ng(?=$|[kgpbtdmnlsrh])","ṅ",w)
    w=re.sub(r"n(?=[kg])","ṅ",w);w=re.sub(r"n(?=[ṭḍ])","ṇ",w);w=re.sub(r"n(?=ch|j)","ñ",w)
    out=[];pending=False;p=lang=="ta";virama="்" if p else "्"
    while w:
        token=next((t for t in TOKENS if w.startswith(t)),None)
        if not token:raise ValueError(f"Unmapped Roman sequence {raw!r}: {w!r}")
        w=w[len(token):]
        if token in VOWELS:
            si,sd,ti,td=VOWELS[token]
            out.append((td if pending else ti) if p else (sd if pending else si));pending=False
        else:
            if pending:out.append(virama)
            c=CONS[token][p]
            if p and token=="n" and out and not pending:c="ன"
            out.append(c);pending=True
    if pending:out.append(virama)
    value="".join(out)
    return norm(value) if p else policy.orthography(value)


def roman_label(raw,lang,code=None):
    value=raw.translate(str.maketrans({"&":" and ",'"':"'", "_":" "}))
    value=re.sub(r"(?i)\b(\d+)\s*(st|nd|rd|th)\b",
                 lambda m:m[1]+(" ஆம்" if lang=="ta" else " क्रमाङ्कः"),value)
    value=re.sub(r"(?i)\b(?:no\.?|number)(?=\s*\d)",
                 "எண் " if lang=="ta" else "संख्या ",value)
    for phrase,names in PHRASES.items():
        value=re.sub(r"(?i)\b"+re.escape(phrase)+r"\b",names[lang=="sa"],value)
    value=ROMAN.sub(lambda m:roman_word(m[0],lang,code),value)
    value=norm(value)
    if re.fullmatch(r"[\d /.-]+",value):value=("எண் " if lang=="ta" else "संख्या ")+value
    return value


def protects(raw,tamil):
    if Counter(re.findall(r"[0-9]+",raw))!=Counter(re.findall(r"[0-9]+",tamil)):return False
    # Don't accept a single source alias in place of multiple canonical
    # alternatives or qualifiers unless explicitly scoped.
    if any(s in raw and s not in tamil for s in ("(",")",";","/")):return False
    words=set(re.findall(r"[A-Za-z]+",raw.casefold()))
    return all(any(v in tamil for v in DIRECTION_VARIANTS[t]) for t in words&PROTECTED)


def place_identity(code,row):
    return (code,row.get("id"),row.get("name"),row.get("district"),row.get("place_type"),
            row.get("latitude"),row.get("longitude"))


def render(raw,code,lang,*,field="name",row=None):
    if code not in PACKS or lang not in {"ta","sa"}:raise ValueError("Unsupported LK pack/language")
    row=row or {};raw=norm(raw);ev=evidence();province=ev["provinces"][code]
    if (row.get("state_code")==code and row.get("state")==province["canonical"]+" Province" and
            raw==row.get("state") and (field=="state" or
            field=="name" and row.get("place_type")=="administrative_boundary" and str(row.get("admin_level"))=="4")):
        if lang=="ta":return province["tamil"],"verified_name","Survey Department/OCHA province "+province["sourceId"]
        return PROVINCE_SA[code],"generated_transliteration","Requires manual review. Sanskrit administrative translation; Survey Department/OCHA "+province["sourceId"]
    district=ev["districts"].get(code+"|"+raw)
    if (district and row.get("state_code")==code and row.get("district")==raw and
            (field=="district" or field=="name" and row.get("place_type")=="administrative_boundary" and str(row.get("admin_level"))=="5")):
        if lang=="ta":return district["tamil"],"verified_name","Survey Department/OCHA district "+district["sourceId"]
        # Native Tamil root is an official local reading; not an attested
        # Sanskrit district name. Explicit Sinhala stem for Anuradhapura.
        stem=district["tamil"].removesuffix(" மாவட்டம்")
        root="अनुराधपुर" if raw=="Anuradhapura District" else ta_to_sa(stem)
        return root+" जनपदः","generated_transliteration","Requires manual review. Official Tamil district reading, Sanskrit descriptor; Survey Department/OCHA "+district["sourceId"]
    if field=="name" and row.get("state_code")==code and place_identity(code,row)==ELEPHANT and raw=="Elephant Pass":
        if lang=="ta":return "ஆனையிறவு","verified_name","RDA road sign, "+ELEPHANT_SOURCE
        return ta_to_sa("ஆனையிறவு"),"generated_transliteration","Requires manual review. Native Tamil road sign, "+ELEPHANT_SOURCE
    if field=="name" and row.get("state_code")==code and place_identity(code,row)==ANURADHA and raw=="Anuradhapura" and lang=="sa":
        return "अनुराधपुरम्","generated_transliteration","Requires manual review. Sanskrit historical stem attested for ancient capital; modern city scope provisional. "+ANURADHA_SOURCE
    item=ev["places"].get(f"{code}|{row.get('id')}") if field=="name" else None
    if item and row.get("state_code")==code and all(row.get(k)==v for k,v in item["base"].items()) and raw==norm(row["name"]):
        # Native Tamil exact-point labels are preferred in both target
        # languages. Sanskrit reads the *source*, not a generated Tamil pack.
        osm=item.get("osm",{});hint=item.get("hint",{})
        for src,part,kind in (("osm",osm,"verified_name"),("hint",hint,"generated_transliteration")):
            tamil=part.get("tamil")
            if tamil and validate(tamil,"ta")==tamil and protects(raw,tamil):
                ref=("OSM node "+str(part["nodeId"])+"; exact name/type, "+str(part["distanceMetres"])+" m" if src=="osm"
                     else "Survey Department/OCHA "+part["sourceId"]+"; similarly named administrative area, not verified settlement identity")
                if lang=="ta":return tamil,kind,ref if kind=="verified_name" else "Requires manual review. "+ref
                val=ta_to_sa(tamil,raw)
                if validate(val,lang)==val:return val,"generated_transliteration","Requires manual review. Native Tamil reading; "+ref
        for src,part in (("osm",osm),("hint",hint)):
            native=part.get("sinhala")
            # A same-named GN Sinhala hint is weaker than a regional,
            # corroborated Tamil orthographic ending for an unresolved label.
            if src=="hint" and any(tamil_suffix(w,code) for w in ROMAN.findall(raw)):continue
            if native:
                try:check=sinhala(native,"ta");val=sinhala(native,lang)
                except ValueError:continue
                if validate(check,"ta")==check and protects(raw,check) and validate(val,lang)==val:
                    ref=("OSM node "+str(part["nodeId"])+"; native Sinhala" if src=="osm"
                         else "Survey Department/OCHA "+part["sourceId"]+"; same-name administrative spelling hint")
                    return val,"generated_transliteration","Requires manual review. "+ref
    if any(c.isalpha() and not ud.name(c,"").startswith("LATIN") for c in raw):raise ValueError("Unexpected non-Roman canonical label")
    value=roman_label(raw,lang,code)
    if validate(value,lang)!=value:raise ValueError(f"Invalid display {value!r}")
    reason="Requires manual review. Canonical Roman spelling; local pronunciation not independently confirmed."
    if any(tamil_suffix(w,code) for w in ROMAN.findall(raw)):
        reason="Requires manual review. Roman spelling with a regional Tamil ending corroborated by other exact source pairs; no individual attestation."
    return value,"generated_transliteration",reason

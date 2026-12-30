"""Deterministic Tamil display spellings for unverified romanized place labels.

A spelling hint is not a place-identity match. Keep the generated provenance
even when an identical label elsewhere has a source-backed Tamil spelling.
No network calls, geographic edits, or claim of official spelling.
"""
from collections import defaultdict, Counter
from tamil_name_policy import render_qualified_native, translate_qualifiers
import re
import unicodedata

# Explicitly reviewed display spellings, including the user's approved examples.
# These are not official settlement identity determinations.
REVIEWED = {
    "nandanam": "நந்தனம்", "somangalam": "சோமங்கலம்",
    "attippalaiyam": "அத்திப்பாளையம்", "ramalingapuram": "இராமலிங்கபுரம்",
    "mettupatti": "மேட்டுப்பட்டி", "ramanayakkanpudur": "இராமநாயக்கன்புதூர்",
    "thoppapuram": "தோப்பாபுரம்", "vellankuzhi": "வெள்ளங்குழி",
    "panayur": "பனையூர்", "kallakudy": "கல்லக்குடி", "vadapalani": "வடபழனி",
    "manjampatti": "மஞ்சம்பட்டி", "nettapakkam": "நெட்டப்பாக்கம்",
    "pudukuppam": "புதுக்குப்பம்", "mahé": "மாஹே", "mahe": "மாஹே", "yanam": "ஏனாம்",
    "mgr nagar": "எம்.ஜி.ஆர். நகர்", "ngo colony": "என்.ஜி.ஓ. காலனி",
    "a.d. street": "ஏ.டி. தெரு", "karaikal port": "காரைக்கால் துறைமுகம்",
    "mandapam camp": "மண்டபம் முகாம்", "akkampettai beach": "அக்கம்பேட்டை கடற்கரை",
    "nehru nagar": "நேரு நகர்", "sector 3": "செக்டர் 3",
    "ex servicemen's colony":"முன்னாள் படைவீரர்கள் காலனி", "judge's colony":"நீதிபதி காலனி",
    "gaia's garden":"கையாவின் தோட்டம்", "krishna's butterball":"கிருஷ்ணாவின் பட்டர்பால்",
    "சுனாமி நகர் ((north) tsunami nagar)": "சுனாமி நகர் (வடக்கு)",
    # Preserve exact base labels, not administrative membership.
    "dindigul": "திண்டுக்கல்", "tiruchirappalli": "திருச்சிராப்பள்ளி",
    "ambattur": "அம்பத்தூர்", "madhavaram": "மாதவரம்",
    "karambakudi taluk": "கறம்பக்குடி வட்டம்",
    # Remaining PY labels explicitly sampled and reviewed as phonetic spellings.
    "sri ma": "ஸ்ரீ மா", "manalipet": "மணலிப்பேட்டை",
    "paruthikudy": "பருத்திக்குடி", "mailapathu": "மயிலாப்பத்து",
    "maducarai": "மடுக்கரை", "vadakku vanjore": "வடக்கு வாஞ்சூர்",
    "kilinjalmedu": "கிளிஞ்சல்மேடு", "oozhiyapathu": "ஊழியப்பத்து",
    "akkampettai": "அக்கம்பேட்டை", "kalikuppam": "காளிக்குப்பம்",
    "kazakudi medu": "கழக்குடி மேடு", "kailash": "கைலாஷ்",
    "mandapathur": "மண்டபத்தூர்", "karaikalmedu": "காரைக்கால்மேடு",
    "keezakazakudi medu": "கீழக்கழக்குடி மேடு", "kottucherrymedu": "கோட்டுச்சேரிமேடு",
    "kumandanmedu": "கும்மந்தான்மேடு", "koravallimedu": "கொரவள்ளிமேடு",
    "nallavadu": "நல்லவாடு", "pooranamkuppam": "பூரணாங்குப்பம்",
    "savithri nagar": "சாவித்திரி நகர்", "gerempeta": "கெரெம்பேட்டா",
    "sariyallippa": "சரியல்லிப்பா",
}
# Common civic terms, names, prefix/suffix building blocks. Words translated
# only when used as standalone generic descriptors; proper-name roots use sound.
WORDS = {
    "street":"தெரு", "st":"தெரு", "rd":"சாலை", "road":"சாலை", "avenue":"அவென்யூ", "lane":"சந்து",
    "colony":"காலனி", "nagar":"நகர்", "camp":"முகாம்", "beach":"கடற்கரை",
    "port":"துறைமுகம்", "sector":"செக்டர்", "block":"பிளாக்", "phase":"கட்டம்",
    "layout":"லேஅவுட்", "estate":"எஸ்டேட்", "garden":"தோட்டம்", "gardens":"தோட்டங்கள்",
    "park":"பூங்கா", "farm":"பண்ணை", "town":"நகரம்", "village":"கிராமம்",
    "taluk":"வட்டம்", "district":"மாவட்டம்", "union":"ஒன்றியம்", "panchayat":"ஊராட்சி",
    "north":"வடக்கு", "south":"தெற்கு", "east":"கிழக்கு", "west":"மேற்கு",
    "upper":"மேல்", "lower":"கீழ்", "new":"புதிய", "old":"பழைய",
    "central":"மத்திய", "government":"அரசு", "officers":"அலுவலர்கள்",
    "quarters":"குடியிருப்பு", "general":"பொது", "pool":"பூல்",
    "accomodation":"குடியிருப்பு", "accommodation":"குடியிருப்பு",
    "housing":"குடியிருப்பு", "unit":"பிரிவு", "extension":"விரிவாக்கம்",
    "border":"எல்லை", "reserve":"ரிசர்வ்", "forest":"காடு", "station":"நிலையம்",
    "flower":"ஃப்ளவர்", "bazaar":"பஜார்", "market":"சந்தை", "hills":"மலைகள்", "hill":"மலை",
    "junction":"சந்திப்பு", "railway":"ரயில்வே", "industrial":"தொழிற்",
    "enclave":"என்கிளேவ்", "apartment":"அடுக்குமாடி", "apartments":"அடுக்குமாடி",
    "bit":"பிட்", "area":"பகுதி", "part":"பகுதி", "cross":"குறுக்கு",
    "tsunami":"சுனாமி", "judge":"நீதிபதி", "judge's":"நீதிபதி", "ex":"முன்னாள்",
    "servicemen's":"படைவீரர்கள்", "servicemen":"படைவீரர்கள்", "burn":"பர்ன்",
    "co":"கோ", "gaia":"கையா", "terrasoul":"டெர்ராசோல்", "windarra":"விண்டாரா",
    "butterball":"பட்டர்பால்", "gingee":"செஞ்சி", "ma":"மா", "sri":"ஸ்ரீ",
    "nehru":"நேரு", "gandhi":"காந்தி", "indira":"இந்திரா", "ganapathy":"கணபதி",
    "ganapathi":"கணபதி", "krishna":"கிருஷ்ணா", "lakshmi":"லட்சுமி",
    "periyar":"பெரியார்", "anna":"அண்ணா", "ambedkar":"அம்பேத்கர்",
    "kamaraj":"காமராஜ்", "kamaraja":"காமராஜா", "ramalinga":"இராமலிங்க",
    "raman":"இராமன்", "rama":"ராம", "raja":"ராஜா", "rajan":"ராஜன்",
    "rajak":"ராஜக்", "subramania":"சுப்பிரமணிய", "subramani":"சுப்பிரமணி",
    "venkatesa":"வெங்கடேச", "venkatesh":"வெங்கடேஷ்", "siva":"சிவ",
    "shiva":"சிவ", "sakthi":"சக்தி", "shakti":"சக்தி", "kumar":"குமார்",
    "kumara":"குமார", "saravana":"சரவண", "murugan":"முருகன்",
    "muruga":"முருக", "vinayaka":"விநாயக", "ayyappa":"ஐயப்ப",
    "ayyappan":"ஐயப்பன்", "arumuga":"ஆறுமுக", "arumugam":"ஆறுமுகம்",
    "arun":"அருண்", "aruna":"அருணா", "kailash":"கைலாஷ்",
    "dwaraka":"துவாரகா", "dwarka":"துவாரகா", "saraswathi":"சரஸ்வதி", "savithri":"சாவித்திரி", "mahalakshmi":"மகாலட்சுமி",
    "balaji":"பாலாஜி", "balan":"பாலன்", "bala":"பால",
    "anand":"ஆனந்த்", "ananda":"ஆனந்த", "santhosh":"சந்தோஷ்", "santosh":"சந்தோஷ்",
    "thiru":"திரு", "tiru":"திரு", "periya":"பெரிய", "chinna":"சின்ன",
    "pudu":"புது", "puthu":"புது", "pudhu":"புது", "pudhiya":"புதிய",
    "pazhaiya":"பழைய", "palaya":"பழைய", "pazhaya":"பழைய",
    "mel":"மேல்", "mela":"மேல", "keel":"கீழ்", "keela":"கீழ", "keezh":"கீழ்",
    "keezha":"கீழ", "kil":"கீழ்", "kila":"கீழ", "vadakku":"வடக்கு", "vadaka":"வடக்க",
    "vada":"வட", "vadak":"வடக்", "therkku":"தெற்கு", "therku":"தெற்கு",
    "therka":"தெற்க", "then":"தென்", "ten":"தென்", "thenn":"தென்",
    "naduth":"நடுத்த", "nalla":"நல்ல", "nall":"நல்",
    "mettup":"மேட்டுப்", "mettuputhur":"மேட்டுப்புத்தூர்", "mettupudur":"மேட்டுப்புதூர்", "kotta":"கோட்ட", "kottai":"கோட்டை", "kattaiyan":"கட்டையன்", "mettu":"மேட்டு", "malai":"மலை", "kattu":"காட்டு",
    "kaattu":"காட்டு", "katt":"காட்", "kalla":"கல்ல", "kalli":"கள்ளி",
    "siru":"சிறு", "seetha":"சீதா", "sita":"சீதா", "seeni":"சீனி", "senchi":"செஞ்சி", "solai":"சோலை", "sola":"சோழ", "chola":"சோழ", "sangaran":"சங்கரன்", "sangara":"சங்கர", "sankara":"சங்கர", "sankaran":"சங்கரன்", "poosari":"பூசாரி", "ellai":"எல்லை", "melai":"மேலை", "puli":"புளி", "puliy":"புளிய", "panai":"பனை", "panay":"பனைய",
    "manal":"மணல்", "veppam":"வேப்பம்", "veppa":"வேப்ப", "veppan":"வேப்பன்",
    "maruda":"மருத", "marutha":"மருத", "marudhu":"மருது",
    "muthu":"முத்து", "muth":"முத்", "muthaliyar":"முதலியார்", "mudaliyar":"முதலியார்", "muttu":"முத்து", "muththu":"முத்து",
    "pon":"பொன்", "ponn":"பொன்", "ponna":"பொன்ன", "palan":"பழன்",
    "pazhan":"பழன்", "pazha":"பழ", "pazham":"பழம்", "semm":"செம்",
    "sem":"செம்", "seng":"செங்", "sen":"சென்", "senn":"சென்",
    "sin":"சின்", "kunn":"குன்", "kunna":"குன்ன", "karuppu":"கருப்பு",
    "karupp":"கருப்", "karu":"கரு", "karun":"கருந்", "karung":"கருங்",
    "vellai":"வெள்ளை", "vella":"வெள்ள", "vell":"வெள்", "perum":"பெரும்",
    "peruma":"பெரும", "perumal":"பெருமாள்", "eswar":"ஈஸ்வர்", "eswaran":"ஈஸ்வரன்", "eswara":"ஈஸ்வர", "eeswara":"ஈஸ்வர", "sathana":"சாத்தான", "sathya":"சத்யா", "laxmi":"லட்சுமி", "maxworth":"மேக்ஸ்வொர்த்", "amma":"அம்மா", "amman":"அம்மன்",
    "ammal":"அம்மாள்", "appan":"அப்பன்", "annan":"அண்ணன்",
    "gounder":"கவுண்டர்", "goundan":"கவுண்டன்", "goundam":"கவுண்டம்", "kavundan":"கவுண்டன்",
    "nayakkan":"நாயக்கன்", "naicken":"நாயக்கன்", "naikan":"நாயக்கன்",
    "nayakar":"நாயக்கர்", "naicker":"நாயக்கர்", "chetti":"செட்டி",
    "chettiar":"செட்டியார்", "reddi":"ரெட்டி", "reddy":"ரெட்டி",
    "nadar":"நாடார்", "nadār":"நாடார்", "pillai":"பிள்ளை",
    "pattinam":"பட்டினம்", "kaspa":"கஸ்பா", "zamin":"ஜமீன்",
    "agraharam":"அக்ரஹாரம்", "agaram":"அகரம்", "samathuvapuram":"சமத்துவபுரம்",
    "kolli":"கொல்லி", "tamil":"தமிழ்", "nadu":"நாடு", "keralam":"கேரளம்",
    "karaikal":"காரைக்கால்", "puducherry":"புதுச்சேரி", "pondicherry":"புதுச்சேரி",
    "cauvery":"காவிரி", "kaveri":"காவிரி", "kannan":"கண்ணன்", "kumarasamy":"குமாரசாமி",
    "nallur":"நல்லூர்", "nalloor":"நல்லூர்", "nallūr":"நல்லூர்",
    "pudur":"புதூர்", "pudhur":"புதூர்", "pudoor":"புதூர்", "pudūr":"புதூர்",
    "puthur":"புத்தூர்", "puttur":"புத்தூர்", "puttūr":"புத்தூர்", "puthoor":"புத்தூர்",
    "mettur":"மேட்டூர்", "mettūr":"மேட்டூர்", "melur":"மேலூர்",
    "kattur":"காட்டூர்", "kattūr":"காட்டூர்", "kottur":"கோட்டூர்", "kottūr":"கோட்டூர்",
    "pallur":"பள்ளூர்", "mangalam":"மங்கலம்", "vattam":"வட்டம்",
    "thottam":"தோட்டம்", "thekkalur":"தெக்கலூர்",
    "sidco":"சிட்கோ", "sipcot":"சிப்காட்", "tnpl":"டி.என்.பி.எல்.",
    "mmda":"எம்.எம்.டி.ஏ.", "tnhb":"டி.என்.எச்.பி.",
}
PREFIX = {k: WORDS[k] for k in (
    "thiru","tiru","periya","chinna","pudu","puthu","pudhu","pudhiya","pazhaiya",
    "palaya","pazhaya","mel","mela","keel","keela","keezh","keezha","kil","kila",
    "vadakku","vadaka","vada","vadak","therkku","therku","therka","then","ten",
    "thenn","naduth","nalla","nall","mettup","mettu","malai","kattu","kaattu",
    "katt","kalla","kalli","puli","puliy","panai","panay","manal","veppam",
    "veppa","veppan","maruda","marutha","marudhu","muthu","muth","muttu","muththu",
    "pon","ponn","ponna","palan","pazhan","pazha","pazham","semm","sem","seng",
    "sen","senn","sin","kunn","kunna","karuppu","karupp","karu","karun","karung",
    "vellai","vella","vell","perum","peruma","perumal","amma","amman","ammal",
    "appan","annan","ramalinga","rama","raja","subramania","venkatesa","sakthi",
    "shakti","saravana","krishna","lakshmi","ganapathi","ganapathy","kamaraja",
    "aruna","ananda","bala","kumara","arumuga","karaikal","puducherry",
)}
PREFIX["nadu"] = "நடு"
PREFIX.update({k:WORDS[k] for k in ("siru","seetha","sita","seeni","solai","sola","chola","sangaran","sangara","sankara","sankaran","poosari","ellai","melai")})

# Longest suffix wins; add doubled variants only when present in the input.
SUFFIX = {
    "palayam":"பாளையம்", "palaiyam":"பாளையம்", "paalayam":"பாளையம்",
    "pālaiyam":"பாளையம்", "pālayam":"பாளையம்", "palaym":"பாளையம்",
    "patti":"பட்டி", "patty":"பட்டி", "pattti":"பட்டி", "pātti":"பாட்டி",
    "pakkam":"பாக்கம்", "pākkam":"பாக்கம்", "paakkam":"பாக்கம்",
    "vakkam":"வாக்கம்", "vākkam":"வாக்கம்", "bakkam":"பாக்கம்", "bākkam":"பாக்கம்",
    "puram":"புரம்", "pura":"புர", "pudur":"புதூர்", "pudhur":"புதூர்",
    "pudoor":"புதூர்", "pudūr":"புதூர்", "puthur":"புத்தூர்", "puttur":"புத்தூர்",
    "puttūr":"புத்தூர்", "puthoor":"புத்தூர்", "pudupatti":"புதுப்பட்டி",
    "pettai":"பேட்டை", "petta":"பேட்டை", "pet":"பேட்டை", "pett":"பேட்டை",
    "kudi":"குடி", "kudy":"குடி", "gudi":"குடி", "gudy":"குடி", "gudhi":"குடி", "kudhi":"குடி", "kudiyiruppu":"குடியிருப்பு",
    "kuppam":"குப்பம்", "kuppām":"குப்பம்", "vilai":"விளை", "vila":"விளை",
    "kulam":"குளம்", "kulum":"குளம்", "thoppu":"தோப்பு", "toppu":"தோப்பு",
    "medu":"மேடு", "mēdu":"மேடு", "meedu":"மேடு", "kadu":"காடு", "kaadu":"காடு",
    "kādu":"காடு", "gadu":"காடு", "kadai":"கடை", "kottai":"கோட்டை",
    "kōttai":"கோட்டை", "kottam":"கோட்டம்", "karai":"கரை", "valavu":"வளவு", "valasu":"வலசு", "colony":" காலனி",
    "vayal":"வயல்", "mangalam":"மங்கலம்", "natham":"நத்தம்", "nattam":"நத்தம்",
    "nagar":"நகர்", "nagaram":"நகரம்", "pattinam":"பட்டினம்", "patnam":"பட்டணம்",
    "pattanam":"பட்டணம்", "theru":"தெரு", "thottam":"தோட்டம்",
    "thangal":"தாங்கல்", "thāngal":"தாங்கல்", "tangal":"தாங்கல்", "tāngal":"தாங்கல்",
    "cheri":"சேரி", "chery":"சேரி", "cherri":"சேரி", "sheri":"சேரி",
    "seri":"சேரி", "cheru":"சேரு", "padi":"பாடி", "pādi":"பாடி", "paadi":"பாடி",
    "badi":"பாடி", "bādi":"பாடி", "viduthi":"விடுதி", "viduthy":"விடுதி",
    "viduti":"விடுதி", "kurichi":"குறிச்சி", "kurichchi":"குறிச்சி",
    "kurichy":"குறிச்சி", "kurchi":"குறிச்சி", "kuzhi":"குழி", "kuli":"குளி",
    "kuzhy":"குழி", "kunnu":"குன்னு", "kundru":"குன்று", "konam":"கோணம்",
    "madu":"மடு", "palam":"பாலம்", "pallam":"பள்ளம்", "palli":"பள்ளி",
    "pally":"பள்ளி", "pallai":"பள்ளை", "malai":"மலை", "malay":"மலை",
    "kondan":"கொண்டான்", "kandan":"கண்டன்", "goundan":"கவுண்டன்",
    "gounder":"கவுண்டர்", "nayakkan":"நாயக்கன்", "naikan":"நாயக்கன்", "naicken":"நாயக்கன்", "goundam":"கவுண்டம்",
    "nayakar":"நாயக்கர்", "naicker":"நாயக்கர்", "chetti":"செட்டி",
    "chettiar":"செட்டியார்", "nadar":"நாடார்", "pillai":"பிள்ளை",
    "kovil":"கோவில்", "koil":"கோயில்", "koyil":"கோயில்", "kovel":"கோவில்",
    "thurai":"துறை", "turai":"துறை", "thoor":"தூர்", "thur":"தூர்",
    "thūr":"தூர்", "yur":"யூர்", "yūr":"யூர்",
    "yoor":"யூர்", "nur":"னூர்", "nūr":"னூர்", "noor":"னூர்", "ur":"ஊர்",
    "ūr":"ஊர்", "oor":"ஊர்", "endal":"ஏந்தல்", "enthai":"ஏந்தை",
    "kottiyur":"கோட்டியூர்", "kattalai":"கட்டளை", "valasai":"வலசை",
    "kollai":"கொல்லை", "karadu":"கரடு", "kanmai":"கண்மாய்",
    "vaikkal":"வாய்க்கால்", "vaikal":"வாய்க்கால்", "kaduvetti":"காடுவெட்டி", "moorthy":"மூர்த்தி", "moorthi":"மூர்த்தி", "murthy":"மூர்த்தி", "murthi":"மூர்த்தி", "samudram":"சமுத்திரம்", "samuthiram":"சமுத்திரம்", "samuthram":"சமுத்திரம்", "vasal":"வாசல்", "eri":"ஏரி",
}
for s in tuple(SUFFIX):
    if len(s) >= 3 and s[0] in "pk" and not s.startswith(("pp", "kk")):
        SUFFIX.setdefault(s[0] + s, {"p":"ப்","k":"க்"}[s[0]] + SUFFIX[s])

# Tamil vowel sign / independent vowel. Macron lengths are not discarded.
VOWEL = {
    "a":("அ",""), "aa":("ஆ","ா"), "ā":("ஆ","ா"), "i":("இ","ி"),
    "ii":("ஈ","ீ"), "ī":("ஈ","ீ"), "ee":("ஈ","ீ"), "u":("உ","ு"),
    "uu":("ஊ","ூ"), "ū":("ஊ","ூ"), "oo":("ஊ","ூ"), "e":("எ","ெ"),
    "ē":("ஏ","ே"), "ai":("ஐ","ை"), "o":("ஒ","ொ"), "ō":("ஓ","ோ"),
    "au":("ஔ","ௌ"), "ou":("ஔ","ௌ"),
}
CONS = {
    "k":"க","g":"க","kh":"க","gh":"க","c":"க","ch":"ச","s":"ச",
    "sh":"ஷ","ṣ":"ஷ","ś":"ஷ","j":"ஜ","jh":"ஜ","t":"ட","d":"ட",
    "th":"த","dh":"த","ṭ":"ட","ḍ":"ட","p":"ப","b":"ப","ph":"ப","bh":"ப",
    "m":"ம","n":"ன","ṇ":"ண","ñ":"ஞ","ṅ":"ங","r":"ர","ṟ":"ற","l":"ல",
    "ḷ":"ள","ḻ":"ழ","zh":"ழ","v":"வ","w":"வ","y":"ய","h":"ஹ",
    "f":"ஃப","q":"க","z":"ஜ","x":"க்ஸ",
}
INITIAL = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [
    "ஏ","பி","சி","டி","ஈ","எஃப்","ஜி","எச்","ஐ","ஜே","கே","எல்","எம்",
    "என்","ஓ","பி","கியூ","ஆர்","எஸ்","டி","யூ","வி","டபிள்யூ","எக்ஸ்","ஒய்","இசட்",
]))

def key(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def roman(value):
    # Keep macrons and phonemic diacritics, drop stress accents, breve etc.
    result=[]
    for ch in unicodedata.normalize("NFC", value.casefold()):
        if ch in "āīūēōṇñṅṭḍṟḷḻṣś":
            result.append(ch)
        elif ch.isascii() and ch.isalpha():
            result.append(ch)
        elif unicodedata.category(ch).startswith("M"):
            continue
        else:
            stripped="".join(c for c in unicodedata.normalize("NFD", ch)
                             if not unicodedata.category(c).startswith("M"))
            if len(stripped)==1 and stripped.isascii() and stripped.isalpha():
                result.append(stripped)
            else:
                raise ValueError(f"Unsupported roman spelling character {ch!r}")
    return "".join(result)


def phonetic(value):
    """Render romanized syllables with context-sensitive Tamil consonants."""
    s=roman(value)
    # Final y after a consonant generally spells the short i ending in
    # romanized South Indian place names (not a terminal /y/ glide).
    if len(s)>1 and s[-1]=="y" and s[-2] not in "aāiīuūeēoō":
        s=s[:-1]+"i"
    result=[]
    i=0
    while i < len(s):
        v=next((x for x in (s[i:i+2],s[i:i+1]) if x in VOWEL), None)
        if v:
            result.append(VOWEL[v][0]); i+=len(v); continue
        # Context-dependent digraphs and nasal + stop clusters.
        tail=s[i:]
        if tail.startswith(("tth","dth","dhd")):
            c,n="த்த",3
        elif tail.startswith("chch"):
            c,n="ச்ச",4
        elif tail.startswith("rr"):
            c,n="ற்ற",2
        elif tail.startswith("ng"):
            # 'ng' before k/g or a consonant is a nasal; between vowels it
            # normally represents ங்க in roman Tamil names (Mangalam).
            c,n=("ங",2) if len(tail)==2 or tail[2] in "kg" else ("ங்க",2)
        elif tail.startswith("nj"):
            c,n="ஞ்ச",2
        elif tail.startswith("ny"):
            c,n="ஞ",2
        elif tail.startswith("ndh"):
            c,n="ந்த",3
        elif tail.startswith("nth"):
            c,n="ந்த",3
        elif tail.startswith(("nd","nt")):
            c,n="ண்ட",2
        elif tail.startswith("ll"):
            c,n="ள்ள",2
        elif tail.startswith("nn"):
            c,n="ன்ன",2
        elif tail.startswith(("kk","gg","tt","dd","pp","bb","mm","vv","ss","cc")):
            unit=tail[0]; c=CONS[unit]; c,n=c+"்"+c,2
        else:
            unit=next((x for x in (tail[:2],tail[:1]) if x in CONS),None)
            if not unit:
                raise ValueError(f"Unsupported roman spelling {s!r} at {i}")
            c,n=CONS[unit],len(unit)
            if unit=="n" and i==0: c="ந"
            if unit=="t" and i==0: c="த"
            if unit=="d" and i==0: c="த"
            if unit=="c" and tail[1:2] in ("e","i","ē","ī"): c="ச"
        i+=n
        v=next((x for x in (s[i:i+2],s[i:i+1]) if x in VOWEL),None)
        if v:
            result.append(c+VOWEL[v][1]); i+=len(v)
        else:
            # The x token already contains a cluster but ends in ச்-base.
            result.append(c+"்")
    return "".join(result)



# Learn frequently repeated, unambiguous phonetic affixes from already
# source-backed *spellings*. They never establish official identity.
# Fold vowel length, voicing, dental/retroflex and gemination only to align
# letter boundaries. Require exact phonetic-key equality for the full pair.
# Keep the actual Tamil spelling (not the folded form).
_TAMIL_C = dict(zip("கஙசஞடணதநபமயரலவழளறனஜஷஸஹ",
                    ("k","n","c","n","t","n","t","n","p","m","y","r","l","v","z","l","r","n","c","c","c","h")))
_TAMIL_V = dict(zip("அஆஇஈஉஊஎஏஐஒஓஔ",("a","a","i","i","u","u","e","e","ai","o","o","au")))
_TAMIL_SIGN = {"":"a","ா":"a","ி":"i","ீ":"i","ு":"u","ூ":"u","ெ":"e","ே":"e","ை":"ai",
               "ொ":"o","ோ":"o","ௌ":"au","்":""}
_TAMIL_UNITS = re.compile(r"[அஆஇஈஉஊஎஏஐஒஓஔ]|[கஙசஞடணதநபமயரலவழளறனஜஷஸஹ][ாிீுூெேைொோௌ்]?")
_FOLD_SUBS = (("ch","c"),("sh","c"),("zh","z"),("th","t"),("dh","t"),
              ("kh","k"),("gh","k"),("ph","p"),("bh","p"),("ng","nk"),("nj","nc"),
              ("aa","a"),("ee","i"),("oo","u"),("ii","i"),("uu","u"))
_FOLD_CHARS = str.maketrans("āīūēōṇñṅṭḍṟḷḻṣśbdgjqwfs","aiueonnnttrlzccptkckvpc")

def fold_roman(value):
    value=roman(value)
    for a,b in _FOLD_SUBS:
        value=value.replace(a,b)
    return re.sub(r"(.)\1+",r"\1",value.translate(_FOLD_CHARS))

def tamil_units(value):
    units=_TAMIL_UNITS.findall(value)
    if "".join(units)!=value:
        return []
    return units

def fold_tamil(units):
    raw="".join(_TAMIL_V[u] if u in _TAMIL_V else _TAMIL_C[u[0]]+_TAMIL_SIGN[u[1:]] for u in units)
    return re.sub(r"(.)\1+",r"\1",raw)

def learn_affixes(pairs):
    counts=(defaultdict(Counter),defaultdict(Counter))
    for base,tamil in sorted(set(pairs)):
        try:
            base=roman(base)
            units=tamil_units(tamil)
            if not units or len(base)<7 or fold_roman(base)!=fold_tamil(units):
                continue
        except ValueError:
            continue
        for n in range(4,len(base)-2):
            for direction,part in ((0,base[:n]),(1,base[-n:])):
                folded=fold_roman(part)
                possible=[]
                for j in range(1,len(units)):
                    u=units[:j] if direction==0 else units[-j:]
                    if fold_tamil(u)==folded:
                        possible.append("".join(u))
                if len(set(possible))==1:
                    counts[direction][part][possible[0]]+=1
    choices=[]
    for group in counts:
        result={}
        for part,variants in group.items():
            name,n=variants.most_common(1)[0]
            if n>=3 and n/sum(variants.values())>=0.9:
                result[part]=name
        choices.append(result)
    return choices

def join_compound(left,right):
    """Attach independent vowels to preceding Tamil consonants in a compound."""
    if left.endswith("்") and right and right[0] in "அஆஇஈஉஊஎஏஐஒஓஔ":
        sign=dict(zip("அஆஇஈஉஊஎஏஐஒஓஔ",("", "ா","ி","ீ","ு","ூ","ெ","ே","ை","ொ","ோ","ௌ")))[right[0]]
        if left.endswith("ங்"):
            return left+"க"+sign+right[1:]
        return left[:-1]+sign+right[1:]
    return left+right


def roman_variant(value):
    if not re.fullmatch(r"[A-Za-zāīūēōé]+",value,re.I):
        return None
    # Only use unambiguous spelling variants, not broad phonetic homonyms.
    s=roman(value).translate(str.maketrans("āīūēō","aiueo"))
    return re.sub(r"(.)\1+",r"\1",s)

class TamilTransliterator:
    """Use verified-name spellings only as hints for new, unverified labels."""
    def __init__(self, pairs=()):
        self.scoped=defaultdict(set)
        self.global_names=defaultdict(set)
        self.words=defaultdict(set)
        self.variant_scoped=defaultdict(set)
        self.variant_global=defaultdict(set)
        pairs=list(pairs)
        for district, base, tamil in pairs:
            if not base or not tamil:
                continue
            k=key(base)
            self.scoped[district,k].add(tamil)
            self.global_names[k].add(tamil)
            if variant:=roman_variant(base):
                self.variant_scoped[district,variant].add(tamil)
                self.variant_global[variant].add(tamil)
            a=base.split(); b=tamil.split()
            # Extract single-token spelling hints only from unambiguous
            # aligned words; don't infer an arbitrary split of a compound.
            if len(a)==len(b):
                for x,y in zip(a,b):
                    if re.fullmatch(r"[A-Za-zāīūēōṇñṅṭḍṟḷḻṣśé]+",x, re.I) and re.fullmatch(r"[\u0b80-\u0bff]+",y):
                        self.words[key(x)].add(y)

        self.learned_prefix,self.learned_suffix=learn_affixes(
            (base,tamil) for base,tamils in self.words.items() for tamil in tamils if len(tamils)==1)
        self.prefix={**self.learned_prefix,**PREFIX}
        self.suffix={**self.learned_suffix,**SUFFIX}
        self.suffix_order=sorted(self.suffix,key=lambda x:(-len(x),x not in SUFFIX,x))
        self.prefix_order=sorted(self.prefix,key=lambda x:(-len(x),x not in PREFIX,x))

    @staticmethod
    def only(values):
        return next(iter(values)) if len(values)==1 else None

    def known(self, value, district):
        k=key(value)
        scoped=self.scoped.get((district,k),set())
        if scoped:
            return self.only(scoped)
        global_values=self.global_names.get(k,set())
        if global_values:
            return self.only(global_values)
        if variant:=roman_variant(value):
            scoped=self.variant_scoped.get((district,variant),set())
            if scoped:
                return self.only(scoped)
            return self.only(self.variant_global.get(variant,set()))
        return None

    def word(self, value, district, depth=0):
        if re.fullmatch(r"[\u0b80-\u0bff]+",value):
            return value
        k=key(value)
        if k in REVIEWED:
            return REVIEWED[k]
        if k in WORDS:
            return WORDS[k]
        # Initialism, not a spelling of a proper word.
        if value.isascii() and value.isalpha() and value.isupper():
            return ".".join(INITIAL[c] for c in value)+"."
        if len(value)==1 and value.isascii() and value.isalpha():
            return INITIAL[value.upper()]+"."
        if (hint:=self.known(value,district)) and " " not in hint:
            return hint
        if (hint:=self.only(self.words.get(k,set()))):
            return hint
        k=roman(value)
        if k in SUFFIX:
            return SUFFIX[k]
        if k in self.learned_prefix:
            return self.learned_prefix[k]
        if k in self.learned_suffix:
            return self.learned_suffix[k]
        if depth<5:
            # Prefer recognized administrative/place endings before phonetics.
            for end in self.suffix_order:
                if k.endswith(end) and len(k)-len(end)>=2:
                    stem=k[:-len(end)]
                    # An ending oor/ur after a vowel is not a separate
                    # independent vowel in a compound; preserve the syllable.
                    if end in ("ur","ūr","oor") and stem[-1] in "aāiīuūeēoō":
                        continue
                    # In compounds, the common -ur suffix binds to the last
                    # consonant: 'Kumar' + 'ur' -> குமாரூர், not குமார் ஊர்.
                    left=self.word(stem,district,depth+1)
                    right=self.suffix[end]
                    if end.startswith("g") and stem.endswith("n") and left.endswith(("ன்","ந்")) and right.startswith("க"):
                        left=left[:-2]+"ங்"
                    return join_compound(left,right)
            for start in self.prefix_order:
                if k.startswith(start) and len(k)-len(start)>=3:
                    return join_compound(self.prefix[start],self.word(k[len(start):],district,depth+1))
        return phonetic(k)

    def render(self, value, district=None):
        value=unicodedata.normalize("NFC",value.strip())
        if (qualified := render_qualified_native(value)) is not None:
            return qualified,"rule_based_transliteration"
        k=key(value)
        if k in REVIEWED:
            return REVIEWED[k],"reviewed_spellings"
        if (hint:=self.known(value,district)):
            return hint,"reference_spelling_hint"
        # Normalize accents whose combining marks may not have a composed char.
        # Preserve macrons; remove only other combining stress/format markers.
        value="".join(c for c in value if not unicodedata.category(c).startswith("M")
                      or "\u0b80"<=c<="\u0bff")
        # Keep uppercase initialisms together; preserve compound spelling.
        # Apostrophes are nonphonemic in these place labels; keep content.
        value=re.sub(r"(?<=\w)'s\b","s",value,flags=re.I)
        value=value.replace("'","").replace("’","")
        token=re.compile(r"[\u0b80-\u0bff]+|[^\W\d_]+|[0-9]+|[^\w]",re.UNICODE)
        pieces=token.findall(value)
        if "".join(pieces)!=value:
            raise ValueError(f"Unparsed spelling: {value!r}")
        out=[]
        previous=""
        for t in pieces:
            if t[0].isalpha():
                if previous in ("phase","bit","block","part") and t in ("I","II","III","IV","V"):
                    out.append(str({"I":1,"II":2,"III":3,"IV":4,"V":5}[t]))
                else:
                    # Short words inside a period-separated initialism.
                    out.append(self.word(t,district))
                previous=key(t)
            elif t.isdigit():
                out.append(t); previous=t
            elif t in " .(),/-&–" or t.isspace():
                out.append(" " if t.isspace() else t)
            else:
                raise ValueError(f"Unsupported label punctuation {t!r}: {value!r}")
        result=" ".join("".join(out).replace("..",".").split())
        return unicodedata.normalize("NFC",translate_qualifiers(value,result)),"rule_based_transliteration"

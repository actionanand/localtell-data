"""Eastern India display spellings, not independently certified official names."""
import re
import unicodedata as ud

import central_india_transliteration as shared
from sanskrit_transliteration import render_regional

# Reviewed display decisions for current district and state identities.
# Historic region names are not substituted for modern boundaries.
REVIEWED_TEXT = """
Bihar|பீகார்|बिहारप्रदेशः (बिहार्)
Jharkhand|ஜார்க்கண்ட்|झारखण्डः
Odisha|ஒடிசா|ओडिशाराज्यम्
West Bengal|மேற்கு வங்காளம்|पश्चिमवङ्गः
Araria|அரரியா|अररिया
Araria District|அரரியா மாவட்டம்|अररिया जनपदः
Arwal|அர்வால்|अर्वाल्
Aurangabad|ஔரங்காபாத்|औरङ्गाबाद्
Banka|பாங்கா|बाँका
Begusarai|பேகுசராய்|बेगूसराय्
Bhagalpur|பாகல்பூர்|भागल्पुर्
Bhojpur|போஜ்பூர்|भोजपुरम्
Buxar|பக்சர்|बक्सर्
Darbhanga|தர்பங்கா|दर्भङ्गा
East Champaran|கிழக்கு சம்பாரண்|पूर्वचम्पारणम्
Gaya|கயா|गया
Gopalganj|கோபால்கஞ்ச்|गोपाल्गञ्ज्
Jamui|ஜமுய்|जमुई
Jehanabad|ஜெஹானாபாத்|जहानाबाद्
Kaimur|கைமூர்|कैमूर्
Katihar|கடிஹார்|कटिहार्
Khagaria|ககரியா|खगडिया
Kishanganj|கிஷன்கஞ்ச்|किशन्गञ्ज्
Lakhisarai|லகிசராய்|लखीसराय्
Madhepura|மதேபுரா|मधेपुरा
Madhubani|மதுபனி|मधुबनी
Munger|முங்கேர்|मुङ्गेर्
Muzaffarpur|முசஃபர்பூர்|मुजफ्फर्पुर्
Nalanda|நாளந்தா|नालन्दा
Nawada|நவாடா|नवादा
Patna|பாட்னா|पट्ना
Purnia|பூர்ணியா|पूर्णिया
Rohtas|ரோஹ்தாஸ்|रोह्तास्
Saharsa|சஹர்சா|सहर्सा
Samastipur|சமஸ்திபூர்|समस्तिपुर्
Saran|சாரண்|सारण्
Sheikhpura|ஷேக்புரா|शेख्पुरा
Sheohar|ஷியோஹர்|शिवहर्
Sitamarhi|சீதாமர்ஹி|सीतामढी
Siwan|சிவான்|सिवान्
Supaul|சுபௌல்|सुपौल्
Vaishali|வைசாலி|वैशाली
West Champaran|மேற்கு சம்பாரண்|पश्चिमचम्पारणम्
Bokaro|பொகாரோ|बोकारो
Chatra|சத்ரா|चतरा
Deoghar|தேவ்கர்|देवघरम्
Dhanbad|தன்பாத்|धन्बाद्
Dumka|தும்கா|दुम्का
East Singhbhum|கிழக்கு சிங்பூம்|पूर्वसिंहभूमिः
Garhwa|கர்வா|गढ्वा
Giridih|கிரிடிஹ்|गिरिडीह्
Godda|கோட்டா|गोड्डा
Gumla|கும்லா|गुम्ला
Hazaribagh|ஹசாரிபாக்|हजारीबाग्
Jamtara|ஜாம்தாரா|जाम्ताडा
Khunti|கூண்டி|खूँटी
Kodarma|கோடர்மா|कोडर्मा
Latehar|லாதேஹார்|लातेहार्
Lohardaga|லோஹர்தகா|लोहरदगा
Pakur|பாகூர்|पाकुड्
Palamu|பலாமூ|पलामू
Ramgarh|ராம்கர்|रामगढ्
Ranchi|ராஞ்சி|राँची
Sahibganj|சாஹிப்கஞ்ச்|साहिब्गञ्ज्
Seraikela-Kharsawan|சராய்கேலா-கர்சாவான்|सराय्केला-खर्सावाँ
Simdega|சிம்தேகா|सिम्डेगा
West Singhbhum|மேற்கு சிங்பூம்|पश्चिमसिंहभूमिः
Angul|அங்குல்|अङ्गुल्
Balangir|பலாங்கிர்|बलाङ्गिर्
Baleshwar|பாலேஷ்வர்|बालेश्वरः
Bargarh|பர்கர்|बर्गढ्
Bhadrak|பத்ரக்|भद्रक्
Boudh|பௌத்|बौध्
Cuttack|கட்டக்|कटकम्
Debagarh|தேபகர்|देबगढ्
Dhenkanal|தேங்கனாள்|ढेङ्कानाल्
Gajapati|கஜபதி|गजपतिः
Ganjam|கஞ்சாம்|गञ्जाम्
Jagatsinghapur|ஜகத்சிங்பூர்|जगत्सिंहपुरम्
Jajpur|ஜாஜ்பூர்|याज्पुर्
Jharsuguda|ஜார்சுகுடா|झार्सुगुडा
Kalahandi|கலாஹாண்டி|कालाहाण्डी
Kandhamal|கந்தமால்|कन्धमाल्
Kendrapara|கேந்திரபடா|केन्द्रपडा
Kendujhar|கேந்துஜர்|केन्दुझर्
Khordha|கோர்தா|खोर्धा
Koraput|கோராபுட்|कोरापुट्
Malkangiri|மல்கான்கிரி|मल्कान्गिरिः
Mayurbhanj|மயூர்பஞ்ச்|मयूरभञ्ज्
Nabarangapur|நபரங்கபூர்|नबरङ्गपुर्
Nayagarh|நயாகர்|नयागढ्
Nuapada|நுவாபடா|नुआपडा
Puri|பூரி|पुरी
Rayagada|ராயகடா|रायगडा
Sambalpur|சம்பல்பூர்|सम्बल्पुर्
Subarnapur|சுபர்ணபூர்|सुबर्णपुर्
Sundargarh|சுந்தர்கர்|सुन्दरगढ्
Alipurduar|அலிபுர்துவார்|अलीपुरद्वारम्
Bankura|பாங்குரா|बाँकुडा
Birbhum|பீர்பூம்|वीरभूमिः
Cooch Behar|கூச் பிஹார்|कूच् बिहार्
Dakshin Dinajpur|தெற்கு தினாஜ்பூர்|दक्षिणदिनाज्पुर्
Darjeeling|டார்ஜிலிங்|दार्जीलिङ्ग्
Hooghly|ஹூக்ளி|हुग्ली
Howrah|ஹவுரா|हावडा
Jalpaiguri|ஜல்பைகுரி|जलपाईगुडी
Jhargram|ஜார்கிராம்|झाड्ग्रामः
Kalimpong|காலிம்போங்|कालिम्पोङ्ग्
Kolkata|கொல்கத்தா|कोल्काता
Maldah|மால்தா|माल्दा
Murshidabad|முர்ஷிதாபாத்|मुर्शिदाबाद्
Nadia|நதியா|नदिया
North 24 Parganas|வடக்கு 24 பர்கனாக்கள்|उत्तर 24 परगनाः
Paschim Bardhaman|மேற்கு பர்தமான்|पश्चिमवर्धमानम्
Paschim Medinipur|மேற்கு மேதினிபூர்|पश्चिममेदिनीपुरम्
Purba Bardhaman|கிழக்கு பர்தமான்|पूर्ववर्धमानम्
Purba Medinipur|கிழக்கு மேதினிபூர்|पूर्वमेदिनीपुरम्
Purulia|புருலியா|पुरुलिया
South 24 Parganas|தெற்கு 24 பர்கனாக்கள்|दक्षिण 24 परगनाः
Uttar Dinajpur|வடக்கு தினாஜ்பூர்|उत्तरदिनाज्पुर्
Bhubaneswar|புவனேஸ்வர்|भुवनेश्वरः
Konark|கோனார்க்|कोणार्कः
Jagannath|ஜகந்நாதர்|जगन्नाथः
Bodh Gaya|புத்த கயா|बोधगया
Bodhgaya|புத்த கயா|बोधगया
Rajgir|ராஜ்கிர்|राजगीर्
Jamshedpur|ஜாம்ஷெட்பூர்|जम्शेद्पुर्
Durgapur|துர்காபூர்|दुर्गापुरम्
Asansol|அசன்சோல்|आसन्सोल्
Siliguri|சிலிகுரி|सिलिगुडी
Kalighat|காளிகாட்|कालीघाट्
Balasore|பாலசோர்|बालासोर्
Rourkela|ரூர்கேலா|राउर्केला
गौसुरपट्टी (Gausurpatti)|கௌசுர்பட்டி|गौसुरपट्टी
तेर्हगाछ (Terhagachh)|தெர்ஹகாச்|तेर्हगाछ्
दरबार (Darbar)|தர்பார்|दरबार्
बाल्चन्द (Balchand)|பால்சந்த்|बाल्चन्द्
महेशपट्टी (Maheshpatti)|மஹேஷ்பட்டி|महेशपट्टी
लडानिया (Ladaniya)|லடானியா|लडानिया
लौकाही (Laukahi)|லௌகாஹி|लौकाही
सिक्टी (Sikti)|சிக்டி|सिक्टी
گوملا (Gumla)|கும்லா|गुम्ला
ଟଭାଗୋଲରାଗଡ଼ (Tavagolaragarh)|தவகோலராகர்|टभागोलरागढ्
ବଣିଆ ସାହି (Bania Sahii)|பணியா சாஹி|बणिआ साही
जोरेपोखरी (Jorepokhri)|ஜோரேபோக்ரி|जोरेपोख्री
অমরকানন (Amarkanan)|அமர்கானன்|अमरकाननम्
উত্তর দেয়াড়া (Uttar Diara)|உத்தர் தியாரா|उत्तरदेयाडा
কুস্থল (Kusthal)|குஸ்தல்|कुस्थलम्
খামারপাড়া (Khamarpara)|காமார்பாரா|खामारपाडा
চাতরা (Chatra)|சாத்ரா|चातरा
জালালপুর (Jalalpur)|ஜலால்பூர்|जलाल्पुर्
জোঁকা (Jonka)|ஜோங்கா|जोँका
তুরুকবারিহাট (Turukbarihat)|துருக்பாரிஹாட்|तुरुक्बारिहाट्
বল্লভপুর (Ballavpur)|பல்லவ்பூர்|वल्लभपुरम्
মহাম্মদপুরনগর (Mahammadpurnagar)|மஹம்மத்பூர்நகர்|महाम्मद्पुर्नगर्
মাহেশ (Mahesh)|மாஹேஷ்|माहेश्
সাহাপুর (Sahapur)|சாஹாபூர்|साहापुर्
হিলি (Hili)|ஹிலி|हिली
Administrative area: Koraput district|நிர்வாகப் பகுதி - கோராபுட் மாவட்டம்|प्रशासनक्षेत्रम् - कोरापुट् जनपदः
"""
REVIEWED = {}
for line in REVIEWED_TEXT.strip().splitlines():
    raw, ta, sa = line.split("|")
    k = shared.key(raw)
    if k in REVIEWED:
        raise ValueError("Duplicate Eastern reviewed spelling: " + raw)
    REVIEWED[k] = (ta, sa)

validate = shared.validate
PACKS = {"BR", "JH", "OD", "WB"}


def reviewed(raw):
    k = shared.key(raw)
    if k in REVIEWED:
        return REVIEWED[k]
    for suffix in (" tahsil", " tehsil", " tahsīl", " district"):
        if k.endswith(suffix) and k[:-len(suffix)] in REVIEWED:
            n = REVIEWED[k[:-len(suffix)]]
            role = shared.TERMS[suffix.strip()]
            return n[0] + " " + role[0], n[1] + " " + role[1]
    return None


def render(raw, code, lang, *, field="name", row=None):
    if lang == "sa":
        return render_regional(raw, code, field=field, row=row)
    if code not in PACKS or lang not in {"ta", "sa"}:
        raise ValueError("Unsupported Eastern pack/language")
    if (name := reviewed(raw)) is not None:
        result = name[0 if lang == "ta" else 1]
        if validate(result, lang) != result:
            raise ValueError(f"Invalid reviewed label: {raw!r}")
        return result, "reviewed_transliteration", "reviewed_eastern_display_spelling"
    # These two separators occur in the exact audited source inventory.
    # Retain the complete canonical value in the base and review TSV.
    clean = raw.replace(";", " - ").replace(chr(92), " ").strip()
    # The Central phonetic policy is reused without modifying it.
    return shared.render(clean, "MP", lang)

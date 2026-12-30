"""Tamil and Sanskrit-first display spellings for MP, CG, UP, UK.

Exact administrative/religious names are reviewed display decisions. Other
local names use pronunciation-based transliteration, not a claim of official
Sanskrit or Tamil names. In particular a written Sanskrit consonant with no
vowel is marked with virama, including within explicit consonant clusters.
"""
import re
import unicodedata as ud

import west_india_transliteration as phonetics
import sanskrit_name_policy as sanskrit

REVIEWED_TEXT = """
Madhya Pradesh|மத்தியப் பிரதேசம்|मध्यप्रदेशः
Chhattisgarh|சத்தீஸ்கர்|छत्तीसगढप्रदेशः (छत्तीस्गढ्)
Uttar Pradesh|உத்தரப் பிரதேசம்|उत्तरप्रदेशः
Uttarakhand|உத்தராகண்ட்|उत्तराखण्डम्
Agar Malwa|ஆகர் மால்வா|आगर् मालवा
Alirajpur|அலிராஜ்பூர்|अलीराज्पुर्
Anuppur|அனுப்பூர்|अनूपपुरम्
Ashoknagar|அசோக்நகர்|अशोकनगरम्
Balaghat|பாலாகாட்|बालाघाट्
Barwani|பர்வானி|बड्वानी
Betul|பேதூல்|बैतूल्
Bhind|பிண்ட்|भिण्ड्
Bhopal|போபால்|भोपाल्
Burhanpur|புர்ஹான்பூர்|बुर्हान्पुर्
Chhatarpur|சத்தர்பூர்|छतर्पुर्
Chhindwara|சிந்த்வாரா|छिन्द्वाडा
Damoh|தமோ|दमोह्
Datia|ததியா|दतिया
Dewas|தேவாஸ்|देवास्
Dhar|தார்|धार्
Dindori|திண்டோரி|डिण्डोरी
Guna|குணா|गुना
Gwalior|குவாலியர்|ग्वालियर्
Harda|ஹர்தா|हर्दा
Indore|இந்தூர்|इन्दौर्
Jabalpur|ஜபல்பூர்|जबल्पुर्
Jhabua|ஜாபுவா|झाबुआ
Katni|கட்னி|कट्नी
Khandwa|காண்ட்வா|खण्ड्वा
Khargone|கர்கோன்|खर्गोन्
Maihar|மைஹர்|मैहर्
Mandla|மண்ட்லா|मण्ड्ला
Mandsaur|மந்த்சௌர்|मन्द्सौर्
Mauganj|மௌகஞ்ச்|मौगञ्ज्
Morena|மொரேனா|मुरैना
Narmadapuram|நர்மதாபுரம்|नर्मदापुरम्
Narsinghpur|நரசிங்பூர்|नृसिंहपुरम्
Neemuch|நீமச்|नीमच्
Niwari|நிவாரி|निवाडी
Pandhurna|பாந்துர்ணா|पाण्डुर्णा
Panna|பன்னா|पन्ना
Raisen|ராய்சேன்|राय्सेन्
Rajgarh|ராஜ்கர்|राज्गढ्
Ratlam|ரத்லாம்|रत्लाम्
Rewa|ரேவா|रीवा
Sagar|சாகர்|सागरः
Satna|சத்னா|सतना
Sehore|சீஹோர்|सीहोर्
Seoni|சியோனி|सिवनी
Shahdol|ஷஹ்டோல்|शह्डोल्
Shajapur|ஷாஜாபூர்|शाजापुर्
Sheopur|ஷியோபூர்|श्योपुर्
Shivpuri|சிவபுரி|शिवपुरी
Sidhi|சீதி|सीधी
Singrauli|சிங்ரௌலி|सिङ्ग्रौली
Tikamgarh|டீகம்கர்|टीकम्गढ्
Ujjain|உஜ்ஜைன்|उज्जयिनी
Umaria|உமரியா|उमरिया
Vidisha|விதிஷா|विदिशा
Balod|பாலோத்|बालोद्
Baloda Bazar|பலோதா பஜார்|बलोदा बाजार्
Balrampur|பல்ராம்பூர்|बलरामपुरम्
Bastar|பஸ்தர்|बस्तर्
Bemetara|பெமேதரா|बेमेतरा
Bijapur|பீஜாப்பூர்|बीजापुरम्
Bilaspur|பிலாஸ்பூர்|बिलास्पुर्
Dantewada|தந்தேவாடா|दन्तेवाडा
Dhamtari|தம்தரி|धम्तरी
Durg|துர்க்|दुर्गम्
Gariaband|கரியாபந்த்|गरियाबन्द्
Gaurela-Pendra-Marwahi|கௌரேலா-பெண்ட்ரா-மர்வாஹி|गौरेला-पेण्ड्रा-मर्वाही
Janjgir-Champa|ஜாஞ்ஜ்கீர்-சாம்பா|जाञ्ज्गीर्-चाम्पा
Jashpur|ஜஷ்பூர்|जश्पुर्
Kabirdham|கபீர்தாம்|कबीरधाम
Khairagarh-Chhuikhadan-Gandai|கைராகர்-சுய்கதான்-கண்டாய்|खैरागढ्-छुईखदान्-गण्डई
Kondagaon|கொண்டாகாவ்|कोण्डागाव्
Korba|கோர்பா|कोर्बा
Koriya|கோரியா|कोरिया
Mahasamund|மகாசமுந்த்|महासमुन्द्
Manendragarh-Chirimiri-Bharatpur|மனேந்திரகர்-சிரிமிரி-பரத்பூர்|मनेन्द्रगढ्-चिरिमिरी-भरतपुरम्
Mohla-Manpur-Ambagarh Chowki|மோஹ்லா-மான்பூர்-அம்பாகர் சௌகி|मोह्ला-मान्पुर्-अम्बागढ् चौकी
Mungeli|முங்கேலி|मुङ्गेली
Narayanpur|நாராயண்பூர்|नारायणपुरम्
Raigarh|ராய்கர்|राय्गढ्
Raipur|ராய்ப்பூர்|राय्पुर्
Rajnandgaon|ராஜ்நந்த்காவ்|राज्नान्द्गाव्
Sakti|சக்தி|शक्तिः
Sarangarh-Bilaigarh|சாரங்கர்-பிலாய்கர்|सारङ्गढ्-बिलाईगढ्
Sukma|சுக்மா|सुक्मा
Surajpur|சூரஜ்பூர்|सूरज्पुर्
Surguja|சர்குஜா|सर्गुजा
Uttar Bastar Kanker|வடக்கு பஸ்தர் காங்கேர்|उत्तर-बस्तर् काङ्केर्
Agra|ஆக்ரா|आग्रा
Aligarh|அலிகர்|अलीगढ्
Ambedkar Nagar|அம்பேத்கர் நகர்|अम्बेड्कर् नगरम्
Amethi|அமேதி|अमेठी
Amroha|அம்ரோஹா|अमरोहा
Auraiya|ஔரையா|औरैया
Ayodhya|அயோத்தி|अयोध्या
Azamgarh|ஆசம்கர்|आजम्गढ्
Badaun|பதாயூன்|बदायूँ
Baghpat|பாக்பத்|बाग्पत्
Bahraich|பஹ்ராய்ச்|बहराइच्
Ballia|பலியா|बलिया
Banda|பாந்தா|बान्दा
Barabanki|பாராபங்கி|बाराबङ्की
Bareilly|பரேலி|बरेली
Basti|பஸ்தி|बस्ती
Bijnor|பிஜ்னோர்|बिज्नौर्
Bulandshahr|புலந்த்ஷஹர்|बुलन्द्शहर्
Chandauli|சந்தௌலி|चन्दौली
Chitrakoot|சித்ரகூட்|चित्रकूटम्
Deoria|தேவரியா|देवरिया
Etah|ஏடா|एटा
Etawah|இடாவா|इटावा
Farrukhabad|ஃபருகாபாத்|फर्रुखाबाद्
Fatehpur|ஃபதேபூர்|फतेह्पुर्
Firozabad|ஃபிரோசாபாத்|फिरोजाबाद्
Gautam Buddha Nagar|கௌதம புத்த நகர்|गौतमबुद्धनगरम्
Ghaziabad|காசியாபாத்|गाजियाबाद्
Ghazipur|காசிபூர்|गाजीपुर्
Gonda|கோண்டா|गोण्डा
Gorakhpur|கோரக்பூர்|गोरखपुरम्
Hamirpur|ஹமீர்பூர்|हमीरपुर्
Hapur|ஹாபூர்|हापुड्
Hardoi|ஹர்தோய்|हर्दोई
Hathras|ஹாத்ரஸ்|हाथ्रस्
Jalaun|ஜலௌன்|जालौन्
Jaunpur|ஜௌன்பூர்|जौन्पुर्
Jhansi|ஜான்சி|झाँसी
Kannauj|கன்னௌஜ்|कन्नौज्
Kanpur Dehat|கான்பூர் ஊரகம்|कान्पुर् ग्रामक्षेत्रम्
Kanpur Nagar|கான்பூர் நகர்|कान्पुर् नगरम्
Kasganj|காஸ்கஞ்ச்|कास्गञ्ज्
Kaushambi|கௌசாம்பி|कौशाम्बी
Kushinagar|குஷிநகர்|कुशीनगरम्
Lakhimpur Kheri|லகிம்பூர் கேரி|लखीम्पुर् खीरी
Lalitpur|லலித்பூர்|ललितपुरम्
Lucknow|லக்னோ|लख्नौ
Mahoba|மஹோபா|महोबा
Mahrajganj|மஹராஜ்கஞ்ச்|महाराज्गञ्ज्
Mainpuri|மைன்புரி|मैन्पुरी
Mathura|மதுரா|मथुरा
Mau|மௌ|मऊ
Meerut|மீரட்|मेरठ्
Mirzapur|மிர்சாபூர்|मिर्जापुर्
Moradabad|மொராதாபாத்|मुरादाबाद्
Muzaffarnagar|முசஃபர்நகர்|मुजफ्फर्नगर्
Pilibhit|பிலிபீத்|पीलीभीत्
Pratapgarh|பிரதாப்கர்|प्रतापगढ्
Prayagraj|பிரயாக்ராஜ்|प्रयागराजः
Raebareli|ராய்பரேலி|राय्बरेली
Rampur|ராம்பூர்|रामपुरम्
Saharanpur|சஹாரன்பூர்|सहारन्पुर्
Sambhal|சம்பல்|सम्भल्
Sant Kabir Nagar|சந்த் கபீர் நகர்|सन्त् कबीरनगरम्
Sant Ravidas Nagar|சந்த் ரவிதாஸ் நகர்|सन्त् रविदासनगरम्
Shahjahanpur|ஷாஜஹான்பூர்|शाह्जहान्पुर्
Shamli|ஷாம்லி|शाम्ली
Sharavasti|சிராவஸ்தி|श्रावस्ती
Siddharthnagar|சித்தார்த்நகர்|सिद्धार्थनगरम्
Sitapur|சீதாப்பூர்|सीतापुरम्
Sonbhadra|சோன்பத்ரா|सोनभद्रः
Sultanpur|சுல்தான்பூர்|सुल्तान्पुर्
Unnao|உன்னாவ்|उन्नाव्
Varanasi|வாரணாசி|वाराणसी
Almora|அல்மோரா|अल्मोडा
Bageshwar|பாகேஷ்வர்|बागेश्वरः
Chamoli|சமோலி|चमोली
Champawat|சம்பாவத்|चम्पावत्
Dehradun|டேராடூன்|देहरादून्
Haridwar|ஹரித்வார்|हरिद्वारम्
Nainital|நைனிதால்|नैनीताल्
Pauri Garhwal|பௌரி கர்வால்|पौडी गढ्वाल्
Pithoragarh district|பித்தோராகர் மாவட்டம்|पिथौरागढ् जनपदः
Pithoragarh|பித்தோராகர்|पिथौरागढ्
Rudraprayag|ருத்ரபிரயாக்|रुद्रप्रयागः
Tehri Garhwal|தெஹ்ரி கர்வால்|टिह्री गढ्वाल्
Udham Singh Nagar|உதம் சிங் நகர்|उधम् सिंहनगरम्
Uttarkashi|உத்தரகாசி|उत्तरकाशी
Kanpur|கான்பூர்|कान्पुर्
Kashi|காசி|काशी
Hardwar|ஹரித்வார்|हरिद्वारम्
Rishikesh|ரிஷிகேஷ்|ऋषिकेशः
Kedarnath|கேதார்நாத்|केदारनाथः
Badrinath|பத்ரிநாத்|बदरीनाथः
Gangotri|கங்கோத்ரி|गङ्गोत्री
Yamunotri|யமுனோத்ரி|यमुनोत्री
Devprayag|தேவபிரயாக்|देवप्रयागः
Nandaprayag|நந்தபிரயாக்|नन्दप्रयागः
Vishnuprayag|விஷ்ணுபிரயாக்|विष्णुप्रयागः
Karnaprayag|கர்ணபிரயாக்|कर्णप्रयागः
Joshimath|ஜோஷிமட்|ज्योतिर्मठः
Jyotirmath|ஜோதிர்மடம்|ज्योतिर्मठः
Ranikhet|ராணிகேத்|रानीखेत्
Mussoorie|முசோரி|मसूरी
Haldwani|ஹல்த்வானி|हल्द्वानी
Roorkee|ரூர்க்கி|रुड्की
Udhamsingh Nagar|உதம் சிங் நகர்|उधम् सिंहनगरम्
Omkareshwar|ஓங்காரேஷ்வர்|ओङ्कारेश्वरः
Maheshwar|மகேஷ்வர்|महेश्वरः
Mahakaleshwar|மகாகாலேஷ்வர்|महाकालेश्वरः
Sanchi|சாஞ்சி|साञ्ची
Khajuraho|கஜுராஹோ|खजुराहो
Orchha|ஓர்ச்சா|ओर्छा
Amarkantak|அமர்கண்டக்|अमरकण्टकः
Pachmarhi|பச்மர்ஹி|पच्मढी
Chitrakot|சித்ரகோட்|चित्रकोट्
Jagdalpur|ஜக்தல்பூர்|जग्दल्पुर्
Bhilai|பிலாய்|भिलाई
Ambikapur|அம்பிகாபூர்|अम्बिकापुरम्
Dongargarh|டோங்கர்கர்|डोङ्गर्गढ्
Kanker|காங்கேர்|काङ्केर्
Janjgir|ஜாஞ்ஜ்கீர்|जाञ्ज्गीर्
Champa|சாம்பா|चाम्पा
Ganga|கங்கை|गङ्गा
Yamuna|யமுனை|यमुना
Sarayu|சரயு|सरयू
Narmada|நர்மதை|नर्मदा
Vrindavan|விருந்தாவனம்|वृन्दावनम्
Govardhan|கோவர்த்தன்|गोवर्धनः
Barsana|பர்சானா|बर्साना
Sarnath|சார்நாத்|सार्नाथ्
Sravasti|சிராவஸ்தி|श्रावस्ती
Kapilavastu|கபிலவஸ்து|कपिलवस्तु
Faizabad|ஃபைசாபாத்|फैजाबाद्
Fatehpur Sikri|ஃபதேபூர் சிக்ரி|फतेह्पुर् सीक्री
Noida|நொய்டா|नोएडा
Greater Noida|கிரேட்டர் நொய்டா|बृहन्नोएडा
Akbarpur|அக்பர்பூர்|अक्बर्पुर्
Ram Nagar|ராம் நகர்|रामनगरम्
Ramnagar|ராம்நகர்|रामनगरम्
Srinagar|ஸ்ரீநகர்|श्रीनगरम्
Baikunthpur|வைகுண்டபூர்|वैकुण्ठपुरम्
Ramgarh|ராம்கர்|रामगढ्
Shivgarh|சிவ்கர்|शिवगढ्
Shivnagar|சிவ்நகர்|शिवनगरम्
Shiv Nagar|சிவ நகர்|शिवनगरम्
Sadar|சதர்|सदर्
Kumaon|குமாவோன்|कुमाऊँ
Garhwal|கர்வால்|गढ्वाल्
राजेंद्र प्रसाद चौक कोहका (Rajendra Prasad Chowk Kohka)|ராஜேந்திர பிரசாத் சதுக்கம் கோஹ்கா|राजेन्द्रप्रसाद चतुष्पथः कोह्का
बंबंधा (Banbandha)|பன்பந்தா|बम्बन्धा
गँजेनार (Ganjenar)|கஞ்சேனார்|गञ्जेनार्
गुम्मा (Gumma)|கும்மா|गुम्मा
उदलातराई (Udlatarai)|உத்லாதராய்|उदलातराई
रानी अवन्ति बाई चौक कोहका Avanti bai chowk Kohka Bhilai|ராணி அவந்தி பாய் சதுக்கம் கோஹ்கா பிலாய்|राज्ञी अवन्ति बाई चतुष्पथः कोह्का भिलाई
मुड़पार (Mudpar)|முட்பார்|मुड्पार्
गनियारी (Ganiyari)|கனியாரி|गनियारी
राम स्नेही घाट (Ramsanehi Ghat)|ராம் ஸ்னேஹி காட்|रामस्नेही घाट्
बड़ा भरवांरा (Bada Bharwara)|படா பர்வாரா|बडा भर्वारा
विराम खंड (Viram Khand)|விராம் கண்ட்|विरामखण्डः
गोसाईगंज (Gosaiganj)|கோசாய்கஞ்ச்|गोसाईगञ्ज्
सतरिक (Satrikh)|சத்ரிக்|सत्रिख्
गोविन्दपुरी (Govindpuri)|கோவிந்தபுரி|गोविन्दपुरी
इटेलिया बाज़ा (Iteliya Baza)|இடேலியா பாஜா|इटेलिया बाजा
محلہ کلکتہ (Mohalla Kalkatta)|மொஹல்லா கல்கத்தா|मोहल्ला कल्कत्ता
चंद्नेर (Chandner)|சந்த்நேர்|चन्द्नेर्
भैना (Bhaina)|பைனா|भैना
आलमनगर (Alamnagar)|ஆலம்நகர்|आलम्नगर्
कण्डारा (Kandara)|கண்டாரா|कण्डारा
कालापानी|காலாபானி|कालापानी
खाण्यासिनी Khanyasni|காண்யாசினி|खाण्यासिनी
गूंजी|குஞ்சி|गूञ्जी
दुगालखोला|துகால்கோலா|दुगाल्खोला
admin_level|நிர்வாக நிலை|प्रशासनस्तरः
Administrative area: Varanasi district|நிர்வாகப் பகுதி: வாரணாசி மாவட்டம்|प्रशासनक्षेत्रम् - वाराणसी जनपदः
"""
# Colon is not in the names validator; normalize it explicitly in the reviewed label.
REVIEWED = {}
for line in REVIEWED_TEXT.strip().splitlines():
    raw, ta, sa = line.split("|")
    if phonetics.key(raw) in REVIEWED:
        raise ValueError("Duplicate central reviewed spelling: " + raw)
    REVIEWED[phonetics.key(raw)] = (ta.replace(":", " -"), sa)

# Sanskrit terminology only for source words which are explicitly present.
# Keep proper-name tokens (Kalan, Khurd, etc.) as phonetic designators.
TERMS = {
    "tehsil": ("வட்டம்", "उपजनपदः"), "tahsil": ("வட்டம்", "उपजनपदः"),
    "tahsīl": ("வட்டம்", "उपजनपदः"), "sub-district": ("வட்டம்", "उपजनपदः"),
    "district": ("மாவட்டம்", "जनपदः"), "administrative": ("நிர்வாக", "प्रशासन"),
    "area": ("பகுதி", "क्षेत्रम्"), "level": ("நிலை", "स्तरः"),
    "settlement": ("குடியிருப்பு", "आवासक्षेत्रम्"), "settelment": ("குடியிருப்பு", "आवासक्षेत्रम्"),
    "chowk": ("சதுக்கம்", "चतुष्पथः"), "chowki": ("சௌகி", "चौकी"),
    "ghat": ("காட்", "घाट्"), "kalan": ("கலான்", "कलान्"),
    "khurd": ("குர்த்", "खुर्द्"), "khas": ("காஸ்", "खास्"),
    "talla": ("தல்லா", "तल्ला"), "malla": ("மல்லா", "मल्ला"),
    "patti": ("பட்டி", "पट्टी"), "gaon": ("காவ்", "गाव्"),
    "tola": ("தோலா", "टोला"), "para": ("பாரா", "पारा"),
    "nagar": ("நகர்", "नगरम्"), "pur": ("பூர்", "पुरम्"),
    "pura": ("புரா", "पुरा"), "and": ("மற்றும்", "एवं"),
    "no": ("எண்", "संख्या"), "rly": ("ரயில்வே", "रेलमार्गः"),
    "mohalla": ("மொஹல்லா", "मोहल्ला"), "railway": ("ரயில்வே", "रेलमार्गः"),
    "bazar": ("பஜார்", "आपणः"), "bazaar": ("பஜார்", "आपणः"),
    "bāzār": ("பஜார்", "आपणः"), "block": ("வட்டாரம்", "खण्डः"),
    "colony": ("காலனி", "आवासक्षेत्रम्"), "camp": ("முகாம்", "शिबिरम्"),
    "nawab": ("நவாப்", "नवाब्"), "singh": ("சிங்", "सिंहः"),
}
# IAST spellings for recurring phonetic suffixes. These are not blanket
# Sanskrit nominal declensions, and preserve the modern locality identity.
SUFFIXES = {
    "garh": "gaḍh", "ghat": "ghāṭ", "khand": "khaṇḍ", "ganj": "gañj",
    "nagar": "nagar", "pur": "pur", "puri": "purī", "pura": "purā",
    "abad": "ābād", "gaon": "gāv", "gram": "grām", "khera": "kheḍā",
    "kheda": "kheḍā", "khedi": "kheḍī", "kalan": "kalān",
    "khurd": "khurd", "patti": "paṭṭī", "para": "pārā",
    "tola": "ṭolā", "wala": "vālā", "wali": "vālī", "wada": "vāḍā",
    "khal": "khāl", "khet": "khet", "sain": "saiṇ", "dih": "ḍīh",
    "devi": "devī", "nath": "nāth", "eshwar": "eśvar", "singh": "siṃh",
}
# Sanskrit compounds whose roots are recognizable, not guessed from arbitrary
# Roman syllables. These retain exact modern identities.
ROOTS = {
    "ram": "राम", "shiv": "शिव", "shiva": "शिव", "krishna": "कृष्ण",
    "vishnu": "विष्णु", "ganesh": "गणेश", "lakshmi": "लक्ष्मी",
    "narayan": "नारायण", "narayana": "नारायण", "gopal": "गोपाल",
    "govind": "गोविन्द", "hanuman": "हनुमत्", "sita": "सीता", "dev": "देव",
    "deva": "देव", "indra": "इन्द्र", "ganga": "गङ्गा", "yamuna": "यमुना",
    "bharat": "भरत", "shankar": "शङ्कर", "mahadev": "महादेव",
}
COMPOUNDS = {"pur": "पुरम्", "nagar": "नगरम्", "puri": "पुरी"}
EXTRA_CONS = {"ṃ": ("ं", "ம்")}
# Anusvara is an independent mark, not a consonant cluster.
VOWELS = phonetics.VOWELS
CONS = phonetics.CONS
TOKENS = phonetics.TOKENS
key = phonetics.key
validate = phonetics.validate


def reviewed(raw):
    k = key(raw)
    value = REVIEWED.get(k)
    if value:
        return value
    # Use reviewed place spelling in the exact administrative-label suffix.
    for suffix in (" tahsil", " tehsil", " tahsīl", " district"):
        if k.endswith(suffix) and k[:-len(suffix)] in REVIEWED:
            name = REVIEWED[k[:-len(suffix)]]
            role = TERMS[suffix.strip()]
            return name[0] + " " + role[0], name[1] + " " + role[1]
    return None


def roman_word(raw, lang):
    idx = 0 if lang == "ta" else 1
    k = key(raw)
    if (name := reviewed(k)) is not None:
        return name[idx]
    if k in TERMS:
        return TERMS[k][idx]
    if lang == "sa":
        # Apply a Sanskrit-informed lexical form where available.
        if (value := sanskrit.word_override(k)) is not None:
            return value
        for suffix, ending in COMPOUNDS.items():
            if k.endswith(suffix) and k[:-len(suffix)] in ROOTS:
                return ROOTS[k[:-len(suffix)]] + ending
    if raw.isascii() and raw.isalpha() and (len(raw) == 1 or raw.isupper() and len(raw) <= 5
            and (not set(raw) & set("AEIOU") or raw in {"FRH","RLY","ITI","NH","NTPC","PV","RF","GP"})):
        return ".".join(phonetics.INITIALS[idx][ord(c)-65] for c in raw.upper())
    # These legacy western spelling decisions are used for shared proper names
    # only after the region-specific choices above; no old policy is mutated.
    if k in phonetics.REVIEWED:
        result = phonetics.REVIEWED[k][idx]
        return sanskrit.apply(raw, result, "MP") if lang == "sa" else result
    if k in phonetics.TERMS:
        result = phonetics.TERMS[k][idx]
        return sanskrit.apply(raw, result, "MP") if lang == "sa" else result
    if lang == "ta":
        for suffix, ending in (("garh","கர்"),("ganj","கஞ்ச்"),("pur","பூர்")):
            if k.endswith(suffix) and len(k) > len(suffix) + 1:
                return roman_word(k[:-len(suffix)], lang) + ending
    w = k.translate(phonetics.DIACRITICS)
    w = w.replace("aa","ā").replace("ee","ī").replace("ii","ī").replace("oo","ū").replace("uu","ū")
    for suffix, replacement in sorted(SUFFIXES.items(), key=lambda item: -len(item[0])):
        if w.endswith(suffix):
            w = w[:-len(suffix)] + replacement
            break
    for prefix, replacement in (("shri","śrī"),("sri","śrī"),("krishna","kṛṣṇa"),("lakshmi","lakṣmī"),("vishnu","viṣṇu"),("shankar","śaṅkar"),("shyam","śyām")):
        if w.startswith(prefix):
            w = replacement + w[len(prefix):]
            break
    if w.endswith("a"):
        w = w[:-1] + "ā"
    w = re.sub(r"n(?=[kg])","ṅ",w)
    w = re.sub(r"n(?=[ṭḍ])","ṇ",w)
    w = re.sub(r"n(?=ch|j)","ñ",w)
    tokens = []
    while w:
        t = next((t for t in TOKENS if w.startswith(t)), None)
        if t is None:
            # Only one extra IAST sign is accepted, because it occurs in
            # the curated suffix for Singh.
            if w.startswith("ṃ"):
                t = "ṃ"
            else:
                raise ValueError(f"Unsupported Roman sequence {raw!r}: {w!r}")
        tokens.append(t)
        w = w[len(t):]
    out, pending = [], False
    virama = "்" if idx == 0 else "्"
    for unit in tokens:
        if unit in VOWELS:
            a,b,c,d = VOWELS[unit]
            out.append((d if pending else c) if idx == 0 else (b if pending else a))
            pending = False
        elif unit in EXTRA_CONS:
            # anusvara implies the preceding consonant's inherent vowel
            out.append(EXTRA_CONS[unit][idx == 0])
            pending = False
        else:
            if pending:
                out.append(virama)
            c = CONS[unit][1-idx]
            if idx == 0 and unit == "n" and out and not pending:
                c = "ன"
            out.append(c)
            pending = True
    if pending:
        out.append(virama)
    return "".join(out)


def render(raw, code, lang):
    if code not in {"MP","CG","UP","UK"} or lang not in {"ta","sa"}:
        raise ValueError("Unsupported Central India pack/language")
    idx = 0 if lang == "ta" else 1
    if (name := reviewed(raw)) is not None:
        value = name[idx]
        # Reviewed decisions deliberately preserve explicit virama and do not
        # pass through the Hindi-oriented legacy spelling map.
        if lang == "sa":
            value = sanskrit.orthography(value)
        if validate(value, lang) != value:
            raise ValueError(f"Invalid reviewed label: {raw!r} -> {value!r}")
        return value, "reviewed_transliteration", "reviewed_display_spelling"
    value = ud.normalize("NFC", raw.strip())
    if re.fullmatch(r"[0-9]+(?:/[0-9]+)*", value):
        return ("எண் " if lang == "ta" else "संख्या ") + value, "generated_transliteration", "numeric_label_preserved"
    # Only known markup/control separators are normalized. The full canonical
    # source label remains in the review and unchanged in the base database.
    value = value.translate(str.maketrans({"_":" ", "#":" ", ">":" ", "&":" and ", ":":" - ",
        "\u2060":"", "\u200c":"", "\u200d":"", "{":"(", "}":")"}))
    chunks, word = [], ""
    def flush():
        nonlocal word
        if word:
            if any(not (ud.name(ch,"").startswith("LATIN") or ud.category(ch).startswith("M")) for ch in word):
                raise ValueError(f"Unreviewed non-Roman source label: {raw!r}")
            chunks.append(roman_word(word, lang))
            word = ""
    for ch in value:
        if ch.isalpha() or ud.category(ch).startswith("M"):
            word += ch
        else:
            flush()
            if ch.isspace():
                chunks.append(" ")
            elif ch in phonetics.PUNCT:
                chunks.append(ch)
            else:
                raise ValueError(f"Unsupported character {ch!r}: {raw!r}")
    flush()
    result = ud.normalize("NFC", " ".join("".join(chunks).split()).strip(" ./-"))
    if lang == "sa":
        # Single reviewed / generated tokens already reflect Sanskrit grammar
        # and explicit virama; do not reapply a generic policy that can undo
        # regional compound choices or introduce vowels.
        result = sanskrit.orthography(result)
    if validate(result, lang) != result:
        raise ValueError(f"Invalid {lang} label: {raw!r} -> {result!r}")
    return result, "generated_transliteration", "romanized_source"

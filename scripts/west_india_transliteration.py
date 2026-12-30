"""Tamil and Sanskrit-script display names for western India and Andaman.

Native Gujarati/Marathi labels are phonetic evidence, not official Tamil or
Sanskrit names. Roman fallback is deliberately approximate. Existing canonical
names, including ambiguous numeric labels, are never edited.
"""
import tamil_name_policy as tamil_policy
import re
import unicodedata as ud

from sanskrit_transliteration import render_regional, roman_word as sanskrit_roman_word

# Exact reviewed display spellings for administrative names and familiar places.
# These are spelling decisions, not independently certified official names.
REVIEWED_TEXT = """
Andaman and Nicobar Islands|அந்தமான் மற்றும் நிக்கோபார் தீவுகள்|अण्डमान एवं निकोबार द्वीपसमूहः
Andaman|அந்தமான்|अण्डमान
Nicobar|நிக்கோபார்|निकोबार
North and Middle Andaman|வடக்கு மற்றும் மத்திய அந்தமான்|उत्तर एवं मध्य अण्डमान
South Andaman|தெற்கு அந்தமான்|दक्षिण अण्डमान
Sri Vijaya Puram|ஸ்ரீ விஜயபுரம்|श्री विजयपुरम्
Sri Vijaya Puram Tehsil|ஸ்ரீ விஜயபுரம் வட்டம்|श्री विजयपुरम् तहसील
Car Nicobar|கார் நிக்கோபார்|कार निकोबार
Great Nicobar|பெரிய நிக்கோபார்|बृहद् निकोबार
Little Andaman|சிறிய அந்தமான்|लघु अण्डमान
Diglipur|டிக்லிபூர்|डिगलीपुर
Ferrargunj|ஃபெரார்கஞ்ச்|फेरारगंज
Mayabunder|மாயாபந்தர்|मायाबन्दर
Nancowry|நான்கவுரி|नानकौरी
Rangat|ரங்கத்|रंगत
Campbell Bay|கேம்பெல் வளைகுடா|कैम्पबेल उपसागरः
Aberdeen Bazaar|அபர்டீன் பஜார்|एबरडीन बाज़ार
Chidiya Tapu|சிடியா தாப்பு|चिड़िया टापू
Maharashtra|மகாராஷ்டிரா|महाराष्ट्रम्
Ahilyanagar District|அகில்யாநகர் மாவட்டம்|अहिल्यानगर जनपदः
Ahilyanagar|அகில்யாநகர்|अहिल्यानगर
Akola|அகோலா|अकोला
Amravati|அமராவதி|अमरावती
Beed|பீட்|बीड
Bhandara|பண்டாரா|भंडारा
Buldhana|புல்தானா|बुलढाणा
Chandrapur|சந்திரபூர்|चंद्रपुर
Chhatrapati Sambhajinagar|சத்ரபதி சம்பாஜிநகர்|छत्रपति संभाजीनगर
Dharashiv|தாராசிவ்|धाराशिव
Dhule|துலே|धुले
Gadchiroli|கட்சிரோலி|गडचिरोली
Gondiya|கோண்டியா|गोंदिया
Hingoli|ஹிங்கோலி|हिंगोली
Jalgaon|ஜல்காவ்|जलगांव
Jalna|ஜால்னா|जालना
Kolhapur|கோலாப்பூர்|कोल्हापुर
Latur|லாத்தூர்|लातूर
Mumbai City District|மும்பை நகர மாவட்டம்|मुम्बई नगर जनपदः
Mumbai Suburban District|மும்பை புறநகர் மாவட்டம்|मुम्बई उपनगर जनपदः
Mumbai|மும்பை|मुम्बई
Nagpur|நாக்பூர்|नागपुर
Nanded|நாந்தேட்|नांदेड़
Nandurbar|நந்துர்பார்|नंदुरबार
Nashik|நாசிக்|नाशिक
Palghar|பால்கர்|पालघर
Parbhani|பர்பானி|परभणी
Pune|புனே|पुणे
Raigad|ராய்கட்|रायगड
Ratnagiri|ரத்னகிரி|रत्नागिरी
Sangli|சாங்லி|सांगली
Satara|சதாரா|सातारा
Sindhudurg|சிந்துதுர்க்|सिंधुदुर्ग
Solapur|சோலாப்பூர்|सोलापुर
Thane|தானே|ठाणे
Wardha|வர்தா|वर्धा
Washim|வாஷிம்|वाशिम
Yavatmal|யவத்மால்|यवतमाळ
Pandharpur|பண்டர்பூர்|पंढरपुर
Shirdi|ஷீரடி|शिरडी
Mahabaleshwar|மகாபலேஷ்வர்|महाबलेश्वर
Trimbakeshwar|திரிம்பகேஷ்வர்|त्र्यंबकेश्वर
Tuljapur|துல்ஜாபூர்|तुळजापुर
Akkalkot|அக்கல்கோட்|अक्कलकोट
Bhiwandi|பிவண்டி|भिवंडी
Kalyan|கல்யாண்|कल्याण
Panvel|பன்வேல்|पनवेल
Vasai|வசாய்|वसई
Gujarat|குஜராத்|गुजरात
Ahmedabad|அகமதாபாத்|अहमदाबाद
Amreli|அம்ரேலி|अमरेली
Anand|ஆனந்த்|आणंद
Aravalli|ஆரவல்லி|अरावली
Banaskantha|பனாஸ்காந்தா|बनासकांठा
Bharuch|பரூச்|भरूच
Bhavnagar|பாவ்நகர்|भावनगर
Botad|போடாட்|बोटाद
Chhota Udaipur|சோட்டா உதய்பூர்|छोटा उदयपुर
Dahod|தாஹோத்|दाहोद
Dang|டாங்|डांग
Devbhumi Dwaraka|தேவபூமி துவாரகா|देवभूमि द्वारका
Gandhinagar|காந்திநகர்|गांधीनगर
Gir Somnath|கிர் சோம்நாத்|गिर सोमनाथ
Jamnagar|ஜாம்நகர்|जामनगर
Junagadh|ஜூனாகட்|जूनागढ़
Kheda|கேடா|खेड़ा
Kutch|கட்ச்|कच्छ
Mahesana|மகேசாணா|महेसाणा
Mahisagar|மஹிசாகர்|महीसागर
Morbi|மோர்பி|मोरबी
Narmada|நர்மதா|नर्मदा
Navsari|நவ்சாரி|नवसारी
Panchmahal|பஞ்சமஹால்|पंचमहल
Patan|பாடன்|पाटण
Porbandar|போர்பந்தர்|पोरबंदर
Rajkot|ராஜ்கோட்|राजकोट
Sabarkantha|சபர்காந்தா|साबरकांठा
Surat|சூரத்|सूरत
Surendranagar|சுரேந்திரநகர்|सुरेन्द्रनगर
Tapi|தாபி|तापी
Vadodara|வடோதரா|वडोदरा
Valsad|வல்சாட்|वलसाड
Vav-Tharad|வாவ்–தராத்|वाव–थराद
Dwarka|துவாரகா|द्वारका
Dwaraka|துவாரகா|द्वारका
Bhuj|புஜ்|भुज
Somnath|சோம்நாத்|सोमनाथ
Gandhidham|காந்திதாம்|गांधीधाम
Goa|கோவா|गोवा
Kushavati|குஷாவதி|कुशावती
North Goa|வடக்கு கோவா|उत्तर गोवा
South Goa|தெற்கு கோவா|दक्षिण गोवा
Bardez|பார்தேஸ்|बार्देश
Bicholim|பிச்சோலிம்|बिचोली
Canacona|கானகோனா|काणकोण
Dharbandora|தர்பாந்தோரா|धारबांदोरा
Mormugao|மோர்முகாவ்|मोर्मुगांव
Pernem|பெர்னெம்|पेर्नेम
Ponda|போண்டா|पोंडा
Quepem|கேபெம்|केपे
Salcete|சால்செட்|साल्सेट
Sanguem|சாங்குவெம்|सांगे
Satari|சத்தாரி|सत्तरी
Tiswadi|திஸ்வாடி|तिसवाडी
Panaji|பனாஜி|पणजी
Panjim|பனாஜிம்|पंजिम
Margao|மர்காவ்|मार्गांव
Mapusa|மாபுசா|मापुसा
Vasco da Gama|வாஸ்கோ ட காமா|वास्को द गामा
Dadra and Nagar Haveli and Daman and Diu|தாத்ரா மற்றும் நகர் ஹவேலி மற்றும் டாமன் மற்றும் டையூ|दादरा एवं नगर हवेली तथा दमन एवं दीव
Dadra and Nagar Haveli|தாத்ரா மற்றும் நகர் ஹவேலி|दादरा एवं नगर हवेली
Dadra|தாத்ரா|दादरा
Nagar Haveli|நகர் ஹவேலி|नगर हवेली
Daman|டாமன்|दमन
Diu|டையூ|दीव
Silvassa|சில்வாசா|सिलवासा
Simbor|சிம்போர்|सिम्बोर
Calicut|காலிகட்|कालिकट
Malappuram|மலப்புரம்|मलप्पुरम्
Manjeri|மஞ்சேரி|मञ्जेरी
Bamboo Flat|பாம்பூ பிளாட்|बैम्बू फ्लैट
Billground|பில்கிரவுண்ட்|बिलग्राउंड
Austinabad|ஆஸ்டினாபாத்|ऑस्टिनाबाद
Beadonabad|பீடனாபாத்|बीडनाबाद
Bindraban|பிந்திராபன்|बिन्द्राबन
Bumlitan|பும்லிடான்|बुम्लिटान
Chouldari|சவுல்தாரி|चौलदारी
Dak Tayal|டாக் தயால்|डाक तयाल
Gandhighat Jetty|காந்திகாட் படகுத்துறை|गांधीघाट नौकास्थानम्
Garacharma|கராசர்மா|गराचरमा
Haddo|ஹாடோ|हैडो
Hanspuri|ஹான்ஸ்புரி|हांसपुरी
Homfrayganj|ஹோம்ஃபிரேகஞ்ச்|होमफ्रेगंज
Jirkatang Camp No. 7|ஜிர்கதாங் முகாம் எண் 7|जिरकतांग शिबिरं संख्या 7
Joginder Nagar|ஜோகிந்தர் நகர்|जोगिन्दर नगर
Kakana|காகானா|काकाना
Kamorta|கமோர்டா|कमोर्टा
Laltickry|லால்டிக்ரி|लालटिक्री
Laxmi Nagar|லட்சுமி நகர்|लक्ष्मी नगर
Mannar Ghat|மன்னார் காட்|मन्नार घाट
Marine colony|மரைன் காலனி|मरीन कॉलोनी
Mathura|மதுரா|मथुरा
Pereira Enclave|பெரேரா என்க்ளேவ்|पेरेरा एन्क्लेव
Phooltala|பூல்தாலா|फूलताला
Protheroepur|புரோதெரோபூர்|प्रोथेरोपुर
Shoal Bay 19|ஷோல் வளைகுடா 19|शोल उपसागरः 19
Sippy Ghat|சிப்பி காட்|सिप्पी घाट
Stewartganj|ஸ்டீவர்ட்கஞ்ச்|स्टीवर्टगंज
Taylorabad|டெய்லராபாத்|टेलराबाद
Taylerabad|டெய்லராபாத்|टेलराबाद
Tee Top|டீ டாப்|टी टॉप
Trinkat|டிரிங்கட்|ट्रिंकट
Tugapur|துகாபூர்|तुगापुर
Wandoor|வண்டூர்|वंडूर
Wimberleyganj|விம்பர்லிகஞ்ச்|विम्बर्लीगंज
Khanvel|கான்வேல்|खानवेल
Khanvel Char Rasta|கான்வேல் சார் ராஸ்தா|खानवेल चार रास्ता
Chakratirth Beach|சக்ரதீர்த்த கடற்கரை|चक्रतीर्थ समुद्रतटः
Goghla Beach|கோக்லா கடற்கரை|घोघला समुद्रतटः
Jallandhar Beach|ஜலந்தர் கடற்கரை|जलन्धर समुद्रतटः
Sunset Point|சூரிய அஸ்தமன முனை|सूर्यास्त दर्शनस्थलम्
Vanakbara|வணக்பாரா|वणाकबारा
Vasona|வசோனா|वसोना
Nagoa|நாகோவா|नागोआ
Dholar|தோலர்|धोलर
Khadoli|கடோலி|खडोली
Naroli|நரோலி|नरोली
Pimpri|பிம்ப்ரி|पिंपरी
Chincholi|சின்சோலி|चिंचोली
Pimpalgaon|பிம்பல்காவ்|पिंपलगांव
Borgaon|போர்காவ்|बोरगांव
Wadgaon|வட்காவ்|वडगांव
Dongargaon|டோங்கர்காவ்|डोंगरगांव
Sawargaon|சாவர்காவ்|सावरगांव
Malegaon|மாலேகாவ்|मालेगांव
Dhanora|தனோரா|धानोरा
Chikhali|சிக்லி|चिखली
Chikhli|சிக்லி|चिखली
Baramati|பாராமதி|बारामती
Manjri|மாஞ்ஜ்ரி|मांजरी
Ganeshpur|கணேஷ்பூர்|गणेशपुर
Bramhan|பிராம்மண்|ब्राह्मण
Tanda|தாண்டா|तांडा
Sangameshwar|சங்கமேஷ்வர்|संगमेश्वर
Vijay Nagar|விஜய் நகர்|विजय नगर
Fatorda|ஃபடோர்டா|फतोर्डा
Dabolim|தபோலிம்|दाबोलिम
Calangute|கலங்குட்|कलंगुट
Candolim|காண்டோலிம்|कांदोळी
Baga|பாகா|बागा
Anjuna|அஞ்சுனா|अंजुना
Colva|கோல்வா|कोलवा
Palolem|பலோலெம்|पालोलेम
Old Goa|பழைய கோவா|पुरातन गोवा
Bambolim|பாம்போலிம்|बांबोलिम
Cortalim|கோர்டாலிம்|कोर्टालिम
Betim|பெடிம்|बेतीं
Navelim|நாவெலிம்|नावेली
Ribandar|ரிபந்தர்|रिबन्दर
Shirur Anantpal (इ|ஷிரூர் அனந்த்பால்|शिरूर अनंतपाल
"""
REVIEWED = dict((a.casefold(), (b,c)) for a,b,c in
                (line.split("|") for line in REVIEWED_TEXT.strip().splitlines()))

TERMS = dict((a, (b,c)) for a,b,c in [
    ("and","மற்றும்","एवं"),("north","வடக்கு","उत्तर"),("south","தெற்கு","दक्षिण"),
    ("east","கிழக்கு","पूर्व"),("west","மேற்கு","पश्चिम"),("middle","மத்திய","मध्य"),
    ("central","மத்திய","मध्य"),("district","மாவட்டம்","जनपदः"),
    ("subdistrict","வட்டம்","उपजनपदः"),("taluka","வட்டம்","तालुका"),("tehsil","வட்டம்","तहसील"),
    ("city","நகரம்","नगर"),("urban","நகர்ப்புறம்","नगरीय"),("rural","ஊரகம்","ग्रामीण"),
    ("village","கிராமம்","ग्रामः"),("ward","வார்டு","प्रभागः"),("camp","முகாம்","शिबिरम्"),
    ("island","தீவு","द्वीपः"),("islands","தீவுகள்","द्वीपाः"),("beach","கடற்கரை","समुद्रतटः"),
    ("bay","வளைகுடா","उपसागरः"),("fort","கோட்டை","दुर्गः"),("jetty","படகுத்துறை","घाट"),
    ("bazaar","பஜார்","बाज़ार"),("railway","ரயில்வே","रेलवे"),("road","சாலை","मार्गः"),
    ("colony","காலனி","कॉलोनी"),("park","பூங்கா","उद्यानम्"),("area","பகுதி","क्षेत्रम्"),
    ("administrative","நிர்வாக","प्रशासनिक"),("nagar","நகர்","नगर"),("gaon","காவ்","गांव"),
    ("wadi","வாடி","वाडी"),("wada","வாடா","वाडा"),("pada","பாடா","पाडा"),
    ("pur","பூர்","पुर"),("pura","புரா","पुरा"),("sri","ஸ்ரீ","श्री"),("shri","ஸ்ரீ","श्री"),
    ("krishna","கிருஷ்ணா","कृष्ण"),("ganesh","கணேஷ்","गणेश"),("shiv","சிவ்","शिव"),
    ("ram","ராம்","राम"),("raja","ராஜா","राजा"),("ganj","கஞ்ச்","गंज"),
    ("no","எண்","संख्या"),("society","சொசைட்டி","सोसायटी"),
    ("housing","குடியிருப்பு","आवास"),("estate","வளாகம்","परिसर"),("industrial","தொழிற்பேட்டை","औद्योगिक"),
    ("township","குடியிருப்பு நகரம்","आवासीय नगर"),("sector","பிரிவு","सेक्टर"),
    ("layout","லேஅவுட்","लेआउट"),("point","முனை","स्थलम्"),("gate","வாயில்","द्वारम्"),
    ("green","கிரீன்","ग्रीन"),("valley","பள்ளத்தாக்கு","उपत्यका"),
    ("budruk","புத்ருக்","बुद्रुक"),("khurd","குர்த்","खुर्द"),("bk","பி.கே","बी.के"),
    ("kh","கே.எச்","के.एच"),("wasti","வஸ்தி","वस्ती"),
    ("vaddo","வட்டோ","वड्डो"),("waddo","வட்டோ","वड्डो"),("vaddem","வட்டெம்","वड्डेम"),
    ("mota","மோட்டா","मोटा"),("moti","மோட்டி","मोटी"),("nana","நானா","नाना"),
    ("nani","நானி","नानी"),("vandh","வாந்த்","वांढ"),("shanti","சாந்தி","शान्ति"),
    ("om","ஓம்","ओम्"),("devi","தேவி","देवी"),("laxmi","லட்சுமி","लक्ष्मी"),("laxman","லட்சுமணன்","लक्ष्मण"),("great","பெரிய","बृहत्"),("little","சிறிய","लघु"),
])
INITIALS = (
    "ஏ பி சி டி ஈ எஃப் ஜி எச் ஐ ஜே கே எல் எம் என் ஓ பி கியூ ஆர் எஸ் டி யூ வி டபிள்யூ எக்ஸ் ஒய் இசட்".split(),
    "ए बी सी डी ई एफ् जी एच् आइ जे के एल् एम् एन् ओ पी क्यू आर् एस् टी यू वी डब्ल्यू एक्स् वाई ज़ेड्".split(),
)
VOWELS = {
    "a":("अ","","அ",""),"ā":("आ","ा","ஆ","ா"),"i":("इ","ि","இ","ி"),"ī":("ई","ी","ஈ","ீ"),
    "u":("उ","ु","உ","ு"),"ū":("ऊ","ू","ஊ","ூ"),"e":("ए","े","ஏ","ே"),
    "ē":("ए","े","ஏ","ே"),"o":("ओ","ो","ஓ","ோ"),"ō":("ओ","ो","ஓ","ோ"),
    "ai":("ऐ","ै","ஐ","ை"),"au":("औ","ौ","ஔ","ௌ"),"ṛ":("ऋ","ृ","ரி","்ரி"),
}
CONS = {
    "k":("क","க"),"kh":("ख","க"),"g":("ग","க"),"gh":("घ","க"),"ṅ":("ङ","ங"),
    "c":("च","ச"),"ch":("च","ச"),"chh":("छ","ச"),"j":("ज","ஜ"),"jh":("झ","ஜ"),"ñ":("ञ","ஞ"),
    "ṭ":("ट","ட"),"ṭh":("ठ","ட"),"ḍ":("ड","ட"),"ḍh":("ढ","ட"),"ṇ":("ण","ண"),
    "t":("त","த"),"th":("थ","த"),"d":("द","த"),"dh":("ध","த"),"n":("न","ந"),
    "p":("प","ப"),"ph":("फ","ப"),"b":("ब","ப"),"bh":("भ","ப"),"m":("म","ம"),"y":("य","ய"),
    "r":("र","ர"),"l":("ल","ல"),"ḷ":("ळ","ள"),"v":("व","வ"),"w":("व","வ"),
    "ś":("श","ஷ"),"sh":("श","ஷ"),"ṣ":("ष","ஷ"),"s":("स","ஸ"),"h":("ह","ஹ"),
    "f":("फ़","ஃப"),"z":("ज़","ஜ"),"q":("क़","க"),"x":("क्स","க்ஸ"),
    "ksh":("क्ष","க்ஷ"),"jñ":("ज्ञ","ஜ்ஞ"),"ng":("ङ्ग","ங்க"),"nj":("ञ्ज","ஞ்ச"),
}
TOKENS = sorted(VOWELS.keys()|CONS.keys(),key=lambda x:(-len(x),x))
# Preserve common Marathi and Gujarati endings without applying Tamil-specific
# village suffixes (e.g. 'wadi' must not become 'vadi' + Tamil 'adi').
SUFFIXES = {
    "MH":{"gaon":"gāv","wadi":"vāḍī","wada":"vāḍā","pada":"pāḍā","tola":"ṭolā","pur":"pur","nagar":"nagar","khed":"kheḍ","kheda":"kheḍā","palli":"palli","tanda":"tāṇḍā","wasti":"vastī","devi":"devī","ganesh":"gaṇeś","ganeshpur":"gaṇeśpur"},
    "GJ":{"gadh":"gaḍh","vada":"vāḍā","wada":"vāḍā","pada":"pāḍā","pur":"pur","nagar":"nagar","kheda":"kheḍā","pura":"purā"},
    "GA":{"wada":"vāḍā","wado":"vāḍo","wadi":"vāḍī","vaddo":"vaḍḍo","waddo":"vaḍḍo","vaddem":"vaḍḍem"},
    "DH":{"wadi":"vāḍī","pada":"pāḍā"},
    "AN":{"abad":"ābād","ganj":"gañj"},
}
DIACRITICS = str.maketrans({"é":"e","è":"e","á":"ā","à":"ā","ó":"o","í":"i","ú":"u",
                            "ö":"o","ü":"u","ï":"i","ã":"ā","ç":"s"})
PUNCT = " .,-/()'’–—+!?0123456789"
SCRIPT_RANGES = {"ta":(0x0B80,0x0BFF),"sa":(0x0900,0x097F)}

def key(value):
    return " ".join(ud.normalize("NFC",value).casefold().split())

def validate(value, lang):
    if not isinstance(value,str) or value!=value.strip() or not value or len(value)>240 or not ud.is_normalized("NFC",value):
        return None
    lo,hi=SCRIPT_RANGES[lang]
    if not any(lo<=ord(c)<=hi and ud.category(c).startswith("L") for c in value):
        return None
    if any(not(c in PUNCT or lo<=ord(c)<=hi and ud.category(c)[0] in "LMN") for c in value):
        return None
    return value

def roman_word(raw,code,lang):
    if lang == "sa":
        return sanskrit_roman_word(raw, code)
    idx=0 if lang=="ta" else 1
    k=key(raw)
    if k in REVIEWED: return REVIEWED[k][idx]
    if k in TERMS: return TERMS[k][idx]
    if raw.isascii() and raw.isalpha() and (len(raw)==1 or raw.isupper() and len(raw)<=5 and
            (not set(raw)&set("AEIOU") or raw in {"IFFCO","MIDC","CIDCO","BMC","TAD","ITI","NH","RFP","RF","GP","SC","ST","MSEB","NTPC"})):
        return ".".join(INITIALS[idx][ord(c)-65] for c in raw.upper())
    w=k.translate(DIACRITICS)
    w=w.replace("aa","ā").replace("ee","ī").replace("ii","ī").replace("oo","ū").replace("uu","ū")
    for suffix,replacement in sorted(SUFFIXES[code].items(),key=lambda x:-len(x[0])):
        if w.endswith(suffix): w=w[:-len(suffix)]+replacement;break
    for prefix,replacement in (("shri","śrī"),("sri","śrī"),("krishna","kṛṣṇa"),("lakshmi","lakṣmī")):
        if w.startswith(prefix): w=replacement+w[len(prefix):];break
    if w.endswith("a"):w=w[:-1]+"ā"
    w=re.sub(r"n(?=[kg])","ṅ",w)
    w=re.sub(r"n(?=[ṭḍ])","ṇ",w)
    w=re.sub(r"n(?=ch|j)","ñ",w)
    w=re.sub(r"ng(?=[kg])","ṅ",w)
    units=[];i=0
    while i<len(w):
        t=next((t for t in TOKENS if w.startswith(t,i)),None)
        if t is None: raise ValueError(f"Unsupported Roman sequence {raw!r}: {w[i:]!r}")
        units.append(t);i+=len(t)
    out=[];pending=False
    for unit in units:
        if unit in VOWELS:
            a,b,c,d=VOWELS[unit]
            out.append((d if pending else c) if idx==0 else (b if pending else a));pending=False
        else:
            if pending:out.append("்" if idx==0 else "्")
            c=CONS[unit][1-idx]
            if idx==0 and unit=="n" and out and not pending:c="ன"
            out.append(c);pending=True
    if pending:out.append("்" if idx==0 else "्")
    return "".join(out)

# Gujarati and Devanagari blocks share the phonemic offsets used below.
DEV_C = {v[0]:v[1] for v in CONS.values() if len(v[0])==1}
DEV_C.update({"ळ":"ள","ड़":"ட","ढ़":"ட","ऴ":"ழ","ङ":"ங","ञ":"ஞ","ण":"ண","न":"ந"})
DEV_V = {v[0]:v[2] for v in VOWELS.values()}|{"ऑ":"ஒ","ऍ":"எ"}
DEV_SIGN = {v[1]:v[3] for v in VOWELS.values() if v[1]}|{"ॉ":"ா","ॅ":"ெ","्":"்"}
DEV_OTHER = {"ं":"ம்","ँ":"ம்","ः":"ஃ","़":""}
# Match nasal class to the following stop when the source uses anusvara.
NASAL = {c:n for group,n in [("कखगघ","ங்"),("चछजझ","ஞ்"),("टठडढ","ண்"),("तथदध","ந்"),("पफबभ","ம்")] for c in group}

def native_devanagari(raw):
    out=[]
    for c in ud.normalize("NFC",raw):
        if "\u0a80"<=c<="\u0aff":
            c=chr(ord(c)-0x180)
        if not ud.name(c,"").startswith("DEVANAGARI"):
            raise ValueError(f"Unsupported native letter {c!r}")
        out.append(c)
    return "".join(out)

def native_word(raw,lang):
    dev=native_devanagari(raw)
    if lang=="sa":return dev
    out=[];i=0
    while i<len(dev):
        c=dev[i]
        if c in DEV_C:
            out.append(DEV_C[c]);i+=1
            if i<len(dev) and dev[i]=="़":i+=1
            if i<len(dev) and dev[i] in DEV_SIGN:
                out.append(DEV_SIGN[dev[i]]);i+=1
            elif i==len(dev):out.append("்")
            continue
        elif c in DEV_V:out.append(DEV_V[c])
        elif c in DEV_OTHER:out.append(NASAL.get(dev[i+1:i+2],"ம்") if c in "ंँ" else DEV_OTHER[c])
        else:raise ValueError(f"Unsupported native vowel/sign {c!r} in {raw!r}")
        i+=1
    return "".join(out)

def script(c):
    n=ud.name(c,"")
    if n.startswith(("GUJARATI","DEVANAGARI")):return "native"
    if n.startswith("LATIN") or ud.category(c).startswith("M"):return "roman"
    return None

def render(raw, code, lang, *, field="name", row=None):
    if lang == "sa":
        return render_regional(raw, code, field=field, row=row)
    value=ud.normalize("NFC",raw.strip())
    idx=0 if lang=="ta" else 1
    if key(value) in REVIEWED:
        name=REVIEWED[key(value)][idx]
        return name,"reviewed_transliteration","reviewed_display_spelling"
    if re.fullmatch(r"[0-9]+(?:/[0-9]+)*",value):
        return ("எண் " if lang=="ta" else "संख्या ")+value,"generated_transliteration","numeric_label_preserved"
    # An intact native spelling with a Roman parenthetical is preferred.
    # Do not infer source identity from unrelated rows or strip meaningful
    # alternate native names; the original full label remains in the review.
    alias_digits, alias_terms = [], []
    if value.endswith(")"):
        # Find the entire final balanced parenthetical, including nested
        # Roman aliases. Preserve any preceding native alternative names.
        depth=0
        for i in range(len(value)-1,-1,-1):
            depth += (value[i]==")")-(value[i]=="(")
            if depth==0:
                before,alias=value[:i].rstrip(),value[i+1:-1]
                if (value[i]=="(" and any(script(c)=="native" for c in before)
                        and not any(script(c)=="roman" for c in before)
                        and any(script(c)=="roman" for c in alias)
                        and not any(script(c)=="native" for c in alias)
                        and alias.count("(")<=before.count("(")):
                    alias_digits, alias_terms = tamil_policy.alias_identifiers(alias)
                    value=before
                break
    value=value.replace("\u200c","").replace("\u200d","")
    value=value.translate(str.maketrans({"{":"(","}":")",":":" - ","&":" and ","#":" ","–":"–","_":" "}))
    chunks=[];word="";kind=None
    def flush():
        nonlocal word,kind
        if word:chunks.append(native_word(word,lang) if kind=="native" else roman_word(word,code,lang))
        word="";kind=None
    for c in value:
        nxt=script(c)
        if nxt:
            if kind!=nxt:flush();kind=nxt
            word+=c
        else:
            flush()
            if c.isspace():chunks.append(" ")
            elif c in PUNCT:chunks.append(c)
            else:raise ValueError(f"Unsupported punctuation {c!r}: {raw!r}")
    flush()
    result=ud.normalize("NFC"," ".join("".join(chunks).split()).strip(" ./-"))
    result=re.sub(r"\s+\)",")",result)
    # Preserve disambiguating source suffixes, including numbers in the alias.
    result = tamil_policy.translate_qualifiers(raw, result)
    for digit in alias_digits:
        if digit not in re.findall(r"\d+", result):
            result += " (" + digit + ")"
    for term in alias_terms:
        tamil = tamil_policy.TERMS[term]
        if tamil not in result:
            result += " (" + tamil + ")"
    if not validate(result,lang):raise ValueError(f"Invalid {lang} result {result!r} for {raw!r}")
    native=any(script(c)=="native" for c in value)
    reason="source_native_script" if native else "romanized_source"
    return result,"generated_transliteration",reason

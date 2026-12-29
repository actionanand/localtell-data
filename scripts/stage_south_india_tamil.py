#!/usr/bin/env python3
"""Stage complete Tamil display-name sidecars for five additional South Indian packs.
No geographic mutations or publication. Add them to the previously verified TN/PY candidate.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import unicodedata

import stage_tamil_pilot as pilot
import stage_tamil_nadu_habitations as tn
from tamil_transliteration import TamilTransliterator, key, roman, phonetic, WORDS, INITIAL, join_compound
from validate_runtime_catalog import validate_localized_names_manifest

PACKS = ("KL", "KA", "AP", "TS", "LD")
ALL = ("TN", "PY", *PACKS)
EVIDENCE = Path(__file__).resolve().parents[1] / "documentation/reviews/IN-ta-south-evidence.json.gz"
EVIDENCE_SHA = "e2d0b74500a62e9e8de5feaa93506a1ffd0c09be98cc92c712f33c65f1e3996e"
# Reviewed display spellings, not assertions of officially verified settlement identities.
DISTRICTS = {
    "KL": {
        "Kerala":"கேரளா", "Alappuzha":"ஆலப்புழா", "Ernakulam":"எர்ணாகுளம்",
        "Idukki":"இடுக்கி", "Kannur":"கண்ணூர்", "Kasaragod":"காசர்கோடு",
        "Kollam":"கொல்லம்", "Kottayam":"கோட்டயம்", "Kozhikode":"கோழிக்கோடு",
        "Malappuram":"மலப்புரம்", "Palakkad":"பாலக்காடு", "Pathanamthitta":"பத்தனம்திட்டா",
        "Thiruvananthapuram":"திருவனந்தபுரம்", "Thrissur":"திருச்சூர்", "Wayanad":"வயநாடு",
    },
    "KA": {
        "Karnataka":"கர்நாடகா", "Bagalkote":"பாகல்கோட்டை", "Ballari":"பெல்லாரி",
        "Belagavi":"பெலகாவி", "Bengaluru North":"பெங்களூரு வடக்கு", "Bengaluru South":"பெங்களூரு தெற்கு",
        "Bengaluru Urban":"பெங்களூரு நகர்ப்புறம்", "Bidar":"பீதர்", "Chamarajanagar":"சாமராஜநகர்",
        "Chikkaballapura":"சிக்கபள்ளாபுரா", "Chikkamagaluru":"சிக்கமகளூரு", "Chitradurga":"சித்ரதுர்கா",
        "Dakshina Kannada":"தட்சிண கன்னடா", "Davanagere":"தாவணகெரே", "Dharwad":"தார்வாட்",
        "Gadag":"கதக்", "Hassan":"ஹாசன்", "Haveri":"ஹாவேரி", "Kalaburagi":"கலபுரகி",
        "Kodagu":"குடகு", "Kolar":"கோலார்", "Koppal":"கொப்பல்", "Mandya":"மாண்டியா",
        "Mysuru District":"மைசூரு மாவட்டம்", "Raichur":"ராய்ச்சூர்", "Shimoga":"ஷிமோகா",
        "Tumakuru":"துமகூரு", "Udupi":"உடுப்பி", "Uttara Kannada":"உத்தர கன்னடா",
        "Vijayanagara":"விஜயநகரா", "Vijayapura":"விஜயபுரா", "Yadgir":"யாதகிரி",
    },
    "AP": {
        "Andhra Pradesh":"ஆந்திரப் பிரதேசம்", "Alluri Sitharama Raju":"அல்லூரி சீதாராம ராஜு",
        "Anakapalli":"அனகாப்பள்ளி", "Anantapuram":"அனந்தபுரம்", "Annamayya":"அன்னமய்யா",
        "Bapatla":"பாபட்லா", "Chittoor":"சித்தூர்", "East Godavari":"கிழக்கு கோதாவரி",
        "Eluru":"ஏலூரு", "Guntur":"குண்டூர்", "Kakinada":"காக்கிநாடா", "Konaseema":"கோனசீமா",
        "Krishna":"கிருஷ்ணா", "Kurnool":"கர்னூல்", "Markapuram":"மார்க்காபுரம்",
        "NTR":"என்.டி.ஆர்.", "Nandyal":"நந்தியால்", "Palnadu":"பல்நாடு",
        "Parvathipuram Manyam":"பார்வதிபுரம் மான்யம்", "Polavaram":"போலவரம்", "Prakasam":"பிரகாசம்",
        "Sri Potti Sriramulu Nellore":"ஸ்ரீ பொட்டி ஸ்ரீராமுலு நெல்லூர்", "Sri Sathya Sai":"ஸ்ரீ சத்ய சாய்",
        "Srikakulam":"ஸ்ரீகாகுளம்", "Tirupati":"திருப்பதி", "Visakhapatnam":"விசாகப்பட்டினம்",
        "Vizianagaram":"விஜயநகரம்", "West Godavari":"மேற்கு கோதாவரி", "YSR Kadapa":"ஒய்.எஸ்.ஆர். கடப்பா",
    },
    "TS": {
        "Telangana":"தெலங்கானா", "Adilabad":"ஆதிலாபாத்", "Bhadradri Kothagudem":"பத்ராத்ரி கொத்தகூடெம்",
        "Hanumakonda":"ஹனுமகொண்டா", "Hyderabad":"ஹைதராபாத்", "Jagtial":"ஜக்தியால்", "Jangaon":"ஜங்காவ்",
        "Jayashankar Bhupalapally":"ஜெயசங்கர் பூபாலப்பள்ளி", "Jogulamba Gadwal":"ஜோகுலாம்பா கட்வால்",
        "Kamareddy":"காமாரெட்டி", "Karimnagar":"கரீம்நகர்", "Khammam":"கம்மம்",
        "Kumuram Bheem Asifabad":"குமுரம் பீம் ஆசிபாபாத்", "Mahabubabad":"மகபூபாபாத்",
        "Mahabubnagar":"மகபூப்நகர்", "Mancherial":"மஞ்சேரியல்", "Medak":"மேடக்",
        "Medchal–Malkajgiri":"மேட்சல்–மல்காஜ்கிரி", "Mulugu":"முலுகு", "Nagarkurnool":"நாகர்கர்னூல்",
        "Nalgonda":"நல்கொண்டா", "Narayanpet":"நாராயண்பேட்", "Nirmal":"நிர்மல்", "Nizamabad":"நிஜாமாபாத்",
        "Peddapalli":"பெத்தப்பள்ளி", "Rajanna Sircilla":"ராஜண்ணா சிர்சில்லா", "Ranga Reddy":"ரங்கா ரெட்டி",
        "Sangareddy":"சங்காரெட்டி", "Siddipet":"சித்திப்பேட்", "Suryapet":"சூர்யாபேட்",
        "Vikarabad":"விகாராபாத்", "Wanaparthy":"வனபர்த்தி", "Warangal":"வாரங்கல்",
        "Yadadri Bhuvanagiri":"யாதாத்ரி புவனகிரி",
    },
    "LD": {"Lakshadweep":"லட்சத்தீவுகள்"},
}
COMMON = {
    "KL": {
        "Kochi":"கொச்சி", "Cochin":"கொச்சி", "Trivandrum":"திருவனந்தபுரம்", "Calicut":"கோழிக்கோடு",
        "Alleppey":"ஆலப்புழா", "Trichur":"திருச்சூர்", "Munnar":"மூணாறு", "Varkala":"வர்க்கலா",
        "Kovalam":"கோவளம்", "Guruvayur":"குருவாயூர்", "Guruvayoor":"குருவாயூர்",
        "Kanhangad":"காஞ்ஞங்காடு", "Neyyattinkara":"நெய்யாற்றின்கரை", "Ponnani":"பொன்னானி",
        "Mattancherry":"மட்டாஞ்சேரி", "Thalassery":"தலச்சேரி", "Thalassery Taluk":"தலச்சேரி வட்டம்",
        "Kasargod":"காசர்கோடு", "Mananthavady":"மானந்தவாடி", "Sulthan Bathery":"சுல்தான் பத்தேரி",
        "Ottapalam":"ஒட்டப்பாலம்", "Kothamangalam":"கோதமங்கலம்", "Changanassery":"சங்கனாச்சேரி",
        "Aluva":"ஆலுவா", "Chalakudy":"சாலக்குடி", "Kodungallur":"கொடுங்கல்லூர்",
    },
    "KA": {
        "Bengaluru":"பெங்களூரு", "Bangalore":"பெங்களூர்", "Mysuru":"மைசூரு", "Mysore":"மைசூர்",
        "Mangaluru":"மங்களூரு", "Mangalore":"மங்களூர்", "Hubballi":"ஹூப்பள்ளி", "Hubli":"ஹூப்ளி",
        "Shivamogga":"ஷிவமொக்கா", "Belgaum":"பெல்காம்", "Gulbarga":"குல்பர்கா",
        "Bijapur":"பிஜாப்பூர்", "Chikmagalur":"சிக்மகளூர்", "Whitefield":"வைட்ஃபீல்ட்",
        "Marathahalli":"மாரத்தஹள்ளி", "Yelahanka":"யெலஹங்கா", "Kengeri":"கெங்கேரி",
        "Hoskote":"ஹொஸ்கோட்டே", "Doddanekkundi":"தொட்டநெக்குந்தி", "Bidare Agrahara":"பிதரே அக்ரஹாரம்",
        "Electronic City":"எலக்ட்ரானிக் சிட்டி", "Krishnarajapura":"கிருஷ்ணராஜபுரா",
        "Anekal":"ஆனேக்கல்", "Devanahalli":"தேவனஹள்ளி", "Harapanahalli":"ஹரப்பனஹள்ளி",
        "Nanjangud":"நஞ்சன்கூடு", "Srirangapatna":"ஸ்ரீரங்கப்பட்டணா",
        "Sujಞnahalli":"சுஜ்ஞனஹள்ளி", "Ramanagara":"ராமநகரா",
    },
    "AP": {
        "Vijayawada":"விஜயவாடா", "Tirumala":"திருமலை", "Nellore":"நெல்லூர்", "Kadapa":"கடப்பா",
        "Bhimavaram":"பீமாவரம்", "Bheemavaram":"பீமாவரம்", "Rajahmundry":"ராஜமுந்திரி",
        "Rajamahendravaram":"ராஜமகேந்திரவரம்", "Amaravati":"அமராவதி", "Anantapur":"அனந்தபூர்",
        "Narasaraopet":"நரசராவ்பேட்", "Hindupur":"இந்துபூர்", "Madanapalle":"மதனப்பள்ளி",
        "Puttaparthi":"புட்டபர்த்தி", "Tadepalligudem":"தாடேபள்ளிகூடெம்", "Machilipatnam":"மசூலிப்பட்டினம்",
    },
    "TS": {
        "Secunderabad":"செகந்திராபாத்", "Vemulawada":"வேமுலவாடா", "Cherlapally":"செர்லப்பள்ளி",
        "Kothagudem":"கொத்தகூடெம்", "Madhapur":"மாதாப்பூர்", "Gachibowli":"கச்சிபௌலி",
        "Kukatpally":"கூகட்பள்ளி", "HITEC City":"ஹைடெக் சிட்டி", "Sircilla":"சிர்சில்லா",
        "Mahbubnagar":"மகபூப்நகர்", "Yadagirigutta":"யாதகிரிகுட்டா",
    },
    "LD": {
        "Kavaratti":"கவரத்தி", "Agatti":"அகத்தி", "Amini":"அமினி", "Andrott":"அந்த்ரோத்",
        "Kadmat":"கட்மத்", "Kalpeni":"கல்பேனி", "Kiltan":"கில்தான்", "Kiltān":"கில்தான்",
        "Minicoy":"மினிகாய்", "Bitra":"பித்ரா", "Chetlat":"சேத்லத்", "Bangaram":"பங்காரம்",
    },
}
REGIONAL_SUFFIX = {
    "KL": {"kunnu":"குன்னு","kunnam":"குன்னம்","kkunnu":"க்குன்னு","puzha":"ப்புழா","ppuzha":"ப்புழா",
           "kode":"கோடு","kkode":"க்கோடு","kara":"கரை","kkara":"க்கரை","kadavu":"கடவு",
           "pally":"பள்ளி","palli":"பள்ளி","paramba":"பரம்பா","parambu":"பரம்பு","chery":"சேரி",
           "cheri":"சேரி","kkal":"க்கல்","kkad":"க்காடு","kad":"காடு","nagar":"நகர்",
           "kulam":"குளம்","kkulam":"க்குளம்","puram":"புரம்","mala":"மலா","vayal":"வயல்"},
    "KA": {"halli":"ஹள்ளி","ḷḷi":"ள்ளி","hatti":"ஹட்டி","kere":"கெரே","gere":"கெரே",
           "koppa":"கொப்பா","koppal":"கொப்பல்","palya":"பாள்யா","pura":"புரா","puram":"புரம்",
           "nagar":"நகர்","nagara":"நகரா","kote":"கோட்டே","katte":"கட்டே","doddi":"தொட்டி",
           "gadde":"கத்தே","halla":"ஹள்ளா","wadi":"வாடி","vadi":"வாடி","kaval":"காவல்",
           "gudi":"குடி","palli":"பள்ளி","gala":"களா","palu":"பாளு","geri":"கேரி"},
    "AP": {"palle":"பல்லே","palli":"பள்ளி","pally":"பள்ளி","palem":"பாலெம்","pālem":"பாலெம்",
           "peta":"பேட்டா","pet":"பேட்","gudem":"கூடெம்","gūdem":"கூடெம்","guda":"கூடா",
           "valasa":"வலசா","padu":"பாடு","pādu":"பாடு","konda":"கொண்டா","gunta":"குண்டா",
           "cheruvu":"செருவு","kota":"கோட்டா","wada":"வாடா","vada":"வாடா","pudi":"புடி",
           "puram":"புரம்","aram":"அரம்","patnam":"பட்டினம்","nagar":"நகர்","tanda":"தாண்டா",
           "reddy":"ரெட்டி","gari":"காரி"},
    "LD": {},
}
REGIONAL_SUFFIX["TS"] = dict(REGIONAL_SUFFIX["AP"])
DESCRIPTORS = {"mandal":"மண்டல்","taluk":"வட்டம்","taluka":"வட்டம்","district":"மாவட்டம்",
               "administrative":"நிர்வாக","village":"கிராமம்","rural":"ஊரகம்","urban":"நகர்ப்புறம்",
               "layout":"லேஅவுட்","north":"வடக்கு","south":"தெற்கு","east":"கிழக்கு","west":"மேற்கு",
               "central":"மத்திய","island":"தீவு","islands":"தீவுகள்","ward":"வார்டு","colony":"காலனி",
               "tanda":"தாண்டா","thanda":"தாண்டா","tandā":"தாண்டா","camp":"முகாம்"}

def normalized_label(raw):
    value = unicodedata.normalize("NFC", raw.strip())
    # Use the explicit Roman transcription of bilingual records instead of
    # rendering the same place twice. The canonical source text stays untouched.
    for pattern in (r"([\u0c00-\u0d7f ]+)\s*\(([A-Za-z][A-Za-z .'-]+)\)",
                    r"([A-Za-z][A-Za-z .'-]+)\s+(?:[-|]\s*)?([\u0c00-\u0d7f ]+)"):
        m = re.fullmatch(pattern, value)
        if m and any(unicodedata.name(ch, "").startswith(("KANNADA","MALAYALAM","TELUGU")) for ch in value):
            value = next(g for g in m.groups() if re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", g))
            break
    value = value.replace("\u200c","").replace("\u200d","")
    value = re.sub(r"[;@|\\]+", " / ", value)
    value = value.translate(str.maketrans({"_":" ",":":" - ","[":"(","]":")","{":"(","}":")",'"':"", "`":""}))
    value = " ".join(value.split())
    # Leading parenthesized aliases are kept, with a display separator.
    value = re.sub(r"^\(\s*([^)]*?)\s*\)\s*(.+)$", r"\1 / \2", value)
    return value.strip(" .-/")

class RegionalRenderer(TamilTransliterator):
    def __init__(self, code, pairs=()):
        super().__init__(pairs)
        self.code = code
        self.reviewed = {key(k):v for k,v in (DISTRICTS[code] | COMMON[code]).items()}
        self.suffix = REGIONAL_SUFFIX[code]
    def word(self, value, district, depth=0):
        if re.fullmatch(r"[\u0b80-\u0bff]+", value): return value
        k = key(value)
        if k in self.reviewed: return self.reviewed[k]
        if k in DESCRIPTORS: return DESCRIPTORS[k]
        if k in WORDS: return WORDS[k]
        if value.isascii() and value.isalpha() and (value.isupper() or len(value)==1):
            return ".".join(INITIAL[c] for c in value.upper()) + "."
        if (hint:=self.known(value,district)) and " " not in hint: return hint
        if (hint:=self.only(self.words.get(k,set()))): return hint
        k = roman(value)
        if k in self.suffix: return self.suffix[k]
        if depth<4:
            for end in sorted(self.suffix,key=lambda x:(-len(x),x)):
                if k.endswith(end) and len(k)-len(end)>=2:
                    stem=k[:-len(end)]
                    return join_compound(self.word(stem,district,depth+1),self.suffix[end])
        # Terminal e/o in non-Tamil Roman place names commonly need the
        # corresponding readable Tamil long-vowel ending; preserve other
        # explicitly marked vowels. Roman text cannot recover every phoneme.
        if len(k)>2 and k[-1] in "eo" and k[-2] not in "aāiīuūeēoō":
            k=k[:-1]+{"e":"ē","o":"ō"}[k[-1]]
        return phonetic(k)
    def render(self, value, district=None):
        k=key(value)
        if k in self.reviewed: return self.reviewed[k],"reviewed_regional_spelling"
        clean=normalized_label(value)
        if re.fullmatch(r"[0-9]+(?:/[0-9]+)*",clean):
            return "எண் "+clean,"numeric_label_preserved"
        if re.fullmatch(r"[A-Za-z]",clean):
            return INITIAL[clean.upper()]+".","single_letter_label_preserved"
        label,method=super().render(clean,district)
        # The base renderer's TN-specific whole-label dictionary is never
        # treated as verified evidence for a new regional settlement.
        return label,"regional_"+method

def southern_name(value):
    # A genuine short name (e.g. Wai -> வை) or a single letter is valid.
    if not isinstance(value,str) or any(unicodedata.category(c).startswith("C") for c in value): return None
    if pilot.tamil_name(value)==value: return value
    if re.fullmatch(r"[அ-ஔக-ஹ][ாிீுூெேைொோௌ்]?\.?",value):
        return value
    return None

def verified_sources(rows,rings,pack):
    names={}
    for item in pack["names"]:
        i=item["placeId"]
        pilot.require(type(i) is int and i in rows and i not in names,"Unknown/duplicate evidence ID")
        r=rows[i]
        pilot.require(item["base"]=={k:r[k] for k in ("name","place_type","admin_level","district","sub_district","state","state_code","latitude","longitude")},"Evidence identity mismatch")
        n=pilot.tamil_name(item["sourceTamil"])
        pilot.require(n==item["tamil"] and n and pilot.normalize(r["name"]) in [pilot.normalize(x) for x in item["sourceNames"]],"Name evidence differs")
        pilot.require(type(item["osmId"]) is int and item["osmId"]>0,"Invalid OSM ID")
        if item["method"]=="osm_node":
            pilot.require(item["osmType"]=="node" and i not in rings and item["sourcePlace"]==r["place_type"]
                          and item["sourceCoordinate"]==[round(r["latitude"],7),round(r["longitude"],7)],"Node identity mismatch")
        else:
            pilot.require(item["method"]=="osm_area" and item["osmType"] in ("way","relation") and i in rings
                          and item["sourceRole"]==[r["place_type"],r["admin_level"]]
                          and item["storedRingDigests"]==pilot.ring_set(rings[i]),"Area identity mismatch")
        names[i]=n
    return names

def complete(code,rows,rings,evidence):
    verified=verified_sources(rows,rings,evidence)
    # Hierarchical names are unique within the exact parent, not simply by
    # matching a village of the same spelling in a different district.
    parent=defaultdict(set)
    for i,n in verified.items():
        r=rows[i]
        if r["place_type"]=="administrative_boundary" and r["admin_level"]=="6" and r["name"]==r["sub_district"]:
            parent[r["district"],r["sub_district"]].add(n)
    renderer=RegionalRenderer(code, ((rows[i]["district"],rows[i]["name"],n) for i,n in verified.items()))
    cached={}; result=[]; methods={}
    for i,r in sorted(rows.items()):
        for f in sorted(pilot.FIELDS):
            v=r[f]
            if not isinstance(v,str) or not v.strip(): continue
            if f=="name" and i in verified:
                n,kind,method=verified[i],"verified_name","exact_osm_source"
            elif f=="sub_district" and len(parent[r["district"],v])==1:
                n,kind,method=next(iter(parent[r["district"],v])),"verified_name","exact_osm_parent"
            else:
                k=(v,r["district"])
                if k not in cached:
                    try:
                        n,method=renderer.render(v,r["district"])
                        pilot.require(southern_name(n)==n and not re.search(r"(?<![\u0b95-\u0bb9])[\u0bbe-\u0bcc\u0bcd]",n), f"Not Tamil-only: {n!r}")
                    except (ValueError,TypeError) as exc:
                        raise ValueError(f"{code}/{i}/{f} {v!r}: {exc}") from exc
                    kind="reviewed_transliteration" if method=="reviewed_regional_spelling" else "generated_transliteration"
                    cached[k]=(n,kind,method)
                n,kind,method=cached[k]
            result.append((i,f,n,kind));methods[i,f]=method
    required={(i,f) for i,r in rows.items() for f in pilot.FIELDS if isinstance(r[f],str) and r[f].strip()}
    pilot.require({(i,f) for i,f,_,_ in result}==required,"Field coverage mismatch")
    return result,methods

def read_evidence():
    pilot.require(pilot.sha256(EVIDENCE)==EVIDENCE_SHA,"Pinned source evidence differs")
    e=pilot.read_json(EVIDENCE)
    pilot.require(e["manifestSha256"]==pilot.MANIFEST_SHA and set(e["packs"])==set(PACKS),"Evidence base differs")
    return e

def create_pack(code,base_dir,base_entry,evidence,dest):
    with pilot.open_base(base_dir,base_entry) as conn:
        rows,rings=pilot.rows_and_rings(conn)
        expected,sources=complete(code,rows,rings,evidence)
        filename=f"{code}-ta-base-v{base_entry['version']}-names-v1.db.gz"
        entry=dict(packId=code,language="ta",version=1,basePackVersion=base_entry["version"],
                   basePackSha256=base_entry["sha256"],downloadUrl=f"https://github.com/actionanand/localtell-data/releases/download/{pilot.RELEASE}/{filename}")
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"names.db"
            with closing(sqlite3.connect(db)) as c:
                c.executescript(pilot.SCHEMA)
                c.executemany("INSERT INTO pack_meta VALUES (?,?)",sorted(pilot.meta_for(entry).items()))
                c.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",expected);c.commit()
            pilot.validate_sidecar(db,entry,expected,rows,name_validator=southern_name)
            archive=dest/filename;pilot.gzip_file(db,archive)
            entry.update(sha256=pilot.sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
            rt=Path(tmp)/"roundtrip.db"
            pilot.verify_archive(archive,entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],rt)
            pilot.validate_sidecar(rt,entry,expected,rows,name_validator=southern_name)
        review=dest/f"{code}-transliteration-review.tsv"
        pilot.write_transliteration_review(review,code,rows,expected,sources)
        report=dict(baseRecords=len(rows),baseGeometryRows=sum(map(len,rings.values())),sidecarRows=len(expected),
                    fieldCoverage=dict(Counter(f for _,f,_,_ in expected)),
                    sourceKindCounts=dict(Counter(k for _,_,_,k in expected)),
                    primaryNameKindCounts=dict(Counter(k for _,f,_,k in expected if f=="name")),
                    allPopulatedFieldsCoveredInTamil=True,transliterationReviewSha256=pilot.sha256(review),entry=entry)
        print(code,report["baseRecords"],report["sidecarRows"],report["primaryNameKindCounts"],flush=True)
        return entry,report

def validate_pilot(base,bases,prior):
    # Independently recheck the two inherited packs and the TN-only candidate
    # revision instead of silently rebinding to live v7. SQLite bytes may vary
    # between builds, so validate actual candidate identity, not one build hash.
    manifest=pilot.read_json(prior/"manifest.json")
    pilot.require({k:v for k,v in manifest.items() if k!="packs"}=={k:v for k,v in base.items() if k!="packs"},"Manifest root changed")
    merged={p["id"]:p for p in manifest["packs"]}
    pilot.require(set(merged)==set(bases) and len(manifest["packs"])==36,"Candidate base inventory differs")
    pilot.require({k:v for k,v in merged.items() if k!="TN"}=={k:v for k,v in bases.items() if k!="TN"},"Non-TN base changed")
    pilot.require(merged["TN"]["version"]==8 and bases["TN"]["version"]==7,"Expected TN v8 candidate")
    mutable={"version","sha256","compressedBytes","uncompressedBytes"}
    pilot.require({k:v for k,v in merged["TN"].items() if k not in mutable}==
                  {k:v for k,v in bases["TN"].items() if k not in mutable},"TN entry identity changed")
    names=pilot.read_json(prior/"IN.json")
    pilot.require(validate_localized_names_manifest(names,"IN",manifest)==2 and {p["packId"] for p in names["packs"]}=={"TN","PY"},"Invalid inherited pilot")
    report=pilot.read_json(prior/"review.json")
    pilot.require(report["baseManifestSha256"]==pilot.sha256(prior/"manifest.json") and report["candidateManifestSha256"]==pilot.sha256(prior/"IN.json"),"Inherited pilot QA differs")
    return manifest,names,report,merged

def verify_tn_base(base_dir,prior,bases,merged):
    # Verify every original row, all spatial indexes and the precise approved additions.
    with pilot.open_base(base_dir,bases["TN"]) as old, pilot.open_base(prior,merged["TN"]) as new:
        before,after=tn.snapshots(old),tn.snapshots(new)
        additions=[(i,name,"hamlet",None,taluk,"Kanniyakumari","Tamil Nadu","IN-TN",y,x)
                   for i,name,ta,taluk,y,x,nearest in tn.ADDITIONS]
        pilot.require(tn.schema(old)==tn.schema(new),"TN schema differs")
        pilot.require([tuple(r) for r in after["place"]]==[tuple(r) for r in before["place"]]+additions,"TN place inventory differs")
        pilot.require(all(before[t]==after[t] for t in before if t not in ("place","pack_meta")),"TN spatial data changed")
        pilot.require(dict(after["pack_meta"])==dict(before["pack_meta"]) | {"pack_version":"8"},"TN metadata differs")

def stage(base_dir,prior,output):
    base,bases=pilot.verified_manifest(base_dir)
    e=read_evidence()
    manifest,names,report,merged=validate_pilot(base,bases,prior)
    verify_tn_base(base_dir,prior,bases,merged)
    pilot.require(not output.exists(),"Choose a fresh output directory")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        dest=Path(tmp)/"candidate";dest.mkdir()
        # Verify inherited base/archive and exact field coverage (no regeneration).
        for entry in names["packs"]:
            code=entry["packId"]; source=prior if code=="TN" else base_dir
            with pilot.open_base(source,merged[code]) as c, tempfile.TemporaryDirectory() as t:
                rows,_=pilot.rows_and_rings(c)
                filename=Path(entry["downloadUrl"]).name; db=Path(t)/"names.db"
                pilot.verify_archive(prior/filename,entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],db)
                with closing(pilot.readonly(db)) as n:
                    expected=[tuple(r) for r in n.execute("SELECT place_id,field,name,source_kind FROM localized_place_name ORDER BY place_id,field")]
                pilot.validate_sidecar(db,entry,expected,rows)
                pilot.require({(i,f) for i,f,_,_ in expected}=={(i,f) for i,r in rows.items() for f in pilot.FIELDS if isinstance(r[f],str) and r[f].strip()},"Inherited field coverage differs")
            pilot.require(report["packs"][code]["entry"]==entry and report["packs"][code]["sidecarRows"]==len(expected),"Prior report mismatch")
            for file in (filename,f"{code}-transliteration-review.tsv"):
                shutil.copyfile(prior/file,dest/file)
            pilot.require(pilot.sha256(dest/f"{code}-transliteration-review.tsv")==report["packs"][code]["transliterationReviewSha256"],"Inherited TSV changed")
        for file in ("manifest.json","TN.db.gz"):
            shutil.copyfile(prior/file,dest/file)
        for code in PACKS:
            entry,qa=create_pack(code,base_dir,bases[code],e["packs"][code],dest)
            names["packs"].append(entry);report["packs"][code]=qa
        pilot.require(validate_localized_names_manifest(names,"IN",manifest)==7,"Combined manifest invalid")
        pilot.require({p["packId"] for p in names["packs"]}==set(ALL),"Wrong candidate packs")
        pilot.write_json(dest/"IN.json",names)
        report.update(southEvidenceSha256=EVIDENCE_SHA,candidateManifestSha256=pilot.sha256(dest/"IN.json"),
                      allSouthernPacksComplete=True,published=False,reviewOnly=True)
        pilot.write_json(dest/"review.json",report)
        dest.rename(output)
    print("PASS: seven Tamil sidecars staged; existing TN/PY assets carried unchanged; no publication.",flush=True)

def verify(base_dir,prior,candidate):
    base,bases=pilot.verified_manifest(base_dir)
    manifest,old_names,old_report,merged=validate_pilot(base,bases,prior)
    verify_tn_base(base_dir,prior,bases,merged)
    e=read_evidence()
    names=pilot.read_json(candidate/"IN.json")
    report=pilot.read_json(candidate/"review.json")
    pilot.require(pilot.sha256(candidate/"manifest.json")==pilot.sha256(prior/"manifest.json") and
                  pilot.sha256(candidate/"TN.db.gz")==merged["TN"]["sha256"],"Combined base differs")
    pilot.require(validate_localized_names_manifest(names,"IN",manifest)==7 and
                  {p["packId"] for p in names["packs"]}==set(ALL),"Combined names catalog differs")
    pilot.require(report["candidateManifestSha256"]==pilot.sha256(candidate/"IN.json") and
                  report["southEvidenceSha256"]==EVIDENCE_SHA and
                  report["baseManifestSha256"]==pilot.sha256(candidate/"manifest.json") and
                  report["published"] is False,"Combined QA differs")
    inherited={p["packId"]:p for p in old_names["packs"]}
    for entry in names["packs"]:
        code=entry["packId"]; fn=Path(entry["downloadUrl"]).name
        with pilot.open_base(prior if code=="TN" else base_dir,merged[code]) as c, tempfile.TemporaryDirectory() as t:
            rows,rings=pilot.rows_and_rings(c); db=Path(t)/"names.db"
            pilot.verify_archive(candidate/fn,entry["sha256"],entry["compressedBytes"],entry["uncompressedBytes"],db)
            if code in inherited:
                pilot.require(entry==inherited[code] and pilot.sha256(prior/fn)==entry["sha256"],"Inherited names changed")
                with closing(pilot.readonly(db)) as n:
                    expected=tn.inventory(n)
                validator=pilot.tamil_name
            else:
                pilot.require(entry["language"]=="ta" and entry["version"]==1 and fn==f"{code}-ta-base-v{merged[code]['version']}-names-v1.db.gz" and entry["downloadUrl"]==f"https://github.com/actionanand/localtell-data/releases/download/{pilot.RELEASE}/{fn}","Unexpected names identity")
                expected,_=complete(code,rows,rings,e["packs"][code]);validator=southern_name
            pilot.validate_sidecar(db,entry,expected,rows,name_validator=validator)
            pilot.require({(i,f) for i,f,_,_ in expected}=={(i,f) for i,r in rows.items() for f in pilot.FIELDS if isinstance(r[f],str) and r[f].strip()},"Incomplete Tamil fields")
            qa=report["packs"][code]
            pilot.require(qa["entry"]==entry and qa["baseRecords"]==len(rows) and qa["sidecarRows"]==len(expected) and
                          qa["sourceKindCounts"]==dict(Counter(k for _,_,_,k in expected)) and
                          qa["transliterationReviewSha256"]==pilot.sha256(candidate/f"{code}-transliteration-review.tsv"),"QA counts or review differ")
            print(f"PASS {code}: {len(rows)} records, {len(expected)} Tamil fields, exact archive and base identity",flush=True)
    print("PASS: all seven staged Tamil packs verified; no publication",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir",type=Path,required=True)
    p.add_argument("--prior-candidate-dir",type=Path,required=True)
    action=p.add_mutually_exclusive_group(required=True)
    action.add_argument("--output-dir",type=Path)
    action.add_argument("--verify-dir",type=Path)
    a=p.parse_args()
    if a.verify_dir: verify(a.base_dir,a.prior_candidate_dir,a.verify_dir)
    else: stage(a.base_dir,a.prior_candidate_dir,a.output_dir)
if __name__=="__main__": main()

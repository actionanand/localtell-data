from pathlib import Path
import sys
import tempfile
import sqlite3
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import sanskrit_name_policy as policy
import stage_sanskrit_names_revision as revision
from stage_tamil_pilot import SCHEMA, gzip_file, meta_for, sha256, write_json, read_json
from west_india_transliteration import render, validate


class SanskritPolicyTest(unittest.TestCase):
    def test_explicit_halant_and_sanskrit_names(self):
        for raw,old,expected in [
            ("Gujarat","गुजरात","गुजरात्"),
            ("Surat","सूरत","सूरत्"),("Rajkot","राजकोट","राजकोट्"),
            ("Ahmedabad","अहमदाबाद","अहमदाबाद्"),("Pune","पुणे","पुणे"),
            ("Maharashtra","महाराष्ट्रम्","महाराष्ट्रम्"),
            ("Nagpur","नागपुर","नागपुरम्"),("Gandhinagar","गांधीनगर","गान्धीनगरम्"),
            ("Tamil Nadu","तमिळ् नाडु","तमिळ् नाडु"),
            ("Karnataka","कर्णाटकम्","कर्णाटकम्"),
            ("Anand","आणंद","आणन्द्"),
            ("Gandhi Nagar","गन्धि नगर","गान्धीनगरम्"),
        ]:
            self.assertEqual(policy.apply(raw,old,"GJ"),expected)
            self.assertEqual(render(raw,"GJ","sa")[0],expected)

    def test_role_vocabulary_and_numbers(self):
        for raw,old,expected in [
            ("Jalgaon Taluka","जलगांव तालुका","जलगाव् उपजनपदः"),
            ("Karaikal Taluk","कारैक्काल् तालुक","कारैक्काल् उपजनपदः"),
            ("Central","मध्य","मध्यभागः"),("A Block","ए ब्लॉक्","ए खण्डः"),
            ("1st Block","1स्त् ब्लॉक्","1तम खण्डः"),
            ("Roadside","रोड्सैड्","रोड्सैड्"),
            ("Nagar","नगर","नगरम्"),("Mandal","मण्डलम्","मण्डलम्"),
            ("15882","संख्या 15882","संख्या 15882"),
            ("Shanti Colony","शान्ति कॉलोनी","शान्ति आवासक्षेत्रम्"),
        ]:
            self.assertEqual(policy.apply(raw,old,"TN"),expected)
            self.assertEqual(validate(expected,"sa"),expected)

    def test_native_terminal_and_sanskrit_phonemes(self):
        self.assertEqual(policy.apply("ચિત્રોડ","चित्रोड","GJ",native_terminal=True),"चित्रोड्")
        self.assertEqual(policy.apply("చెన్న","चेन्न","AP",native_terminal=True),"चेन्न")
        self.assertEqual(policy.apply("Tamil name","विऴुप्पुरम्","TN"),"विळुप्पुरम्")
        self.assertEqual(policy.apply("Fazal","फ़ज़ल्","MH"),"फजल्")

    def test_tamil_unchanged(self):
        self.assertEqual(render("Gujarat","GJ","ta")[0],"குஜராத்")
        self.assertEqual(render("Nagpur","MH","ta")[0],"நாக்பூர்")
        self.assertEqual(render("Sundar Taluka","GJ","ta")[0].split()[-1],"வட்டம்")

    def test_revision_preserves_verified_and_exact_field_identity(self):
        rows={1:{"name":"Karaikal","sub_district":"Karaikal Taluk",
                 "district":"Karaikal","state":"Puducherry"}}
        before=[(1,"district","कारैक्काल्","reviewed_transliteration"),
                (1,"name","कारैक्काल्","verified_name"),
                (1,"state","पुदुच्चेरी","reviewed_transliteration"),
                (1,"sub_district","कारैक्काल् तालुक","generated_transliteration")]
        corrected,changes=revision.revision("PY",rows,before)
        self.assertEqual(corrected[1],before[1])
        self.assertEqual(len(changes),1)
        self.assertEqual(corrected[-1][2],"कारैक्काल् उपजनपदः")
        with self.assertRaises(ValueError):
            revision.revision("PY",rows,before[:-1])
        with self.assertRaises(ValueError):
            revision.revision("PY",rows,before+[before[0]])

    def test_staged_revision_keeps_tamil_and_bumps_only_changed_names(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            base_dir=root/"base";base_dir.mkdir()
            old_dir=root/"old";old_dir.mkdir()
            bases=[];offers=[];packs={}
            for code in revision.PACKS:
                db=root/(code+".db")
                with sqlite3.connect(db) as conn:
                    conn.executescript("""
                        CREATE TABLE pack_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                        CREATE TABLE place(id INTEGER PRIMARY KEY,name TEXT,
                            sub_district TEXT,district TEXT,state TEXT,state_code TEXT);
                    """)
                    conn.executemany("INSERT INTO pack_meta VALUES (?,?)",
                        (("schema_version","3"),("pack_id",code),("pack_version","1")))
                    conn.execute("INSERT INTO place VALUES (1,?,?,?,?,?)",
                                 ("Test","Test Taluk","Test","Test","IN-"+code))
                archive=base_dir/(code+".db.gz");gzip_file(db,archive)
                base={"id":code,"version":1,"sha256":sha256(archive),
                      "compressedBytes":archive.stat().st_size,"uncompressedBytes":db.stat().st_size}
                bases.append(base);packs[code]=(1,1,4)
                for lang in ("ta","sa"):
                    e={"packId":code,"language":lang,"version":1,"basePackVersion":1,
                       "basePackSha256":base["sha256"],"downloadUrl":
                       f"https://github.com/actionanand/localtell-data/releases/download/localized-names-in-v1/{code}-{lang}-base-v1-names-v1.db.gz"}
                    q=root/(code+"-"+lang+".db")
                    name="டெஸ்ட்" if lang=="ta" else "टेस्ट्"
                    sub=("டெஸ்ட் வட்டம்" if lang=="ta" else
                         "टेस्ट् उपजनपदः" if code=="LD" else "टेस्ट् तालुक")
                    with sqlite3.connect(q) as conn:
                        conn.executescript(SCHEMA)
                        conn.executemany("INSERT INTO pack_meta VALUES (?,?)",meta_for(e).items())
                        conn.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)",
                            [(1,f,sub if f=="sub_district" else name,"generated_transliteration")
                             for f in ("name","sub_district","district","state")])
                    arc=old_dir/revision.filename(e);gzip_file(q,arc)
                    e.update(sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=q.stat().st_size)
                    offers.append(e)
            write_json(base_dir/"manifest.json",{"schemaVersion":3,"packs":bases})
            prior={"schemaVersion":1,"countryCode":"IN","packs":offers}
            write_json(base_dir/"IN.json",prior)
            with patch.multiple(revision,PACKS=packs,BASE_SHA=sha256(base_dir/"manifest.json"),
                                PRIOR_SHA=sha256(base_dir/"IN.json")):
                out=root/"candidate"
                revision.stage(base_dir,old_dir,out)
                report=revision.verify(base_dir,old_dir,out)
                self.assertEqual(report["changedFields"],6)
                new=read_json(out/"IN.json")["packs"]
                self.assertEqual([e for e in new if e["language"]=="ta"],
                                 [e for e in offers if e["language"]=="ta"])
                self.assertEqual(next(e["version"] for e in new if e["packId"]=="LD" and e["language"]=="sa"),1)
                self.assertEqual(len(list(out.glob("*.db.gz"))),6)
                damaged=old_dir/revision.filename(next(e for e in offers if e["language"]=="sa"))
                damaged.write_bytes(damaged.read_bytes()+b"damage")
                with self.assertRaises(ValueError):revision.verify(base_dir,old_dir,out)


if __name__=="__main__":unittest.main()

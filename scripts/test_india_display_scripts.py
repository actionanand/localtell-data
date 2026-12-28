import gzip
from pathlib import Path
import sqlite3
import tempfile
import unittest

from check_india_display_scripts import matching_archive, scan_pack, script_hits
from state_tools import sha256


class DisplayScripts(unittest.TestCase):
    def test_scripts(self):
        for value in ("中文","place 地名","\U00020000","\U0002EBF0","\U000323B0","ㄅ","〇","\uf900"):
            with self.subTest(value=value):
                self.assertTrue(script_hits(value))
        for value in ("Tawang","Beghar","བོད","தமிழ்","हिन्दी","বাংলা","اردو","ᱥᱟᱱᱛᱟᱲᱤ",None,3):
            with self.subTest(value=value):
                self.assertFalse(script_hits(value))

    def test_exact_archive_and_all_fields(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); db=root/"AR.db"
            with sqlite3.connect(db) as conn:
                conn.executescript("""
                  CREATE TABLE pack_meta(key TEXT,value TEXT);
                  INSERT INTO pack_meta VALUES
                    ('schema_version','3'),('pack_id','AR'),('pack_version','7');
                  CREATE TABLE place(id INTEGER,name TEXT,place_type TEXT,admin_level TEXT,
                    sub_district TEXT,district TEXT,state TEXT,state_code TEXT,latitude REAL,longitude REAL);
                  INSERT INTO place VALUES(1,'Beghar','village',NULL,'Kitpi','Tawang','Arunachal Pradesh','IN-AR',27,92);
                  INSERT INTO place VALUES(2,'Yabab','hamlet',NULL,'中文','Tawang','Arunachal Pradesh','IN-AR',27,91);
                """)
            bad=root/"wrong.gz"; bad.write_bytes(b"wrong")
            archive=root/"AR.db.gz"
            with gzip.open(archive,"wb") as f: f.write(db.read_bytes())
            entry={"id":"AR","name":"Arunachal Pradesh","version":7,"sha256":sha256(archive),
                   "compressedBytes":archive.stat().st_size,"uncompressedBytes":db.stat().st_size}
            self.assertEqual(matching_archive(entry,[bad,archive]),archive)
            with self.assertRaises(ValueError): matching_archive(entry,[bad])
            result=scan_pack(entry,archive)
            self.assertEqual(result["records"],2)
            self.assertEqual(result["affectedRecords"],1)
            self.assertEqual(result["affectedFields"],{"sub_district":1})
            self.assertEqual(result["findings"][0]["record"]["id"],2)


if __name__=="__main__": unittest.main()

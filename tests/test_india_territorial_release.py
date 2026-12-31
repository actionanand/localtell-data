import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"/"countries"))
from prepare_india_territorial_release import compare_payload, rewrite, compress, archive_info

class IndiaTerritorialReleaseTest(unittest.TestCase):
    def test_only_metadata_change_is_permitted_and_gzip_roundtrip_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); source=p/"original.db"; arc=p/"original.db.gz"; out=p/"release";out.mkdir()
            with sqlite3.connect(source) as db:
                db.executescript("CREATE TABLE pack_meta (key TEXT PRIMARY KEY,value TEXT); INSERT INTO pack_meta VALUES ('territorial_boundary_review_only','true'); CREATE TABLE place (id INTEGER PRIMARY KEY,name TEXT); INSERT INTO place VALUES (1,'Original');")
            compress(source,arc)
            info=rewrite(arc,archive_info(arc,source),out,"active.db.gz",{"territorial_boundary_review_only":"false"},
                         lambda db:self.assertEqual(db.execute("SELECT value FROM pack_meta").fetchone()[0],"true"))
            self.assertNotEqual(info["sha256"],hashlib.sha256(arc.read_bytes()).hexdigest())
            self.assertTrue((out/"active.db.gz").is_file())
    def test_payload_change_is_rejected(self):
        with sqlite3.connect(":memory:") as before,sqlite3.connect(":memory:") as after:
            for db in (before,after):
                db.executescript("CREATE TABLE pack_meta (key TEXT,value TEXT); CREATE TABLE place (id INTEGER PRIMARY KEY,name TEXT); INSERT INTO place VALUES (1,'Original');")
            after.execute("UPDATE place SET name='different'")
            with self.assertRaisesRegex(ValueError,"Payload changed"):
                compare_payload(before,after,{})

"""Mock GitHub release mutations: compatibility checks, immutable assets and rollback."""
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publish_south_india_tamil as pub
import stage_tamil_pilot as pilot


class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / "base"; self.base.mkdir()
        self.candidate = self.root / "candidate"; self.candidate.mkdir()
        self.prior = self.root / "prior"
        self.out = self.root / "receipt"
        self.ids = ("TN", "PY", "KL", "KA", "AP", "TS", "LD")
        self.old, self.new, self.assets = {}, {}, {}
        old_entries, new_entries, names = [], [], []
        for code in self.ids:
            name = code + ".db.gz"
            old = (code + " old").encode()
            new = (code + " new").encode() if code == "TN" else old
            (self.base / name).write_bytes(old); (self.candidate / name).write_bytes(new)
            old_entries.append(dict(id=code,version=7,sha256=pilot.sha256(self.base/name)))
            new_entries.append(dict(id=code,version=8 if code=="TN" else 7,sha256=pilot.sha256(self.candidate/name)))
            asset = code+"-ta.db.gz"
            (self.candidate/asset).write_bytes((code+" names").encode())
            names.append(dict(packId=code,downloadUrl="https://example.test/"+asset,
                              sha256=pilot.sha256(self.candidate/asset)))
            self.old[name] = old
            self.new[name] = new
        pilot.write_json(self.base/"manifest.json", {"packs":old_entries})
        pilot.write_json(self.candidate/"manifest.json", {"packs":new_entries})
        pilot.write_json(self.candidate/"IN.json", {"packs":names})
        self.old["manifest.json"] = (self.base/"manifest.json").read_bytes()
        self.new["manifest.json"] = (self.candidate/"manifest.json").read_bytes()
        self.live = self.old.copy()
        self.calls = []
        self.fail_manifest = False
        self.catalog = pub.EMPTY
        self.draft = True

    def fake_gh(self, *args):
        self.calls.append(args)
        a,b,*rest=args
        if a=="release" and b=="create":
            self.assets = {p.name:p.read_bytes() for p in args if isinstance(p,Path)}
        elif a=="release" and b=="view":
            return json.dumps(dict(isDraft=self.draft, assets=[dict(name=n) for n in self.assets]))
        elif a=="release" and b=="edit":
            self.draft=False
        elif a=="release" and b=="upload":
            self.assertEqual(pub.BASE_TAG,rest[0])
            path=rest[1]
            if self.fail_manifest and path.name=="manifest.json" and path.parent==self.candidate:
                self.fail_manifest=False
                raise RuntimeError("upload failed")
            self.live[path.name]=path.read_bytes()
        else:
            self.fail(f"Unexpected command: {args}")
        return ""

    def fake_download(self, tag, directory, names):
        directory.mkdir()
        assets=self.assets if tag==pub.NAMES_TAG else self.live
        for name in names:
            (directory/name).write_bytes(assets[name])

    def run_publish(self):
        with ExitStack() as stack:
            stack.enter_context(patch.object(pub.south,"verify"))
            stack.enter_context(patch.object(pub,"live_catalog",side_effect=lambda:self.catalog))
            stack.enter_context(patch.object(pub,"release_exists",side_effect=lambda _:bool(self.assets)))
            stack.enter_context(patch.object(pub,"download",side_effect=self.fake_download))
            stack.enter_context(patch.object(pub,"gh",side_effect=self.fake_gh))
            pub.publish(self.base,self.prior,self.candidate,self.out)

    def test_success_and_idempotent_retry(self):
        self.run_publish()
        self.assertEqual(self.live,self.new)
        self.assertFalse(self.draft)
        receipt=pilot.read_json(self.out/"publication-receipt.json")
        self.assertTrue(receipt["allSevenNamesArchivesVerified"])
        self.assertFalse(receipt["catalogPublished"])
        self.assertEqual((self.candidate/"IN.json").read_bytes(),(self.out/"IN.json").read_bytes())
        self.out=self.root/"retry"
        self.calls.clear()
        self.run_publish()
        self.assertFalse(any(c[:2] in (("release","create"),("release","upload")) for c in self.calls))

    def test_manifest_failure_restores_base(self):
        self.fail_manifest=True
        with self.assertRaisesRegex(RuntimeError,"upload failed"):
            self.run_publish()
        self.assertEqual(self.old,self.live)
        self.assertFalse((self.out/"publication-receipt.json").exists())

    def test_modified_live_manifest_stops(self):
        self.live["manifest.json"]=b"unexpected"
        with self.assertRaises(ValueError):
            self.run_publish()
        self.assertEqual([],self.calls)

    def test_mismatched_names_asset_stops_without_clobber(self):
        self.assets={p.name:p.read_bytes() for p in self.candidate.glob("*-ta.db.gz")}
        self.assets["TN-ta.db.gz"]=b"wrong"
        with self.assertRaises(ValueError):
            self.run_publish()
        self.assertEqual(self.old,self.live)
        self.assertFalse(any(c[:2]==("release","upload") for c in self.calls))


if __name__=="__main__":
    unittest.main()

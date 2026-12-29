#!/usr/bin/env python3
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import publish_india_belagavi_candidate as p


def manifests():
    a={"schemaVersion":2,"packs":[{"id":k,"name":k,"version":3,"sha256":"old"+k,
        "downloadUrl":f"https://github.com/{p.REPO}/releases/download/{p.TAG}/{k}.db.gz",
        "compressedBytes":1,"uncompressedBytes":2} for k in sorted(p.PACKS)]}
    b=copy.deepcopy(a)
    for e in b["packs"]:
        if e["id"] in p.CHANGED:e.update(version=4,sha256="new"+e["id"])
    return a,b


class Publication(unittest.TestCase):
    def test_expected_manifest_change(self):
        a,b=manifests();x,y=p.manifest_plan(a,b)
        self.assertEqual({k for k in x if x[k]!=y[k]},p.CHANGED)
        self.assertEqual(len(p.CHANGED),28)

    def test_block_extra_changes(self):
        a,b=manifests()
        b["packs"][0]["name"]="unexpected"
        with self.assertRaises(ValueError):p.manifest_plan(a,b)

    def test_block_wrong_version_and_url(self):
        for field,val in (("version",5),("downloadUrl","https://example.com/AP.db.gz")):
            a,b=manifests()
            next(e for e in b["packs"] if e["id"]=="AP")[field]=val
            with self.assertRaises(ValueError):p.manifest_plan(a,b)

    def test_manifest_uploaded_last_then_verified(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);calls=[]
            def verify(root,sha,entries,kind):
                self.assertEqual(sha,p.FINAL_SHA);self.assertEqual(kind,"published")
                self.assertEqual(calls[-1].name,"manifest.json")
                return root/"verified"
            out=p.publish(root,root/"new",root/"backup",{}, {},calls.append,verify)
            self.assertEqual(len(calls),29)
            self.assertEqual(out,root/"verified")
            self.assertEqual(p.read(root/"upload-journal.json")["status"],"published_verified")

    def test_failed_upload_restores_attempted_asset(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);calls=[]
            def upload(path):
                calls.append(path)
                if path.parent.name=="new" and len(calls)==2:raise RuntimeError("upload failed")
            def verify(root,sha,entries,kind):
                self.assertEqual(sha,p.BASE_SHA);self.assertEqual(kind,"restored")
                return root/"restored"
            with self.assertRaises(RuntimeError):
                p.publish(root,root/"new",root/"backup",{}, {},upload,verify)
            self.assertEqual([x.name for x in calls[:2]],[x.name for x in calls[2:]])
            self.assertTrue(all(x.parent.name=="backup" for x in calls[2:]))
            self.assertEqual(p.read(root/"upload-journal.json")["status"],"rolled_back_verified")

    def test_failed_final_verification_restores_manifest_last(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);calls=[]
            def verify(root,sha,entries,kind):
                if kind=="published":raise RuntimeError("wrong digest")
                self.assertEqual(sha,p.BASE_SHA);return root/"restored"
            with self.assertRaises(RuntimeError):
                p.publish(root,root/"new",root/"backup",{}, {},calls.append,verify)
            self.assertEqual(len(calls),58)
            self.assertEqual(calls[28],root/"new"/"manifest.json")
            self.assertEqual(calls[-1],root/"backup"/"manifest.json")
            self.assertEqual(p.read(root/"upload-journal.json")["status"],"rolled_back_verified")


if __name__=="__main__":unittest.main()

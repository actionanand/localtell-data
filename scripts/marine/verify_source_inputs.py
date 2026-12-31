#!/usr/bin/env python3
"""Require the exact reviewed source archive bytes before extraction."""
import argparse
import hashlib
import json
from pathlib import Path

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs",type=Path,required=True)
    p.add_argument("--lock",type=Path,required=True)
    p.add_argument("--wikidata",type=Path,required=True)
    a=p.parse_args()
    lock=json.loads(a.lock.read_text())
    for filename,spec in lock["sources"].items():
        path=a.inputs/filename
        if not path.is_file() or digest(path)!=spec["sha256"]:
            raise ValueError(f"Unreviewed input: {filename}; do not substitute a newer rolling source")
        print(f"PASS: {filename}")
    if digest(a.wikidata)!=lock["wikidata"]["snapshotSha256"]:
        raise ValueError("Unreviewed Wikidata evidence")
    print("PASS: Wikidata evidence snapshot")
if __name__=="__main__":main()

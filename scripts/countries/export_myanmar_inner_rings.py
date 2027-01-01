#!/usr/bin/env python3
"""Export exact relation members for three unresolved Myanmar district geometries."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

TARGETS = {16742699, 17020741, 17020742}
SOURCE_SHA256 = "e71b9f96a89602f4cc0bed19560285aa2a633aeff935c8927b91e60868652cde"


def export(source, output):
    import osmium

    with source.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError("PBF differs from reviewed source")
    if output.exists():
        raise FileExistsError(output)

    relations = {}
    wanted = set()
    ways = {}

    class Relations(osmium.SimpleHandler):
        def relation(self, relation):
            if relation.id not in TARGETS:
                return
            members = [
                {"type": m.type, "ref": m.ref, "role": m.role}
                for m in relation.members
            ]
            relations[relation.id] = {
                "id": relation.id,
                "tags": dict(relation.tags),
                "members": members,
            }
            wanted.update(m["ref"] for m in members if m["type"] == "w")

    class Ways(osmium.SimpleHandler):
        def way(self, way):
            if way.id not in wanted:
                return
            if any(not n.location.valid() for n in way.nodes):
                raise ValueError(f"Invalid node location in way {way.id}")
            ways[way.id] = [
                [n.ref, n.lat, n.lon] for n in way.nodes
            ]

    Relations().apply_file(str(source))
    if set(relations) != TARGETS:
        raise ValueError(f"Missing relations: {TARGETS - set(relations)}")
    Ways().apply_file(str(source), locations=True)
    if set(ways) != wanted:
        raise ValueError(f"Missing referenced ways: {wanted - set(ways)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as compressed:
            compressed.write(json.dumps({
                "sourceSha256": digest,
                "status": "review only",
                "relations": relations,
                "ways": ways,
            }, ensure_ascii=False, allow_nan=False).encode("utf-8"))
    print(f"PASS: {len(relations)} relations, {len(ways)} referenced ways: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    export(args.source, args.output)


if __name__ == "__main__":
    main()

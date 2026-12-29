#!/usr/bin/env python3
"""Read captured OSM name:ta evidence and match the pinned base identities."""
import argparse
from collections import defaultdict, Counter
import gzip
import json
from pathlib import Path

from build_geographic_pack import assemble_rings, source_ring, simplify_ring, format_geometry, OSMCollector
from stage_tamil_pilot import (
    PACKS, MANIFEST_SHA, normalize, tamil_name, embedded_name, read_json,
    sha256, require, verified_manifest, open_base, rows_and_rings, ring_digest, ring_set,
)
from math import isfinite

IDENTITY = ("name", "place_type", "admin_level", "district", "sub_district",
            "state", "state_code", "latitude", "longitude")


def points(geometry):
    return [(p["lat"], p["lon"]) for p in geometry]


def area_rings(e):
    try:
        if e["type"] == "way":
            if e["nodes"][0] != e["nodes"][-1] or len(e["nodes"]) != len(e["geometry"]):
                return []
            ring = source_ring(points(e["geometry"]))
            return [ring] if ring else []
        if e["type"] != "relation":
            return []
        # Reject nested, inner or other way roles in this exact-ring-only pilot.
        members = [m for m in e["members"] if m["type"] == "way"]
        if any(m["type"] == "relation" for m in e["members"]) or any(m["role"] not in ("outer", "") for m in members):
            return []
        ways = {m["ref"]: points(m["geometry"]) for m in members}
        return assemble_rings([m["ref"] for m in members], ways)
    except (ValueError, KeyError, IndexError, TypeError):
        return []


def source_ring_options(rings):
    result = []
    for ring in rings:
        choices = set()
        for points_ in (ring, ring[::-1]):
            choices.add(ring_digest(format_geometry(points_)))
            simplified = simplify_ring(points_, 0.00015)
            if simplified:
                choices.add(ring_digest(format_geometry(simplified)))
        result.append(choices)
    return result


def same_rings(stored, options):
    if not options or len(stored) != len(options):
        return False
    # Exact, one-to-one match. Reject ambiguous component assignments.
    for digest in stored:
        matches = [o for o in options if digest in o]
        if len(matches) != 1:
            return False
    return all(sum(d in o for d in stored) == 1 for o in options)


def match_pack(rows, rings, elements):
    node_index, area_index = defaultdict(set), defaultdict(set)
    for i, row in rows.items():
        name = normalize(row["name"])
        if i in rings:
            area_index[(name, row["place_type"], row["admin_level"])].add(i)
        elif row["latitude"] is not None:
            node_index[(name, row["place_type"], round(row["latitude"],7), round(row["longitude"],7))].add(i)
    hits = defaultdict(dict)
    rejected = Counter()
    for e in elements.values():
        tags = e.get("tags", {})
        tamil = tamil_name(tags.get("name:ta"))
        if tamil is None:
            rejected["invalid_tamil_tag"] += 1
            continue
        role = OSMCollector.feature_tags(tags)
        if not role:
            continue
        names = sorted({x for x in (tags.get("name"), tags.get("name:en")) if isinstance(x, str) and x.strip()})
        typ = role["place_type"]
        ids = set()
        evidence = {"osmType": e["type"], "osmId": e["id"], "sourceNames": names,
                    "sourceTamil": tags["name:ta"]}
        if e["type"] == "node":
            if not all(isfinite(e[c]) for c in ("lat","lon")):
                continue
            coord = [round(e["lat"],7), round(e["lon"],7)]
            for name in names:
                ids.update(node_index.get((normalize(name), typ, *coord), ()))
            evidence.update(method="osm_node", sourceCoordinate=coord, sourcePlace=typ)
        else:
            level = role["admin_level"]
            for name in names:
                ids.update(area_index.get((normalize(name), typ, level), ()))
            if not ids:
                continue
            options = source_ring_options(area_rings(e))
            ids = {i for i in ids if same_rings(ring_set(rings[i]), options)}
            evidence.update(method="osm_area", sourceRole=[typ,level])
        if len(ids) != 1:
            if ids:
                rejected["ambiguous_base_identity"] += 1
            continue
        i = next(iter(ids))
        if evidence["method"] == "osm_area":
            evidence["storedRingDigests"] = ring_set(rings[i])
        hits[i][(e["type"], e["id"])] = {"placeId":i, "tamil":tamil,
                      "base":{k:rows[i][k] for k in IDENTITY}, **evidence}
    accepted = []
    for i, row in rows.items():
        matching = hits.get(i, {})
        if len(matching) == 1:
            accepted.append(next(iter(matching.values())))
        elif len(matching) > 1:
            rejected["ambiguous_osm_identity"] += 1
        elif name := embedded_name(row["name"]):
            accepted.append({"placeId":i, "tamil":name, "method":"base_bilingual",
                             "base":{k:row[k] for k in IDENTITY}})
    return {"names": sorted(accepted, key=lambda x:x["placeId"]), "screening": dict(rejected)}


def collect(base_dir, captures, output):
    require(not output.exists(), "Choose fresh evidence file")
    base, entries = verified_manifest(base_dir)
    elements, sources = {}, []
    for path in captures:
        doc = read_json(path)
        require("remark" not in doc and isinstance(doc.get("elements"), list) and
                doc.get("osm3s",{}).get("timestamp_osm_base"), "Incomplete OSM capture")
        sources.append({"file":path.name, "sha256":sha256(path), "osmBaseTimestamp":doc["osm3s"]["timestamp_osm_base"],
                        "elementCount":len(doc["elements"])})
        for e in doc["elements"]:
            key = e["type"],e["id"]
            require(key not in elements or elements[key] == e, "Conflicting OSM capture for same identity")
            elements[key] = e
    result = {"manifestSha256":MANIFEST_SHA, "license":"ODbL-1.0; © OpenStreetMap contributors",
              "endpoint":"https://overpass.kumi.systems/api/interpreter", "captures":sources, "packs":{}}
    for code in PACKS:
        with open_base(base_dir,entries[code]) as conn:
            rows,rings=rows_and_rings(conn)
            pack=match_pack(rows,rings,elements)
            result["packs"][code]=pack
            print(code,Counter(x["method"] for x in pack["names"]),pack["screening"],flush=True)
    with output.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out,mtime=0,compresslevel=9) as compressed:
            compressed.write((json.dumps(result, ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\n").encode("utf-8"))
    print("Evidence SHA256",sha256(output))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir",type=Path,required=True)
    parser.add_argument("--capture",type=Path,action="append",required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    collect(a.base_dir,a.capture,a.output)


if __name__=="__main__":
    main()

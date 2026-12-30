#!/usr/bin/env python3
"""Read-only proof of Malé Atoll hole decomposition on the reviewed OSM snapshot.

Not a production builder or an app benchmark. Requires osmium and Shapely >=2.1.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import osmium
import shapely
from shapely import constrained_delaunay_triangles
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

SOURCE_SHA256 = "36f8145e4cd02d30493a35c84a37eb3971b1a1a3751f913582a2fb5cd83c12d9"
ATOLL = 6599423
CAPITAL = 6599336


class Relations(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.members = {}

    def relation(self, relation):
        if relation.id not in (ATOLL, CAPITAL):
            return
        expected = "MV-26" if relation.id == ATOLL else "MV-MLE"
        if (relation.tags.get("ISO3166-2") != expected
                or relation.tags.get("admin_level") != "4"
                or relation.tags.get("boundary") != "administrative"):
            raise ValueError("reviewed relation identity differs")
        selected = [(m.type, m.ref, m.role) for m in relation.members
                    if m.role in ("outer", "inner")]
        if any(kind != "w" for kind, _, _ in selected):
            raise ValueError("non-way geometry member")
        self.members[relation.id] = selected


class Ways(osmium.SimpleHandler):
    def __init__(self, needed):
        super().__init__()
        self.needed = needed
        self.points = {}

    def way(self, way):
        if way.id in self.needed:
            if not all(node.location.valid() for node in way.nodes):
                raise ValueError("missing source coordinates")
            self.points[way.id] = [(node.lon, node.lat) for node in way.nodes]


def assemble(members, role, ways):
    refs = [ref for _, ref, tag in members if tag == role]
    if not refs or len(set(refs)) != len(refs) or any(ref not in ways for ref in refs):
        raise ValueError("missing or duplicate member ways")
    chains = [list(ways[ref]) for ref in refs]
    rings = []
    while chains:
        chain = chains.pop(0)
        while chain[0] != chain[-1]:
            matches = [(i, other if other[0] == chain[-1] else other[::-1])
                       for i, other in enumerate(chains) if chain[-1] in (other[0], other[-1])]
            if len(matches) != 1:
                raise ValueError("open or ambiguous source ring")
            i, other = matches[0]
            chain += other[1:]
            chains.pop(i)
        polygon = Polygon(chain)
        if not polygon.is_valid or polygon.area <= 0:
            raise ValueError("invalid source ring")
        rings.append(chain)
    return rings


def inspect(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("source SHA-256 differs from reviewed snapshot; rediscover first")
    relations = Relations()
    relations.apply_file(str(source))
    if set(relations.members) != {ATOLL, CAPITAL}:
        raise ValueError("missing reviewed relation")
    needed = {ref for members in relations.members.values() for _, ref, _ in members}
    ways = Ways(needed)
    ways.apply_file(str(source), locations=True)
    outer = assemble(relations.members[ATOLL], "outer", ways.points)
    holes = assemble(relations.members[ATOLL], "inner", ways.points)
    capital_outer = assemble(relations.members[CAPITAL], "outer", ways.points)
    if len(outer) != 1:
        raise ValueError("unexpected atoll outer count")
    capital_refs = {ref for _, ref, role in relations.members[CAPITAL] if role == "outer"}
    hole_refs = {ref for _, ref, role in relations.members[ATOLL] if role == "inner"}
    atoll = Polygon(outer[0], holes)
    capital = MultiPolygon([Polygon(ring) for ring in capital_outer])
    excluded = unary_union([Polygon(ring) for ring in holes])
    if not atoll.is_valid or not capital.is_valid or capital_refs != hole_refs or not excluded.equals(capital):
        raise ValueError("source holes do not exactly match valid capital boundaries")
    pieces = list(constrained_delaunay_triangles(atoll).geoms)
    if not pieces or any(p.geom_type != "Polygon" or not p.is_valid or p.interiors
                         or p.area <= 0 for p in pieces):
        raise ValueError("invalid hole-free polygon")
    combined = unary_union(pieces)
    if not combined.equals(atoll):
        raise ValueError("decomposition changes source geometry")
    if not math.isclose(sum(p.area for p in pieces), atoll.area, rel_tol=1e-12, abs_tol=1e-15):
        raise ValueError("decomposed pieces overlap or lose area")
    if combined.intersection(capital).area != 0:
        raise ValueError("decomposed atoll overlaps capital")
    return atoll, capital, pieces, {
        "sourceSha256": SOURCE_SHA256,
        "sourceBytes": source.stat().st_size,
        "atollRelation": ATOLL,
        "capitalRelation": CAPITAL,
        "outerRings": len(outer),
        "innerRings": len(holes),
        "capitalOuterRings": len(capital_outer),
        "sharedMemberWays": len(hole_refs),
        "holeFreePieces": len(pieces),
        "sourceEquivalent": combined.equals(atoll),
        "symmetricDifferenceSquareDegrees": combined.symmetric_difference(atoll).area,
        "capitalOverlapSquareDegrees": combined.intersection(capital).area,
        "shapelyVersion": shapely.__version__,
        "geosVersion": shapely.geos_version_string,
        "productionBuildOrAndroidTest": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    _, _, _, report = inspect(args.source)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

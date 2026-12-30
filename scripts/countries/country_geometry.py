"""Reviewed hole-preserving geometry covers for the schema-v3 single-ring client.

Shapely is a build-only optional dependency for explicitly reviewed relations.
No general change to the default country or India geometry pipeline.
"""
from collections import defaultdict
from math import isclose


def hole_cover(outers, inners):
    """Return original-vertex rings and review metrics; never invent coverage.

    Merge adjacent constrained triangles when the result remains a valid
    simple polygon. Cover remaining internal partition edges with adjacent
    triangle unions: the existing floating-point point-in-ring predicate may
    otherwise miss an exact seam point. Guards overlap only the same place.
    """
    try:
        from shapely import constrained_delaunay_triangles, normalize
        from shapely.geometry import MultiPolygon, Polygon
        from shapely.ops import unary_union
    except ImportError as exc:
        raise RuntimeError("reviewed geometry requires shapely>=2.1") from exc

    def polygon(ring):
        return Polygon([(lon, lat) for lat, lon in ring])

    if not outers or not inners:
        raise ValueError("missing complete outer or inner ring")
    outer = [polygon(ring) for ring in outers]
    inner = [polygon(ring) for ring in inners]
    if any(not p.is_valid or p.area <= 0 for p in outer + inner):
        raise ValueError("invalid source outer or inner polygon")

    assigned = [[] for _ in outer]
    for hole in inner:
        owners = [i for i, p in enumerate(outer) if p.contains(hole)]
        if len(owners) != 1:
            raise ValueError("inner ring must have exactly one containing outer")
        assigned[owners[0]].append(hole)
    source = MultiPolygon([Polygon(p.exterior.coords, [h.exterior.coords for h in holes])
                           for p, holes in zip(outer, assigned)])
    if not source.is_valid or source.area <= 0:
        raise ValueError("invalid or overlapping source polygon")

    def simple(p):
        return p.geom_type == "Polygon" and p.is_valid and not p.interiors and p.area > 0

    triangles = sorted((normalize(p) for p in constrained_delaunay_triangles(source).geoms),
                       key=lambda p: tuple(p.exterior.coords))
    if (not triangles or not all(map(simple, triangles)) or not unary_union(triangles).equals(source)
            or not isclose(sum(t.area for t in triangles), source.area, rel_tol=1e-12, abs_tol=1e-15)):
        raise ValueError("invalid or non-equivalent triangulation")

    # Adjacency uses exact original vertices; no snapping or boundary movement.
    edges = defaultdict(list)
    for i, t in enumerate(triangles):
        coords = list(t.exterior.coords)
        for a, b in zip(coords, coords[1:]):
            edges[tuple(sorted((a, b)))].append(i)
    if any(len(ids) > 2 for ids in edges.values()):
        raise ValueError("non-manifold triangulation")
    links = sorted((edge, ids[0], ids[1]) for edge, ids in edges.items() if len(ids) == 2)

    parents = list(range(len(triangles)))
    merged = dict(enumerate(triangles))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for _, i, j in links:
        i, j = root(i), root(j)
        if i == j:
            continue
        candidate = merged[i].union(merged[j])
        if simple(candidate):
            parents[j] = i
            merged[i] = candidate
            del merged[j]

    seams = [(edge, i, j) for edge, i, j in links if root(i) != root(j)]
    guards = []
    for _, i, j in seams:
        candidate = triangles[i].union(triangles[j])
        if not simple(candidate):
            raise ValueError("cannot cover remaining partition seam")
        guards.append(candidate)

    # Serialize at schema-v3 precision, then verify the actual stored shape.
    parts = list(merged.values()) + guards
    rings = sorted(tuple((float(f"{lat:.7f}"), float(f"{lon:.7f}"))
                         for lon, lat in normalize(p).exterior.coords) for p in parts)
    encoded = [polygon(ring) for ring in rings]
    if not all(map(simple, encoded)) or not unary_union(encoded).equals(source):
        raise ValueError("serialized cover differs from source geometry")
    if unary_union(encoded).intersection(unary_union(inner)).area != 0:
        raise ValueError("serialized cover overlaps excluded area")
    return [list(ring) for ring in rings], {
        "outerRings": len(outer), "innerRings": len(inner),
        "triangles": len(triangles), "partitionRings": len(merged),
        "internalSeamGuards": len(guards), "storedRings": len(rings),
        "sourceEquivalent": True,
    }

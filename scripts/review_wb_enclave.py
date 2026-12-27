#!/usr/bin/env python3
"""Read-only review of WB's misassigned Dahagram-Angorpota records."""
import argparse
import json
from pathlib import Path
import sqlite3
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from test_locality_lookup import contains, parse_ring

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    conn = sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
    if meta.get("pack_id") != "WB" or meta.get("schema_version") != "3":
        raise ValueError("Expected WB schema-v3 database")
    targets = [850, 1543, 5266]
    rows = [dict(row) for row in conn.execute("SELECT * FROM place WHERE id IN (850,1543,5266) ORDER BY id")]
    if [row["id"] for row in rows] != targets:
        raise ValueError("Expected all three original records")
    geometries = conn.execute("""SELECT g.id, g.place_id, g.geometry, p.name, p.admin_level
        FROM place_geometry g JOIN place p ON p.id=g.place_id ORDER BY g.id""").fetchall()
    def polygon(geometry):
        return Polygon([(lon, lat) for lat, lon in parse_ring(geometry)])
    enclaves = [polygon(g["geometry"]) for g in geometries if g["place_id"] == 5266]
    if not enclaves or not all(p.is_valid and not p.is_empty for p in enclaves):
        raise ValueError("Missing or invalid stored enclave polygon; manual review required")
    enclave = unary_union(enclaves)
    state = [g for g in geometries if g["admin_level"] == "4"]
    states = []
    for g in state:
        shape = polygon(g["geometry"])
        states.append({"geometryId": g["id"], "placeId": g["place_id"], "name": g["name"],
                       "valid": shape.is_valid, "intersectsEnclave": shape.intersects(enclave),
                       "enclaveOverlapFraction": shape.intersection(enclave).area/enclave.area if shape.is_valid else None})
    for row in rows:
        lat, lon = row["latitude"], row["longitude"]
        row["insideStoredEnclave"] = enclave.covers(Point(lon, lat))
        row["insideWBLookupState"] = any(contains(parse_ring(g["geometry"]), lat, lon) for g in state)
    contained = [dict(row) for row in conn.execute("SELECT * FROM place WHERE latitude IS NOT NULL AND longitude IS NOT NULL")
                 if enclave.covers(Point(row["longitude"], row["latitude"]))]
    intersecting = []
    for g in geometries:
        shape = polygon(g["geometry"])
        if shape.intersects(enclave):
            intersecting.append({"geometryId": g["id"], "placeId": g["place_id"], "name": g["name"],
                                 "adminLevel": g["admin_level"], "valid": shape.is_valid,
                                 "overlapArea": shape.intersection(enclave).area if shape.is_valid else None})
    report = {"packMeta": meta, "reviewOnly": True, "targets": rows, "stateGeometries": states,
              "enclaveGeometryIds": [g["id"] for g in geometries if g["place_id"] == 5266],
              "enclaveRings": [g["geometry"] for g in geometries if g["place_id"] == 5266],
              "containedPlaces": contained, "intersectingGeometries": intersecting}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    conn.close()
    print(json.dumps({"targets": rows, "containedPlaceCount": len(contained), "intersectingGeometries": intersecting,
                      "stateGeometries": states}, ensure_ascii=False, indent=2))
    print("Review only. No database changes.")

if __name__ == "__main__":
    main()

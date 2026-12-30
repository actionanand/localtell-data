"""Country-isolated schema-v3 writer for geographic packs."""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_geographic_pack import (  # Shared geometry primitives only.
    ADMIN_LEVELS, SETTLEMENT_SET, assemble_rings, bbox, close_ring,
    format_geometry, interior_point, osmium, point_in_feature, simplify_ring,
)
from country_tools import SCHEMA_VERSION
from country_progress import ByteProgress, phase
from country_names import apply_override, choose, enabled_policy, policy_hash, write_report, exclude_non_names


def _prepare(feature):
    feature["rings"] = [ring for raw in feature.get("rings", []) if (ring := close_ring(raw))]
    feature["bounds"] = [bbox(ring) for ring in feature["rings"]]
    if not feature.get("point") and feature["rings"]:
        feature["point"] = interior_point(feature["rings"][0])
    return feature


_OSM_BASE = osmium.SimpleHandler if osmium else object


def strict_outer_rings(refs, ways):
    """Never close a missing chain with an invented straight boundary."""
    if not refs or len(set(refs)) != len(refs) or any(ref not in ways or len(ways[ref]) < 2 for ref in refs):
        return []
    chains = [list(ways[ref]) for ref in refs]
    rings = []
    while chains:
        chain = chains.pop(0)
        while chain[0] != chain[-1]:
            matches = [(i, c if c[0] == chain[-1] else list(reversed(c)))
                       for i, c in enumerate(chains) if chain[-1] in (c[0], c[-1])]
            if len(matches) != 1:
                return []
            i, candidate = matches[0]
            chain.extend(candidate[1:])
            chains.pop(i)
        if len(set(chain[:-1])) < 3 or not interior_point(chain):
            return []
        rings.append(chain)
    return rings


class CountryCollector(_OSM_BASE):
    """Collect country metadata and geometries, preserving legacy LK defaults."""
    def __init__(self, config=None, discovery=False):
        super().__init__()
        self.config = config or {}
        self.discovery = discovery
        self.places, self.ways, self.way_features, self.relation_features = [], {}, [], []
        self.needed_way_refs, self.skipped_relation_rings = None, 0
        self.way_endpoints = {}
        self.reviewed_holes_seen = set()

    @staticmethod
    def feature_tags(tags, config=None, discovery=False, identity=None):
        config = config or {}
        place_type = tags.get("place")
        levels = set(config.get("discoveryAdminLevels", ADMIN_LEVELS)) if discovery else ADMIN_LEVELS
        is_admin = tags.get("boundary") == "administrative" and tags.get("admin_level") in levels
        if discovery and not is_admin:
            return None
        island = (config.get("reviewedIslandLocalities", {}).get(identity)
                  if not discovery and not is_admin else None)
        if island is not None:
            if (place_type != island["sourceType"] or tags.get(island["sourceTag"]) != island["name"]
                    or place_type not in {"island", "islet"}):
                raise ValueError(f"reviewed island source identity changed: {identity}")
            return {"name": island["name"], "place_type": "locality", "admin_level": None,
                    "iso": None, "name_source": "reviewed:island:" + island["sourceTag"],
                    "source_place_type": place_type, "name_candidates": {island["sourceTag"]: island["name"]}}
        if place_type not in SETTLEMENT_SET and not is_admin:
            return None
        naming = config.get("naming", {})
        keys = naming.get("administrative", ["name:en", "name"]) if is_admin else naming.get("settlement", ["name"])
        source_policy = enabled_policy(config) and not discovery
        if source_policy:
            name, name_source, candidates = choose(tags, keys)
        else:
            # Discovery preserves the prior administrative naming convention.
            if discovery and enabled_policy(config):
                keys = ["name:en", "name"]
            name = next((tags.get(key) for key in keys if tags.get(key)), None)
        if (not name and not discovery) or (place_type not in SETTLEMENT_SET and not is_admin):
            return None
        kind = "administrative_boundary" if is_admin and (discovery or config.get("strictGeometry")) else (
            place_type if place_type in SETTLEMENT_SET else "administrative_boundary")
        result = {"name": name, "place_type": kind, "admin_level": tags.get("admin_level"), "iso": tags.get("ISO3166-2")}
        if source_policy:
            result.update(name_source=name_source, name_candidates=candidates)
        if discovery:
            result["tags"] = {t.k: t.v for t in tags} if not isinstance(tags, dict) else dict(tags)
        return result

    def identify(self, feature, kind, osm_id):
        if self.discovery or self.config.get("strictGeometry"):
            feature["osm_type"] = kind
            feature["osm_id"] = osm_id
            feature["original_iso"] = feature.get("iso")
            override = self.config.get("boundaryIdentityOverrides", {}).get(f"{kind}:{osm_id}")
            if override is not None and feature["place_type"] == "administrative_boundary":
                feature["iso"] = override
        if enabled_policy(self.config) and not self.discovery:
            apply_override(feature, f"{kind}:{osm_id}", self.config)
        return feature

    def node(self, node):
        if (feature := self.feature_tags(node.tags, self.config, self.discovery, f"node:{node.id}")) and node.location.valid():
            feature.update({"point": (node.location.lat, node.location.lon), "rings": []})
            self.places.append(_prepare(self.identify(feature, "node", node.id)))

    def way(self, way):
        strict = self.discovery or self.config.get("strictGeometry")
        feature = self.feature_tags(way.tags, self.config, self.discovery, f"way:{way.id}")
        if strict and feature is None and self.needed_way_refs is not None and way.id not in self.needed_way_refs:
            return
        points = [(node.location.lat, node.location.lon) for node in way.nodes if node.location.valid()]
        complete = len(points) == len(way.nodes)
        if self.needed_way_refs is None or way.id in self.needed_way_refs:
            if not strict or complete:
                self.ways[way.id] = points
                if self.config.get("reviewedHoleRelations") and len(way.nodes) >= 2:
                    self.way_endpoints[way.id] = (way.nodes[0].ref, way.nodes[-1].ref)
        if feature:
            rings = [points] if not strict or (complete and len(points) >= 4 and points[0] == points[-1] and interior_point(points)) else []
            feature.update({"point": None, "rings": rings})
            if strict:
                feature["geometry_issue"] = None if rings else "open or incomplete way geometry"
            self.way_features.append(_prepare(self.identify(feature, "way", way.id)))

    def relation(self, relation):
        feature = self.feature_tags(relation.tags, self.config, self.discovery, f"relation:{relation.id}")
        if not feature or relation.tags.get("type") not in {"multipolygon", "boundary"}:
            return
        strict = self.discovery or self.config.get("strictGeometry")
        refs = [member.ref for member in relation.members if member.type == "w" and member.role != "inner"]
        if strict:
            holes = any(m.role == "inner" for m in relation.members)
            unsupported = any(m.role in {"outer", "inner"} and m.type != "w" for m in relation.members)
            refs = [m.ref for m in relation.members if m.type == "w" and m.role in {"", "outer"}]
            approved = self.config.get("reviewedHoleRelations", {}).get(str(relation.id))
            if approved is not None:
                if (not holes or unsupported or feature.get("iso") != approved
                        or feature.get("admin_level") != self.config["hierarchy"]["packBoundaryAdminLevel"]
                        or feature.get("place_type") != "administrative_boundary"):
                    raise ValueError(f"reviewed hole relation identity or membership changed: {relation.id}")
                inner_refs = [m.ref for m in relation.members if m.type == "w" and m.role == "inner"]
                if set(refs) & set(inner_refs):
                    raise ValueError("outer and inner refs overlap")
                from country_geometry import hole_cover
                outer_rings = assemble_rings(refs, self.ways, self.way_endpoints)
                inner_rings = assemble_rings(inner_refs, self.ways, self.way_endpoints)
                rings, feature["geometry_review"] = hole_cover(outer_rings, inner_rings)
                feature["geometry_issue"] = None
                self.reviewed_holes_seen.add(str(relation.id))
            else:
                rings = [] if holes or unsupported else strict_outer_rings(refs, self.ways)
                feature["geometry_issue"] = ("inner rings unsupported by schema-v3" if holes else
                    "unsupported geometry member" if unsupported else None if rings else "missing or open outer rings")
        else:
            rings = assemble_rings(refs, self.ways)
        self.skipped_relation_rings += int(not rings) if strict else max(0, len(refs) - len(rings))
        feature.update({"point": None, "rings": rings})
        self.relation_features.append(_prepare(self.identify(feature, "relation", relation.id)))


class CountryRelationIndex(_OSM_BASE):
    def __init__(self, config=None, discovery=False):
        super().__init__()
        self.config, self.discovery = config, discovery
        self.way_refs = set()

    def relation(self, relation):
        if CountryCollector.feature_tags(relation.tags, self.config, self.discovery, f"relation:{relation.id}") and relation.tags.get("type") in {"multipolygon", "boundary"}:
            reviewed = str(relation.id) in (self.config or {}).get("reviewedHoleRelations", {})
            self.way_refs.update(member.ref for member in relation.members
                                 if member.type == "w" and (member.role != "inner" or reviewed))


def collect_country_features(pbf, progress=None, config=None, discovery=False):
    if osmium is None:
        raise RuntimeError("missing dependency 'osmium'; install with: python3 -m pip install osmium")
    if progress: progress.line("Relation-index pass starting")
    index = CountryRelationIndex(config, discovery)
    with phase(progress,"Relation-index pass (total unknown)"):
        index.apply_file(pbf)
    if progress:
        progress.line(f"Relation-index pass complete: {len(index.way_refs)} references")
        progress.line("Main feature/geometry collection pass starting")
    collector = CountryCollector(config, discovery); collector.needed_way_refs = index.way_refs
    with phase(progress,"Feature/geometry collection (total unknown)"):
        collector.apply_file(pbf, locations=True)
    if progress: progress.line(f"Collection complete: places={len(collector.places)}, ways={len(collector.way_features)}, relations={len(collector.relation_features)}")
    if collector.reviewed_holes_seen != set((config or {}).get("reviewedHoleRelations", {})):
        raise ValueError("missing reviewed hole relation in source")
    features = collector.places + collector.way_features + collector.relation_features
    if not discovery and (approved := (config or {}).get("reviewedIslandLocalities", {})):
        extents = [f for f in features if f["place_type"] == "administrative_boundary"
                   and f.get("admin_level") == config["hierarchy"]["packBoundaryAdminLevel"]
                   and (f.get("iso") or "") in {p["boundaryCode"] for p in config["packs"] if p["enabled"]}]
        seen = set()
        for f in features:
            if not f.get("source_place_type"):
                continue
            key = f"{f['osm_type']}:{f['osm_id']}"
            candidates = [e["iso"] for e in extents if f.get("point") and point_in_feature(f["point"], e)]
            if (key in seen or key not in approved or candidates != [approved[key]["boundaryCode"]]
                    or f.get("geometry_issue")):
                raise ValueError(f"reviewed island has missing geometry or wrong country membership: {key}, {candidates}")
            seen.add(key)
        if seen != set(approved):
            raise ValueError("missing reviewed island identities")
    return features, collector.skipped_relation_rings


def _filter(features, boundary_code, level, progress=None):
    extents = [f for f in features if f["place_type"] == "administrative_boundary" and f.get("admin_level") == level and f.get("iso") == boundary_code and f["rings"]]
    if not extents: raise ValueError(f"province boundary not found or not assemblable: {boundary_code}")
    def included(feature):
        if feature in extents: return True
        if feature["place_type"] == "administrative_boundary" and feature.get("admin_level") == level: return False
        return bool(feature.get("point")) and any(point_in_feature(feature["point"], extent) for extent in extents)
    if not progress: return [feature for feature in features if included(feature)]
    meter=ByteProgress("Filtering features",len(features),emit=lambda message,flush=True:progress.line(message),unit="features")
    result=[]
    for i,feature in enumerate(features,1):
        if included(feature): result.append(feature)
        meter.update(i)
    return result


def _hierarchy(point, admins, levels, district_codes, province_code):
    result = {"state": None, "district": None, "sub_district": None, "state_code": None}
    if not point: return result
    for feature in admins:
        if point_in_feature(point, feature):
            if feature.get("admin_level") == levels["packBoundaryAdminLevel"] and feature.get("iso")==province_code: result["state"], result["state_code"] = feature["name"], feature.get("iso")
            elif feature.get("admin_level") == levels["districtAdminLevel"] and feature.get("iso") in district_codes: result["district"] = feature["name"]
            elif levels.get("subDistrictAdminLevel") and feature.get("admin_level") == levels["subDistrictAdminLevel"]: result["sub_district"] = feature["name"]
    return result


def _write_database(path, pack, config, features, tolerance=0.00015, progress=None):
    connection = sqlite3.connect(path); cursor = connection.cursor()
    cursor.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
CREATE TABLE pack_meta (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL);
CREATE TABLE place (id INTEGER PRIMARY KEY, name TEXT NOT NULL, place_type TEXT NOT NULL, admin_level TEXT NULL, sub_district TEXT, district TEXT, state TEXT, state_code TEXT, latitude REAL, longitude REAL);
CREATE TABLE place_geometry (id INTEGER PRIMARY KEY, place_id INTEGER NOT NULL, geometry TEXT NOT NULL, FOREIGN KEY(place_id) REFERENCES place(id));
CREATE VIRTUAL TABLE place_geometry_rtree USING rtree(id, min_lat, max_lat, min_lng, max_lng);""")
    meta = [("schema_version", str(SCHEMA_VERSION)), ("pack_id", pack["id"]), ("pack_name", pack["name"]), ("pack_version", str(pack["packVersion"])), ("country_code", config["countryCode"]), ("country_name", config["countryName"]), ("pack_type", config["packType"]), ("boundary_code", pack["boundaryCode"]), ("boundary_admin_level", config["hierarchy"]["packBoundaryAdminLevel"]), ("district_codes", ",".join(sorted(pack["districtCodes"]))), ("subdistrict_admin_level", "" if config["hierarchy"].get("subDistrictAdminLevel") is None else str(config["hierarchy"]["subDistrictAdminLevel"]))]
    if config.get("strictGeometry"):
        meta += [("source_sha256", config["sourceSha256"]), ("district_admin_level", config["hierarchy"]["districtAdminLevel"])]
    if enabled_policy(config):
        meta.append(("naming_policy", policy_hash(config)))
    cursor.executemany("INSERT INTO pack_meta VALUES (?, ?)", meta)
    admins, geometry_id = [f for f in features if f["place_type"] == "administrative_boundary"], 1
    meter=ByteProgress("Writing places",len(features),emit=lambda message,flush=True:progress.line(message),unit="places") if progress else None
    for place_id, feature in enumerate(features, 1):
        point = feature.get("point"); fields = _hierarchy(point, admins, config["hierarchy"], set(pack["districtCodes"]), pack["boundaryCode"])
        if enabled_policy(config) and feature.get("name_source") == "unresolved":
            feature["review_district"] = fields["district"]
        cursor.execute("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (place_id, feature["name"], feature["place_type"], feature.get("admin_level"), fields["sub_district"], fields["district"], fields["state"], fields["state_code"], point[0] if point else None, point[1] if point else None))
        feature_tolerance = tolerance
        if config.get("strictGeometry") and feature["place_type"] != "administrative_boundary":
            feature_tolerance = config.get("settlementSimplificationTolerance", 0)
        for ring in feature["rings"]:
            if not feature.get("geometry_review") and not (ring := simplify_ring(ring, feature_tolerance)): continue
            min_lat, max_lat, min_lng, max_lng = bbox(ring)
            cursor.execute("INSERT INTO place_geometry VALUES (?, ?, ?)", (geometry_id, place_id, format_geometry(ring)))
            cursor.execute("INSERT INTO place_geometry_rtree VALUES (?, ?, ?, ?, ?)", (geometry_id, min_lat, max_lat, min_lng, max_lng)); geometry_id += 1
        if meter: meter.update(place_id)
    with phase(progress,"SQLite commit and VACUUM"):
        connection.commit(); cursor.execute("VACUUM"); connection.close()


def build_province(features, output, pack, config, progress=None):
    if progress: progress.line("Filtering start")
    with phase(progress,"Filtering pack features"):
        filtered = _filter(features, pack["boundaryCode"], config["hierarchy"]["packBoundaryAdminLevel"], progress)
    levels=config["hierarchy"]; allowed={levels["packBoundaryAdminLevel"]: {pack["boundaryCode"]}, levels["districtAdminLevel"]: set(pack["districtCodes"])}
    if levels.get("subDistrictAdminLevel"): allowed[levels["subDistrictAdminLevel"]]=None
    filtered=[feature for feature in filtered if feature["place_type"] != "administrative_boundary" or (feature.get("admin_level") in allowed and (allowed[feature.get("admin_level")] is None or feature.get("iso") in allowed[feature.get("admin_level")]))]
    with phase(progress,"Filtering approved hierarchy and geometry"):
        if config.get("strictGeometry"):
            filtered = [f for f in filtered if f.get("point") and not f.get("geometry_issue")]
            # The client extent gate prevents resolution outside a pack. For settlement areas,
            # avoid storing polygons whose vertices extend outside that pack (conservative).
            extents = [f for f in filtered if f.get("admin_level") == levels["packBoundaryAdminLevel"] and f.get("iso") == pack["boundaryCode"]]
            filtered = [
                dict(f, rings=[], bounds=[]) if f["place_type"] != "administrative_boundary" and
                any(not any(point_in_feature(vertex, extent) for extent in extents) for ring in f["rings"] for vertex in ring)
                else f for f in filtered
            ]
    excluded = []
    if enabled_policy(config):
        filtered, excluded = exclude_non_names(filtered, pack, config)
        for entry in excluded:
            print(f"Excluded reviewed non-name {entry['osmType']}:{entry['osmId']} from {pack['id']}: {entry['originalName']!r}", flush=True)
    if progress: progress.line(f"Filtering complete: retained features={len(filtered)}"); progress.line("DB writing start")
    with phase(progress,"Writing database"):
        _write_database(output, pack, config, filtered, tolerance=0 if config.get("strictGeometry") else 0.00015, progress=progress)
    if enabled_policy(config):
        write_report(output, pack, config, filtered, excluded)
    if progress: progress.line("DB completion")
    return len(filtered)

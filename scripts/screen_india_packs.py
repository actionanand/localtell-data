#!/usr/bin/env python3
"""Read-only nationwide screening; prioritize candidates, not automatic corrections."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import unicodedata

from audit_india_names import COLUMNS, FIELDS, classify
from state_tools import enabled_packs, load_config, sha256
from test_locality_lookup import contains
from validate_geographic_pack import parse_ring, SETTLEMENT_TYPES

try:
    from shapely.geometry import Point, Polygon
    from shapely.prepared import prep
except ImportError:
    Point = Polygon = prep = None

GENERIC = re.compile(r"^(?:unknown|unnamed|no[ _-]?name|n/?a|null|none|test|camp(?:\s*\d+)?|village|locality|hamlet|town|city|settlement|place|administrative area)\.?$", re.I)
FALLBACK = re.compile(r"^Administrative area:\s*(.+?)\s+district$", re.I)
FOREIGN = re.compile(r"\b(?:china|chinese|shigatse|shigaze|xigaze|xigatse|rikaze|rikhaze|xizang|tibet)\b", re.I)
BORDER_NAMES = {
    "BR": {"chitwan", "sarlahi", "sunsari"},
    "WB": {"dahagram", "dahagram union", "angorpota", "angarpota"},
}
FOREIGN_ADMIN = re.compile(r"\b(?:nepal|bangladesh|pakistan|bhutan|myanmar|sri lanka|afghanistan)\b", re.I)
# Exact names are review triggers, not replacement rules. In particular, a city
# and a historical locality may share a name and have different legal status.
LEGACY = {
    "AN": {"port blair", "port blair tehsil", "havelock island", "neil island", "ross island"},
    "MH": {"aurangabad", "osmanabad", "ahmednagar"},
    "MP": {"hoshangabad"},
    "UP": {"allahabad", "faizabad"},
    "OD": {"orissa"},
    "UK": {"uttaranchal"},
    "PY": {"pondicherry"},
}
STATE_ALIASES = {
    "AN": {"andaman and nicobar"},
    "DL": {"nct of delhi", "national capital territory of delhi", "delhi nct"},
    "OD": {"orissa"},
    "UK": {"uttaranchal"},
    "PY": {"pondicherry"},
}
BARE_DESCRIPTOR = re.compile(r"^(?:naval coastal battery|railway station|bus stop|bus stand|airport|water tank|police station|forest|unnamed (?:road|village|locality|settlement|hamlet)|unknown (?:place|village|locality|settlement|hamlet))\.?$", re.I)
REVIEW_FIELDS = ("nameReview", "hierarchyReview", "coverageReview", "structureReview")


@lru_cache(maxsize=16384)
def norm(value):
    if value is None:
        return ""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().replace("&", " and ").split())


def no_suffix(value):
    return re.sub(r"\s+(?:district|tehsil|tahsil|taluk|taluka|sub-district)$", "", norm(value))


@lru_cache(maxsize=16384)
def foreign_script(value):
    # CJK characters signal review even when an English alias is present.
    # Do NOT treat Indic, Arabic/Urdu, Tibetan or other local script as foreign.
    return any(any(tag in unicodedata.name(ch, "") for tag in
                   ("CJK", "BOPOMOFO", "HIRAGANA", "KATAKANA", "HANGUL"))
               for ch in value)


@lru_cache(maxsize=16384)
def script_info(value):
    return classify(value) if isinstance(value, str) else None


def add(flags, key, reason):
    if reason not in flags[key]:
        flags[key].append(reason)


def label_review(row, pack, state_names, scripts, fallback_counts):
    flags = {k: [] for k in REVIEW_FIELDS}
    admin = row["place_type"] == "administrative_boundary"
    for field in FIELDS:
        value = row[field]
        if not isinstance(value, str) or not value.strip():
            if field in {"name", "state"}:
                add(flags, "nameReview", "missing:" + field)
            elif not admin:
                add(flags, "coverageReview", "missing:" + field)
            continue
        label = norm(value)
        if field == "name":
            fallback = FALLBACK.fullmatch(value)
            if fallback:
                fallback_counts["existing"] += 1
                # Explicit administrative labels have been added in reviewed
                # prior releases. A disagreement requires review, not rewriting.
                if no_suffix(fallback.group(1)) != no_suffix(row["district"]):
                    add(flags, "hierarchyReview", "fallback_district_disagreement")
            elif label.startswith("administrative area:"):
                # Other reviewed administrative fallbacks may use different
                # terminology; retain but expose an informational count.
                fallback_counts["other_format"] += 1
        if GENERIC.fullmatch(value.strip()) or (field == "name" and
                (BARE_DESCRIPTOR.fullmatch(value.strip()) or not any(ch.isalpha() for ch in value))):
            add(flags, "nameReview", "generic:" + field)
        if foreign_script(value) or FOREIGN.search(value):
            add(flags, "nameReview", "possible_foreign_label:" + field)
        if (field in {"state", "district", "sub_district"} or admin) and FOREIGN_ADMIN.search(value):
            add(flags, "nameReview", "possible_foreign_admin:" + field)
        if label in BORDER_NAMES.get(pack, set()) or no_suffix(value) in BORDER_NAMES.get(pack, set()):
            add(flags, "nameReview", "previous_foreign_name_candidate:" + field)
        if label in LEGACY.get(pack, set()) or no_suffix(value) in LEGACY.get(pack, set()):
            add(flags, "nameReview", "legacy_name_candidate:" + field)
        if value != value.strip() or re.search(r"\s{2,}", value):
            add(flags, "nameReview", "whitespace:" + field)
        if any(unicodedata.category(ch) == "Cc" for ch in value):
            add(flags, "nameReview", "control_character:" + field)
        if re.search(r"https?://|www\.|\b(?:latitude|longitude|weather(?: forecast)?|pin code|postal code|google maps)\b", value, re.I):
            add(flags, "nameReview", "possible_unrelated_text:" + field)
        if re.search(r"\b\d{6}\b", value):
            add(flags, "nameReview", "possible_postal_code:" + field)
        if len(value) > 100:
            add(flags, "nameReview", "long_label:" + field)
        sc = script_info(value)
        if sc:
            scripts[sc["kind"] + ":" + field] += 1
            # Native/mixed script by itself is informational. The nationwide
            # audit must not re-flag all previously approved bilingual names.
            # Native-only values are exposed in a separate small sample/count.
            for script in sc["scripts"]:
                scripts["script:" + script] += 1
    if isinstance(row["state"], str) and norm(row["state"]) not in state_names:
        add(flags, "hierarchyReview", "state_name_differs_from_catalog")
    if row["state_code"] != f"IN-{pack}":
        add(flags, "hierarchyReview", "unexpected_state_code")
    if row["place_type"] not in SETTLEMENT_TYPES | {"administrative_boundary"}:
        add(flags, "structureReview", "unknown_place_type")
    if admin and row["admin_level"] not in {"4", "5", "6"}:
        add(flags, "hierarchyReview", "unexpected_admin_level")
    if not admin and row["admin_level"] is not None:
        add(flags, "hierarchyReview", "settlement_has_admin_level")
    return flags


def get_hits(conn, lat, lon, geoms):
    point = Point(lon, lat) if Point else None
    hits = set()
    for (gid,) in conn.execute("""SELECT id FROM place_geometry_rtree
        WHERE min_lat<=? AND max_lat>=? AND min_lng<=? AND max_lng>=?""",
        (lat, lat, lon, lon)):
        data = geoms.get(gid)
        if data is None:
            continue
        pid, ring, prepared = data
        # Prepared geometry speeds up all-pack scanning. Preserve the client's
        # ray casting convention on ring boundaries and invalid polygons.
        if prepared is None:
            inside = contains(ring, lat, lon)
        elif prepared.contains(point):
            inside = True
        elif prepared.covers(point):
            inside = contains(ring, lat, lon)
        else:
            inside = False
        if inside:
            hits.add(pid)
    return sorted(hits)


def emit(out, item):
    out.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")


def inventory(counter):
    return [{"name": label, "records": count} for label, count in sorted(counter.items(),
            key=lambda x: (-x[1], x[0]))]


def check_database(conn, pack, entry, expected_state_names, root):
    if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
    if not meta.get("pack_name"):
        raise ValueError("missing pack_name metadata")
    if (meta.get("pack_id"), meta.get("pack_version"), meta.get("schema_version")) != (
            pack, str(entry["version"]), "3"):
        raise ValueError("wrong schema, pack or version")
    records = [dict(zip(COLUMNS, raw)) for raw in conn.execute(
        "SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")]
    if not records:
        raise ValueError("empty pack")
    by_id = {r["id"]: r for r in records}
    admin_ids = {r["id"] for r in records if r["place_type"] == "administrative_boundary"}
    rtree = {r[0]: r[1:] for r in conn.execute("SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree")}
    geoms, owned = {}, Counter()
    seen_geom = set()
    geo_issues = 0
    geo_examples = []
    flags_by_kind = Counter()
    geo_path = root / "geometry-findings.jsonl"
    with geo_path.open("w", encoding="utf-8") as gf:
        for gid, pid, raw in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
            seen_geom.add(gid)
            owned[pid] += 1
            reasons = []
            if pid not in by_id:
                reasons.append("missing_geometry_owner")
            if gid not in rtree:
                reasons.append("missing_rtree")
            try:
                ring = parse_ring(raw)
                if gid in rtree:
                    lo, hi, left, right = rtree[gid]
                    if not all(lo <= y <= hi and left <= x <= right for y, x in ring):
                        reasons.append("rtree_extent_mismatch")
                    # An oversized bounding box also merits review; SQLite
                    # RTree rounds outward at float32 precision, so tolerate
                    # normal rounding while checking its approximate extent.
                    y0, y1 = min(y for y,x in ring), max(y for y,x in ring)
                    x0, x1 = min(x for y,x in ring), max(x for y,x in ring)
                    if any(abs(a-b) > 0.0001 for a,b in zip((lo,hi,left,right),(y0,y1,x0,x1))):
                        reasons.append("rtree_extent_difference")
                prepared = None
                if Polygon:
                    polygon = Polygon([(x,y) for y,x in ring])
                    if polygon.is_empty or not polygon.is_valid or polygon.area <= 0:
                        reasons.append("invalid_polygon")
                    elif pid in admin_ids:
                        prepared = prep(polygon)
                if pid in admin_ids:
                    geoms[gid] = (pid, ring, prepared)
            except (ValueError, TypeError, AttributeError) as err:
                reasons.append("malformed_geometry:"+str(err))
            if reasons:
                item = {"geometryId": gid, "placeId": pid, "reasons": reasons}
                emit(gf, item)
                geo_issues += 1
                flags_by_kind.update("geometry:"+x.split(":")[0] for x in reasons)
                if len(geo_examples) < 3:
                    geo_examples.append(item)
        for gid in sorted(set(rtree)-seen_geom):
            item={"geometryId":gid,"reasons":["orphan_rtree"]}
            emit(gf,item)
            geo_issues+=1
            flags_by_kind["geometry:orphan_rtree"] += 1
            if len(geo_examples)<3:
                geo_examples.append(item)

    categories = Counter()
    script_counts, fallback_counts = Counter(), Counter()
    hierarchy = {f: Counter() for f in ("state","district","sub_district")}
    admin_labels = defaultdict(Counter)
    groups, points = defaultdict(list), defaultdict(list)
    examples, script_examples = {}, {}
    any_flagged, priority_rows, native_rows = 0, 0, 0
    # Keep coverage-only records separate: missing polygons alone are not
    # evidence of an incorrect display name.
    with (root/"review-candidates.jsonl").open("w",encoding="utf-8") as candidates, \
         (root/"coverage-candidates.jsonl").open("w",encoding="utf-8") as coverage, \
         (root/"native-only-candidates.jsonl").open("w",encoding="utf-8") as native:
        for r in records:
            i, lat, lon = r["id"], r["latitude"], r["longitude"]
            admin = i in admin_ids
            for field, counts in hierarchy.items():
                if r[field] is not None:
                    counts[str(r[field])] += 1
            if admin:
                admin_labels[str(r["admin_level"])][str(r["name"])] += 1
            flags = label_review(r, pack, expected_state_names, script_counts, fallback_counts)
            native_fields = [f for f in FIELDS if (script_info(r[f]) or {}).get("kind") == "native-only"]
            if native_fields:
                native_rows += 1
                info = {"packId":pack,"record":r,"nativeOnlyFields":native_fields}
                emit(native,info)
                # Limit the nationwide summary, not the row evidence.
                for f in native_fields:
                    if f not in script_examples:
                        script_examples[f]=info
            if admin and not owned[i]:
                add(flags,"structureReview","administrative_record_without_geometry")
            hits = []
            if (not isinstance(lat,(int,float)) or not isinstance(lon,(int,float))
                    or not math.isfinite(lat) or not math.isfinite(lon)
                    or not (-90<=lat<=90 and -180<=lon<=180)):
                add(flags,"structureReview" if not admin else "coverageReview","invalid_or_missing_coordinate")
            else:
                hits = get_hits(conn,lat,lon,geoms)
                levels = defaultdict(set)
                for ident in hits:
                    a=by_id[ident]
                    levels[a["admin_level"]].add(norm(a["name"]))
                if not levels["4"]:
                    add(flags,"coverageReview" if admin else "hierarchyReview","outside_stored_state_polygon")
                if not admin:
                    for field,level in (("district","5"),("sub_district","6")):
                        labels=levels[level]
                        if not labels:
                            add(flags,"coverageReview","no_stored_"+field+"_polygon")
                        elif r[field] and norm(r[field]) not in labels:
                            add(flags,"hierarchyReview",field+"_polygon_disagreement")
                        if len(labels)>1:
                            add(flags,"hierarchyReview","overlapping_"+field+"_polygons")
                    points[(lat,lon)].append(i)
            if not admin and r["name"]:
                groups[(norm(r["name"]),r["place_type"],norm(r["district"]))].append(i)
            flags = {k:v for k,v in flags.items() if v}
            if flags:
                item={"packId":pack,"record":r,"flags":flags,
                      "containingAdministrativePolygons":[{"id":j,"name":by_id[j]["name"],
                         "level":by_id[j]["admin_level"]} for j in hits]}
                any_flagged += 1
                for k,reasons in flags.items():
                    categories[k] += 1
                    for reason in reasons:
                        key=k+":"+reason
                        flags_by_kind[key] += 1
                        if key not in examples:
                            examples[key]=item
                if set(flags)=={"coverageReview"}:
                    emit(coverage,item)
                else:
                    priority_rows += 1
                    emit(candidates,item)
    duplicates = 0
    coincident = 0
    with (root/"duplicate-candidates.jsonl").open("w",encoding="utf-8") as out:
        for k, ids in groups.items():
            if len(ids)>1:
                duplicates += 1
                emit(out,{"kind":"same_name_type_district","name":k[0],"placeType":k[1],
                          "district":k[2],"records":[by_id[i] for i in ids]})
        for (lat,lon),ids in points.items():
            if len(ids)>1:
                coincident += 1
                item={"kind":"coincident_settlement_coordinates","records":[by_id[i] for i in ids]}
                emit(out,item)
                examples.setdefault("coincident_settlement_coordinates",item)
    fk_count = len(conn.execute("PRAGMA foreign_key_check").fetchall())
    state_geometry = sum(1 for gid,(pid,_,_) in geoms.items() if by_id[pid]["admin_level"]=="4")
    structural = bool(geo_issues or fk_count or not state_geometry or categories["structureReview"])
    primary = categories["nameReview"] or categories["hierarchyReview"] or coincident
    disposition = ("targeted_review" if primary or structural else
                   "coverage_only" if categories["coverageReview"] else
                   "native_only_review" if native_rows else "no_actionable_flags")
    return {"packId":pack,"sourceVersion":entry["version"],"sourceSha256":entry["sha256"],
            "records":len(records),"geometryRows":len(seen_geom),"rtreeRows":len(rtree),
            "placeTypeCounts":dict(Counter(r["place_type"] for r in records)),
            "flaggedRecords":any_flagged,"priorityRecordCount":priority_rows,
            "categoryCounts":dict(categories),"reasonCounts":dict(flags_by_kind),
            "geometryFindingCount":geo_issues,"foreignKeyViolationCount":fk_count,
            "stateGeometryCount":state_geometry,"topologyChecked":Polygon is not None,
            "duplicateNameGroups":duplicates,"coincidentCoordinateGroups":coincident,
            "nativeOnlyRecordCount":native_rows,"nativeScriptCounts":dict(script_counts),"existingFallbackCounts":dict(fallback_counts),
            "hierarchyInventory":{k:inventory(v) for k,v in hierarchy.items()},
            "administrativeInventory":{k:inventory(v) for k,v in admin_labels.items()},
            "examplesByReason":examples,"geometryExamples":geo_examples,"nativeOnlyExamples":script_examples,
            "disposition":disposition,"reportDirectory":pack}


def run(release, output, config):
    if output.exists():
        raise FileExistsError("Choose a fresh screening output directory")
    manifest_path=release/"manifest.json"
    manifest_sha=sha256(manifest_path)
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    if sha256(manifest_path)!=manifest_sha:
        raise ValueError("Manifest changed while reading")
    configured={p["id"]:p for p in enabled_packs(config)}
    entries={p["id"]:p for p in manifest["packs"]}
    if manifest.get("schemaVersion")!=2 or len(entries)!=len(manifest["packs"]) or set(entries)!=set(configured):
        raise ValueError("Manifest does not match enabled India pack catalog")
    # Prevent accidental screening of only a partial catalog.
    if len(entries)!=36:
        raise ValueError(f"Expected all 36 India packs; found {len(entries)}")
    output.mkdir(parents=True)
    if Polygon is None:
        print("WARNING: Shapely unavailable; using slower client ray casting and ring checks only. Polygon topology will not be checked.",flush=True)
    summaries=[]
    errors=[]
    for index,pack in enumerate(sorted(entries),1):
        entry=entries[pack]
        print(f"[{index}/36] {pack}: verifying archive and screening every record...",flush=True)
        pack_dir=output/pack
        pack_dir.mkdir()
        try:
            archive=release/f"{pack}.db.gz"
            if archive.stat().st_size!=entry["compressedBytes"] or sha256(archive)!=entry["sha256"]:
                raise ValueError("archive checksum/size mismatch")
            with tempfile.TemporaryDirectory(prefix=f"india-screen-{pack}-") as tmp:
                raw=Path(tmp)/f"{pack}.db"
                with gzip.open(archive,"rb") as src, raw.open("wb") as dest:
                    shutil.copyfileobj(src,dest)
                if raw.stat().st_size!=entry["uncompressedBytes"]:
                    raise ValueError("uncompressed size mismatch")
                with closing(sqlite3.connect(raw.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
                    aliases={norm(configured[pack]["name"])} | STATE_ALIASES.get(pack,set())
                    item=check_database(conn,pack,entry,aliases,pack_dir)
            (pack_dir/"summary.json").write_text(json.dumps(item,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            summaries.append(item)
            print(f"  {item['records']:,} places; {item['priorityRecordCount']:,} targeted row candidates; "
                  f"{item['geometryFindingCount']} geometry flags; {item['disposition']}",flush=True)
        except Exception as ex:  # any failed pack must remain visible and block a complete result
            errors.append({"packId":pack,"errorType":type(ex).__name__,"error":str(ex)})
            print(f"  ERROR: {pack}: {ex}",flush=True)
    # Detect local manifest drift; never call a partial or inconsistent scan complete.
    if sha256(manifest_path)!=manifest_sha:
        errors.append({"packId":None,"error":"Manifest changed during screening"})
    totals=Counter()
    for item in summaries:
        totals.update(item["categoryCounts"])
    summary={"generatedUtc":datetime.now(timezone.utc).isoformat(),
             "sourceManifestSha256":manifest_sha,
             "reviewOnly":True,"databaseModified":False,"packCount":len(entries),
             "screenedPackCount":len(summaries),"complete":not errors and len(summaries)==36,
             "topologyChecked":Polygon is not None,
             "records":sum(x["records"] for x in summaries),
             "geometryRows":sum(x["geometryRows"] for x in summaries),
             "categoryTotals":dict(totals),
             "nameReviewPacks":[x["packId"] for x in summaries if x["categoryCounts"].get("nameReview",0)],
             "hierarchyReviewPacks":[x["packId"] for x in summaries if x["categoryCounts"].get("hierarchyReview",0)],
             "structureReviewPacks":[x["packId"] for x in summaries if x["categoryCounts"].get("structureReview",0) or x["geometryFindingCount"] or x["foreignKeyViolationCount"] or not x["stateGeometryCount"]],
             "targetedPacks":[x["packId"] for x in summaries if x["disposition"]=="targeted_review"],
             "coverageOnlyPacks":[x["packId"] for x in summaries if x["disposition"]=="coverage_only"],
             "nativeOnlyPacks":[x["packId"] for x in summaries if x["nativeOnlyRecordCount"]>0],
             "noActionableFlagsPacks":[x["packId"] for x in summaries if x["disposition"]=="no_actionable_flags"],
             "errors":errors,"packs":summaries,
             "note":"Screening candidates, not confirmed corrections. Native script and repeated names alone are not faults. Stored containment is not independent boundary verification. Full settlement coverage and current district inventories require external evidence."}
    (output/"india-screening-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"[DONE] {len(summaries)}/36 scanned; {len(errors)} failed; summary: {output/'india-screening-summary.json'}",flush=True)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--config",type=Path)
    args=parser.parse_args()
    result=run(args.release_dir,args.output_dir,load_config(args.config))
    if not result["complete"]:
        raise SystemExit(1)

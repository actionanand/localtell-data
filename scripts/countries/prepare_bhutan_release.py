#!/usr/bin/env python3
"""Prepare or verify Bhutan's reviewed schema-v3 production-format assets locally.

Does not publish, enable a catalog entry, modify review inputs, or extend Haa's
runtime footprint. Public distribution still requires source-use and device review.
"""
import argparse
from contextlib import closing
import datetime as dt
import gzip
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile

from audit_bangladesh_boundaries import ROOT, km2, polygons, read_india
from build_geographic_pack import bbox
from country_names import is_latin
from country_tools import gzip_deterministic, load_country, sha256
from stage_bhutan_followup import EVIDENCE_SHA, snapshot, summary
from stage_bhutan_review import INDIA_PACKS, INDIA_SHA, INPUT_SHA, SOURCE_SHA, require
from stage_bangladesh_candidate import canonical_sha
from smoke_country import lookup

REPO = "actionanand/localtell-data"
TAG = "country-bt-v1"
SOURCE_URL = "https://download.geofabrik.de/asia/bhutan/bhutan-261230.osm.pbf"
REVIEW = ROOT / "documentation/reviews"
V1_SHA = "b7a34aeeaec69b9be4fb773a67f0dc136057969ed059ab3977ee5a60fb135a3e"
V2_SHA = "298b9ff1e73b963df5261339b1294d315e8b3b4f9bfa92f7db532b8774b57796"
GAP_FILE = "bhutan-unassigned-border-area.geojson"
GAP_SHA = "4c9f673086dd396a19bd6ca3eb484062aa13563161e2a2cdbad0d95e7aeef623"
PRODUCTION_HASHES_SHA = "9638a020bd37626566fe2efdee746221c6363403bfd4ff69aee31a04ffc18ad0"
DESIGNATION = "Haa District – Unassigned Border Area (Disputed)"
POLICY = "bhutan-reviewed-promotion-v1"
REVIEW_KEYS = {"review_only", "review_inputs_sha256", "review_india_manifest_sha256",
               "review_followup_evidence_sha256"}
PRODUCTION_META = {"release_policy": POLICY, "india_manifest_sha256": INDIA_SHA,
                   "reviewed_inputs_sha256": INPUT_SHA, "followup_evidence_sha256": EVIDENCE_SHA,
                   "reviewed_report_sha256": V2_SHA, "unassigned_border_reference_sha256": GAP_SHA}
BASE_META = {"schema_version": "3", "country_code": "BT", "country_name": "Bhutan",
             "pack_type": "district", "pack_version": "1", "boundary_admin_level": "4",
             "district_codes": "", "district_admin_level": "6", "subdistrict_admin_level": "",
             "source_sha256": SOURCE_SHA,
             "naming_policy": "6ac17d061925356392cd374f5a651e50ebbbce5689947db1f7fcdabd7042bba4"}
COLUMNS = {
    "pack_meta": ("key", "value"),
    "place": ("id", "name", "place_type", "admin_level", "sub_district", "district", "state", "state_code", "latitude", "longitude"),
    "place_geometry": ("id", "place_id", "geometry"),
    "place_geometry_rtree": ("id", "min_lat", "max_lat", "min_lng", "max_lng"),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pinned(name, digest):
    data = read_json(REVIEW / name)
    require(canonical_sha(data) == digest, f"review evidence changed: {name}")
    return data


def load_review():
    from shapely.geometry import shape
    config = load_country(ROOT / "config/countries/bhutan.json", allow_draft=True)
    require(config["countryCode"] == "BT" and config["status"] == "draft"
            and not config["packs"] and not config["requiredPackIds"], "generic Bhutan build must stay disabled")
    inputs = pinned("bhutan-reviewed-inputs.json", INPUT_SHA)
    baseline = pinned("bhutan-review-report.json", V1_SHA)
    evidence = pinned("bhutan-followup-evidence.json", EVIDENCE_SHA)
    review = pinned("bhutan-followup-report.json", V2_SHA)
    gap_ref = pinned(GAP_FILE, GAP_SHA)
    require(review["status"] == "review-only; publication blocked"
            and review["districtCount"] == len(review["databases"]) == 20
            and review["settlements"] == sum(p["settlements"] for p in review["databases"].values()) == 1193
            and review["sourceSha256"] == SOURCE_SHA and review["indiaManifestSha256"] == INDIA_SHA
            and review["baselineInputsSha256"] == INPUT_SHA and review["followupEvidenceSha256"] == EVIDENCE_SHA
            and review["districtGeometryUnchanged"] and review["zeroStoredIndiaOverlap"] and review["zeroStoredDistrictOverlap"]
            and set(inputs["districts"]) == set(review["databases"]), "inconsistent pinned review")
    gap = shape(gap_ref["geometry"])
    require(gap.is_valid and gap.geom_type == "Polygon"
            and abs(km2(gap) - baseline["unassignedNationalAreaKm2Approx"]) < 1e-6
            and list(gap.bounds) == baseline["unassignedBoundsLonLat"]
            and gap_ref["properties"]["designation"] == DESIGNATION
            and evidence["nationalGap"]["officialCoveringDistrict"] == "Haa", "Haa geographic reference differs")
    return inputs, baseline, review, gap_ref, gap


def metadata(code, name, review, *, production):
    base = {**BASE_META, "pack_id": code, "pack_name": name, "boundary_code": code}
    if production:
        return {**base, **PRODUCTION_META}
    before = {**base, "review_only": "true", "review_inputs_sha256": INPUT_SHA,
              "review_india_manifest_sha256": INDIA_SHA}
    if code in review["changedPacks"]:
        before["review_followup_evidence_sha256"] = EVIDENCE_SHA
    return before


def read_db(path, code, name, review, *, production):
    """Validate actual DB; project production metadata back to pinned v2 hash."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for table, cols in COLUMNS.items():
            require(tuple(r[1] for r in db.execute(f"PRAGMA table_info({table})")) == cols,
                    f"{code}: unexpected columns in {table}")
        require(db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone() == ("ok",),
                f"{code}: RTree integrity")
        state = snapshot(db)
        meta, places, geometry, index = state
        require(dict(meta) == metadata(code, name, review, production=production),
                f"{code}: unexpected pack metadata")
        original = (sorted(metadata(code, name, review, production=False).items()), places, geometry, index)
        require(summary(original) == review["databases"][code], f"{code}: differs from reviewed v2 logical hash")
        require(all(is_latin(r[1].split(" (", 1)[0]) and r[6] == name and r[7] == code
                    and -90 <= r[-2] <= 90 and -180 <= r[-1] <= 180 for r in places),
                f"{code}: invalid name/hierarchy/point")
        for (_, _, encoded), (_, lo, hi, xlo, xhi) in zip(geometry, index):
            a, b, c, d = bbox([tuple(map(float, p.split(","))) for p in encoded.split(";")])
            require(max(a-lo, hi-b, c-xlo, xhi-d) <= 0.00003, f"{code}: overbroad RTree bounds")
    admins = [r for r in places if r[2:4] == ("administrative_boundary", "4")]
    require(len(admins) == 1 and admins[0][1] == name, f"{code}: district identity")
    extent = polygons([[tuple(map(float, p.split(","))) for p in g[2].split(";")]
                       for g in geometry if g[1] == admins[0][0]], code)
    return state, extent


def promote(source, target, code, name, review):
    before, _ = read_db(source, code, name, review, production=False)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            dst.executemany("DELETE FROM pack_meta WHERE key=?", [(k,) for k in REVIEW_KEYS])
            dst.executemany("INSERT INTO pack_meta VALUES (?,?)", sorted(PRODUCTION_META.items()))
            dst.commit()
    after, _ = read_db(target, code, name, review, production=True)
    require(before[1:] == after[1:], f"{code}: promotion changed actual place, geometry or RTree rows")


def refs(india_manifest, india_assets):
    require(sha256(india_manifest) == INDIA_SHA, "India manifest changed; new boundary review required")
    return read_india(india_manifest, india_assets, pack_codes=INDIA_PACKS)


def files(review):
    return sorted([f"{code}.db.gz" for code in review["databases"]] + ["manifest-BT.json", "provenance-BT.json"])


def checksums(directory, review):
    return "".join(f"{sha256(directory/name)}  {name}\n" for name in files(review))


def entry(code, name, order, raw, gz):
    return {"id": code, "name": name, "adminCode": code, "version": 1, "displayOrder": order,
            "downloadUrl": f"https://github.com/{REPO}/releases/download/{TAG}/{code}.db.gz",
            "sha256": sha256(gz), "compressedBytes": gz.stat().st_size, "uncompressedBytes": raw.stat().st_size}


def manifest(generated, entries):
    return {"schemaVersion": 1, "countryCode": "BT", "countryName": "Bhutan",
            "packType": "district", "generatedAt": generated, "packs": entries}


def provenance(generated, revision, review, hashes, india_refs, gap_ref):
    return {"countryCode": "BT", "sourceUrl": SOURCE_URL, "sourceSha256": SOURCE_SHA,
            "generatedAt": generated, "buildRevision": revision, "indiaManifestSha256": INDIA_SHA,
            "indiaReferences": india_refs, "releasePolicy": POLICY, "reviewedInputsSha256": INPUT_SHA,
            "followupEvidenceSha256": EVIDENCE_SHA, "reviewReportSha256": V2_SHA,
            "districtCount": 20, "settlementCount": 1193, "withheldLocalityCount": 2,
            "unassignedBorderArea": {**gap_ref["properties"], "referenceCanonicalSha256": GAP_SHA,
                                     "additionalRuntimePack": False, "lookupCoverage": False},
            "sourceAttribution": {"osm": "© OpenStreetMap contributors",
                                  "osmLicense": "https://opendatacommons.org/licenses/odbl/1-0/",
                                  "osmCopyright": "https://www.openstreetmap.org/copyright",
                                  "nlcs": "Bhutan National Land Commission Secretariat, NSDI geographic names (individual name facts and approximate Sengphu point); district/gewog reference only",
                                  "nlcsUrl": "https://nsdi.systems.gov.bt/",
                                  "distributionReview": "Confirm source-use terms before public distribution; no NLCS polygon or bulk name dataset included"},
            "reviewLogicalPackSha256": {c:p["logicalSha256"] for c,p in review["databases"].items()},
            "logicalPackSha256": hashes}


def verify_lookups(raw, india_assets, baseline, review):
    # In addition to the 33 pinned v2 cases, explicitly reject both unverified
    # source points in the Haa gap. Never infer a village in the unassigned area.
    tests = list(review["lookups"])
    for item in baseline["outsidePoints"]:
        if item.get("insideNationalGap"):
            lat, lon = item["point"]
            tests.append({"label": f"withheld Haa source {item['identity']}", "lat": lat, "lon": lon, "expectedPackId": None})
    require(len(tests) == 35, "unexpected reference lookup set")
    for t in tests:
        found = []
        for code in sorted(review["databases"]):
            r = lookup(raw / f"{code}.db", t)
            method = r.get("resolution_method")
            require(method in {"outside_pack", "polygon", "nearest_place_fallback"}, f"unknown result: {t['label']}")
            if method != "outside_pack":
                require(r.get("state_code") == code and r.get("name") not in {None, "", "None"}, f"invalid result: {t['label']}")
                if t.get("expectedName"):
                    require(r["name"] == t["expectedName"] and method == "nearest_place_fallback", "Sengphu lookup drift")
                found.append(code)
        require(found == ([t["expectedPackId"]] if t["expectedPackId"] else []), f"lookup changed: {t['label']}")
        if t["label"].startswith("former overlap "):
            code = t["label"].split("/")[-1]
            r = lookup(india_assets / f"{code}.db", t)
            require(r["resolution_method"] in {"polygon", "nearest_place_fallback"}, f"original India lookup failed: {t['label']}")
        print(f"PASS production lookup: {t['label']} -> {found or 'outside Bhutan packs'}", flush=True)


def verify_bundle(directory, india_manifest, india_assets, *, require_revision=True):
    from shapely.ops import unary_union
    inputs, baseline, review, gap_ref, gap = load_review()
    india, india_refs = refs(india_manifest, india_assets)
    require(directory.is_dir() and {p.name for p in directory.iterdir()} == set(files(review)) | {"SHA256SUMS"}
            and all(p.is_file() and not p.is_symlink() for p in directory.iterdir()), "unexpected release assets")
    require((directory/"SHA256SUMS").read_text(encoding="utf-8") == checksums(directory, review), "checksum inventory mismatch")
    actual = read_json(directory/"manifest-BT.json")
    actual_provenance = read_json(directory/"provenance-BT.json")
    generated, revision = actual.get("generatedAt"), actual_provenance.get("buildRevision")
    require(isinstance(generated, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", generated),
            "invalid generated timestamp")
    require((revision is None and not require_revision) or (isinstance(revision,str) and re.fullmatch(r"[0-9a-f]{40}", revision)),
            "missing Git build revision")
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp)
        ind = raw/"india"; ind.mkdir()
        for code in INDIA_PACKS:
            with gzip.open(india_assets/f"{code}.db.gz","rb") as src, (ind/f"{code}.db").open("wb") as dst:
                shutil.copyfileobj(src,dst)
        entries, hashes, extents = [], {}, {}
        for order,code in enumerate(sorted(review["databases"]), 1):
            name = inputs["districts"][code]["name"]
            gz, path = directory/f"{code}.db.gz", raw/f"{code}.db"
            with gzip.open(gz,"rb") as src, path.open("wb") as dst:
                shutil.copyfileobj(src,dst)
            state, extents[code] = read_db(path,code,name,review,production=True)
            hashes[code] = summary(state)["logicalSha256"]
            entries.append(entry(code,name,order,path,gz))
            print(f"PASS packaged {code}: exact reviewed content, schema-v3 and RTree", flush=True)
        independent = pinned("bhutan-production-logical-hashes.json", PRODUCTION_HASHES_SHA)
        require(independent == {"countryCode": "BT", "releasePolicy": POLICY,
                                "reviewReportSha256": V2_SHA, "logicalPackSha256": hashes},
                "production databases differ from independently reviewed logical hashes")
        require(actual == manifest(generated,entries), "manifest disagrees with verified assets")
        require(actual_provenance == provenance(generated,revision,review,hashes,india_refs,gap_ref),
                "provenance differs from reviewed inputs")
        india_union = unary_union(list(india.values()))
        for a, p in extents.items():
            require(p.intersection(india_union).area == 0, f"stored India overlap: {a}")
            for b,q in extents.items():
                if a < b:
                    require(p.intersection(q).area == 0, f"stored district overlap: {a}/{b}")
        # The reference is raw OSM geometry. Floating/serialization rounding at
        # the shared boundary can cause negligible slivers, never an extension.
        require(gap.intersection(india_union).area == 0
                and km2(gap.intersection(unary_union(list(extents.values())))) < 0.001,
                "unassigned Haa reference unexpectedly covered")
        verify_lookups(raw,ind,baseline,review)
    print("PASS: 20 production-format archives; 700 Bhutan lookup checks; 11 original India witnesses; no publication")


def prepare(candidate,india_manifest,india_assets,out,*,require_revision=True):
    inputs, _, review, gap_ref, _ = load_review()
    _, india_refs = refs(india_manifest,india_assets)
    require(not out.exists() and not out.is_relative_to(candidate), "use a new release directory")
    require(read_json(candidate/"review-report.json") == review
            and {p.name for p in candidate.glob("*.db")} == {f"{c}.db" for c in review["databases"]},
            "candidate report or database set differs from the reviewed v2")
    git = subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True,check=False)
    revision = git.stdout.strip() if git.returncode == 0 else None
    if require_revision:
        require(revision is not None, "run from the Git checkout")
        status = subprocess.run(["git","status","--porcelain"],cwd=ROOT,capture_output=True,text=True,check=True)
        require(not status.stdout.strip(), "run from a clean Git checkout")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        tmp = Path(tmp); stage = tmp/"release"; stage.mkdir()
        entries, hashes = [], {}
        for order,code in enumerate(sorted(review["databases"]),1):
            name = inputs["districts"][code]["name"]
            raw, gz = tmp/f"{code}.db", stage/f"{code}.db.gz"
            promote(candidate/f"{code}.db",raw,code,name,review)
            hashes[code] = summary(read_db(raw,code,name,review,production=True)[0])["logicalSha256"]
            gzip_deterministic(raw,gz)
            entries.append(entry(code,name,order,raw,gz))
        generated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for name,data in (("manifest-BT.json",manifest(generated,entries)),
                          ("provenance-BT.json",provenance(generated,revision,review,hashes,india_refs,gap_ref))):
            (stage/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (stage/"SHA256SUMS").write_text(checksums(stage,review),encoding="utf-8")
        verify_bundle(stage,india_manifest,india_assets,require_revision=require_revision)
        require(not out.exists(), "release output already exists")
        stage.rename(out)
    print(f"Local Bhutan production-format bundle: {out}; no release or catalog change")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--india-manifest",type=Path,required=True)
    p.add_argument("--india-assets",type=Path,required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--candidate",type=Path)
    mode.add_argument("--verify-release",type=Path)
    p.add_argument("--output",type=Path)
    a = p.parse_args()
    root = Path.home()/"localtell-osm-work/countries/bhutan"
    if a.verify_release:
        if a.output:
            p.error("--output is only for candidate promotion")
        verify_bundle(a.verify_release.resolve(),a.india_manifest,a.india_assets)
    else:
        if not a.output:
            p.error("--candidate requires --output")
        candidate,out = a.candidate.resolve(),a.output.resolve()
        if not candidate.is_relative_to(root/"inspection") or not out.is_relative_to(root/"release-test") or out==root/"release-test":
            p.error("use the Bhutan inspection directory and a new release-test subdirectory")
        prepare(candidate,a.india_manifest,a.india_assets,out)


if __name__ == "__main__":
    main()

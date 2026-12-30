#!/usr/bin/env python3
"""Verify and publish both names candidates; never modify the live catalog."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

import stage_west_india_languages as west
import stage_sanskrit_names_revision as south
from stage_tamil_pilot import read_json, require, sha256, write_json
from validate_runtime_catalog import validate_localized_names_manifest

REPO = "actionanand/localtell-data"
BASE_TAG = "cell-data-v3"


def gh(*args):
    return subprocess.check_output(["gh", *map(str, args)], text=True)


def download(tag, target, names):
    target.mkdir(parents=True, exist_ok=False)
    flags = [flag for name in names for flag in ("--pattern", name)]
    if flags:
        gh("release", "download", tag, "--repo", REPO, "--dir", target, *flags)


def live_catalog():
    return json.loads(gh("api", f"repos/{REPO}/contents/catalog/localized-names/IN.json?ref=master",
                         "-H", "Accept: application/vnd.github.raw+json"))


def identity(entry):
    return entry["packId"], entry["language"]


def tag_of(entry):
    return entry["downloadUrl"].split("/")[-2]


def check_assets(directory, entries):
    for entry in entries:
        path = directory / west.filename(entry)
        require(path.stat().st_size == entry["compressedBytes"] and sha256(path) == entry["sha256"],
                f"Archive size/digest mismatch: {path}")


def combined_manifest(base, prior, western, revised):
    for document, count in ((prior, 14), (western, 24), (revised, 14)):
        require(validate_localized_names_manifest(document, "IN", base) == count,
                "Unexpected manifest inventory")
    old = {identity(e): e for e in prior["packs"]}
    added = {identity(e): e for e in western["packs"]}
    newer = {identity(e): e for e in revised["packs"]}
    expected = {(code, lang) for code in west.PACKS for lang in west.LANGUAGES}
    require(set(added) - set(old) == expected and set(newer) == set(old)
            and all(added.get(k) == e for k, e in old.items()), "Western candidate changed existing offers")
    for key, entry in newer.items():
        previous = old[key]
        if key[1] == "ta":
            require(entry == previous, "Existing Tamil offer changed")
        else:
            require(entry["version"] == previous["version"] + 1 and tag_of(entry) == south.RELEASE_TAG,
                    "Expected all seven Sanskrit offers to be revised")
    new_entries = [e for e in western["packs"] if identity(e) in expected]
    require(all(e["version"] == 1 and tag_of(e) == west.RELEASE_TAG for e in new_entries),
            "Unexpected western asset version or release")
    result = {**prior, "packs": [newer[identity(e)] for e in prior["packs"]] + new_entries}
    require(validate_localized_names_manifest(result, "IN", base) == 24, "Invalid combined catalog")
    return result


def release_info(tag):
    tags = gh("api", f"repos/{REPO}/releases?per_page=100", "--paginate", "--jq", ".[].tag_name")
    if tag not in tags.splitlines():
        return None
    return json.loads(gh("release", "view", tag, "--repo", REPO, "--json", "isDraft,assets"))


def prepare_release(tag, entries, source, output, title):
    expected = {west.filename(e): e for e in entries}
    require(len(expected) == len(entries), "Duplicate filenames")
    check_assets(source, entries)
    info = release_info(tag)
    if info is None:
        gh("release", "create", tag, "--repo", REPO, "--target", "master",
           "--draft", "--latest=false", "--title", title, "--notes",
           "Complete Tamil/Sanskrit-script locality display names or Sanskrit spelling revisions. "
           "Includes reviewed and generated transliterations, not certified official spellings. "
           "Based on OpenStreetMap data, © OpenStreetMap contributors, ODbL 1.0. "
           "Exact geographic archive versions and SHA-256 are required; base data unchanged.")
        info = release_info(tag)
    require(info is not None, "Release unavailable after creation")
    present = {a["name"] for a in info["assets"]}
    require(present <= set(expected), f"Unexpected assets in {tag}; inspect manually")
    if present:
        download(tag, output / (tag + "-existing"), sorted(present))
        check_assets(output / (tag + "-existing"), [expected[n] for n in present])
    missing = sorted(set(expected) - present)
    require(not missing or info["isDraft"], f"Published release {tag} is incomplete; inspect manually")
    if missing:
        gh("release", "upload", tag, "--repo", REPO, *[source / n for n in missing])
    info = release_info(tag)
    require(info is not None and {a["name"] for a in info["assets"]} == set(expected),
            f"Release inventory differs: {tag}")
    download(tag, output / (tag + "-verified"), sorted(expected))
    check_assets(output / (tag + "-verified"), entries)
    print(f"PASS: {tag} contains {len(entries)} checksum-verified assets", flush=True)


def check_live(prior, output):
    require(live_catalog() == prior, "Live localized names catalog changed; stop")
    download(BASE_TAG, output, ["manifest.json"])
    require(sha256(output / "manifest.json") == west.BASE_SHA, "Live geography manifest changed; stop")


def publish(prior_path, western_dir, southern_dir, output):
    require(not output.exists(), "Choose a fresh publication directory")
    require(sha256(prior_path) == west.PRIOR_SHA, "Prior catalog differs from reviewed catalog")
    prior = read_json(prior_path)
    output.mkdir(parents=True)
    require(live_catalog() == prior, "Live localized names catalog changed; stop")
    base_dir = output / "base"
    codes = sorted(set(west.PACKS) | set(south.PACKS))
    download(BASE_TAG, base_dir, ["manifest.json", *[f"{c}.db.gz" for c in codes]])
    shutil.copyfile(prior_path, base_dir / "IN.json")
    base = read_json(base_dir / "manifest.json")
    require(sha256(base_dir / "manifest.json") == west.BASE_SHA, "Live geography manifest changed")
    for tag in ("localized-names-in-v1", "localized-names-in-v2"):
        entries = [e for e in prior["packs"] if tag_of(e) == tag]
        require(len(entries) == 7, "Unexpected previous release inventory")
        download(tag, output / tag, [west.filename(e) for e in entries])
        check_assets(output / tag, entries)
    wr = west.verify(base_dir, western_dir)
    sr = south.verify(base_dir, output / "localized-names-in-v2", southern_dir)
    require(wr["totalPlacesPerLanguage"] == 39954 and wr["totalFieldsPerLanguage"] == 158735
            and sr["totalPlaces"] == 111061 and sr["totalFields"] == 443953
            and sr["changedFields"] == 36280, "Reviewed inventory differs")
    combined = combined_manifest(base, prior, read_json(western_dir / "IN.json"),
                                 read_json(southern_dir / "IN.json"))
    groups = [(west.RELEASE_TAG, western_dir, 10, "Western India and Andaman Tamil and Sanskrit names"),
              (south.RELEASE_TAG, southern_dir, 7, "Southern India Sanskrit spelling revisions v2")]
    for tag, source, count, title in groups:
        entries = [e for e in combined["packs"] if tag_of(e) == tag]
        require(len(entries) == count, "Unexpected new asset inventory")
        prepare_release(tag, entries, source, output, title)
    check_live(prior, output / "base-pre-publish")
    for tag, _, _, _ in groups:
        info = release_info(tag)
        require(info is not None, "Release disappeared")
        if info["isDraft"]:
            gh("release", "edit", tag, "--repo", REPO, "--draft=false", "--latest=false")
        require(release_info(tag)["isDraft"] is False, f"Release remains a draft: {tag}")
    # Re-download all assets referenced by the final catalog, including prior Tamil.
    for tag in sorted({tag_of(e) for e in combined["packs"]}):
        entries = [e for e in combined["packs"] if tag_of(e) == tag]
        target = output / (tag + "-published")
        require(release_info(tag)["isDraft"] is False, f"Release not public: {tag}")
        download(tag, target, [west.filename(e) for e in entries])
        check_assets(target, entries)
    # Verify actual live base archives again, not merely the manifest.
    after = output / "base-after"
    download(BASE_TAG, after, ["manifest.json", *[f"{c}.db.gz" for c in codes]])
    require(sha256(after / "manifest.json") == west.BASE_SHA, "Live geography manifest changed")
    for item in base["packs"]:
        if item["id"] in codes:
            path = after / (item["id"] + ".db.gz")
            require(path.stat().st_size == item["compressedBytes"] and sha256(path) == item["sha256"],
                    f"Live base changed: {item['id']}")
    require(live_catalog() == prior, "Live localized names catalog changed; stop")
    write_json(output / "IN.json", combined)
    receipt = {
        "baseManifestSha256": west.BASE_SHA,
        "priorNamesManifestSha256": west.PRIOR_SHA,
        "candidateNamesManifestSha256": sha256(output / "IN.json"),
        "verifiedNewArchives": 17, "verifiedCombinedArchives": 24,
        "placesPerLanguage": 151015, "fieldsPerLanguage": 602688,
        "southernSanskritCorrectedFields": sr["changedFields"],
        "missingPlaces": 0, "missingFields": 0,
        "releaseTags": [west.RELEASE_TAG, south.RELEASE_TAG],
        "allLiveNamesArchivesVerified": True, "catalogPublished": False,
    }
    write_json(output / "publication-receipt.json", receipt)
    print(json.dumps(receipt, indent=2), flush=True)
    print("PASS: all 24 names assets verified; deploy only the receipt-bound IN.json", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-catalog", required=True, type=Path)
    parser.add_argument("--western-candidate", required=True, type=Path)
    parser.add_argument("--southern-candidate", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--publish", required=True, action="store_true")
    args = parser.parse_args()
    publish(args.prior_catalog, args.western_candidate, args.southern_candidate, args.output_dir)


if __name__ == "__main__":
    main()

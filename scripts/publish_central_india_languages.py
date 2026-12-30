#!/usr/bin/env python3
"""Publish verified Central India names archives; never change the live catalog."""
import argparse
import json
from pathlib import Path
import shutil

import stage_central_india_languages as central
from stage_tamil_pilot import read_json, require, sha256, write_json
from publish_west_and_revised_sanskrit import (
    BASE_TAG, download, live_catalog, tag_of, check_assets,
    prepare_release, release_info, gh,
)


def check_live(prior, output):
    require(live_catalog() == prior, "Live localized names catalog changed; stop")
    download(BASE_TAG, output, ["manifest.json"])
    require(sha256(output / "manifest.json") == central.BASE_SHA,
            "Live geography manifest changed; stop")


def verify_groups(document, output, require_public=True):
    for tag in sorted({tag_of(e) for e in document["packs"]}):
        entries = [e for e in document["packs"] if tag_of(e) == tag]
        info = release_info(tag)
        require(info is not None and (not require_public or not info["isDraft"]),
                f"Release is missing or not public: {tag}")
        target = output / tag
        download(tag, target, [central.filename(e) for e in entries])
        check_assets(target, entries)


def receipt(review, candidate):
    require(sha256(candidate) == review["candidateNamesManifestSha256"],
            "Candidate catalog changed after verification")
    require(review["totalPlacesPerLanguage"] == 56944 and
            review["totalFieldsPerLanguage"] == 227765 and
            review["missingPlaces"] == review["missingFields"] == 0 and
            review["existingOffersUnchanged"] is True and
            review["baseDatabasesModified"] is False, "Unexpected review inventory")
    return {
        "baseManifestSha256": central.BASE_SHA,
        "priorNamesManifestSha256": central.PRIOR_SHA,
        "candidateNamesManifestSha256": sha256(candidate),
        "verifiedNewArchives": 8,
        "verifiedCombinedArchives": 32,
        "newPlacesPerLanguage": 56944, "newFieldsPerLanguage": 227765,
        "placesPerLanguage": 207959, "fieldsPerLanguage": 830453,
        "missingPlaces": 0, "missingFields": 0,
        "releaseTag": central.RELEASE_TAG,
        "allLiveNamesArchivesVerified": True,
        "catalogPublished": False,
    }


def publish(base_dir, candidate, output):
    require(not output.exists(), "Choose a fresh publication directory")
    _, _, prior = central.inputs(base_dir)
    require(live_catalog() == prior, "Live localized names catalog changed; stop")
    output.mkdir(parents=True)
    # Fresh geographic inputs, rather than trusting the local source cache.
    fresh = output / "base-before"
    wanted = ["manifest.json", *[c + ".db.gz" for c in central.PACKS]]
    download(BASE_TAG, fresh, wanted)
    shutil.copyfile(base_dir / "IN.json", fresh / "IN.json")
    review = central.verify(fresh, candidate)
    combined = read_json(candidate / "IN.json")
    result = receipt(review, candidate / "IN.json")
    # Verify existing public assets before making a new release.
    verify_groups(prior, output / "prior")
    entries = combined["packs"][24:]
    require(len(entries) == 8 and all(tag_of(e) == central.RELEASE_TAG for e in entries),
            "Unexpected new release inventory")
    prepare_release(central.RELEASE_TAG, entries, candidate, output,
                    "Central India Tamil and Sanskrit locality names")
    check_live(prior, output / "base-pre-publish")
    info = release_info(central.RELEASE_TAG)
    require(info is not None, "Release disappeared")
    if info["isDraft"]:
        gh("release", "edit", central.RELEASE_TAG,
           "--repo", "actionanand/localtell-data", "--draft=false", "--latest=false")
    # Re-download every referenced names archive from its public release.
    verify_groups(combined, output / "published")
    after = output / "base-after"
    download(BASE_TAG, after, wanted)
    require(sha256(after / "manifest.json") == central.BASE_SHA,
            "Live geography manifest changed")
    manifest = read_json(after / "manifest.json")
    for e in manifest["packs"]:
        if e["id"] in central.PACKS:
            path = after / (e["id"] + ".db.gz")
            require(path.stat().st_size == e["compressedBytes"] and sha256(path) == e["sha256"],
                    f"Live geographic archive changed: {e['id']}")
    require(live_catalog() == prior, "Live localized names catalog changed; stop")
    require(sha256(candidate / "IN.json") == result["candidateNamesManifestSha256"],
            "Candidate catalog changed after verification")
    shutil.copyfile(candidate / "IN.json", output / "IN.json")
    require(sha256(output / "IN.json") == result["candidateNamesManifestSha256"],
            "Publication catalog digest differs")
    write_json(output / "publication-receipt.json", result)
    print(json.dumps(result, indent=2), flush=True)
    print("PASS: all 32 live names archives verified; catalog update is separate", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir", required=True, type=Path)
    p.add_argument("--candidate-dir", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--publish", required=True, action="store_true")
    a = p.parse_args()
    publish(a.base_dir, a.candidate_dir, a.output_dir)


if __name__ == "__main__":
    main()

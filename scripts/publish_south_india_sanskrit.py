#!/usr/bin/env python3
"""Publish verified Sanskrit assets only; never change geographic or Tamil data."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import stage_south_india_sanskrit as sa
from stage_tamil_pilot import read_json, require, sha256, write_json

REPO = "actionanand/localtell-data"
BASE_TAG = "cell-data-v3"
TAMIL_TAG = "localized-names-in-v1"


def gh(*args):
    return subprocess.check_output(["gh", *map(str, args)], text=True)


def download(tag, target, filenames):
    target.mkdir(parents=True, exist_ok=False)
    flags = [flag for name in filenames for flag in ("--pattern", name)]
    gh("release", "download", tag, "--repo", REPO, "--dir", target, *flags)


def check_files(directory, expected):
    for name, digest in expected.items():
        require(sha256(directory / name) == digest, f"Archive mismatch: {name}")


def live_catalog():
    return json.loads(gh("api", f"repos/{REPO}/contents/catalog/localized-names/IN.json?ref=master",
                         "-H", "Accept: application/vnd.github.raw+json"))


def release_exists(tag):
    tags = gh("api", f"repos/{REPO}/releases?per_page=100", "--paginate", "--jq", ".[].tag_name")
    return tag in tags.splitlines()


def publish(base, prior, candidate, output):
    # Production verification deliberately does not accept --snapshot-review.
    review = sa.verify(base, prior, candidate)
    require(not review["snapshotReview"], "Reconstructed reference cannot be published")
    old = read_json(prior)
    combined = read_json(candidate / "IN.json")
    _, bases, _, _ = sa.inputs(base, prior)
    require(live_catalog() == old, "Live catalog changed; stop")
    base_assets = {"manifest.json": sa.LIVE_MANIFEST_SHA,
                   **{f"{c}.db.gz": bases[c]["sha256"] for c in sa.PACKS}}
    tamil_assets = {Path(e["downloadUrl"]).name: e["sha256"] for e in old["packs"]}
    assets = {sa.filename(e): e["sha256"] for e in combined["packs"] if e["language"] == "sa"}
    require(len(assets) == len(tamil_assets) == 7, "Expected seven assets in each language")
    require(not output.exists(), "Choose a fresh publication directory")
    check_files(candidate, assets)
    output.mkdir(parents=True)
    download(BASE_TAG, output / "base-before", base_assets)
    check_files(output / "base-before", base_assets)
    download(TAMIL_TAG, output / "tamil-before", tamil_assets)
    check_files(output / "tamil-before", tamil_assets)
    if not release_exists(sa.RELEASE_TAG):
        gh("release", "create", sa.RELEASE_TAG, "--repo", REPO, "--target", "master",
           "--draft", "--latest=false", "--title", "Southern India Sanskrit names v1",
           "--notes", "Complete Sanskrit-script display names for seven South Indian State/UT "
           "packs. Includes source-backed names, reviewed spellings and generated phonetic "
           "transliterations; not certified official spellings. Based on OpenStreetMap data, "
           "© OpenStreetMap contributors, ODbL 1.0. Each names archive depends on the exact base "
           "version and SHA-256. Existing Tamil and geographic data are unchanged.",
           *[candidate / name for name in assets])
    info = json.loads(gh("release", "view", sa.RELEASE_TAG, "--repo", REPO,
                         "--json", "isDraft,assets"))
    require({a["name"] for a in info["assets"]} == set(assets), "Release inventory differs; inspect manually")
    download(sa.RELEASE_TAG, output / "names-before", assets)
    check_files(output / "names-before", assets)
    # Fail safely if any shared asset changes while the draft is being prepared.
    download(BASE_TAG, output / "base-pre-publish", base_assets)
    check_files(output / "base-pre-publish", base_assets)
    require(live_catalog() == old, "Live catalog changed; stop")
    if info["isDraft"]:
        gh("release", "edit", sa.RELEASE_TAG, "--repo", REPO, "--draft=false", "--latest=false")
    download(sa.RELEASE_TAG, output / "names-published", assets)
    check_files(output / "names-published", assets)
    download(BASE_TAG, output / "base-after", base_assets)
    check_files(output / "base-after", base_assets)
    download(TAMIL_TAG, output / "tamil-after", tamil_assets)
    check_files(output / "tamil-after", tamil_assets)
    require(live_catalog() == old, "Live catalog changed; do not deploy candidate")
    shutil.copyfile(candidate / "IN.json", output / "IN.json")
    receipt = {
        "repository": REPO, "namesReleaseTag": sa.RELEASE_TAG,
        "baseManifestSha256": sa.LIVE_MANIFEST_SHA,
        "priorTamilCatalogSha256": sha256(prior),
        "candidateNamesManifestSha256": sha256(output / "IN.json"),
        "verifiedNamesAssets": assets, "verifiedUnchangedTamilAssets": tamil_assets,
        "verifiedUnchangedBaseAssets": base_assets,
        "totalPlaces": review["totalPlaces"], "totalLocalizedFields": review["totalLocalizedFields"],
        "missingPlaces": 0, "missingFields": 0,
        "allSevenNamesArchivesVerified": True,
        "catalogPublished": False,
    }
    write_json(output / "publication-receipt.json", receipt)
    print(json.dumps(receipt, indent=2), flush=True)
    print("PASS: Sanskrit release archives verified; catalog is not changed. "
          "Publish only the receipt-bound IN.json.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir", type=Path, required=True)
    p.add_argument("--tamil-catalog", type=Path, required=True)
    p.add_argument("--candidate-dir", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--publish", action="store_true", required=True)
    a = p.parse_args()
    publish(a.base_dir, a.tamil_catalog, a.candidate_dir, a.output_dir)


if __name__ == "__main__":
    main()

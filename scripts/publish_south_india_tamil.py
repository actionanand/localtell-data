#!/usr/bin/env python3
"""Verify and publish the first seven Tamil names assets and reviewed TN v8.

Never edits the Git catalog; commit IN.json only after this script succeeds.
Requires authenticated gh, and the independently staged local candidate.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import stage_tamil_pilot as pilot
import stage_south_india_tamil as south

REPO = "actionanand/localtell-data"
BASE_TAG = "cell-data-v3"
NAMES_TAG = pilot.RELEASE
EMPTY = {"schemaVersion": 1, "countryCode": "IN", "packs": []}


def gh(*args):
    return subprocess.check_output(["gh", *map(str, args)], text=True)


def download(tag, target, filenames):
    target.mkdir(parents=True, exist_ok=False)
    flags = [flag for name in filenames for flag in ("--pattern", name)]
    gh("release", "download", tag, "--repo", REPO, "--dir", target, *flags)


def check_files(directory, expected):
    for name, digest in expected.items():
        pilot.require(pilot.sha256(directory / name) == digest, f"Archive mismatch: {name}")


def live_catalog():
    return json.loads(gh("api", f"repos/{REPO}/contents/catalog/localized-names/IN.json?ref=master",
                         "-H", "Accept: application/vnd.github.raw+json"))


def release_exists(tag):
    # List matching refs through the release API; a failed request is not absence.
    releases = gh("api", f"repos/{REPO}/releases?per_page=100", "--paginate", "--jq", ".[].tag_name")
    return tag in releases.splitlines()


def upload_base(candidate, filenames):
    for name in filenames:
        gh("release", "upload", BASE_TAG, candidate / name, "--repo", REPO, "--clobber")


def publish(base, prior, candidate, output):
    south.verify(base, prior, candidate)
    names = pilot.read_json(candidate / "IN.json")
    manifest = pilot.read_json(candidate / "manifest.json")
    current = pilot.read_json(base / "manifest.json")
    old = {p["id"]: p for p in current["packs"]}
    new = {p["id"]: p for p in manifest["packs"]}
    expected_old = {"manifest.json": pilot.sha256(base / "manifest.json"), "TN.db.gz": old["TN"]["sha256"]}
    expected_new = {"manifest.json": pilot.sha256(candidate / "manifest.json"), "TN.db.gz": new["TN"]["sha256"]}
    unchanged_bases = {f"{p['packId']}.db.gz": old[p["packId"]]["sha256"] for p in names["packs"] if p["packId"] != "TN"}
    assets = {Path(p["downloadUrl"]).name: p["sha256"] for p in names["packs"]}
    pilot.require(len(assets) == 7, "Expected seven immutable Tamil archives")
    check_files(candidate, expected_new | assets)
    pilot.require(not output.exists(), "Choose a fresh publication directory")
    pilot.require(live_catalog() == EMPTY, "Live names catalog is already populated; stop")
    output.mkdir(parents=True, exist_ok=False)
    download(BASE_TAG, output / "unchanged-bases", unchanged_bases)
    check_files(output / "unchanged-bases", unchanged_bases)
    before = output / "before"
    download(BASE_TAG, before, expected_old)
    hashes = {name: pilot.sha256(before / name) for name in expected_old}
    pilot.require(hashes in (expected_old, expected_new), "Live TN/base manifest changed; stop")
    if hashes == expected_old:
        shutil.copytree(before, output / "backup")
    # If retrying after an already successful base publication, the pinned
    # original local pair remains a verified backup.
    else:
        backup = output / "backup"
        backup.mkdir()
        for f in expected_old:
            shutil.copyfile(base / f, backup / f)
    check_files(output / "backup", expected_old)
    if not release_exists(NAMES_TAG):
        # Create as a draft, upload all assets, verify them before publication.
        gh("release", "create", NAMES_TAG, "--repo", REPO, "--target", "master",
           "--draft", "--latest=false", "--title", "Southern India Tamil names v1",
           "--notes", "Tamil display names for seven South Indian State/UT packs. "
           "Complete nonblank display field coverage; source-backed names, reviewed spellings, "
           "and generated phonetic transliterations. Generated names are not certified official spellings. "
           "Based on OpenStreetMap data, © OpenStreetMap contributors, ODbL 1.0. "
           "Each names archive requires its exact geographic base version and SHA-256.",
           *[candidate / name for name in assets])
    # Existing tag allowed only for exact complete retry. No names --clobber.
    info = json.loads(gh("release", "view", NAMES_TAG, "--repo", REPO, "--json", "isDraft,assets"))
    pilot.require({a["name"] for a in info["assets"]} == set(assets), "Names release inventory differs; inspect manually")
    download(NAMES_TAG, output / "names-before", assets)
    check_files(output / "names-before", assets)
    if info["isDraft"]:
        gh("release", "edit", NAMES_TAG, "--repo", REPO, "--draft=false", "--latest=false")
    download(NAMES_TAG, output / "names-published", assets)
    check_files(output / "names-published", assets)
    print("PASS: Seven published immutable Tamil names archives verified", flush=True)
    # Check the live pair again immediately before writing to shared release.
    download(BASE_TAG, output / "pre-upload", expected_old)
    check_files(output / "pre-upload", hashes)
    pilot.require(live_catalog() == EMPTY, "Live names catalog changed; stop")
    if hashes == expected_old:
        try:
            upload_base(candidate, ("TN.db.gz",))
            download(BASE_TAG, output / "tn-uploaded", ("TN.db.gz",))
            check_files(output / "tn-uploaded", {"TN.db.gz": expected_new["TN.db.gz"]})
            upload_base(candidate, ("manifest.json",))
            download(BASE_TAG, output / "after", expected_new)
            check_files(output / "after", expected_new)
        except (Exception, KeyboardInterrupt):
            print("TN publication incomplete; restoring verified predecessor", flush=True)
            upload_base(output / "backup", ("TN.db.gz", "manifest.json"))
            download(BASE_TAG, output / "restored", expected_old)
            check_files(output / "restored", expected_old)
            print("PASS: Previous TN release restored; Tamil catalog not changed", flush=True)
            raise
    else:
        download(BASE_TAG, output / "after", expected_new)
        check_files(output / "after", expected_new)
    pilot.require(live_catalog() == EMPTY, "Live catalog changed during publication; inspect before commit")
    receipt = {
        "repository": REPO, "namesReleaseTag": NAMES_TAG,
        "baseManifestSha256": expected_new["manifest.json"],
        "previousBaseManifestSha256": expected_old["manifest.json"],
        "candidateNamesManifestSha256": pilot.sha256(candidate / "IN.json"),
        "verifiedNamesAssets": assets, "baseTNVersion": new["TN"]["version"],
        "allSevenNamesArchivesVerified": True, "allSevenCompatibleBaseArchivesVerified": True, "catalogPublished": False,
        "backupDirectory": str(output / "backup"),
    }
    shutil.copyfile(candidate / "IN.json", output / "IN.json")
    pilot.write_json(output / "publication-receipt.json", receipt)
    print(json.dumps(receipt, indent=2), flush=True)
    print("PASS: Release archives ready. Publish only the verified IN.json to the master catalog.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir", type=Path, required=True)
    p.add_argument("--prior-candidate-dir", type=Path, required=True)
    p.add_argument("--candidate-dir", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--publish", action="store_true", required=True)
    a = p.parse_args()
    publish(a.base_dir, a.prior_candidate_dir, a.candidate_dir, a.output_dir)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Check the India name catalog handoff against a fresh live snapshot without publishing."""
import argparse
from pathlib import Path

import stage_east_india_languages as east
from stage_tamil_pilot import read_json, require, sha256
from validate_runtime_catalog import validate_localized_names_manifest


def offers(catalog):
    return {(entry["packId"], entry["language"]): entry for entry in catalog["packs"]}


def check_handoff(base_path, live_path, directory, *, revisions=None, language="sa", after_sanskrit=None):
    """Accept only the exact parent and authorized Sanskrit, Tamil, or Eastern delta."""
    require(language in {"ta", "sa"} and (not revisions or (language == "sa" and after_sanskrit is None)), "Invalid handoff mode")
    base, live = read_json(base_path), read_json(live_path)
    result_path, review_path = directory / "IN.json", directory / "review.json"
    proposed, review = read_json(result_path), read_json(review_path)
    validate_localized_names_manifest(live, "IN", base)
    validate_localized_names_manifest(proposed, "IN", base)
    require(sha256(base_path) == review["baseManifestSha256"], "Geographic manifest drift")
    candidate_hash = "candidateNamesManifestSha256" if revisions else "candidateCatalogSha256"
    require(sha256(result_path) == review[candidate_hash], "Catalog differs from its review")
    require(review["reviewOnly"] is True and review["published"] is False, "Expected a review candidate")
    before, after = offers(live), offers(proposed)
    require(set(before) <= set(after), "Candidate drops live offers")
    require({k: v for k, v in live.items() if k != "packs"} ==
            {k: v for k, v in proposed.items() if k != "packs"}, "Catalog metadata drift")
    updates = {key for key in before if before[key] != after[key]}
    additions = set(after) - set(before)
    if revisions is None:
        require(sha256(live_path) == review["priorCatalogSha256"],
                f"Stale {language} revision parent; the live catalog changed")
        require(review.get("language", "sa") == language, "Revision language differs")
        if language == "ta":
            require(after_sanskrit is not None, "Tamil handoff requires the reviewed Sanskrit parent")
            parent_path = after_sanskrit / "IN.json"
            parent_review = read_json(after_sanskrit / "review.json")
            require(sha256(live_path) == sha256(parent_path) == parent_review["candidateCatalogSha256"]
                    and parent_review["baseManifestSha256"] == review["baseManifestSha256"]
                    and parent_review.get("language", "sa") == "sa"
                    and parent_review["candidateReleaseTag"] != review["candidateReleaseTag"],
                    "Tamil handoff must follow the reviewed Sanskrit revision")
        else:
            require(after_sanskrit is None, "Unexpected Sanskrit predecessor")
        expected = {p["packId"] for p in review["packs"] if p["candidateNamesVersion"] != p["previousNamesVersion"]}
        require(not additions and updates == {(code, language) for code in expected},
                f"Unexpected {language} revision delta")
        for key in updates:
            old, new = before[key], after[key]
            require(new["version"] == old["version"] + 1 and new["sha256"] != old["sha256"],
                    f"Invalid {language} revision: {key}")
    else:
        revision_path = revisions / "IN.json"
        require(sha256(live_path) == sha256(revision_path) == review["priorNamesManifestSha256"],
                "Stale Eastern catalog or Sanskrit revisions have yet to go live")
        revision_review = read_json(revisions / "review.json")
        require(sha256(revision_path) == revision_review["candidateCatalogSha256"]
                and revision_review["baseManifestSha256"] == review["baseManifestSha256"]
                and revision_review["candidateReleaseTag"] != review["releaseTag"],
                "Eastern handoff must follow the reviewed Sanskrit revision")
        if "tamilCorrectionEvidenceSha256" in review:
            require(revision_review.get("language") == "ta" and
                    revision_review.get("correctionEvidenceSha256") == review["tamilCorrectionEvidenceSha256"],
                    "Eastern handoff must follow the reviewed Tamil revision")
        require(not updates and additions == {(code, lang) for code in east.PACKS for lang in east.LANGUAGES},
                "Eastern handoff must preserve all prior offers and add only the eight Eastern offers")
        require(all(after[key]["version"] == 1 for key in additions), "Unexpected initial Eastern version")
    entries = [after[key] for key in sorted(updates | additions)]
    staged = {path.name: path for path in directory.glob("*.db.gz")}
    require(set(staged) == {entry["downloadUrl"].rsplit("/", 1)[-1] for entry in entries},
            "Staged archive inventory differs from the catalog delta")
    for entry in entries:
        path = staged[entry["downloadUrl"].rsplit("/", 1)[-1]]
        require(path.stat().st_size == entry["compressedBytes"] and sha256(path) == entry["sha256"],
                f"Changed staged archive: {path.name}")
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-manifest", type=Path, required=True)
    parser.add_argument("--live-catalog", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--after-revisions", type=Path,
                        help="reviewed final revision directory, required for the Eastern handoff")
    parser.add_argument("--language", choices=("sa", "ta"), default="sa",
                        help="Language of a revision (not used for Eastern additions)")
    parser.add_argument("--after-sanskrit", type=Path,
                        help="reviewed Sanskrit revision directory, required for Tamil revisions")
    args = parser.parse_args()
    entries = check_handoff(args.base_manifest, args.live_catalog, args.candidate,
                            revisions=args.after_revisions, language=args.language, after_sanskrit=args.after_sanskrit)
    print(f"PASS: exact live parent and {len(entries)} authorized offers. No publication.")


if __name__ == "__main__":
    main()

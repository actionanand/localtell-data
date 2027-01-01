#!/usr/bin/env python3
"""Export pinned Myanmar source evidence; never builds or publishes a map."""
import argparse
from collections import Counter
import gzip
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / "config/countries/myanmar.json"

def require_draft(config):
    if (config.get("countryCode") != "MM" or config.get("status") != "draft"
            or config.get("strictGeometry") is not True
            or config.get("packs") != [] or config.get("requiredPackIds") != []):
        raise ValueError("Myanmar export requires a strict discovery-only config")

def require_digest(expected, actual):
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or expected != actual:
        raise ValueError("source differs from requested SHA-256")

def write_review(path, config, digest, source_bytes, features, skipped, mode):
    counts = Counter(f.get("admin_level") or f.get("place_type") or "unknown" for f in features)
    payload = {
        "status": "review-only; publication blocked",
        "countryCode": "MM",
        "mode": mode,
        "sourceSha256": digest,
        "sourceBytes": source_bytes,
        "sourceUrl": config["source"]["url"],
        "skippedRelations": skipped,
        "featureCounts": dict(sorted(counts.items())),
        "features": features,
    }
    with path.open("xb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        import io
        with io.TextIOWrapper(compressed, encoding="utf-8") as out:
            json.dump(payload, out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(f"Wrote {path.name}: {len(features)} features", flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-sha256", required=True)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    from country_tools import load_country, verified_source
    from country_progress import reporter
    from build_country_geographic_pack import collect_country_features

    config = load_country(CONFIG, allow_draft=True)
    require_draft(config)
    source, digest = verified_source(config, progress=True)
    require_digest(args.source_sha256, digest)
    args.output.mkdir(parents=True, exist_ok=False)
    progress = reporter(config)
    # Discovery includes unnamed administrative objects and country-level
    # relations, which are excluded from the normal place collection.
    features, skipped = collect_country_features(source, progress=progress, config=config, discovery=True)
    write_review(args.output / "myanmar-administrative-review.json.gz", config, digest,
                 source.stat().st_size, features, skipped, "administrative")
    del features
    # Use the exact strict country collector, retaining named settlement
    # candidates, their source-name alternatives and geometry issue flags.
    features, skipped = collect_country_features(source, progress=progress, config=config)
    write_review(args.output / "myanmar-geographic-review.json.gz", config, digest,
                 source.stat().st_size, features, skipped, "geographic")
    print("Review-only export complete; no production maps or catalog changes.", flush=True)

if __name__ == "__main__":
    main()

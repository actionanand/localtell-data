#!/usr/bin/env python3
"""Run explicitly curated coordinates against the existing schema-v3 lookup."""
import argparse
import subprocess
import sys
from pathlib import Path

from country_progress import reporter
from country_tools import enabled, load_country, paths


def verify_tests(config):
    tests = config.get("coordinateTests", [])
    expected = {p["id"] for p in enabled(config)}
    seen = set()
    outside = 0
    for test in tests:
        if not (-90 <= test["lat"] <= 90 and -180 <= test["lon"] <= 180):
            raise ValueError("invalid smoke coordinate")
        pack_id = test["expectedPackId"]
        if pack_id is None:
            outside += 1
        elif pack_id not in expected:
            raise ValueError("smoke test references unconfigured pack")
        else:
            seen.add(pack_id)
    if seen != expected or not outside:
        raise ValueError("provide at least one curated coordinate per pack and one outside all packs")
    return tests


def lookup(path, test):
    script = Path(__file__).resolve().parents[1] / "test_locality_lookup.py"
    result = subprocess.run([sys.executable, str(script), str(path), "--lat", str(test["lat"]),
                             "--lon", str(test["lon"])], check=True, capture_output=True, text=True)
    return dict(line.split(": ", 1) for line in result.stdout.splitlines() if ": " in line)


def run_smoke(config):
    tests = verify_tests(config)
    _, _, output, _ = paths(config)
    packs = enabled(config)
    for pack in packs:
        if not (output / f"{pack['id']}.db").is_file():
            raise ValueError(f"missing DB: {pack['id']}")
    progress=reporter(config)
    for index,test in enumerate(tests,1):
        print(f"Smoke test {index}/{len(tests)}: {test.get('label', 'coordinate')}",flush=True)
        with progress.phase("Resolving coordinate"):
            results = {p["id"]: lookup(output / f"{p['id']}.db", test) for p in packs}
        actual = {key for key, result in results.items() if result.get("resolution_method") in {"polygon", "nearest_place_fallback"}}
        unexpected = {key for key, result in results.items() if result.get("resolution_method") not in {"polygon", "nearest_place_fallback", "outside_pack"}}
        expected = test["expectedPackId"]
        if unexpected or actual != ({expected} if expected else set()):
            raise ValueError(f"coordinate {test} resolved to {actual}; incomplete lookups: {unexpected}")
        if expected:
            result = results[expected]
            pack = next(p for p in packs if p["id"] == expected)
            if result.get("state_code") != pack["boundaryCode"] or not result.get("name") or result["name"] == "None":
                raise ValueError(f"incorrect state or missing name: {test}")
            if "expectedDistrict" in test and result.get("district") != test["expectedDistrict"]:
                raise ValueError(f"incorrect district: {test}")
            if "maxDistanceMetres" in test and float(result.get("distance_metres", 0)) > test["maxDistanceMetres"]:
                raise ValueError(f"nearest settlement too far: {test}")
        detail = ""
        if expected:
            detail = f" / {result['name']} [{result['resolution_method']}]"
            if "distance_metres" in result:
                detail += f" / {result['distance_metres']} m"
        print(f"PASS {test.get('label', 'coordinate')} ({test['lat']}, {test['lon']}): {expected or 'outside_pack'}{detail}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    run_smoke(load_country(args.config))


if __name__ == "__main__":
    main()

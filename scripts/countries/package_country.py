#!/usr/bin/env python3
import argparse, gzip, subprocess, sys
from pathlib import Path
from country_progress import reporter
from country_names import policy_hash
from country_tools import enabled, gzip_deterministic, load_country, paths, sha256, verify_gzip
def main():
    args=argparse.ArgumentParser(); args.add_argument("--config"); args=args.parse_args(); config=load_country(args.config); _,_,output,_=paths(config)
    if config.get("strictGeometry"):
        from smoke_country import run_smoke
        run_smoke(config)
    progress=reporter(config); packs=enabled(config)
    for index,pack in enumerate(packs,1):
        print(f"Packaging {pack['id']} ({index}/{len(packs)})",flush=True)
        raw=output/f"{pack['id']}.db"; gz=output/f"{pack['id']}.db.gz"
        if not raw.exists(): raise SystemExit(f"missing DB: {raw}")
        command=[sys.executable,str(Path(__file__).with_name("validate_country_pack.py")),str(raw),"--id",pack["id"],"--name",pack["name"],"--version",str(pack["packVersion"]),"--boundary",pack["boundaryCode"],"--boundary-level",config["hierarchy"]["packBoundaryAdminLevel"],"--district-level",config["hierarchy"]["districtAdminLevel"],"--country-code",config["countryCode"],"--country-name",config["countryName"],"--pack-type",config["packType"],"--subdistrict-level", "" if config["hierarchy"].get("subDistrictAdminLevel") is None else str(config["hierarchy"]["subDistrictAdminLevel"])]+sum((["--district-code",code] for code in pack["districtCodes"]),[])
        if config.get("strictGeometry"):
            command.extend(["--source-sha256",config["sourceSha256"]])
        if policy_hash(config):
            command.extend(["--naming-policy", policy_hash(config), "--naming-config", str(Path(args.config).resolve())])
        with progress.phase(f"Validating {pack['id']}"):
            subprocess.run(command,check=True)
        gzip_deterministic(raw,gz,progress=True)
        try:
            with progress.phase(f"Verifying {gz.name}"):
                verify_gzip(raw,gz)
        except ValueError as error: raise SystemExit(f"gzip verification failed: {pack['id']}: {error}")
        print(f"{pack['id']}: raw={raw.stat().st_size} gzip={gz.stat().st_size} gzip_sha256={sha256(gz)}")
if __name__=="__main__": main()

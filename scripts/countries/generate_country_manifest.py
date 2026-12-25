#!/usr/bin/env python3
import argparse, datetime, json, sqlite3
from country_progress import reporter
from country_names import policy_hash, validate_db_names
from country_tools import SCHEMA_VERSION, enabled, load_country, paths, sha256, verify_gzip
def main():
    args=argparse.ArgumentParser(); args.add_argument("--config"); args=args.parse_args(); config=load_country(args.config); _,_,output,release=paths(config); packs=enabled(config); entries=[]
    if config.get("strictGeometry"):
        from smoke_country import run_smoke
        run_smoke(config)
    if [p["id"] for p in packs] != [p for p in config["requiredPackIds"]]: raise SystemExit("enabled packs do not match configured requiredPackIds")
    progress=reporter(config)
    for index,pack in enumerate(packs,1):
        print(f"Manifest: verifying {pack['id']} ({index}/{len(packs)})",flush=True)
        raw,gz=output/f"{pack['id']}.db",output/f"{pack['id']}.db.gz"
        if not raw.exists() or not gz.exists(): raise SystemExit(f"missing packaged asset: {pack['id']}")
        try:
            with progress.phase(f"Verifying {gz.name}"):
                verify_gzip(raw,gz)
        except ValueError as error: raise SystemExit(f"invalid gzip asset {pack['id']}: {error}")
        with sqlite3.connect(raw) as db:
            meta=dict(db.execute("SELECT key,value FROM pack_meta"))
            if policy_hash(config):
                try:
                    validate_db_names(db, policy_hash(config), config)
                except ValueError as error:
                    raise SystemExit(f"{pack['id']}: {error}")
        expected={"schema_version":str(SCHEMA_VERSION),"pack_id":pack["id"],"pack_name":pack["name"],"pack_version":str(pack["packVersion"]),"country_code":config["countryCode"],"country_name":config["countryName"],"pack_type":config["packType"],"boundary_code":pack["boundaryCode"],"boundary_admin_level":config["hierarchy"]["packBoundaryAdminLevel"],"district_codes":",".join(sorted(pack["districtCodes"])),"subdistrict_admin_level":"" if config["hierarchy"].get("subDistrictAdminLevel") is None else str(config["hierarchy"]["subDistrictAdminLevel"])}
        if config.get("strictGeometry"):
            expected.update(source_sha256=config["sourceSha256"], district_admin_level=config["hierarchy"]["districtAdminLevel"])
        if any(meta.get(key)!=value for key,value in expected.items()): raise SystemExit(f"DB metadata mismatch: {pack['id']}")
        entries.append({"id":pack["id"],"name":pack["name"],"adminCode":pack["boundaryCode"],"version":pack["packVersion"],"displayOrder":pack["displayOrder"],"downloadUrl":f"https://github.com/{config['release']['repository']}/releases/download/{config['release']['tag']}/{gz.name}","sha256":sha256(gz),"compressedBytes":gz.stat().st_size,"uncompressedBytes":raw.stat().st_size})
    release.mkdir(parents=True,exist_ok=True); out=release/config["release"]["manifestName"]
    generated=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    out.write_text(json.dumps({"schemaVersion":1,"countryCode":config["countryCode"],"countryName":config["countryName"],"packType":config["packType"],"generatedAt":generated,"packs":entries},indent=2)+"\n")
    if config.get("strictGeometry"):
        import subprocess
        revision=subprocess.run(["git","rev-parse","HEAD"],capture_output=True,text=True,check=False)
        provenance={"countryCode":config["countryCode"],"sourceUrl":config["source"]["url"],"sourceSha256":config["sourceSha256"],"generatedAt":generated,
                    "buildRevision":revision.stdout.strip() if revision.returncode==0 else None}
        (release / f"provenance-{config['countryCode']}.json").write_text(json.dumps(provenance,indent=2)+"\n",encoding="utf-8")
    print(out)
if __name__=="__main__": main()

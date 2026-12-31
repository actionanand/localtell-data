"""Isolated country-pipeline helpers; no India config or release semantics."""
import gzip, hashlib, json, os, re
from pathlib import Path
SCHEMA_VERSION = 3

def config_path(): return Path(__file__).resolve().parents[2] / "config" / "countries" / "sri-lanka.json"
def load_country(path=None, *, allow_draft=False):
    try: data = json.loads(Path(path or config_path()).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error: raise ValueError(f"invalid country config: {error}") from error
    if not data.get("countryCode") or not data.get("countryName") or not data.get("packType"): raise ValueError("country config requires countryCode, countryName, and packType")
    packs = data.get("packs")
    required=data.get("requiredPackIds")
    if not isinstance(packs, list) or not isinstance(required,list): raise ValueError("country config requires packs and requiredPackIds")
    if data.get("countryCode") == "IN":
        raise ValueError("India must use its existing independent pipeline")
    if data.get("countryCode") == "BD" and data.get("status") != "draft":
        raise ValueError("Bangladesh requires the dedicated reviewed-candidate release pipeline; generic build disabled")
    if data.get("countryCode") == "BT" and data.get("status") != "draft":
        raise ValueError("Bhutan requires the dedicated reviewed-candidate release pipeline; generic build disabled")
    if data.get("countryCode") == "NP":
        if data.get("status") not in {"draft", "finalized"}:
            raise ValueError("Nepal configuration must explicitly be draft or finalized")
        if data.get("strictGeometry") is not True:
            raise ValueError("Nepal requires strict geometry checks")
    from country_names import enabled_policy, validate_config
    if data.get("countryCode") == "NP" and not enabled_policy(data):
        raise ValueError("Nepal requires source-backed Latin naming policy")
    if enabled_policy(data):
        validate_config(data)
    reviewed = data.get("reviewedHoleRelations", {})
    if (not isinstance(reviewed, dict) or any(not re.fullmatch(r"[1-9][0-9]*", key)
            or not isinstance(value, str) or not value.startswith(data["countryCode"] + "-")
            for key, value in reviewed.items()) or len(set(reviewed.values())) != len(reviewed)
            or (reviewed and (data.get("strictGeometry") is not True
                or not re.fullmatch(r"[a-f0-9]{64}", data.get("sourceSha256", ""))))):
        raise ValueError("reviewed hole relations require strict pinned country source and explicit relation codes")
    islands = data.get("reviewedIslandLocalities", {})
    if not isinstance(islands, dict):
        raise ValueError("reviewed island localities must be identity-keyed")
    if islands:
        from country_names import DEFAULT_KEYS, is_latin
        if (data["countryCode"] != "MV" or data.get("strictGeometry") is not True
                or not enabled_policy(data) or not re.fullmatch(r"[a-f0-9]{64}", data.get("sourceSha256", ""))):
            raise ValueError("reviewed islands require a pinned strict Maldives naming policy")
        if any(not re.fullmatch(r"(node|way|relation):[1-9][0-9]*", key)
               or not isinstance(entry, dict) or entry.get("sourceType") not in {"island", "islet"}
               or entry.get("sourceTag") not in DEFAULT_KEYS or not is_latin(entry.get("name"))
               or ";" in entry["name"] or not isinstance(entry.get("boundaryCode"), str)
               or not entry["boundaryCode"].startswith("MV-") for key, entry in islands.items()):
            raise ValueError("invalid reviewed island locality identity")
    if data.get("status") == "draft":
        if not allow_draft:
            raise ValueError("draft country: run discovery and finalize the configuration before building")
        return data
    if not required or len(set(required)) != len(required):
        raise ValueError("finalized country requires non-empty unique requiredPackIds")
    if data.get("expectedPackCount") is not None and len(required) != data["expectedPackCount"]:
        raise ValueError("configured packs do not match expectedPackCount")
    ids, codes, orders = set(), set(), set()
    for pack in packs:
        if not pack.get("id") or not pack.get("boundaryCode") or not isinstance(pack.get("displayOrder"),int): raise ValueError(f"invalid country pack identity: {pack}")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", pack["id"]):
            raise ValueError("invalid pack filename identity")
        if pack["id"] in ids or pack["boundaryCode"] in codes or pack["displayOrder"] in orders: raise ValueError("duplicate country pack id, boundary code, or display order")
        ids.add(pack["id"]); codes.add(pack["boundaryCode"]); orders.add(pack["displayOrder"])
    if {p["id"] for p in packs if p.get("enabled")} != set(required): raise ValueError("enabled pack IDs must match requiredPackIds")
    district_codes=[code for pack in packs if pack.get("enabled") for code in pack.get("districtCodes",[])]
    if (data.get("expectedDistrictCount") is not None and len(district_codes)!=data["expectedDistrictCount"]) or len(set(district_codes))!=len(district_codes) or any(not code.startswith(data["countryCode"]+"-") for code in district_codes): raise ValueError("configured district codes must have expected count, be unique, and country-prefixed")
    if data.get("strictGeometry"):
        if not set(reviewed.values()) <= {p["boundaryCode"] for p in enabled(data)}:
            raise ValueError("reviewed hole relation must identify an enabled pack")
        if not {entry["boundaryCode"] for entry in islands.values()} <= {p["boundaryCode"] for p in enabled(data)}:
            raise ValueError("reviewed island must identify an enabled pack")
        if not 0 <= data.get("settlementSimplificationTolerance",0) <= 0.00015:
            raise ValueError("settlement simplification tolerance exceeds 0.00015 degrees")
        if [p["id"] for p in enabled(data)] != required:
            raise ValueError("requiredPackIds must follow enabled display order")
        for pack in enabled(data):
            if not pack["id"].startswith(data["countryCode"] + "-") or not pack["boundaryCode"].startswith(data["countryCode"] + "-"):
                raise ValueError("pack IDs and boundary codes must be country-prefixed")
            if not pack.get("name") or not isinstance(pack.get("packVersion"), int) or pack["packVersion"] < 1 or not isinstance(pack.get("districtCodes"), list):
                raise ValueError("missing pack name, version, or reviewed district list")
        levels = data["hierarchy"]
        if levels["packBoundaryAdminLevel"] != "4":
            raise ValueError("client requires level-4 boundaries")
        if levels.get("subDistrictAdminLevel") is not None:
            raise ValueError("optional subdistrict disabled until source coverage and client compatibility are validated")
        if not re.fullmatch(r"[a-f0-9]{64}", data.get("sourceSha256", "")):
            raise ValueError("finalized strict country requires sourceSha256 from discovery")
        overrides = data.get("boundaryIdentityOverrides", {})
        if not isinstance(overrides, dict) or any(not re.fullmatch(r"(relation|way):[1-9][0-9]*", key) or not isinstance(value, str) or not value.startswith(data["countryCode"] + "-") for key, value in overrides.items()):
            raise ValueError("boundary overrides require explicit OSM object IDs and country-prefixed internal codes")
        if len(set(overrides.values())) != len(overrides):
            raise ValueError("duplicate boundary identity overrides")
        if not data.get("coordinateTests"):
            raise ValueError("finalized strict country requires curated coordinate tests")
        from smoke_country import verify_tests
        verify_tests(data)
    return data
def workspace(config):
    root = Path(os.path.expanduser(config["workspace"])).resolve()
    # Country outputs must never share the legacy India workspace or its children.
    india_root = Path(os.path.expanduser("~/localtell-osm-work")).resolve()
    countries_root = india_root / "countries"
    if root == countries_root or not root.is_relative_to(countries_root):
        raise ValueError("country workspace must be a child of the dedicated countries workspace")
    if config.get("countryCode") == "NP" and root != (countries_root / "nepal"):
        raise ValueError("Nepal must use its own dedicated workspace")
    return root
def paths(config):
    root = workspace(config); return root, root/"source", root/"output", root/"release-test"
def safe_child(root, name):
    path = (root/name).resolve()
    if root.resolve() not in path.parents: raise ValueError("path escapes country workspace")
    return path
def enabled(config): return sorted((p for p in config["packs"] if p["enabled"]), key=lambda p:(p["displayOrder"],p["id"]))
def sha256(path, progress=False):
    digest=hashlib.sha256()
    from country_progress import ByteProgress
    meter=ByteProgress("SHA256 verification",path.stat().st_size) if progress else None
    count=0
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            digest.update(block); count+=len(block)
            if meter: meter.update(count)
    if meter: meter.finish(count)
    return digest.hexdigest()
def verify_gzip(raw, compressed):
    digest=hashlib.sha256()
    try:
        with gzip.open(compressed,"rb") as data:
            for block in iter(lambda:data.read(1024*1024),b""): digest.update(block)
    except OSError as error: raise ValueError(f"invalid gzip: {error}") from error
    if digest.hexdigest()!=sha256(raw): raise ValueError("gzip contents do not match raw DB")
def gzip_deterministic(source,target,progress=False):
    from country_progress import ByteProgress
    meter=ByteProgress("Compressing "+source.name,source.stat().st_size) if progress else None
    count=0
    with open(source,"rb") as raw, open(target,"wb") as out:
        with gzip.GzipFile(filename="",mode="wb",fileobj=out,compresslevel=9,mtime=0) as gz:
            for block in iter(lambda:raw.read(1024*1024),b""):
                gz.write(block); count+=len(block)
                if meter: meter.update(count)
    if meter: meter.finish(count)

def verified_source(config, progress=False):
    """Verify local checksum; strict production config pins the curated snapshot."""
    from download_country_source import expected_md5, md5sum
    _, source, _, _ = paths(config)
    pbf = safe_child(source, config["source"]["fileName"])
    checksum = safe_child(source, config["source"]["checksumFileName"])
    if not pbf.is_file() or not checksum.is_file():
        raise ValueError("source PBF/checksum missing; run download first")
    if md5sum(pbf,progress=progress) != expected_md5(checksum):
        raise ValueError("source checksum mismatch")
    digest = sha256(pbf,progress=progress)
    if config.get("sourceSha256") and digest != config["sourceSha256"]:
        raise ValueError("source snapshot differs from curated configuration; rediscover before building")
    return pbf, digest

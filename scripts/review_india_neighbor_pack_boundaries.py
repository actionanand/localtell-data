#!/usr/bin/env python3
"""Read-only targeted MH/RJ/TN neighbour-pack and state-gate evidence."""
import argparse
from collections import defaultdict
from contextlib import ExitStack, closing
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import unicodedata

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

from apply_india_name_corrections import require, read_db, integrity
from collect_india_priority_evidence import inside
from review_bihar_foreign_boundaries import feature_list, repaired
from review_india_cross_state_districts import reference_for, area_km2
from screen_india_packs import get_hits
from stage_uttarakhand_final_names import rows, winning_id
from state_tools import sha256
from test_locality_lookup import SETTLEMENT_TYPES, distance_meters
from validate_geographic_pack import parse_ring

OLD = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
CURRENT = "0ff096d4cca51d7993339cb5dd21891ca2efc8a6f3684ecd352f7b205a6f27f1"
REVIEW = "fc391bfaf07210a06032b7521d3f74b9235a8c938cd00182b6c8a455fc9c5b9b"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
# name, source version, source places, source geometry rows, archive hash
PACKS = {
    "MH": ("Maharashtra", 4, 34577, 948, "cde6cb19f1ffda7b19345208389fdacb7c08fc2e08d03960f2a5617a0af56ebf"),
    "RJ": ("Rajasthan", 4, 36808, 543, "b2353c2c819de1495a77829c0322789e068ee60d4c15892a8debac0c6cfac9eb"),
    "TN": ("Tamil Nadu", 4, 22692, 990, "8594dfea84d5fac052fe018f30441fbdd76ad36e3c436e6da96f79dc1c4c9967"),
    "KA": ("Karnataka", 4, 25632, 602, "50714ef902fb182eae329a66066efde97162ed356c24d293e318483878472d01"),
    "HR": ("Haryana", 4, 2684, 346, "49fcb1ab4878375a7fa5ef04d9c43b7f157c324474ab6f7cf540ee2a0b2f5d09"),
    "PY": ("Puducherry", 3, 112, 59, "38f0f00a2eefbb26560f18ba48dba53c041863236e9d46b10e57ce2480ce7bd3"),
    "MP": ("Madhya Pradesh", 3, 31575, 635, "962beffd6b61cc35441577e7e89a701a8c4192cf8d3dce4d2efac179cbd471b9"),
    "KL": ("Kerala", 4, 9503, 387, "5a0f00dc7b2de9663286b5ff2ec06da461c2dc77ee1e3c7ac8a38dc3377346ae"),
    "AP": ("Andhra Pradesh", 4, 37314, 817, "15329dd60b1f90184f466b3c3d78688fa431036aec98fa61cb86653e23f85aa6"),
}
# Only implicated administrative objects; no global suspect name deletion.
TARGETS = {
    "MH": {33834: ("Karnataka - Maharashtra border", "5"), 34161: ("Seoni", "5"),
           34207: ("Kurai Tahsil", "6")},
    "KA": {25228: ("Karnataka - Maharashtra border", "5")},
    "RJ": {36428: ("Rewari", "5"), 36455: ("Shivpuri", "5"), 36712: ("Rewari", "6")},
    "TN": {22395: ("Puducherry", "5"), 22445: ("Villianur Taluk", "6"),
           21921: ("திருவில்லிபுத்தூர் தொகுதி எல்லை - Srivilliputtur  Constiuency limit", "5"),
           22153: ("திருவில்லிபுத்தூர் தொகுதி எல்லை - Srivilliputtur  Constiuency limit", "5")},
}
GROUPS = {"MH": ("MH", "KA", "MP"), "RJ": ("RJ", "HR", "MP"), "TN": ("TN", "PY", "KL", "AP")}
CONTROLS = {
    "MH": [("Chondi Mukhed Karnataka exclave", 18.4685255, 77.2848544),
           ("Bidar", 17.9149, 77.5046), ("Nanded", 19.1383, 77.3210), ("Nagpur", 21.1458, 79.0882)],
    "RJ": [("Cheeta Dungra", 28.1193789, 76.437335), ("Rewari", 28.1928, 76.6235),
           ("Alwar", 27.5530, 76.6346), ("Baran", 25.1011, 76.5132)],
    "TN": [("Kalmandapam", 11.8707411, 79.6494176), ("Puducherry town", 11.9416, 79.8083),
           ("Karaikal", 10.9254, 79.8380), ("Cuddalore", 11.7447, 79.7680),
           ("Nagercoil", 8.1833, 77.4119), ("Thiruvananthapuram", 8.5241, 76.9366),
           ("Hosur TN", 12.76840, 77.79143), ("Andhra border", 13.58960, 80.03290)],
}


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKC", s or "").casefold()
                   if c.isalnum() or unicodedata.category(c).startswith("M"))


class Pack:
    def __init__(self, stack, root, base, pack, entry, ref):
        self.pack = pack
        self.state, ver, count, gc, digest = PACKS[pack]
        self.ref = ref
        self.ref_ready = prep(ref)
        archive = base / f"{pack}.db.gz"
        require(entry["version"] == ver and entry["sha256"] == digest == sha256(archive)
                and entry["compressedBytes"] == archive.stat().st_size, f"{pack}: wrong archive")
        path = root / f"{pack}.db"
        with gzip.open(archive, "rb") as src, path.open("wb") as dst: shutil.copyfileobj(src, dst)
        require(path.stat().st_size == entry["uncompressedBytes"], f"{pack}: wrong database size")
        self.conn = stack.enter_context(closing(read_db(path)))
        integrity(self.conn)
        meta = dict(self.conn.execute("SELECT key,value FROM pack_meta"))
        require((meta["pack_id"], meta["pack_version"], meta["schema_version"]) ==
                (pack, str(ver), "3"), f"{pack}: metadata differs")
        self.rows = rows(self.conn)
        self.admin = {i: r for i, r in self.rows.items() if r["place_type"] == "administrative_boundary"}
        self.settlements = [r for r in self.rows.values() if r["place_type"] in SETTLEMENT_TYPES]
        require(len(self.rows) == count and self.conn.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0]
                == gc, f"{pack}: count mismatch")
        self.states = {i for i, r in self.admin.items() if r["admin_level"] == "4"}
        self.home_ids = {i for i in self.states if self.admin[i]["name"] == self.state}
        require(len(self.home_ids) == 1, f"{pack}: canonical state missing")
        self.geoms = {}; self.owned = defaultdict(list); self.polys = {}
        for gid, pid, raw in self.conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
            if pid not in self.admin: continue
            ring = parse_ring(raw)
            g = Polygon([(x, y) for y, x in ring])
            self.geoms[gid] = (pid, ring, prep(g) if g.is_valid and not g.is_empty else None)
            self.owned[pid].append(gid)
        self.canonical = self.union(self.home_ids)
        require(not self.canonical.is_empty, f"{pack}: empty canonical boundary")
        self.names = defaultdict(list); self.coords = defaultdict(list)
        for r in self.rows.values():
            self.names[norm(r["name"])].append(r)
            if r["latitude"] is not None and r["longitude"] is not None:
                self.coords[(r["latitude"], r["longitude"])].append(r)
        self.cache = {}

    def poly(self, gid):
        if gid not in self.polys:
            self.polys[gid] = repaired(Polygon([(x,y) for y,x in self.geoms[gid][1]]))
        return self.polys[gid]

    def union(self, pids):
        return unary_union([self.poly(gid) for pid in pids for gid in self.owned[pid]])

    def coordinate(self, y, x):
        key = (y, x)
        if key not in self.cache:
            hits = get_hits(self.conn, y, x, self.geoms)
            winner = winning_id(self.conn, y, x)
            gate = bool(self.states.intersection(hits))
            require(gate or winner is None, f"{self.pack}: contradictory lookup")
            self.cache[key] = {
                "insideSOI": bool(self.ref_ready.covers(Point(x,y))),
                "insideCanonicalState": bool(self.home_ids.intersection(hits)),
                "insideAnyLevel4": gate,
                "noncanonicalGateIds": sorted((self.states-self.home_ids).intersection(hits)),
                "containingAdministrativePolygons": [
                    {"id": i, "name": self.admin[i]["name"], "level": self.admin[i]["admin_level"]} for i in hits],
                "lookupWinner": self.rows.get(winner),
                "resolutionOutsidePack": not gate,
            }
        return self.cache[key]

    def matches(self, r):
        y, x = r["latitude"], r["longitude"]
        def ranked(records, n=None):
            found = [(distance_meters(y,x,v["latitude"],v["longitude"]), v["id"], v) for v in records
                     if v["latitude"] is not None and v["longitude"] is not None]
            found.sort(key=lambda a: (a[0], a[1]))
            return [{"record": v, "distanceMetres": round(d,2)} for d, _, v in found[:n]]
        names = self.names.get(norm(r["name"]), [])
        # Nearby settlements are merely candidates; proximity never proves identity.
        nearby = [v for v in self.settlements if v["latitude"] is not None and v["longitude"] is not None
                  and abs(v["latitude"]-y) <= .025 and abs(v["longitude"]-x) <= .035]
        return {"sameNormalizedNameCount": len(names), "sameNormalizedNameNearest": ranked(names, 10),
                "exactCoordinateRecords": self.coords.get((y,x), []),
                "nearbySettlementCandidates": [v for v in ranked(nearby, 8) if v["distanceMetres"] <= 2000]}


def target_evidence(p, ident, label, level, packs, prior):
    require(ident in p.admin and (p.admin[ident]["name"], p.admin[ident]["admin_level"]) == (label, level),
            f"{p.pack}: target identity differs {ident}")
    r = p.admin[ident]
    owned = p.owned[ident]
    require(owned, f"{p.pack}: target without geometry {ident}")
    assigned = {i for i, row in p.rows.items() if row[{"4":"state","5":"district","6":"sub_district"}[level]] == label}
    contain = set(); ring_info = []
    for gid in owned:
        _, ring, ready = p.geoms[gid]
        lo, hi = min(q[0] for q in ring), max(q[0] for q in ring)
        left, right = min(q[1] for q in ring), max(q[1] for q in ring)
        ids = {i for i, row in p.rows.items() if row["latitude"] is not None and row["longitude"] is not None
               and lo <= row["latitude"] <= hi and left <= row["longitude"] <= right
               and inside(ring, ready, row["latitude"], row["longitude"])}
        contain |= ids
        ring_info.append({"geometryId": gid, "polygonValid": ready is not None, "bbox": [lo,left,hi,right]})
    settlements = contain - p.admin.keys()
    if prior:
        require(r == prior["record"] and owned == [g["geometryId"] for g in prior["geometryEvidence"]]
                and settlements == set(prior["containedSettlementIds"])
                and len(assigned) == prior["affectedHierarchyRows"], f"{p.pack}: prior target scope differs {ident}")
    geom = p.union({ident})
    require(not geom.is_empty, f"{p.pack}: empty repaired target {ident}")
    # Diagnostic area only: no clipping, transfer, or edits.
    inside_home = geom.intersection(p.canonical)
    extension = geom.difference(p.canonical)
    areas = {}
    for code, other in packs.items():
        areas[code] = {"insideCanonicalKm2": area_km2(geom.intersection(other.canonical)),
                       "insideSOIKm2": area_km2(geom.intersection(other.ref)),
                       "homeCanonicalOverlapInsideSOIKm2": area_km2(inside_home.intersection(other.ref)),
                       "homeCanonicalOverlapInsideOtherCanonicalKm2": area_km2(inside_home.intersection(other.canonical)),
                       "extensionInsideSOIKm2": area_km2(extension.intersection(other.ref))}
    samples = []
    shapes = [("target interior", geom), ("outside canonical", extension)]
    for code,o in packs.items():
        if code != p.pack:
            shapes.extend([(f"home canonical and {code} SOI", inside_home.intersection(o.ref)),
                           (f"outside home canonical and {code} SOI", extension.intersection(o.ref))])
    for label_s, g in shapes:
        if g.is_empty or g.area == 0: continue
        pt = g.representative_point()
        samples.append({"label": label_s, "latitude": pt.y, "longitude": pt.x,
                        "packChecks": {k: v.coordinate(pt.y,pt.x) for k,v in packs.items()}})
    out = {"record": r, "geometryEvidence": ring_info, "assignedHierarchyIds": sorted(assigned),
           "containedSettlementIds": sorted(settlements), "containedAdministrativeIds": sorted(contain & p.admin.keys()),
           "targetKm2": area_km2(geom), "outsideCanonicalKm2": area_km2(extension),
           "areaComparison": areas, "diagnosticSamples": samples}
    return out, assigned | contain | {ident}


def run_group(root, base, entries, refs, group, prior_review, priority):
    codes = GROUPS[group]
    with ExitStack() as stack:
        packs = {k: Pack(stack,root,base,k,entries[k],refs[k]) for k in codes}
        sources = (group, "KA") if group == "MH" else (group,)
        all_targets = []; points = []; summaries = {}
        for k in sources:
            p = packs[k]; targets = dict(TARGETS[k])
            candidates = priority.get(k,{})
            if k == "TN":
                extra = p.states - p.home_ids
                require(len(extra) == 21 and extra == {i for i,v in candidates.items()
                        if v["reason"] == "non_canonical_state_geometry"}, "TN: level-4 inventory differs")
                targets.update({i:(v["record"]["name"],"4") for i,v in candidates.items() if i in extra})
            selected = set()
            for i,(name,level) in targets.items():
                out, ids = target_evidence(p,i,name,level,packs,candidates.get(i))
                out["sourcePackId"] = k
                all_targets.append(out); selected |= ids
            for t in prior_review.get(k,[]):
                for v in t["reviewedRecords"]:
                    row = v["record"]
                    require(p.rows.get(row["id"]) == row, f"{k}: previous reviewed identity differs")
                    selected.add(row["id"])
            for i in sorted(selected):
                r = p.rows[i]; y,x = r["latitude"],r["longitude"]
                if y is None or x is None:
                    points.append({"sourcePackId":k,"record":r,"missingRepresentative":True}); continue
                checks = {}
                for code, neigh in packs.items():
                    v = dict(neigh.coordinate(y,x))
                    if code != k:
                        v["identityCandidates"] = neigh.matches(r)
                    checks[code] = v
                points.append({"sourcePackId":k,"record":r,"packChecks":checks})
            own = [x for x in points if x["sourcePackId"]==k and not x.get("missingRepresentative")]
            summaries[k] = {"targetObjects": len(targets), "reviewedRecords": len(own),
                "missingRepresentativeRecords": sum(x["sourcePackId"]==k and x.get("missingRepresentative",False) for x in points),
                "outsideHomeSOI": sum(not x["packChecks"][k]["insideSOI"] for x in own),
                "stateGateDisagreements": sum(x["packChecks"][k]["insideAnyLevel4"] != x["packChecks"][k]["insideSOI"] for x in own),
                "onlyNoncanonicalGate": sum(x["packChecks"][k]["insideAnyLevel4"] and
                        not x["packChecks"][k]["insideCanonicalState"] for x in own)}
        controls = [{"label":label,"latitude":y,"longitude":x,
                     "packChecks":{k:v.coordinate(y,x) for k,v in packs.items()}}
                    for label,y,x in CONTROLS[group]]
        inventories = {k: {"state":v.state,"sourceVersion":PACKS[k][1],"sourceSha256":PACKS[k][4],
                           "canonicalStateObjectIds":sorted(v.home_ids),
                           "otherLevel4Objects":[v.admin[i] for i in sorted(v.states-v.home_ids)]}
                       for k,v in packs.items()}
        return {"group":group,"comparedPacks":inventories,"summary":summaries,"targets":all_targets,
                "reviewedRecords":points,"controls":controls}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","current-manifest","boundary-report","priority-evidence","soi-states","output"):
        p.add_argument("--"+arg, type=Path,required=True)
    a = p.parse_args()
    require(not a.output.exists(), "Choose a fresh output file")
    for path,digest in ((a.release_dir/"manifest.json",OLD),(a.current_manifest,CURRENT),
                        (a.boundary_report,REVIEW),(a.priority_evidence,PRIORITY),(a.soi_states,SOI)):
        require(sha256(path)==digest, f"Wrong reviewed input: {path}")
    old = {e["id"]:e for e in read(a.release_dir/"manifest.json")["packs"]}
    current = {e["id"]:e for e in read(a.current_manifest)["packs"]}
    require(len(old)==len(current)==36 and old.keys()==current.keys()
            and {k for k in old if old[k]!=current[k]}=={"UK","JK","AS","CG","GJ","OD"},
            "Unexpected manifest changes")
    review = read(a.boundary_report)
    require(review["reviewOnly"] and not review["databaseModified"] and review["sourceManifestSha256"]==OLD
            and review["priorityEvidenceSha256"]==PRIORITY and review["referenceSha256"]==SOI, "Wrong review provenance")
    prev = {i["packId"]:i["targets"] for i in review["packs"]}
    priority = {i["packId"]:{v["record"]["id"]:v for v in i["adminCandidates"]}
                for i in read(a.priority_evidence)["packs"]}
    features = feature_list(a.soi_states)
    refs = {k:reference_for(features,v[0]) for k,v in PACKS.items()}
    groups = []
    for group in GROUPS:
        print(f"Reviewing {group} with {', '.join(GROUPS[group][1:])}...",flush=True)
        with tempfile.TemporaryDirectory(prefix=f"{group}-neighbor-review-") as tmp:
            g = run_group(Path(tmp),a.release_dir,current,refs,group,prev,priority)
        groups.append(g)
        print(json.dumps(g["summary"],ensure_ascii=False,indent=2),flush=True)
    report = {"reviewOnly":True,"databaseModified":False,"sourceManifestSha256":OLD,
              "currentManifestSha256":CURRENT,"boundaryReportSha256":REVIEW,
              "priorityEvidenceSha256":PRIORITY,"referenceSha256":SOI,
              "groups":groups,"note":"State and source polygon comparisons are diagnostic only. "
              "Exact coordinate/name matches are candidates, not legal jurisdiction evidence. "
              "No settlement deletion, transfer, geometry change or upload."}
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2); f.write("\n")
    print(f"Read-only neighbour-pack review complete: {a.output}",flush=True)


if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Read-only, localized PY/TN/KL/AP gate, duplicate and hierarchy evidence.

No mask is approved for clipping by this report. The SOI-derived reference is
diagnostic and conflicts with some officially listed Puducherry settlements.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import tempfile

from shapely.geometry import Point, Polygon, box, mapping
from shapely.ops import unary_union
from shapely.prepared import prep

from apply_india_name_corrections import require
from review_india_neighbor_pack_boundaries import (
    Pack, PACKS, OLD, CURRENT as PREVIOUS, SOI, PRIORITY, REVIEW, read
)
from review_india_cross_state_districts import reference_for, area_km2
from review_bihar_foreign_boundaries import feature_list
from stage_india_local_border_corrections import parity_polygon
from stage_wb_enclave_correction import parts
from stage_uttarakhand_final_names import table
from state_tools import sha256
from validate_geographic_pack import parse_ring

CURRENT = "41a51c3dd91a30444393c022cc2d1ea29963a82f69a82011d6715ac31d708b54"
NEIGHBOR = "45f0d7ef992b1703ae1c05f23a5fb08ad60dd7d9db60a15661fdec900134046a"
CODES = ("TN","PY","KL","AP")
# Broad, disjoint diagnostic windows, not administrative boundaries. All PY
# stored and reference areas outside these windows are explicitly reported.
REGIONS = {
    "Puducherry": ("TN", (79.25,11.45,80.20,12.40)),
    "Karaikal": ("TN", (79.45,10.65,80.10,11.20)),
    "Mahe": ("KL", (75.40,11.55,75.75,11.95)),
    "Yanam": ("AP", (81.90,16.45,82.55,17.00)),
}
DUPLICATES = {958:3,959:4,960:5,1669:9,1741:10,7239:43,9704:46,
              17092:50,17093:51,17094:52,17213:57,17214:58,17215:59,
              17230:65,22234:99}


def prior_scope(neighbor,priority):
    require(neighbor["reviewOnly"] and not neighbor["databaseModified"] and
            (neighbor["sourceManifestSha256"],neighbor["currentManifestSha256"],
             neighbor["boundaryReportSha256"],neighbor["priorityEvidenceSha256"],
             neighbor["referenceSha256"])==(OLD,PREVIOUS,REVIEW,PRIORITY,SOI),
            "Wrong neighbour provenance")
    require(priority["reviewOnly"] and not priority["databaseModified"] and
            priority["sourceManifestSha256"]==OLD,"Wrong nationwide evidence")
    group=next(g for g in neighbor["groups"] if g["group"]=="TN")
    require(set(group["comparedPacks"])==set(CODES),"Unexpected neighbour group")
    rr={v["record"]["id"]:v for v in group["reviewedRecords"]}
    require(len(rr)==56 and all(v["sourcePackId"]=="TN" for v in rr.values()),
            "Unexpected prior TN record scope")
    for i,j in DUPLICATES.items():
        r=rr[i]["record"]
        exact=[e for e in rr[i]["packChecks"]["PY"]["identityCandidates"]["exactCoordinateRecords"] if e["id"]==j]
        require(len(exact)==1 and all(r[k]==exact[0][k] for k in
                ("name","place_type","latitude","longitude")),f"Prior duplicate differs {i}")
    targets={"TN":{v["record"]["id"]:v for v in group["targets"]},
             "KL":{},"PY":{},"AP":{}}
    require(len(targets["TN"])==25,"Unexpected TN target count")
    kl=next(p for p in priority["packs"] if p["packId"]=="KL")
    targets["KL"]={v["record"]["id"]:v for v in kl["adminCandidates"]
                   if v["reason"]=="non_canonical_state_geometry"}
    require(len(targets["KL"])==22 and {9170,9408}<=targets["KL"].keys(),"Wrong KL gate inventory")
    return group,rr,targets


def point_ids(p,geom):
    """Diagnostic covers (including boundaries); raw app gates checked separately."""
    if geom.is_empty: return []
    ready=prep(geom); l,b,r,t=geom.bounds
    return sorted(i for i,v in p.rows.items() if v["latitude"] is not None and v["longitude"] is not None
                  and b<=v["latitude"]<=t and l<=v["longitude"]<=r
                  and ready.covers(Point(v["longitude"],v["latitude"])))


def areas(geom,refs):
    return {k:area_km2(geom.intersection(v)) for k,v in refs.items()}


class Model:
    def __init__(self,p):
        self.p=p
        self.geoms={r[0]:r for r in table(p.conn,"place_geometry")}
        self.index={r[0]:r for r in table(p.conn,"place_geometry_rtree")}
        require(set(self.geoms)==set(self.index),f"{p.pack}: RTree keys differ")
        self.cache={}
        self.canonical=self.union(p.home_ids)
        self.extra=self.union(p.states-p.home_ids)
        self.gate=unary_union([self.canonical,self.extra])
        require(not self.canonical.is_empty,f"{p.pack}: empty canonical state")
        self.extra_only=self.extra.difference(self.canonical)

    def poly(self,gid):
        if gid not in self.cache:
            self.cache[gid]=parity_polygon(self.geoms[gid][2])
        return self.cache[gid]

    def union(self,ids):
        return unary_union([self.poly(g) for i in sorted(ids) for g in self.p.owned[i]])

    def ring(self,gid):
        _,i,text=self.geoms[gid]
        v=Polygon([(x,y) for y,x in parse_ring(text)])
        return {"geometryId":gid,"placeId":i,"sourceRingSha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "sourceRingValid":v.is_valid,"bbox":list(v.bounds)}

    def overlapping(self,mask):
        if mask.is_empty or mask.area==0: return []
        l,b,r,t=mask.bounds
        out=[]
        for gid,i,text in self.geoms.values():
            _,lo,hi,left,right=self.index[gid]
            if hi<b or lo>t or right<l or left>r: continue
            # Bad raw rings are explicit blockers; don't silently repair away
            # coverage or pretend the inventory is complete.
            try:
                raw=self.poly(gid)
                overlap=raw.intersection(mask)
                if overlap.area<=0: continue
                row=self.p.rows[i]
                out.append(dict(self.ring(gid),owner=row,
                                sourceAreaKm2=area_km2(raw),overlapKm2=area_km2(overlap),
                                remainingKm2=area_km2(raw.difference(mask)),
                                settlementGeometry=row["place_type"]!="administrative_boundary"))
            except Exception as exc:
                out.append(dict(self.ring(gid),owner=self.p.rows[i],
                                geometryReviewError=f"{type(exc).__name__}: {exc}"))
        return sorted(out,key=lambda v:v["geometryId"])


def target(m,i,refs,prior=None):
    p=m.p; row=p.admin[i]
    owned=p.owned[i]
    require(owned,f"{p.pack}: geometry missing for {i}")
    if prior:
        require(row==prior["record"] and owned==[g["geometryId"] for g in prior["geometryEvidence"]],
                f"{p.pack}: reviewed target identity differs {i}")
    g=m.union({i})
    hits=point_ids(p,g)
    field={"4":"state","5":"district","6":"sub_district"}.get(row["admin_level"])
    assigned=[j for j,v in p.rows.items() if field and v[field]==row["name"]]
    extension=g.difference(m.canonical)
    return {"record":row,"geometryEvidence":[m.ring(gid) for gid in owned],
            "targetKm2":area_km2(g),"insideCanonicalKm2":area_km2(g.intersection(m.canonical)),
            "outsideCanonicalKm2":area_km2(extension),"referenceIntersectionKm2":areas(g,refs),
            "extensionReferenceIntersectionKm2":areas(extension,refs),
            "containedSettlementIds":[j for j in hits if j not in p.admin],
            "containedAdministrativeIds":[j for j in hits if j in p.admin],
            "assignedHierarchyIds":assigned,"outsideCanonicalRepresentativeIds":point_ids(p,extension)}


def mask_evidence(m,g):
    """Entire diagnostic mask, exact positive-area overlaps, no authorization."""
    return {"areaKm2":area_km2(g),"componentCount":len(parts(g)),
            "geometry":mapping(g),"coveredRepresentativeIds":point_ids(m.p,g),
            "affectedRings":m.overlapping(g)}


def region(name,host,bounds,models,selected):
    py=models["PY"]; h=models[host]; w=box(*bounds)
    a=py.canonical.intersection(w); b=h.canonical.intersection(w)
    pr=py.p.ref.intersection(w); hr=h.p.ref.intersection(w)
    shared=a.intersection(b)
    # Two independent diagnostic masks. They are deliberately NOT approved:
    # genuine PY records may be in a reference-disagreement area.
    home_candidate=shared.intersection(pr).difference(hr)
    py_candidate=shared.intersection(hr).difference(pr)
    footprint=unary_union([a,pr])
    hids=point_ids(h.p,footprint)
    pids=point_ids(py.p,w)
    selected[host].update(hids); selected["PY"].update(pids)
    for m,g in ((h,home_candidate),(py,py_candidate)):
        selected[m.p.pack].update(point_ids(m.p,g))
    # The imported Kerala Puducherry object can erroneously accept points in
    # Puducherry town/Karaikal, hundreds of kilometres from Kerala.
    kl=models["KL"]
    false_kl=kl.extra_only.intersection(footprint).difference(kl.p.ref)
    probes=[]
    for label,g in (("PY canonical and reference",a.intersection(pr)),
                    ("host canonical and reference outside PY footprint",b.intersection(hr).difference(footprint)),
                    ("host exclusion candidate",home_candidate),
                    ("PY exclusion candidate",py_candidate),
                    ("KL false gate candidate",false_kl)):
        polygons=parts(g)
        if not polygons: continue
        # Largest interior component is a reproducible control, not a survey point.
        pt=max(polygons,key=lambda v:v.area).representative_point()
        probes.append({"label":f"{name}: {label}","latitude":pt.y,"longitude":pt.x,
                       "packChecks":{k:m.p.coordinate(pt.y,pt.x) for k,m in models.items()}})
    return {"region":name,"surroundingPack":host,"diagnosticWindow":list(bounds),
            "pyCanonicalKm2":area_km2(a),"pyReferenceKm2":area_km2(pr),
            "pyCanonicalOutsidePYReferenceKm2":area_km2(a.difference(pr)),
            "pyReferenceOutsidePYCanonicalKm2":area_km2(pr.difference(a)),
            "pyCanonicalInsideHostReferenceKm2":area_km2(a.intersection(hr)),
            "pyReferenceInsideHostCanonicalKm2":area_km2(pr.intersection(b)),
            "canonicalOverlapKm2":area_km2(shared),
            "actualGateOverlapKm2":area_km2(py.gate.intersection(h.gate).intersection(w)),
            "referenceOverlapKm2":area_km2(pr.intersection(hr)),
            "klNoncanonicalGateOutsideKLReferenceKm2":area_km2(false_kl),
            "hostRowsInPYFootprint":hids,"pyRowsInWindow":pids,
            "diagnosticControls":probes,
            "diagnosticHostExclusion":mask_evidence(h,home_candidate),
            "diagnosticPYExclusion":mask_evidence(py,py_candidate)}


def duplicate_evidence(models,selected):
    py=models["PY"]; out=[]
    for v in py.p.settlements:
        y,x=v["latitude"],v["longitude"]
        if y is None or x is None: continue
        for code in ("TN","KL","AP"):
            m=models[code]
            for r in m.p.coords.get((y,x),[]):
                if r["place_type"]!=v["place_type"] or r["name"]!=v["name"]: continue
                selected[code].add(r["id"]); selected["PY"].add(v["id"])
                own=[g for g,row in m.geoms.items() if row[1]==r["id"]]
                dest=[g for g,row in py.geoms.items() if row[1]==v["id"]]
                dst={py.geoms[gid][2] for gid in dest}
                out.append({"sourcePack":code,"source":r,"py":v,
                            "sourceGeometry":[m.ring(gid) for gid in own],
                            "pyGeometry":[py.ring(gid) for gid in dest],
                            "sourceHasUnmatchedGeometry":any(m.geoms[gid][2] not in dst for gid in own)})
    require({(v["source"]["id"],v["py"]["id"]) for v in out if v["sourcePack"]=="TN"}
            >=set(DUPLICATES.items()),"A reviewed TN duplicate is missing")
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","current-manifest","neighbor-report","priority-evidence","soi-states","output"):
        ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args()
    require(not a.output.exists(),"Choose a fresh output")
    for path,digest in ((a.release_dir/"manifest.json",OLD),(a.current_manifest,CURRENT),
                        (a.neighbor_report,NEIGHBOR),(a.priority_evidence,PRIORITY),(a.soi_states,SOI)):
        require(sha256(path)==digest,f"Wrong pinned input {path}")
    old={e["id"]:e for e in read(a.release_dir/"manifest.json")["packs"]}
    current={e["id"]:e for e in read(a.current_manifest)["packs"]}
    require(len(old)==len(current)==36 and old.keys()==current.keys() and
            {k for k in old if old[k]!=current[k]}=={"UK","JK","AS","CG","GJ","OD","MH","KA","RJ"},
            "Unexpected nationwide manifest delta")
    group,rr,targets=prior_scope(read(a.neighbor_report),read(a.priority_evidence))
    features=feature_list(a.soi_states)
    refs={k:reference_for(features,PACKS[k][0]) for k in (*CODES,"KA")}
    selected={k:set() for k in CODES}
    with tempfile.TemporaryDirectory(prefix="py-neighbor-review-") as tmp, ExitStack() as stack:
        print("Loading only TN/PY/KL/AP pinned archives...",flush=True)
        packs={k:Pack(stack,Path(tmp),a.release_dir,k,current[k],refs[k]) for k in CODES}
        for k,p in packs.items():
            pinfo=group["comparedPacks"][k]
            require(sorted(p.home_ids)==pinfo["canonicalStateObjectIds"] and
                    [p.admin[i] for i in sorted(p.states-p.home_ids)]==pinfo["otherLevel4Objects"],
                    f"{k}: level-4 identities changed")
        require(all(packs["TN"].rows[i]==v["record"] for i,v in rr.items()),"Reviewed TN record differs")
        require(packs["PY"].admin[112]["name"]=="Cuddalore" and
                packs["PY"].admin[112]["admin_level"]=="6" and
                packs["TN"].admin[22598]["name"]=="Cuddalore","Cuddalore identity differs")
        models={k:Model(p) for k,p in packs.items()}
        selected["TN"].update(rr); selected["TN"].add(22598); selected["PY"].update(packs["PY"].rows)
        print("Reviewing exact cross-pack settlement identities...",flush=True)
        dup=duplicate_evidence(models,selected)
        print("Inventorying known TN/KL administrative targets and PY Cuddalore...",flush=True)
        admin={}
        for k,m in models.items():
            spec=dict(targets[k])
            if k=="TN": spec[22598]=None
            if k=="PY": spec[112]=None
            admin[k]=[]
            for i,prior in sorted(spec.items()):
                item=target(m,i,refs,prior)
                admin[k].append(item)
                # TN Cuddalore is a legitimate retained comparison object, not
                # a mandate to run lookups for the whole taluk.
                selected[k].add(i)
                if not (k=="TN" and i==22598):
                    selected[k].update([*item["containedSettlementIds"],*item["assignedHierarchyIds"],
                                        *item["outsideCanonicalRepresentativeIds"]])
        extensions={}
        for k,m in models.items():
            ids=point_ids(m.p,m.extra_only)
            selected[k].update(ids)
            extensions[k]={"canonicalStateIds":sorted(m.p.home_ids),
                           "noncanonicalStateIds":sorted(m.p.states-m.p.home_ids),
                           "extraGateKm2":area_km2(m.extra_only),
                           "extraGateInsideReferencesKm2":areas(m.extra_only,refs),
                           "extraGateRepresentativeIds":ids}
        regions=[]
        for name,(host,bounds) in REGIONS.items():
            print(f"Reviewing {name} with {host}...",flush=True)
            value=region(name,host,bounds,models,selected)
            regions.append(value)
            print(json.dumps({k:value[k] for k in ("region","canonicalOverlapKm2",
                         "actualGateOverlapKm2","klNoncanonicalGateOutsideKLReferenceKm2")},indent=2),flush=True)
        windows=unary_union([box(*b) for _,b in REGIONS.values()])
        py=models["PY"]
        unclassified={"pyCanonicalKm2":area_km2(py.canonical.difference(windows)),
                      "pyReferenceKm2":area_km2(py.p.ref.difference(windows)),
                      "pyRows":sorted(set(py.p.rows)-set(point_ids(py.p,windows)))}
        points=[]
        for code,p in packs.items():
            print(f"Checking {len(selected[code])} selected {code} representative records...",flush=True)
            for i in sorted(selected[code]):
                r=p.rows[i]; y,x=r["latitude"],r["longitude"]
                item={"sourcePack":code,"record":r}
                if y is not None and x is not None:
                    item["packChecks"]={k:v.coordinate(y,x) for k,v in packs.items()}
                    item["referenceMatches"]=[k for k,v in refs.items() if v.covers(Point(x,y))]
                else: item["missingRepresentative"]=True
                points.append(item)
            print(f"  Completed {code}",flush=True)
        controls=[]
        for c in group["controls"]:
            y,x=c["latitude"],c["longitude"]
            controls.append({"label":c["label"],"latitude":y,"longitude":x,
                             "packChecks":{k:v.coordinate(y,x) for k,v in packs.items()}})
        report={"reviewOnly":True,"databaseModified":False,"releasePublished":False,
                "sourceManifestSha256":OLD,"currentManifestSha256":CURRENT,
                "neighborReportSha256":NEIGHBOR,"priorityEvidenceSha256":PRIORITY,
                "referenceSha256":SOI,"sourcePacks":{k:current[k] for k in CODES},
                "exactSettlementDuplicates":dup,"administrativeTargets":admin,
                "noncanonicalGateExtensions":extensions,"regions":regions,
                "outsideDiagnosticWindows":unclassified,"selectedRecordCounts":{k:len(v) for k,v in selected.items()},
                "reviewedRecords":points,"controls":controls,
                "note":"Diagnostic parity geometry and reference comparisons, not legal jurisdiction. "
                       "No clipping, record removal, new name or transfer is authorized. "
                       "KA reference only; no KA archive or statewide rescan."}
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("x",encoding="utf-8") as f:
            json.dump(report,f,indent=2,ensure_ascii=False); f.write("\n")
        print(json.dumps({"duplicatesBySource":{k:sum(v["sourcePack"]==k for v in dup) for k in ("TN","KL","AP")},
                          "targetCounts":{k:len(v) for k,v in admin.items()},
                          "selectedRecordCounts":report["selectedRecordCounts"],
                          "outsideDiagnosticWindows":unclassified},indent=2),flush=True)
    print(f"Read-only Puducherry neighbour review complete: {a.output}",flush=True)


if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Stage MH/KA/RJ local district and confirmed duplicate-boundary corrections.

The mask is only the connected, locally corroborated overlap containing the
duplicate, not a replacement statewide boundary. Fail closed on new evidence.
"""
import argparse
from contextlib import ExitStack, closing
import copy
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import polygonize, unary_union
from shapely.prepared import prep

from apply_india_name_corrections import require, read_db, integrity
from check_india_name_lookup import lookup
from review_india_neighbor_pack_boundaries import Pack, PACKS, OLD, CURRENT, SOI, read
from review_india_cross_state_districts import reference_for, area_km2
from review_bihar_foreign_boundaries import feature_list
from stage_uttarakhand_final_names import table, rows, winning_id, expected_lookup, SCHEMA, SHADOWS
from stage_wb_enclave_correction import hole_free, parts, ring_text, polygon, EPS
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains
from validate_geographic_pack import parse_ring

REPORT = "45f0d7ef992b1703ae1c05f23a5fb08ad60dd7d9db60a15661fdec900134046a"
BOUNDARY = "fc391bfaf07210a06032b7521d3f74b9235a8c938cd00182b6c8a455fc9c5b9b"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
# Removal IDs and exact administrative ring IDs (settlement rings checked separately).
REMOVE = {"MH": {2084: None, 33834: [61], 34161: [432], 34207: [525]},
          "KA": {25228: [32]}, "RJ": {3916: None, 36428: [130,131], 36455: [163], 36712: [446,447]}}
DUPLICATES = {"MH": (2084, "KA", 6626, 33834, 5.966),
              "RJ": (3916, "HR", 1736, 36428, 3.726)}
# Initial owner list is retained only for the diagnostic report. Staging
# authorizes exact reviewed ring IDs, not all rings belonging to an owner.
CLIP_OWNERS = {"MH": {34160,34185,34455}, "RJ": {36427,36707,36792}}
OVERLAP_REPORT = "6c2733a79c572cbaf165a86118ee8960aee5a69f1ccf7ed19e2191937cba5e8e"
CLIP_RINGS = {"MH": {400:34160,452:34178,709:34376},
              "RJ": {129:36427,441:36707,527:36792}}
CLIP_COUNTS = {"MH": {400:5,452:1,709:1}, "RJ": {129:6,441:2,527:2}}
CLIP_AREA = {"MH": {400:5.941420723,452:0.001791934,709:0.001791934},
             "RJ": {129:3.724994380,441:3.724994380,527:3.724994380}}
DELETED_RINGS = {"MH": [61,432,525], "KA": [32], "RJ": [130,131,163,446,447]}
STATE_IDS = {"MH":34160,"KA":25341,"RJ":36427,"HR":2536}


def plans(path):
    require(sha256(path)==REPORT,"Wrong neighbour evidence")
    report=read(path)
    require(report["reviewOnly"] and not report["databaseModified"] and
            (report["sourceManifestSha256"],report["currentManifestSha256"],report["boundaryReportSha256"],
             report["priorityEvidenceSha256"],report["referenceSha256"])==(OLD,CURRENT,BOUNDARY,PRIORITY,SOI),
            "Wrong report provenance")
    groups={g["group"]:g for g in report["groups"]}
    out={}
    for code,group in (("MH","MH"),("KA","MH"),("RJ","RJ")):
        g=groups[group]
        require(not g["comparedPacks"][code]["otherLevel4Objects"] and
                g["comparedPacks"][code]["canonicalStateObjectIds"]==[STATE_IDS[code]],"Unexpected state objects")
        rr={v["record"]["id"]:v for v in g["reviewedRecords"] if v["sourcePackId"]==code}
        tt={t["record"]["id"]:t for t in g["targets"] if t["sourcePackId"]==code}
        require(len(rr)=={"MH":14,"KA":2,"RJ":55}[code] and
                set(tt)=={i for i,v in REMOVE[code].items() if v is not None} and set(REMOVE[code])<=rr.keys(),
                "Unexpected reviewed identities")
        for i,gids in REMOVE[code].items():
            if gids is not None:
                require(tt[i]["record"]==rr[i]["record"] and
                        [v["geometryId"] for v in tt[i]["geometryEvidence"]]==gids,"Removal geometry differs")
        require({i for i,v in rr.items() if not v["packChecks"][code]["insideSOI"]}==
                (set() if code=="KA" else ({2084,33834} if code=="MH" else {3916,36428,36712})),
                "Unexpected outside-reference point")
        edits={}
        if code=="RJ":
            t=tt[36455]
            ids=set(t["assignedHierarchyIds"])-{36455}
            require(ids==set(t["containedSettlementIds"]) and len(ids)==51,"Wrong Shivpuri scope")
            for i in ids:
                x=rr[i]; r=x["record"]; v=x["packChecks"][code]
                hits=v["containingAdministrativePolygons"]
                require(r["district"]=="Shivpuri" and r["sub_district"]=="Shahbad Tehsil" and
                        v["insideSOI"] and v["insideCanonicalState"] and
                        [(h["id"],h["name"]) for h in hits if h["level"]=="5" and h["id"]!=36455]
                        ==[(36446,"Baran")] and [h["name"] for h in hits if h["level"]=="6"]==["Shahbad Tehsil"],
                        f"Wrong Baran hierarchy {i}")
                edits[i]={"district":"Baran"}
        if code in DUPLICATES:
            i,other,j,_,_=DUPLICATES[code]; x=rr[i]; r=x["record"]
            v=x["packChecks"][other]
            exact=[e for e in v["identityCandidates"]["exactCoordinateRecords"] if e["id"]==j]
            require(len(exact)==1 and all(exact[0][k]==r[k] for k in ("name","place_type","latitude","longitude"))
                    and exact[0]["state_code"]=="IN-"+other and v["insideSOI"] and v["insideCanonicalState"]
                    and x["packChecks"][code]["lookupWinner"]["id"]==i and v["lookupWinner"]["id"]==j,
                    "No proven exact neighbouring duplicate")
        out[code]={"reviewed":rr,"edits":edits,"targets":tt,"controls":g["controls"]}
    return out


def parity_polygon(text):
    """Polygonize invalid source rings with the app's even-odd containment."""
    ring=parse_ring(text)
    raw=Polygon([(x,y) for y,x in ring])
    if raw.is_valid and not raw.is_empty: return raw
    faces=list(polygonize(unary_union(LineString([(x,y) for y,x in ring]))))
    accepted=[]
    for f in faces:
        p=f.representative_point()
        if contains(ring,p.y,p.x): accepted.append(f)
    g=unary_union(accepted)
    require(not g.is_empty and g.is_valid,"Cannot model invalid source ring using original parity")
    return g


def gate_rings(conn):
    return [r[0] for r in conn.execute("""SELECT g.geometry FROM place_geometry g JOIN place p ON p.id=g.place_id
        WHERE p.place_type='administrative_boundary' AND p.admin_level='4' ORDER BY g.id""")]


def state_model(conn):
    models=[]
    for text in gate_rings(conn):
        g=parity_polygon(text)
        models.append((g,prep(g),parse_ring(text)))
    require(models,"Missing state gate")
    return models


def model_gate(models,y,x):
    p=Point(x,y)
    return any(ready.contains(p) or (ready.covers(p) and contains(ring,y,x))
               for _,ready,ring in models)


def raw_gate(conn,y,x):
    with closing(conn.execute("""SELECT g.geometry FROM place_geometry_rtree r
        JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id
        WHERE r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?
        AND p.place_type='administrative_boundary' AND p.admin_level='4' ORDER BY r.id""",(y,y,x,x))) as cur:
        return any(contains(parse_ring(r[0]),y,x) for r in cur)


def make_mask(p,other):
    i,code,j,foot,max_area=DUPLICATES[p.pack]
    require(other.pack==code,"Wrong neighbour")
    old=p.rows[i]; real=other.rows[j]
    require(all(old[k]==real[k] for k in ("name","place_type","latitude","longitude")) and
            real["state_code"]=="IN-"+code, "Neighbour identity changed")
    # A duplicate may own a settlement polygon: do not discard unique coverage.
    geom=lambda conn,pid: sorted(r[0] for r in conn.execute(
        "SELECT geometry FROM place_geometry WHERE place_id=?",(pid,)))
    own=geom(p.conn,i); dest=geom(other.conn,j)
    require(all(t in dest for t in own),"Duplicate has unverified unique settlement geometry")
    footprint=unary_union([parity_polygon(r[0]) for r in p.conn.execute(
        "SELECT geometry FROM place_geometry WHERE place_id=?",(foot,))])
    home=unary_union([g for g,_,_ in state_model(p.conn)])
    neigh=unary_union([g for g,_,_ in state_model(other.conn)])
    consensus=footprint.intersection(home).intersection(neigh).intersection(other.ref).difference(p.ref)
    pt=Point(old["longitude"],old["latitude"])
    local=[g for g in parts(consensus) if g.contains(pt)]
    require(len(local)==1,"No unique confirmed overlap containing duplicate")
    mask=local[0]
    require(mask.is_valid and 0<area_km2(mask)<=max_area,"Unexpected local mask size")
    require(raw_gate(p.conn,pt.y,pt.x) and raw_gate(other.conn,pt.y,pt.x),"Source gates differ")
    # Preserve every retained representative, even if it is administrative.
    ready=prep(mask)
    hits={k for k,r in p.rows.items() if r["latitude"] is not None and r["longitude"] is not None
          and ready.covers(Point(r["longitude"],r["latitude"]))}
    expected_hits={2084,33834} if p.pack=="MH" else {3916,36428,36712}
    require(hits==expected_hits,f"{p.pack}: unexpected representatives in mask {sorted(hits)}")
    return mask,sorted(hits)


def overlapping_retained_rings(p,mask,geoms,indexes,deleted):
    """Use the same bounding-box and exact parity test in preflight and staging."""
    left,bottom,right,top=mask.bounds
    for gid,owner,text in geoms.values():
        if gid in deleted: continue
        _,lo,hi,xlo,xhi=indexes[gid]
        if hi<bottom or lo>top or xhi<left or xlo>right: continue
        raw=parity_polygon(text)
        overlap=raw.intersection(mask)
        if overlap.area>0:
            yield gid,owner,text,raw,overlap


def encode_clip(raw,mask,gid,code):
    expected=raw.difference(mask)
    require(parts(expected),f"{code}: retained geometry entirely excluded {gid}")
    encoded=[ring_text(q) for q in hole_free(expected)]
    rebuilt=unary_union([polygon(t) for t in encoded])
    require(rebuilt.symmetric_difference(expected).area<=EPS and
            rebuilt.intersection(mask).area<=EPS,"Clip coverage error")
    return encoded,expected,rebuilt


def review_overlaps(p,other):
    """Inventory every retained overlapping ring; never authorize a new owner."""
    code=p.pack
    mask,mask_ids=make_mask(p,other)
    geoms={r[0]:r for r in table(p.conn,"place_geometry")}
    indexes={r[0]:r for r in table(p.conn,"place_geometry_rtree")}
    deleted={g for g,r in geoms.items() if r[1] in REMOVE[code]}
    report=[]
    for gid,owner,text,raw,overlap in overlapping_retained_rings(p,mask,geoms,indexes,deleted):
        record=p.rows[owner]
        y,x=record["latitude"],record["longitude"]
        pt=Point(x,y) if y is not None and x is not None else None
        row={"geometryId":gid,"owner":record,
             "sourceRingSha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
             "sourceRingValid":Polygon([(x,y) for y,x in parse_ring(text)]).is_valid,
             "sourceAreaKm2":area_km2(raw),"overlapAreaKm2":area_km2(overlap),
             "overlapFraction":round(overlap.area/raw.area,12),
             "remainingAreaKm2":area_km2(raw.difference(mask)),
             "ownerRepresentativeInMask":None if pt is None else mask.covers(pt),
             "ownerRepresentativeInsideHomeSOI":None if pt is None else p.ref.covers(pt),
             "ownerRepresentativeInsideOriginalRing":None if pt is None else raw.covers(pt),
             "currentlyAllowed":owner in CLIP_OWNERS[code] and record["place_type"]=="administrative_boundary",
             "settlementGeometry":record["place_type"]!="administrative_boundary"}
        # Preview the encoder for all overlaps, even unapproved owners. No writing
        # to the database or staged pack is permitted in this mode.
        try:
            encoded,expected,rebuilt=encode_clip(raw,mask,gid,code)
            row.update({"previewPassed":True,"replacementRingCount":len(encoded),
                        "previewSymmetricDifferenceSqDegrees":rebuilt.symmetric_difference(expected).area,
                        "previewMaskOverlapSqDegrees":rebuilt.intersection(mask).area})
        except Exception as exc:
            row.update({"previewPassed":False,"previewError":f"{type(exc).__name__}: {exc}"})
        report.append(row)
    report.sort(key=lambda r:r["geometryId"])
    return {"packId":code,"sourceSha256":PACKS[code][4],
            "localExclusionKm2":area_km2(mask),"mask":mapping(mask),
            "maskRepresentativeIds":mask_ids,
            "removedGeometryIds":sorted(deleted),"retainedOverlappingRings":report,
            "unapprovedGeometryIds":[r["geometryId"] for r in report if not r["currentlyAllowed"]],
            "failedPreviewGeometryIds":[r["geometryId"] for r in report if not r["previewPassed"]],
            "canonicalStateRingFound":any(r["owner"]["id"]==STATE_IDS[code] for r in report)}


def reviewed_overlap_plan(path):
    require(sha256(path)==OVERLAP_REPORT,"Wrong reviewed overlap report")
    report=read(path)
    require(report["reviewOnly"] is True and report["databaseModified"] is False and
            report["releasePublished"] is False and
            (report["sourceManifestSha256"],report["neighborReportSha256"],report["referenceSha256"])==
            (CURRENT,REPORT,SOI) and set(report["packs"])==set(CLIP_RINGS),"Wrong overlap provenance")
    for code,e in report["packs"].items():
        evidence=e["retainedOverlappingRings"]
        require(e["packId"]==code and e["sourceSha256"]==PACKS[code][4] and
                e["maskRepresentativeIds"]==({"MH":[2084,33834],"RJ":[3916,36428,36712]}[code]) and
                e["removedGeometryIds"]==DELETED_RINGS[code] and e["canonicalStateRingFound"] and
                not e["failedPreviewGeometryIds"] and
                e["unapprovedGeometryIds"]==({"MH":[452,709],"RJ":[]}[code]),
                f"{code}: unexpected overlap report scope")
        require(len(evidence)==len(CLIP_RINGS[code]) and
                {v["geometryId"]:v["owner"]["id"] for v in evidence}==CLIP_RINGS[code],
                f"{code}: unexpected overlapping ring identities")
        for v in evidence:
            gid=v["geometryId"]; r=v["owner"]
            require(r["place_type"]=="administrative_boundary" and r["state_code"]=="IN-"+code and
                    r["admin_level"] in ("4","5","6") and v["previewPassed"] is True and
                    v["settlementGeometry"] is False and v["ownerRepresentativeInMask"] is False and
                    v["remainingAreaKm2"]>0 and v["overlapAreaKm2"]==CLIP_AREA[code][gid] and
                    v["replacementRingCount"]==CLIP_COUNTS[code][gid] and
                    v["previewSymmetricDifferenceSqDegrees"]<=EPS and
                    v["previewMaskOverlapSqDegrees"]<=EPS,
                    f"{code}: unverified overlap geometry {gid}")
            if r["admin_level"]!="4":
                require(v["ownerRepresentativeInsideHomeSOI"] is True and
                        v["ownerRepresentativeInsideOriginalRing"] is True,
                        f"{code}: retained lower-level representative not corroborated {gid}")
    return report["packs"]


def verify_clip_scope(p,mask,geoms,indexes,deleted,approved):
    """Before creating a candidate, prove the exact reviewed geometry scope."""
    code=p.pack
    require(sorted(deleted)==DELETED_RINGS[code],f"{code}: removed geometry IDs differ")
    if mask is None:
        require(approved is None and code=="KA","Missing local mask")
        return {}
    require(approved is not None,f"{code}: missing reviewed overlap evidence")
    reviewed_mask=shape(approved["mask"])
    require(reviewed_mask.is_valid and mask.symmetric_difference(reviewed_mask).area<=EPS and
            abs(area_km2(mask)-approved["localExclusionKm2"])<=1e-6,
            f"{code}: local mask differs from review")
    evidence={v["geometryId"]:v for v in approved["retainedOverlappingRings"]}
    cuts={}
    for gid,owner,text,raw,overlap in overlapping_retained_rings(p,mask,geoms,indexes,deleted):
        require(CLIP_RINGS[code].get(gid)==owner,
                f"{code}: unreviewed overlapping geometry {gid}, owner {owner}")
        v=evidence[gid]
        require(p.rows[owner]==v["owner"] and
                hashlib.sha256(text.encode("utf-8")).hexdigest()==v["sourceRingSha256"] and
                abs(area_km2(overlap)-v["overlapAreaKm2"])<=1e-6,
                f"{code}: geometry {gid} differs from reviewed evidence")
        encoded,expected,_=encode_clip(raw,mask,gid,code)
        require(len(encoded)==v["replacementRingCount"] and
                abs(area_km2(expected)-v["remainingAreaKm2"])<=1e-6,
                f"{code}: geometry {gid} encoding differs from preview")
        cuts[gid]=(owner,encoded,v["sourceRingValid"],area_km2(overlap))
    require(set(cuts)==set(CLIP_RINGS[code]),f"{code}: exact overlap set differs")
    return cuts

def apply(p,db,plan,mask,approved):
    code=p.pack; remove=REMOVE[code]; edits=plan["edits"]; orig=p.rows
    require(all(orig[i]==v["record"] for i,v in plan["reviewed"].items()),"Source row differs")
    if code=="RJ":
        require({i for i,r in orig.items() if r["district"]=="Shivpuri"}==set(edits)|{36455} and
                {i for i,r in orig.items() if r["sub_district"]=="Rewari"}=={3916,36428,36712},
                "Unexpected Rajasthan assignment scope")
    if code=="MH":
        require({i for i,r in orig.items() if r["district"]=="Karnataka - Maharashtra border"}=={2084,33834} and
                not any(r["district"]=="Seoni" or r["sub_district"]=="Kurai Tahsil" for r in orig.values()),
                "Unexpected Maharashtra assignment scope")
    if code=="KA":
        require(not any(r["district"]=="Karnataka - Maharashtra border" for r in orig.values()),"Unexpected KA assignment")
    geoms={r[0]:r for r in table(p.conn,"place_geometry")}
    indexes={r[0]:r for r in table(p.conn,"place_geometry_rtree")}
    deleted={g for g,r in geoms.items() if r[1] in remove}
    for i,gids in remove.items():
        if gids is not None:
            require(sorted(g for g in deleted if geoms[g][1]==i)==gids,"Removed admin ownership differs")
    cuts=verify_clip_scope(p,mask,geoms,indexes,deleted,approved)
    expected_geoms={g:r for g,r in geoms.items() if g not in deleted}
    expected_rows={i:dict(r,**edits.get(i,{})) for i,r in orig.items() if i not in remove}
    clipped={}; replacement={}; nextid=max(geoms)+1
    shutil.copyfile(db.parent.parent/f"{code}.db",db)
    with closing(sqlite3.connect(db)) as c:
        c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA secure_delete=ON")
        with c:
            for i,values in edits.items():
                require(c.execute("UPDATE place SET district=? WHERE id=? AND district='Shivpuri'",
                                  (values["district"],i)).rowcount==1,"District update failed")
            for g in sorted(deleted):
                c.execute("DELETE FROM place_geometry_rtree WHERE id=?",(g,))
                c.execute("DELETE FROM place_geometry WHERE id=?",(g,))
            for i in sorted(remove):
                require(c.execute("DELETE FROM place WHERE id=?",(i,)).rowcount==1,"Place removal failed")
            if mask is not None:
                for gid,(owner,encoded,source_valid,removed_area) in cuts.items():
                    c.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,))
                    c.execute("DELETE FROM place_geometry WHERE id=?",(gid,))
                    expected_geoms.pop(gid)
                    newids=[]
                    for n,text2 in enumerate(encoded):
                        new_id=gid if n==0 else nextid
                        if n: nextid+=1
                        xmin,ymin,xmax,ymax=polygon(text2).bounds
                        c.execute("INSERT INTO place_geometry VALUES(?,?,?)",(new_id,owner,text2))
                        c.execute("INSERT INTO place_geometry_rtree VALUES(?,?,?,?,?)",(new_id,ymin,ymax,xmin,xmax))
                        replacement[new_id]=(new_id,owner,text2)
                        newids.append(new_id)
                    clipped[gid]={"placeId":owner,"newGeometryIds":newids,"sourceRingValid":source_valid,
                                  "removedAreaKm2":removed_area}
                require(any(v["placeId"]==STATE_IDS[code] for v in clipped.values()),"Canonical state not clipped")
            require(c.execute("UPDATE pack_meta SET value='5' WHERE key='pack_version' AND value='4'").rowcount==1,
                    "Version update failed")
        c.execute("VACUUM"); integrity(c)
        require(rows(c)==expected_rows,"Unexpected place data")
        cols=[v[1] for v in p.conn.execute("PRAGMA table_info(place)")]
        expected_full=[]
        for r in table(p.conn,"place"):
            i=r[cols.index("id")]
            if i in remove: continue
            v=list(r)
            for field,val in edits.get(i,{}).items(): v[cols.index(field)]=val
            expected_full.append(tuple(v))
        require(table(c,"place")==expected_full,"Unexpected complete place rows")
        expected_geoms.update(replacement)
        require({r[0]:r for r in table(c,"place_geometry")}==expected_geoms,"Unexpected geometry data")
        actual_indexes={r[0]:r for r in table(c,"place_geometry_rtree")}
        require(set(actual_indexes)==set(expected_geoms),"RTree ownership mismatch")
        require(all(actual_indexes[g]==r for g,r in indexes.items() if g not in deleted and g not in clipped),
                "Unapproved RTree change")
        for g,r in replacement.items():
            _,ymin,ymax,xmin,xmax=actual_indexes[g]
            l,b,rr,t=polygon(r[2]).bounds
            require(ymin<=b<=t<=ymax and xmin<=l<=rr<=xmax,"Invalid new RTree bounds")
        meta=dict(p.conn.execute("SELECT key,value FROM pack_meta")); meta["pack_version"]="5"
        require(dict(c.execute("SELECT key,value FROM pack_meta"))==meta,"Unexpected metadata")
        schema=p.conn.execute(SCHEMA).fetchall()
        require(c.execute(SCHEMA).fetchall()==schema,"Schema changed")
        for kind,name,_,_ in schema:
            if kind=="table" and name not in {"place","place_geometry","place_geometry_rtree","pack_meta"}|SHADOWS:
                require(table(c,name)==table(p.conn,name),f"Unexpected table change: {name}")
    return expected_rows,sorted(deleted),clipped,len(expected_geoms)


def verify_geometry(p,other,db,mask,expected):
    old=state_model(p.conn)
    with closing(read_db(db)) as c:
        new=state_model(c)
        a=unary_union([g for g,_,_ in old]); b=unary_union([g for g,_,_ in new])
        wanted=a if mask is None else a.difference(mask)
        require(b.symmetric_difference(wanted).area<=EPS,"State gate area changed outside approved mask")
        count=0
        for r in expected.values():
            y,x=r["latitude"],r["longitude"]
            if y is None or x is None: continue
            require(model_gate(old,y,x)==model_gate(new,y,x),f"Retained state gate changed {r['id']}")
            count+=1
        samples_inside=samples_outside=0
        if mask is not None:
            i,_,j,_,_=DUPLICATES[p.pack]; r=p.rows[i]; y,x=r["latitude"],r["longitude"]
            require(not raw_gate(c,y,x) and raw_gate(other.conn,y,x) and winning_id(other.conn,y,x)==j,
                    "Duplicate coordinate not exclusively resolved to its verified neighbour")
            l,b0,rr,t=mask.bounds
            dx=(rr-l)/20; dy=(t-b0)/20
            for iy in range(-2,22):
                for ix in range(-2,22):
                    x=l+(ix+.5)*dx; y=b0+(iy+.5)*dy
                    pt=Point(x,y)
                    if mask.boundary.distance(pt)<1e-8: continue
                    before=raw_gate(p.conn,y,x); after=raw_gate(c,y,x)
                    if mask.contains(pt):
                        require(before and not after and raw_gate(other.conn,y,x),"Mask interior gate mismatch")
                        samples_inside+=1
                    else:
                        require(before==after,"Nearby state gate changed")
                        samples_outside+=1
            require(samples_inside and samples_outside,"Missing mask controls")
    return count,samples_inside,samples_outside


def stage(p,other,dest,entry,plan,approved):
    code=p.pack; mask=None; mask_ids=[]
    if code in DUPLICATES:
        mask,mask_ids=make_mask(p,other)
        (dest/f"{code}-local-exclusion.geojson").write_text(json.dumps(mapping(mask))+"\n")
    db=dest/f"{code}.db"
    expected,deleted,clipped,gc=apply(p,db,plan,mask,approved)
    require(gc=={"MH":949,"KA":601,"RJ":545}[code],f"{code}: unexpected geometry count after clipping")
    count,inside,outside=verify_geometry(p,other,db,mask,expected)
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                    "--expected-pack-id",code,"--expected-state-code","IN-"+code],check=True)
    points=[(str(i),v["record"]["latitude"],v["record"]["longitude"]) for i,v in sorted(plan["reviewed"].items())]
    points += [(v["label"],v["latitude"],v["longitude"]) for v in plan["controls"]]
    if approved is not None:
        # Explicit control at every affected retained lower-level owner.
        for v in approved["retainedOverlappingRings"]:
            r=v["owner"]
            if r["admin_level"]!="4":
                points.append((f"retained admin {r['id']} {r['name']}",r["latitude"],r["longitude"]))
    regressions=[]
    with closing(read_db(db)) as c:
        for label,y,x in points:
            old_id=winning_id(p.conn,y,x); new_id=winning_id(c,y,x)
            before=lookup(db.parent.parent/f"{code}.db",y,x).strip()
            after=lookup(db,y,x).strip()
            require(before==expected_lookup(before,old_id,p.rows),"Baseline display/winner mismatch")
            in_mask=mask is not None and mask.contains(Point(x,y))
            if in_mask:
                require(after=="resolution_method: outside_pack" and new_id is None,"Excluded point still resolves")
            elif old_id!=new_id:
                require(code in DUPLICATES and old_id==DUPLICATES[code][0] and new_id in expected,
                        f"Unapproved winner change {label}")
                require(after==expected_lookup(after,new_id,expected),"Unexpected changed fallback output")
            else:
                require(after==expected_lookup(before,new_id,expected),f"Unexpected display change {label}")
            regressions.append({"label":label,"latitude":y,"longitude":x,"oldWinnerId":old_id,"newWinnerId":new_id,
                                "excludedByMask":in_mask,"before":before,"after":after})
    arc=dest/f"{code}.db.gz"; gzip_deterministic(db,arc)
    require(gzip_matches(db,arc),"Gzip round trip failed")
    new=dict(entry,version=5,sha256=sha256(arc),compressedBytes=arc.stat().st_size,uncompressedBytes=db.stat().st_size)
    (dest/f"{code}-coordinate-regressions.json").write_text(json.dumps(regressions,indent=2,ensure_ascii=False)+"\n")
    (dest/f"{code}-changes.json").write_text(json.dumps({"removed":[p.rows[i] for i in sorted(REMOVE[code])],
        "updated":[{"original":p.rows[i],"fields":v} for i,v in sorted(plan["edits"].items())]},indent=2,ensure_ascii=False)+"\n")
    qa={"entry":new,"sourceVersion":4,"sourceSha256":entry["sha256"],"sourceRecords":len(p.rows),
        "records":len(expected),"changedRecords":len(plan["edits"]),"removedRecords":len(REMOVE[code]),
        "sourceGeometryRows":PACKS[code][3],"geometryRows":gc,"deletedGeometryIds":deleted,
        "clippedGeometryIds":clipped,"localExclusionKm2":0 if mask is None else area_km2(mask),
        "maskRepresentativeIds":mask_ids,"maskGeoJsonSha256":sha256(dest/f"{code}-local-exclusion.geojson") if mask is not None else None,
        "coordinateReportSha256":sha256(dest/f"{code}-coordinate-regressions.json"),"retainedRepresentativeChecks":count,"maskInteriorSamples":inside,
        "nearbyExteriorSamples":outside,"coordinateRegressions":len(regressions),
        "stateGateDifferenceVerified":True,"schemaAndOtherRowsUnchanged":True,"geographicValidatorPassed":True,
        "gzipRoundTripPassed":True}
    print(f"PASS {code}: {len(expected)} retained places, {len(clipped)} clipped rings, {len(regressions)} coordinate checks",flush=True)
    return new,qa


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("release-dir","current-manifest","neighbor-report","soi-states"):
        p.add_argument("--"+key,type=Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir",type=Path,help="stage a candidate")
    mode.add_argument("--overlap-report",type=Path,help="read-only full overlap inventory and encoding preview")
    p.add_argument("--reviewed-overlaps",type=Path,help="required approved overlap report for staging")
    a=p.parse_args()
    require((a.output_dir is not None)==(a.reviewed_overlaps is not None),
            "Staging requires --reviewed-overlaps; inventory mode does not")
    approved=reviewed_overlap_plan(a.reviewed_overlaps) if a.reviewed_overlaps else {}
    output=a.output_dir or a.overlap_report
    require(not output.exists(),"Choose a fresh output path")
    require(sha256(a.release_dir/"manifest.json")==OLD and sha256(a.current_manifest)==CURRENT
            and sha256(a.soi_states)==SOI,"Wrong pinned inputs")
    original={x["id"]:x for x in read(a.release_dir/"manifest.json")["packs"]}
    manifest=read(a.current_manifest); current={x["id"]:x for x in manifest["packs"]}
    require(len(original)==len(current)==36 and original.keys()==current.keys() and
            {k for k in current if current[k]!=original[k]}=={"UK","JK","AS","CG","GJ","OD"},
            "Unexpected manifest delta")
    plan=plans(a.neighbor_report)
    refs=feature_list(a.soi_states)
    merged=copy.deepcopy(manifest)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".local-border-stage-",dir=output.parent) as tmp, ExitStack() as stack:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        packs={k:Pack(stack,root,a.release_dir,k,current[k],reference_for(refs,PACKS[k][0]))
               for k in ("MH","KA","RJ","HR")}
        if a.overlap_report is not None:
            evidence={}
            for k,other in (("MH","KA"),("RJ","HR")):
                print(f"Reviewing all {k} retained rings overlapping the local mask...",flush=True)
                v=review_overlaps(packs[k],packs[other])
                evidence[k]=v
                print(json.dumps({key:v[key] for key in ("packId","localExclusionKm2",
                          "maskRepresentativeIds","unapprovedGeometryIds","failedPreviewGeometryIds",
                          "canonicalStateRingFound")},indent=2),flush=True)
                for item in v["retainedOverlappingRings"]:
                    r=item["owner"]
                    print(f"  geometry {item['geometryId']}: {r['id']} {r['name']} "
                          f"(level {r['admin_level']}); overlap {item['overlapAreaKm2']} km2; "
                          f"allowed={item['currentlyAllowed']}; preview={item['previewPassed']}",flush=True)
            report={"sourceManifestSha256":CURRENT,"neighborReportSha256":REPORT,
                    "referenceSha256":SOI,"packs":evidence,"reviewOnly":True,
                    "databaseModified":False,"releasePublished":False,
                    "note":"Inventory and encoding preview only; no new clip owner authorized."}
            temp=root/"overlap-report.json"
            temp.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
            temp.rename(a.overlap_report)
            print(f"Read-only overlap review complete: {a.overlap_report}",flush=True)
            return
        qa={}
        for k,other in (("MH","KA"),("KA",None),("RJ","HR")):
            print(f"Staging {k} local correction...",flush=True)
            entry,qa[k]=stage(packs[k],packs.get(other),dest,current[k],plan[k],approved.get(k))
            next(x for x in merged["packs"] if x["id"]==k).update(entry)
        require({x["id"] for x,y in zip(merged["packs"],manifest["packs"]) if x!=y}==set(REMOVE),"Manifest scope differs")
        merged["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest/"manifest.json").write_text(json.dumps(merged,indent=2)+"\n")
        report={"sourceManifestSha256":CURRENT,"neighborReportSha256":REPORT,"referenceSha256":SOI,
                "overlapReportSha256":OVERLAP_REPORT,"candidateManifestSha256":sha256(dest/"manifest.json"),"changedPackIds":list(qa),
                "unchangedPackCount":33,"packs":qa,"reviewOnly":True,"releasePublished":False,
                "note":"Conservative local corroborated masks, not a complete surveyed border correction. TN/PY/KL deferred."}
        (dest/"publication-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        dest.rename(a.output_dir)
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Read-only cross-check of the SOI public village-point snapshot. No release writes."""
import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import csv, hashlib, json, math, sqlite3, unicodedata
from pathlib import Path
from scipy.spatial import cKDTree
import pyarrow.parquet as pq
from enrich_arunachal_habitations import admin, norm, latin, xyz, chord, lookup, verify_v4, load_overture
from apply_arunachal_review import boundaries, rows
from review_arunachal_pmgsy import read_habitations
from test_locality_lookup import SETTLEMENT_TYPES, distance_meters
from audit_india_names import sha256

SOURCE = 'https://github.com/ramSeraph/indian_admin_boundaries/releases/download/villages/SOI_VILLAGE_POINT.geojsonl.7z'
ARCHIVE_SHA = 'e09ce17545cf0a546ca7523c44ca0e245a69b5be8592f62f9fc3fb4c40a6651e'
EXTRACT_SHA = 'b23d346138ea3733d001b851d2f6fffed97a42d44e3d122c6b9388fa90393043'
RADIUS = 150

def namekey(s):
    return norm(''.join(c for c in unicodedata.normalize('NFKD', str(s or '')) if not unicodedata.combining(c)))

def namegroups(records):
    out = defaultdict(list)
    for a in records: out[namekey(a['name'])].append(a)
    return out

def tree(records):
    return cKDTree([xyz(r['latitude'],r['longitude']) for r in records])

def distance(a,b):
    return distance_meters(a['latitude'],a['longitude'],b['latitude'],b['longitude'])

def nearby(records,t,p,radius=RADIUS):
    return [records[i] for i in t.query_ball_point(xyz(p['latitude'],p['longitude']),chord(radius))]

def region(conn,p):
    b=boundaries(conn,p['latitude'],p['longitude'])
    ds=[n for _,n,k in b if k=='5']; cs=[n for _,n,k in b if k=='6']
    if len(ds)!=1 or len(cs)!=1 or not any(k=='4' and n=='Arunachal Pradesh' for _,n,k in b): return None
    return (ds[0],cs[0])

def rival(records,t,p,key,skip_ids=()):
    return [r for r in nearby(records,t,p) if namekey(r['name'])!=key and r.get('id') not in skip_ids]

def label(n): return n.removeprefix('Approximate nearby: ').split(' (')[0]

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('archive','points','baseline','lgd','pmgsy','overture','register','name-ledger','school-ledger','output'): a.add_argument('--'+n,type=Path,required=True)
    a=a.parse_args()
    assert sha256(a.archive)==ARCHIVE_SHA,'unexpected archive'
    assert sha256(a.points)==EXTRACT_SHA,'unexpected Arunachal extract'
    for p,h in ((a.lgd,'ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c'),(a.pmgsy,'c5dddd6ae35f7d46647576b58d332ecff92a9a4bec87eeef6da08231b738f792'),(a.overture,'49e195d859648056025654fab336ff98c5fc6c36d186b9db9c320d033d6bee3a')): assert sha256(p)==h,p.name
    assert sha256(a.register)=='b1294905e7ef36e962520a64a61b391273c9ab4429b18607e5aa66953b7c3a7a'
    def semantic_digest(v):
        return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    keys=('id','name','currentDisplayName','district','sub_district','latitude','longitude','bhuvanObservations')
    assert semantic_digest([{k:r.get(k) for k in keys} for r in json.loads(a.name_ledger.read_text())['records']])=='c19b1fe8961608dcf9f765b79761966451dd524536b1fe2e97d5d84bc4f28e70'
    assert semantic_digest(json.loads(a.school_ledger.read_text()))=='ac1f0582350e5afc41ac7cf748f5bc93024d560548158e5aaed9cd416c3847fa'
    conn=sqlite3.connect(a.baseline.resolve().as_uri()+'?mode=ro',uri=True); verify_v4(conn);conn.create_function('haversine',4,distance_meters)
    pts=[]
    for line in a.points.open():
        f=json.loads(line); p=f['properties']; lon,lat=f['geometry']['coordinates']; assert f['geometry']['type']=='Point' and (p.get('lgd_state_code')==12 or str(p.get('state','')).strip().upper()=='ARUNACHAL PRADESH')
        pts.append(dict(id=p['objectid_12'],name=p['vill_name_c'] or p['vill_name'],latitude=lat,longitude=lon,sourceDistrict=p['district'],sourceDistrictCode=str(p['lgd_district_code'])))
    assert len(pts)==3424 and len({p['id'] for p in pts})==3424
    roster=defaultdict(list)
    for r in pq.read_table(a.lgd,filters=[('state_code','=','12')]).to_pylist():
        if r['village_status']=='Inhabitant' and r['village_category']=='Rural':roster[namekey(r['village_name'])].append(r)
    old=[r for r in rows(conn).values() if r['place_type'] in SETTLEMENT_TYPES and r['latitude'] is not None]
    oldlabel=[dict(r,name=label(r['name'])) for r in old]; knownold=[r for r in oldlabel if r['name']!='Locality name unavailable']
    reg=list(csv.DictReader(a.register.open())); assert len(reg)==1589
    for r in reg:
        r.update(id=int(r['id']),latitude=float(r['latitude']),longitude=float(r['longitude']))
    codes={r['lgdVillageCode']:r for r in reg}; assert len(codes)==1589
    school=json.loads(a.school_ledger.read_text()); groups=school['candidateIdsByDecision']; assert sha256(a.register)==school['candidateRegisterSha256']
    prior=set(groups['priorSoiCorroborated']+groups['newSchoolCorroborated']+groups['schoolAdminDiscrepancyResolved']); held=set(groups['explicitPolygonConflict']); assert len(prior)==158 and len(held)==8
    pm=[dict(name=p['HAB_NAME'],latitude=p['latitude'],longitude=p['longitude']) for p in read_habitations(a.pmgsy)]
    over=load_overture(a.overture)
    pg,og,rg,eg=namegroups(pts),namegroups(over),namegroups(reg),namegroups(knownold)
    pmg=namegroups(pm); ptree,otree,rtree,etree,pmtree=map(tree,(pts,over,reg,oldlabel,pm))
    initial=Counter(); pm_candidates=[]; new_candidates=[]; skipped=[]
    for p in pts:
        k=namekey(p['name']); rs=[r for r in roster[k] if r['district_code']==p['sourceDistrictCode']]
        if not latin(p['name']):initial['invalid_label']+=1;continue
        if len(rs)!=1:initial['no_unique_same_source_district_lgd_match']+=1;continue
        r=rs[0]; area=region(conn,p)
        if not area or tuple(map(admin,area))!=(admin(r['district_name']),admin(r['subdistrict_name'])):initial['current_admin_polygon_mismatch_or_missing']+=1;continue
        code=r['village_code']; out=dict(p,lgdCode=code,lgdName=r['village_name'],district=area[0],subdistrict=area[1]);
        if code in codes:
            cand=codes[code]; d=distance(p,cand);out.update(candidateId=cand['id'],distanceMetres=round(d,2));
            if d>RADIUS:initial['pmgsy_farther']+=1;continue
            initial['pmgsy_within_150m']+=1
            reasons=[]
            if cand['id'] in held:reasons.append('prior_explicit_polygon_conflict')
            if rival(pts,ptree,p,k) or rival(pts,ptree,cand,k):reasons.append('competing_soi_name_within_150m')
            if len([s for s in pg[k] if distance(s,cand)<=RADIUS])!=1:reasons.append('multiple_same_name_soi_points_near_candidate')
            out.update(priorCorroborated=cand['id'] in prior,decision='held' if reasons else 'corroborated',reasons=reasons); pm_candidates.append(out);continue
        if eg.get(k):
            d=min(distance(p,e) for e in eg[k]);initial['existing_same_name_within_150m' if d<=RADIUS else 'existing_same_name_farther']+=1;continue
        if nearby(oldlabel,etree,p):initial['new_name_near_existing_point']+=1;continue
        initial['new_lgd_candidate']+=1
        reasons=[]
        if len(roster[k])!=1:reasons.append('nonunique_statewide_lgd_name')
        if len(pg[k])!=1:reasons.append('nonunique_soi_name')
        if rg.get(k):reasons.append('existing_experimental_name')
        if nearby(reg,rtree,p):reasons.append('experimental_point_within_150m')
        if lookup(conn,p['latitude'],p['longitude'])[1]=='polygon':reasons.append('existing_settlement_polygon')
        if rival(pts,ptree,p,k):reasons.append('competing_soi_name_within_150m')
        if rival(pm,pmtree,p,k):reasons.append('competing_pmgsy_name_within_150m')
        if rival(over,otree,p,k):reasons.append('competing_overture_name_within_150m')
        if pmg[k] and not any(distance(p,m)<=RADIUS for m in pmg[k]):reasons.append('same_name_pmgsy_coordinates_farther')
        if og[k] and not any(distance(p,m)<=RADIUS for m in og[k]):reasons.append('same_name_overture_coordinates_farther')
        if any(SequenceMatcher(None,k,namekey(e['name'])).ratio()>=.85 for e in nearby(oldlabel,etree,p,3000) if e['name']!='Locality name unavailable'):reasons.append('similar_old_name_within_3km')
        if any(SequenceMatcher(None,k,namekey(e['name'])).ratio()>=.85 for e in nearby(reg,rtree,p,3000)):reasons.append('similar_experimental_name_within_3km')
        corroborated=any(distance(p,m)<=RADIUS for m in pmg[k]);out.update(decision='held' if reasons else ('pmgsy_corroborated_new' if corroborated else 'soi_lgd_only_new'),reasons=reasons);new_candidates.append(out)
    assert sum(initial.values())==len(pts)
    # Keep every old identity in the original ledger; nearby evidence is not exact identity.
    pending=[]
    for r in json.loads(a.name_ledger.read_text())['records']:
        ns=sorted(nearby(pts,ptree,r),key=lambda p:distance(p,r));
        if not ns:continue
        p=ns[0];k=namekey(p['name']);area=region(conn,p); rr=[x for x in roster[k] if admin(x['district_name'])==admin(r['district']) and admin(x['subdistrict_name'])==admin(r['sub_district'])];
        reasons=[]; # The ledger field is historical provenance, not necessarily the v4 display label.
        current=r['currentDisplayName']; oldapprox=current.startswith('Approximate nearby: ')
        if len(ns)!=1:reasons.append('multiple_nearby_soi_points')
        if len(rr)!=1:reasons.append('no_unique_current_lgd_name_and_admin_match')
        if not area or tuple(map(admin,area))!=(admin(r['district']),admin(r['sub_district'])):reasons.append('point_admin_conflict')
        if oldapprox and namekey(label(current))!=k:reasons.append('different_previous_approximate_name')
        if not oldapprox:
            # Distinguish a precise named settlement already stored at another record.
            if any(x['id']!=r['id'] and x['name']!='Locality name unavailable' and namekey(x['name'])!=k for x in nearby(oldlabel,etree,p)):reasons.append('competing_existing_name_within_150m')
            if rival(pm,pmtree,p,k):reasons.append('competing_pmgsy_name_within_150m')
            # An Overture copy of the original unresolved OSM point is not independent conflicting evidence.
            if any(not (namekey(o['name'])==namekey(r['name']) and distance(o,r)<=1) for o in rival(over,otree,p,k)):reasons.append('competing_overture_name_within_150m')
            if eg.get(k) and not any(distance(p,x)<=RADIUS for x in eg[k]):reasons.append('different_existing_same_name_point')
            if pmg[k] and not any(distance(p,x)<=RADIUS for x in pmg[k]):
                # Allow review context, not an automatic override.
                reasons.append('same_name_pmgsy_coordinates_farther')
            if og[k] and not any(distance(p,x)<=RADIUS for x in og[k]):reasons.append('same_name_overture_coordinates_farther')
            obs=[p['observedName'] for p in r.get('bhuvanObservations',[]) if p.get('observedName')]
            if obs and not any(namekey(x)==k for x in obs):reasons.append('different_prior_bhuvan_label')
        decision='held' if reasons else ('retain_approximate_corroborated' if oldapprox else 'propose_approximate_name')
        pending.append(dict(id=r['id'],currentDisplayName=current,district=r['district'],subdistrict=r['sub_district'],matches=[dict(q,distanceMetres=round(distance(r,q),2)) for q in ns],lgdMatches=[dict(code=x['village_code'],name=x['village_name']) for x in rr],decision=decision,reasons=reasons,proposedName='Approximate nearby: '+rr[0]['village_name'] if decision=='propose_approximate_name' else None))
    newly={r['candidateId'] for r in pm_candidates if r['decision']=='corroborated' and not r['priorCorroborated']};
    summary=dict(sourcePoints=len(pts),initialScreen=dict(initial),pmgsyDecisions=dict(Counter(r['decision'] for r in pm_candidates)),newPmgsyCorroborated=len(newly),priorPmgsyCorroborated=len(prior),combinedPmgsyCorroborated=len(prior|newly),remainingPmgsy=len(reg)-len(prior|newly),newVillageDecisions=dict(Counter(r['decision'] for r in new_candidates)),pendingNameDecisions=dict(Counter(r['decision'] for r in pending)))
    report=dict(reviewOnly=True,releaseReady=False,source=SOURCE,sourceSha256=ARCHIVE_SHA,pointExtractSha256=sha256(a.points),summary=summary,pmgsyCandidates=pm_candidates,newVillageCandidates=new_candidates,pendingNameEvidence=pending,newlyCorroboratedPmgsyIds=sorted(newly),notes='Only cross-source review; never changes original coordinates, geometry, names or release. Approximate label proposals do not verify identity. Original unresolved ledger retained. Source redistribution rights still need verification.')
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()

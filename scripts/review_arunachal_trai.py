#!/usr/bin/env python3
"""Cross-check existing reviewed points against TRAI Annexure II, without copying TRAI locations into a pack."""
import argparse, csv, json, re, sqlite3
from collections import Counter, defaultdict
from pathlib import Path
import fitz
import pyarrow.parquet as pq
from audit_india_names import sha256
from enrich_arunachal_habitations import verify_v4, admin, latin
from review_arunachal_soi_points import namekey, distance, tree, nearby, region, rival
SOURCE='https://trai.gov.in/sites/default/files/2024-09/Recommendations_23092023.pdf'
SHA='e94b28999b4b52545389ea5ae216a4da96f29aaa1cf91c33e7af5f3043e31528'
def extract(pdf):
    doc=fitz.open(pdf); result=[]
    for i in range(136,len(doc)):
        tables=doc[i].find_tables().tables
        rs=[r for t in tables if t.col_count==13 for r in t.extract() if r[0] and r[0].isdigit()]
        if not rs: raise ValueError(f'Missing table on PDF page {i+1}')
        for r in rs:
            if int(r[0])>2834:break
            assert ' '.join(r[1].split()).lower() in ('arunachal pradesh','arunachal','arpruandaecshhal','pradesh arunachal pradesh')
            result.append(dict(serial=int(r[0]),page=i+1,district=' '.join(r[2].split()),subdistrictCode=r[3].zfill(5),subdistrict=' '.join(r[4].split()),name=' '.join(r[5].split()),code=r[6],latitude=r[11],longitude=r[12]))
        else:continue
        break
    assert [r['serial'] for r in result]==list(range(1,len(result)+1))
    assert len(result)==2834
    return result
def rows_with_coordinates(raw):
    out=[]
    for r in raw:
        try: lat,lon=float(r['latitude']),float(r['longitude'])
        except (ValueError,TypeError):continue
        if not (26.5<=lat<=29.6 and 91<=lon<=97.6):continue
        if not r['name']:continue
        out.append(dict(r,latitude=lat,longitude=lon))
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('pdf','baseline','lgd','register','school-ledger','soi-review','name-ledger','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    assert sha256(a.pdf)==SHA
    assert sha256(a.register)=='b1294905e7ef36e962520a64a61b391273c9ab4429b18607e5aa66953b7c3a7a'
    assert sha256(a.soi_review)=='da3caef8e9c7405f2588574e07fc4f13d7fc24ef28f7b4ce8dc114d6ebe5e2a5'
    assert sha256(a.lgd)=='ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c'
    raw=extract(a.pdf)
    points=rows_with_coordinates(raw); ptree=tree(points)
    print(f'TRAI {len(raw)} rows; {len(points)} coordinate rows',flush=True)
    lgd={r['village_code']:r for r in pq.read_table(a.lgd,filters=[('state_code','=','12')]).to_pylist() if r['village_status']=='Inhabitant' and r['village_category']=='Rural'}
    bycode=defaultdict(list)
    for r in points:bycode[r['code']].append(r)
    conn=sqlite3.connect(a.baseline.resolve().as_uri()+'?mode=ro',uri=True);verify_v4(conn)
    soi=json.loads(a.soi_review.read_text()); school=json.loads(a.school_ledger.read_text())['candidateIdsByDecision']
    prior=set(school['priorSoiCorroborated']+school['newSchoolCorroborated']+school['schoolAdminDiscrepancyResolved']+soi['newlyCorroboratedPmgsyIds'])
    held=set(school['explicitPolygonConflict'])
    def check(r,code,district,subdistrict):
        ref=lgd.get(code)
        if not ref:return dict(decision='no_current_lgd_code')
        matches=[x for x in bycode[code] if namekey(x['name'])==namekey(r['name']) and x['subdistrictCode'].lstrip('0')==ref['subdistrict_code'].lstrip('0')]
        if not matches:return dict(decision='no_same_code_name_circle')
        t=min(matches,key=lambda x:distance(x,r))
        metres=distance(t,r); reasons=[]
        if metres>150:reasons.append('farther_than_150m')
        if len(matches)!=1:reasons.append('multiple_matching_reference_rows')
        if len(bycode[code])!=1:reasons.append('multiple_reference_rows_for_code')
        area=region(conn,t)
        if not area or tuple(map(admin,area))!=(admin(district),admin(subdistrict)):reasons.append('current_admin_polygon_mismatch')
        if rival(points,ptree,t,namekey(r['name'])) or rival(points,ptree,r,namekey(r['name'])):reasons.append('competing_reference_name_within_150m')
        return dict(decision='held' if reasons else 'corroborated',referencePage=t['page'],referenceSerial=t['serial'],distanceMetres=round(metres,2),reasons=reasons)
    pm=[]
    for r in csv.DictReader(a.register.open()):
        r.update(id=int(r['id']),latitude=float(r['latitude']),longitude=float(r['longitude']))
        d=check(r,r['lgdVillageCode'],r['district'],r['sub_district'])
        if r['id'] in held and d['decision']=='corroborated':
            d['decision']='held';d['reasons'].append('previous_explicit_polygon_conflict')
        pm.append(dict(candidateId=r['id'],priorCorroborated=r['id'] in prior,**d))
    new=[]
    for r in soi['newVillageCandidates']:
        if r['decision']!='soi_lgd_only_new':continue
        d=check(dict(r,name=r['lgdName']),r['lgdCode'],r['district'],r['subdistrict'])
        new.append(dict(soiId=r['id'],**d))
    # Keep all original identity records; nearby TRAI rows alone are only leads.
    identities=[]
    for r in json.loads(a.name_ledger.read_text())['records']:
        ns=sorted(nearby(points,ptree,r),key=lambda t:distance(t,r))
        if ns:identities.append(dict(id=r['id'],nearbyReferences=[dict(page=t['page'],serial=t['serial'],distanceMetres=round(distance(t,r),2)) for t in ns],decision='context_only'))
    newly=[r['candidateId'] for r in pm if r['decision']=='corroborated' and not r['priorCorroborated']]
    report=dict(reviewOnly=True,releaseReady=False,source=SOURCE,sourceSha256=SHA,summary=dict(annexureArRows=len(raw),usableCoordinateRows=len(points),pmgsyDecisions=dict(Counter(r['decision'] for r in pm)),newPmgsyCorroborated=len(newly),combinedPmgsyCorroborated=len(prior)+len(newly),remainingPmgsy=1589-len(prior)-len(newly),soiOnlyDecisions=dict(Counter(r['decision'] for r in new)),originalIdentityRecordsWithNearbyReference=len(identities)),pmgsyReview=pm,soiOnlyReview=new,originalIdentityLeads=identities,newlyCorroboratedPmgsyIds=sorted(newly),notes='Reference only. No TRAI names or coordinates are redistributed. Source is a DoT LSA coverage list, not a field-verified village gazetteer. No independence assumption. Permission required for material reproduction. No release.')
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summary'],indent=2))
if __name__=='__main__':main()

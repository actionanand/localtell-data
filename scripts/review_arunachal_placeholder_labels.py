#!/usr/bin/env python3
"""Review only the remaining placeholder names; preserve identity uncertainty."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import sqlite3
from pathlib import Path

import pyarrow.parquet as pq
from audit_india_names import sha256
from apply_arunachal_review import boundaries, rows
from enrich_arunachal_habitations import admin, latin, logical_digest, load_overture
from review_arunachal_pmgsy import read_habitations
from review_arunachal_soi_points import namekey, distance, tree, nearby, region
from test_locality_lookup import SETTLEMENT_TYPES

BASE = 'c28b382b47f540a5ca5fbbe05b7c765cee50317e4aa7a9bbce520fbfcc8e2e17'
PINS = {
    'lgd': 'ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c',
    'pmgsy': 'c5dddd6ae35f7d46647576b58d332ecff92a9a4bec87eeef6da08231b738f792',
    'soi_points': 'b23d346138ea3733d001b851d2f6fffed97a42d44e3d122c6b9388fa90393043',
    'schools': '2b9bf4940da8f1a376c8a01f6f3c697ee0acb386eec24af6c9a90e07bea2b6fc',
    'overture': '49e195d859648056025654fab336ff98c5fc6c36d186b9db9c320d033d6bee3a',
    'soi_review': 'da3caef8e9c7405f2588574e07fc4f13d7fc24ef28f7b4ce8dc114d6ebe5e2a5',
    'trai_review': '39dfadcc658413cfb2c0ca6a9722bd057fb7caadf454bdc1fda5a140a1dde57e',
}
# Explicitly reviewed approximate labels, never exact identity assignments.
APPROVED = {
    1722: ('Talomriktak', '262978', 'school'),
    1879: ('Tamen', '265022', 'SOI'),
    2012: ('Jibaying', '262826', 'PMGSY'),
}
HOLD = {
    1518: 'SOI and school agree on a named village, but its LGD circle differs from this record.',
    1646: 'SOI/Bhuvan address agrees, but no unique matching LGD village in this circle.',
    1703: 'TRAI reference differs from the prior Bhuvan address.',
    1743: 'Conflicting SOI, TRAI, school and Bhuvan names.',
    1859: 'SOI/Bhuvan address agrees, but no unique matching LGD village in this circle.',
    1882: 'Multiple nearby PMGSY names and a different Bhuvan address.',
    1977: 'Competing SOI, PMGSY and TRAI names.',
    1998: 'SOI and PMGSY name agree, but current LGD village is in a different circle.',
    2000: 'Same name in PMGSY and TRAI, but their locations are substantially farther from the original point.',
    2018: 'Single close TRAI reference; independent coordinate support insufficient.',
    2020: 'PMGSY and LGD agree; other published coordinate evidence differs substantially.',
    2036: 'PMGSY and LGD agree, but same-code TRAI reference is substantially farther.',
    2037: 'Conflicting SOI, PMGSY and school village references.',
    2042: 'Close school reference but no settlement point or address within threshold to confirm vicinity.',
    2333: 'Competing Overture name and different same-name source positions.',
}

def read_schools(path):
    counts = Counter()
    out = []
    with gzip.open(path, 'rt', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['state'].strip().upper() != 'ARUNACHAL PRADESH':
                continue
            counts['stateRows'] += 1
            if r['status'].strip().lower() != 'operational' or r['location'].strip().lower() != 'rural':
                continue
            counts['operationalRural'] += 1
            if not r['lgdvillageId'].strip().isdigit() or not r['lgdvillName'].strip():
                continue
            counts['hasCodeAndName'] += 1
            try:
                lat, lon = float(r['latitude']), float(r['longitude'])
            except (ValueError, TypeError):
                continue
            if not (26.5 <= lat <= 29.6 and 91 <= lon <= 97.6):
                continue
            out.append(dict(name=r['lgdvillName'].strip(), code=r['lgdvillageId'], latitude=lat, longitude=lon))
    counts['usableCoordinateRows'] = len(out)
    return out, dict(counts)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('candidate', 'lgd', 'pmgsy', 'soi-points', 'schools', 'overture', 'soi-review', 'trai-review', 'name-ledger', 'output'):
        p.add_argument('--'+n, type=Path, required=True)
    a = p.parse_args()
    for k, h in PINS.items():
        assert sha256(getattr(a, k)) == h, k
    ledger = {r['id']:r for r in json.loads(a.name_ledger.read_text())['records']}
    keys = ('id','name','currentDisplayName','district','sub_district','latitude','longitude','bhuvanObservations')
    ld = hashlib.sha256(json.dumps([{k:r.get(k) for k in keys} for r in ledger.values()],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    assert ld == 'c19b1fe8961608dcf9f765b79761966451dd524536b1fe2e97d5d84bc4f28e70'
    conn = sqlite3.connect(a.candidate.resolve().as_uri()+'?mode=ro', uri=True)
    assert logical_digest(conn) == BASE
    original = rows(conn)
    targets = [r for r in original.values() if r['name'] == 'Locality name unavailable']
    assert len(targets) == 176 and set(r['id'] for r in targets) <= set(ledger)

    lgd = defaultdict(list)
    for r in pq.read_table(a.lgd, filters=[('state_code','=','12')]).to_pylist():
        if r['village_status']=='Inhabitant' and r['village_category']=='Rural':
            lgd[namekey(r['village_name'])].append(r)
    soi = []
    for line in a.soi_points.open():
        f = json.loads(line); q = f['properties']; lon,lat=f['geometry']['coordinates']
        soi.append(dict(id=q['objectid_12'],name=q['vill_name_c'] or q['vill_name'],latitude=lat,longitude=lon))
    pm = [dict(name=r['HAB_NAME'],latitude=r['latitude'],longitude=r['longitude']) for r in read_habitations(a.pmgsy)]
    schools, school_counts = read_schools(a.schools)
    assert school_counts == dict(stateRows=4266,operationalRural=2759,hasCodeAndName=2724,usableCoordinateRows=2720)
    over = load_overture(a.overture)
    sets = {'SOI':soi, 'PMGSY':pm, 'school':schools, 'Overture':over}
    trees = {k:tree(v) for k,v in sets.items()}
    old_soi = {r['id']:r for r in json.loads(a.soi_review.read_text())['pendingNameEvidence']}
    trai = {r['id']:r['nearbyReferences'] for r in json.loads(a.trai_review.read_text())['originalIdentityLeads']}
    named = [r for r in original.values() if r['place_type'] in SETTLEMENT_TYPES and r['latitude'] is not None and r['name']!='Locality name unavailable' and not r['name'].startswith('Approximate nearby: ')]
    nt = tree(named)
    changes = []
    counts = Counter()
    for r in sorted(targets, key=lambda r:r['id']):
        i = r['id']; area=(r['district'],r['sub_district'])
        b = boundaries(conn,r['latitude'],r['longitude'])
        found = {}
        for level,n in [('4','Arunachal Pradesh'),('5',area[0]),('6',area[1])]:
            matches = [(bid,name) for bid,name,k in b if k==level]
            assert len(matches)==1 and matches[0][1]==n,(i,level,matches)
            found[level] = matches[0][0]
        assert latin(area[1]),(i,area)
        refs = {k:sorted(nearby(v,trees[k],r),key=lambda q:distance(q,r)) for k,v in sets.items()}
        # Overture can contain the same original unresolved point; that is not independent evidence.
        refs['Overture'] = [q for q in refs['Overture'] if latin(q['name'])]
        evidence = {
            'SOI': [dict(pointId=q['id'],distanceMetres=round(distance(q,r),2)) for q in refs['SOI']],
            'PMGSY': [dict(name=q['name'],distanceMetres=round(distance(q,r),2)) for q in refs['PMGSY']],
            'school': [dict(lgdVillageCode=q['code'],distanceMetres=round(distance(q,r),2)) for q in refs['school']],
            'Overture': [dict(distanceMetres=round(distance(q,r),2)) for q in refs['Overture']],
            'TRAI':trai.get(i,[]),
        }
        for k,v in evidence.items():
            if v:counts[k+'Within150m']+=1
        existing = [q for q in nearby(named,nt,r,3000) if (q['district'],q['sub_district'])==area]
        closest = min(existing,key=lambda q:distance(q,r),default=None)
        item=dict(id=i,originalName=r['name'],latitude=r['latitude'],longitude=r['longitude'],district=area[0],subdistrict=area[1],boundaryIds=found,exactIdentityVerified=False,nearbyEvidence=evidence,
                  priorSoiHoldReasons=old_soi.get(i,{}).get('reasons',[]),
                  nearestNamedPackPointWithin3km=(dict(id=closest['id'],distanceMetres=round(distance(closest,r),2)) if closest else None))
        if i in APPROVED:
            name,code,primary=APPROVED[i]; nk=namekey(name)
            roster=[q for q in lgd[nk] if q['village_code']==code and (admin(q['district_name']),admin(q['subdistrict_name']))==tuple(map(admin,area))]
            assert len(roster)==1 and roster[0]['village_name']==name
            primary_matches=[q for q in refs[primary] if namekey(q['name'])==nk and region(conn,q)==area and (primary!='school' or q['code']==code)]
            assert len(primary_matches)==1
            q=primary_matches[0]; primary_d=round(distance(q,r),2)
            assert primary_d<=150 and not trai.get(i)
            assert all(namekey(z['name'])==nk for zs in refs.values() for z in zs)
            notes=[]
            if i==1722:
                assert any(namekey(o['observedName'])==nk for o in ledger[i].get('bhuvanObservations',[]))
                support=[v for v in nearby(pm,trees['PMGSY'],r,500) if namekey(v['name'])==nk and region(conn,v)==area]
                assert len(support)==1
                notes=[dict(source='Bhuvan captured address',role='same name context, not location identity'),
                       dict(source='PMGSY',distanceMetres=round(distance(support[0],r),2),role='same named village, outside 150 m'),
                       dict(source='Arunachal Pradesh Planning & Investment Department 6 March 2026',reference='https://www.arunachalplan.gov.in/wp-content/uploads/2026/03/Horticulture-Order-for-additional-allocation-of-Rs.-55.00-lakh-during-CFY-2025-26.pdf',role='confirms name and circle')]
            elif i==1879:
                assert any(namekey(o['observedName'])==nk for o in ledger[i].get('bhuvanObservations',[]))
                for k in ('PMGSY','school'):
                    support=[v for v in nearby(sets[k],trees[k],r,200) if namekey(v['name'])==nk and region(conn,v)==area and (k!='school' or v['code']==code)]
                    assert len(support)==1
                    notes.append(dict(source=k,distanceMetres=round(distance(support[0],r),2),role='same name context, outside 150 m'))
                notes.append(dict(source='Bhuvan captured address',role='same name context'))
            elif i==2012:
                support=[v for v in nearby(soi,trees['SOI'],r,300) if v['id']==487574 and v['name']=='JIBA-AYING' and region(conn,v)==area]
                assert len(support)==1
                notes=[dict(source='SOI',pointId=487574,distanceMetres=round(distance(support[0],r),2),role='similar spelling in same circle; context only, not identity equality')]
            item.update(decision='approximate_nearby',newName='Approximate nearby: '+name,lgdVillageCode=code,primaryReference=dict(source=primary,distanceMetres=primary_d),supportingContext=notes,reason='One named reference within 150 m, registered same-circle name, additional contextual support; not exact settlement identity. School reference is not a settlement centre.' if primary=='school' else 'Named settlement reference within 150 m, same-circle LGD name, additional contextual support; not exact settlement identity.')
        else:
            item.update(decision='administrative_area',newName='Administrative area: '+area[1],reason=HOLD.get(i,'No sufficiently corroborated specific settlement within 150 m; unique matching level-6 administrative polygon provides an area label.'))
        counts[item['decision']]+=1
        changes.append(item)
    assert counts['approximate_nearby']==3 and counts['administrative_area']==173
    out=dict(reviewOnly=True,releaseReady=False,sourceLogicalSha256=BASE,sourceHashes=PINS,schoolExtraction=school_counts,originalUnresolvedIdentityCount=len(ledger),summary=dict(counts),changes=changes,notes='Display labels only. Exact identities remain unresolved. No existing named settlement, coordinate, geometry or district metadata changed. Administrative area labels are not village names. No school coordinates or TRAI source names copied into labels.')
    a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(out['summary'],indent=2),flush=True)
if __name__=='__main__':main()

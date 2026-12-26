#!/usr/bin/env python3
"""Apply audited display-only placeholder replacements to an unpublished review database."""
import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

from apply_arunachal_review import boundaries, rows, verify
from apply_india_name_corrections import read_db, require
from audit_india_names import sha256
from enrich_arunachal_habitations import logical_digest, lookup, latin
from test_locality_lookup import SETTLEMENT_TYPES, distance_meters

BASE='c28b382b47f540a5ca5fbbe05b7c765cee50317e4aa7a9bbce520fbfcc8e2e17'
EXPECTED_APPROX={1722:'Talomriktak',1879:'Tamen',2012:'Jibaying'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('candidate','mapping','output-dir'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    require(not a.output_dir.exists(),'Use a fresh output directory')
    require(sha256(a.mapping)=='4b50695c2a9bc7810191d09d50d8c288288f55679f0b4931b4abdec20bdf2468','Mapping checksum mismatch')
    mapping=json.loads(a.mapping.read_text())
    require(mapping['reviewOnly'] and not mapping['releaseReady'] and mapping['sourceLogicalSha256']==BASE,'Wrong review mapping')
    changes=mapping['changes']
    require(len(changes)==176 and len({r['id'] for r in changes})==176,'Incomplete mapping')
    require({r['id']:r['newName'] for r in changes if r['decision']=='approximate_nearby'}=={i:'Approximate nearby: '+n for i,n in EXPECTED_APPROX.items()},'Unexpected approximate labels')
    with read_db(a.candidate) as before:
        require(logical_digest(before)==BASE,'Previous candidate logical checksum mismatch')
        original=rows(before)
        expected={i:dict(r) for i,r in original.items()}
        placeholders={i for i,r in original.items() if r['name']=='Locality name unavailable'}
        require(placeholders=={r['id'] for r in changes},'Mappings must cover exactly placeholder rows')
        for r in changes:
            i=r['id'];old=original[i]
            require(not r['exactIdentityVerified'] and old['name']==r['originalName']=='Locality name unavailable',f'Unverified identity or old name mismatch: {i}')
            require((old['latitude'],old['longitude'],old['district'],old['sub_district'])==(r['latitude'],r['longitude'],r['district'],r['subdistrict']),f'Source row mismatch: {i}')
            hits=boundaries(before,old['latitude'],old['longitude'])
            for level,n in [('4','Arunachal Pradesh'),('5',old['district']),('6',old['sub_district'])]:
                require({(bid,x) for bid,x,k in hits if k==level}=={(r['boundaryIds'][level],n)},f'Boundary mismatch: {i}')
            if r['decision']=='administrative_area':
                require(r['newName']=='Administrative area: '+old['sub_district'],f'Wrong area label: {i}')
            else:
                require(i in EXPECTED_APPROX and r['primaryReference']['distanceMetres']<=150 and r['decision']=='approximate_nearby',f'Wrong approximate label: {i}')
            require(latin(r['newName']),f'Invalid display label: {i}')
            expected[i]['name']=r['newName']
        a.output_dir.mkdir(parents=True)
        dest=a.output_dir/'AR-review.db'
        shutil.copyfile(a.candidate,dest)
        with sqlite3.connect(dest) as after:
            with after:
                after.executemany('UPDATE place SET name=? WHERE id=?',[(r['newName'],r['id']) for r in changes])
            verify(before,after,expected,set())
            for conn in (before,after):conn.create_function('haversine',4,distance_meters)
            checked=0; targets_checked=0; actual_target_labels=0
            for old in original.values():
                if old['place_type'] not in SETTLEMENT_TYPES or old['latitude'] is None:continue
                lat,lon=old['latitude'],old['longitude']; prev=lookup(before,lat,lon); new=lookup(after,lat,lon)
                require(prev==new,f'Lookup identity or method changed: {old["id"]}')
                if new[0] is not None:
                    name=after.execute('SELECT name FROM place WHERE id=?',(new[0],)).fetchone()[0]
                    require(name==expected[new[0]]['name'] and name!='Locality name unavailable',f'Unexpected lookup label: {old["id"]}')
                if old['id'] in placeholders:
                    targets_checked+=1
                    if new[0]==old['id']:actual_target_labels+=1
                checked+=1
                if checked%500==0:print(f'Checked {checked} settlement coordinate lookups',flush=True)
            require(targets_checked==176,'Missing targeted coordinate regression')
            all_rows=rows(after)
            names=Counter('placeholder' if r['name']=='Locality name unavailable' else 'approximate' if r['name'].startswith('Approximate nearby: ') else 'administrative_area' if r['name'].startswith('Administrative area: ') else 'named' for r in all_rows.values())
            require(names==Counter(named=2581,approximate=32,administrative_area=173),f'Unexpected label counts: {names}')
            report=dict(reviewOnly=True,releaseReady=False,sourceLogicalSha256=BASE,mappingSha256=sha256(a.mapping),candidateLogicalSha256=logical_digest(after),candidateSha256=sha256(dest),totalPlaces=len(all_rows),labelCounts=dict(names),nameChanges=len(changes),existingNamedRowsUnchanged=True,allCoordinatesDistrictsGeometrySchemaUnchanged=True,coordinateChecks=checked,targetCoordinateChecks=targets_checked,targetOwnRowReturned=actual_target_labels,exactIdentityResolved=0,originalUnresolvedIdentityCount=mapping['originalUnresolvedIdentityCount'])
    subprocess.run([sys.executable,str(Path(__file__).with_name('validate_geographic_pack.py')),str(dest),'--expected-pack-id','AR','--expected-state-code','IN-AR'],check=True)
    (a.output_dir/'candidate-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':main()

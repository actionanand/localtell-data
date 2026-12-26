#!/usr/bin/env python3
"""Build a conservative, non-release review DB from audited SOI evidence."""
import argparse
import csv
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from enrich_arunachal_habitations import verify_v4, lookup, rows, latin
from apply_india_name_corrections import integrity, read_db, require
from audit_india_names import COLUMNS, sha256
from test_locality_lookup import SETTLEMENT_TYPES, distance_meters

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('baseline','register','school-ledger','soi-review','output-dir'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    for path,expected in ((a.register,'b1294905e7ef36e962520a64a61b391273c9ab4429b18607e5aa66953b7c3a7a'),(a.soi_review,'da3caef8e9c7405f2588574e07fc4f13d7fc24ef28f7b4ce8dc114d6ebe5e2a5')):
        require(sha256(path)==expected,f'Pinned input mismatch: {path.name}')
    review=json.loads(a.soi_review.read_text())
    school_data=json.loads(a.school_ledger.read_text())
    school_digest=hashlib.sha256(json.dumps(school_data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    require(school_digest=='ac1f0582350e5afc41ac7cf748f5bc93024d560548158e5aaed9cd416c3847fa','School ledger contents mismatch')
    school=school_data['candidateIdsByDecision']
    prior=set().union(*(set(school[k]) for k in ('priorSoiCorroborated','newSchoolCorroborated','schoolAdminDiscrepancyResolved')))
    additional=set(review['newlyCorroboratedPmgsyIds'])
    require(review['reviewOnly'] and not review['releaseReady'],'Expected review-only evidence')
    require(len(prior)==158 and len(additional)==48 and not prior&additional,'Unexpected reviewed IDs')
    require(not (prior|additional)&set(school['explicitPolygonConflict']),'Conflict in additions')
    register={int(r['id']):r for r in csv.DictReader(a.register.open())}
    require(len(register)==1589,'Unexpected register size')
    new=[r for r in review['newVillageCandidates'] if r['decision']=='pmgsy_corroborated_new']
    names=[r for r in review['pendingNameEvidence'] if r['decision']=='propose_approximate_name']
    require(len(new)==2 and len(names)==1 and names[0]['id']==2046,'Unexpected proposed changes')
    require(not a.output_dir.exists(),'Use a fresh output directory')
    with read_db(a.baseline) as before:
        source=verify_v4(before)
        expected=rows(before)
        require(expected[2046]['name']=='Locality name unavailable','Unexpected source name')
        a.output_dir.mkdir(parents=True)
        candidate=a.output_dir/'AR-review.db'
        shutil.copyfile(a.baseline,candidate)
        additions=[]
        for i in sorted(prior|additional):
            r=register[i]
            additions.append((i,r['name'],r['sub_district'],r['district'],float(r['latitude']),float(r['longitude'])))
        for i,r in enumerate(new,max(register)+1):
            additions.append((i,r['lgdName'],r['subdistrict'],r['district'],r['latitude'],r['longitude']))
        with sqlite3.connect(candidate) as after:
            with after:
                after.execute('UPDATE place SET name=? WHERE id=2046',(names[0]['proposedName'],))
                for i,n,c,d,lat,lon in additions:
                    require(latin(n),'Invalid new settlement name')
                    after.execute('INSERT INTO place ('+','.join(COLUMNS)+') VALUES (?,?,?,?,?,?,?,?,?,?)',(i,n,'village',None,c,d,'Arunachal Pradesh','IN-AR',lat,lon))
            integrity(after)
            require(after.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',),'RTree failed')
            actual=rows(after)
            expected[2046]['name']=names[0]['proposedName']
            require(all(actual.get(i)==r for i,r in expected.items()),'Existing row changed unexpectedly')
            require(set(actual)-set(expected)=={r[0] for r in additions},'Unexpected new IDs')
            for table in ('place_geometry','place_geometry_rtree','pack_meta'):
                require(before.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall()==after.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall(),f'Changed {table}')
            q='SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name'
            require(before.execute(q).fetchall()==after.execute(q).fetchall(),'Schema changed')
            for c in (before,after):c.create_function('haversine',4,distance_meters)
            checked=0
            for r in expected.values():
                if r['place_type'] in SETTLEMENT_TYPES and r['latitude'] is not None:
                    lat,lon=r['latitude'],r['longitude']
                    require(lookup(before,lat,lon)==lookup(after,lat,lon),f"Old lookup changed: {r['id']}")
                    checked+=1
            for i,n,c,d,lat,lon in additions:
                require(lookup(after,lat,lon)==(i,'nearest_place_fallback'),f'New lookup mismatch: {i}')
    subprocess.run([sys.executable,str(Path(__file__).with_name('validate_geographic_pack.py')),str(candidate),'--expected-pack-id','AR','--expected-state-code','IN-AR'],check=True)
    report=dict(reviewOnly=True,releaseReady=False,sourceLogicalSha256=source,sourceReviewSha256=sha256(a.soi_review),sourceRegisterSha256=sha256(a.register),sourceSchoolLedgerSha256=sha256(a.school_ledger),priorPmgsy=158,newlyCorroboratedPmgsy=48,newSoiPmgsyVillages=2,addedIds=[r[0] for r in additions],addedPlaces=len(additions),approximateNameChanges=names,oldCoordinateChecks=checked,newCoordinateChecks=len(additions),totalPlaces=len(actual),geometryAndSchemaUnchanged=True,allOtherExistingRowsUnchanged=True,dbSha256=sha256(candidate))
    (a.output_dir/'candidate-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(f'PASS: {checked} old and {len(additions)} new coordinate checks; {len(actual)} places. Review only.')
if __name__=='__main__':main()

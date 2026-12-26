#!/usr/bin/env python3
"""Extend the previous review-only candidate using already registered PMGSY points."""
import argparse,csv,json,shutil,sqlite3,subprocess,sys
from pathlib import Path
from enrich_arunachal_habitations import logical_digest,lookup,rows,latin,compare
from apply_india_name_corrections import read_db,integrity,require
from audit_india_names import COLUMNS,sha256
BASE='2939771431b6dd32d19dc391a340f05e22001ac8706b7b366363b898fe2a564b'
REVIEW='39dfadcc658413cfb2c0ca6a9722bd057fb7caadf454bdc1fda5a140a1dde57e'
REGISTER='b1294905e7ef36e962520a64a61b391273c9ab4429b18607e5aa66953b7c3a7a'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('previous-candidate','register','trai-review','output-dir'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args()
 require(sha256(a.register)==REGISTER,'Register checksum mismatch')
 require(sha256(a.trai_review)==REVIEW,'Reference review checksum mismatch')
 review=json.loads(a.trai_review.read_text()); ids=set(review['newlyCorroboratedPmgsyIds'])
 require(review['reviewOnly'] and not review['releaseReady'] and len(ids)==17,'Incorrect review')
 reg={int(r['id']):r for r in csv.DictReader(a.register.open())}
 require(not a.output_dir.exists(),'Use a fresh output directory')
 with read_db(a.previous_candidate) as before:
  require(logical_digest(before)==BASE,'Previous candidate logical checksum mismatch')
  require(not ids&set(rows(before)),'Candidate IDs already exist')
  a.output_dir.mkdir(parents=True); candidate=a.output_dir/'AR-review.db'
  shutil.copyfile(a.previous_candidate,candidate)
  new=[]
  with sqlite3.connect(candidate) as after:
   with after:
    for i in sorted(ids):
     r=reg[i];r.update(id=i,latitude=float(r['latitude']),longitude=float(r['longitude']))
     require(latin(r['name']),'Invalid settlement name')
     after.execute('INSERT INTO place ('+','.join(COLUMNS)+') VALUES (?,?,?,?,?,?,?,?,?,?)',(i,r['name'],'village',None,r['sub_district'],r['district'],'Arunachal Pradesh','IN-AR',r['latitude'],r['longitude']))
     new.append(r)
   integrity(after)
   require(after.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',),'RTree check failed')
   checked=compare(before,after,new); total=len(rows(after)); logical=logical_digest(after)
 subprocess.run([sys.executable,str(Path(__file__).with_name('validate_geographic_pack.py')),str(candidate),'--expected-pack-id','AR','--expected-state-code','IN-AR'],check=True)
 report=dict(reviewOnly=True,releaseReady=False,previousCandidateLogicalSha256=BASE,sourceReviewSha256=REVIEW,sourceRegisterSha256=REGISTER,newPmgsyIds=sorted(ids),newPlaces=len(ids),cumulativeAdditionsFromV4=208+len(ids),totalPlaces=total,previousCoordinateChecks=checked,newCoordinateChecks=len(ids),allPreviousRowsAndGeometryUnchanged=True,dbSha256=sha256(candidate),logicalSha256=logical)
 (a.output_dir/'candidate-report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(f'PASS {checked} previous + {len(ids)} new coordinate checks; {total} places; review only')
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Review current candidate register against the public GeoNames India snapshot."""
import argparse,csv,json,sqlite3,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from audit_india_names import sha256
from enrich_arunachal_habitations import verify_v4,admin,latin
from review_arunachal_soi_points import namekey,distance,tree,nearby,region,rival
SOURCE='https://download.geonames.org/export/dump/IN.zip'
SHA='be0baa789c9179335203aa5db6e3c3050efbdbb96b3e3da94d1f9de37ce4b471'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('archive','baseline','register','school-ledger','soi-review','trai-review','name-ledger','output'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args()
 assert sha256(a.archive)==SHA
 assert sha256(a.register)=='b1294905e7ef36e962520a64a61b391273c9ab4429b18607e5aa66953b7c3a7a'
 assert sha256(a.soi_review)=='da3caef8e9c7405f2588574e07fc4f13d7fc24ef28f7b4ce8dc114d6ebe5e2a5'
 assert sha256(a.trai_review)=='39dfadcc658413cfb2c0ca6a9722bd057fb7caadf454bdc1fda5a140a1dde57e'
 conn=sqlite3.connect(a.baseline.resolve().as_uri()+'?mode=ro',uri=True);verify_v4(conn)
 points=[]
 with zipfile.ZipFile(a.archive) as z:
  for line in z.open('IN.txt'):
   r=line.decode().rstrip('\r\n').split('\t')
   if r[6]!='P' or r[8]!='IN' or r[10]!='30':continue
   lat,lon=float(r[4]),float(r[5])
   if not (26.5<=lat<=29.6 and 91<=lon<=97.6):continue
   points.append(dict(id=int(r[0]),name=r[2],latitude=lat,longitude=lon,featureCode=r[7]))
 assert len(points)==451
 ptree=tree(points); bykey=defaultdict(list)
 for r in points:
  if latin(r['name']) and r['featureCode'] in ('PPL','PPLA','PPLA2','PPLA3','PPLA4','PPLA5','PPLX'):bykey[namekey(r['name'])].append(r)
 soi=json.loads(a.soi_review.read_text()); trai=json.loads(a.trai_review.read_text()); school=json.loads(a.school_ledger.read_text())['candidateIdsByDecision']
 prior=set(school['priorSoiCorroborated']+school['newSchoolCorroborated']+school['schoolAdminDiscrepancyResolved']+soi['newlyCorroboratedPmgsyIds']+trai['newlyCorroboratedPmgsyIds'])
 held=set(school['explicitPolygonConflict'])
 def check(r,d,c):
  key=namekey(r['name']); matches=bykey[key]
  if not matches:return dict(decision='no_matching_name')
  q=min(matches,key=lambda x:distance(x,r)); metres=distance(q,r); reasons=[]
  if len(matches)!=1:reasons.append('nonunique_reference_name')
  if metres>150:reasons.append('farther_than_150m')
  area=region(conn,q)
  if not area or tuple(map(admin,area))!=(admin(d),admin(c)):reasons.append('current_admin_polygon_mismatch')
  if rival(points,ptree,q,key) or rival(points,ptree,r,key):reasons.append('competing_geonames_name_within_150m')
  return dict(decision='held' if reasons else 'corroborated',geonamesId=q['id'],distanceMetres=round(metres,2),reasons=reasons)
 pm=[]
 for r in csv.DictReader(a.register.open()):
  r.update(id=int(r['id']),latitude=float(r['latitude']),longitude=float(r['longitude']))
  d=check(r,r['district'],r['sub_district'])
  if r['id'] in held and d['decision']=='corroborated':
   d['decision']='held';d['reasons'].append('previous_explicit_polygon_conflict')
  pm.append(dict(candidateId=r['id'],priorCorroborated=r['id'] in prior,**d))
 new=[]
 for r in soi['newVillageCandidates']:
  if r['decision']=='soi_lgd_only_new':new.append(dict(soiId=r['id'],**check(dict(r,name=r['lgdName']),r['district'],r['subdistrict'])))
 identities=[]
 for r in json.loads(a.name_ledger.read_text())['records']:
  ns=sorted(nearby(points,ptree,r),key=lambda t:distance(t,r))
  if ns:identities.append(dict(id=r['id'],nearbyReferences=[dict(geonamesId=t['id'],distanceMetres=round(distance(t,r),2)) for t in ns],decision='context_only'))
 newly=[r['candidateId'] for r in pm if r['decision']=='corroborated' and not r['priorCorroborated']]
 report=dict(reviewOnly=True,releaseReady=False,source=SOURCE,sourceSha256=SHA,attribution='GeoNames, CC BY 4.0, https://www.geonames.org/',summary=dict(populatedPlacePoints=len(points),pmgsyDecisions=dict(Counter(r['decision'] for r in pm)),newPmgsyCorroborated=len(newly),combinedPmgsyCorroborated=len(prior)+len(newly),remainingPmgsy=1589-len(prior)-len(newly),soiOnlyDecisions=dict(Counter(r['decision'] for r in new)),originalIdentityRecordsWithNearbyReference=len(identities)),pmgsyReview=pm,soiOnlyReview=new,originalIdentityLeads=identities,newlyCorroboratedPmgsyIds=sorted(newly),notes='Exact normalized current name, unique populated-place reference, matched administrative polygons, 150 m and no competing names. Source independence unverified. No names or coordinates copied into candidate. Original identity leads remain context only.')
 a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summary'],indent=2))
if __name__=='__main__':main()

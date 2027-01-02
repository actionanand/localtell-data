"""Host-only candidate integration test. No changes to application assets."""
import sys, json, math
from pathlib import Path
app, candidate, output=map(Path,sys.argv[1:])
sys.path.insert(0,str(app/'scripts'))
from test_india_priority_guidance import IndiaPriorityTest
from audit_myanmar_guidance import EXTRA, INDIA, CONFLICTS
from read_index import Index
check=IndiaPriorityTest();check.setUpClass()
overlay=Index(candidate/'myanmar-review.ltgz')
def candidates(index,lat,lon):
 return [index.polygons[i] for i in index.grid.get(math.floor((lat+90)/2)*180+math.floor((lon+180)/2),[])]
def classify(lat,lon,acc):
 old=check.identify(lat,lon,acc)
 if old is not None and old[0]!='MM':return old
 # Never override India's uncertain or reviewed-point dispositions.
 for p in check.reviewed:
  y,x=p['latitude'],p['longitude']
  a=math.sin(math.radians(y-lat)/2)**2+math.cos(math.radians(y))*math.cos(math.radians(lat))*math.sin(math.radians(x-lon)/2)**2
  if 12742000*math.asin(math.sqrt(min(1,max(0,a))))<=50+min(acc,250):return old
 for idx in (check.overlay,check.guard):
  if any(p[0]==0 and (idx.contains(p,lat,lon) or idx.near(p,lat,lon,acc+p[3])) for p in candidates(idx,lat,lon)):return old
 # Never override a non-MM world polygon or disputed area.
 for p in candidates(check.world,lat,lon):
  if (p[0]==0 and p[1]!='MM' and (check.world.contains(p,lat,lon) or check.world.near(p,lat,lon,acc+p[3]))) or (p[0]==2 and (check.world.contains(p,lat,lon) or check.world.near(p,lat,lon,acc+p[3]))):return None
 return overlay.identify(lat,lon,acc)
rows=json.loads((app/'scripts/myanmar-guidance-witnesses.json').read_text())
results=[]; missing=[]
def run(name,lat,lon,expected):
 for acc in (0,20,200):
  old=check.identify(lat,lon,acc);new=classify(lat,lon,acc)
  if expected=='MM':
   assert new is None or new==('MM',None),(name,acc,new)
   if new is None:missing.append((name,acc))
  elif expected=='IN_OR_NONE':assert new is None or new[0]=='IN',(name,acc,new)
  elif expected=='NOT_MM':assert new is None or new[0]!='MM',(name,acc,new)
  else:assert new==expected,(name,acc,new)
  results.append(dict(name=name,latitude=lat,longitude=lon,accuracy=acc,before=old,after=new))
for p in rows['regionWitnesses']:run(p['name'],p['latitude'],p['longitude'],'MM')
for name,lat,lon in EXTRA:run(name,lat,lon,'MM')
for code,lat,lon in INDIA:run(code,lat,lon,('IN','IN-'+code))
for b in rows['overlapWitnesses']:run(b['state']+' overlap',b['latitude'],b['longitude'],'IN_OR_NONE')
for name,lat,lon in CONFLICTS:run(name,lat,lon,'IN_OR_NONE')
for name,lat,lon in [('Bay of Bengal offshore',15,91.5),('Andaman Sea offshore',13,95),('Andaman Sea offshore south',10,96)]:run(name,lat,lon,'NOT_MM')
output.write_text(json.dumps({'status':'review-only host simulation, not Kotlin integration','results':results,'unrecognized':missing},indent=2)+'\n')
print('PASS',len(results),'checks; unrecognized Myanmar:',missing)
for row in results:
 if row['name'] in ['Kyunsu','Dawei','Myeik']:print(row)

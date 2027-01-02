"""Independent LTG1 route check: require positive national result before regional result."""
import sys,json
from pathlib import Path
app,assets=map(Path,sys.argv[1:])
sys.path.insert(0,str(app/'tools/geography'))
from read_index import Index
national=Index(assets/'myanmar-review.ltgz')
regions=Index(assets/'myanmar-regions.ltgz')
rows=json.loads((app/'scripts/myanmar-guidance-witnesses.json').read_text())['regionWitnesses']
assert len(rows)==15
assert {p[1] for p in regions.polygons}=={r['region'] for r in rows}
n=0
for r in rows:
    for accuracy in (0,20,200):
        lat,lon=r['latitude'],r['longitude']
        country=national.identify(lat,lon,accuracy)
        regional=regions.identify(lat,lon,accuracy) if country==('MM',None) else None
        assert regional==('MM',r['region']),(r['region'],accuracy,country,regional)
        n+=1
    print('PASS',r['region'],r['name'])
assert national.identify(12.4319552,98.5955711,200) is None
print('PASS',n,'regional witnesses; Myeik 200m still uncertain')

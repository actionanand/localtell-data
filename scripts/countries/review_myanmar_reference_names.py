"""Private MIMU comparison: only aggregate counts, no source rows published."""
import argparse, hashlib, json,math,unicodedata,collections
from pathlib import Path
import openpyxl
import numpy as np
from scipy.spatial import cKDTree
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--workbook',type=Path,required=True)
parser.add_argument('--source-report',type=Path,required=True)
a=parser.parse_args()
if hashlib.sha256(a.workbook.read_bytes()).hexdigest() != 'b3876ad19de05dada9b3b1a37e5b6e233f0d5a658c3c430fe89747a0d641013f':
 raise ValueError('MIMU checksum mismatch')
w=openpyxl.load_workbook(a.workbook,read_only=True,data_only=True)
def n(s):
 return ''.join(c for c in unicodedata.normalize('NFC',str(s or '')).casefold() if not c.isspace())
def xyz(lat,lon):
 a,b=map(math.radians,(lat,lon))
 return [math.cos(a)*math.cos(b),math.cos(a)*math.sin(b),math.sin(a)]
def radius(m):return 2*math.sin(m/(2*6371000))
records=[]; count=collections.Counter()
for sheet,latcol,loncol,namecol,engcol,statuscol,aliascol in [
 ('04_Town',10,9,8,7,18,None),('_07_Village',14,13,10,9,22,12)]:
 for r in w[sheet].iter_rows(min_row=7,values_only=True):
  if r[statuscol]!='Active':continue
  count[sheet+' active']+=1
  if not isinstance(r[latcol],(float,int)) or not isinstance(r[loncol],(float,int)):continue
  lat,lon=r[latcol],r[loncol]
  if not (9<=lat<=29 and 92<=lon<=102):continue
  count[sheet+' active coordinates']+=1
  if not r[namecol] or not r[engcol] or not any(c.isascii() and c.isalpha() for c in str(r[engcol])):continue
  names={n(r[namecol])}
  if aliascol is not None and r[aliascol]:names.add(n(r[aliascol]))
  records.append((lat,lon,names,str(r[engcol])))
tree=cKDTree([xyz(r[0],r[1]) for r in records])
source=json.loads(a.source_report.read_text())['unresolved']
if len(source)!=2744 or len({f['id'] for f in source})!=2744:raise ValueError('Unexpected unresolved source inventory')
print('reference counts',dict(count),'eligible geographic names',len(records))
for distance in (100,500,1000):
 totals=collections.Counter()
 for f in source:
  near=tree.query_ball_point(xyz(*f['point']),radius(distance))
  native={n(v) for v in f['candidates'].values() if v}
  hits=[records[i] for i in near if native.intersection(records[i][2])]
  names={r[3] for r in hits}
  if len(hits)==1:totals['unique native and coordinate match']+=1
  elif len(hits)>1:totals['ambiguous']+=1
  elif near:totals['near but native does not match']+=1
  else:totals['no reference point nearby']+=1
 print(distance,'m',dict(totals),flush=True)

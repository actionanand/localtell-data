import json,sys,collections,hashlib
from pathlib import Path
from stage_myanmar_names import generate,shan,latin,icu,ascii_latin
source,evidence,output=map(Path,sys.argv[1:])
d=json.loads(source.read_text())
ev={r['id']:r for r in json.loads(evidence.read_text())}
# Explicit aliases already in the same OSM source name, no independent identity assertion.
ALIASES={
 'node:8355048618':('ၼမ်ႉလွင်း Nam Lawn','Nam Lawn'),
 'node:10024096944':('KeinLun/ ၵဵင်းလူမ်း','KeinLun'),
 'way:1189295178':('ဝၢၼ်ႈၼႃးႁႆး (Nar Hai Village)','Nar Hai Village'),
}
NATIVE_ALIASES={
 'node:5207872878':('ကၠံင်ထုက် (ဘုရားငုတ်တို)','ဘုရားငုတ်တို'),
 'node:5624623036':('မိက်ၮင်ႋအာ (မိနန်းအပ်)','မိနန်းအပ်'),
 'node:12353155144':('ဝမ်တုံႉ 万栋','万栋'),
}
counts=collections.Counter()
for r in d['decisions']:
 id=r['id']; roman=None
 if id in ev:
  e=ev[id];assert e['native']==r['name'];roman=e['romanized'];method=e['method'];r['osmEvidence']=e
 elif id in ALIASES:
  native,roman=ALIASES[id];assert r['name']==native;method='osm-embedded-latin-alias'
 elif id in NATIVE_ALIASES:
  native,alias=NATIVE_ALIASES[id];assert r['name']==native and alias in native;roman,_=generate(alias);method='icu76-embedded-native-alias';r['romanizationInput']=alias
 elif id=='node:11745149193':
  assert r['name']=='ဝၢၼ််ႈၵွင်းတပ်ႉ'
  roman=shan(r['name'].replace('််','်'));method='shan-normalized-duplicate-asat';r['romanizationInput']=r['name'].replace('််','်')
 if roman is not None:
  assert latin(roman);r.update(romanized=roman,display=f"{roman} ({r['name']})",method=method,status='candidate');r.pop('reason',None)
 if r['status']=='candidate':
  assert latin(r['romanized']) and r['display'].endswith('('+r['name']+')')
 counts[r.get('method','withheld')]+=1
d['counts']=dict(counts);d['osmEvidenceSha256']=hashlib.sha256(evidence.read_bytes()).hexdigest()
output.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
print(dict(counts))

#!/usr/bin/env python3
"""Generate review-only Roman-script names with immutable native spelling and provenance.
ICU 76 (CLDR transforms), plus conservative Shan BGN/PCGN-inspired rules.
No source identity or geography changes.
"""
import ctypes as C, ctypes.util, hashlib, json, re, sys, unicodedata as U
from collections import Counter
from pathlib import Path
from functools import lru_cache
PIN='f8fb86f93df8d05a021ea174b4e439426f45ebbce4c51ea1ba435c6b2c7faac3'
LIB=C.CDLL('libicui18n.so.76')
I=C.c_int32; P=C.c_void_p; W=C.c_uint16
def bind(n,rest,*args):
 f=getattr(LIB,n+'_76');f.restype=rest;f.argtypes=args;return f
open_=bind('utrans_openU',P,C.POINTER(W),I,I,C.POINTER(W),I,P,C.POINTER(I))
trans=bind('utrans_transUChars',None,P,C.POINTER(W),C.POINTER(I),I,I,C.POINTER(I),C.POINTER(I))
close=bind('utrans_close',None,P)
@lru_cache(maxsize=10000)
def icu(name,s):
 n=(W*(len(name)+1))(*map(ord,name),0);e=I(0);p=open_(n,len(name),0,None,0,None,C.byref(e))
 if not p or e.value>0:raise ValueError(f'ICU open {e.value}')
 try:
  raw=s.encode('utf-16-le');b=(W*max(4096,len(raw)*8))();C.memmove(b,raw,len(raw));ln=I(len(raw)//2);lim=I(ln.value);e=I(0)
  trans(p,b,C.byref(ln),len(b),0,C.byref(lim),C.byref(e))
  if e.value>0:raise ValueError(f'ICU transform {e.value}')
  return C.string_at(b,ln.value*2).decode('utf-16-le')
 finally:close(p)
def latin(s):
 return bool(s) and any('LATIN' in U.name(c,'') for c in s) and all(not c.isalpha() or 'LATIN' in U.name(c,'') for c in s) and not any('MYANMAR' in U.name(c,'') for c in s)
def my(c):return 'MYANMAR' in U.name(c,'')
def han(c):return 'CJK UNIFIED' in U.name(c,'') or 'CJK COMPATIBILITY IDEOGRAPH' in U.name(c,'')
def normalize(s):return ' '.join(U.normalize('NFC',s).strip().split())
def ascii_latin(s):
 s=''.join(c for c in U.normalize('NFD',s) if U.category(c)!='Mn')
 return normalize(s)
# Shan BGN/PCGN 2011 consonants, limited to unambiguous modern spellings.
CON=dict(zip('ၵၶငၸသၺတထၼပၽၾမယရလဝႀႁဢ',['k','kh','ng','ts','s','ny','t','th','n','p','ph','f','m','y','r','l','w','th','h','']))
FIN={'ၵ':'k','င':'ng','ၺ':'y','တ':'t','ၼ':'n','ပ':'p','မ':'m','ဝ':'w'}
VOW={'':'a','ႃ':'a','ၢ':'a','ိ':'i','ီ':'i','ေ':'e','ဵ':'e','ႄ':'e','ႅ':'e','ု':'u','ူ':'u','ူဝ်':'o','ူ':'u','ေႃ':'o','ွ':'o','ိူဝ်':'oe','ိူ':'oe','ိုဝ်':'ue','ို':'ue','ႂ်':'aue','ႆ':'ay','ၢႆ':'ay','ႆၢ':'ay','ွႆ':'oy','ုၺ်':'uy','ူၺ်':'uy','ိူၺ်':'oey','ိုၺ်':'uey'}
TONE=set('ႇႈးႉႊ')
EXT_SHAN=set('ၵၶၸၺၼၽၾႀႁဢၢႃႄႅႆႂဵႇႈႉႊ')
def shan(s):
 # Treat only standard modern combinations; unknown/mixed spelling is withheld.
 s=U.normalize('NFC',s)
 if s in {'ဝၢၼ်ႈ','ဝၢၼ််ႈ'}:raise ValueError('generic village label')
 out=[];i=0
 while i<len(s):
  if s[i].isspace() or s[i] in '-(),/':i+=1;continue
  if s[i] not in CON:raise ValueError('unsupported Shan onset '+s[i:])
  onset=CON[s[i]]; i+=1
  if i<len(s) and s[i] in 'ျြ':
   onset+=('y' if s[i]=='ျ' else 'r');i+=1
  # Longest explicit vowel spelling, optionally followed by a final.
  v=next((k for k in sorted(VOW,key=len,reverse=True) if s.startswith(k,i)),None)
  i+=len(v); coda=''
  if i+1<len(s) and s[i] in FIN and s[i+1]=='်':
   coda=FIN[s[i]];i+=2
  if i<len(s) and s[i] in TONE:i+=1
  if i<len(s) and s[i] not in CON and not (s[i].isspace() or s[i] in '-(),/'):raise ValueError('unsupported Shan continuation '+s[i:])
  out.append(onset+VOW[v]+coda)
 return ' '.join(out).title()
def generate(s):
 if not s or '?' in s or '\ufffd' in s:raise ValueError('source label contains uncertainty or corruption')
 if s in {'ဝၢၼ်ႈ','ရွာ','村','乡','村庄','Village'}:raise ValueError('generic name')
 if any(my(c) and ('MON' in U.name(c,'') or ('KAREN' in U.name(c,'') and not (c=='ၢ' and any(ch in EXT_SHAN-{'ၢ','ဵ'} for ch in s))) or 'AUNG' in U.name(c,'') or ord(c)>0x109f) for c in s):raise ValueError('unsupported non-Burmese Myanmar-script language')
 # Preserve already supplied Latin text; avoid treating Burmese characters as Chinese merely because of location.
 if any(c in EXT_SHAN-{'ဵ'} for c in s):
  if all(my(c) or c.isspace() or c in '-(),/' for c in s):return shan(s),'shan-bgn-inspired-approximate'
  raise ValueError('mixed or nonstandard Shan label')
 mode='icu76-myanmar-latin' if any(my(c) for c in s) else 'icu76-any-latin'
 # Mixed Han/Burmese: ICU handles each script in its own transform.
 t=ascii_latin(icu('Any-Latin',s.translate({0x200b:32,0x200c:None,0x200d:None}))).strip()
 if not latin(t):raise ValueError('unconverted script')
 if len(t)<2:raise ValueError('too short')
 if any(U.category(c) in {'Cf','Cc'} for c in t):raise ValueError('control characters')
 return t.title(),mode
def main():
 source,output=map(Path,sys.argv[1:]); data=json.loads(source.read_text());assert data['sourceSha256']==PIN
 result=[];counts=Counter()
 for row in data['matched']:
  assert latin(row['romanized'])
  result.append(dict(row,method='geonames-exact-name-and-coordinate',status='candidate'));counts['geonames']+=1
 for row in data['unmatched']:
  try:
   # Accept explicit Roman-only OSM name tags if present; do not infer aliases from nearest neighbors.
   roman=next((normalize(row['candidates'][k]) for k in ('name:en','int_name','name:my-Latn','name:zh-Latn-pinyin') if isinstance(row['candidates'].get(k),str) and latin(normalize(row['candidates'][k]))),None)
   if roman:method='osm-explicit-latin-tag'
   else:roman,method=generate(row['name'])
   assert latin(roman)
   result.append(dict(row,romanized=roman,display=f"{roman} ({row['name']})",method=method,status='candidate'));counts[method]+=1
  except ValueError as exc:
   result.append(dict(row,status='withheld',reason=str(exc)));counts['withheld']+=1
 for row in data['ambiguous']:
  result.append(dict(row,status='withheld',reason='ambiguous GeoNames evidence'));counts['withheld']+=1
 assert len(result)==2744 and len({r['id'] for r in result})==2744
 output.write_text(json.dumps({'status':'review-only; generated names are approximate, not attested','inputSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'counts':counts,'decisions':result},ensure_ascii=False,indent=2)+'\n')
 print(dict(counts))
if __name__=='__main__':main()

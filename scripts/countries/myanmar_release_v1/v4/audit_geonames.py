import json, zipfile, unicodedata as u, math, sys, hashlib
from collections import defaultdict, Counter
from pathlib import Path
def norm(s): return ' '.join(u.normalize('NFC',s).casefold().split())
def latin(s):
    return bool(s) and any('LATIN' in u.name(c,'') for c in s) and all(not c.isalpha() or 'LATIN' in u.name(c,'') for c in s)
def dist(a,b):
    y,x=map(math.radians,a); z,w=map(math.radians,b)
    return 12742000*math.asin(min(1,math.sqrt(math.sin((z-y)/2)**2+math.cos(y)*math.cos(z)*math.sin((w-x)/2)**2)))
def main():
    src, pending, output=map(Path,sys.argv[1:])
    rows=json.loads(pending.read_text())
    idx=defaultdict(list); count=0
    with zipfile.ZipFile(src) as z:
        for line in z.open('MM.txt'):
            r=line.decode().rstrip('\r\n').split('\t')
            if len(r)!=19 or r[6]!='P' or r[7] not in {'PPL','PPLA','PPLA2','PPLA3','PPLA4','PPLA5','PPLC','PPLX','PPLL','PPLG','PPLF','PPLR'} or r[8]!='MM' or not latin(r[1]): continue
            count+=1
            for s in set([r[1],r[2],*r[3].split(',')]):
                if s.strip() and not latin(s):
                    idx[norm(s)].append((r[0],r[1],(float(r[4]),float(r[5])),r[7],s))
    matches=[]; ambiguous=[]; unmatched=[]
    for row in rows:
        found={}
        for s in {row['name'],*row['candidates'].values()}:
            if not isinstance(s,str): continue
            for rec in idx.get(norm(s),[]):
                d=dist(row['point'],rec[2])
                if d<=500: found[rec[0]]=(rec,d)
        if len(found)==1:
            rec,d=next(iter(found.values()))
            matches.append(dict(row,romanized=rec[1],display=f"{rec[1]} ({row['name']})",geonamesId=rec[0],distanceMetres=round(d,2),matchedAlias=rec[4],featureCode=rec[3]))
        elif found: ambiguous.append(dict(row,geonamesIds=sorted(found)))
        else: unmatched.append(row)
    result={'status':'review-only','sourceSha256':hashlib.sha256(src.read_bytes()).hexdigest(),'license':'CC BY 4.0; GeoNames','method':'Exact normalized source/native alternate name, one active populated-place record within 500 m; no nearest-only guesses','eligibleGeoNamesRows':count,'matched':matches,'ambiguous':ambiguous,'unmatched':unmatched}
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print('GeoNames eligible',count,'exact unique',len(matches),'ambiguous',len(ambiguous),'unmatched',len(unmatched))
if __name__=='__main__': main()

"""Prepare gated Myanmar schema-v3 release candidates from the verified v4 bundle."""
import gzip, hashlib, json, sqlite3, sys, tempfile
from pathlib import Path
base,out=map(Path,sys.argv[1:])
manifest=json.loads((base/'candidate/review-manifest-MM.json').read_text())
report=json.loads((base/'candidate/review-report-MM.json').read_text())
towns={r['id']:r for r in json.loads((base/'review/gap-townships-v4.json').read_text())['rows']}
assert len(towns)==1861
assert len(manifest['packs'])==15
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
out.mkdir(exist_ok=True)
entries=[];summaries={};used=set()
with tempfile.TemporaryDirectory() as tmp:
    for order,item in enumerate(manifest['packs'],1):
        c=item['id']; gz=(base/'candidate'/item['archive']).read_bytes(); assert sha(gz)==item['sha256']
        path=Path(tmp)/(c+'.db');path.write_bytes(gzip.decompress(gz))
        with sqlite3.connect(path) as db:
            meta=dict(db.execute('SELECT key,value FROM pack_meta'))
            assert meta['territorial_boundary_review_only']=='true' and meta['pack_id']==c
            db.execute("UPDATE pack_meta SET value='state_region' WHERE key='pack_type'")
            db.execute("UPDATE pack_meta SET value='false' WHERE key='territorial_boundary_review_only'")
            db.execute("UPDATE pack_meta SET value='reviewed-myanmar-locality-v1' WHERE key='release_policy'")
            db.executemany('INSERT INTO pack_meta VALUES (?,?)', [('territorial_boundary_mode','myanmar-reviewed-locality-v1'),('territorial_boundary_reference_sha256',report['inputs']['reference'])])
            db.execute('CREATE TABLE myanmar_withheld_point (osm_identity TEXT PRIMARY KEY NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, original_name TEXT NOT NULL)')
            for r in report['packs'][c]['withheld']:
                db.execute('INSERT INTO myanmar_withheld_point VALUES (?,?,?,?)',(r['id'],*r['point'],r['originalName']))
            n=0
            for id,osm,lat,lon,district in db.execute('SELECT p.id,s.osm_identity,p.latitude,p.longitude,p.district FROM place p JOIN review_place_source s ON p.id=s.place_id'):
                r=towns.get(osm)
                if r is None:continue
                assert r['pack']==c and r['point']==[lat,lon] and district is None
                db.execute('UPDATE place SET sub_district=? WHERE id=?',(r['township'],id))
                n+=1;used.add(osm)
            db.commit()
            assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
            assert not db.execute('PRAGMA foreign_key_check').fetchall()
            assert db.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',)
        raw=path.read_bytes(); b=bytearray(gzip.compress(raw,compresslevel=9,mtime=0));b[9]=255;b=bytes(b)
        archive=c+'.db.gz';(out/archive).write_bytes(b)
        entries.append(dict(id=c,name=item['name'],adminCode=c,version=1,displayOrder=order,downloadUrl=f'https://github.com/actionanand/localtell-data/releases/download/country-mm-v1/{archive}',sha256=sha(b),compressedBytes=len(b),uncompressedBytes=len(raw)))
        summaries[c]={'reviewSha256':item['sha256'],'sha256':sha(b),'rawSha256':sha(raw),'settlements':report['packs'][c]['settlements'],'districts':report['packs'][c]['districts'],'districtUnknown':report['packs'][c]['districtUnknown'],'townshipEvidence':n,'withheld':len(report['packs'][c]['withheld'])}
        print('PASS',c,n,'township context rows',flush=True)
assert len(used)==1861
write(out/'manifest-MM.json',dict(schemaVersion=1,countryCode='MM',countryName='Myanmar',packType='state_region',packs=entries))
write(out/'provenance-MM.json',dict(status='candidate; requires Android compatibility CI before release',contract='myanmar-reviewed-locality-v1',sourceSha256=report['sourceSha256'],inputs=report['inputs'],reviewReportSha256=sha((base/'candidate/review-report-MM.json').read_bytes()),townshipEvidenceSha256=sha((base/'review/gap-townships-v4.json').read_bytes()),settlements=59248,districtCount=122,districtUnknown=1993,townshipEvidence=1861,withheldNames=17,packs=summaries,sourceAttribution=['OpenStreetMap contributors (ODbL)', 'GeoNames (CC BY 4.0)', 'ICU 76 / Unicode CLDR', 'BGN/PCGN-inspired Shan romanization'],notes='Romanized proposals are not all attested; withheld names intentionally never returned as named settlements. Township labels may be shown only at matching source points.'))

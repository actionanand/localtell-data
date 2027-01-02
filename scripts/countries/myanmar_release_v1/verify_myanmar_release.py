"""Compare every final record and geometry to the verified v4 input; no publishing."""
import gzip, hashlib, json, sqlite3, sys, tempfile
from pathlib import Path
v4,final=map(Path,sys.argv[1:])
m=json.loads((final/'manifest-MM.json').read_text())
p=json.loads((final/'provenance-MM.json').read_text())
old=json.loads((v4/'candidate/review-manifest-MM.json').read_text())
rpt=json.loads((v4/'candidate/review-report-MM.json').read_text())
towns={r['id']:r for r in json.loads((v4/'review/gap-townships-v4.json').read_text())['rows']}
assert m['schemaVersion']==1 and m['countryCode']=='MM' and m['packType']=='state_region'
assert len(m['packs'])==15 and {x['id'] for x in m['packs']}=={x['id'] for x in old['packs']}
old={x['id']:x for x in old['packs']}
sha=lambda b:hashlib.sha256(b).hexdigest()
total=unknown=withheld=context=0
with tempfile.TemporaryDirectory() as t:
    for item in m['packs']:
        c=item['id'];o=old[c]
        source=(v4/'candidate'/o['archive']).read_bytes();assert sha(source)==o['sha256']
        b=(final/(c+'.db.gz')).read_bytes();assert sha(b)==item['sha256']==p['packs'][c]['sha256'] and len(b)==item['compressedBytes']
        raw=gzip.decompress(b);assert sha(raw)==p['packs'][c]['rawSha256'] and len(raw)==item['uncompressedBytes']
        assert item['adminCode']==c and item['name']==o['name'] and item['version']==1
        a,z=Path(t)/'old.db',Path(t)/'new.db';a.write_bytes(gzip.decompress(source));z.write_bytes(raw)
        with sqlite3.connect(a) as before,sqlite3.connect(z) as after:
            assert after.execute('PRAGMA integrity_check').fetchone()==('ok',) and not after.execute('PRAGMA foreign_key_check').fetchall()
            assert after.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==('ok',)
            for table in ('place_geometry','place_geometry_rtree','review_place_source'):
                assert before.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall()==after.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall(),(c,table)
            earlier=dict(before.execute('SELECT key,value FROM pack_meta'))
            earlier.update(pack_type='state_region',territorial_boundary_review_only='false',release_policy='reviewed-myanmar-locality-v1',territorial_boundary_mode='myanmar-reviewed-locality-v1',territorial_boundary_reference_sha256=rpt['inputs']['reference'])
            assert dict(after.execute('SELECT key,value FROM pack_meta'))==earlier
            srcids=dict(before.execute('SELECT place_id,osm_identity FROM review_place_source'))
            n=0
            oldrows=before.execute('SELECT * FROM place ORDER BY id').fetchall()
            newrows=after.execute('SELECT * FROM place ORDER BY id').fetchall()
            assert len(oldrows)==len(newrows)
            for x,y in zip(oldrows,newrows):
                row=list(x);e=towns.get(srcids.get(x[0]))
                if e:
                    assert x[4] is None and x[5] is None and e['point']==list(x[-2:])
                    row[4]=e['township'];n+=1
                assert tuple(row)==y,(c,x,y)
            expected=sorted((x['id'],*x['point'],x['originalName']) for x in rpt['packs'][c]['withheld'])
            assert after.execute('SELECT * FROM myanmar_withheld_point ORDER BY osm_identity').fetchall()==expected
            assert len(srcids)==p['packs'][c]['settlements']
            total+=len(srcids);unknown+=sum(x[0] in srcids and x[5] is None for x in oldrows);withheld+=len(expected);context+=n
            print('PASS',c,'identical coordinates/rings/IDs,',n,'source township labels',flush=True)
assert (total,unknown,withheld,context)==(59248,1993,17,1861),(total,unknown,withheld,context)
print('PASS 15 final candidates; 59248 settlements; 1993 district unknown; 1861 township context; 17 guarded source points; no publication')

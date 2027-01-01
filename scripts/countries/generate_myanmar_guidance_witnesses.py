#!/usr/bin/env python3
"""Generate reproducible Myanmar guidance witnesses; no map mutation."""
import argparse, collections, gzip, json, zipfile
from pathlib import Path
from review_myanmar_v2 import pin, need, feature_geom, point, SOURCE, sha, ogr

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('v1','reference','reverse-report','output'):
        ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args()
    pin(a.v1,'v1'); pin(a.reference,'reference')
    with zipfile.ZipFile(a.v1) as z:
        admin=json.loads(gzip.decompress(z.read('myanmar-administrative-review.json.gz')))
        geo=json.loads(gzip.decompress(z.read('myanmar-geographic-review.json.gz')))
    need(admin['sourceSha256']==geo['sourceSha256']==SOURCE,'source mismatch')
    regions={f['iso']:feature_geom(f) for f in admin['features'] if (f['iso'] or '').startswith('MM-') and f['admin_level']=='4'}
    need(len(regions)==15 and all(g and g.IsValid() for g in regions.values()),'region inventory')
    mask=ogr.CreateGeometryFromJson(json.dumps(json.load(gzip.open(a.reference,'rt'))['geometry']))
    prep=mask.CreatePreparedGeometry()
    pr={k:g.CreatePreparedGeometry() for k,g in regions.items()}
    best={}
    # Select the town/city nearest a region's interior representative. Do not
    # query app predictions during selection; avoid sea-only polygon witnesses.
    centers={k:g.PointOnSurface() for k,g in regions.items()}
    for f in geo['features']:
        if f['place_type'] not in ('city','town') or not f['point'] or not f.get('name'):continue
        lat,lon=f['point'];p=point(lat,lon)
        if prep.Intersects(p):continue
        hits=[k for k,g in pr.items() if g.Contains(p)]
        if len(hits)!=1:continue
        k=hits[0]
        rank=(centers[k].Distance(p),f['osm_type'],f['osm_id'])
        if k not in best or rank<best[k][0]:
            best[k]=(rank,{'region':k,'name':f['name'],'osmType':f['osm_type'],'osmId':f['osm_id'],'latitude':lat,'longitude':lon})
    need(set(best)==set(regions),'missing region witnesses')
    r=json.loads(a.reverse_report.read_text())
    overlaps=[{'state':x['packId'],'geometryId':s['geometryId'],'latitude':s['witness'][0],'longitude':s['witness'][1]} for x in r['india'] for s in x['ringsIntersectMyanmarSource']]
    need(len(overlaps)==63,'unexpected reverse witness inventory')
    result={'status':'review-only; not a sovereignty decision','sourceSha256':SOURCE,'sourceZipSha256':sha(a.v1.read_bytes()),'indiaReferenceSha256':sha(a.reference.read_bytes()),'reverseReportSha256':sha(a.reverse_report.read_bytes()),'regionWitnesses':[best[k][1] for k in sorted(best)],'overlapWitnesses':overlaps}
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    main()

#!/usr/bin/env python3
"""Read-only address evidence scan; no live application or production mutations."""
import collections,gzip,hashlib,json,pathlib,sqlite3,sys,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'poi_tools'))
from geocode_pharmacy_addresses import split_address,scan_pbf,normalize,haversine,coordinates_valid
root=pathlib.Path('.')
catalog=json.loads((root/'data/countries.json').read_text())
meta=next(c for c in catalog['countries'] if c['id']=='cyprus')
raw=(root/meta['path']).read_bytes()
assert hashlib.sha256(raw).hexdigest()==meta['archive_sha256']
original=gzip.decompress(raw)
assert hashlib.sha256(original).hexdigest()==meta['sha256']
with tempfile.TemporaryDirectory() as tmp:
    path=pathlib.Path(tmp)/'cyprus.sqlite'
    path.write_bytes(original)
    with sqlite3.connect(path) as db:
        db.row_factory=sqlite3.Row
        rows=[dict(r) for r in db.execute("SELECT registration,address,lat,lon,location_quality FROM pharmacy_registry WHERE location_quality IN ('approximate','unlocated')")]
desired={p[:2] for r in rows if (p:=split_address(r['address']))}
points=scan_pbf(sys.argv[1],desired)
index=collections.defaultdict(list)
for p in points:
    if coordinates_valid(p['lat'],p['lon']):
        index[(normalize(p['street']),normalize(p['number']))].append(p)
matches=[];reasons=collections.Counter()
for r in rows:
    parsed=split_address(r['address'])
    if not parsed: reasons['address_unparseable']+=1;continue
    street,number,local=parsed
    choices=index[(street,number)]
    if not choices: reasons['no_mapped_street_number']+=1;continue
    exact=[p for p in choices if normalize(p['locality'])==local]
    if exact:
        choices=exact
    elif any(normalize(p['locality']) for p in choices):
        reasons['locality_conflict']+=1;continue
    else:
        # Without a named locality, require a known prior area as a safety fence.
        if r['lat'] is None or r['lon'] is None:
            reasons['no_locality_evidence']+=1;continue
        choices=[p for p in choices if haversine(r['lat'],r['lon'],p['lat'],p['lon'])<=3000]
    # Even a locality match must not contradict a known approximate area.
    if r['lat'] is not None and r['lon'] is not None:
        choices=[p for p in choices if haversine(r['lat'],r['lon'],p['lat'],p['lon'])<=3000]
    if len({(round(p['lat'],6),round(p['lon'],6)) for p in choices})!=1:
        reasons['ambiguous_or_geographic_conflict']+=1;continue
    p=choices[0]
    matches.append({'registration':r['registration'],'osm_id':p['id'],'lat':p['lat'],'lon':p['lon'],'street':street,'number':number,'locality':local,'map_locality':p['locality'],'prior_quality':r['location_quality'],'quality':'address_point','status':'candidate_for_review'})
assert len(matches)+sum(reasons.values())==len(rows)
report={'unresolved':len(rows),'unique_address_keys':len(desired),'map_address_features':len(points),'review_candidates':len(matches),'reasons':dict(reasons),'matches':matches,'production_published':False}
pathlib.Path('fresh-address-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='matches'},indent=2))

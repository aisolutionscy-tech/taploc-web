#!/usr/bin/env python3
"""Conservative pharmacy coordinate reconciliation on a QA copy only."""
import collections, math, re, sqlite3, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'poi_tools'))
from enrich_cyprus_pharmacies import business_name_key, haversine

def phone(value):
    n=re.sub(r'[^0-9]','',value or '')
    if len(n)==13 and n.startswith('00357'): n=n[5:]
    elif len(n)==11 and n.startswith('357'): n=n[3:]
    return n if len(n)==8 else ''

def located(p):
    x,y=p['lat'],p['lon']
    return isinstance(x,(int,float)) and isinstance(y,(int,float)) and math.isfinite(x) and math.isfinite(y) and 34<=x<=36 and 31<=y<=35

def identity(p):
    n=business_name_key(p['name'])
    t=phone(p['phone'])
    return (n,t) if n and t else None

def reconcile(db):
    db.row_factory=sqlite3.Row
    registered=[dict(r) for r in db.execute('SELECT * FROM pharmacy_registry')]
    osm=[dict(r) for r in db.execute("""SELECT id,name,phone,address,lat,lon,source,location_quality FROM places
        WHERE category='pharmacy' AND (id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%')""")]
    by_id=collections.defaultdict(list)
    by_official=collections.Counter()
    by_phone=collections.Counter(phone(r['phone']) for r in registered if phone(r['phone']))
    for r in registered:
        if identity(r): by_official[identity(r)]+=1
    for p in osm:
        # Only original mapped coordinates. Reject approximate or unidentified provenance.
        if located(p) and p['location_quality'] in ('exact','mapped') and p['source'] in ('osm','osm+cyprus-official','OpenStreetMap') and identity(p):
            by_id[identity(p)].append(p)
    stats=collections.Counter(); matches=[]
    for r in registered:
        if r['location_quality'] not in ('approximate','unlocated'):continue
        stats['unresolved_before']+=1
        key=identity(r)
        if not key:
            stats['missing_identity_evidence']+=1;continue
        if by_official[key]!=1 or by_phone[key[1]]!=1:
            stats['ambiguous_registration']+=1;continue
        choices=by_id[key]
        if len(choices)!=1:
            stats['no_unique_map_match']+=1;continue
        p=choices[0]
        if located(r) and haversine(r['lat'],r['lon'],p['lat'],p['lon'])>6000:
            stats['geographic_conflict']+=1;continue
        # Independently corroborated official name and unique public phone.
        # Mark mapped, not surveyed or exact. Preserve registration and address.
        updated=db.execute("""UPDATE pharmacy_registry SET lat=?,lon=?,location_quality='address_point',source=?
            WHERE registration=? AND location_quality IN ('approximate','unlocated')""",
            (p['lat'],p['lon'],'qa-registry+osm-identity:'+p['id'],r['registration']))
        assert updated.rowcount==1
        db.execute("""UPDATE places SET lat=?,lon=?,location_quality='address_point',source=?
            WHERE id=? AND category='pharmacy' AND location_quality IN ('approximate','unlocated')""",
            (p['lat'],p['lon'],'qa-registry+osm-identity:'+p['id'],'cypharm/'+r['registration']))
        matches.append({'registration':r['registration'],'osm_id':p['id'],'previous_quality':r['location_quality'],'quality':'address_point'})
    stats['upgraded']=len(matches)
    stats['unresolved_after']=stats['unresolved_before']-len(matches)
    return {'counts':dict(stats),'matches':matches}

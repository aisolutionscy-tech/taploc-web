#!/usr/bin/env python3
"""Conservative pharmacy identity reconciliation for the staged QA pack only."""
from collections import Counter, defaultdict
import math
import re
import unicodedata
from enrich_cyprus_pharmacies import business_name_key, haversine

def phone(value):
    digits=re.sub(r'[^0-9]','',value or '')
    if len(digits)==13 and digits.startswith('00357'):digits=digits[5:]
    elif len(digits)==11 and digits.startswith('357'):digits=digits[3:]
    return digits if len(digits)==8 else ''

def address(value):
    raw=unicodedata.normalize('NFKD',value or '').casefold()
    return ''.join(c for c in raw if c.isalnum())

def valid(lat,lon):
    return isinstance(lat,(int,float)) and isinstance(lon,(int,float)) and math.isfinite(lat) and math.isfinite(lon) and 34<=lat<=36 and 31<=lon<=35

def reconcile(registry, mapped):
    numbers=Counter(phone(r['phone']) for r in registry)
    index=defaultdict(list)
    for p in mapped:
        number=phone(p['phone'])
        if number and valid(p['lat'],p['lon']) and p['location_quality'] in ('mapped','exact','address_point'):
            index[number].append(p)
    results=[]; reasons=Counter()
    for r in registry:
        if r['location_quality'] not in ('approximate','unlocated'):continue
        number=phone(r['phone']); key=business_name_key(r['name'])
        if not number or numbers[number]!=1 or not key:
            reasons['ambiguous_or_missing_identity']+=1;continue
        choices=[]
        for p in index[number]:
            if business_name_key(p['name'])!=key:continue
            a,b=address(r['address']),address(p['address'])
            if a and b and a!=b:continue
            if valid(r['lat'],r['lon']):
                if haversine(r['lat'],r['lon'],p['lat'],p['lon'])>6000:continue
            elif not a or a!=b:continue
            choices.append(p)
        if len(choices)!=1:
            reasons['no_unique_map_match']+=1;continue
        p=choices[0]
        results.append({'registration':str(r['registration']),'map_source_id':p['id'],'lat':p['lat'],'lon':p['lon'],'prior_quality':r['location_quality'],'quality':'mapped'})
    return results,dict(reasons)

def apply_qa(db):
    registry=[dict(r) for r in db.execute('SELECT * FROM pharmacy_registry')]
    mapped=[dict(r) for r in db.execute("""SELECT id,name,address,phone,lat,lon,location_quality FROM places
        WHERE category='pharmacy' AND (id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%')""")]
    matches,reasons=reconcile(registry,mapped)
    for m in matches:
        source='qa-registry+osm:'+m['map_source_id']
        reg=m['registration']
        args=(m['lat'],m['lon'],source,reg)
        result=db.execute("""UPDATE pharmacy_registry SET lat=?,lon=?,location_quality='mapped',source=?
            WHERE registration=? AND location_quality IN ('approximate','unlocated')""",args)
        assert result.rowcount==1
        db.execute("""UPDATE places SET lat=?,lon=?,location_quality='mapped',source=?
            WHERE id=? AND category='pharmacy' AND location_quality IN ('approximate','unlocated')""",
            (m['lat'],m['lon'],source,'cypharm/'+reg))
    return {'matched':len(matches),'reasons':reasons,'matches':matches}

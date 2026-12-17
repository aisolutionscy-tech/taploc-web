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

def reconcile(registry, mapped, blocked_registrations=()):
    numbers=Counter(phone(r['phone']) for r in registry)
    index=defaultdict(list)
    for p in mapped:
        number=phone(p['phone'])
        if number and valid(p['lat'],p['lon']) and p['location_quality'] in ('mapped','exact','address_point'):
            index[number].append(p)
    results=[]; reasons=Counter(); blocked={str(value) for value in blocked_registrations}
    for r in registry:
        if r['location_quality'] not in ('approximate','unlocated'):continue
        if str(r['registration']) in blocked:
            reasons['manually_deferred']+=1;continue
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

def review_name_candidates(registry, mapped):
    """Review queue only: a full-name/locality match is not verified GPS.
    Include legacy OSM records with NULL quality, but never centroid records.
    No coordinates or registry values are modified by this function.
    """
    reg_index=defaultdict(list)
    map_index=defaultdict(list)
    for r in registry:
        key=business_name_key(r['name'])
        if len(key)>=2:reg_index[key].append(r)
    for p in mapped:
        key=business_name_key(p['name'])
        if (len(key)>=2 and p['id'].startswith(('node/','way/','relation/'))
                and valid(p['lat'],p['lon'])
                and p['location_quality'] in (None,'mapped','exact','address_point')):
            map_index[key].append(p)
    candidates=[]; reasons=Counter()
    for r in registry:
        if r['location_quality'] not in ('approximate','unlocated'):continue
        key=business_name_key(r['name'])
        if len(key)<2 or len(reg_index[key])!=1:
            reasons['ambiguous_or_short_name']+=1;continue
        matches=map_index[key]
        if len(matches)!=1:
            reasons['no_unique_mapped_name']+=1;continue
        p=matches[0]
        a,b=address(r['address']),address(p['address'])
        rn,pn=phone(r['phone']),phone(p['phone'])
        if (a and b and a!=b) or (rn and pn and rn!=pn):
            reasons['conflicting_contact_or_address']+=1;continue
        area_distance=None
        if valid(r['lat'],r['lon']):
            area_distance=haversine(r['lat'],r['lon'],p['lat'],p['lon'])
            if area_distance>4000:
                reasons['outside_locality_fence']+=1;continue
        elif not (a and a==b):
            reasons['no_locality_evidence']+=1;continue
        candidates.append(dict(registration=str(r['registration']),
            official_name=r['name'],official_address=r['address'],
            mapped_name=p['name'],mapped_address=p['address'],
            map_source_id=p['id'],candidate_lat=p['lat'],candidate_lon=p['lon'],
            prior_quality=r['location_quality'],area_pin_separation_m=round(area_distance) if area_distance is not None else None,
            same_phone=bool(rn and rn==pn),same_address=bool(a and a==b),
            status='requires_independent_review'))
    return {'candidate_count':len(candidates),'reasons':dict(reasons),
            'candidates':candidates,'coordinates_applied':False}

def apply_qa(db, blocked_registrations=()):
    registry=[dict(r) for r in db.execute('SELECT * FROM pharmacy_registry')]
    mapped=[dict(r) for r in db.execute("""SELECT id,name,address,phone,lat,lon,location_quality FROM places
        WHERE category='pharmacy' AND (id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%')""")]
    matches,reasons=reconcile(registry,mapped,blocked_registrations)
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

def apply_reviewed_qa(db, evidence):
    """Apply individually corroborated existing OSM points to QA only.

    Exact snapshot guards prevent silently reusing a review for changed
    business identities or moved map points. Never use third-party coordinates.
    """
    assert evidence.get('qa_only') is True
    entries=evidence['entries']
    assert len({str(e['registration']) for e in entries})==len(entries)
    assert len({e['map_source_id'] for e in entries})==len(entries)
    registry=[dict(r) for r in db.execute('SELECT * FROM pharmacy_registry')]
    mapped=[dict(r) for r in db.execute("""SELECT id,name,address,phone,lat,lon,location_quality FROM places
        WHERE category='pharmacy' AND (id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%')""")]
    eligible={(m['registration'],m['map_source_id']):m for m in review_name_candidates(registry,mapped)['candidates']}
    applied=[]
    for e in entries:
        reg=str(e['registration'])
        m=eligible.get((reg,e['map_source_id']))
        assert m is not None, 'Stale or ambiguous reviewed candidate: '+reg
        r=next(r for r in registry if str(r['registration'])==reg)
        assert r['name']==e['expected_name'] and r['address']==e['expected_address'], 'Changed registry identity: '+reg
        assert phone(r['phone'])==e['expected_phone'], 'Changed registry phone: '+reg
        assert m['candidate_lat']==e['osm_lat'] and m['candidate_lon']==e['osm_lon'], 'Changed OSM coordinates: '+reg
        assert e['review_source'].startswith('https://') and e['review_note'].strip()
        if e.get('require_osm_phone_match',False):
            assert m['same_phone'], 'Reviewed OSM telephone no longer matches: '+reg
        source='qa-reviewed-osm:'+e['map_source_id']
        params=(m['candidate_lat'],m['candidate_lon'],source)
        changed=db.execute("""UPDATE pharmacy_registry SET lat=?,lon=?,location_quality='mapped',source=?
            WHERE registration=? AND location_quality IN ('approximate','unlocated')""",(*params,reg))
        assert changed.rowcount==1
        changed=db.execute("""UPDATE places SET lat=?,lon=?,location_quality='mapped',source=?
            WHERE id=? AND category='pharmacy' AND location_quality IN ('approximate','unlocated')""",(*params,'cypharm/'+reg))
        assert changed.rowcount==1
        applied.append({'registration':reg,'map_source_id':e['map_source_id'],'review_source':e['review_source'],'quality':'mapped'})
    return {'applied':len(applied),'entries':applied,'qa_only':True}


def summarize_review_progress(evidence, remaining):
    """Classify the remaining shortlist without applying any deferred coordinates.

    Fail on an inconsistent QA ledger instead of reporting misleading coverage.
    The input is the post-application candidate queue for this exact snapshot.
    """
    assert evidence.get('qa_only') is True
    applied = [str(e['registration']) for e in evidence['entries']]
    deferred = evidence.get('deferred_reviews', {}).get('entries', [])
    deferred_ids = [str(e['registration']) for e in deferred]
    assert len(set(applied)) == len(applied), 'Duplicate applied registration'
    assert len(set(deferred_ids)) == len(deferred_ids), 'Duplicate deferred registration'
    assert not set(applied).intersection(deferred_ids), 'Applied and deferred overlap'
    candidates = remaining['candidates']
    pending = {str(c['registration']): c for c in candidates}
    assert len(pending) == len(candidates) == remaining['candidate_count'], 'Inconsistent candidate queue'
    assert not set(applied).intersection(pending), 'Applied registration still pending'
    for e in deferred:
        reg = str(e['registration'])
        assert reg in pending and pending[reg]['map_source_id'] == e['map_source_id'], 'Stale deferred candidate: ' + reg
        assert e['reason'].strip() and e['review_source'].startswith('https://'), 'Missing deferred evidence: ' + reg
    unreviewed = sorted(set(pending) - set(deferred_ids))
    return dict(shortlist_size=len(applied)+len(pending), reviewed_applied=len(applied),
                reviewed_deferred=len(deferred), remaining=len(pending),
                unreviewed=len(unreviewed), unreviewed_registrations=unreviewed,
                deferred_registrations=sorted(deferred_ids), qa_only=True)

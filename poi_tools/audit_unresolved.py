#!/usr/bin/env python3
"""Measure unresolved, retained POIs and cross-source pharmacy proximity.

Reporting-only. Does not mutate source packs or infer business identities.
"""
import argparse
import gzip
import json
import math
import sqlite3
import tempfile
from collections import defaultdict
from pathlib import Path

GENERIC={
    '','pharmacy','φαρμακείο','φαρμακειο','unknown','unnamed place','no name',
    'name not mapped','shop','supermarket','convenience store','grocery store',
    'atm','bank','fuel station','clinic','hospital','doctor','dentist',
    'police station','post office','fire station','bakery'
}
def valid_name(value):
    v=(value or '').strip().casefold()
    return bool(v and v not in GENERIC and not v.startswith(('unnamed ', 'unknown ')))

def nearby_meters(a,b,c,d):
    phi1,phi2=math.radians(a),math.radians(c)
    dx=phi2-phi1; dy=math.radians(d-b)
    h=math.sin(dx/2)**2+math.cos(phi1)*math.cos(phi2)*math.sin(dy/2)**2
    return 12742017.6*math.asin(min(1,math.sqrt(max(0,h))))

def audit(db):
    records=db.execute('''SELECT id,category,name,brand,operator,network,
                                 phone,address,lat,lon,source FROM places''').fetchall()
    categories=defaultdict(lambda:{'total':0,'identified':0,'unresolved':0,
        'unresolved_with_phone':0,'unresolved_with_address':0})
    missing_pharm=[]
    official=[]
    for oid,cat,name,brand,operator,network,phone,address,lat,lon,source in records:
        group=categories[cat];group['total']+=1
        identified=any(valid_name(x) for x in (name,brand,operator,network))
        if identified:
            group['identified']+=1
        else:
            group['unresolved']+=1
            if phone and phone.strip():group['unresolved_with_phone']+=1
            if address and address.strip():group['unresolved_with_address']+=1
            if cat=='pharmacy':missing_pharm.append((lat,lon))
        if cat=='pharmacy' and source=='cyprus-official' and identified:
            official.append((lat,lon))
    # Locations indicate potential duplicates, NOT verified same business.
    proximity={str(x):0 for x in (10,25,50,100)}
    for lat,lon in missing_pharm:
        nearest=min((nearby_meters(lat,lon,x,y) for x,y in official),default=float('inf'))
        for radius in (10,25,50,100):
            if nearest<=radius:proximity[str(radius)]+=1
    return {'total_pois':len(records),'identified':sum(x['identified'] for x in categories.values()),
      'unresolved':sum(x['unresolved'] for x in categories.values()),
      'categories':dict(sorted(categories.items())),
      'pharmacies_unresolved_near_official_by_radius_m':proximity,
      'warning':'Geographic proximity alone is not proof of identity; do not infer names.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    with tempfile.NamedTemporaryFile(suffix='.sqlite') as temp:
        with gzip.open(args.archive,'rb') as src:
            for chunk in iter(lambda:src.read(1024*1024),b''):
                temp.write(chunk)
        temp.flush()
        with sqlite3.connect(temp.name) as db:
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise ValueError('Corrupt input pack')
            report=audit(db)
    Path(args.output).parent.mkdir(parents=True,exist_ok=True)
    Path(args.output).write_text(json.dumps(report,indent=2))
    print(json.dumps({key:report[key] for key in ('total_pois','identified','unresolved',
          'pharmacies_unresolved_near_official_by_radius_m')},indent=2))

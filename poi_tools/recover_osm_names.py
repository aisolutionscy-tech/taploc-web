#!/usr/bin/env python3
"""Recover real names from strictly matching duplicate OSM objects.

Never invent business identities, merge objects, or discard locations.
Only copy a verified name when category, full public phone number and
coordinates (<= 12 m) match uniquely. Reject generic category labels.
"""
import math
import re
import sqlite3
from collections import defaultdict

GENERIC = {
    'pharmacy', 'φαρμακείο', 'φαρμακειο', 'unknown', 'unnamed',
    'unnamed place', 'no name', 'name not mapped', 'shop', 'store',
    'supermarket', 'market', 'grocery', 'grocery store',
    'convenience store', 'atm', 'bank', 'fuel', 'fuel station',
    'hospital', 'clinic', 'doctor', 'dentist', 'police', 'police station',
    'post office', 'fire station', 'bakery', 'chemist'
}

def identity(value):
    name = str(value or '').strip()
    if not name or name.casefold() in GENERIC:
        return None
    if name.casefold().startswith(('unnamed ', 'unknown ', 'unidentified ')):
        return None
    return name

def phone_key(value):
    digits = re.sub(r'[^0-9]', '', str(value or ''))
    # Require a full Cyprus/international landline-style public number,
    # not a short extension or partial number.
    return digits[-8:] if len(digits) >= 8 else ''

def meters(a, b, c, d):
    phi1, phi2 = math.radians(a), math.radians(c)
    dx = phi2 - phi1
    dy = math.radians(d - b)
    h = math.sin(dx / 2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dy / 2)**2
    return 12742017.6 * math.asin(min(1.0, math.sqrt(max(0.0, h))))

def recover(db):
    """Update only anonymous OSM objects with unique, nearby named matches."""
    rows = db.execute('''SELECT id,category,name,brand,operator,network,phone,
                                lat,lon,address FROM places''').fetchall()
    named = defaultdict(list)
    for row in rows:
        osm_id, category, name, brand, operator, network, phone, lat, lon, address = row
        key = phone_key(phone)
        usable = identity(name) or identity(brand) or identity(operator) or identity(network)
        if key and usable and lat is not None and lon is not None:
            named[(category, key)].append((osm_id, usable, lat, lon, address))
    proposed = []
    for row in rows:
        osm_id, category, name, brand, operator, network, phone, lat, lon, address = row
        if not osm_id.startswith(('node/','way/','relation/')):
            continue
        if any(identity(value) for value in (name,brand,operator,network)):
            continue
        key = phone_key(phone)
        if not key or lat is None or lon is None:
            continue
        matches=[]
        for candidate_id, candidate_name, c_lat, c_lon, c_addr in named.get((category,key),[]):
            if candidate_id == osm_id or meters(lat,lon,c_lat,c_lon) > 12:
                continue
            if address and c_addr and address.strip().casefold() != c_addr.strip().casefold():
                continue
            matches.append((candidate_id,candidate_name))
        # Exactly one source object. Even two names that look similar
        # are not sufficient to safely assign a business identity.
        if len(matches) == 1:
            proposed.append((matches[0][1],osm_id))
    updated=0
    for new_name,osm_id in proposed:
        result=db.execute('''UPDATE places SET name=?
            WHERE id=? AND (name IS NULL OR TRIM(name)='' OR LOWER(TRIM(name)) IN (
                'pharmacy','φαρμακείο','φαρμακειο','unknown','unnamed place',
                'supermarket','shop','convenience store','atm','bank',
                'fuel station','hospital','clinic','doctor','dentist',
                'police station','post office','fire station','bakery'))
        ''',(new_name,osm_id))
        updated+=result.rowcount
    return {'recovered':updated,'original_pois':len(rows),'unresolved':sum(
        1 for row in rows if not any(identity(v) for v in row[2:6]))-updated}

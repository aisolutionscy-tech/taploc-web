#!/usr/bin/env python3
"""Refresh the names of existing OSM POIs by exact node/way/relation ID.

Never geocode, infer from proximity, overwrite verified names, delete POIs,
or replace the published dataset with a smaller extract.
"""
import argparse
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path

GENERIC = frozenset({
    'pharmacy','φαρμακείο','φαρμακειο','unknown','unnamed place','no name',
    'shop','supermarket','convenience store','grocery store','atm','bank',
    'fuel station','clinic','hospital','doctor','dentist','police station'
})
CATEGORIES = {
    'pharmacy': (('amenity','pharmacy'),('healthcare','pharmacy')),
    'supermarket': (('shop','supermarket'),),
    'convenience': (('shop','convenience'),),
    'grocery': (('shop','grocery'),),
    'hospital': (('amenity','hospital'),),
    'clinic': (('amenity','clinic'),),
    'doctor': (('amenity','doctors'),('healthcare','doctor')),
    'dentist': (('amenity','dentist'),('healthcare','dentist')),
    'fuel': (('amenity','fuel'),),
    'atm': (('amenity','atm'),),
    'bank': (('amenity','bank'),),
    'police': (('amenity','police'),),
    'post_office': (('amenity','post_office'),),
    'fire_station': (('amenity','fire_station'),),
    'bakery': (('shop','bakery'),),
    'greengrocer': (('shop','greengrocer'),),
    'butcher': (('shop','butcher'),),
    'ev_charging': (('amenity','charging_station'),)
}
NAME_KEYS = ('name:en','official_name:en','name','official_name','name:el','name:local',
             'short_name','loc_name','alt_name')

def meaningful(value):
    name = str(value or '').strip()
    if not name or name.casefold() in GENERIC:
        return None
    if name.casefold().startswith(('unnamed ', 'unknown ')):
        return None
    return name

def find_name(tags, category):
    allowed = CATEGORIES.get(category)
    if not allowed or not any(tags.get(k)==v for k,v in allowed):
        return None
    for key in NAME_KEYS:
        name = meaningful(tags.get(key))
        if name:
            return name
    return None

def refresh(db_path, pbf_path, target_path):
    import osmium
    source, target = Path(db_path), Path(target_path)
    if source.resolve()==target.resolve() or target.exists():
        raise ValueError('Refusing to overwrite the input or another pack')
    with sqlite3.connect(source) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise ValueError('Corrupt input pack')
        rows = db.execute('''SELECT id,category,name,brand,operator,network
                             FROM places WHERE id LIKE 'node/%' OR
                             id LIKE 'way/%' OR id LIKE 'relation/%' ''').fetchall()
        before = db.execute('SELECT COUNT(*) FROM places').fetchone()[0]
    unresolved = {osm_id:category for osm_id,category,name,brand,operator,network in rows
                  if not any(meaningful(x) for x in (name,brand,operator,network))}
    proposed = {}
    class Scan(osmium.SimpleHandler):
        def consider(self, kind, obj):
            osm_id = kind+'/'+str(obj.id)
            category = unresolved.get(osm_id)
            if category is None:
                return
            tags = {k:v for k,v in obj.tags}
            found = find_name(tags, category)
            if found:
                proposed[osm_id] = found
        def node(self, obj): self.consider('node',obj)
        def way(self, obj): self.consider('way',obj)
        def relation(self, obj): self.consider('relation',obj)
    Scan().apply_file(str(pbf_path),locations=False)
    shutil.copyfile(source,target)
    updated=0
    try:
        with sqlite3.connect(target) as db:
            with db:
                for osm_id,name in proposed.items():
                    result=db.execute('''UPDATE places SET name=?
                        WHERE id=? AND (name IS NULL OR TRIM(name)='' OR
                          LOWER(TRIM(name)) IN (
                            'pharmacy','φαρμακείο','φαρμακειο','unknown',
                            'unnamed place','supermarket','shop',
                            'convenience store','grocery store','atm','bank',
                            'fuel station','clinic','hospital','doctor','dentist',
                            'police station')) AND
                        (brand IS NULL OR TRIM(brand)='') AND
                        (operator IS NULL OR TRIM(operator)='') AND
                        (network IS NULL OR TRIM(network)='')''',
                        (name,osm_id))
                    updated += result.rowcount
            after = db.execute('SELECT COUNT(*) FROM places').fetchone()[0]
            if after != before or db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise ValueError('POI count or SQLite integrity changed')
            ids_before = {r[0] for r in rows}
            ids_after = {r[0] for r in db.execute(
                "SELECT id FROM places WHERE id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%'")}
            if ids_before != ids_after:
                raise ValueError('OSM IDs changed')
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    report={'before':before,'after':after,'unresolved_osm_before':len(unresolved),
            'verified_new_names':updated,'remaining_unresolved_osm':len(unresolved)-updated,
            'method':'same OSM type+ID and same POI category from fresh Geofabrik OSM extract',
            'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',required=True)
    parser.add_argument('--pbf',required=True)
    parser.add_argument('--out',required=True)
    parser.add_argument('--report',required=True)
    args=parser.parse_args()
    result=refresh(args.db,args.pbf,args.out)
    Path(args.report).write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

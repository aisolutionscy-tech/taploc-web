#!/usr/bin/env python3
"""Build a real offline SQLite POI pack from a Geofabrik OSM PBF."""
import argparse, datetime, hashlib, json, re, sqlite3
from pathlib import Path
CATEGORIES={
('shop','supermarket'):'supermarket',('shop','convenience'):'convenience',
('shop','grocery'):'grocery',('shop','bakery'):'bakery',
('shop','chemist'):'chemist',
('shop','greengrocer'):'greengrocer',('shop','butcher'):'butcher',
('amenity','pharmacy'):'pharmacy',('healthcare','pharmacy'):'pharmacy',
('amenity','hospital'):'hospital',('amenity','clinic'):'clinic',
('amenity','doctors'):'doctor',('amenity','dentist'):'dentist',
('healthcare','hospital'):'hospital',('healthcare','clinic'):'clinic',
('healthcare','doctor'):'doctor',('healthcare','dentist'):'dentist',
('amenity','fuel'):'fuel',('amenity','atm'):'atm',('amenity','bank'):'bank',
('amenity','police'):'police',('amenity','post_office'):'post_office',
('amenity','fire_station'):'fire_station',('amenity','townhall'):'townhall',
('amenity','courthouse'):'courthouse',
('amenity','toilets'):'toilets',('amenity','drinking_water'):'drinking_water',
('amenity','parking'):'parking',('amenity','charging_station'):'ev_charging',
('shop','laundry'):'laundry'
}
def category(tags):
    # Multiple OSM tag conventions can refer to an actual pharmacy.
    # A chemist is *not automatically* a licensed pharmacy: only promote
    # one when explicit healthcare=pharmacy / dispensing=yes is present.
    if tags.get('healthcare') == 'pharmacy' or tags.get('amenity') == 'pharmacy':
        return 'pharmacy'
    if tags.get('shop') == 'chemist' and tags.get('dispensing') == 'yes':
        return 'pharmacy'
    for k in ('amenity','healthcare','shop'):
        v=tags.get(k)
        if (k,v) in CATEGORIES: return CATEGORIES[k,v]
    return None
def source_for_pbf(pbf):
    """Report the actual downloader provenance, rejecting forged provider tags."""
    marker = Path(str(pbf) + '.source')
    if not marker.exists():
        return 'OpenStreetMap via Geofabrik'
    provider = marker.read_text(encoding='utf-8').strip()
    if provider not in ('OpenStreetMap via Geofabrik', 'OpenStreetMap via BBBike'):
        raise ValueError('Unrecognized OSM provider marker')
    return provider

def sha256_file(path, chunk_size=1024 * 1024):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b''):
            digest.update(chunk)
    return digest.hexdigest()

def build(pbf,out,region):
    import osmium
    pbf,out=Path(pbf),Path(out)
    if not pbf.is_file() or pbf.stat().st_size<1000:
        raise ValueError('Missing or implausibly small input PBF')
    if not re.fullmatch(r'[a-z0-9-]+(?:/[a-z0-9-]+)*',region):
        raise ValueError('Unsafe region identifier')
    out.parent.mkdir(parents=True,exist_ok=True)
    tmp=out.with_suffix('.partial.sqlite'); tmp.unlink(missing_ok=True)
    db=sqlite3.connect(tmp)
    db.executescript("""
      CREATE TABLE places (id TEXT PRIMARY KEY, category TEXT NOT NULL, name TEXT,
        lat REAL NOT NULL, lon REAL NOT NULL, opening_hours TEXT, phone TEXT, website TEXT,
        brand TEXT, operator TEXT, network TEXT, address TEXT);
      CREATE INDEX idx_cat ON places(category);
      CREATE VIRTUAL TABLE geo USING rtree(place_rowid,min_lat,max_lat,min_lon,max_lon);
    """)
    class Handler(osmium.SimpleHandler):
        def save(self,identity,tags,lat,lon):
            cat=category(tags)
            if not cat or not (-90<=lat<=90 and -180<=lon<=180): return
            def english(key):
                return (tags.get(key + ':en') or '').strip() or (tags.get(key) or '').strip() or None
            address=(tags.get('addr:full:en') or '').strip() or ', '.join(p for p in (
                ' '.join(x for x in (english('addr:street'),tags.get('addr:housenumber')) if x),
                english('addr:city') or english('addr:suburb') or english('addr:village'),
            ) if p) or None
            db.execute('INSERT OR REPLACE INTO places VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
               (identity,cat,(tags.get('name:en') or '').strip() or (tags.get('official_name:en') or '').strip() or tags.get('name') or tags.get('name:el'),lat,lon,
                tags.get('opening_hours'),tags.get('contact:phone') or tags.get('phone'),
                tags.get('contact:website') or tags.get('website'),
                english('brand'),
                english('operator'),
                english('network'),address))
        def node(self,n):
            if n.location.valid() and category(n.tags):
                self.save('node/'+str(n.id),n.tags,n.location.lat,n.location.lon)
        def area(self,a):
            if not category(a.tags): return
            try:
                ring=next(iter(a.outer_rings()))
                coords=[(v.lat,v.lon) for v in ring if v.location.valid()]
                if len(coords)>1 and coords[0]==coords[-1]:coords.pop()
                if not coords: return
                is_way=a.from_way() if hasattr(a,'from_way') else a.id%2==0
                native=a.orig_id() if hasattr(a,'orig_id') else a.id//2
                self.save(('way/' if is_way else 'relation/')+str(native),a.tags,
                   sum(v[0] for v in coords)/len(coords),
                   sum(v[1] for v in coords)/len(coords))
            except (ValueError,RuntimeError,OverflowError,StopIteration): pass
    try:
        with db:
            Handler().apply_file(str(pbf),locations=True)
            db.executemany('INSERT INTO geo VALUES(?,?,?,?,?)',
                ((rid,lat,lat,lon,lon) for rid,lat,lon in db.execute('SELECT rowid,lat,lon FROM places')))
        count=db.execute('SELECT COUNT(*) FROM places').fetchone()[0]
        if count==0: raise ValueError('Zero POIs extracted; refusing to publish')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise ValueError('SQLite integrity check failed')
        counts=dict(db.execute('SELECT category,COUNT(*) FROM places GROUP BY category'))
        named=db.execute('SELECT COUNT(*) FROM places WHERE name IS NOT NULL AND trim(name) != \'\'').fetchone()[0]
        hours=db.execute('SELECT COUNT(*) FROM places WHERE opening_hours IS NOT NULL AND trim(opening_hours) != \'\'').fetchone()[0]
        assert db.execute('SELECT COUNT(*) FROM geo').fetchone()[0]==count
    except BaseException:
        db.close();tmp.unlink(missing_ok=True);raise
    db.close();tmp.replace(out)
    meta={'region':region,'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'file':out.name,'places':count,'categories':counts,'size_bytes':out.stat().st_size,
       'sha256':sha256_file(out),'named_places':named,'with_opening_hours':hours,
       'source':source_for_pbf(pbf),'license':'ODbL 1.0',
       'note':'OSM opening hours are not verified real-time opening status.'}
    out.with_suffix('.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    return meta
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--pbf',required=True);p.add_argument('--out',required=True)
    p.add_argument('--region',required=True);a=p.parse_args()
    print(json.dumps(build(a.pbf,a.out,a.region),indent=2))

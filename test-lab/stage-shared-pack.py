#!/usr/bin/env python3
"""Stage a shared Cyprus SQLite candidate for native QA; never publish production data."""
import collections,gzip,hashlib,json,math,pathlib,sqlite3,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'poi_tools'))
from reconcile_registry_locations import apply_qa
from importlib import import_module
reconcile=import_module('reconcile-pharmacy-points').reconcile
ROOT=pathlib.Path('.')
OUT=ROOT/'qa-cyprus'
OUT.mkdir(exist_ok=True)
dbfile=OUT/'cyprus.sqlite'
dbfile.unlink(missing_ok=True)
catalog=json.loads((ROOT/'data/countries.json').read_text())
meta=next(c for c in catalog['countries'] if c['id']=='cyprus')
archive=(ROOT/meta['path']).read_bytes()
assert hashlib.sha256(archive).hexdigest()==meta['archive_sha256']
original=gzip.decompress(archive)
assert hashlib.sha256(original).hexdigest()==meta['sha256']
dbfile.write_bytes(original)
with sqlite3.connect(dbfile) as db:
    db.row_factory=sqlite3.Row
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    original_count=db.execute('SELECT COUNT(*) FROM places').fetchone()[0]
    assert original_count==meta['places']
    registry_count=db.execute('SELECT COUNT(*) FROM pharmacy_registry').fetchone()[0]
    hospitals=[dict(r) for r in db.execute("SELECT * FROM places WHERE category='hospital'")]
    js="""import {citizenCentres} from './test-lab/citizen-centres.mjs';
import {municipalCentres} from './test-lab/municipal-centres.mjs';
import {matchPublicHospitals} from './test-lab/health-directory.mjs';
import {reconcileCourts} from './test-lab/court-locations.mjs';
import {readFileSync} from 'node:fs';
const hospitalRows=JSON.parse(readFileSync(0,'utf8'));
const government=JSON.parse(readFileSync('test-lab/government-services.json','utf8')).places;
console.log(JSON.stringify([...citizenCentres,...municipalCentres,...reconcileCourts(government),...matchPublicHospitals(hospitalRows)]));
"""
    rows=json.loads(subprocess.run(['node','--input-type=module','-e',js],input=json.dumps(hospitals),text=True,capture_output=True,check=True).stdout)
    counts=collections.Counter(); unlocated=collections.Counter()
    with db:
        pharmacy_reconciliation=reconcile(db)
        db.execute("""CREATE TABLE IF NOT EXISTS qa_verified_directory (
            id TEXT PRIMARY KEY, category TEXT NOT NULL, name TEXT NOT NULL,
            address TEXT, phone TEXT, website TEXT, lat REAL, lon REAL,
            location_quality TEXT NOT NULL, source TEXT NOT NULL,
            map_source_id TEXT, candidate_count INTEGER)""")
        seen=set()
        for row in rows:
            identity=row['id'];category=row['category'];name=row['name']
            assert identity not in seen and name.strip()
            seen.add(identity)
            assert category in ('citizen_service','townhall','fire_station','courthouse','hospital')
            lat,lon=row.get('lat'),row.get('lon')
            source=row.get('source') or ''
            assert source.strip()
            located=all(isinstance(v,(int,float)) and math.isfinite(v) for v in (lat,lon))
            if located:
                assert 34<=lat<=36 and 31<=lon<=35
                assert row['location_quality'] not in ('approximate','unlocated')
            else:
                assert lat is None and lon is None
                unlocated[category]+=1
            db.execute("""INSERT INTO qa_verified_directory VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (identity,category,name,row.get('address'),row.get('phone'),row.get('website'),lat,lon,row['location_quality'],source,row.get('map_source_id'),row.get('candidate_count')))
            if not located:continue
            # Keep original source rows intact. Native QA can explicitly select
            # qa-shso records for the verified healthcare subset in Cyprus.
            provenance=('qa-shso+osm:' if category=='hospital' else 'qa-directory:')+source
            db.execute("""INSERT INTO places(id,category,name,lat,lon,phone,website,address,source,location_quality)
                       VALUES(?,?,?,?,?,?,?,?,?,?)""",(identity,category,name,lat,lon,row.get('phone'),row.get('website'),row.get('address'),provenance,row['location_quality']))
            counts[category]+=1
        pharmacy_reconciliation=apply_qa(db)
        assert db.execute('SELECT COUNT(*) FROM pharmacy_registry').fetchone()[0]==registry_count
        assert db.execute('SELECT COUNT(*) FROM places').fetchone()[0]==original_count+sum(counts.values())
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    report={'base_places':original_count,'added_located':dict(counts),'unlocated_directory_only':dict(unlocated),'pharmacy_registry_count_preserved':registry_count,'pharmacy_reconciliation':pharmacy_reconciliation,'hospital_matches':[{'name':r['name'],'map_source_id':r.get('map_source_id'),'candidate_count':r.get('candidate_count')} for r in rows if r['category']=='hospital'],'pharmacy_reconciliation':pharmacy_reconciliation,'production_published':False}
report['sha256']=hashlib.sha256(dbfile.read_bytes()).hexdigest()
compressed=OUT/'cyprus.sqlite.gz'
compressed.write_bytes(gzip.compress(dbfile.read_bytes(),mtime=0))
report['archive_sha256']=hashlib.sha256(compressed.read_bytes()).hexdigest()
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))

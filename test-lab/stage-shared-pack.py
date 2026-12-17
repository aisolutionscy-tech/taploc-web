#!/usr/bin/env python3
"""Stage a shared Cyprus SQLite candidate for native QA; never publish production data."""
import collections,gzip,hashlib,json,math,pathlib,sqlite3,subprocess,sys,datetime,shutil
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'poi_tools'))
from reconcile_registry_locations import apply_qa, review_name_candidates, apply_reviewed_qa, summarize_review_progress
from apply_pharmacy_address_matches import apply as apply_address_matches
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
        review_manifest=json.loads((ROOT/'test-lab/pharmacy-reviewed-osm.json').read_text())
        deferred_registrations={str(e['registration']) for e in
            review_manifest.get('deferred_reviews',{}).get('entries',[])}
        pharmacy_reconciliation=apply_qa(db,deferred_registrations)
        reviewed_qa=apply_reviewed_qa(db,review_manifest)
        print('PHARMACY_REVIEW_APPLIED '+json.dumps(reviewed_qa,ensure_ascii=False))
        review_registry=[dict(r) for r in db.execute('SELECT * FROM pharmacy_registry')]
        review_mapped=[dict(r) for r in db.execute("""SELECT id,name,address,phone,lat,lon,location_quality FROM places
            WHERE category='pharmacy' AND (id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%')""")]
        review=review_name_candidates(review_registry,review_mapped)
        progress=summarize_review_progress(review_manifest,review)
        print('PHARMACY_REVIEW_PROGRESS '+json.dumps(progress))
        (OUT/'pharmacy-coordinate-review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
        print('PHARMACY_COORDINATE_REVIEW '+json.dumps({'candidate_count':review['candidate_count'],'reasons':review['reasons'],'coordinates_applied':False}))
        assert db.execute('SELECT COUNT(*) FROM pharmacy_registry').fetchone()[0]==registry_count
        assert db.execute('SELECT COUNT(*) FROM places').fetchone()[0]==original_count+sum(counts.values())
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    report={'base_places':original_count,'added_located':dict(counts),'unlocated_directory_only':dict(unlocated),'pharmacy_registry_count_preserved':registry_count,'hospital_matches':[{'name':r['name'],'map_source_id':r.get('map_source_id'),'candidate_count':r.get('candidate_count')} for r in rows if r['category']=='hospital'],'pharmacy_reconciliation':pharmacy_reconciliation,'reviewed_pharmacy_coordinates':reviewed_qa,'pharmacy_review_progress':progress,'production_published':False}
reviewed_address=apply_address_matches(dbfile,ROOT/'test-lab/pharmacy-reviewed-address.json',reviewed_qa=True)
assert reviewed_address['original_pois']==reviewed_address['final_pois']
with sqlite3.connect(dbfile) as db:
    assert db.execute('SELECT COUNT(*) FROM pharmacy_registry').fetchone()[0]==registry_count
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
report['reviewed_pharmacy_addresses']=reviewed_address
print('PHARMACY_ADDRESS_REVIEW_APPLIED '+json.dumps(reviewed_address))
report['sha256']=hashlib.sha256(dbfile.read_bytes()).hexdigest()
compressed=OUT/'cyprus.sqlite.gz'
compressed.write_bytes(gzip.compress(dbfile.read_bytes(),mtime=0))
report['archive_sha256']=hashlib.sha256(compressed.read_bytes()).hexdigest()
# Produce an isolated, native-shaped catalog with the staged checksums.
# Do not modify the published data/countries.json or production archive.
qa_root=OUT/'native-fixture'
qa_path=qa_root/meta['path']
qa_path.parent.mkdir(parents=True,exist_ok=True)
shutil.copyfile(compressed,qa_path)
timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
qa_meta=dict(meta,sha256=report['sha256'],archive_sha256=report['archive_sha256'],
    places=original_count+sum(counts.values()),compressed_bytes=compressed.stat().st_size,
    verified_at=timestamp,qa_only=True,
    additional_source=meta.get('additional_source','')+'; QA public directory: SHSO, Cyprus public data and OSM')
qa_catalog={'schema_version':catalog['schema_version'],'countries':[qa_meta],
    'updated_at':timestamp,'qa_only':True}
(qa_root/'data/countries.json').write_text(json.dumps(qa_catalog,ensure_ascii=False,indent=2)+'\n')
# Verify the exact catalog/archive pair from the fixture, independent of the
# report. A stale base hash or wrong byte count must fail before artifact upload.
loaded=json.loads((qa_root/'data/countries.json').read_text())['countries'][0]
fixture_bytes=(qa_root/loaded['path']).read_bytes()
assert len(fixture_bytes)==loaded['compressed_bytes']
assert hashlib.sha256(fixture_bytes).hexdigest()==loaded['archive_sha256']
assert hashlib.sha256(gzip.decompress(fixture_bytes)).hexdigest()==loaded['sha256']
report['native_fixture']={'path':'native-fixture/data/countries.json','places':loaded['places'],
    'compressed_bytes':loaded['compressed_bytes'],'sha256':loaded['sha256'],'qa_only':True}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))


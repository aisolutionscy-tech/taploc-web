#!/usr/bin/env python3
"""Publish verified SQLite packs as small compressed public downloads."""
import argparse, datetime as dt, gzip, hashlib, json
from pathlib import Path
from make_mobile_pack import convert

NAMES={
 'cyprus':'Cyprus','malta':'Malta','andorra':'Andorra','monaco':'Monaco',
 'liechtenstein':'Liechtenstein','luxembourg':'Luxembourg',
 'albania':'Albania','kosovo':'Kosovo','moldova':'Moldova','montenegro':'Montenegro',
 'estonia':'Estonia','faroe-islands':'Faroe Islands','croatia':'Croatia',
 'bulgaria':'Bulgaria','georgia':'Georgia',
 'slovenia':'Slovenia','czech-republic':'Czech Republic','denmark':'Denmark',
 'greece':'Greece','latvia':'Latvia','lithuania':'Lithuania',
 'hungary':'Hungary','slovakia':'Slovakia','serbia':'Serbia',
 'belgium':'Belgium','romania':'Romania','norway':'Norway',
 'sweden':'Sweden','netherlands':'Netherlands','spain':'Spain',
 'ukraine':'Ukraine','turkey':'Turkey','poland':'Poland',
 'morocco':'Morocco','tunisia':'Tunisia','uruguay':'Uruguay',
 'nepal':'Nepal','thailand':'Thailand','costa-rica':'Costa Rica','fiji':'Fiji',
 'sri-lanka':'Sri Lanka','rwanda':'Rwanda','panama':'Panama','ecuador':'Ecuador',
 'ghana':'Ghana','armenia':'Armenia','paraguay':'Paraguay','guatemala':'Guatemala',
 'kenya':'Kenya','bangladesh':'Bangladesh','bolivia':'Bolivia','el-salvador':'El Salvador',
 'chile':'Chile','uganda':'Uganda','cambodia':'Cambodia','new-zealand':'New Zealand',
 'iceland':'Iceland','namibia':'Namibia','laos':'Laos','honduras':'Honduras',
 'colombia':'Colombia','vietnam':'Vietnam','nigeria':'Nigeria','peru':'Peru',
 'argentina':'Argentina','philippines':'Philippines',
 'mexico':'Mexico','egypt':'Egypt','south-korea':'South Korea',
 'pakistan':'Pakistan','algeria':'Algeria',
 'portugal':'Portugal','ireland-and-northern-ireland':'Ireland and Northern Ireland',
 'switzerland':'Switzerland','austria':'Austria','finland':'Finland'
}
def stream_sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()

def publish(region,db_path,metadata_path,root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    metadata=json.loads(Path(metadata_path).read_text(encoding='utf-8'))
    if region not in NAMES or metadata.get('region')!=region or metadata.get('places',0)<=0:
        raise ValueError('Unrecognized region or invalid dataset')
    if stream_sha(db_path)!=metadata['sha256']:
        raise ValueError('Source database SHA-256 mismatch')
    import sqlite3
    with sqlite3.connect('file:'+str(Path(db_path).resolve())+'?mode=ro',uri=True) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise ValueError('SQLite integrity check failed')
        if db.execute('SELECT COUNT(*) FROM places').fetchone()[0]!=metadata['places']:
            raise ValueError('POI count mismatch')
        # Legacy OSM extracts have geo/RTree, modern Android portable
        # extracts do not. Validate whichever verified schema we received.
        has_geo=db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='geo' AND type='table'"
        ).fetchone() is not None
        if has_geo:
            geo=db.execute('SELECT COUNT(*) FROM geo').fetchone()[0]
            if geo<=0 or geo>metadata['places']:
                raise ValueError('Invalid OSM RTree count')
            if not (region=='cyprus' and metadata.get('additional_source')):
                if geo!=metadata['places']:
                    raise ValueError('Geo index mismatch')
        else:
            indexes={item[1] for item in db.execute('PRAGMA index_list(places)')}
            if 'idx_category_coords' not in indexes:
                raise ValueError('Missing portable SQLite index')
        if region=='cyprus' and metadata.get('additional_source'):
            official=db.execute(
                "SELECT COUNT(*) FROM places WHERE source='cyprus-official' "
                "AND category='pharmacy' AND TRIM(COALESCE(name,'')) != ''"
            ).fetchone()[0]
            # Do not silently regress the already-published official
            # Cyprus pharmacy coverage to a handful of records.
            if official<600:
                raise ValueError('Incomplete Cyprus pharmacy registry; refusing to publish')
            invalid_quality=db.execute(
                "SELECT COUNT(*) FROM places WHERE source='cyprus-official' "
                "AND COALESCE(location_quality,'') NOT IN ('exact','approximate')"
            ).fetchone()[0]
            if invalid_quality:
                raise ValueError('Cyprus pharmacy coordinates lack quality labels')
    packs=root/'packs';packs.mkdir(exist_ok=True)
    # Convert OSM producer DB to a mobile-safe SQLite without geo/rtree.
    # No RTree module is needed when Android opens or checks this DB.
    portable_file=packs/(region+'.portable.sqlite')
    try:
        mobile=convert(db_path,portable_file,metadata['places'])
        packed=packs/(region+'.sqlite.gz')
        tmp=packed.with_suffix('.partial')
        try:
            with portable_file.open('rb') as inp,tmp.open('wb') as out:
                with gzip.GzipFile(filename='',mode='wb',fileobj=out,compresslevel=8,mtime=0) as zipped:
                    for chunk in iter(lambda:inp.read(1024*1024),b''):
                        zipped.write(chunk)
            tmp.replace(packed)
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        portable_file.unlink(missing_ok=True)
    catalog_file=root/'countries.json'
    if catalog_file.exists():
        catalog=json.loads(catalog_file.read_text(encoding='utf-8'))
    else:
        catalog={'schema_version':1,'countries':[]}
    item={'id':region,'name':NAMES[region],'path':'data/packs/'+region+'.sqlite.gz',
          'sha256':mobile['sha256'],'archive_sha256':stream_sha(packed),
          'schema':mobile['schema'],
          'places':metadata['places'],'compressed_bytes':packed.stat().st_size,
          'license':'ODbL 1.0 + CC BY 4.0' if metadata.get('additional_source') else 'ODbL 1.0',
          'source':metadata.get('source','OpenStreetMap via Geofabrik'),
          'additional_source':metadata.get('additional_source'),
          'verified_at':dt.datetime.now(dt.timezone.utc).isoformat()}
    items={c['id']:c for c in catalog['countries']}
    previous=items.get(region)
    if previous:
        previous_count=previous.get('places',0)
        # An updated extract may legitimately fluctuate, but a severe loss
        # of previously published coverage requires investigation.
        if isinstance(previous_count,int) and previous_count>0:
            if metadata['places'] * 100 < previous_count * 80:
                raise ValueError(
                    'Refusing major POI coverage regression for '+region+
                    ': '+str(previous_count)+' -> '+str(metadata['places']))
    items[region]=item
    catalog['countries']=sorted(items.values(),key=lambda x:x['name'])
    catalog['updated_at']=dt.datetime.now(dt.timezone.utc).isoformat()
    catalog_file.write_text(json.dumps(catalog,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'country':region,'places':item['places'],'compressed_bytes':item['compressed_bytes']}))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--region',required=True)
    p.add_argument('--database',required=True)
    p.add_argument('--metadata',required=True)
    p.add_argument('--out-dir',default='data')
    a=p.parse_args()
    publish(a.region,a.database,a.metadata,a.out_dir)

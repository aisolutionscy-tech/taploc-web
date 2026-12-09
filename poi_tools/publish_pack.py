#!/usr/bin/env python3
"""Publish verified SQLite packs as small compressed public downloads."""
import argparse, datetime as dt, gzip, hashlib, json
from pathlib import Path

NAMES={
 'cyprus':'Cyprus','malta':'Malta','andorra':'Andorra','monaco':'Monaco',
 'liechtenstein':'Liechtenstein','luxembourg':'Luxembourg',
 'albania':'Albania','kosovo':'Kosovo','moldova':'Moldova','montenegro':'Montenegro',
 'estonia':'Estonia','faroe-islands':'Faroe Islands','croatia':'Croatia',
 'bulgaria':'Bulgaria','georgia':'Georgia'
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
        if db.execute('SELECT COUNT(*) FROM geo').fetchone()[0]!=metadata['places']:
            raise ValueError('Geo index mismatch')
    packs=root/'packs';packs.mkdir(exist_ok=True)
    packed=packs/(region+'.sqlite.gz')
    tmp=packed.with_suffix('.partial')
    try:
        with Path(db_path).open('rb') as inp,tmp.open('wb') as out:
            with gzip.GzipFile(filename='',mode='wb',fileobj=out,compresslevel=8,mtime=0) as zipped:
                while True:
                    chunk=inp.read(1024*1024)
                    if not chunk:break
                    zipped.write(chunk)
        tmp.replace(packed)
    finally:
        tmp.unlink(missing_ok=True)
    catalog_file=root/'countries.json'
    if catalog_file.exists():
        catalog=json.loads(catalog_file.read_text(encoding='utf-8'))
    else:
        catalog={'schema_version':1,'countries':[]}
    item={'id':region,'name':NAMES[region],'path':'data/packs/'+region+'.sqlite.gz',
          'sha256':metadata['sha256'],'archive_sha256':stream_sha(packed),
          'places':metadata['places'],'compressed_bytes':packed.stat().st_size,
          'license':'ODbL 1.0','source':'OpenStreetMap contributors via Geofabrik',
          'verified_at':dt.datetime.now(dt.timezone.utc).isoformat()}
    items={c['id']:c for c in catalog['countries']}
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

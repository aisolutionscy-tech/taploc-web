#!/usr/bin/env python3
"""Read-only inventory of shipped Cyprus data. Candidate duplicate flags are not deletions."""
import collections, gzip, json, math, pathlib, re, sqlite3, tempfile, unicodedata
def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(value or '')).casefold() if c.isalnum())
def phone(value):
    s=re.sub(r'[^0-9]','',str(value or ''))
    if s.startswith('00357') and len(s)==13:s=s[5:]
    elif s.startswith('357') and len(s)==11:s=s[3:]
    return s if len(s)==8 else ''
def named(row):
    return next((str(row[k]).strip() for k in ('name','brand','operator','network') if k in row.keys() and row[k] and str(row[k]).strip()),'')
def valid(row):
    return all(isinstance(row[k],(float,int)) and math.isfinite(row[k]) for k in ('lat','lon')) and -90<=row['lat']<=90 and -180<=row['lon']<=180
def group(cat):
    return 'food' if cat in ('supermarket','grocery','convenience') else cat
def audit(db):
    summary=collections.defaultdict(collections.Counter)
    identities=collections.defaultdict(list)
    for row in db.execute('SELECT * FROM places'):
        cat=row['category'];c=summary[cat];c['total']+=1
        name=named(row); good=valid(row)
        c['named' if name else 'unnamed']+=1
        c['valid_coordinates' if good else 'invalid_coordinates']+=1
        if good and not (34<=row['lat']<=36 and 31<=row['lon']<=35):c['outside_cyprus_bbox']+=1
        if row['phone']:c['with_phone']+=1
        if row['address']:c['with_address']+=1
        if name and good:c['named_and_located']+=1
        number=phone(row['phone'])
        if name and number:identities[(group(cat),norm(name),number)].append(row)
    for key,rows in identities.items():
        if len(rows)>1:
            for row in rows:summary[row['category']]['shared_name_phone_candidates']+=1
    reg={}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pharmacy_registry'").fetchone():
        reg=dict(db.execute("SELECT COALESCE(location_quality,'unspecified'),COUNT(*) FROM pharmacy_registry GROUP BY location_quality"))
    return {'places_total':sum(c['total'] for c in summary.values()),'categories':{k:dict(v) for k,v in sorted(summary.items())},'pharmacy_registry_location_quality':reg,'identity_candidate_groups':sum(len(v)>1 for v in identities.values()),'note':'Shared normalized name and phone may describe distinct branches. No rows deleted.'}
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)/'cyprus.sqlite'
    with gzip.open('data/packs/cyprus.sqlite.gz','rb') as f:p.write_bytes(f.read())
    with sqlite3.connect(p) as db:
        db.row_factory=sqlite3.Row
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        result=audit(db)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        pathlib.Path('cyprus-quality-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

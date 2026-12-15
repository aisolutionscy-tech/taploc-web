#!/usr/bin/env python3
"""Measure existing Cyprus public-service coverage without modifying the pack."""
import gzip, sqlite3, tempfile, pathlib, json
CATEGORIES=('police','fire_station','post_office','townhall','courthouse','hospital','clinic')
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)/'cyprus.sqlite'
    with gzip.open('data/packs/cyprus.sqlite.gz','rb') as f:p.write_bytes(f.read())
    with sqlite3.connect(p) as db:
        cols={r[1] for r in db.execute('PRAGMA table_info(places)')}
        namecols=[f"NULLIF(TRIM({c}),'')" for c in ('name','brand','operator','network') if c in cols]
        named='COALESCE('+','.join(namecols+["''"])+") <> ''"
        report={}
        for cat in CATEGORIES:
            n,identified,valid=db.execute(f"""SELECT COUNT(*),SUM(CASE WHEN {named} THEN 1 ELSE 0 END),SUM(CASE WHEN lat BETWEEN 34 AND 36 AND lon BETWEEN 31 AND 35 THEN 1 ELSE 0 END) FROM places WHERE category=?""",(cat,)).fetchone()
            report[cat]={'total':n,'identified':identified or 0,'unnamed':n-(identified or 0),'valid_coordinate_range':valid or 0}
        print(json.dumps(report,indent=2))
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

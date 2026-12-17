#!/usr/bin/env python3
"""Measure and guard Cyprus public-service coverage without modifying a pack."""
import argparse, gzip, sqlite3, tempfile, pathlib, json

parser=argparse.ArgumentParser()
parser.add_argument('--sqlite', help='audit an uncompressed staged SQLite pack')
parser.add_argument('--allow-missing', action='store_true', help='inventory only; do not enforce complete coverage')
parser.add_argument('--report', default='public-services-report.json')
args=parser.parse_args()

CATEGORIES=('police','fire_station','post_office','townhall','courthouse','hospital','clinic')
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(args.sqlite) if args.sqlite else pathlib.Path(d)/'cyprus.sqlite'
    if not args.sqlite:
        with gzip.open('data/packs/cyprus.sqlite.gz','rb') as f:p.write_bytes(f.read())
    with sqlite3.connect(p) as db:
        cols={r[1] for r in db.execute('PRAGMA table_info(places)')}
        namecols=[f"NULLIF(TRIM({c}),'')" for c in ('name','brand','operator','network') if c in cols]
        named='COALESCE('+','.join(namecols+["''"])+") <> ''"
        valid='lat BETWEEN 34 AND 36 AND lon BETWEEN 31 AND 35'
        report={}
        for cat in CATEGORIES:
            n,identified,in_range,displayable=db.execute(
                f"""SELECT COUNT(*),
                SUM(CASE WHEN {named} THEN 1 ELSE 0 END),
                SUM(CASE WHEN {valid} THEN 1 ELSE 0 END),
                SUM(CASE WHEN ({named}) AND {valid} THEN 1 ELSE 0 END)
                FROM places WHERE category=?""",
                (cat,),
            ).fetchone()
            report[cat]={
                'total':n,
                'identified':identified or 0,
                'unnamed':n-(identified or 0),
                'valid_coordinate_range':in_range or 0,
                'displayable':displayable or 0,
            }
        integrity=db.execute('PRAGMA integrity_check').fetchone()[0]

payload={
    'source':str(p) if args.sqlite else 'data/packs/cyprus.sqlite.gz',
    'complete_coverage_required':not args.allow_missing,
    'categories':report,
}
pathlib.Path(args.report).write_text(
    json.dumps(payload,indent=2,sort_keys=True)+'\n',
    encoding='utf-8',
)
print(json.dumps(payload,indent=2,sort_keys=True))
assert integrity=='ok'
missing=[cat for cat,row in report.items() if row['displayable']==0]
assert args.allow_missing or not missing, (
    f"Essential public-service categories without a named, in-range offline result: {missing}"
)

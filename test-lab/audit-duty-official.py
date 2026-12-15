#!/usr/bin/env python3
"""Read official Nicosia roster CSV and compare registrations to installed pack.
Audit only; never modify a healthcare roster from a comparison.
"""
import csv, datetime as dt, gzip, io, json, pathlib, sqlite3, tempfile, urllib.request, unicodedata, sys
URL="https://www.data.gov.cy/sites/default/files/%CE%9B%CE%B5%CF%85%CE%BA%CF%89%CF%83%CE%AF%CE%B1%202026-2027%20final.csv"
DATE=dt.date(2026,12,15)
def read_official():
    req=urllib.request.Request(URL,headers={"User-Agent":"TapLoc roster quality audit/1.0"})
    with urllib.request.urlopen(req,timeout=25) as response:
        raw=response.read(5_000_001)
    if len(raw)>5_000_000:raise ValueError("CSV too large")
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):text=raw.decode('utf-16')
    else:
        try:text=raw.decode('utf-8-sig')
        except UnicodeDecodeError:text=raw.decode('cp1253')
    dialect=csv.Sniffer().sniff(text[:4096],delimiters=',;\t')
    reader=csv.reader(io.StringIO(text),dialect)
    def parse_date(s):
        for fmt in ('%d/%m/%y','%d/%m/%Y','%Y-%m-%d'):
            try:return dt.datetime.strptime(s.strip(),fmt).date()
            except ValueError:pass
    rows={}
    for row in reader:
        if len(row)<5 or parse_date(row[0])!=DATE:continue
        reg=row[2].strip()
        if not reg.isdigit():raise ValueError("Unexpected registration")
        name=(row[3]+' '+row[4]).strip()
        if reg in rows:raise ValueError("Duplicate official registration")
        rows[reg]=name
    if not rows:raise ValueError("No matching date in official CSV")
    return rows
def main():
    official=read_official()
    with tempfile.TemporaryDirectory() as d:
        db=pathlib.Path(d)/'duty.sqlite'
        with gzip.open('data/duty/cyprus-duty.sqlite.gz','rb') as f:db.write_bytes(f.read())
        with sqlite3.connect(db) as con:
            actual=dict(con.execute("SELECT registration,name FROM duties WHERE duty_date=? AND district='nic'",(DATE.isoformat(),)))
    result={"date":DATE.isoformat(),"official_count":len(official),"pack_count":len(actual),"matched_registration_count":len(official.keys()&actual.keys()),"missing":{k:official[k] for k in official.keys()-actual.keys()},"extra":{k:actual[k] for k in actual.keys()-official.keys()}}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(bool(result["missing"] or result["extra"]))
if __name__=='__main__':sys.exit(main())

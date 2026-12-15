#!/usr/bin/env python3
"""Compare every date and district in the shipped duty pack to government CSVs.
Audit only; no modification of healthcare data. Registration is the identity.
"""
import csv, datetime as dt, gzip, io, json, pathlib, sqlite3, tempfile, urllib.request, urllib.parse, sys
BASE="https://www.data.gov.cy/sites/default/files/"
FILES={"nic":"Λευκωσία 2026-2027 final.csv","lar":"Λάρνακα 2026-2027 final.csv","lim":"Λεμεσός 2026-2027  Final.csv","paf":"Πάφος 2026-2027 final.csv","fam":"Αμμόχωστος 2026-2027 Final.csv"}
def parse_date(s):
    for fmt in ('%d/%m/%y','%d/%m/%Y','%Y-%m-%d'):
        try:return dt.datetime.strptime(s.strip(),fmt).date().isoformat()
        except ValueError:pass
def read_official(filename,first,last):
    url=BASE+urllib.parse.quote(filename)
    req=urllib.request.Request(url,headers={"User-Agent":"TapLoc roster quality audit/1.0"})
    with urllib.request.urlopen(req,timeout=25) as response:
        raw=response.read(5_000_001)
    if len(raw)>5_000_000:raise ValueError("CSV too large")
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):text=raw.decode('utf-16')
    else:
        try:text=raw.decode('utf-8-sig')
        except UnicodeDecodeError:text=raw.decode('cp1253')
    dialect=csv.Sniffer().sniff(text[:4096],delimiters=',;\t')
    rows={}
    for row in csv.reader(io.StringIO(text),dialect):
        if len(row)<5:continue
        date=parse_date(row[0])
        if date is None or not first<=date<=last:continue
        reg=row[2].strip()
        if not reg.isdigit():raise ValueError("Unexpected registration")
        key=(date,str(int(reg)))
        if key in rows:raise ValueError("Duplicate official registration: "+str(key))
        rows[key]=(row[3]+' '+row[4]).strip()
    if not rows:raise ValueError("No matching dates in official CSV")
    return rows
def main():
    with tempfile.TemporaryDirectory() as d:
        db=pathlib.Path(d)/'duty.sqlite'
        with gzip.open('data/duty/cyprus-duty.sqlite.gz','rb') as f:db.write_bytes(f.read())
        with sqlite3.connect(db) as con:
            all_rows=con.execute("SELECT duty_date,district,registration,name FROM duties").fetchall()
    if not all_rows:raise ValueError("Empty duty pack")
    first=min(r[0] for r in all_rows);last=max(r[0] for r in all_rows)
    report={};failed=False
    for district,filename in FILES.items():
        try:
            official=read_official(filename,first,last)
            actual={(d,str(int(reg))):name for d,dist,reg,name in all_rows if dist==district}
            missing=sorted(official.keys()-actual.keys());extra=sorted(actual.keys()-official.keys())
            report[district]={"official_count":len(official),"pack_count":len(actual),"matched_registration_count":len(official.keys()&actual.keys()),"missing":[[d,r,official[d,r]] for d,r in missing],"extra":[[d,r,actual[d,r]] for d,r in extra]}
            failed|=bool(missing or extra)
        except Exception as e:
            report[district]={"error":str(e)};failed=True
    print(json.dumps({"first":first,"last":last,"districts":report},ensure_ascii=False,indent=2))
    return int(failed)
if __name__=='__main__':sys.exit(main())

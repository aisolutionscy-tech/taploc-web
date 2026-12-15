#!/usr/bin/env python3
"""Read official government service CSVs; report schema/coverage before import.
No approximate or invented coordinates are published.
"""
import csv, io, json, urllib.request, urllib.parse
BASE="https://www.data.gov.cy/sites/default/files/"
SOURCES={
 "fire_station":"fire stations.csv",
 "courthouse":"Κατάλογος με στοιχεία επικοινωνίας για τα Δικαστήρια στην Κύπρο_0.csv"
}
def download(filename):
    req=urllib.request.Request(BASE+urllib.parse.quote(filename),headers={"User-Agent":"TapLoc public service data audit/1.0"})
    with urllib.request.urlopen(req,timeout=25) as r:
        raw=r.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError("CSV exceeds limit")
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):return raw.decode('utf-16')
    try:return raw.decode('utf-8-sig')
    except UnicodeDecodeError:return raw.decode('cp1253')
report={}
for category,filename in SOURCES.items():
    text=download(filename)
    dialect=csv.Sniffer().sniff(text[:4096],delimiters=',;\t')
    rows=[row for row in csv.reader(io.StringIO(text),dialect) if any(s.strip() for s in row)]
    if len(rows)<2 or '<html' in text.lower():raise ValueError("No CSV records for "+category)
    report[category]={"columns":rows[0],"records":len(rows)-1,"first_record":rows[1]}
print(json.dumps(report,ensure_ascii=False,indent=2))

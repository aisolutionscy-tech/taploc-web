#!/usr/bin/env python3
"""Build a static, source-attributed directory from the official CC BY 4.0 CSVs.
Never infer coordinates from postal addresses. No user location is transmitted.
"""
import csv, io, json, urllib.request, urllib.parse, pathlib, hashlib, math
BASE="https://www.data.gov.cy/sites/default/files/"
SOURCES={
 "fire_station":("fire stations.csv","https://www.data.gov.cy/el/dataset/pyrosbestikoi-stathmoi","2024-01-16"),
 "courthouse":("Κατάλογος με στοιχεία επικοινωνίας για τα Δικαστήρια στην Κύπρο_0.csv","https://www.data.gov.cy/el/dataset/katalogos-me-stoiheia-epikoinonias-gia-ta-dikastiria-stin-kypro","2026-12-10")
}
def load(filename):
    req=urllib.request.Request(BASE+urllib.parse.quote(filename),headers={"User-Agent":"TapLoc public data importer/1.0"})
    with urllib.request.urlopen(req,timeout=25) as r:raw=r.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError("CSV too large")
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):text=raw.decode('utf-16')
    else:
        try:text=raw.decode('utf-8-sig')
        except UnicodeDecodeError:text=raw.decode('cp1253')
    dialect=csv.Sniffer().sniff(text[:4096],delimiters=',;\t')
    return list(csv.DictReader(io.StringIO(text),dialect=dialect)),hashlib.sha256(raw).hexdigest()
def build():
    result=[]; metadata={}
    for category,(filename,source,source_date) in SOURCES.items():
        rows,digest=load(filename); seen=set()
        if not rows or len(rows)>500:raise ValueError("Invalid source size: "+category)
        for row in rows:
            field=lambda k:(row.get(k) or "").strip()
            fire=category=="fire_station"
            name=field("CSC_Name" if fire else "Court")
            address=field("Address" if fire else "Postal Address")
            phone=field("Office_Tel" if fire else "Tel1")
            if not name or not address:raise ValueError("Missing identity/address: "+category)
            key=hashlib.sha256((category+"|"+name.casefold()+"|"+address.casefold()).encode()).hexdigest()[:20]
            if key in seen:raise ValueError("Duplicate source identity: "+name)
            seen.add(key)
            lat=lon=None
            if fire:
                lat=float(field("Latitude"));lon=float(field("Longitude"))
                if not (math.isfinite(lat) and math.isfinite(lon) and 34<=lat<=36 and 31<=lon<=35):raise ValueError("Invalid station coordinates: "+name)
            result.append(dict(id="gov/"+key,category=category,name=name,address=address,phone=phone or None,lat=lat,lon=lon,location_quality="mapped" if fire else "unlocated",source=source,source_date=source_date,license="CC BY 4.0"))
        metadata[category]={"count":len(seen),"sha256":digest,"source":source}
    return {"metadata":metadata,"places":result}
if __name__=="__main__":
    data=build()
    out=pathlib.Path("test-lab/government-services.json")
    out.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(data["metadata"],ensure_ascii=False,indent=2))

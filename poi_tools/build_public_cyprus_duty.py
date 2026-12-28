#!/usr/bin/env python3
"""Build a date-only pharmacy duty snapshot for offline Cyprus users.

This file is NOT live opening-hour availability. The roster is open data,
licensed CC BY 4.0, via onduty.cy and the Cyprus Pharmaceutical Services.
"""
import argparse,csv,datetime as dt,gzip,hashlib,io,json,sqlite3
from pathlib import Path
CREDIT="Pharmaceutical Services, Ministry of Health, Cyprus (CC BY 4.0), via onduty.cy"
REQUIRED={"date","district_code","reg","name_el","lat","lng"}
DISTRICTS={"nic","lim","lar","paf","fam"}
def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def build(csv_path,output_dir):
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    with Path(csv_path).open(encoding="utf-8-sig",newline="") as src:
        reader=csv.DictReader(src)
        if not REQUIRED.issubset(reader.fieldnames or []):
            raise ValueError("Missing Cyprus duty roster fields")
        records=list(reader)
    if len(records)<50 or len(records)>100000:
        raise ValueError("Unexpected duty roster size")
    db_path=output/"cyprus-duty.sqlite"
    db_path.unlink(missing_ok=True)
    try:
        with sqlite3.connect(db_path) as db:
            db.executescript("""
              CREATE TABLE duties(
                duty_date TEXT NOT NULL, district TEXT NOT NULL,
                registration TEXT NOT NULL, name TEXT NOT NULL,
                address TEXT, phone TEXT, lat REAL, lon REAL,
                location_quality TEXT NOT NULL,
                PRIMARY KEY(duty_date,district,registration));
              CREATE INDEX idx_duty_date_district ON duties(duty_date,district);
            """)
            for r in records:
                date=dt.date.fromisoformat(r["date"]).isoformat()
                district=r["district_code"].strip().lower()
                if district not in DISTRICTS:raise ValueError("Unexpected district")
                reg=r["reg"].strip()
                name=((r.get('name_en') or '').strip() or (r.get('name_el') or '').strip())
                if not reg or not name:raise ValueError("Missing registration/name")
                lat=float(r["lat"]) if r["lat"].strip() else None
                lon=float(r["lng"]) if r["lng"].strip() else None
                if lat is not None and not 34<=lat<=36:raise ValueError("Invalid Cyprus latitude")
                if lon is not None and not 31<=lon<=35:raise ValueError("Invalid Cyprus longitude")
                quality=(r.get("location") or "unknown").strip()
                if quality not in ("exact","approximate","unknown"):
                    quality="unknown"
                db.execute("INSERT OR REPLACE INTO duties VALUES(?,?,?,?,?,?,?,?,?)",(
                    date,district,reg,name,
                    (r.get('address_en') or '').strip() or r.get('address_el'),
                    r.get("phone"),lat,lon,quality))
            if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Duty SQLite integrity failed")
            total=db.execute("SELECT COUNT(*) FROM duties").fetchone()[0]
            dates=db.execute("SELECT MIN(duty_date),MAX(duty_date) FROM duties").fetchone()
        if total<50:raise ValueError("Insufficient roster entries")
        packed=output/"cyprus-duty.sqlite.gz"
        with db_path.open("rb") as source,packed.open("wb") as target:
            with gzip.GzipFile(filename="",mode="wb",fileobj=target,compresslevel=8,mtime=0) as writer:
                for chunk in iter(lambda:source.read(1024*1024),b""):writer.write(chunk)
        metadata={
            "schema_version":1,
            "path":"data/duty/cyprus-duty.sqlite.gz",
            "sha256":digest(db_path),
            "archive_sha256":digest(packed),
            "compressed_bytes":packed.stat().st_size,
            "entries":total,
            "min_date":dates[0],"max_date":dates[1],
            "updated_at":dt.datetime.now(dt.timezone.utc).isoformat(),
            "timezone":"Asia/Nicosia",
            "source":CREDIT,"license":"CC BY 4.0",
            "schedule_precision":"date_only",
            "warning":"Scheduled duty is not proof of current opening hours. Call first."
        }
        (output/"cyprus-duty.json").write_text(json.dumps(metadata,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        return metadata
    finally:
        db_path.unlink(missing_ok=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--csv",required=True)
    p.add_argument("--out-dir",default="data/duty")
    a=p.parse_args()
    print(json.dumps(build(a.csv,a.out_dir),indent=2))

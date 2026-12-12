#!/usr/bin/env python3
"""Merge the Cyprus Ministry of Health pharmacy register into a verified OSM pack.

Source: Pharmaceutical Services, Ministry of Health, Cyprus (CC BY 4.0),
via https://onduty.cy/data/pharmacies.csv

The pharmacy register contains licensed pharmacists' names, addresses, public
numbers and exact/approximate map positions. Approximate coordinates MUST NOT
be presented as a verified door location. Missing positions aren't invented.
"""
import argparse,csv,io,json,math,re,sqlite3,urllib.request
from collections import Counter
from pathlib import Path

SOURCE="https://onduty.cy/data/pharmacies.csv"
CREDIT="Pharmaceutical Services, Ministry of Health, Cyprus (CC BY 4.0), via onduty.cy"

def phone_digits(phone):
    digits=re.sub(r"\D","",phone or "")
    return digits[-8:] if len(digits)>=8 else ""

def meaningful_pharmacy_name(name):
    """A generic OSM tag is not a real pharmacist/business identity."""
    text=(name or "").strip().casefold()
    return text not in {
        "", "pharmacy", "φαρμακείο", "φαρμακειο", "unknown",
        "unnamed place", "name not mapped", "chemist"
    }

def haversine(a,b,c,d):
    dr=math.pi/180.
    u=(c-a)*dr
    v=(d-b)*dr
    h=math.sin(u/2)**2+math.cos(a*dr)*math.cos(c*dr)*math.sin(v/2)**2
    return 12742017.6*math.asin(math.sqrt(max(0,min(1,h))))

def download_registry():
    req=urllib.request.Request(SOURCE,headers={"User-Agent":"TapLoc-Pharmacy-Registry-Importer/1.0"})
    with urllib.request.urlopen(req,timeout=60) as response:
        payload=response.read(5_000_001)
    if len(payload)>5_000_000:raise ValueError("Registry exceeds size cap")
    data=list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))
    if len(data)<650:raise ValueError("Unexpectedly incomplete Cyprus pharmacy register")
    for field in ("reg","name_el","address_el","phone","lat","lng","location"):
        if any(field not in r for r in data):
            raise ValueError("Registry missing required field "+field)
    return data

def enrich(db_path,rows):
    con=sqlite3.connect(db_path)
    stats=Counter()
    try:
        cols={row[1] for row in con.execute("PRAGMA table_info(places)")}
        for col in ("brand","operator","network","address","source","location_quality"):
            if col not in cols:con.execute("ALTER TABLE places ADD COLUMN "+col+" TEXT")
        con.execute("CREATE INDEX IF NOT EXISTS idx_pharmacy_coords ON places(category,lat,lon)")
        con.execute("BEGIN")
        # Match only genuine OSM objects, never records imported from the
        # official register on an earlier run. Re-imports must be idempotent.
        existing=list(con.execute(
            "SELECT id,lat,lon,name,phone FROM places "
            "WHERE category='pharmacy' AND "
            "(id LIKE 'node/%' OR id LIKE 'way/%' OR id LIKE 'relation/%')"))
        already_official={
            item[0] for item in con.execute(
                "SELECT id FROM places WHERE id LIKE 'cypharm/%'"
            )
        }
        # No duplicate registration numbers; avoid inventing geography.
        seen=set()
        claimed_osm=set()
        for row in rows:
            reg=(row.get("reg") or "").strip()
            name=(row.get("name_el") or row.get("name_en") or "").strip()
            if not re.fullmatch(r"[0-9]{1,8}",reg) or reg in seen or not name:
                stats["skipped_bad_identity"]+=1
                continue
            seen.add(reg)
            try:
                lat=float(row["lat"]);lon=float(row["lng"])
            except (ValueError,TypeError):
                stats["missing_coordinates"]+=1
                continue
            if not (34.0<=lat<=36.0 and 31.0<=lon<=35.0):
                stats["invalid_coordinates"]+=1;continue
            quality=(row.get("location") or "").strip().lower()
            if quality not in ("exact","approximate"):
                stats["unknown_location_quality"]+=1;continue
            phone=(row.get("phone") or "").strip() or None
            address=(row.get("address_el") or row.get("address_en") or "").strip() or None
            label="Φαρμακείο "+name
            # An updated register may correct names, phones or positions.
            # Refresh the same official ID in place and preserve its source.
            if "cypharm/"+reg in already_official:
                con.execute("""
                    UPDATE places SET name=?,lat=?,lon=?,phone=?,address=?,
                      source='cyprus-official',location_quality=?
                    WHERE id=?
                """,(label,lat,lon,phone,address,quality,"cypharm/"+reg))
                stats["updated_official"]+=1
                continue
            # Only attach official identity to OSM record with identical public
            # business phone AND nearby coordinates, avoiding cross-store swaps.
            matches=[]
            key=phone_digits(phone)
            if key:
                for osm_id,x,y,osm_name,osm_phone in existing:
                    if osm_id not in claimed_osm and phone_digits(osm_phone)==key and haversine(lat,lon,x,y)<=(25 if quality=="exact" else 80):
                        matches.append((osm_id,osm_name))
            if len(matches)==1:
                osm_id,old_name=matches[0]
                claimed_osm.add(osm_id)
                con.execute("""
                    UPDATE places SET name=?, phone=COALESCE(phone,?),
                      address=COALESCE(address,?),source=?,location_quality=?
                    WHERE id=?
                """,(old_name if meaningful_pharmacy_name(old_name) else label,
                     phone,address,"osm+cyprus-official",quality,osm_id))
                stats["matched_existing"]+=1
            else:
                # A Ministry-registered pharmacy missing from OSM is valuable,
                # but an approximate map point must remain explicitly labelled.
                con.execute("""
                    INSERT OR REPLACE INTO places
                      (id,category,name,lat,lon,opening_hours,phone,website,
                       brand,operator,network,address,source,location_quality)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,("cypharm/"+reg,"pharmacy",label,lat,lon,None,phone,None,
                     None,None,None,address,"cyprus-official",quality))
                stats["added_exact" if quality=="exact" else "added_approximate"]+=1
        # Legacy producer packs contain a spatial RTree. Rebuild it after
        # registry inserts or coordinate corrections; otherwise added POIs
        # exist in places but cannot be found by spatial-index consumers.
        has_geo=con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='geo'"
        ).fetchone()
        if has_geo:
            con.execute("DELETE FROM geo")
            con.execute("""
                INSERT INTO geo(place_rowid,min_lat,max_lat,min_lon,max_lon)
                SELECT rowid,lat,lat,lon,lon FROM places
            """)
            stats["spatial_index_rows"]=con.execute(
                "SELECT COUNT(*) FROM geo"
            ).fetchone()[0]
        con.commit()
        check=con.execute("PRAGMA integrity_check").fetchone()[0]
        if check!="ok":raise ValueError("SQLite integrity check failed after merge")
        stats["pharmacies_total"]=con.execute(
            "SELECT COUNT(*) FROM places WHERE category='pharmacy'").fetchone()[0]
    finally:
        con.close()
    return dict(stats)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    p.add_argument("--registry",help="Optional local CSV for tests")
    a=p.parse_args()
    if a.registry:
        with open(a.registry,encoding="utf-8-sig",newline="") as stream:
            rows=list(csv.DictReader(stream))
    else:rows=download_registry()
    print(json.dumps(enrich(Path(a.db),rows),indent=2,ensure_ascii=False))

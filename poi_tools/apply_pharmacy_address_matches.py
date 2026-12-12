#!/usr/bin/env python3
"""Apply independently corroborated street-number address coordinates to licensed pharmacies.

An OSM address NODE is an approximate address/building point, not a pharmacy
entrance; distance labels must retain an approximation indicator. Preserve all
original records and never silently overwrite an 'exact' source position.
"""
import argparse,json,sqlite3
from pathlib import Path
from geocode_pharmacy_addresses import split_address,coordinates_valid

def apply(db_path,report_path):
    payload=json.loads(Path(report_path).read_text())
    matches=payload.get("matches",{})
    db=sqlite3.connect(db_path)
    stats={"candidates":len(matches),"updated":0,"skipped_existing_exact":0,
           "skipped_unverifiable":0,"appended":0}
    try:
        start=db.execute("SELECT COUNT(*) FROM places").fetchone()[0]
        with db:
            cols={r[1] for r in db.execute("PRAGMA table_info(places)")}
            assert {"source","location_quality","address"}.issubset(cols)
            for reg,info in matches.items():
                reg=str(reg)
                row=db.execute("""SELECT address,lat,lon,location_quality,name,phone,source
                    FROM pharmacy_registry WHERE registration=?""",(reg,)).fetchone()
                if not row:
                    stats["skipped_unverifiable"]+=1;continue
                addr,lat,lon,quality,name,phone,source=row
                p=split_address(addr)
                if (not p or tuple(p)!=(info.get("street"),info.get("number"),info.get("locality"))
                    or not str(info.get("osm_id","")).startswith(("node/","way/"))
                    or not coordinates_valid(float(info["lat"]),float(info["lon"]))):
                    stats["skipped_unverifiable"]+=1;continue
                if quality=="exact":
                    stats["skipped_existing_exact"]+=1;continue
                x,y=float(info["lat"]),float(info["lon"])
                db.execute("""UPDATE pharmacy_registry SET lat=?,lon=?,
                    location_quality='address_point',source='cyprus-official+osm-address'
                    WHERE registration=?""",(x,y,reg))
                updated=db.execute("""UPDATE places SET lat=?,lon=?,address=?,
                    location_quality='address_point',source='cyprus-official+osm-address'
                    WHERE id=? AND category='pharmacy' AND
                      location_quality IN ('approximate','unlocated')""",
                    (x,y,addr,"cypharm/"+reg))
                if updated.rowcount==0 and not db.execute(
                    "SELECT 1 FROM places WHERE id=?",("cypharm/"+reg,)).fetchone():
                    db.execute("""INSERT INTO places
                        (id,category,name,lat,lon,phone,address,source,location_quality)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                        ("cypharm/"+reg,"pharmacy",name,x,y,phone,addr,
                         "cyprus-official+osm-address","address_point"))
                    stats["appended"]+=1
                stats["updated"]+=1
            if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("integrity_check failed")
            total=db.execute("SELECT COUNT(*) FROM places").fetchone()[0]
            if total!=start+stats["appended"]:
                raise ValueError("A source POI was deleted or altered count")
        stats["original_pois"]=start;stats["final_pois"]=total
    finally:
        db.close()
    return stats

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True);p.add_argument("--report",required=True)
    a=p.parse_args()
    print("GEOCODE_APPLY",json.dumps(apply(a.db,a.report),ensure_ascii=False))

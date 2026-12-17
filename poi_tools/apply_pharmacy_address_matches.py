#!/usr/bin/env python3
"""Apply independently corroborated street-number address coordinates to licensed pharmacies.

An OSM address NODE is an approximate address/building point, not a pharmacy
entrance; distance labels must retain an approximation indicator. Preserve all
original records and never silently overwrite an 'exact' source position.
"""
import argparse,json,sqlite3
from pathlib import Path
from geocode_pharmacy_addresses import split_address,coordinates_valid

def apply(db_path,report_path,*,reviewed_qa=False):
    payload=json.loads(Path(report_path).read_text())
    matches=payload.get("matches",{})
    if payload.get("qa_only") and not reviewed_qa:
        raise ValueError("QA manifest requires explicit reviewed QA mode")
    reviewed={}
    if reviewed_qa:
        reviewed=payload.get("reviewed_registry",{})
        if (payload.get("qa_only") is not True or not payload.get("audit_run")
                or not payload.get("audit_artifact_id") or not reviewed
                or set(reviewed)!=set(matches)
                or set(matches)&set(payload.get("deferred",{}))):
            raise ValueError("Invalid reviewed QA manifest")
        for reg,info in matches.items():
            evidence=reviewed[reg]
            if (info.get("quality")!="address_point" or info.get("source")!="osm-address"
                    or not str(info.get("osm_id","")).startswith("node/")
                    or not evidence.get("review_sources") or not evidence.get("review_note")
                    or info.get("prior_quality")!=evidence.get("quality")):
                raise ValueError(f"Unverified address node: {reg}")
    db=sqlite3.connect(db_path)
    stats={"candidates":len(matches),"updated":0,"skipped_existing_exact":0,
           "skipped_existing_located":0,"skipped_unverifiable":0,"appended":0}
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
                if reviewed_qa:
                    e=reviewed[reg]
                    if (name,addr,phone,lat,lon,quality)!=tuple(e[k] for k in
                            ("name","address","phone","lat","lon","quality")):
                        raise ValueError(f"Registry changed since address review: {reg}")
                    # Address review has been approved only for this exact
                    # existing record in the isolated QA pack.
                    expected_poi=("pharmacy",name,addr,phone,lat,lon,quality)
                    actual_poi=db.execute("""SELECT category,name,address,phone,lat,lon,location_quality
                        FROM places WHERE id=?""",("cypharm/"+reg,)).fetchone()
                    if actual_poi!=expected_poi:
                        raise ValueError(f"POI changed since address review: {reg}")
                p=split_address(addr)
                try:
                    x,y=info["lat"],info["lon"]
                    valid=coordinates_valid(x,y)
                except (KeyError,TypeError):
                    valid=False
                if (not p or tuple(p)!=(info.get("street"),info.get("number"),info.get("locality"))
                    or not str(info.get("osm_id","")).startswith(("node/","way/"))
                    or not valid):
                    stats["skipped_unverifiable"]+=1;continue
                if quality=="exact":
                    stats["skipped_existing_exact"]+=1;continue
                if quality not in ("approximate","unlocated"):
                    stats["skipped_existing_located"]+=1;continue
                # Check the corresponding POI before touching either table. A
                # mapped/exact POI or conflicting identity is not safe to replace.
                poi_id="cypharm/"+reg
                poi=db.execute("""SELECT category,name,address,location_quality FROM places WHERE id=?""",
                    (poi_id,)).fetchone()
                if poi is not None and (poi[0]!="pharmacy" or poi[1]!=name
                    or split_address(poi[2])!=p or poi[3] not in ("approximate","unlocated")):
                    stats["skipped_unverifiable"]+=1;continue
                changed=db.execute("""UPDATE pharmacy_registry SET lat=?,lon=?,
                    location_quality='address_point',source='cyprus-official+osm-address'
                    WHERE registration=? AND location_quality IN ('approximate','unlocated')""",(x,y,reg))
                assert changed.rowcount==1
                if poi is None:
                    db.execute("""INSERT INTO places
                        (id,category,name,lat,lon,phone,address,source,location_quality)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                        (poi_id,"pharmacy",name,x,y,phone,addr,
                         "cyprus-official+osm-address","address_point"))
                    stats["appended"]+=1
                else:
                    updated=db.execute("""UPDATE places SET lat=?,lon=?,address=?,
                        location_quality='address_point',source='cyprus-official+osm-address'
                        WHERE id=? AND category='pharmacy' AND
                          location_quality IN ('approximate','unlocated')""",
                        (x,y,addr,poi_id))
                    assert updated.rowcount==1
                stats["updated"]+=1
            if reviewed_qa and (stats["updated"]!=len(matches) or stats["appended"]):
                raise ValueError("Reviewed QA application incomplete; no changes committed")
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



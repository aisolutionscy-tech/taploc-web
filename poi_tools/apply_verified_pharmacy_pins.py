#!/usr/bin/env python3
"""Conservative, manually sourced corrections for two user-reported pharmacies.

These points are published directions destinations, NOT surveyed entrances.
Matching registration, public phone and complete address is mandatory.
The original official source remains attributable in the registry.
"""
import json,sqlite3
from pathlib import Path

PINS={
    "758":{
        "name":"Φαρμακείο Άντρη Καλαϊτζή",
        "street":"Ηνωμένων Πολιτειών 9",
        "phone":"24638387","lat":34.922719,"lon":33.608082,
        "evidence":"https://cyprus-pharmacies.com/el/pharmacy/758-kalaitzi-antri",
    },
    "1274":{
        "name":"Φαρμακείο Ηλιάνα Πύριλλου",
        "street":"Πενταδακτύλου 57",
        "phone":"24530004","lat":34.927514,"lon":33.592002,
        "evidence":"https://cyprus-pharmacies.com/el/pharmacy/1274-pyrillou-iliana",
    },
}

def normalize(x):
    import unicodedata,re
    s=unicodedata.normalize("NFD",(x or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch)!="Mn" and ch.isalnum())

def update(db_path):
    stats={"candidates":len(PINS),"updated":0,"already_exact":0,"rejected":0}
    with sqlite3.connect(db_path) as db:
        initial=db.execute("SELECT COUNT(*) FROM places").fetchone()[0]
        with db:
            for reg,info in PINS.items():
                row=db.execute("""SELECT name,address,phone,location_quality FROM pharmacy_registry
                    WHERE registration=?""",(reg,)).fetchone()
                if not row:
                    stats["rejected"]+=1;continue
                name,address,phone,quality=row
                digits="".join(c for c in (phone or "") if c.isdigit())
                if (normalize(name)!=normalize(info["name"]) or
                    normalize(info["street"]) not in normalize(address) or
                    digits[-8:]!=info["phone"]):
                    stats["rejected"]+=1;continue
                if quality=="exact":
                    stats["already_exact"]+=1;continue
                if db.execute("""SELECT 1 FROM places WHERE id=? AND category='pharmacy'""",
                    ("cypharm/"+reg,)).fetchone() is None:
                    stats["rejected"]+=1;continue
                lat,lon=info["lat"],info["lon"]
                assert 34<=lat<=36 and 31<=lon<=35
                provenance="cyprus-official+public-map-reference"
                db.execute("""UPDATE pharmacy_registry SET lat=?,lon=?,
                    location_quality='address_point',source=? WHERE registration=?""",
                    (lat,lon,provenance,reg))
                db.execute("""UPDATE places SET lat=?,lon=?,address=?,
                    location_quality='address_point',source=?
                    WHERE id=? AND category='pharmacy'""",
                    (lat,lon,address,provenance,"cypharm/"+reg))
                stats["updated"]+=1
            if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Database corruption")
            if db.execute("SELECT COUNT(*) FROM places").fetchone()[0]!=initial:
                raise ValueError("A POI was added or removed")
    return stats

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",required=True)
    args=parser.parse_args()
    print("PIN_CORRECTIONS",json.dumps(update(args.db),ensure_ascii=False))

#!/usr/bin/env python3
"""Conservative, manually verified Cyprus MAS store coverage.

Branch identities/addresses: MAS supermarket branch listing and public listings,
confirmed 2026-12-11. Map point coordinates are third-party geocoded positions:
mark approximate, never as surveyed store entrances.
- MAS Tremetousiotis Mystra: Mystra 67A / Karyatidon 34, Larnaca
  https://index.cy/places/mas-tremetousiotis/
- MAS Tremetousiotis Vergina: Verginas 10, Larnaca
  https://index.cy/places/mas-tremetousiotis-vergina/
Do not guess other locations and do not replace unrelated OSM features.
"""
import argparse
import json
import re
import sqlite3

BRANCHES = (
    ("mystra", "MAS Τρεμετουσιώτης — Μυστρά",
     34.9203546, 33.6052032, "Μυστρά 67A & Καρυάτιδων 34, Λάρνακα"),
    ("vergina", "MAS Τρεμετουσιώτης — Βεργίνα",
     34.9221796, 33.5916653, "Βεργίνας 10, Λάρνακα"),
)


def meters(a, b, c, d):
    from math import radians, sin, cos, asin, sqrt
    x = radians(c - a)
    y = radians(d - b)
    h = sin(x / 2)**2 + cos(radians(a)) * cos(radians(c)) * sin(y / 2)**2
    return 12742017.6 * asin(min(1.0, sqrt(h)))


def is_mas_identity(*parts):
    joined = " ".join(str(x or "") for x in parts).casefold()
    return (re.search(r"(?<![a-z])mas(?![a-z])", joined) is not None
            or "τρεμετουσιώτ" in joined
            or "tremetousiotis" in joined)


def enrich(conn):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(places)")}
    required = {"id", "category", "name", "lat", "lon", "brand", "operator",
                "source", "location_quality", "address"}
    if not required <= columns:
        raise ValueError("Missing Cyprus portable enrichment fields")
    stats = {"matched_existing_mas": 0, "added_verified_mas": 0,
             "updated_curated_mas": 0, "removed_disputed_grocery": 0}
    with conn:
        # Specifically identified disputed POI: OSM way 535377967.
        # User confirmed this first Groceries listing does not represent a
        # useful real nearby store; never suppress other convenience stores.
        found = conn.execute(
            "SELECT 1 FROM places WHERE id='way/535377967' "
            "AND category='convenience'"
        ).fetchone()
        if found:
            conn.execute("DELETE FROM places WHERE id='way/535377967' "
                         "AND category='convenience'")
            stats["removed_disputed_grocery"] = 1
        for branch, title, lat, lon, address in BRANCHES:
            identifier = "cyshop/mas-tremetousiotis-" + branch
            if conn.execute("SELECT 1 FROM places WHERE id=?", (identifier,)).fetchone():
                conn.execute("""
                    UPDATE places SET name=?,lat=?,lon=?,address=?,brand='MAS',
                      operator='MAS Tremetousiotis',source='verified-mas-branch',
                      location_quality='approximate' WHERE id=?
                """, (title, lat, lon, address, identifier))
                stats["updated_curated_mas"] += 1
                continue
            candidates = conn.execute("""
                SELECT id,lat,lon,name,brand,operator FROM places
                WHERE category IN ('supermarket','grocery','convenience')
                  AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?
            """, (lat - .0015, lat + .0015, lon - .0015, lon + .0015))
            mapped = [
                p for p in candidates
                if is_mas_identity(p[3], p[4], p[5])
                and meters(lat, lon, p[1], p[2]) <= 75
            ]
            if mapped:
                # The existing mapped supermarket may have more precise OSM
                # geometry, hours or contacts. Preserve those fields.
                stats["matched_existing_mas"] += 1
                continue
            conn.execute("""
                INSERT INTO places(id,category,name,lat,lon,address,brand,
                    operator,source,location_quality)
                VALUES(?,'supermarket',?,?,?,?, 'MAS','MAS Tremetousiotis',
                    'verified-mas-branch','approximate')
            """, (identifier, title, lat, lon, address))
            stats["added_verified_mas"] += 1
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    args = parser.parse_args()
    with sqlite3.connect(args.db) as db:
        stats = enrich(db)
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed after MAS enrichment")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()

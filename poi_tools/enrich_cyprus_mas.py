#!/usr/bin/env python3
"""Cyprus MAS source-quality cleanup: do not insert unverified map coordinates.

Branch identities/addresses: MAS supermarket branch listing and public listings,
confirmed 2026-12-11. Map point coordinates are third-party geocoded positions:
These estimates must not be used as navigable GPS pins.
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
    """Retire unverified third-party geocoded pins, preserving mapped OSM stores.

    A business listing verifies an address, NOT a precise GPS coordinate.
    A user reported the Vergina estimate routing to the wrong position.
    Never recreate a MAS POI from approximate third-party geocoding alone.
    """
    columns = {row[1] for row in conn.execute("PRAGMA table_info(places)")}
    required = {"id", "category", "name", "lat", "lon", "source"}
    if not required <= columns:
        raise ValueError("Missing Cyprus enrichment columns")
    stats = {"removed_unverified_mas_pins": 0, "mapped_mas_records": 0}
    with conn:
        old = conn.execute(
            "SELECT COUNT(*) FROM places WHERE "
            "id LIKE 'cyshop/mas-tremetousiotis-%' "
            "AND source='verified-mas-branch'"
        ).fetchone()[0]
        conn.execute(
            "DELETE FROM places WHERE id LIKE 'cyshop/mas-tremetousiotis-%' "
            "AND source='verified-mas-branch'"
        )
        stats["removed_unverified_mas_pins"] = old
        stats["mapped_mas_records"] = sum(
            is_mas_identity(name, brand, operator)
            for name, brand, operator in conn.execute(
                "SELECT name,brand,operator FROM places "
                "WHERE category IN ('supermarket','grocery','convenience')"
            )
        )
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

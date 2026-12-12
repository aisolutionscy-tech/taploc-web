#!/usr/bin/env python3
"""Convert a verified Geofabrik OSM pack into a portable Android SQLite database.

The output has NO virtual tables or external SQLite extensions. It preserves all
POI fields while adding ordinary B-tree indexes used by the Android query.
"""
import argparse, hashlib, json, sqlite3
from pathlib import Path

FIELDS="id, category, name, lat, lon, opening_hours, phone, website, brand, operator, network, address, source, location_quality"

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def convert(source, destination, expected_count=None):
    source, destination=Path(source),Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    partial=destination.with_suffix(".partial")
    partial.unlink(missing_ok=True)
    try:
        # Attach the producer-verified DB, but never execute raw OSM tags.
        output=sqlite3.connect(partial)
        try:
            output.executescript("""
                CREATE TABLE places (
                  id TEXT NOT NULL PRIMARY KEY, category TEXT NOT NULL,
                  name TEXT, lat REAL NOT NULL, lon REAL NOT NULL,
                  opening_hours TEXT, phone TEXT, website TEXT,
                  brand TEXT, operator TEXT, network TEXT, address TEXT,
                  source TEXT, location_quality TEXT
                );
            """)
            output.execute("ATTACH DATABASE ? AS source",(str(source.resolve()),))
            output.execute("BEGIN")
            source_cols={row[1] for row in output.execute("PRAGMA source.table_info(places)")}
            fields=FIELDS.split(", ")
            # Backward compatibility: previously built, fully verified SQLite
            # packs have no enrichment fields. Do not invent missing metadata.
            projection=", ".join(col if col in source_cols else "NULL AS "+col for col in fields)
            output.execute("INSERT INTO main.places ("+FIELDS+") SELECT "+projection+" FROM source.places")
            output.execute("CREATE INDEX idx_category_coords ON places(category,lat,lon)")
            output.execute("CREATE INDEX idx_coords ON places(lat,lon)")
            # Preserve the non-spatial official pharmacy register separately.
            # An address with no known GPS point is still a valid licensed
            # pharmacy, but it must never be given artificial coordinates.
            has_registry=output.execute("""
                SELECT 1 FROM source.sqlite_master
                WHERE type='table' AND name='pharmacy_registry'
            """).fetchone() is not None
            if has_registry:
                output.execute("""CREATE TABLE main.pharmacy_registry (
                    registration TEXT PRIMARY KEY, name TEXT NOT NULL,
                    address TEXT, phone TEXT, lat REAL, lon REAL,
                    location_quality TEXT NOT NULL, source TEXT NOT NULL)""")
                output.execute("""INSERT INTO main.pharmacy_registry
                    (registration,name,address,phone,lat,lon,location_quality,source)
                    SELECT registration,name,address,phone,lat,lon,location_quality,source
                    FROM source.pharmacy_registry""")
                src_registry=output.execute(
                    "SELECT COUNT(*) FROM source.pharmacy_registry").fetchone()[0]
                dst_registry=output.execute(
                    "SELECT COUNT(*) FROM main.pharmacy_registry").fetchone()[0]
                if src_registry!=dst_registry:
                    raise ValueError("Licensed pharmacy directory coverage changed")
                invalid_registry=output.execute("""
                    SELECT COUNT(*) FROM main.pharmacy_registry WHERE
                    TRIM(name)='' OR (location_quality='unlocated'
                        AND (lat IS NOT NULL OR lon IS NOT NULL))
                """).fetchone()[0]
                if invalid_registry:
                    raise ValueError("Invalid pharmacy location or name in directory")
                output.execute("CREATE INDEX idx_registry_quality ON pharmacy_registry(location_quality)")
            output.commit()
            n=output.execute("SELECT COUNT(*) FROM places").fetchone()[0]
            if n<=0 or (expected_count is not None and n!=expected_count):
                raise ValueError("POI count does not match verified source")
            invalid=output.execute(
                "SELECT COUNT(*) FROM places WHERE lat NOT BETWEEN -90 AND 90"
                " OR lon NOT BETWEEN -180 AND 180"
            ).fetchone()[0]
            if invalid:raise ValueError("Invalid coordinates")
            if output.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Invalid portable SQLite")
            virtual=output.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND UPPER(sql) LIKE '%VIRTUAL%'"
            ).fetchone()[0]
            if virtual:raise ValueError("Portable pack unexpectedly contains virtual tables")
            output.execute("DETACH DATABASE source")
        finally:
            output.close()
        partial.replace(destination)
        return {"places":n,"sha256":digest(destination),
            "schema":"mobile-portable-v3" if has_registry else "mobile-portable-v2"}
    except BaseException:
        partial.unlink(missing_ok=True)
        raise

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True)
    p.add_argument("--out",required=True)
    p.add_argument("--count",type=int)
    args=p.parse_args()
    print(json.dumps(convert(args.source,args.out,args.count),indent=2))

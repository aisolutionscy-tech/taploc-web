#!/usr/bin/env python3
"""Verify every publicly downloadable offline country pack as an anonymous client."""
import gzip,hashlib,json,sqlite3,tempfile,urllib.request
from quality_report import analyze
from enrich_cyprus_mas import BRANCHES, is_mas_identity, meters
from pathlib import Path

BASE="https://aisolutionscy-tech.github.io/taploc-web/"
MAX_ARCHIVE=150_000_000
MAX_SQLITE=300_000_000

def digest_file(path):
    d=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):d.update(chunk)
    return d.hexdigest()

def download(url,path,limit):
    req=urllib.request.Request(url,headers={"User-Agent":"TapLoc-Pack-QA/1.0"})
    total=0
    with urllib.request.urlopen(req,timeout=120) as response,Path(path).open("wb") as target:
        assert response.geturl().startswith(BASE),"Unexpected redirect"
        while True:
            chunk=response.read(1024*1024)
            if not chunk:break
            total+=len(chunk)
            if total>limit:raise ValueError("Exceeded size cap")
            target.write(chunk)
    return total

def require_matching_catalog(expected, public):
    """Fail if GitHub Pages has not deployed the current committed packs."""
    if expected.get("schema_version") != public.get("schema_version"):
        raise ValueError("Public catalog schema differs from repository")
    local = {item["id"]: item for item in expected["countries"]}
    live = {item["id"]: item for item in public["countries"]}
    if len(local) != len(expected["countries"]) or len(live) != len(public["countries"]):
        raise ValueError("Duplicate countries in catalog")
    if set(local) != set(live):
        missing = sorted(set(local) - set(live))
        extra = sorted(set(live) - set(local))
        raise ValueError(f"Public Pages catalog stale: missing {missing}, unexpected {extra}")
    for region in local:
        for field in ("sha256", "places", "compressed_bytes"):
            if local[region].get(field) != live[region].get(field):
                raise ValueError(f"Published {region} {field} differs from repository")


def verify_cyprus_mas(db):
    """Preserve both user-confirmed MAS branches, never the disputed food POI."""
    if db.execute("SELECT 1 FROM places WHERE id='way/535377967' "
                  "AND category='convenience'").fetchone():
        raise ValueError("Cyprus: disputed Groceries way 535377967 still published")
    stores=list(db.execute(
        "SELECT id,lat,lon,name,brand,operator FROM places "
        "WHERE category IN ('supermarket','grocery','convenience')"
    ))
    matched_ids=set()
    for branch, title, lat, lon, address in BRANCHES:
        matches=[
            row for row in stores
            if is_mas_identity(row[3],row[4],row[5])
            and meters(lat,lon,row[1],row[2])<=75
            and row[0] not in matched_ids
        ]
        if not matches:
            raise ValueError("Cyprus: missing user-confirmed MAS branch "+branch)
        matched_ids.add(matches[0][0])
    return len(matched_ids)


def verify_all():
    with tempfile.TemporaryDirectory() as working:
        folder=Path(working)
        catalog_path=folder/"catalog.json"
        download(BASE+"data/countries.json",catalog_path,1_000_000)
        catalog=json.loads(catalog_path.read_text(encoding="utf-8"))
        assert catalog["schema_version"]==1
        local_path=Path(__file__).resolve().parents[1]/"data"/"countries.json"
        if local_path.is_file():
            require_matching_catalog(json.loads(local_path.read_text(encoding="utf-8")), catalog)
            print("PUBLIC CATALOG SYNC PASS:",len(catalog["countries"]),"countries",flush=True)
        countries=catalog["countries"]
        if not countries:raise ValueError("Country catalog is empty")
        ids=set()
        records=0
        quality={}
        for country in countries:
            identifier=country["id"]
            if not identifier.replace("-","").isalnum() or identifier in ids:
                raise ValueError("Invalid/duplicate country identifier")
            ids.add(identifier)
            expected_path="data/packs/"+identifier+".sqlite.gz"
            if country["path"]!=expected_path:raise ValueError("Unexpected country path")
            if not 0<country["compressed_bytes"]<=MAX_ARCHIVE:
                raise ValueError("Invalid compressed size")
            archive=folder/"pack.sqlite.gz"
            size=download(BASE+expected_path,archive,MAX_ARCHIVE)
            if size!=country["compressed_bytes"]:
                raise ValueError(identifier+": size mismatch")
            if digest_file(archive)!=country["archive_sha256"]:
                raise ValueError(identifier+": compressed SHA mismatch")
            database=folder/"pack.sqlite"
            total=0
            with gzip.open(archive,"rb") as src,database.open("wb") as output:
                for chunk in iter(lambda:src.read(1024*1024),b""):
                    total+=len(chunk)
                    if total>MAX_SQLITE:raise ValueError("Unpacked database too large")
                    output.write(chunk)
            if digest_file(database)!=country["sha256"]:
                raise ValueError(identifier+": SQLite SHA mismatch")
            with sqlite3.connect(database) as db:
                if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise ValueError(identifier+": SQLite integrity failed")
                pois=db.execute("SELECT COUNT(*) FROM places").fetchone()[0]
                quality[identifier]=analyze(db)
                if pois<=0 or pois!=country["places"]:
                    raise ValueError(identifier+": POI count mismatch")
                if identifier=="cyprus" and country.get("additional_source"):
                    official=db.execute(
                        "SELECT COUNT(*) FROM places WHERE source='cyprus-official' "
                        "AND TRIM(COALESCE(name,'')) != ''"
                    ).fetchone()[0]
                    if official<600:
                        raise ValueError("Cyprus pharmacy registry not present in public mobile pack")
                    unknown=db.execute(
                        "SELECT COUNT(*) FROM places WHERE source='cyprus-official' "
                        "AND location_quality NOT IN ('exact','approximate')"
                    ).fetchone()[0]
                    if unknown:
                        raise ValueError("Cyprus imported pharmacy without position quality")
                    print("Verified named official Cyprus pharmacy entries:",official)
                    print("Verified distinct Cyprus MAS branches:",
                          verify_cyprus_mas(db))
                if country.get("schema") in ("mobile-portable-v1", "mobile-portable-v2", "mobile-portable-v3"):
                    tables=[row[0] or "" for row in db.execute("SELECT sql FROM sqlite_master")]
                    if any("VIRTUAL TABLE" in sql.upper() for sql in tables):
                        raise ValueError(identifier+": portable DB contains virtual tables")
                    indexes={row[1] for row in db.execute("PRAGMA index_list(places)")}
                    if country.get("schema") in ("mobile-portable-v2", "mobile-portable-v3"):
                        cols={c[1] for c in db.execute("PRAGMA table_info(places)")}
                        if not {"brand","operator","network","address"}.issubset(cols):
                            raise ValueError(identifier+": missing enriched columns")
                    if identifier=="cyprus" and country.get("schema")=="mobile-portable-v3":
                        has_registry=db.execute("""SELECT 1 FROM sqlite_master
                            WHERE type='table' AND name='pharmacy_registry'""").fetchone()
                        if not has_registry:
                            raise ValueError("Cyprus: full licensed pharmacy registry table missing")
                        registered=db.execute("SELECT COUNT(*) FROM pharmacy_registry").fetchone()[0]
                        addressed=db.execute("""SELECT COUNT(*) FROM pharmacy_registry WHERE
                            address IS NOT NULL AND trim(address)!=''""").fetchone()[0]
                        missing_gps=db.execute("""SELECT COUNT(*) FROM pharmacy_registry WHERE
                            location_quality='unlocated' AND lat IS NULL AND lon IS NULL""").fetchone()[0]
                        if registered<650 or addressed<600:
                            raise ValueError("Cyprus: licensed pharmacy directory incomplete")
                        if db.execute("""SELECT COUNT(*) FROM pharmacy_registry WHERE
                            location_quality='unlocated' AND
                            (lat IS NOT NULL OR lon IS NOT NULL)""").fetchone()[0]:
                            raise ValueError("Cyprus: invented coordinates in directory")
                        print("Verified official Cyprus directory:",registered,
                            "with addresses:",addressed,"without GPS:",missing_gps)
                    if "idx_category_coords" not in indexes:
                        raise ValueError(identifier+": missing mobile search index")
                else:
                    indexed=db.execute("SELECT COUNT(*) FROM geo").fetchone()[0]
                    if pois!=indexed:raise ValueError(identifier+": POI/geo mismatch")
            records+=pois
            pharmacies=quality[identifier]["pharmacies"]
            print("PASS",identifier,pois,"places",
                  "| pharmacies",pharmacies["total"],
                  "| pharmacy identities mapped",pharmacies["identified"],
                  "| pharmacies without identity",pharmacies["unidentified"],
                  flush=True)
            archive.unlink()
            database.unlink()
        print("PASS ALL",len(countries),"countries;",records,"POI records")
        output=Path("reports/public-pack-quality.json")
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps({
            "countries": quality,
            "verified_country_count":len(countries),
            "observed_poi_records":records,
            "note":"Records may be outdated, duplicated or geographically incomplete."
        },indent=2,ensure_ascii=False),encoding="utf-8")
        print("Wrote quality audit:",output)
if __name__=="__main__":verify_all()

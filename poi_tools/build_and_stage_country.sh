#!/usr/bin/env bash
# Build exactly one complete verified source pack, isolated from other countries.
# The workflow may publish successful countries even when another source fails.
set -euo pipefail
if [ "$#" -ne 1 ]; then echo "Usage: build_and_stage_country.sh REGION" >&2; exit 2; fi
REGION="$1"
mkdir -p raw built data/packs
  case "$REGION" in
    cyprus|malta|andorra|monaco|liechtenstein|luxembourg|albania|kosovo|moldova|montenegro|estonia|faroe-islands|croatia|bulgaria|georgia|slovenia|czech-republic|denmark|greece|latvia|lithuania|hungary|slovakia|serbia|portugal|ireland-and-northern-ireland|switzerland|austria|finland) ;;
    *) echo "Unsupported region: $REGION" >&2; exit 1 ;;
  esac
  bash poi_tools/download_geofabrik.sh "$REGION" "raw/$REGION.osm.pbf"
  python poi_tools/build_pack.py --pbf "raw/$REGION.osm.pbf" \
    --out "built/$REGION.sqlite" --region "$REGION"
  if [ "$REGION" = "cyprus" ]; then
    python poi_tools/enrich_cyprus_pharmacies.py --db "built/$REGION.sqlite"
    # The source database changes during the official registry merge.
    # Update its producer-verifiable count and hash before conversion.
    python - "$REGION" <<'PY'
import hashlib,json,sqlite3,sys
from pathlib import Path
region=sys.argv[1]
db_path=Path('built')/(region+'.sqlite')
meta_path=Path('built')/(region+'.json')
meta=json.loads(meta_path.read_text(encoding='utf-8'))
con=sqlite3.connect(db_path)
meta['places']=con.execute('SELECT COUNT(*) FROM places').fetchone()[0]
meta['categories']={name:count for name,count in con.execute(
    'SELECT category,COUNT(*) FROM places GROUP BY category')}
# geo remains the OSM-producer index; the official registry entries
# intentionally do not require RTree and won't be read through it.
con.close()
meta['sha256']=hashlib.sha256(db_path.read_bytes()).hexdigest()
meta['additional_source']='Pharmaceutical Services, Ministry of Health, Cyprus (CC BY 4.0), via onduty.cy'
meta_path.write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
PY
  fi
  python poi_tools/publish_pack.py --region "$REGION" \
    --database "built/$REGION.sqlite" --metadata "built/$REGION.json" --out-dir data
  rm "raw/$REGION.osm.pbf" "built/$REGION.sqlite" "built/$REGION.json"


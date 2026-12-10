#!/usr/bin/env bash
# Download a full official Geofabrik PBF, using a Geofabrik-hosted mirror
# only when the primary endpoint is unreachable. Never use partial extracts
# as country packs or change the advertised source/license.
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo "Usage: download_geofabrik.sh <region-slug> <output.pbf>" >&2
  exit 2
fi
region="$1"
output="$2"
if ! [[ "$region" =~ ^[a-z][a-z0-9-]*$ ]]; then
  echo "Invalid region" >&2
  exit 2
fi
mkdir -p "$(dirname "$output")"
for host in download.geofabrik.de download-ext2.geofabrik.de; do
  rm -f "$output"
  url="https://$host/europe/$region-latest.osm.pbf"
  echo "Trying Geofabrik source $host for $region"
  if curl --ipv4 --fail --location --retry 2 --retry-all-errors \
      --retry-delay 4 --connect-timeout 20 --max-time 1800 \
      --max-filesize 1200000000 --output "$output" "$url"; then
    if [ "$(wc -c < "$output")" -gt 1000 ]; then
      echo "Downloaded full country source from $host"
      exit 0
    fi
    echo "Rejecting implausibly small extract from $host" >&2
  fi
done
rm -f "$output"
echo "All official Geofabrik endpoints failed for $region" >&2
exit 1

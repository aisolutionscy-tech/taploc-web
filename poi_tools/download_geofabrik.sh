#!/usr/bin/env bash
# Download a complete OSM country PBF: Geofabrik primary/official mirror,
# then a published BBBike country extract when Geofabrik is unreachable.
# Record the actual source for metadata provenance. Never use city extracts
# or silently publish a regional shard as a full country.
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
rm -f "$output.source"
# Norway's full country PBF is about 1.3 GB. Preserve a strict limit,
# but do not mistake a complete national extract for a failed download.
max_bytes=1200000000
continent=europe
case "$region" in
  norway) max_bytes=1900000000 ;;
  morocco|tunisia) continent=africa ;;
  uruguay) continent=south-america ;;
  nepal|thailand) continent=asia ;;
  costa-rica) continent=central-america ;;
  fiji) continent=australia-oceania ;;
  sri-lanka) continent=asia ;;
  rwanda) continent=africa ;;
  panama) continent=central-america ;;
  ecuador|paraguay) continent=south-america ;;
  guatemala) continent=central-america ;;
  armenia) continent=asia ;;
  ghana|kenya) continent=africa ;;
  bangladesh) continent=asia ;;
  bolivia) continent=south-america ;;
  el-salvador) continent=central-america ;;
  chile) continent=south-america ;;
  uganda) continent=africa ;;
  cambodia) continent=asia ;;
  new-zealand) continent=australia-oceania ;;
  iceland) continent=europe ;;
  namibia) continent=africa ;;
  laos) continent=asia ;;
  honduras) continent=central-america ;;
  colombia|peru|argentina) continent=south-america ;;
  philippines|south-korea) continent=asia ;;
  mexico) continent=north-america ;;
  egypt|algeria) continent=africa ;;
  pakistan) continent=asia ;;
  vietnam) continent=asia ;;
  nigeria) continent=africa ;;
esac

for host in download.geofabrik.de download-ext2.geofabrik.de; do
  rm -f "$output"
  url="https://$host/$continent/$region-latest.osm.pbf"
  echo "Trying Geofabrik source $host for $region"
  if curl --ipv4 --fail --location --retry 2 --retry-all-errors \
      --retry-delay 4 --connect-timeout 20 --max-time 1800 \
      --max-filesize "$max_bytes" --output "$output" "$url"; then
    if [ "$(wc -c < "$output")" -gt 1000 ]; then
      printf '%s\n' 'OpenStreetMap via Geofabrik' > "$output.source"
      echo "Downloaded full country source from $host"
      exit 0
    fi
    echo "Rejecting implausibly small extract from $host" >&2
  fi
done
# BBBike publishes independently updated full-country polygon extracts.
# The path template is valid for supported published BBBike regions;
# nonexistent regions fail closed (curl --fail).
rm -f "$output"
url="https://data.bbbike.org/osm/pbf/region/$continent/$region.osm.pbf"
echo "Trying published BBBike country extract for $region"
if curl --ipv4 --fail --location --retry 2 --retry-all-errors \
    --retry-delay 4 --connect-timeout 20 --max-time 1800 \
    --max-filesize "$max_bytes" --output "$output" "$url"; then
  if [ "$(wc -c < "$output")" -gt 1000 ]; then
    printf '%s\n' 'OpenStreetMap via BBBike' > "$output.source"
    echo "Downloaded BBBike full-country source for $region"
    exit 0
  fi
fi
rm -f "$output" "$output.source"
echo "All OSM country-extract providers failed for $region" >&2
exit 1

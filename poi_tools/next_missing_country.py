#!/usr/bin/env python3
"""Select the next missing European country for safe, resumable publication.

The published catalog is the source of truth. If a scheduled GitHub Action
was superseded or cancelled, its missing country remains eligible next time.
"""
import argparse
import json
from pathlib import Path

PRIORITY = (
    "estonia", "faroe-islands", "georgia", "greece", "latvia",
    "lithuania", "slovakia", "serbia", "hungary",
    "ireland-and-northern-ireland", "portugal", "switzerland",
    "austria", "finland"
)


def next_missing(catalog, priority=PRIORITY, rotation=0):
    if catalog.get("schema_version") != 1:
        raise ValueError("Unsupported catalog schema")
    countries = catalog.get("countries")
    if not isinstance(countries, list):
        raise ValueError("Missing countries")
    published = {entry["id"] for entry in countries}
    missing = [region for region in priority if region not in published]
    # Rotate through missing regions to prevent a repeatedly failing import
    # from blocking all remaining countries.
    return missing[rotation % len(missing)] if missing else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--github-env", type=Path)
    parser.add_argument("--rotation", type=int, default=0)
    args = parser.parse_args()
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    country = next_missing(catalog, rotation=args.rotation)
    if args.github_env:
        with args.github_env.open("a", encoding="utf-8") as file:
            file.write("COUNTRIES=" + (country or "") + "\n")
    print("Next missing country:", country or "none")


if __name__ == "__main__":
    main()

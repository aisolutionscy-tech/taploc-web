#!/usr/bin/env python3
"""Rank gaps in mapped pharmacy identity without fabricating business names.

Reads the verified public-pack quality report. Output is diagnostic, not a
claim that any listed pharmacy still operates.
"""
import argparse
import json
from pathlib import Path


def rank_pharmacy_gaps(report, min_unidentified=1):
    countries = report.get("countries", {})
    if not isinstance(countries, dict):
        raise ValueError("Invalid quality report")
    ranked = []
    for country, data in countries.items():
        p = data.get("pharmacies", {})
        total = p.get("total", 0)
        identified = p.get("identified", 0)
        missing = p.get("unidentified", 0)
        if not all(isinstance(n, int) and not isinstance(n, bool) and n >= 0
                   for n in (total, identified, missing)):
            raise ValueError("Invalid pharmacy quality count")
        if identified + missing != total:
            raise ValueError("Inconsistent pharmacy quality counts: " + country)
        if missing >= min_unidentified and total:
            ranked.append({
                "country": country,
                "pharmacy_records": total,
                "mapped_identity": identified,
                "missing_identity": missing,
                "missing_identity_percent": round(missing / total * 100, 1),
            })
    ranked.sort(key=lambda item: (-item["missing_identity"],
                                  -item["missing_identity_percent"],
                                  item["country"]))
    return ranked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path,
                        default=Path("reports/public-pack-quality.json"))
    parser.add_argument("--output", type=Path,
                        default=Path("reports/pharmacy-identity-priorities.json"))
    args = parser.parse_args()
    audit = json.loads(args.report.read_text(encoding="utf-8"))
    priorities = rank_pharmacy_gaps(audit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "priorities": priorities,
        "method": "Count mapped pharmacy records without usable name, brand, operator or network",
        "warning": "Missing identity is not proof of an absent or closed pharmacy.",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Pharmacy identity gaps:", len(priorities), "countries")
    for item in priorities[:15]:
        print(item["country"], item["missing_identity"], "unnamed of",
              item["pharmacy_records"], "pharmacy records")


if __name__ == "__main__":
    main()

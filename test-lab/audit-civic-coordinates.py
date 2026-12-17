#!/usr/bin/env python3
"""Civic coordinate candidates for manual review from a Cyprus OSM extract.

No database input/output and no automatic acceptance. Node coordinates and
approximate closed-way vertex means are evidence, not verified entrance pins.
Relations and incomplete ways are deliberately omitted.
"""
import argparse
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

CONTACT_SOURCE = "https://www.nicosia.org.cy/el-GR/informations/contact/"
# Explicit street aliases, never fuzzy matching or street/city centroids.
TARGETS = {
    "nicosia-townhall": ("11", {"1016"}, ["Επτανήσου", "Eptanisou", "Eptanissou"]),
    # The current municipal contacts say 1040; the 2024 announcement says 1048.
    # Both are candidates for manual review, never automatic acceptance.
    "nicosia-service-nicosia": ("7", {"1040", "1048"}, ["Αγίου Ανδρέου", "Agiou Andreou", "Agios Andreas"]),
    "nicosia-service-aglantzia": ("8", {"2108"}, ["Αικατερίνης Κορνάρο", "Aikaterinis Kornarou", "Aikaterinis Kornaro"]),
    "nicosia-service-engomi": ("42", {"2409"}, ["Κυριάκου Μάτση", "Kyriakou Matsi", "Kiriakou Matsi"]),
    "nicosia-service-agios-dometios": ("20", {"2369"}, ["Αγίου Γεωργίου", "Agiou Georgiou", "Ayiou Georgiou"]),
}
TAG_KEYS = ("name", "name:el", "name:en", "official_name", "addr:street",
            "addr:housenumber", "addr:city", "addr:suburb", "addr:postcode",
            "office", "amenity", "building", "website", "contact:website")


def street_key(value):
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(c for c in value if unicodedata.category(c) != "Mn")
    words = re.sub(r"[^a-zα-ω0-9]+", " ", value).split()
    return " ".join(w for w in words if w not in {
        "οδοσ", "οδο", "λεωφοροσ", "λεωφορου", "λεωφ", "street", "avenue", "ave", "road"
    })


def location_ok(lat, lon):
    return math.isfinite(lat) and math.isfinite(lon) and 34 <= lat <= 36 and 31 <= lon <= 35


def candidate_reasons(tags, lat, lon):
    if not location_ok(lat, lon):
        return []
    # Exclude roads, transit stops, parking and other conflicting amenities.
    if any(k in tags for k in ("highway", "railway", "public_transport", "place", "boundary", "landuse")):
        return []
    amenity = tags.get("amenity", "")
    if amenity and amenity not in {"townhall", "courthouse", "public_building"}:
        return []
    reasons = []
    # Public address audit must not report a private home on a same-named
    # street. A residential building requires explicit civic tagging.
    civic_tag = amenity in {"townhall", "courthouse", "public_building"} or tags.get("office") == "government"
    if tags.get("building") in {"house", "detached", "apartments", "residential", "semidetached_house", "terrace"} and not civic_tag:
        return []
    if 35.10 <= lat <= 35.22 and 33.25 <= lon <= 33.45:
        street = street_key(tags.get("addr:street", ""))
        number = tags.get("addr:housenumber", "").strip()
        postcode = tags.get("addr:postcode", "").strip()
        for identity, (expected_number, postcodes, aliases) in TARGETS.items():
            if postcode and postcode not in postcodes:
                continue
            if number == expected_number and street in {street_key(a) for a in aliases}:
                reasons.append("exact_official_address:" + identity)
    if amenity == "courthouse" or tags.get("building") == "courthouse":
        reasons.append("courthouse")
    if amenity == "townhall" or tags.get("building") == "townhall":
        reasons.append("townhall")
    names = street_key(" ".join(tags.get(k, "") for k in ("name", "name:el", "name:en", "official_name")))
    if tags.get("office") == "government" and any(term in names for term in (
            "municipal", "town hall", "townhall", "δημαρχει", "δημοτικ", "εξυπηρετηση δημοτων",
            "δικαστηρι", "court", "municipality", "community council", "κοινοτικο συμβουλιο")):
        reasons.append("named_civic_office")
    return reasons


def evidence_band(reasons, tags, geometry):
    """Rank review evidence without converting a candidate into a verified POI."""
    if any(reason.startswith("exact_official_address:") for reason in reasons):
        return "official_address_match"
    names = [str(tags.get(k, "")).strip() for k in
             ("name", "name:el", "name:en", "official_name")]
    if geometry == "osm_node" and any(names):
        return "named_osm_point"
    return "low_evidence_candidate"


def make_candidate(identity, tags, lat, lon, geometry):
    reasons = candidate_reasons(tags, lat, lon)
    if not reasons:
        return None
    return {"osm_id": identity, "source": "https://www.openstreetmap.org/" + identity,
            "lat": round(lat, 7), "lon": round(lon, 7), "geometry": geometry,
            "reasons": reasons, "evidence_band": evidence_band(reasons, tags, geometry),
            "tags": {k: tags[k] for k in TAG_KEYS if k in tags},
            "review_required": True, "coordinates_ready": False}


def way_position(points, closed):
    # A vertex mean is not necessarily inside a concave building. This is
    # a review-only approximate coordinate, not a way to verify a location.
    if not closed or len(points) < 4 or points[0] != points[-1]:
        return None
    points = points[:-1]
    if len(set(points)) < 3 or not all(location_ok(*p) for p in points):
        return None
    return (sum(p[0] for p in points) / len(points),
            sum(p[1] for p in points) / len(points))


def scan(pbf):
    import osmium
    candidates = []

    class Handler(osmium.SimpleHandler):
        def node(self, node):
            if len(node.tags) and node.location.valid():
                self.add("node/" + str(node.id), dict(node.tags), node.location.lat,
                         node.location.lon, "osm_node")

        def way(self, way):
            tags = dict(way.tags)
            if not any(k in tags for k in ("amenity", "office", "building", "addr:housenumber")):
                return
            # Ref identity is important: self-intersecting/open lines are never
            # coerced into a public office.
            if not way.is_closed() or not all(n.location.valid() for n in way.nodes):
                return
            pos = way_position([(n.lat, n.lon) for n in way.nodes], True)
            if pos is not None:
                self.add("way/" + str(way.id), tags, *pos, "approximate_closed_way_vertex_mean")

        def add(self, identity, tags, lat, lon, geometry):
            row = make_candidate(identity, tags, lat, lon, geometry)
            if row:
                candidates.append(row)

    Handler().apply_file(str(pbf), locations=True)
    return sorted(candidates, key=lambda row: row["osm_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.pbf.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    rows = scan(args.pbf)
    matches = {identity: [r["osm_id"] for r in rows if "exact_official_address:" + identity in r["reasons"]]
               for identity in TARGETS}
    bands = {band: sum(row["evidence_band"] == band for row in rows) for band in
             ("official_address_match", "named_osm_point", "low_evidence_candidate")}
    report = {"qa_only": True, "coordinates_applied": False, "production_published": False,
              "pbf_sha256": digest, "osm_attribution": "© OpenStreetMap contributors (ODbL 1.0)",
              "official_contact_source": CONTACT_SOURCE, "exact_address_candidate_ids": matches,
              "candidate_count": len(rows), "evidence_band_counts": bands, "candidates": rows}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("CIVIC_AUDIT", json.dumps({k: v for k, v in report.items() if k != "candidates"}, ensure_ascii=False))
    for row in rows:
        if any(reason.startswith("exact_official_address:") or reason == "courthouse" for reason in row["reasons"]):
            print("REVIEW_CANDIDATE", json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()

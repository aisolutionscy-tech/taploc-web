#!/usr/bin/env python3
"""Measure POI data completeness without claiming full geographical coverage."""
import sqlite3

IDENTITY_FIELDS = ("name", "brand", "operator", "network")
# Placeholder strings are not verified real business identities.
UNKNOWN_LABELS = ("unnamed place", "unknown", "n/a", "not known", "no name")


def analyze(db):
    """Return observable counts only; a mapped POI is not proof of an open business."""
    columns = {row[1] for row in db.execute("PRAGMA table_info(places)")}
    def available(name):
        return name in columns
    def present(field):
        if not available(field):
            return "0"
        quoted = ", ".join("'" + value + "'" for value in UNKNOWN_LABELS)
        return ("NULLIF(trim(" + field + "), '') IS NOT NULL "
                "AND lower(trim(" + field + ")) NOT IN (" + quoted + ")")
    identity = " OR ".join("(" + present(x) + ")" for x in IDENTITY_FIELDS)
    categories = {}
    for category, count in db.execute(
        "SELECT category, COUNT(*) FROM places GROUP BY category ORDER BY category"
    ):
        identified = db.execute(
            "SELECT COUNT(*) FROM places WHERE category=? AND (" + identity + ")",
            (category,)
        ).fetchone()[0]
        categories[category] = {
            "total": count,
            "identified": identified,
            "unidentified": count - identified,
        }
    pharmacies = categories.get("pharmacy", {"total": 0, "identified": 0, "unidentified": 0})
    return {
        "total": sum(item["total"] for item in categories.values()),
        "identified": sum(item["identified"] for item in categories.values()),
        "pharmacies": pharmacies,
        "categories": categories,
        "note": "Mapped POI counts are not completeness, accuracy or live-opening guarantees.",
    }

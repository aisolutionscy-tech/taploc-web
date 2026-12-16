#!/usr/bin/env python3
"""Compare the shipped roster to the historical, user-provided 2026-12-15 QA reference.
This reference is not independently verified official data; never inject it into production.
A reference outside the rolling pack's past boundary is not a failed comparison.
"""
import gzip
import json
import pathlib
import re
import sqlite3
import sys
import tempfile
import unicodedata

REFERENCE_DATE = "2026-12-15"
REFERENCE={
"nic":["Γεωργίου Ελένη","Γρηγορίου Παρανή Μαρία","Σαλίπ Άντρη","Κόκκινος Σταύρος","Χατζηγεωργίου Ερρίκος","Καγιά Κατερίνα"],
"lim":["Τσογκαράκη Ελένη","Παπαχρίστου Τζιωρτζίνα","Χρυσάνθου Μαρία","Κωνσταντίνου Μαρία","Μιχαηλίδου Αγγέλα"],
"lar":["Σωκράτους Κυπριανού Ελένη","Ανδρέου Νίκη","Ρωτή Χριστοφόρα"],
"paf":["Δημητρίου Γιώργος","Ερωτοκρίτου Άννα"],
"fam":["Κύζας Παναγιώτης","Μαρίνου Παρασκευή"]}

def key(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', s.casefold())
                if not unicodedata.combining(c))
    return ' '.join(sorted(re.findall(r'[^\W\d_]+', s)))


def compare(first, last, rows, reference_date=REFERENCE_DATE, reference=REFERENCE):
    """Return a machine-readable result and an exit status.

    Only expired historical references are not applicable. Empty packs, future
    references and holes within the advertised range remain explicit failures.
    """
    report = {
        "reference_date": reference_date,
        "pack_first": first,
        "pack_last": last,
        "reference_count": sum(map(len, reference.values())),
        "actual_count": len(rows),
    }
    if not first or not last or first > last:
        return dict(report, status="invalid_pack"), 1
    if reference_date < first:
        return dict(report, status="not_applicable_expired_reference"), 0
    if reference_date > last:
        return dict(report, status="reference_after_pack_window"), 1

    districts = {}
    for district in sorted(set(reference) | {r[0] for r in rows}):
        expected = reference.get(district, [])
        actual = [r for r in rows if r[0] == district]
        expected_keys = {key(n) for n in expected}
        actual_keys = {key(r[1]) for r in actual}
        districts[district] = {
            "expected": len(expected), "actual": len(actual),
            "matched": len(expected_keys & actual_keys),
            "missing": [n for n in expected if key(n) not in actual_keys],
            "extra": [r[1] for r in actual if key(r[1]) not in expected_keys],
            "unlocated": [r[1] for r in actual if r[2] is None or r[3] is None],
        }
    failed = any(v["missing"] or v["extra"] or v["expected"] != v["actual"]
                 for v in districts.values())
    return dict(report, status="mismatch" if failed else "matched", districts=districts), int(failed)


def main():
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / 'duty.sqlite'
        with gzip.open('data/duty/cyprus-duty.sqlite.gz', 'rb') as f:
            path.write_bytes(f.read())
        with sqlite3.connect(path) as db:
            first, last = db.execute("SELECT MIN(duty_date), MAX(duty_date) FROM duties").fetchone()
            rows = db.execute(
                "SELECT district,name,lat,lon FROM duties WHERE duty_date=?",
                (REFERENCE_DATE,)).fetchall()
    report, status = compare(first, last, rows)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["status"] == "not_applicable_expired_reference":
        print("::notice title=Historical user reference not evaluated::Reference date is outside the past boundary of the rolling pack. This is not a roster match.")
    return status


if __name__ == '__main__':
    sys.exit(main())

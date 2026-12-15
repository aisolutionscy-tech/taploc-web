#!/usr/bin/env python3
"""Compare the shipped roster against the user-provided 2026-12-15 QA reference.
This reference is not independently verified official data; never inject it into production.
"""
import gzip, sqlite3, tempfile, pathlib, unicodedata, re, json, sys
REFERENCE={
"nic":["Γεωργίου Ελένη","Γρηγορίου Παρανή Μαρία","Σαλίπ Άντρη","Κόκκινος Σταύρος","Χατζηγεωργίου Ερρίκος","Καγιά Κατερίνα"],
"lim":["Τσογκαράκη Ελένη","Παπαχρίστου Τζιωρτζίνα","Χρυσάνθου Μαρία","Κωνσταντίνου Μαρία","Μιχαηλίδου Αγγέλα"],
"lar":["Σωκράτους Κυπριανού Ελένη","Ανδρέου Νίκη","Ρωτή Χριστοφόρα"],
"paf":["Δημητρίου Γιώργος","Ερωτοκρίτου Άννα"],
"fam":["Κύζας Παναγιώτης","Μαρίνου Παρασκευή"]}
def key(s):
    s=''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
    return ' '.join(sorted(re.findall(r'[^\W\d_]+',s)))
def main():
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d)/'duty.sqlite'
        with gzip.open('data/duty/cyprus-duty.sqlite.gz','rb') as f:path.write_bytes(f.read())
        with sqlite3.connect(path) as db:
            rows=db.execute("SELECT district,name,lat,lon FROM duties WHERE duty_date=?",('2026-12-15',)).fetchall()
    result={}
    for district,expected in REFERENCE.items():
        actual=[r for r in rows if r[0]==district]
        expected_keys={key(n) for n in expected}
        actual_keys={key(r[1]) for r in actual}
        result[district]={'expected':len(expected),'actual':len(actual),'matched':len(expected_keys&actual_keys),'missing':[n for n in expected if key(n) not in actual_keys],'extra':[r[1] for r in actual if key(r[1]) not in expected_keys],'unlocated':[r[1] for r in actual if r[2] is None or r[3] is None]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print('Reference count:',sum(map(len,REFERENCE.values())),'Database count:',len(rows))
    return int(any(v['missing'] or v['extra'] for v in result.values()))
if __name__=='__main__':sys.exit(main())

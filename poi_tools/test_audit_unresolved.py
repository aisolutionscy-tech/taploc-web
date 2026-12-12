#!/usr/bin/env python3
import sqlite3
import unittest
from audit_unresolved import audit,valid_name

class DataQualityAuditTests(unittest.TestCase):
    def test_generic_titles_do_not_count_as_named(self):
        for x in ('Unknown', 'Pharmacy', 'unnamed place', 'ATM', None):
            self.assertFalse(valid_name(x))
        self.assertTrue(valid_name('Φαρμακείο Μαρία'))
        self.assertTrue(valid_name('MAS'))
    def test_all_records_counted_and_never_mutated(self):
        db=sqlite3.connect(':memory:')
        db.execute('''CREATE TABLE places (
            id TEXT,category TEXT,name TEXT,brand TEXT,operator TEXT,
            network TEXT,phone TEXT,address TEXT,lat REAL,lon REAL,source TEXT)''')
        db.executemany('INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?,?,?)',[
            ('node/1','pharmacy',None,None,None,None,'24678900',None,34.9,33.6,'OpenStreetMap'),
            ('cypharm/1','pharmacy','Pharmacy Maria',None,None,None,None,None,34.9,33.6,'cyprus-official'),
            ('node/2','convenience',None,None,None,None,None,'High Street',34.95,33.6,'OpenStreetMap')])
        before=list(db.execute('SELECT * FROM places'))
        result=audit(db)
        self.assertEqual(result['total_pois'],3)
        self.assertEqual(result['unresolved'],2)
        self.assertEqual(result['categories']['pharmacy']['unresolved_with_phone'],1)
        self.assertEqual(result['categories']['convenience']['unresolved_with_address'],1)
        self.assertEqual(result['pharmacies_unresolved_near_official_by_radius_m']['10'],1)
        self.assertEqual(list(db.execute('SELECT * FROM places')),before)
        db.close()

if __name__=='__main__':
    unittest.main()

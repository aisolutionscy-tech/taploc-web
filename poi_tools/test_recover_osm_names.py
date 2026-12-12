#!/usr/bin/env python3
import sqlite3
import unittest
from recover_osm_names import recover

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('''CREATE TABLE places (
            id TEXT PRIMARY KEY, category TEXT, name TEXT, brand TEXT,
            operator TEXT, network TEXT, phone TEXT, lat REAL, lon REAL,
            address TEXT)''')
    def tearDown(self):
        self.db.close()
    def add(self,id,category,name,phone,lat=34.9,lon=33.6,address=None):
        self.db.execute('INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?,?)',
            (id,category,name,None,None,None,phone,lat,lon,address))
    def title(self,id):
        return self.db.execute('SELECT name FROM places WHERE id=?',(id,)).fetchone()[0]

    def test_exact_phone_and_close_coordinate_recovers_without_deletion(self):
        self.add('way/1','pharmacy','Pharmacy Maria','24678900')
        self.add('node/2','pharmacy',None,'+35724678900',34.90002,33.6)
        self.assertEqual(recover(self.db)['recovered'],1)
        self.assertEqual(self.title('node/2'),'Pharmacy Maria')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM places').fetchone()[0],2)

    def test_same_phone_far_away_is_never_used(self):
        self.add('way/1','supermarket','MAS','24678900')
        self.add('node/2','supermarket',None,'24678900',34.901,33.6)
        self.assertEqual(recover(self.db)['recovered'],0)

    def test_ambiguous_names_rejected(self):
        self.add('way/1','pharmacy','Maria','24678900')
        self.add('way/2','pharmacy','Anna','24678900')
        self.add('node/3','pharmacy',None,'24678900')
        self.assertEqual(recover(self.db)['recovered'],0)

    def test_generic_label_never_transferred(self):
        self.add('way/1','pharmacy','Pharmacy','24678900')
        self.add('node/2','pharmacy',None,'24678900')
        self.assertEqual(recover(self.db)['recovered'],0)

    def test_different_address_or_category_rejected(self):
        self.add('way/1','pharmacy','Maria','24678900',address='Street 1')
        self.add('node/2','pharmacy',None,'24678900',address='Street 2')
        self.add('node/3','atm',None,'24678900',address='Street 1')
        self.assertEqual(recover(self.db)['recovered'],0)

    def test_idempotent(self):
        self.add('way/1','atm','Bank of Cyprus','24678900')
        self.add('node/2','atm',None,'24678900')
        self.assertEqual(recover(self.db)['recovered'],1)
        self.assertEqual(recover(self.db)['recovered'],0)

if __name__=='__main__':
    unittest.main()

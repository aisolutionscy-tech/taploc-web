import unittest
import sqlite3
from reconcile_registry_locations import reconcile, review_name_candidates, apply_reviewed_qa, summarize_review_progress

class RegistryReconciliationTest(unittest.TestCase):
    def setUp(self):
        self.r=dict(registration='7',name='Maria Georgiou',address='Main Street 10',phone='+357 24123456',lat=34.92,lon=33.62,location_quality='approximate')
        self.p=dict(id='node/1',name='Maria Georgiou Pharmacy',address='Main Street 10',phone='24123456',lat=34.921,lon=33.621,location_quality='mapped')
    def test_unique_identity(self):
        matches,_=reconcile([self.r],[self.p])
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]['map_source_id'],'node/1')
    def test_shared_registry_number_is_ambiguous(self):
        self.assertEqual(reconcile([self.r,{**self.r,'registration':'8'}],[self.p])[0],[])
    def test_multiple_map_candidates_are_not_guessed(self):
        self.assertEqual(reconcile([self.r],[self.p,{**self.p,'id':'way/2'}])[0],[])
    def test_manually_deferred_registration_is_not_auto_upgraded(self):
        matches,reasons=reconcile([self.r],[self.p],blocked_registrations={'7'})
        self.assertEqual(matches,[])
        self.assertEqual(reasons,{'manually_deferred':1})
    def test_conflicting_address(self):
        self.assertEqual(reconcile([self.r],[{**self.p,'address':'Main Street 15'}])[0],[])
    def test_distant_coordinate(self):
        self.assertEqual(reconcile([self.r],[{**self.p,'lat':35.2}])[0],[])
    def test_no_centroid_as_output(self):
        self.assertEqual(reconcile([self.r],[{**self.p,'location_quality':'approximate'}])[0],[])
    def test_unlocated_requires_matching_address(self):
        r={**self.r,'lat':None,'lon':None,'location_quality':'unlocated'}
        self.assertEqual(len(reconcile([r],[self.p])[0]),1)
        self.assertEqual(reconcile([r],[{**self.p,'address':None}])[0],[])
    def test_preserve_exact_existing(self):
        self.assertEqual(reconcile([{**self.r,'location_quality':'exact'}],[self.p])[0],[])

    def test_review_legacy_map_point_without_phone(self):
        p={**self.p,'phone':None,'location_quality':None}
        result=review_name_candidates([self.r],[p])
        self.assertEqual(result['candidate_count'],1)
        self.assertFalse(result['coordinates_applied'])
        self.assertEqual(result['candidates'][0]['status'],'requires_independent_review')
        self.assertEqual(result['candidates'][0]['candidate_lat'],p['lat'])
        self.assertEqual(self.r['location_quality'],'approximate')

    def test_review_rejects_nonunique_names_in_either_source(self):
        self.assertEqual(review_name_candidates([self.r,{**self.r,'registration':'8','location_quality':'exact'}],[self.p])['candidate_count'],0)
        self.assertEqual(review_name_candidates([self.r],[self.p,{**self.p,'id':'way/2'}])['candidate_count'],0)

    def test_review_rejects_conflicting_address_phone_and_area(self):
        for p in ({**self.p,'address':'Main Street 15'},
                  {**self.p,'phone':'24888888'},
                  {**self.p,'lat':35.2},
                  {**self.p,'location_quality':'approximate'}):
            self.assertEqual(review_name_candidates([self.r],[p])['candidate_count'],0)

    def test_review_unlocated_requires_matching_address(self):
        r={**self.r,'lat':None,'lon':None,'location_quality':'unlocated'}
        self.assertEqual(review_name_candidates([r],[self.p])['candidate_count'],1)
        self.assertEqual(review_name_candidates([r],[{**self.p,'address':None}])['candidate_count'],0)

    def test_reviewed_phone_guard_and_preservation(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        db.execute('CREATE TABLE pharmacy_registry(registration TEXT PRIMARY KEY,name TEXT,address TEXT,phone TEXT,lat REAL,lon REAL,location_quality TEXT,source TEXT)')
        db.execute('CREATE TABLE places(id TEXT PRIMARY KEY,category TEXT,name TEXT,address TEXT,phone TEXT,lat REAL,lon REAL,location_quality TEXT,source TEXT)')
        db.execute('INSERT INTO pharmacy_registry VALUES(?,?,?,?,?,?,?,?)',
            (self.r['registration'],self.r['name'],self.r['address'],self.r['phone'],self.r['lat'],self.r['lon'],'approximate','registry'))
        db.execute('INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?)',
            ('cypharm/7','pharmacy',self.r['name'],self.r['address'],self.r['phone'],self.r['lat'],self.r['lon'],'approximate','registry'))
        db.execute('INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?)',
            (self.p['id'],'pharmacy',self.p['name'],self.p['address'],None,self.p['lat'],self.p['lon'],None,'osm'))
        evidence={'qa_only':True,'entries':[dict(registration='7',map_source_id=self.p['id'],
            expected_name=self.r['name'],expected_address=self.r['address'],expected_phone='24123456',
            osm_lat=self.p['lat'],osm_lon=self.p['lon'],review_source='https://example.org/review',
            review_note='Fixture',require_osm_phone_match=True)]}
        with self.assertRaisesRegex(AssertionError,'telephone no longer matches'):
            apply_reviewed_qa(db,evidence)
        self.assertEqual(db.execute('SELECT location_quality FROM pharmacy_registry').fetchone()[0],'approximate')
        db.execute('UPDATE places SET phone=? WHERE id=?',(self.p['phone'],self.p['id']))
        self.assertEqual(apply_reviewed_qa(db,evidence)['applied'],1)
        self.assertEqual(tuple(db.execute('SELECT lat,lon,location_quality FROM pharmacy_registry').fetchone()),
            (self.p['lat'],self.p['lon'],'mapped'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM pharmacy_registry').fetchone()[0],1)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM places').fetchone()[0],2)

class ReviewProgressTest(unittest.TestCase):
    def setUp(self):
        self.manifest={'qa_only':True,'entries':[{'registration':'1'}],
            'deferred_reviews':{'entries':[{'registration':'2','map_source_id':'node/2',
                'reason':'Uncertain building','review_source':'https://example.org/review'}]}}
        self.queue={'candidate_count':2,'candidates':[
            {'registration':'2','map_source_id':'node/2'},
            {'registration':'3','map_source_id':'node/3'}]}

    def test_progress_separates_deferred_and_unreviewed(self):
        p=summarize_review_progress(self.manifest,self.queue)
        self.assertEqual((p['shortlist_size'],p['reviewed_applied'],p['reviewed_deferred'],p['unreviewed']), (3,1,1,1))
        self.assertEqual(p['unreviewed_registrations'],['3'])

    def test_overlap_fails(self):
        self.manifest['entries'].append({'registration':'2'})
        with self.assertRaisesRegex(AssertionError,'overlap'):
            summarize_review_progress(self.manifest,self.queue)

    def test_stale_deferred_map_fails(self):
        self.queue['candidates'][0]['map_source_id']='node/4'
        with self.assertRaisesRegex(AssertionError,'Stale deferred'):
            summarize_review_progress(self.manifest,self.queue)

    def test_duplicate_deferred_fails(self):
        self.manifest['deferred_reviews']['entries'] *= 2
        with self.assertRaisesRegex(AssertionError,'Duplicate deferred'):
            summarize_review_progress(self.manifest,self.queue)

    def test_applied_still_pending_fails(self):
        self.queue['candidates'][1]['registration']='1'
        with self.assertRaisesRegex(AssertionError,'still pending'):
            summarize_review_progress(self.manifest,self.queue)

if __name__=='__main__':unittest.main()

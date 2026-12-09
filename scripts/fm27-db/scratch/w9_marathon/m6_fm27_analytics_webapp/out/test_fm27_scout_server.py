import unittest
import fm27_scout_server as app

DB=app.DEFAULT_DB
class ApiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls): cls.db=app.connect(DB)
 @classmethod
 def tearDownClass(cls): cls.db.close()
 def test_schema_and_search(self):
  attrs=app.attr_columns(self.db); self.assertGreaterEqual(len(attrs),69)
  result=app.search_players(self.db,{'limit':['3'],'sort':['CA']})
  self.assertEqual(len(result['players']),3); self.assertGreater(result['total'],100000)
  self.assertIn('DC',result['players'][0])
 def test_detail(self):
  uid=self.db.execute('select uid from player_attributes limit 1').fetchone()[0]
  d=app.player_detail(self.db,uid)
  self.assertEqual(len(d['positions']),15); self.assertGreaterEqual(len(d['attributes']),54)
 def test_reject_invalid(self):
  with self.assertRaises(ValueError): app.search_players(self.db,{'position':['NOPE']})
 def test_similar_missing(self): self.assertIsNone(app.similar(self.db,-1))
 def test_wonderkids_contract(self):
  result=app.wonderkids(self.db,{'limit':['2']})
  self.assertLessEqual(len(result),2)
 def test_reference_dataset_counts(self):
  ov=app.reference_endpoint('/api/reference/overview',{})
  self.assertEqual(ov['training_courses'],59); self.assertEqual(ov['xg_models'],198)
  self.assertEqual(ov['il2cpp_enums'],2143); self.assertGreater(ov['dictionary_fields'],10000)
 def test_reference_search_and_paging(self):
  t=app.reference_endpoint('/api/reference/training',{'q':['Passing'],'limit':['10']})
  self.assertTrue(t['sessions']); self.assertIn('Passing',t['sessions'][0]['name'])
  e=app.reference_endpoint('/api/reference/enums',{'q':['EarringsSide'],'limit':['1']})
  self.assertEqual(e['enums'][0]['full_name'],'EarringsSide')
  x=app.reference_endpoint('/api/reference/xg',{'version':['27_0_3_26'],'limit':['20']})
  self.assertEqual(x['total'],11)
  f=app.reference_endpoint('/api/reference/fields',{'q':['AWsn'],'limit':['5']})
  self.assertTrue(f['fields'])
if __name__=='__main__': unittest.main()

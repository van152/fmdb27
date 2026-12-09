#!/usr/bin/env python3
"""HTTP end-to-end tests against the production handler on an ephemeral loopback port."""
import json, threading, time, unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
import fm27_scout_server as app

class ScoutHttpE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.port=cls.server.server_address[1]; cls.base=f'http://127.0.0.1:{cls.port}'
        cls.server.db_path=app.DEFAULT_DB; cls.server.daemon_threads=True
        cls.thread=threading.Thread(target=cls.server.serve_forever,name='fm27-scout-e2e',daemon=True)
        cls.thread.start()
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            try:
                if cls.get_json('/api/health').get('ok'): break
            except Exception: time.sleep(.05)
        else:
            cls.server.shutdown();cls.server.server_close();cls.thread.join(5)
            raise RuntimeError('E2E server failed to start')
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=10)
        if cls.thread.is_alive(): raise RuntimeError('E2E server did not shut down cleanly')
    @classmethod
    def get_bytes(cls,path):
        with urlopen(cls.base+path,timeout=150) as r: return r.status,r.headers.get('Content-Type',''),r.read()
    @classmethod
    def get_json(cls,path):
        _,_,body=cls.get_bytes(path); return json.loads(body.decode('utf-8'))
    def test_static_frontend_assets(self):
        for path,needle,ctype in [('/',b'TOUCHLINE',b'text/html'),('/app.js',b'initReference',b'text/javascript'),('/style.css',b'--bg',b'text/css'),('/reference.css',b'reference-panel',b'text/css')]:
            with self.subTest(path=path):
                status,content_type,body=self.get_bytes(path); self.assertEqual(status,200); self.assertIn(ctype,content_type.encode()); self.assertIn(needle,body)
    def test_health_and_search_filters(self):
        health=self.get_json('/api/health'); self.assertEqual(health,{'ok':True,'players':521500})
        query=urlencode({'q':'Erling Haaland','ca_min':'180','pa_min':'190','position':'ST','attr_ST':'16,20','limit':'10'})
        d=self.get_json('/api/players?'+query); self.assertGreaterEqual(d['total'],1)
        p=next(x for x in d['players'] if x['full_name']=='Erling Haaland')
        self.assertEqual((p['uid'],p['CA'],p['PA'],p['ST']),(29179241,187,195,20))
    def test_five_reference_player_records(self):
        expectations={
            'Erling Haaland':(29179241,187,195,2000,'ST',20),
            'Kylian Mbappé':(85139014,192,197,1998,'ST',20),
            'Lamine Yamal':(2000256231,180,195,2007,'AMC',14),
            'Rodri':(67217524,180,180,1996,'DM',20),
            'Thibaut Courtois':(18026122,181,181,1992,'GK',20),
        }
        for name,(uid,ca,pa,dob,pos,val) in expectations.items():
            with self.subTest(player=name):
                result=self.get_json('/api/players?'+urlencode({'q':name,'limit':'50'}))
                matches=[p for p in result['players'] if p['uid']==uid and p['full_name']==name]
                self.assertEqual(len(matches),1)
                p=matches[0]; self.assertEqual((p['CA'],p['PA'],p['DOB_year'],p[pos]),(ca,pa,dob,val))
                detail=self.get_json(f'/api/players/{uid}')
                self.assertEqual((detail['uid'],detail['full_name'],detail['CA'],detail['PA'],detail['DOB_year']),(uid,name,ca,pa,dob))
                self.assertEqual(len(detail['positions']),15); self.assertGreaterEqual(len(detail['attributes']),54)
                self.assertEqual(detail['positions'][pos],val)
    def test_similar_player_api(self):
        d=self.get_json('/api/players/29179241/similar?limit=8')
        self.assertEqual(d['uid'],29179241); self.assertEqual(len(d['similar']),8)
        self.assertNotIn(29179241,[p['uid'] for p in d['similar']])
        scores=[p['similarity'] for p in d['similar']]
        self.assertEqual(scores,sorted(scores,reverse=True)); self.assertTrue(all(0<=x<=1 for x in scores))
    def test_rest_api_routes(self):
        kids=self.get_json('/api/wonderkids?year=2026&age_max=21&limit=5'); self.assertLessEqual(len(kids),5)
        roster=self.get_json('/api/clubs/679'); self.assertEqual(roster['club_uid'],679); self.assertTrue(any(p['uid']==29179241 for p in roster['players']))
        nations=self.get_json('/api/aggregates/nations'); leagues=self.get_json('/api/aggregates/leagues')
        self.assertTrue(nations); self.assertTrue(leagues)
        overview=self.get_json('/api/reference/overview')
        self.assertEqual((overview['training_courses'],overview['xg_models'],overview['il2cpp_enums']),(59,198,2143))
        self.assertTrue(self.get_json('/api/reference/training?q=Passing')['sessions'])
        self.assertEqual(self.get_json('/api/reference/xg?version=27_0_3_26')['total'],11)
        self.assertEqual(self.get_json('/api/reference/enums?q=EarringsSide')['enums'][0]['full_name'],'EarringsSide')
        self.assertTrue(self.get_json('/api/reference/fields?q=AWsn')['fields'])
    def test_http_errors_are_json(self):
        with self.assertRaises(HTTPError) as e: urlopen(self.base+'/api/not-a-route',timeout=10)
        self.assertEqual(e.exception.code,404)
        with self.assertRaises(HTTPError) as e: urlopen(self.base+'/api/players/not-an-int',timeout=10)
        self.assertEqual(e.exception.code,400)

if __name__=='__main__': unittest.main(verbosity=2)

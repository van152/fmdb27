#!/usr/bin/env python3
"""Offline FM27 analytics API; standard library only."""
import argparse, json, math, os, sqlite3
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import date

DEFAULT_DB = os.environ.get('FM27_WAREHOUSE', r'<fm27-db>/scratch/w8_deep_overnight/o1_full_sqlite_warehouse/out/fm27_warehouse.sqlite')
POSITIONS = ('GK','SW','DL','DC','DR','DM','ML','MC','MR','AML','AMC','AMR','ST','WBL','WBR')

def connect(path):
    db=sqlite3.connect('file:'+os.path.abspath(path)+'?mode=ro', uri=True, timeout=15)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA busy_timeout=15000')
    return db

def columns(db, table): return [r['name'] for r in db.execute('pragma table_info('+table+')')]

def attr_columns(db): return [c for c in columns(db,'player_attributes') if c not in ('uid','ordinal','person_type','full_name')]
def obj(row): return dict(row) if row else None

def search_players(db, q):
    attrs=attr_columns(db); allowed=set(attrs)
    where=['1=1']; params=[]
    text=(q.get('q') or q.get('name') or [''])[0].strip()
    if text: where.append('p.full_name LIKE ? ESCAPE \'\\\' COLLATE NOCASE'); params.append('%'+text.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%')
    for key,col in [('ca_min','b.CA'),('ca_max','b.CA'),('pa_min','b.PA'),('pa_max','b.PA')]:
        v=q.get(key,[None])[0]
        if v is not None: where.append(col+(' >= ?' if key.endswith('min') else ' <= ?')); params.append(int(v))
    year=int(q.get('year',[str(date.today().year)])[0])
    for key,op in [('age_min','>='),('age_max','<=')]:
        if q.get(key,[None])[0] is not None: where.append('( ? - b.DOB_year) '+op+' ?'); params.extend([year,int(q[key][0])])
    for key,col in [('club_uid','b.club_ref_uid'),('nation_uid','b.nation_ref_uid')]:
        if q.get(key,[None])[0] is not None: where.append(col+'=?'); params.append(int(q[key][0]))
    pos=q.get('position',[None])[0]
    if pos:
        positions=[x.strip().upper() for x in pos.split(',')]
        if any(x not in POSITIONS for x in positions): raise ValueError('Unknown position; valid: '+','.join(POSITIONS))
        where.append('('+ ' OR '.join('p."'+x+'">0' for x in positions)+')')
    for key, raw in q.items():
        if key.startswith('attr_'):
            col=key[5:]
            if col not in allowed: raise ValueError('Unknown attribute: '+col)
            if len(raw)==1 and ',' in raw[0]: raw=raw[0].split(',',1)
            if len(raw)!=2: raise ValueError('attr_X requires two values: min,max')
            if raw[0]: where.append('p."'+col+'">=?'); params.append(int(raw[0]))
            if raw[1]: where.append('p."'+col+'"<=?'); params.append(int(raw[1]))
    sort=q.get('sort',['CA'])[0]; direction=q.get('order',['desc'])[0].lower()
    if sort not in allowed and sort not in ('CA','PA','DOB_year','full_name'): raise ValueError('Invalid sort column')
    if direction not in ('asc','desc'): raise ValueError('order must be asc or desc')
    limit=min(max(int(q.get('limit',['50'])[0]),1),200); offset=max(int(q.get('offset',['0'])[0]),0)
    base=' FROM player_attributes p JOIN basic_people b ON b.uid=p.uid WHERE '+' AND '.join(where)
    total=db.execute('SELECT count(*)'+base,params).fetchone()[0]
    sort_expr=('b.'+sort if sort in ('CA','PA','DOB_year') else 'p."'+sort+'"')
    sql='SELECT p.uid,p.full_name,p.ordinal,b.CA,b.PA,b.DOB_year,b.club_ref_uid,b.nation_ref_uid,'+','.join('p."'+x+'"' for x in POSITIONS)+base+' ORDER BY '+sort_expr+' '+direction+' LIMIT ? OFFSET ?'
    rows=[dict(r) for r in db.execute(sql,params+[limit,offset])]
    return {'total':total,'limit':limit,'offset':offset,'players':rows}

def player_detail(db, uid):
    base=db.execute('SELECT p.*,b.CA,b.PA,b.DOB_year,b.club_ref_uid,b.club_ref_ordinal,b.nation_ref_uid,b.nation_ref_ordinal,b.secondary_nation_uid,b.person_type_name FROM player_attributes p JOIN basic_people b ON b.uid=p.uid WHERE p.uid=?',(uid,)).fetchone()
    if not base:return None
    d=dict(base); d['positions']={k:d.pop(k) for k in POSITIONS}; d['attributes']={k:v for k,v in d.items() if k.startswith('PD')}
    d['history']={}
    for table in ('pl_hist_summary','non_pl_hist_summary'):
        r=db.execute('SELECT * FROM '+table+' WHERE uid=?',(uid,)).fetchone(); d['history'][table]=obj(r)
    return d

def similar(db, uid, limit=20):
    fields=attr_columns(db); row=db.execute('SELECT '+','.join('"'+x+'"' for x in fields)+' FROM player_attributes WHERE uid=?',(uid,)).fetchone()
    if not row:return None
    target=[float(v or 0) for v in row]; norm=math.sqrt(sum(v*v for v in target))
    # Stream through indexed table rather than materializing all 521k vectors in memory.
    scored=[]
    for r in db.execute('SELECT uid,ordinal,full_name,'+','.join('"'+x+'"' for x in fields)+' FROM player_attributes WHERE uid<>?',(uid,)):
        vals=[float(v or 0) for v in r[3:]]; denom=norm*math.sqrt(sum(v*v for v in vals))
        score=sum(a*b for a,b in zip(target,vals))/denom if denom else 0.0
        scored.append((score,r['uid'],r['ordinal'],r['full_name']))
    scored.sort(reverse=True); return [{'similarity':round(s,6),'uid':u,'ordinal':o,'name':n} for s,u,o,n in scored[:max(1,min(limit,100))]]

def wonderkids(db, q):
    year=int(q.get('year',['2026'])[0]); age=int(q.get('age_max',['21'])[0]); limit=min(max(int(q.get('limit',['100'])[0]),1),300)
    rows=db.execute('''SELECT p.uid,p.full_name,b.CA,b.PA,b.DOB_year,(b.PA-b.CA) growth,b.club_ref_uid,b.nation_ref_uid
      FROM player_attributes p JOIN basic_people b ON b.uid=p.uid
      WHERE b.DOB_year>0 AND ?-b.DOB_year<=? AND b.PA>0
      ORDER BY b.PA DESC,growth DESC LIMIT ?''',(year,age,limit)).fetchall()
    return [dict(r) for r in rows]

def club_roster(db, uid):
    return [dict(r) for r in db.execute('SELECT p.uid,p.full_name,b.CA,b.PA,b.DOB_year,b.nation_ref_uid FROM player_attributes p JOIN basic_people b ON b.uid=p.uid WHERE b.club_ref_uid=? ORDER BY b.CA DESC',(uid,))]

def aggregates(db, kind):
    if kind=='nations':
        return [dict(r) for r in db.execute('''SELECT nation_uid,count(*) people,avg(current_ability) avg_ca FROM summary_people GROUP BY nation_uid ORDER BY people DESC''')]
    if kind=='leagues':
        return [dict(r) for r in db.execute('SELECT uid,ordinal,dbid FROM comps ORDER BY ordinal')]
    return None

_REFERENCE_CACHE={}
def reference_data(name):
    if name not in ('training','xg_models','il2cpp_enums','field_dictionary'): raise ValueError('Unknown reference dataset')
    if name not in _REFERENCE_CACHE:
        path=os.path.join(os.path.dirname(__file__),'reference_data',name+'.json')
        with open(path,encoding='utf-8') as f: _REFERENCE_CACHE[name]=json.load(f)
    return _REFERENCE_CACHE[name]

def reference_endpoint(path,q):
    def val(k,default=''): return q.get(k,[default])[0]
    limit=max(1,min(int(val('limit','50')),200)); offset=max(0,int(val('offset','0'))); needle=val('q').strip().casefold()
    if path=='/api/reference/overview':
        tr=reference_data('training'); xg=reference_data('xg_models'); en=reference_data('il2cpp_enums'); fd=reference_data('field_dictionary')
        return {'training_courses':tr['count_extracted'],'training_categories':tr['categories'],'xg_models':xg['count'],'xg_latest_version':xg['latest_version'],'xg_versions':len(xg['versions']),'il2cpp_enums':en['enum_count'],'il2cpp_members':en['member_count'],'dictionary_tables':len(fd['tables']),'dictionary_fields':len(fd['fields'])}
    if path=='/api/reference/training':
        d=reference_data('training'); data=d['sessions']; cat=val('category')
        data=[x for x in data if (not cat or x.get('category')==cat) and (not needle or needle in json.dumps(x,ensure_ascii=False).casefold())]
        return {'total':len(data),'categories':d['categories'],'sessions':data[offset:offset+limit]}
    if path=='/api/reference/xg':
        d=reference_data('xg_models'); version=val('version'); shot=val('shot_type')
        data=[x for x in d['models'] if (not version or x.get('directory_version')==version) and (not shot or x.get('shot_type')==shot) and (not needle or needle in json.dumps(x,ensure_ascii=False).casefold())]
        return {'total':len(data),'latest_version':d['latest_version'],'versions':d['versions'],'shot_types':d['model_types'],'note':d['note'],'models':data[offset:offset+limit]}
    if path=='/api/reference/enums':
        d=reference_data('il2cpp_enums'); assembly=val('assembly'); data=[x for x in d['enums'] if (not assembly or x.get('assembly')==assembly) and (not needle or needle in json.dumps(x,ensure_ascii=False).casefold())]
        return {'total':len(data),'enum_count':d['enum_count'],'member_count':d['member_count'],'assemblies':sorted({x.get('assembly') for x in d['enums'] if x.get('assembly')}),'enums':data[offset:offset+limit]}
    if path=='/api/reference/fields':
        d=reference_data('field_dictionary'); table=val('table'); data=[x for x in d['fields'] if (not table or x.get('table')==table) and (not needle or needle in json.dumps(x,ensure_ascii=False).casefold())]
        return {'total':len(data),'coverage':d.get('coverage',{}),'tables':d['tables'],'fields':data[offset:offset+limit]}
    return None

class Handler(BaseHTTPRequestHandler):
    server_version='FM27Scout/1.0'
    def send_json(self, data, status=200):
        raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('Access-Control-Allow-Origin','http://127.0.0.1'); self.end_headers(); self.wfile.write(raw)
    def send_static(self, name):
        allowed={'/':'index.html','/index.html':'index.html','/app.js':'app.js','/style.css':'style.css','/reference.css':'reference.css'}
        filename=allowed.get(name)
        if not filename: return False
        full=os.path.join(os.path.dirname(__file__),filename)
        try:
            with open(full,'rb') as f: raw=f.read()
        except OSError: self.send_error(404); return True
        ctype='text/html; charset=utf-8' if filename.endswith('.html') else ('text/css; charset=utf-8' if filename.endswith('.css') else 'text/javascript; charset=utf-8')
        self.send_response(200); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-cache'); self.end_headers(); self.wfile.write(raw)
        return True
    def do_GET(self):
        u=urlparse(self.path); q=parse_qs(u.query); path=u.path.rstrip('/') or '/'
        if not path.startswith('/api/'):
            if self.send_static(path): return
            return self.send_json({'error':'not found'},404)
        if path.startswith('/api/reference/'):
            try:
                result=reference_endpoint(path,q)
                return self.send_json(result if result is not None else {'error':'not found'},200 if result is not None else 404)
            except (ValueError,OSError,json.JSONDecodeError) as e: return self.send_json({'error':str(e)},400)
        db=connect(self.server.db_path)
        try:
            if path=='/api/health': return self.send_json({'ok':True,'players':db.execute('select count(*) from player_attributes').fetchone()[0]})
            if path=='/api/players': return self.send_json(search_players(db,q))
            if path=='/api/wonderkids': return self.send_json(wonderkids(db,q))
            if path.startswith('/api/players/'):
                parts=path.split('/'); uid=int(parts[3])
                if len(parts)==5 and parts[4]=='similar':
                    result=similar(db,uid,int(q.get('limit',['20'])[0])); return self.send_json({'uid':uid,'similar':result} if result is not None else {'error':'not found'},200 if result is not None else 404)
                result=player_detail(db,uid); return self.send_json(result or {'error':'not found'},200 if result else 404)
            if path.startswith('/api/clubs/'):
                return self.send_json({'club_uid':int(path.split('/')[3]),'players':club_roster(db,int(path.split('/')[3]))})
            if path=='/api/aggregates/nations': return self.send_json(aggregates(db,'nations'))
            if path=='/api/aggregates/leagues': return self.send_json(aggregates(db,'leagues'))
            return self.send_json({'error':'not found'},404)
        except (ValueError,sqlite3.Error) as e: return self.send_json({'error':str(e)},400)
        finally: db.close()
    def log_message(self,*args): pass

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--db',default=DEFAULT_DB); ap.add_argument('--host',default='127.0.0.1'); ap.add_argument('--port',type=int,default=8765); ap.add_argument('--open',action='store_true',help='open the local web app in the default browser'); ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
    if a.selftest:
        db=connect(a.db); assert db.execute('select count(*) from player_attributes').fetchone()[0]>0; assert len(attr_columns(db))>=60; assert search_players(db,{'limit':['1']})['players']; db.close(); print('selftest OK'); return 0
    if not os.path.isfile(a.db): ap.error('warehouse not found: '+a.db)
    srv=ThreadingHTTPServer((a.host,a.port),Handler); srv.db_path=a.db
    url=f'http://{a.host}:{a.port}/'
    print(f'FM27 Scout Web/API {url} (read-only SQLite)')
    if a.open:
        import webbrowser; webbrowser.open(url)
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:srv.server_close()
    return 0
if __name__=='__main__': raise SystemExit(main())

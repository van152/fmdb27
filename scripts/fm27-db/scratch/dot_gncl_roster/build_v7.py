from pathlib import Path
import sys, sqlite3, copy, json, hashlib, os, winreg
import fm27_config as cfg
import w4_04_user_fmf_codec as fmt
def field(key): return key.encode('ascii').hex()
def get(seq,key): return next(v for k,v in seq if k==field(key))
def put(seq,key,node):
 for i,(k,v) in enumerate(seq):
  if k==field(key): seq[i]=[k,node]; return
 seq.append([field(key),node])
def number(node): return int.from_bytes(bytes.fromhex(node[1]),'little')
def n(ty,x,size=1): return [ty,x.to_bytes(size,'little').hex()]
def token(s): return n(1,int.from_bytes(s.encode('ascii'),'big'),4)
root=Path.cwd()
with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
 docs=Path(os.path.expandvars(winreg.QueryValueEx(k,'Personal')[0]))/'Sports Interactive'/'Football Manager 27'/'editor data'
src=docs/'GNCL_v6_international_trial.fmf'
current=src.read_bytes()
arc=fmt.Archive(current)
_,_,ast=fmt.decode(current)
base=copy.deepcopy(ast)
files=get(ast['metadata'],'fles')[1]
comp=files[1][1]
group,ko=[x[1] for x in get(comp,'stgs')[1]]
entries=get(group,'tems')[1]
def uid(e): return number(get(get(e[1],'team')[1],'DBID'))
def find_stage(ast,stage):
 for _,f in get(ast['metadata'],'fles')[1]:
  if field('stgs') not in dict(f): continue
  for _,s in get(f,'stgs')[1]:
   if dict(s).get(field('id  '))==token(stage): return s
 raise ValueError(stage)
_,_,ref=fmt.decode(next(docs.glob('*v1.2*.fmf')).read_bytes())
sample_gp=find_stage(ref,'lcgp'); sample_ko=find_stage(ref,'lcko')
conn=sqlite3.connect(next(root.glob('scratch/w8*/o1_full_sqlite_warehouse/out/*.sqlite')).as_uri()+'?immutable=1',uri=True)
def club(name):
 rows=conn.execute('select n.uid,s.continent_uid,t.uid,t.dbid from lang_en l join nations n on n.uid=l.row_key join summary_nations s on n.uid=s.nation_uid join teams t on t.uid=n.uid where l.table_type=9 and l.slot=? and l.text=? and s.continent_uid in (1,2,3,4,5,6) and t.flag=11',('s0',name)).fetchall()
 assert len(rows)==1,rows
 return rows[0]
def route(e,name):
 k,_,hi,lo=club(name)
 r=get(e[1],'team')[1]
 put(r,'id  ',n(2,int.from_bytes(b'team','big'),4))
 put(r,'Ttea',n(15,(hi<<32)|lo,8))
 put(r,'DBID',n(17 if k<128 else (18 if k<32768 else 1),k,1 if k<128 else (2 if k<32768 else 4)))
 return k
assert len(entries)==31 and club('Vietnam')[0] in map(uid,entries) and club('Yemen')[0] not in map(uid,entries)
for e in entries:
 if uid(e)==129504:
  new_samoa=route(e,'Samoa')
assert new_samoa==1444
i=next(i for i,e in enumerate(entries) if uid(e)==106)
yemen=copy.deepcopy(entries[i]); assert route(yemen,'Yemen')==146
entries.insert(i,yemen)
assert next(get(e[1],'rst1') for e in entries if uid(e)==135)==[17,'09']
put(group,'id  ',token('gngp'))
qual=copy.deepcopy(get(sample_gp,'qurl'))
put(qual[1][0][1],'nrpl',n(17,1))
put(group,'qurl',qual)
put(group,'ftac',[11,[]])
selector=copy.deepcopy(get(sample_ko,'tems'))
assert len(selector[1])==1
sel=selector[1][0][1]
put(sel,'comp',copy.deepcopy(get(comp,'comp')))
put(sel,'stag',token('gngp'))
put(sel,'topp',n(17,0))
put(sel,'btpl',n(17,0))
put(ko,'tems',selector)
req=copy.deepcopy(get(sample_ko,'strq'))
put(req[1][0][1],'stag',token('gngp'))
put(ko,'strq',req)
assert len(set(map(uid,entries)))==32
roster=[]
for e in entries:
 k=uid(e); name,zone,hi,lo=conn.execute('select l.text,s.continent_uid,t.uid,t.dbid from lang_en l join summary_nations s on l.row_key=s.nation_uid join teams t on t.uid=l.row_key where l.table_type=9 and l.slot=? and l.row_key=? and t.flag=11',('s0',k)).fetchone()
 assert zone in (1,2,3,4,5,6) and number(get(get(e[1],'team')[1],'Ttea'))==(hi<<32)|lo
 roster.append({'name':name,'team_uid':k,'nation_continent':zone,'editor_reserve_team_type':number(get(e[1],'rst1')) if field('rst1') in dict(e[1]) else None})
assert len(get(ko,'rnds')[1])==4 and get(ko,'ntms')==n(17,8)
assert get(ast['metadata'],'verf')==[11,[]] and ast['db_changes']==base['db_changes']
out=root/'scratch/dot_gncl_roster'
new='GNCL_v7_roster_knockout_candidate'
old=arc.tree['name']
arc.tree['name']=new
arc.patch.entry['name']=new
for m in arc.members: m.entry['path']=m.entry['path'].replace(old,new)
raw=arc.build(fmt.build_plain(ast))
kind,_,decoded=fmt.decode(raw)
assert decoded==ast and fmt.Archive(raw).tree['name']==new
(out/(new+'.fmf')).write_bytes(raw)
(out/'roster_audit.json').write_text(json.dumps({'input_sha256':hashlib.sha256(current).hexdigest(),'candidate_sha256':hashlib.sha256(raw).hexdigest(),'roster':roster,'groups':8,'places_per_group':1,'cup_entrants':8,'cup_rounds':4,'native_editor_validation':'pending'},indent=2,ensure_ascii=False),encoding='utf-8')
print('Wrote', (out/(new+'.fmf')),len(raw),'bytes',len(roster),'teams',hashlib.sha256(raw).hexdigest())


import os,sys,winreg,struct,hashlib,copy,json,sqlite3
from pathlib import Path
import fm27_config as cfg
import w4_04_user_fmf_codec as f
root=Path.cwd()
with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
 docs=Path(os.path.expandvars(winreg.QueryValueEx(k,'Personal')[0]))/'Sports Interactive'/'Football Manager 27'/'editor data'
source_label='\u4e16\u754c1.2.1'
label=source_label+'_\u5916\u63f4\u8c41\u514d'
src=docs/(source_label+'.fmf')
raw=src.read_bytes()
arc=f.Archive(raw)
_,_,base=f.decode(raw)
changed=copy.deepcopy(base)
def get(record,key): return next(v for k,v in record if k==key.encode('ascii').hex())
def ls(record,key):
 t,entries=get(record,key); assert t==11; return entries
def intv(n): return int.from_bytes(bytes.fromhex(n[1]),'little')
def intn(t,val,sz): return [t,val.to_bytes(sz,'little').hex()]
def setnode(r,k,n):
 v=get(r,k); v[:]=n
def rules(ast): return [rr for ct,cd in ls(ast['metadata'],'fles') for gt,g in (ls(cd,'fxrl') if any(k==b'fxrl'.hex() for k,_ in cd) else []) for rt,rr in (ls(g,'sqsr') if any(k==b'sqsr'.hex() for k,_ in g) else [])]
def ids(r): return [intv(get(get(e,'team')[1],'DBID')) for _,e in ls(r,'info')]
old_ids=[918,1179,1555,4212156]
new_ids=[184,1971,2238]
tgt,=[x for x in rules(changed) if any(k==b'info'.hex() for k,_ in x) and ids(x)==old_ids]
assert get(tgt,'type')==[17,'04'] and get(tgt,'valu')==[17,'05'] and get(tgt,'cmty')==[17,'ff']
old_info=copy.deepcopy(get(tgt,'info'))
cb=sqlite3.connect(next(root.glob('scratch/w8*/o1_full_sqlite_warehouse/out/*.sqlite')).as_uri()+'?immutable=1',uri=True)
new=[]
for uid in new_ids:
 packed=intv(intn(15,uid<<32|uid,8))
 assert cb.execute('select uid,dbid,flag from teams where uid=?',(uid,)).fetchall()==[(uid,uid,10)]
 entry=copy.deepcopy(old_info[1][0]); r=get(entry[1],'team')[1]
 assert get(entry[1],'type')==intn(1,int.from_bytes(b'espt','big'),4)
 setnode(r,'DBID',intn(18,uid,2)); setnode(r,'Ttea',intn(15,packed,8))
 new.append(entry)
setnode(tgt,'info',[11,new]); assert ids(tgt)==new_ids
stamps={}
for part in ('header','metadata'):
 stamps[part]=copy.deepcopy(get(changed[part],'verf'))
 setnode(changed[part],'verf',[11,[]])
replay=copy.deepcopy(changed)
rr,=[x for x in rules(replay) if any(k==b'info'.hex() for k,_ in x) and ids(x)==new_ids]
setnode(rr,'info',old_info)
for part in stamps: setnode(replay[part],'verf',stamps[part])
assert replay==base
assert arc.tree['name']==source_label
arc.tree['name']=label
arc.patch.entry['name']=label
for m in arc.members: m.entry['path']=m.entry['path'].replace(source_label,label)
aom,=[m for m in arc.members if m.entry['ext']=='.aom']
def lp(txt):
 b=txt.encode('utf8'); return struct.pack('<I',len(b))+b
assert aom.content.count(lp(source_label))==1
aom.content=aom.content.replace(lp(source_label),lp(label),1)
payload=arc.build(f.build_plain(changed))
assert f.decode(payload)[2]==changed
assert f.Archive(payload).tree['name']==label
stage=root/'scratch/dot_world_foreign'
(stage/(label+'.fmf')).write_bytes(payload)
out=docs/(label+'.fmf')
if out.exists(): raise FileExistsError(out)
try:
 with out.open('xb') as file: file.write(payload)
except FileExistsError: raise
assert out.read_bytes()==payload and src.read_bytes()==raw
result={'file':str(out),'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),'original_sha256':hashlib.sha256(raw).hexdigest(),'old_exceptions':old_ids,'new_exceptions':new_ids,'rule_limit_value_unchanged':5,'native_validation':'pending'}
(stage/'audit.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps(result,ensure_ascii=False))


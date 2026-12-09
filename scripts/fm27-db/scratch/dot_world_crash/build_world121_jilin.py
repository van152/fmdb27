import sys,copy,struct,hashlib,json
from pathlib import Path
import fm27_config as cfg
import w4_04_user_fmf_codec as f
base,ext,out,template=map(Path,sys.argv[1:])
def g(r,k):return next((v for t,v in r if t==k.encode().hex()),None)
def ls(r,k):return g(r,k)[1]
def only(q):
 x,=q
 return x
def v(n):return int.from_bytes(bytes.fromhex(n[1]),'little')
def rules(a):
 return [r for _,cd in ls(a['metadata'],'fles') if g(cd,'fxrl') for _,fx in ls(cd,'fxrl') if g(fx,'sqsr') for _,r in ls(fx,'sqsr') if g(r,'info')]
def ids(r):return [v(g(g(e,'team')[1],'DBID')) for _,e in ls(r,'info')]
def is_jilin(r):return g(r,'dtty')==[17,'19'] and g(r,'duni')==[15,'c4a26001c4a26001']
def lp(s):
 b=s.encode();return struct.pack('<I',len(b))+b
raw=base.read_bytes(); arc=f.Archive(template.read_bytes())
a=f.decode(raw)[2]; original=copy.deepcopy(a)
ex=f.decode(ext.read_bytes())[2]
fl=ls(a['metadata'],'fles')
mismatch=g(fl[12][1],'comp')
registry=[g(x,'comp') for _,x in ls(fl[0][1],'cmps')]
assert len(registry)==13 and all(any(g(x,'comp')==j for _,x in fl[1:]) for j in registry)
assert mismatch==registry[9] and v(g(mismatch[1],'DBID'))==2003000001
removed=[r for r in a['db_changes'] if is_jilin(r)]
prop=lambda r:bytes.fromhex(g(r,'prty')[1])[::-1].decode('ascii')
assert sorted(map(prop,removed))==['c3ln','cnam','csnm','dbty']
a['db_changes']=[r for r in a['db_changes'] if not is_jilin(r)]
rr=only(r for r in rules(a) if ids(r)==[918,1179,1555,4212156])
xr=only(r for r in rules(ex) if ids(r)==[184,1971,2238])
assert [(k,x) for k,x in rr if k!='696e666f']==[(k,x) for k,x in xr if k!='696e666f']
oldinfo=copy.deepcopy(g(rr,'info'));g(rr,'info')[:]=copy.deepcopy(g(xr,'info'))
chk=copy.deepcopy(a);g(only(r for r in rules(chk) if ids(r)==[184,1971,2238]),'info')[:]=oldinfo
chk['db_changes']=original['db_changes']
assert chk==original
assert all(any(g(r,'duni')==[15,'eaa64877eaa64877'] and g(r,'nwvl')==[26,s.encode().hex()] for r in a['db_changes']) for s in ['Xi Lai Gaming','XLG'])
label=out.stem; old=arc.tree['name']
arc.tree['name']=label;arc.patch.entry['name']=label
for m in arc.members:m.entry['path']=m.entry['path'].replace(old,label)
aom=only(m for m in arc.members if m.entry['ext']=='.aom')
assert aom.content.count(lp(old))==1
aom.content=aom.content.replace(lp(old),lp(label),1)
n=g(a['header'],'dchc');n[1]=len(a['db_changes']).to_bytes(len(n[1])//2,'little').hex()
payload=arc.build(f.build_plain(a));assert f.decode(payload)[2]==a and f.Archive(payload).tree['name']==label
with out.open('xb') as fd:fd.write(payload)
assert out.read_bytes()==payload and base.read_bytes()==raw
report={'file':str(out),'sha256':hashlib.sha256(payload).hexdigest(),'bytes':len(payload),'rows':len(a['db_changes']),'jilin_reverted':[{'field':prop(r),'new':g(r,'nwvl'),'old':g(r,'odvl')} for r in removed],'registered_advanced_competitions':len(registry),'foreign_rule_exemptions':[184,1971,2238],'league_cup_and_other_advanced_rules_unchanged':True,'native_validation':'pending'}
out.with_suffix('.audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps(report,ensure_ascii=False))





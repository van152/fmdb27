import json, struct, sys, datetime, xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
sys.path.insert(0, 'scripts')
import editor_preflight as P

ROOT = Path('.')
TABLES = json.loads((ROOT/'reports/editor_gen/replicate/codec_tables.json').read_text(encoding='utf-8'))
SCHEMA = json.loads((ROOT/'reports/editor_schema/master.json').read_text(encoding='utf-8'))
PMAP = json.loads((ROOT/'reports/editor_gen/property_map.json').read_text(encoding='utf-8'))
id_to_code = {str(k): str(v) for k, v in TABLES['id_to_code'].items()}
code_to_id = {str(k): str(v) for k, v in TABLES['code_to_id'].items()}
def four(v):
    try: raw=v.encode('latin-1')
    except UnicodeEncodeError: return None
    if len(raw)!=4 or any(b<0x20 or b>0x7e for b in raw) or 0x01 in raw: return None
    return raw.decode('latin-1')
rev={}
for xid in SCHEMA['field_codes']:
    if xid in id_to_code: continue
    c=four(str(xid)[::-1])
    if c is None or c in code_to_id: continue
    rev[str(xid)]=c
WIRE={'null':'0x00','integer':'0x01','unsigned':'0x02','boolean':'0x03','large':'0x0f',
      'unsigned_large':'0x15','float':'0x19','real':'0x19','string':'0x1a','date':'0x20'}
unmapped=Counter()
def date_pack(e):
    y=int(e.get('year','0'));m=int(e.get('month','0'));d=int(e.get('day','0'));t=int(e.get('time','0') or '0')
    doy=datetime.date(y,m,d).timetuple().tm_yday
    if t==0: tc=0
    else:
        hh,mm=divmod(t,100);delta=hh*60+mm-345;tc=delta//15
    return ((2*y)<<16)|(doy<<8)|tc
def vnode(e):
    if e.tag=='record':
        fs=[fnode(c) for c in e]
        return {'wire_type':'0x0a','type_name':'record','field_count':len(fs),'fields':fs}
    if e.tag=='list':
        it=[vnode(c) for c in e]
        return {'wire_type':'0x0b','type_name':'list','item_count':len(it),'items':it}
    wt=WIRE[e.tag]; n={'wire_type':wt}
    txt=e.get('value') if 'value' in e.attrib else (e.text or '').strip()
    if e.tag=='null': pass
    elif e.tag=='boolean': n['value']=txt.lower() in ('true','1')
    elif e.tag in ('integer','unsigned','large','unsigned_large'): n['value']=int(txt)
    elif e.tag in ('float','real'): n['value']=struct.unpack('<f',struct.pack('<f',float(txt)))[0]
    elif e.tag=='string': n['value']= e.get('value') if 'value' in e.attrib else (e.text or '')
    elif e.tag=='date': n['raw_hex']=struct.pack('<I',date_pack(e)).hex()
    return n
def fnode(e):
    xid=e.get('id'); code=id_to_code.get(xid) or rev.get(xid)
    if code is None:
        code=xid; unmapped[xid]+=1
    return {'field_code_raw':code,'field_code_reversed_candidate':code[::-1].strip(),
            'field_code_hex':code.encode('latin-1',errors='replace').hex(),'value':vnode(e)}
def project(p):
    root=ET.parse(p).getroot()
    db=[c for c in root if c.tag=='list' and c.get('id')=='db_changes']
    rows=[]
    if db:
        for i,r in enumerate(db[0]):
            fs=[fnode(c) for c in r]
            rows.append({'index':i,'offset':0,'field_count':len(fs),'fields':fs})
    return {'db_changes_table':{'records':rows}}

base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
def key(issues):
    return sorted((i['record_index'],i['rule_id'],json.dumps(i['details'],default=str,sort_keys=True)) for i in issues)
for name in ['世界0.3.2','世界0.26.1']:
    proj=project(base/f'{name}.xml')
    ref=json.loads((ROOT/f'reports/editor_fmf/dbc_decoded/{name}.json').read_text(encoding='utf-8'))
    a=P.inspect_decoded(proj,SCHEMA,PMAP,None,'xml')
    b=P.inspect_decoded(ref,SCHEMA,PMAP,None,'dbc')
    print('==',name,'xml rows',a['decoded_record_count'],'dbc rows',b['decoded_record_count'])
    print('  xml by_rule',a['summary']['by_rule'],a['summary']['checks_skipped_or_gated'])
    print('  dbc by_rule',b['summary']['by_rule'],b['summary']['checks_skipped_or_gated'])
    ka,kb=key(a['violations']),key(b['violations'])
    print('  equal?',ka==kb,'| xml-only',len(set(ka)-set(kb)),'dbc-only',len(set(kb)-set(ka)))
    for x in list(set(ka)-set(kb))[:4]: print('   XML-ONLY',x)
    for x in list(set(kb)-set(ka))[:4]: print('   DBC-ONLY',x)
    print('  unmapped in xml:',dict(unmapped))

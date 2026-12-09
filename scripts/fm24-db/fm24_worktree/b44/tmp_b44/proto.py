import json, struct, sys, xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
sys.path.insert(0, 'scripts')

ROOT = Path('.')
tables = json.loads((ROOT/'reports/editor_gen/replicate/codec_tables.json').read_text(encoding='utf-8'))
schema = json.loads((ROOT/'reports/editor_schema/master.json').read_text(encoding='utf-8'))
id_to_code = {str(k): str(v) for k, v in tables['id_to_code'].items()}
code_to_id = {str(k): str(v) for k, v in tables['code_to_id'].items()}

def four_byte(v):
    try: raw = v.encode('latin-1')
    except UnicodeEncodeError: return None
    if len(raw) != 4 or any(b < 0x20 or b > 0x7e for b in raw) or 0x01 in raw: return None
    return raw.decode('latin-1')

schema_reverse = {}
amb = 0
for xid in schema['field_codes']:
    if xid in id_to_code: continue
    cand = four_byte(str(xid)[::-1])
    if cand is None: continue
    if cand in code_to_id:
        amb += 1; continue
    schema_reverse[str(xid)] = cand
    code_to_id[cand] = str(xid)
print('observed', len(id_to_code), 'schema_reverse', len(schema_reverse), 'amb', amb)

SCALAR = {'null':('0x00',), 'integer':('0x01',), 'unsigned':('0x02',), 'boolean':('0x03',),
          'large':('0x0f',), 'unsigned_large':('0x15',), 'float':('0x19',), 'real':('0x19',),
          'string':('0x1a',), 'date':('0x20',)}

def date_pack(e):
    import datetime
    y=int(e.get('year','0')); m=int(e.get('month','0')); d=int(e.get('day','0')); t=int(e.get('time','0') or '0')
    actual=datetime.date(y,m,d); doy=actual.timetuple().tm_yday
    if t==0: tc=0
    else:
        hh,mm=divmod(t,100); delta=hh*60+mm-345
        assert delta>=0 and delta%15==0, (y,m,d,t); tc=delta//15
        assert tc!=0
    packed=((2*y)<<16)|(doy<<8)|tc
    return packed

unmapped=Counter()
def value_node(e):
    if e.tag=='record':
        return {'wire_type':'0x0a','type_name':'record','field_count':len(list(e)),'fields':[field_node(c) for c in e]}
    if e.tag=='list':
        items=[value_node(c) for c in e]
        return {'wire_type':'0x0b','type_name':'list','item_count':len(items),'items':items}
    wt=SCALAR[e.tag][0]
    node={'wire_type':wt,'type_name':'x','xml_tag':e.tag}
    txt=e.get('value') if 'value' in e.attrib else (e.text or '').strip()
    if e.tag=='null': pass
    elif e.tag=='boolean': node['value']= txt.lower() in ('true','1')
    elif e.tag in ('integer','unsigned','large','unsigned_large'): node['value']=int(txt)
    elif e.tag in ('float','real'): node['value']=struct.unpack('<f',struct.pack('<f',float(txt)))[0]
    elif e.tag=='string': node['value']= e.get('value') if 'value' in e.attrib else (e.text or '')
    elif e.tag=='date': node['raw_hex']=struct.pack('<I',date_pack(e)).hex()
    return node

def field_node(e):
    xid=e.get('id')
    code=id_to_code.get(xid) or schema_reverse.get(xid)
    if code is None:
        code=str(xid); unmapped[xid]+=1
    return {'field_code_raw':code,'field_code_hex':code.encode('latin-1',errors='replace').hex(),'value':value_node(e)}

def project(xml_path):
    root=ET.parse(xml_path).getroot()
    db=[c for c in root if c.tag=='list' and c.get('id')=='db_changes']
    rows=[]
    if db:
        for i,r in enumerate(db[0]):
            fs=[field_node(c) for c in r]
            rows.append({'index':i,'offset':0,'field_count':len(fs),'fields':fs})
    return {'db_changes_table':{'records':rows}, 'unmapped':dict(unmapped)}

base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
for name in ['世界0.3.2','世界0.26.1']:
    got=project(base/f'{name}.xml')
    ref=json.loads((ROOT/f'reports/editor_fmf/dbc_decoded/{name}.json').read_text(encoding='utf-8'))
    rows_got=got['db_changes_table']['records']; rows_ref=ref['db_changes_table']['records']
    print(name, 'xml rows', len(rows_got), 'db rows', len(rows_ref), 'unmapped', got['unmapped'])
    def sig(row):
        out=[]
        for f in row['fields']:
            v=f['value']; c=f.get('field_code_reversed_candidate') or f['field_code_raw']
            if isinstance(v,dict) and 'fields' in v:
                out.append((c, tuple(sig({'fields':v['fields']}))))
            else:
                out.append((c, v.get('wire_type'), v.get('value', v.get('raw_hex', ''))))
        return out
    n=min(len(rows_got),len(rows_ref)); diff=0; samples=[]
    for i in range(n):
        a=sig(rows_got[i]); b=sig(rows_ref[i])
        if a!=b:
            diff+=1
            if len(samples)<3: samples.append((i,a,b))
    print('  row sig mismatches', diff, '/', n)
    for i,a,b in samples:
        print('   row',i); print('    xml:',a); print('    dbc:',b)

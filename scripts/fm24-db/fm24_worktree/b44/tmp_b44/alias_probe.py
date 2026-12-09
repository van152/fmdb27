import json, sys, collections, xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X
fm=X.FieldMap(X.read_json(X.TABLES_PATH), {}, X.read_json(X.SCHEMA_PATH))
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
root=ET.parse(base/'世界0.3.6.xml').getroot()
db=[c for c in root if c.tag=='list' and c.get('id')=='db_changes'][0]
xml_rows=list(db)
dec=json.loads(Path('tmp_b44/decode/世界0.3.6.json').read_text(encoding='utf-8'))
dbc_rows=dec['db_changes_table']['records']
print('xml rows',len(xml_rows),'dbc rows',len(dbc_rows))

def xml_flat(row):
    out=[]
    def wv(e,path):
        if e.tag=='record':
            for ch in e: wf(ch,path)
        elif e.tag=='list':
            for i,ch in enumerate(e): wv(ch,f'{path}[{i}]')
        else:
            val = e.get('value') if 'value' in e.attrib else (e.text or '').strip()
            out.append((path,e.tag,e.get('id'),val))
    def wf(e,path):
        i=e.get('id'); wv(e, path+'/'+str(i))
    for ch in row: wf(ch,'')
    return out
def dbc_flat(row):
    out=[]
    def walkv(v,path):
        wt=v.get('wire_type')
        if wt=='0x0a':
            for f in v['fields']: walkf(f,path)
        elif wt=='0x0b':
            for i,it in enumerate(v['items']): walkv(it,f'{path}[{i}]')
        else: out.append((path, wt, v.get('value',v.get('raw_hex'))))
    def walkf(f,path):
        c=f['field_code_raw']; i=f.get('field_code_reversed_candidate','').strip()
        walkv(f['value'], path+'/'+c)
    for f in row['fields']: walkf(f,'')
    return out

pairs=collections.Counter()
struct_mismatch=0; val_mismatch=0; ex=[]
unmapped=collections.Counter()
for i,(xr,dr) in enumerate(zip(xml_rows,dbc_rows)):
    a=xml_flat(xr); b=dbc_flat(dr)
    if len(a)!=len(b):
        struct_mismatch+=1
        if len(ex)<3: ex.append(('LEN',i,len(a),len(b),[t[2] for t in a],[t[1] for t in b]))
        continue
    for (p1,tag,xid,val),(p2,wt,val2) in zip(a,b):
        try: expected=fm.code_for(xid,'probe')
        except Exception:
            expected=None; unmapped[xid]+=1
        actual=p2.split('/')[-1]
        if expected is not None and expected!=actual:
            val_mismatch+=1
            if len(ex)<6: ex.append(('CODE',i,xid,expected,actual))
        elif expected is None:
            pairs[(xid,actual,wt,tag)]+=1
print('len mismatches',struct_mismatch,'unexpected code diffs',val_mismatch)
for e in ex[:6]: print('  ',e)
print('unmapped ids', dict(unmapped))
for k,v in pairs.most_common(20): print(' ',k,v)

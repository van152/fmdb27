import json,sys,struct,datetime,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
fm=X.FieldMap(X.read_json(X.TABLES_PATH), {}, X.read_json(X.SCHEMA_PATH))
root,proj,st=X._check_map_and_xml(base/'世界0.3.2.xml',fm)
ref=json.loads(Path('reports/editor_fmf/dbc_decoded/世界0.3.2.json').read_text(encoding='utf-8'))
a=proj['db_changes_table']['records']; b=ref['db_changes_table']['records']
print('rows',len(a),len(b))
mismatch=0; ex=[]
def flat(row):
    out=[]
    def walk(node, path):
        if node.get('wire_type')=='0x0a':
            for f in node['fields']:
                c=f.get('field_code_reversed_candidate') or f['field_code_raw']
                walk(f['value'], path+'/'+c)
        elif node.get('wire_type')=='0x0b':
            for i,it in enumerate(node['items']): walk(it, f'{path}[{i}]')
        else:
            out.append((path, node.get('wire_type'), node.get('value', node.get('raw_hex'))))
    walk(node if isinstance(node,dict) else {}, path)
    return out
def rowflat(row):
    res=[]
    for f in row['fields']:
        c=f.get('field_code_reversed_candidate') or f['field_code_raw']
        res.append((c, f['value']))
    return res
# compare structure only on codes + wire family + value
def norm(row):
    out=[]
    def walk_field(f, path):
        c=f.get('field_code_reversed_candidate') or f['field_code_raw']
        v=f['value']; wt=v.get('wire_type')
        if wt=='0x0a':
            for g in v['fields']: walk_field(g, path+'/'+c)
        elif wt=='0x0b':
            for i,it in enumerate(v['items']): walk_val(it, f'{path}/{c}[{i}]')
        else:
            out.append((path+'/'+c, wt, v.get('value', v.get('raw_hex'))))
    def walk_val(v, path):
        wt=v.get('wire_type')
        if wt=='0x0a':
            for g in v['fields']: walk_field(g, path)
        elif wt=='0x0b':
            for i,it in enumerate(v['items']): walk_val(it, f'{path}[{i}]')
        else:
            out.append((path, wt, v.get('value', v.get('raw_hex'))))
    for f in row['fields']: walk_field(f,'')
    return out
n=min(len(a),len(b))
diff_rows=0; wt_diff=0; ex=[]
for i in range(n):
    x=norm(a[i]); y=norm(b[i])
    if [t[0] for t in x]!=[t[0] for t in y]:
        diff_rows+=1
        if len(ex)<3: ex.append((i, [t[0] for t in x], [t[0] for t in y]))
        continue
    for (p1,w1,v1),(p2,w2,v2) in zip(x,y):
        if v1!=v2:
            diff_rows+=1
            if len(ex)<3: ex.append((i,'VALUE',p1,w1,v1,p2,w2,v2))
            break
        if w1!=w2: wt_diff+=1
print('structure/value diff rows', diff_rows, 'wire-type-only diffs', wt_diff)
for e in ex: print(' ',e)

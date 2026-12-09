import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X

class FM(X.FieldMap):
    ALIASES={'pitch_condition':'dnoc','Tldi':'idlT'}
    def code_for(self, xml_id, context):
        c=self.ALIASES.get(str(xml_id))
        return c if c else super().code_for(xml_id, context)

fm=FM(X.read_json(X.TABLES_PATH),{},X.read_json(X.SCHEMA_PATH))
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')

def leaves(rows):
    out=[]
    def wv(v, path):
        wt=v.get('wire_type')
        if wt=='0x0a':
            for f in v['fields']: wf(f,path)
        elif wt=='0x0b':
            for i,it in enumerate(v['items']): wv(it,f'{path}[{i}]')
        else:
            out.append((path, wt, v.get('value', v.get('raw_hex'))))
    def wf(f,path):
        name=(f.get('field_code_reversed_candidate') or '').strip() or f['field_code_raw'][::-1].strip()
        wv(f['value'], path+'/'+name)
    for r in rows:
        for f in r['fields']: wf(f,'')
    return out

targets=[('世界0.3.6','tmp_b44/decode/世界0.3.6.json'),
         ('世界0.3.2','reports/editor_fmf/dbc_decoded/世界0.3.2.json'),
         ('中国入欧洲','reports/editor_fmf/dbc_decoded/中国入欧洲.json'),
         ('世界0.26.1','reports/editor_fmf/dbc_decoded/世界0.26.1.json')]
for name,refpath in targets:
    dec,_=X.xml_to_decoded(X.ET.parse(base/f'{name}.xml').getroot(),fm)
    ref=json.loads(Path(refpath).read_text(encoding='utf-8'))
    A=leaves(dec['db_changes_table']['records']); B=leaves(ref['db_changes_table']['records'])
    n=min(len(A),len(B))
    pathdiff=sum(1 for a,b in zip(A[:n],B[:n]) if a[0]!=b[0])
    typediff=sum(1 for a,b in zip(A[:n],B[:n]) if a[1]!=b[1])
    valdiff=[(a,b) for a,b in zip(A[:n],B[:n]) if a[2]!=b[2]]
    print(f'{name}: leaves xml={len(A)} dbc={len(B)} pathdiff={pathdiff} typediff={typediff} valdiff={len(valdiff)}')
    for d in valdiff[:5]: print('    val',d)

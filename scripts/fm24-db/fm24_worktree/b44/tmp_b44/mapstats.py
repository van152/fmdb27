import sys, json
from collections import Counter
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X
root=Path('.')
schema=X.read_json(X.SCHEMA_PATH)
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
class Counting(X.FieldMap):
    def __init__(self,*a,**k):
        super().__init__(*a,**k)
        self.by_kind=Counter()
        self.by_id=Counter()
    def code_for(self, xml_id, context):
        if xml_id in self.observed: self.by_kind['observed']+=1
        elif xml_id in self.schema_reverse: self.by_kind['schema_reverse']+=1
        self.by_id[xml_id]+=1
        return super().code_for(xml_id, context)
for name in ['世界0.3.2','世界0.26.1','世界0.3.6','中国入欧洲']:
    fm=Counting(X.read_json(X.TABLES_PATH),{},schema)
    p=base/f'{name}.xml'
    try:
        X._check_map_and_xml(p,fm)
    except Exception as e:
        print(name,'ERROR',str(e)[:120])
        print('   kinds',dict(fm.by_kind))
        print('   unmapped',fm.stats['unmapped_ids_rejected'][:5])
        continue
    sr=[(k,v) for k,v in fm.by_id.items() if k in fm.schema_reverse]
    print(name,'kinds',dict(fm.by_kind),' distinct xml ids:',len(fm.by_id))
    print('   schema_reverse ids:',sorted(sr,key=lambda kv:-kv[1])[:8])

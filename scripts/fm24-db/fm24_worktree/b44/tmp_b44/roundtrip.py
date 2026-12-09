import json,sys,tempfile,os
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X, editor_preflight as P
from modding_encode_dbc import encode_payload, build_dbc
from modding_decode_dbc import obtain_payload, parse_payload

class FM(X.FieldMap):
    ALIASES={'pitch_condition':'dnoc','Tldi':'idlT'}
    def code_for(self, xml_id, context):
        c=self.ALIASES.get(str(xml_id))
        return c if c else super().code_for(xml_id, context)

fm=FM(X.read_json(X.TABLES_PATH),{},X.read_json(X.SCHEMA_PATH))
schema=P._read_json(P.DEFAULT_SCHEMA); pmap=P._read_json(P.DEFAULT_PROPERTY_MAP)
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
outdir=Path('tmp_b44/roundtrip'); outdir.mkdir(exist_ok=True)
for name in ['中国入欧洲','世界0.3.2']:
    dec,_=X.xml_to_decoded(X.ET.parse(base/f'{name}.xml').getroot(),fm)
    payload=encode_payload(dec)
    container,bmeta=build_dbc(dec,payload,False,10)
    p=outdir/f'{name}.dbc'; p.write_bytes(container)
    pay,meta=obtain_payload(p)
    redecode,reader=parse_payload(pay,name)
    A=P.inspect_decoded(dec,schema,pmap,None,source='xml')
    B=P.inspect_decoded(redecode,schema,pmap,None,source='dbcredecode')
    def sig(R): return sorted((v['record_index'],v['rule_id'],v['severity'],v['message']) for v in R['violations'])
    print(name,'records',len(dec['db_changes_table']['records']),'->',len(redecode['db_changes_table']['records']),
          'viol equal',sig(A)==sig(B), 'skip equal', A['summary']['checks_skipped_or_gated']==B['summary']['checks_skipped_or_gated'])
    print('   A',A['summary']['by_rule'],A['summary']['checks_skipped_or_gated'])
    print('   B',B['summary']['by_rule'],B['summary']['checks_skipped_or_gated'])

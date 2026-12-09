import json,sys,time
from pathlib import Path
sys.path.insert(0,'scripts')
import xml2dbc as X
from modding_encode_dbc import build_dbc, encode_payload
from modding_decode_dbc import parse_payload
base=Path('<home>/Documents/Sports Interactive/Football Manager 2024/editor data')
fm=X.FieldMap(X.read_json(X.TABLES_PATH), {}, X.read_json(X.SCHEMA_PATH))
for name in ['世界0.3.2','世界0.26.1','世界0.3.6','中国入欧洲']:
    p=base/f'{name}.xml'
    t0=time.time()
    try:
        root,decoded,st=X._check_map_and_xml(p,fm)
    except Exception as e:
        print(name,'project ERR',type(e).__name__,str(e)[:120]); continue
    t1=time.time()
    payload=encode_payload(decoded)
    dbc,rep=build_dbc(decoded,payload,False,10)
    t2=time.time()
    dec2,reader=parse_payload(payload,name)  # payload is the dbc payload already
    t3=time.time()
    print(f"{name}: rows={decoded['db_changes_table']['record_count']} project={t1-t0:.2f}s encode={t2-t1:.2f}s decode={t3-t2:.2f}s dbc={len(dbc)}B decoded_rows={dec2['db_changes_table']['record_count']}")

"""Use person_db_changes.cmt (Pdob/Pcjd/Pcsd/Pcex labelled values) to anchor date slots in people_db rows."""
import json, collections, pickle
# cmt decoded has only names codes Pfna/Psna/Pcna/Pfln/DELE/Pace/Prid/Pird -> no dates.
# But DBC decoded files contain Pdob/Pcjd/Pcsd/Pcex/Pcti for 4896 records (new persons).
import glob, os
files=[p for p in sorted(glob.glob(r'D:/tmp/fm24/reports/editor_fmf/dbc_decoded/*.json')) if os.path.basename(p)!='index.json']
recs=collections.Counter()
for fp in files[:1]:
    dd=json.load(open(fp,encoding='utf-8'))
    for r in dd['db_changes_table']['records']:
        f={x['field_code_reversed_candidate']:x for x in r['fields']}
        if 'prty' in f and isinstance(f['prty']['value'].get('value'),int):
            code=f['prty']['value']['value'].to_bytes(4,'big').decode('latin1')
            recs[code]+=1
print('codes',recs.most_common(30))

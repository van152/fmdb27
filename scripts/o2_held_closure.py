#!/usr/bin/env python3
"""Evidence-preserving O2 consolidation for FM27 held columns and opaque members."""
import argparse, json, hashlib, sys
from pathlib import Path
import fm27_config as cfg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scratch/w8_deep_overnight/o2_held_columns_ida_closure/out'
INPUTS = [
 ROOT/'scratch/w6_01_club_stadium/out/club_stadium_l3_delta.json',
 ROOT/'scratch/w6_02_comp_team/out/comp_team_l3_delta.json',
 ROOT/'scratch/w6_03_ntc_nation/out/ntc_nation_l3_delta.json',
]
WAREHOUSE = ROOT/'scratch/w7_datalayer_full/w2_db2700_all_tables/out/fm27_db2700_all_tables_dictionary.json'
BASE = ROOT/'reports/fm27_field_dictionary.json'
TARGET = {'server/3':91,'server/9':192,'server/10':54,'server/21':7,'server/24':45,'server/25':113}

def load(p):
    with p.open(encoding='utf-8') as f: return json.load(f)
def sha(data): return hashlib.sha256(data).hexdigest()
def build():
    merged=[]
    for path in INPUTS:
        d=load(path); fields=d.get('fields', d.get('columns', []))
        if not isinstance(fields,list): raise ValueError(f'Unexpected delta shape: {path}')
        merged.extend(fields)
    # The W6 deltas are evidence *deltas*, not full inventories. Validate held totals
    # against each delta's authoritative coverage block; do not mistake sparse entries
    # in those deltas for a complete field list.
    coverage={}
    for path in INPUTS:
        d=load(path)
        for table, meta in d.get('coverage',{}).items():
            state=meta.get('after',meta)
            held=state.get('held',state.get('after_held'))
            if held is not None: coverage[table]=held
    top_counts={t:coverage.get(t) for t in TARGET}
    if top_counts != TARGET:
        raise ValueError(f'W6 authoritative coverage differs: {top_counts}; expected {TARGET}')
    warehouse=load(WAREHOUSE); summary=warehouse.get('summary_schema',{})
    bodies=summary.get('bodies',[])
    summary_fact={'file':summary.get('file'),'body_count':summary.get('body_count'),
      'opaque_bytes':sum(b.get('facts',{}).get('opaque_bytes',0) for b in bodies),
      'typed_bytes':sum(b.get('facts',{}).get('typed_bytes',0) for b in bodies),
      'bodies':bodies,'closure_note':'W2 byte reconstruction diff=0; semantic payload remains held unless independently identified.'}
    result={'schema':'fm27.o2.held_column_closure','version':1,'db_version':4000,
      'evidence_boundary':{'editor':'editor.exe','editor_sha256':'20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002','evidence':'inherited W6 L1/L2/L3 deltas; no new binary claims','L4':0},
      'source_dictionary':str(BASE.relative_to(ROOT)).replace('\\','/'),
      'selected_server_table_held_counts':top_counts,
      'selected_server_table_held_total':sum(top_counts.values()),
      'field_evidence':merged,
      'extra_members':warehouse.get('extra_members',[]),
      'summary':summary_fact,
      'policy':'Only inherited explicitly named evidence is named. held/internal fields remain unchanged; sample distributions and enum/type resemblance do not independently prove semantics.'}
    OUT.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode()
    (OUT/'fm27_o2_held_closure.json').write_bytes(raw)
    manifest={'field_entries':len(merged),'target_server_held_counts':top_counts,'target_held_total':sum(top_counts.values()),'summary_body_count':summary.get('body_count'),'summary_opaque_bytes':summary_fact['opaque_bytes'],'json_sha256':sha(raw),'L4':0}
    (OUT/'o2_validation.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return manifest

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--build',action='store_true'); args=ap.parse_args()
    try:
        m=build(); print(json.dumps(m,ensure_ascii=False,indent=2)); return 0
    except Exception as e:
        print(f'O2 ERROR: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())

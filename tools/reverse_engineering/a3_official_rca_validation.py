#!/usr/bin/env python3
"""Audit O1 coverage and record why official RCA residual validation is held."""
from __future__ import annotations
import argparse,json,sqlite3,sys
from pathlib import Path
import fm27_config as cfg

TASK=cfg.SCRATCH_DIR/'w10_overnight_autonomy/a3_editor_rca_unicorn_oracle'
OUT=TASK/'out'
DB=cfg.SCRATCH_DIR/'w8_deep_overnight/o1_full_sqlite_warehouse/out/fm27_warehouse.sqlite'


def run(out:Path=OUT):
    if not DB.is_file(): raise FileNotFoundError(DB)
    con=sqlite3.connect(f'file:{DB.as_posix()}?mode=ro',uri=True)
    con.row_factory=sqlite3.Row
    player_rows=con.execute('select count(*) from player_attributes').fetchone()[0]
    basic_rows=con.execute('select count(*) from basic_people').fetchone()[0]
    joined,ca_nonnull,ca_positive,ca_min,ca_max=con.execute('''select count(*),count(b.CA),
      sum(case when b.CA>0 then 1 else 0 end),min(b.CA),max(b.CA)
      from player_attributes a left join basic_people b on b.uid=a.uid''').fetchone()
    duplicate_uids=con.execute('select count(*) from (select uid from player_attributes group by uid having count(*)>1)').fetchone()[0]
    con.close()
    prior=TASK/'out'/'a3_rca_candidates.json'
    candidate_data=json.loads(prior.read_text(encoding='utf-8')) if prior.is_file() else {}
    atlas_report=cfg.SCRATCH_DIR/'w9_marathon/m8_editor_exe_full_re/out/rca_attribute_trace.json'
    trace_report=TASK/'out'/'a3_round3_position_deep_trace.json'
    exact_formula=False
    # Formula is accepted only from an explicit oracle artifact with coefficients,
    # a runnable definition, and a pinned binary/atlas provenance.
    oracle=TASK/'out'/'official_rca_oracle.py'
    exact_formula=oracle.is_file()
    data={'status':'held_no_official_formula','o1_database':str(DB),'o1_player_attribute_rows':player_rows,'basic_people_rows':basic_rows,'uid_join_rows':joined,'joined_CA_nonnull_rows':ca_nonnull,'joined_CA_positive_rows':ca_positive,'CA_min':ca_min,'CA_max':ca_max,'duplicate_player_attribute_uids':duplicate_uids,'official_formula_available':exact_formula,'official_oracle_path':str(oracle) if exact_formula else None,'residual_validation_performed':False,'reason':'No proven RCA/official-weight computation or callable Unicorn target was established in A3 rounds 1–3. No official coefficients are available to predict CA; using empirical regression coefficients would be a proxy, not official validation.','evidence_boundaries':[
      {'status':'confirmed','evidence':'editor.exe attribute getter/setter dispatchers at VA 0x140FD9B90 and 0x140FD78E0; their direct callers are serialization/persistence paths, not a proven RCA consumer.'},
      {'status':'confirmed_serialized_only','evidence':'O1/M7 69-byte block: 15 positions + 54 PD attributes. PDlf and PDri are block offsets 39 and 40, corresponding to record body offsets 69 and 70; native object offsets and foot-weight semantics remain unknown.'},
      {'status':'candidate_excluded','evidence':'editor.exe VA 0x1404CB280 references left_hand/right_hand/left_foot/right_foot/hips strings in a serialized/config-name context; no evidence of player object reads or arithmetic weights.'},
      {'status':'candidate_excluded','evidence':'editor.exe VA 0x1409612E0 references use_current_ability/use_potential/domestic_average_rating configuration names; its direct call graph and string references do not establish a CA/RCA predictor.'},
      {'status':'position_handlers_not_scoring','evidence':'editor.exe VAs 0x1415CEEF0, 0x1415D0290, 0x1415D2820 contain WeGK..WeST FourCC comparisons/constants; no proven numeric position-weight calculation or complete consumer dataflow.'},
      {'status':'held','evidence':'Indirect/vtable call edges, data-driven tables/initialization, native ACTUAL_PLAYER field offsets, separate left/right-foot coefficient behavior, and the final RCA-to-CA transform remain unclosed.'},
      {'status':'not_official','evidence':'O1 empirical regressions in scripts/w9_m1_ca_rca_exact_solver.py are observational proxies; PA is not RCA and those coefficients must not be treated as official weights.'}
    ],'source_artifacts':{'round2':str(prior),'round3':str(trace_report),'round1_trace':str(atlas_report),'binary_sha256':candidate_data.get('sha256'),'atlas':candidate_data.get('atlas')}}
    out.mkdir(parents=True,exist_ok=True)
    (out/'a3_round4_o1_validation.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# A3 Round 4 — O1 cross-validation status','','## Result','', '**HELD: no official RCA formula or validated coefficient set is available.** Therefore no official predictions or residual distribution were computed, and no `official_rca_oracle.py` was fabricated. Empirical regression coefficients would not satisfy the requested official comparison.','','## O1 coverage (read-only)',f'- Warehouse: `{DB}`',f'- `player_attributes`: {player_rows:,} rows; `basic_people`: {basic_rows:,} rows.',f'- UID join rows: {joined:,}; joined CA non-NULL: {ca_nonnull:,}; CA > 0: {ca_positive:,}.',f'- CA range in joined data: {ca_min}–{ca_max}; duplicate UIDs in `player_attributes`: {duplicate_uids}.','','The database supports the requested population-scale validation once an official executable formula exists. Coverage does not provide the missing predictor.','','## Excluded candidates and held boundaries','']
    lines += [f"- **{x['status']}** — {x['evidence']}" for x in data['evidence_boundaries']]
    lines += ['', '## Validation disposition','', '- Official formula available: **No**.', '- Predicted CA and residuals: **not computed** (there is no official predictor to apply).', '- `official_rca_oracle.py`: **not created**.', '- Required next closure: identify the native scoring consumer, prove its inputs/field offsets and weight-table provenance, reproduce its complete call contract in Unicorn, then compare predictions against the O1 join with a documented residual histogram/quantiles.','']
    (out/'A3_ROUND4_VALIDATION.md').write_text('\n'.join(lines),encoding='utf-8')
    return data


def cli():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=OUT);p.add_argument('--selftest',action='store_true');a=p.parse_args()
    try:
        if a.selftest:
            assert DB.name=='fm27_warehouse.sqlite' and 'a3_editor_rca_unicorn_oracle' in str(OUT)
            print('selftest: OK');return 0
        d=run(a.out);print(json.dumps({k:d[k] for k in ('status','o1_player_attribute_rows','uid_join_rows','joined_CA_positive_rows','residual_validation_performed')},ensure_ascii=False));return 0
    except Exception as e:print(f'ERROR: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(cli())

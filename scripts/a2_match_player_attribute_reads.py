#!/usr/bin/env python3
"""Audit direct attribute-label references against the A2 static match function cohort."""
from __future__ import annotations
import argparse,json,sqlite3,re
from pathlib import Path
import fm27_config as cfg
OUT=cfg.SCRATCH_DIR/'w10_overnight_autonomy'/'a2_match_meta_actions_re'/'out'
O4=cfg.SCRATCH_DIR/'w8_deep_overnight'/'o4_plugin_v2701_rva_atlas'/'out'/'v2701_plugin_atlas.sqlite'
M5=cfg.SCRATCH_DIR/'w9_marathon'/'m5_full_rtti_vtable_atlas'/'out'/'v2701_rtti_vtables.sqlite'
ATTRS=['Acceleration','Aerial Reach','Aggression','Agility','Anticipation','Balance','Bravery','Command Of Area','Communication','Composure','Concentration','Crossing','Decisions','Dribbling','Eccentricity','Finishing','First Touch','Flair','Free Kick Taking','Handling','Heading','Injury Proneness','Jumping Reach','Kicking','Long Shots','Long Throws','Marking','Off The Ball','Natural Fitness','One On Ones','Pace','Passing','Penalty Taking','Positioning','Reflexes','Rushing Out (Tendency)','Stamina','Strength','Tackling','Teamwork','Technique','Throwing','Vision','Work Rate']
FOCUS=['Pace','Acceleration','Jumping Reach','Finishing','Dribbling','Anticipation','Reflexes','Handling']

def db(p):return sqlite3.connect(f'file:{p}?mode=ro',uri=True)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--selftest',action='store_true');a=p.parse_args()
 if a.selftest:
  assert len(ATTRS)==44 and len(set(ATTRS))==44 and set(FOCUS)<=set(ATTRS);print('selftest: ok');return 0
 if not O4.is_file() or not M5.is_file():p.error('M5/O4 databases missing')
 OUT.mkdir(parents=True,exist_ok=True);o=db(O4);m=db(M5)
 # Direct literal references are a narrow evidence type: they reveal metadata/UI consumers, not numeric field loads.
 labels={}
 for rva,text in o.execute('select rva,text from strings'):
  for name in ATTRS:
   if text.casefold()==name.casefold():labels.setdefault(name,[]).append(rva)
 direct={name:[] for name in ATTRS}
 for name,addrs in labels.items():
  for addr in addrs:
   for fn,ins,text in o.execute('select fn_rva,insn_rva,target_text from refs where target_rva=?',(addr,)):
    direct[name].append(dict(function_rva=hex(fn),instruction_rva=hex(ins),label_rva=hex(addr),label=text))
 match_funcs={r[0] for r in m.execute("select distinct function_rva from virtual_function_links where type_name like '%MATCH_PLAYER%' or type_name like '%MATCH_BALL%' or type_name like '%SHOT_ZONE%' or type_name like '%XG_SHOT%'")}
 prior=OUT/'a2_match_meta_actions.json'
 if prior.is_file():
  q=json.loads(prior.read_text(encoding='utf8'));match_funcs.update(int(x['function_rva'],16) for x in q.get('top20',[]))
 summary={}
 for n in ATTRS:
  refs=direct[n]; engine=[r for r in refs if int(r['function_rva'],16) in match_funcs]
  summary[n]=dict(label_addresses=[hex(x) for x in labels.get(n,[])],literal_reference_count=len(refs),unique_literal_ref_functions=len({x['function_rva'] for x in refs}),refs_in_A2_match_cohort=len(engine),references=refs)
 result={'scope':'direct references to exact localized attribute-name strings; not numeric attribute field reads','attribute_count_observed':len(ATTRS),'requested_54_attribute_mapping_found':False,'observed_attribute_labels':ATTRS,'requested_focus':FOCUS,'A2_match_cohort_function_count':len(match_funcs),'frequency_metric':'literal-string reference sites only; does not measure runtime/numeric reads','attributes':summary,'ranked_by_literal_reference_count':sorted(ATTRS,key=lambda n:(-summary[n]['literal_reference_count'],n)),'interpretation':'No semantic attribute-id/offset mapping is present in these inputs. Literal labels mostly belong to UI/metadata and cannot establish which player attributes match-action functions load.'}
 (OUT/'player_attribute_read_audit.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
 lines=['# Player attribute read audit','',f"- Exact localized attribute labels found: {len(ATTRS)} (not 54).",f"- MATCH cohort functions used for intersection: {len(match_funcs)}.",' - Frequency counts below are exact literal-label reference sites, not numeric attribute reads.','', '## Frequency by exact label reference (all O4 functions)','| Attribute | Literal ref sites | Distinct functions | Sites in A2 cohort |','|---|---:|---:|---:|']
 for n in result['ranked_by_literal_reference_count']:
  x=summary[n];lines.append(f"| {n} | {x['literal_reference_count']} | {x['unique_literal_ref_functions']} | {x['refs_in_A2_match_cohort']} |")
 lines += ['', '## Requested focus attributes']
 for n in FOCUS:
  x=summary[n]; lines.append(f"- **{n}**: {x['literal_reference_count']} literal-label refs in {x['unique_literal_ref_functions']} functions; {x['refs_in_A2_match_cohort']} in A2 cohort.")
 lines += ['', '## Evidence boundary','', 'The queried M5/O4 atlases provide RTTI, function ranges, call edges and string references, but no proven mapping from all player attribute IDs/offsets to match-engine loads. Exact label references are useful for locating metadata/UI handlers only. Zero literal references does **not** mean an attribute is unused; positive references do **not** prove a numeric read in the simulation. The supplied evidence exposes 44 contiguous player-attribute labels, not a complete 54-item mapping.', '', '## Restricted pseudocode (evidence-bounded)', '', '```text', 'for each exact localized attribute label found in O4:', '    refs = O4.references_to(label_address)', '    report reference sites and containing function RVAs', '    if function RVA intersects the M5/A2 match cohort:', '        count as a label-reference intersection only', '# Do not infer player.attribute[id] loads or decision weights from label references.', '```','']
 (OUT/'player_attribute_read_audit.md').write_text('\n'.join(lines),encoding='utf8')
 print(f"labels={len(ATTRS)} cohort={len(match_funcs)} out={OUT}");return 0
if __name__=='__main__':raise SystemExit(main())

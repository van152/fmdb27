from __future__ import annotations
import json, sys
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'scripts'))
import fm27_config as cfg
OUT=Path(__file__).resolve().parent
p=OUT/'other73_and_enums_full_semantics.json'
d=json.loads(p.read_text(encoding='utf-8'))
field=json.loads((cfg.REPORTS_DIR/'fm27_field_dictionary.json').read_text(encoding='utf-8'))
ext2=json.loads((cfg.REPORTS_DIR/'ext2_master_l3_schema.json').read_text(encoding='utf-8'))
all_codes={r['fourcc']:r for r in field['unnamed_codes']['rows']}
class_maps=ext2['class_fourcc_maps']
unknown={r['fourcc'] for r in field['unnamed_codes']['rows']}
handlers=defaultdict(list)
for cls,rec in class_maps.items():
    for code,h in rec.get('fourccs',{}).items():
        if code in unknown:
            handlers[code].append({'row_class':cls,**h})
# Join exact wire field identity to exact L3 class/property handler when it exists.
joined=[]
unmatched=[]
for table,tx in d['other_tables_unresolved_fields'].items():
    for f in tx['unresolved_fields']:
        matches=[]
        for code in ([f.get('fourcc')] + list(f.get('fourcc_all') or [])):
            if not code: continue
            rec=class_maps.get(f.get('row_class'),{})
            h=rec.get('fourccs',{}).get(code)
            if h and h not in matches:
                matches.append(h)
        record={'table':table,'row_class':f.get('row_class'),'wire_pos':f.get('wire_pos'),'wire_len':f.get('wire_len'),'obj_off':f.get('obj_off'),'mem_off':f.get('mem_off'),'fourcc':f.get('fourcc'),'fourcc_all':f.get('fourcc_all'),'name_status':f.get('name_status'),'english_name':f.get('official_english_name'),'chinese_name':f.get('chinese_name'),'xml_type':f.get('xml_type'),'handler_evidence':matches}
        joined.append(record)
        if not matches: unmatched.append({'table':table,'row_class':f.get('row_class'),'fourcc':f.get('fourcc'),'wire_pos':f.get('wire_pos')})
code_rows=[]
for code,orig in all_codes.items():
    code_rows.append({'fourcc':code,'occurrences':orig.get('occurrences'),'tables':orig.get('tables',[]),'row_classes':orig.get('row_classes',[]),'c_types':orig.get('c_types',[]),'mem_offsets':orig.get('mem_offsets',[]),'handler_count':len(handlers[code]),'handlers':handlers[code],'semantic_status':'handler/type/offset evidence joined; business name remains held unless independently named'})
# Summary of generated enum family found by static decompile.
result={
 'schema_version':1,
 'source':'reports/ext2_master_l3_schema.json + reports/fm27_field_dictionary.json + L3 decompile files under decompiled/',
 'unnamed_fourcc_handler_evidence':code_rows,
 'other73_unresolved_field_handler_joins':joined,
 'join_summary':{'other_table_unresolved_fields':len(joined),'fields_with_class_property_handler':sum(bool(x['handler_evidence']) for x in joined),'fields_without_class_property_handler':len(unmatched),'distinct_unnamed_fourcc_with_handler':sum(bool(handlers[c]) for c in unknown),'distinct_unnamed_fourcc_without_handler':sum(not handlers[c] for c in unknown)},
 'enum_static_decompile':{'build_function_va':'0x1401C1A50','caller_va':'0x1401BDBC0','codes':['mdbj','mdjz','mj+c'],'generated_index_loop':'uint8 index 0..90; conditional code srdl omits indices 31 and 42','per_index_helpers':['0x1410C6430','0x140892F60'],'final_registration_helper':'0x1405F6E00','finding':'Static function builds translated labels from index-specific resources then registers the resulting list against a requested code. This confirms list construction shape but does not recover the runtime localized display strings or the other seven enum domains.'}
}
(OUT/'field_handler_deep_join.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
d['static_analysis']['field_handler_deep_join']='field_handler_deep_join.json'
d['static_analysis']['field_handler_join_summary']=result['join_summary']
d['static_analysis']['enum_static_decompile']=result['enum_static_decompile']
d['static_analysis']['editor_atlas_sqlite_refs']={'fourcc_property_maps_source':'reports/ext2_master_l3_schema.json::class_fourcc_maps','note':'L3 handler records include class, VA, 4CC, access/role, member offset, width/type, and delegation metadata; raw joined records live in field_handler_deep_join.json.'}
d['static_analysis']['verified_dynamic_target']={'requested_pid':27880,'present':False,'observed_editor_processes':[],'action':'No attach attempted because the requested PID did not exist; process enumeration found no editor.exe. No other process was attached or altered.'}
d['closure_gaps'] += ['Frida L4 enumeration dump unavailable: PID 27880 absent and no editor.exe process present; no user process was substituted.','Static joins add per-class handler, VA, member-offset and type evidence for unresolved fields, but this does not assign English/Chinese business semantics to every one of the 1,238 field instances.','L3 reconstruction of mdbj/mdjz/mj+c shows generated 0..90 indexed translated-label lists, with srdl-specific exclusions at 31 and 42; actual localized strings and remaining seven runtime enum domains are not closed.']
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['join_summary'],ensure_ascii=False))

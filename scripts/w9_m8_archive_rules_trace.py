#!/usr/bin/env python3
"""Extract atlas-backed archive/summary/comps.dbc reader-writer and validation candidates."""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys
from pathlib import Path
import fm27_config as cfg

OUT=cfg.SCRATCH_DIR/'w9_marathon'/'m8_editor_exe_full_re'/'out'
ATLAS=OUT/'editor_atlas.sqlite'
WAREHOUSE=cfg.ROOT/'scratch'/'w7_datalayer_full'/'w2_db2700_all_tables'/'out'/'fm27_db2700_all_tables_dictionary.json'
BASE=0x140000000
# Exact strings found in editor_atlas.sqlite, with the functions that reference them.
KNOWN_STRING_FUNCTIONS={
 'summary_registration':0x140c8fbf0,
 'summary_expected_position_consumer':0x140c86f80,
 'comps_folder_validator':0x1400442a0,
 'comps_version_check_and_load':0x1401123b0,
 'legacy_rules_import':0x1401112b0,
}
GENERIC_VTABLE_PATTERNS=['%MemoryReader@bx@@','%StaticMemoryBlockWriter@bx@@',
 '%STREAMED_STRING_READER_IMPLEMENTATION@D%','%STREAMED_STRING_READER_IMPLEMENTATION@_S%',
 '%STREAMED_STRING_WRITER_IMPLEMENTATION@D%','%STREAMED_STRING_WRITER_IMPLEMENTATION@_S%',
 '%FileWriterImpl@bx@@']

def connect():
    if not ATLAS.is_file(): raise FileNotFoundError(ATLAS)
    return sqlite3.connect(f'file:{ATLAS.as_posix()}?mode=ro',uri=True)

def disasm(c,fn):
    return [{'va':hex(BASE+r[0]),'size':r[1],'mnemonic':r[2],'operands':r[3],'bytes':r[4]} for r in c.execute('select insn_rva,size,mnemonic,op_str,hex(bytes) from instructions where function_rva=? order by insn_rva',(fn,))]

def function_detail(c,va):
    rva=va-BASE
    f=c.execute('select * from functions where begin_rva<=? and end_rva>? order by begin_rva limit 1',(rva,rva)).fetchone()
    if not f: return {'requested_va':hex(va),'found':False}
    d=dict(zip([x[0] for x in c.execute('select * from functions limit 0').description],f))
    d.update(entry_va=hex(BASE+f[0]),end_va=hex(BASE+f[1]),requested_va=hex(va),instructions=disasm(c,f[0]))
    d['string_refs']=[{'site_va':hex(BASE+x[0]),'target_va':hex(BASE+x[1]),'text':x[2]} for x in c.execute('select insn_rva,target_rva,target_text from refs where function_rva=? and target_text is not null order by insn_rva',(f[0],))]
    d['rip_refs']=[{'site_va':hex(BASE+x[0]),'target_va':hex(BASE+x[1]),'target_text':x[2]} for x in c.execute('select insn_rva,target_rva,target_text from refs where function_rva=? order by insn_rva',(f[0],))]
    d['direct_calls']=[{'site_va':hex(BASE+x[0]),'target_va':hex(BASE+x[1]),'target_function_va':hex(BASE+x[2]) if x[2] is not None else None} for x in c.execute('select insn_rva,target_rva,target_function_rva from calls where function_rva=? order by insn_rva',(f[0],))]
    d['direct_callers']=[{'site_va':hex(BASE+x[0]),'caller_function_va':hex(BASE+x[1])} for x in c.execute('select insn_rva,function_rva from calls where target_function_rva=? order by function_rva,insn_rva',(f[0],))]
    return d

def type_tables(c,pattern):
    result=[]
    for v in c.execute('select * from vftables where type_name like ? order by type_name,vftable_rva',(pattern,)):
        slots=[]
        for s in c.execute('select slot,function_rva,exception_directory_hit from virtual_slots where vftable_rva=? order by slot',(v[0],)):
            slots.append({'slot':s[0],'target_va':hex(BASE+s[1]),'exception_directory_hit':s[2],'function':function_detail(c,BASE+s[1])})
        result.append({'vftable_va':hex(BASE+v[0]),'col_va':hex(BASE+v[1]),'type_descriptor_va':hex(BASE+v[2]),'type_name':v[3],'object_offset':v[4],'slot_count':v[5],'slots':slots})
    return result

def main():
    c=connect(); c.row_factory=sqlite3.Row
    meta=dict(c.execute('select key,value from metadata'))
    metadata={k:json.loads(v) for k,v in meta.items()}
    # Facts come from the prior byte-closed archive/schema inventory; use only as context, not as executable linkage proof.
    warehouse=json.loads(WAREHOUSE.read_text(encoding='utf-8')) if WAREHOUSE.is_file() else None
    summary_info=None; extras=[]
    if warehouse:
        ss=warehouse.get('summary_schema',{}); bodies=ss.get('bodies',[])
        summary_info={'archive_name':ss.get('file'),'archive_header':ss.get('header'),'body_count':ss.get('body_count'),'body_inventory':bodies,
          'opaque_bytes':sum(x.get('facts',{}).get('opaque_bytes',0) for x in bodies),'reconstruction_note':ss.get('reconstruction')}
        extras=warehouse.get('extra_members',[])
    dbsum_vts=type_tables(c,'%DATABASE_SUMMARY@db@@')
    manual_vts=type_tables(c,'%MANUAL_SINGLETON@VDATABASE_SUMMARY%')
    funcs={k:function_detail(c,v) for k,v in KNOWN_STRING_FUNCTIONS.items()}
    # Constructor/destructor and the class-specific field-consumer are kept separate from the generic file parser.
    funcs['database_summary_ctor']=function_detail(c,0x140c80d70)
    funcs['database_summary_dtor']=function_detail(c,0x140c86880)
    # Generic binary stream and file writer vtables. Their presence does not by itself bind them to a given archive.
    generic={p:type_tables(c,p) for p in GENERIC_VTABLE_PATTERNS}
    # Exact xref positions for the selected archive/rule marker strings, scanning within printable-string extents.
    markers={}
    for term in ['fm_db_summary','fmt_db_summary','DB_SUMMARY_EXPECTED_POSITION','comps.dbc','stored version in comps.dbc','Select a \'sicomps\' folder containing comps.dbc']:
        found=[]
        for row in c.execute('select rva,text from strings where instr(lower(text),lower(?))>0',(term,)):
            rva,text=row[0],row[1]
            refs=[{'site_va':hex(BASE+x[0]),'function_va':hex(BASE+x[1]),'target_va':hex(BASE+x[2]),'text':x[3]} for x in c.execute('select insn_rva,function_rva,target_rva,target_text from refs where target_rva between ? and ? order by insn_rva',(rva-16,rva+len(text)+16))]
            found.append({'string_va':hex(BASE+rva),'text':text,'refs':refs})
        markers[term]=found
    # Actual calls from exact comps marker routines to obtain immediate callees and flag version/path checks.
    c.close()
    return {'binary':metadata.get('binary'),'sha256':metadata.get('sha256'),'image_base':metadata.get('image_base'),'atlas':str(ATLAS),
      'archive_inventory_context':{'summary':summary_info,'extra_members':extras,'provenance':str(WAREHOUSE)},
      'summary_db_native_type':{'rtti_class_vtables':dbsum_vts,'manual_singleton_vtables':manual_vts,
        'associated_code':{k:funcs[k] for k in ['summary_registration','summary_expected_position_consumer','database_summary_ctor','database_summary_dtor']},
        'finding':'The RTTI class vftable has one recorded slot, which is destructor-like; the strings associate summary metadata/expected-position handling, but this atlas evidence does not map a specific summary.dat body index/opaque byte range to a read/write method.'},
      'comps_dbc_rule_loading_and_validation':{'exact_marker_xrefs':{k:markers[k] for k in markers if 'comps.dbc' in k or 'sicomps' in k},'functions':{k:funcs[k] for k in ['comps_folder_validator','comps_version_check_and_load','legacy_rules_import']},
        'finding':'The folder-selection path references the exact comps.dbc error and Create Comps DBC labels; the 0x1401123B0 routine references the stored-version mismatch warning and dispatches rule/member/file helpers. It is a file/rules load-validation path. Full parse semantics of all rule payloads are not established by these functions alone.'},
      'generic_reader_writer_vtables':generic,
      'chain_linkage_limits':['The reader/writer vtables are proven RTTI types and their slots are exact Exception Directory function starts. No direct file-name literal exists for summary_db.dat/server_extra_db.dat/client_extra_db.dat in the atlas.','No indexed direct-call edge from a named archive-specific entry point to these generic slot functions establishes that a particular target file uses that exact implementation. Indirect virtual calls require object/data-flow or runtime evidence.','O2 refers to summary.dat (not summary_db.dat), plus extra members table_extra_3 and table_extra_9; recovered archive header/body offsets and W2 byte closure are context only, not semantic decoding.','No FMF/archive write was performed; no editor process launched; L4=0.']}

def write_outputs(d):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'archive_rules_trace.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    s=d['archive_inventory_context']['summary']; comp=d['comps_dbc_rule_loading_and_validation']
    lines=['# M8 第3轮：summary/extra 与 comps.dbc 原生读写 / 校验器追踪','',f"- PE: `{d['binary']}`",f"- SHA-256: `{d['sha256']}`",f"- Atlas: `{d['atlas']}`",'','## 摘要 / extra 既有字节基线','']
    if s:
        lines += [f"`{s['archive_name']}`：{s['body_count']} bodies，opaque bytes={s['opaque_bytes']}；W2 reconstruction `{s['reconstruction_note']}`。本任务未将 L1 字节闭合误称为语义已知。",'']
        for b in s['body_inventory']: lines.append(f"- body offset `0x{b['offset']:x}`, length `{b['length']}`, family `{b['family']}`")
    lines += ['', 'Extra members（W7 inventory）：']
    for x in d['archive_inventory_context']['extra_members']:
        lines.append(f"- `{x['archive']}/{x['member']}`: {x['payload_bytes']} B, SHA-256 `{x['payload_sha256']}`; `{x['semantic_status']}`")
    lines += ['', '## Summary 原生类 / 函数','']
    for v in d['summary_db_native_type']['rtti_class_vtables']+d['summary_db_native_type']['manual_singleton_vtables']:
        lines.append(f"- vftable `{v['vftable_va']}` `{v['type_name']}`: {v['slot_count']} slot(s): "+', '.join(x['target_va'] for x in v['slots']))
    for k,v in d['summary_db_native_type']['associated_code'].items():
        lines.append(f"- `{k}`: `{v.get('entry_va')}`–`{v.get('end_va')}`; {len(v.get('instructions',[]))} instructions; string refs={v.get('string_refs',[])}")
    lines += ['', d['summary_db_native_type']['finding'], '', '## comps.dbc rule loader / checks','']
    for k,v in comp['functions'].items(): lines.append(f"- `{k}`: `{v.get('entry_va')}`–`{v.get('end_va')}`; {len(v.get('instructions',[]))} instructions; exact string refs={[(x['site_va'],x['text']) for x in v.get('string_refs',[])]}")
    lines += ['', comp['finding'], '', '## Generic binary reader/writer vtables','']
    for pattern,vtables in d['generic_reader_writer_vtables'].items():
        lines.append(f"### `{pattern}`")
        for vt in vtables:
            lines.append(f"- `{vt['vftable_va']}` `{vt['type_name']}`: "+', '.join(f"slot{s['slot']}={s['target_va']} ({len(s['function'].get('instructions',[]))} instructions)" for s in vt['slots']))
    lines += ['', '## Chain completeness / honest boundary','',*['- '+x for x in d['chain_linkage_limits']], '', 'All full instruction bodies, bytes, references and direct callers are in `archive_rules_trace.json`; the SQLite atlas was opened read-only. RTTI/vftable identity proves function ownership by ABI table, not which archive is passed at runtime. The specific opaque summary body/member-to-native-reader mapping remains held until an archive-specific caller/data-flow chain is proven.','']
    (OUT/'ARCHIVE_RULES_TRACE.md').write_text('\n'.join(lines),encoding='utf-8')
    (OUT/'m8_round3_summary.json').write_text(json.dumps({'binary':d['binary'],'sha256':d['sha256'],'summary':{'body_count':s.get('body_count') if s else None,'opaque_bytes':s.get('opaque_bytes') if s else None,'body_counted':len(s.get('body_inventory',[])) if s else 0},'extra_member_count':len(d['archive_inventory_context']['extra_members']),'comps_functions':{k:{'entry_va':v.get('entry_va'),'size':v.get('size')} for k,v in comp['functions'].items()},'generic_vtable_types':sum(len(v) for v in d['generic_reader_writer_vtables'].values()),'status':'static functions/vtables extracted; archive-specific opaque payload binding remains held'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def selftest():
    c=connect(); c.row_factory=sqlite3.Row
    assert c.execute("select count(*) from vftables where type_name like '%DATABASE_SUMMARY@db@@'").fetchone()[0]>=1
    assert c.execute('select count(*) from instructions where function_rva=?',(0x1123b0,)).fetchone()[0]>0
    assert c.execute('select count(*) from refs where target_rva=?',(0x1b42952,)).fetchone()[0]>0
    c.close(); return True

def cli():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--selftest',action='store_true'); p.add_argument('--build',action='store_true'); a=p.parse_args()
    try:
        if a.selftest: selftest(); print('selftest: OK'); return 0
        d=main(); write_outputs(d)
        print(json.dumps({'out':str(OUT),'summary_bodies':d['archive_inventory_context']['summary']['body_count'] if d['archive_inventory_context']['summary'] else None,'summary_opaque_bytes':d['archive_inventory_context']['summary']['opaque_bytes'] if d['archive_inventory_context']['summary'] else None,'comps_load_va':d['comps_dbc_rule_loading_and_validation']['functions']['comps_version_check_and_load']['entry_va'],'generic_vtable_groups':{k:len(v) for k,v in d['generic_reader_writer_vtables'].items()}},ensure_ascii=False,indent=2)); return 0
    except Exception as e: print(f'ERROR: {type(e).__name__}: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(cli())

#!/usr/bin/env python3
"""Extract match/action RTTI and disassemble evidence-ranked candidate functions."""
from __future__ import annotations
import argparse, json, re, sqlite3, hashlib
from pathlib import Path
import fm27_config as cfg

TASK = cfg.SCRATCH_DIR / "w10_overnight_autonomy" / "a2_match_meta_actions_re"
OUT = TASK / "out"
M5 = cfg.SCRATCH_DIR / "w9_marathon" / "m5_full_rtti_vtable_atlas" / "out" / "v2701_rtti_vtables.sqlite"
O4 = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o4_plugin_v2701_rva_atlas" / "out" / "v2701_plugin_atlas.sqlite"
TOKENS = ("MATCH_PLAYER", "MATCH_BALL", "MATCH_TEAM", "MATCH_ACTION", "SHOT", "PASS", "DRIBBLE", "TACKLE", "HEADER", "GOALKEEPER")
PAT = re.compile("|".join(re.escape(x) for x in TOKENS), re.I)

def connect(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)

def selftest():
    assert PAT.search("MATCH_PLAYER") and PAT.search("GOALKEEPER")
    assert len(TOKENS) == 10
    return True

def execute():
    OUT.mkdir(parents=True, exist_ok=True)
    m=connect(M5); o=connect(O4)
    types={r[0]:r[1] for r in m.execute("select type_descriptor_rva,name from types")}
    names={n for n in types.values() if PAT.search(n or "")}
    # Include RTTI base names to catch inherited/action subclasses absent as primary vftable types.
    bases=list(m.execute("select distinct type_name from bases where type_name is not null"))
    names.update(r[0] for r in bases if PAT.search(r[0] or ""))
    tables=[]; constructors=[]; funcs={}
    for name in sorted(names):
        td=next((k for k,v in types.items() if v==name),None)
        if td is not None:
            rows=m.execute("select vftable_rva,type_descriptor_rva,type_name,object_offset,slot_count from vftables where type_descriptor_rva=?",(td,)).fetchall()
            for row in rows:
                vr,tdr,tn,off,slots=row
                tables.append(dict(vftable_rva=hex(vr),type_descriptor_rva=hex(tdr),type_name=tn,object_offset=off,slot_count=slots))
                for sl,fn in m.execute("select slot,function_rva from virtual_slots where vftable_rva=?",(vr,)):
                    funcs.setdefault(fn,dict(rva=fn,origins=[]))["origins"].append(dict(kind="virtual",type_name=tn,vftable_rva=hex(vr),slot=sl))
                for cr,lea,co,ev in m.execute("select constructor_rva,lea_instruction_rva,object_offset,evidence from class_constructors where vftable_rva=?",(vr,)):
                    constructors.append(dict(type_name=tn,vftable_rva=hex(vr),constructor_rva=hex(cr),lea_instruction_rva=hex(lea),object_offset=co,evidence=ev))
                    funcs.setdefault(cr,dict(rva=cr,origins=[]))["origins"].append(dict(kind="constructor",type_name=tn,evidence=ev))
    # Match textual references and call edges from the O4 atlas as independent semantic evidence.
    matched_strings=list(o.execute("select rva,text,subsystems from strings where text is not null"))
    relevant={r[0]:r[1] for r in matched_strings if PAT.search(r[1] or "")}
    for fn,ins,rva,text in o.execute("select function_rva,insn_rva,string_rva,text from (select fn_rva as function_rva,insn_rva,target_rva as string_rva,target_text as text from refs where target_text is not null)"):
        if PAT.search(text or ""):
            funcs.setdefault(fn,dict(rva=fn,origins=[]))["origins"].append(dict(kind="string_ref",string=text,insn_rva=hex(ins)))
    # Pick top candidates: class virtuals/constructors first, then functions referencing literal match/action strings.
    ranked=[]
    for fn,item in funcs.items():
        origins=item["origins"]
        virtual=sum(x['kind']=='virtual' for x in origins); ctor=sum(x['kind']=='constructor' for x in origins); strings=sum(x['kind']=='string_ref' for x in origins)
        # Prefer callable RTTI virtuals/constructors over incidental prose literals (e.g. match reports).
        score=virtual*10+ctor*3+min(strings,2)
        ranked.append((score,fn,item))
    ranked.sort(key=lambda x:(-x[0],x[1]))
    # Disassemble valid code ranges using PE section mapping + Capstone; refuse guessed ranges.
    import pefile
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    pe=pefile.PE(str(cfg.GAME_PLUGIN_DLL),fast_load=True); data=cfg.GAME_PLUGIN_DLL.read_bytes()
    sections=[]
    for s in pe.sections: sections.append((s.VirtualAddress,s.Misc_VirtualSize,s.PointerToRawData,s.SizeOfRawData))
    md=Cs(CS_ARCH_X86,CS_MODE_64); asm=[]; top=[]
    for score,fn,item in ranked[:20]:
        endrow=o.execute("select end_rva,size from functions where begin_rva=?",(fn,)).fetchone()
        if endrow: end,size=endrow
        else:
            # M5 slot targets are validated function starts; O4 does not always list them. Decode max 96 bytes, marked bounded.
            end,size=fn+96,96
        match=next(((va,vs,raw,rs) for va,vs,raw,rs in sections if va<=fn<va+vs),None)
        insns=[]
        if match:
            va,vs,raw,rs=match; off=raw+(fn-va); n=min(max(1,end-fn),rs-(fn-va),256)
            if off>=0 and n>0:
                for ins in md.disasm(data[off:off+n],0x180000000+fn):
                    insns.append(f"{ins.address:016X}: {ins.mnemonic:<8} {ins.op_str}")
                    if ins.address >= 0x180000000+fn+n-15: break
        top.append(dict(function_rva=hex(fn),score=score,evidence=item['origins'],range_source="O4 function range" if endrow else "bounded 96-byte decode; extent unknown",instruction_count=len(insns)))
        asm.append(f"## {fn:#x} score={score}\nEvidence: {json.dumps(item['origins'],ensure_ascii=False)}\nExtent: {'O4 function range' if endrow else 'bounded 96-byte decode; extent unknown'}\n"+"\n".join(insns)+"\n")
    groups={t:[] for t in TOKENS}
    for n in sorted(names):
        for t in TOKENS:
            if re.search(re.escape(t),n,re.I): groups[t].append(n)
    result=dict(binary_sha256=hashlib.sha256(data[:]).hexdigest(),rtti_class_count=len(names),matched_classes=sorted(names),classes_by_subsystem=groups,vftables=tables,constructors=constructors,candidate_count=len(ranked),top20=top)
    (OUT/"a2_match_meta_actions.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    (OUT/"top20_disassembly.md").write_text("# A2 Match/action candidate disassembly\n\n> Candidates are static evidence-ranked, not proven semantic cores. Function boundaries unavailable in O4 are explicitly bounded decodes.\n\n"+"\n".join(asm),encoding="utf-8")
    lines=["# A2 Match/action RTTI and candidate functions", "",f"- Matched RTTI names including matching base descriptors: {len(names)}",f"- Vftables: {len(tables)}",f"- Constructor observations: {len(constructors)}",f"- Unique candidate functions: {len(ranked)}", "", "## Counts by token"]
    for t,ls in groups.items(): lines.append(f"- {t}: {len(ls)}")
    lines += ["", "## Top 20 candidates", "| RVA | score | evidence |", "|---|---:|---|"]
    for x in top: lines.append(f"| {x['function_rva']} | {x['score']} | {len(x['evidence'])} evidence items |")
    lines += ["", "Details and full class/vtable/constructor inventories are in `a2_match_meta_actions.json`; decoded instructions are in `top20_disassembly.md`."]
    (OUT/"REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    (OUT/"DONE.md").write_text(f"Completed static M5/O4 extraction. {len(names)} classes; {len(tables)} vftables; {len(constructors)} constructor records; {len(top)} disassemblies. See REPORT.md.\n",encoding="utf-8")
    print(f"classes={len(names)} vftables={len(tables)} constructors={len(constructors)} candidates={len(ranked)} out={OUT}")

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--selftest",action="store_true"); a=p.parse_args()
    if a.selftest: selftest(); print("selftest: ok"); return 0
    if not M5.is_file() or not O4.is_file() or not cfg.GAME_PLUGIN_DLL.is_file(): p.error("M5/O4 database or DLL missing")
    execute(); return 0
if __name__=="__main__": raise SystemExit(main())

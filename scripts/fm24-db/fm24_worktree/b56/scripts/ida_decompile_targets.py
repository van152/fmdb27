#!/usr/bin/env python3
"""Create transient function boundaries and decompile targets in a workspace IDB."""
from __future__ import annotations
import json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
IDA_HOME=Path(r"<ida-root> Professional 9.4")
os.environ["IDADIR"]=str(IDA_HOME)
sys.path.insert(0,str(IDA_HOME/"idalib"/"python"))
import idapro, ida_auto, ida_bytes, ida_funcs, ida_hexrays, ida_idaapi, ida_ua, idautils, idc
DB=ROOT/"ida"/"editor_merge_v2.i64"
OUT=ROOT/"reports"/"editor_gen"/"lsop_evidence"

def main():
    addrs=[int(x,16) for x in sys.argv[1:]]
    OUT.mkdir(parents=True,exist_ok=True)
    idapro.enable_console_messages(True)
    rc=idapro.open_database(str(DB),False)
    if rc: raise RuntimeError(f"open_database failed {rc}")
    ida_auto.auto_wait()
    out=[]
    for ea in addrs:
        fn=ida_funcs.get_func(ea)
        created=False
        if not fn:
            # Decode a small prefix, then let IDA infer the function body.
            cur=ea
            for _ in range(256):
                size=ida_ua.create_insn(cur)
                if not size: break
                cur += size
            ida_funcs.add_func(ea,ida_idaapi.BADADDR)
            ida_auto.plan_and_wait(ea,ea+0x1000)
            fn=ida_funcs.get_func(ea)
            created=True
        if not fn:
            out.append({"address":hex(ea),"error":"function unavailable"});continue
        try: pseudocode=str(ida_hexrays.decompile(fn.start_ea))
        except Exception as exc: pseudocode=f"DECOMPILE ERROR: {exc!r}"
        asm=[]
        for item in idautils.Heads(fn.start_ea,fn.end_ea):
            if ida_bytes.is_code(ida_bytes.get_flags(item)):
                asm.append({"va":hex(item),"line":idc.generate_disasm_line(item,0) or ""})
        row={"address":hex(ea),"start":hex(fn.start_ea),"end":hex(fn.end_ea),"name":ida_funcs.get_func_name(fn.start_ea),"created_transiently":created,"pseudocode":pseudocode,"disassembly":asm,"xrefs_to":[hex(x.frm) for x in idautils.XrefsTo(fn.start_ea)]}
        out.append(row)
        (OUT/f"target_{ea:x}.c").write_text(pseudocode+"\n",encoding="utf-8")
        print(hex(ea),hex(fn.start_ea),hex(fn.end_ea),ida_funcs.get_func_name(fn.start_ea),"created",created,"pseudocode",len(pseudocode),flush=True)
    (OUT/"target_decomp.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    idapro.close_database(False)
if __name__=="__main__": main()

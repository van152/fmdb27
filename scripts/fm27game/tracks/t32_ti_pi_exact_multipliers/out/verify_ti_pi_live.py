#!/usr/bin/env python3
"""Read-only T32 verifier for FM27 build 26797085.

Only uses the existing T25 Win32 read-only broker and static mmap toolkit.
No debugger, breakpoints, suspend, writes, or process dumps. Writes the required
verify_result.json alongside this script.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from t25_re_toolkit import PluginToolkit
from t25_live_broker import connect_fm, read_u64, valid_ptr, FileLock, LOCK_PATH

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
PID = 29412
EXPECT = {
    "TACTICS_MANAGER": (0x586F940, 0x50369F8),
    "PLAYER_INSTRUCTIONS_MANAGER": (0x587C560, 0x5095750),
}
ROLE_BEG, ROLE_END = 0x587ED58, 0x587ED60
checks = []
def add(name, passed, detail, evidence=None, live=False):
    checks.append({"name":name,"status":"PASS" if passed else "FAIL","detail":detail,
                   "evidence_rva":hex(evidence) if evidence is not None else None,"live":live})

def main():
    meta = {"timestamp":time.strftime("%Y-%m-%d %H:%M:%S"),"requested_pid":PID,
            "scope":"anchor/object validation only; TI/PI multipliers not claimed recovered"}
    tk = PluginToolkit(DLL)
    try:
        add("dll_identity", tk.mm.size()==406938072 and tk.size_of_image==0x1849A000,
            f"file_size={tk.mm.size()} SizeOfImage=0x{tk.size_of_image:X}", 0)
        for label, vt, vf in (("TACTICS_MANAGER",0x50369F8,[0x4C285F0]),
                              ("PLAYER_INSTRUCTIONS_MANAGER",0x5095750,[0x3795110])):
            mangled = ".?AVTACTICS_MANAGER@@" if label=="TACTICS_MANAGER" else ".?AVPLAYER_INSTRUCTIONS_MANAGER@simatchshared@@"
            td, tables = tk.resolve_vtable(mangled, max_vfuncs=16)
            table = next((x for x in tables if int(x["vt_rva"],16)==vt), None)
            got = [int(x,16) for x in table["vfuncs"][:len(vf)]] if table else []
            add("static_vtable_"+label.lower(), bool(table) and got==vf and all(tk.is_exec_rva(x) for x in got),
                f"RTTI={mangled}; td={td}; vt=0x{vt:X}; vfuncs={[hex(x) for x in got]}",vt)
        add("static_instruction_core", tk.is_exec_rva(0x3793740),
            "PLAYER_INSTRUCTIONS_MANAGER secondary-vtable function 0x3793740 is executable; semantics remain only partly resolved",0x3793740)
    finally:
        tk.close()

    live = {"connected":False}
    with FileLock(LOCK_PATH):
        pid, mod, profile, mem = connect_fm(PID)
        try:
            live.update({"connected":True,"pid":pid,"module_base":hex(mod.base),"profile":profile.get("name")})
            meta.update({"pid":pid,"module_base":hex(mod.base),"build":profile.get("name")})
            for label,(rva,expected_vt) in EXPECT.items():
                ptr=read_u64(mem,mod.base+rva) or 0
                actual=read_u64(mem,ptr) if valid_ptr(ptr) else None
                actual_rva=(actual-mod.base) if actual is not None and mod.base<=actual<mod.base+mod.size else None
                ok=valid_ptr(ptr) and actual_rva==expected_vt
                live[label]={"global_rva":hex(rva),"object":hex(ptr),"vtable_rva":hex(actual_rva) if actual_rva is not None else None}
                add("live_"+label.lower(),ok,
                    f"PID={pid}; global=0x{rva:X}; object=0x{ptr:X}; vtable_rva={hex(actual_rva) if actual_rva is not None else None}; expected={hex(expected_vt)}",rva,True)
            beg=read_u64(mem,mod.base+ROLE_BEG) or 0
            end=read_u64(mem,mod.base+ROLE_END) or 0
            count=(end-beg)//0x58 if valid_ptr(beg) and valid_ptr(end) and end>=beg and (end-beg)%0x58==0 else -1
            live["role_registry"]={"begin":hex(beg),"end":hex(end),"byte_size":end-beg if count>=0 else None,"entry_size":0x58,"entry_count":count}
            add("live_role_registry_bounds",0<count<=2000,
                f"begin=0x{beg:X}; end=0x{end:X}; entry_size=0x58; count={count}",ROLE_BEG,True)
            raw_date=mem.read_bytes(mod.base+0x58268E0,4)
            date=int.from_bytes(raw_date,"little") if raw_date and len(raw_date)==4 else None
            live["save_date_raw"]=hex(date) if date is not None else None
            add("live_save_date_read",date==0x07EB0131,
                f"raw={hex(date) if date is not None else None} (expected prompt snapshot 0x07EB0131)",0x58268E0,True)
        finally:
            mem.close()
    passed=sum(c["status"]=="PASS" for c in checks)
    result={"all_pass":passed==len(checks),"meta":meta,"live_evidence":live,"checks":checks,
            "summary":{"total":len(checks),"passed":passed,"failed":len(checks)-passed}}
    (OUT/"verify_result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
    return 0 if result["all_pass"] else 1
if __name__=="__main__": raise SystemExit(main())

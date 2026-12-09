#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-02: 实机只读字段偏移探针（验证声望/CA/PA/团队指针）。"""
from __future__ import annotations
import json, struct, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        out = {"pid": pid, "base": hex(base)}
        try:
            # players
            rva = int(prof["arrays"]["players"]); beg, end = struct.unpack("<QQ", mem.read_bytes(base+rva,16))
            cnt = (end-beg)//8
            ptrs = struct.unpack(f"<{cnt}Q", mem.read_bytes(beg, cnt*8))
            samples = []
            for i in [0,1,2,100,1000,5000,10000,20000,30000,cnt-1]:
                p = ptrs[i]
                if not valid_ptr(p): continue
                raw = mem.read_bytes(p, 0x300)
                vt = struct.unpack_from("<Q", raw, 0)[0]
                rec = {"i": i, "vt": hex(vt-base if base<=vt<base+mod.size else 0),
                       "home": struct.unpack_from("<H",raw,0x25E)[0],
                       "cur": struct.unpack_from("<H",raw,0x260)[0],
                       "world": struct.unpack_from("<H",raw,0x262)[0],
                       "ca": struct.unpack_from("<h",raw,0x264)[0],
                       "pa": struct.unpack_from("<h",raw,0x266)[0],
                       "value": struct.unpack_from("<i",raw,0x234)[0],
                       "team": hex(struct.unpack_from("<Q",raw,0x130)[0]),
                       "uid": struct.unpack_from("<I",raw,0x08)[0]}
                samples.append(rec)
            out["players"] = samples
            # clubs
            rva = int(prof["arrays"]["clubs"]); cb,ce = struct.unpack("<QQ", mem.read_bytes(base+rva,16))
            cc = (ce-cb)//8
            cptrs = struct.unpack(f"<{cc}Q", mem.read_bytes(cb, cc*8))
            cs=[]
            for i in [0,1,2,100,1000,10000,cc-1]:
                p=cptrs[i]
                if not valid_ptr(p): continue
                raw=mem.read_bytes(p,0x200)
                rec={"i":i,"uid":struct.unpack_from("<I",raw,0x0C)[0],
                     "p18":hex(struct.unpack_from("<Q",raw,0x18)[0]),
                     "p30":hex(struct.unpack_from("<Q",raw,0x30)[0]),
                     "vt":hex((struct.unpack_from("<Q",raw,0)[0])-base)}
                q=struct.unpack_from("<Q",raw,0x18)[0]
                if valid_ptr(q):
                    qd=mem.read_bytes(q,0x40)
                    rec["q18_0"]=hex(struct.unpack_from("<Q",qd,0)[0])
                    rec["q18_8"]=hex(struct.unpack_from("<Q",qd,8)[0])
                    t=struct.unpack_from("<Q",qd,0)[0]
                    if valid_ptr(t):
                        td=mem.read_bytes(t,0x100)
                        rec["team_rep_a8"]=struct.unpack_from("<H",td,0xA8)[0]
                cs.append(rec)
            out["clubs"]=cs
            print(json.dumps(out, indent=2))
        finally:
            mem.close()
if __name__=="__main__": main()

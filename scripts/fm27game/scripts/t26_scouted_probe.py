#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读：解析 SCOUTED_PERSON 池 chunk，并在球员对象中寻找指向其球探记录的指针。"""
from __future__ import annotations
import json, struct, sys
from pathlib import Path
HERE=Path(__file__).parent
sys.path.insert(0,str(HERE))
from t25_live_broker import FileLock, connect_fm, LOCK_PATH, valid_ptr  # noqa: E402

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base=mod.base
        out={}
        try:
            rva=0x5887D58
            raw=mem.read_bytes(base+rva,0x60)
            chunk=struct.unpack_from('<Q',raw,0x30)[0]
            out['pool_chunk']=hex(chunk)
            ch=mem.read_bytes(chunk,0x80)
            out['chunk_head_hex']=ch.hex()
            out['chunk_qwords']=[hex(struct.unpack_from('<Q',ch,o)[0]) for o in range(0,0x80,8)]
            # 读 chunk 指向的数据区
            q0=struct.unpack_from('<Q',ch,0)[0]
            if valid_ptr(q0):
                out['q0_data']=mem.read_bytes(q0,0x40).hex()
            # players -> 指向 chunk 附近的指针
            ar=int(prof['arrays']['players']); beg,end=struct.unpack('<QQ',mem.read_bytes(base+ar,16))
            n=(end-beg)//8
            ptrs=struct.unpack(f'<{n}Q',mem.read_bytes(beg,n*8))
            lo=chunk; hi=chunk+0x400000
            found=[]
            for i in [0,1,100,1000,5000,10000,20000,30000]:
                p=ptrs[i]
                if not valid_ptr(p): continue
                pr=mem.read_bytes(p,0x4C0)
                offs=[]
                for o in range(0,0x4C0-7,8):
                    v=struct.unpack_from('<Q',pr,o)[0]
                    if lo<=v<hi:
                        offs.append((hex(o),hex(v)))
                if offs:
                    found.append({'player_idx':i,'ptrs':offs[:12]})
            out['player_to_scoutpool']=found
            print(json.dumps(out,indent=2))
        finally: mem.close()
if __name__=='__main__': main()

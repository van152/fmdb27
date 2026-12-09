#!/usr/bin/env python3
"""T29 deeper live decode: WEATHER + STADIUM object field distributions (read-only, PID 2436)."""
import sys, struct, json
from pathlib import Path
from collections import Counter
FM27 = Path(r"<fm27game>")
sys.path.insert(0, str(FM27 / "scripts"))
from t25_live_broker import FileLock, LOCK_PATH, connect_fm

WEATHER_CHUNK=0xB136F9D180; WEATHER_SS=136; WEATHER_USED=398
STADIUM_CHUNK=0x24172470040; STADIUM_SS=192; STADIUM_USED=18396

def get(mem,addr,fmt):
    b=mem.read_bytes(addr,struct.calcsize(fmt))
    return struct.unpack(fmt,b)[0] if b and len(b)==struct.calcsize(fmt) else None

def main():
    with FileLock(LOCK_PATH):
        pid,mod,prof,mem=connect_fm(2436); base=mod.base
        print("base",hex(base))

        # ---------- WEATHER ----------
        print("\n===== WEATHER objects (first 25) =====")
        wfields=Counter()
        for i in range(25):
            a=WEATHER_CHUNK+i*WEATHER_SS
            raw=mem.read_bytes(a,WEATHER_SS)
            if not raw: continue
            row={}
            # f32 at each 4-byte offset 0..132
            for off in range(0,WEATHER_SS,4):
                f=struct.unpack_from('<f',raw,off)[0]
                u=struct.unpack_from('<I',raw,off)[0]
                if abs(f)<1e6 and (f!=0 or u!=0):
                    row[off]=round(f,4)
            print(f"w{i} @{hex(a)}:",row)

        # ---------- STADIUM ----------
        print("\n===== STADIUM objects scan for pitch fields =====")
        len_hits=[]; wid_hits=[]; cond_hits=[]; type_hits=[]
        sample_objs=[]
        for i in range(min(STADIUM_USED,4000)):
            a=STADIUM_CHUNK+i*STADIUM_SS
            raw=mem.read_bytes(a,STADIUM_SS)
            if not raw: continue
            # capacity @0x7C check for sanity
            cap=get(mem,a+0x7C,'<I')
            if not (0<cap<200000): continue
            # f32 length [90,115]
            for off in range(0,STADIUM_SS-4,4):
                f=struct.unpack_from('<f',raw,off)[0]
                if 90.0<f<115.0:
                    len_hits.append({"i":i,"off":hex(off),"f":round(f,2),"cap":cap})
                if 60.0<f<75.0:
                    wid_hits.append({"i":i,"off":hex(off),"f":round(f,2),"cap":cap})
            # u8 condition 1..20
            for off in range(STADIUM_SS):
                b=raw[off]
                if 1<=b<=20:
                    cond_hits.append({"i":i,"off":hex(off),"u8":b,"cap":cap})
            if len(sample_objs)<3:
                sample_objs.append({"i":i,"addr":hex(a),"cap":cap,
                    "hex0x40":raw[0x40:0x60].hex(),"hex0x60":raw[0x60:0x80].hex(),
                    "hex0x80":raw[0x80:0xA0].hex()})
        print("LENGTH f32 hits:",json.dumps(len_hits[:30]))
        print("WIDTH f32 hits:",json.dumps(wid_hits[:30]))
        print("COND u8 hits (first 40):",json.dumps(cond_hits[:40]))
        print("sample objs:",json.dumps(sample_objs,indent=1)[:3000])
        mem.close()

if __name__=="__main__":
    main()

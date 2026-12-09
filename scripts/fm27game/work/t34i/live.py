import sys, json, struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, read_u64, read_u32, valid_ptr, FileLock, LOCK_PATH
PID=29412
def main():
    with FileLock(LOCK_PATH):
        pid,mod,prof,mem=connect_fm(PID)
        base=mod.base
        def rd(rva,n): return mem.read_bytes(base+rva,n)
        print("date", hex(read_u32(mem, base+0x58268E0) or 0))
        for name,rva in [("NATION",0x587A8C8),("NATIONAL_TEAM",0x587B640),("INTERNATIONAL_PLAYER_DATA",0x5882620)]:
            raw=rd(rva,0x100)
            print(name, rva, raw[:0x60].hex())
        mem.close()
main()

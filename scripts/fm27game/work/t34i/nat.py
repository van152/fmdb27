import sys, struct, json
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, read_u64, read_u32, valid_ptr, FileLock, LOCK_PATH
PID=29412
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(PID); base=mod.base
    def q(rva): return read_u64(mem, base+rva)
    def u32(rva): return read_u32(mem, base+rva)
    def rd(rva,n): return mem.read_bytes(base+rva,n)
    for label,rva in [("NATION",0x587A8C8),("NATIONAL_TEAM",0x587B640),("INTERNATIONAL_PLAYER_DATA",0x5882620)]:
        ctrl=rd(rva,0x60)
        chunk=struct.unpack_from("<Q",ctrl,0)[0]
        size=struct.unpack_from("<I",ctrl,8)[0]
        packed=struct.unpack_from("<Q",ctrl,0x38)[0]
        slot=packed & 0xffffffff; cap=packed>>32
        usedp=struct.unpack_from("<Q",ctrl,0x48)[0]
        print(label,"chunk",hex(chunk),"size",hex(size),"slot",slot,"cap",cap,"usedptr",hex(usedp))
        # read first few slots
        n=min(cap,6)
        raw=mem.read_bytes(chunk, slot*n) if chunk else b""
        if raw:
            for i in range(min(4,n)):
                print("  slot",i, raw[i*slot:(i+1)*slot][:64].hex())
    mem.close()

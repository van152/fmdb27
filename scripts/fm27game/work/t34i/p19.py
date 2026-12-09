import sys,struct
sys.path.insert(0,r"<fm27game>/scripts")
from t25_live_broker import connect_fm, FileLock, LOCK_PATH
from t25_re_toolkit import PluginToolkit
tk=PluginToolkit(); rtti=tk.rtti_name if hasattr(tk,'rtti_name') else None
def u64(b,o): return struct.unpack_from("<Q",b,o)[0]
with FileLock(LOCK_PATH):
    pid,mod,prof,mem=connect_fm(29412); base=mod.base
    def Q(va):
        b=mem.read_bytes(va,8); return struct.unpack("<Q",b)[0] if b else 0
    beg=Q(base+0x587B960)
    t=Q(beg)
    raw=mem.read_bytes(t,0x898)
    print("container",hex(t),"vt",hex(u64(raw,0)))
    for off in range(0,0x200,8):
        v=u64(raw,off)
        if 0x10000000000 < v < 0x900000000000:
            print("  +%#05x" % off, hex(v))
    mem.close()

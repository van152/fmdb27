import sys, json, struct, re
from collections import defaultdict
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
import capstone

tk = PluginToolkit()
funcs = ['0x1081610','0x10b8a20','0x1c10a10','0x1e33c30','0x1fb13a0','0x1fb3e10','0x26a0690','0x293a7c0','0x2941be0','0x2f1bd60','0x2f1f1a0','0x2f33a40','0x2f34da0','0x2f4b410','0x30f5ae0','0x328fb20','0x32e6570','0x37b4910','0x386a5e0','0x3a91ae0','0x3f21f10','0x3f22500','0x3f24f40','0x3f35420','0x3f852c0','0x4120350','0x41232f0','0x43fb4d0','0x4544b80','0x4c1960','0x559860','0x6f47b0','0xc20090','0xc21010','0xc2cd90','0xc47690','0xc5d6a0','0xc80b30','0xe0b620','0xe0cb30','0xe11f10','0xe9e420','0xeaac10']
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail=True
rows=[]
for f in funcs:
    rva=int(f,16)
    fn=tk.find_func(rva)
    size=fn[1]-fn[0]
    code=tk.read_rva(fn[0], min(size, 0x12000))
    fl=0; consts=set(); fields=set()
    for ins in md.disasm(code, tk.image_base+fn[0]):
        if any(x in ins.mnemonic for x in ("ss","sd","cvt","div","mul")): fl+=1
        if "rip" in ins.op_str:
            m=re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
            if m:
                s=1 if m.group(1)=="+" else -1
                trva=(ins.address+ins.size+s*int(m.group(2),16))-tk.image_base
                ann=tk.annotate_rip(trva)
                if "f32=" in ann or "f64=" in ann: consts.add(ann.split()[1] if len(ann.split())>1 else ann)
        m2=re.search(r"\[(\w+)\s*\+\s*0x([0-9a-fA-F]+)\]", ins.op_str)
        if m2:
            d=int(m2.group(2),16)
            if d in (0x60,0x30,0x3f,0x18f,0xf8,0x19,0x26c,0x25c,0x25a,0x120,0x128): fields.add(hex(d))
    rows.append(dict(func=hex(fn[0]),size=hex(size),fl=fl,nconst=len(consts),consts=sorted(consts)[:8],fields=sorted(fields)))
rows.sort(key=lambda r:-r['fl'])
for r in rows[:25]:
    print(r['func'], r['size'], 'fl=',r['fl'], 'flds=',r['fields'], r['consts'][:6])
tk.close()

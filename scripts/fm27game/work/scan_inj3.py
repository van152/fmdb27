import sys, struct, re
from collections import defaultdict
sys.path.insert(0, 'scripts')
from t25_re_toolkit import PluginToolkit
import capstone
tk = PluginToolkit()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail=True
cand = defaultdict(set)
for s in tk.secs:
    if not (s["chars"] & 0x20000000) or s["rsz"]==0: continue
    buf = tk.mm[s["rp"]:s["rp"]+s["rsz"]]; base=s["va"]; n=len(buf)
    for i in range(n-12):
        # mov word ptr [reg + 0x28], ...
        if buf[i:i+2] == b'\x66\xc7':
            m=buf[i+2]; mod=m>>6; rm=m&7
            if rm==4 or mod==0: continue
            d = struct.unpack_from('<b',buf,i+3)[0] if mod==1 else struct.unpack_from('<i',buf,i+3)[0]
            if d in (0x28,0x2a):
                fn=tk.find_func(base+i)
                if fn: cand[fn[0]].add(('W',hex(d)))
rows=[]
for f,o in cand.items():
    if o != {('W',hex(0x28)),('W',hex(0x2a))}: continue
    fn=tk.find_func(f); size=fn[1]-fn[0]
    code=tk.read_rva(fn[0], min(size,0x20000))
    fl=0; consts=set(); disp=set()
    for ins in md.disasm(code, tk.image_base+fn[0]):
        if any(x in ins.mnemonic for x in ("ss","sd","cvt")): fl+=1
        if "rip" in ins.op_str:
            m=re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
            if m:
                sgn=1 if m.group(1)=="+" else -1
                trva=(ins.address+ins.size+sgn*int(m.group(2),16))-tk.image_base
                ann=tk.annotate_rip(trva)
                if "f32=" in ann or "f64=" in ann: consts.add(ann)
        for m2 in re.finditer(r"\[\w+\s*\+\s*0x([0-9a-fA-F]+)\]", ins.op_str):
            disp.add(hex(int(m2.group(1),16)))
    rows.append((fl, fn[0], size, sorted(consts)[:10], sorted(disp & {'0x60','0x30','0x3f','0x18f','0xf8','0x120'})))
rows.sort(key=lambda r:-r[0])
print('funcs writing both 0x28 and 0x2a:', len(rows))
for fl,f,size,c,dd in rows[:20]:
    print(hex(f), hex(size), 'fl=',fl, dd, c)
tk.close()

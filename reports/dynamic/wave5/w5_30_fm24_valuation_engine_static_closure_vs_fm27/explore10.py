import pefile, struct, bisect, collections, re, json
import numpy as np
import capstone as cs
from pathlib import Path
import os
ROOT=Path(os.environ.get("FM_DYNAMIC_ROOT", ".")); OUT=Path(__file__).resolve().parent
md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

def load(path):
    pe=pefile.PE(path, fast_load=True)
    secs={}
    for s in pe.sections: secs[s.Name.rstrip(b'\x00').decode()]=(s.VirtualAddress,s.PointerToRawData,s.SizeOfRawData)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data): funcs[a]=b
    return pe,secs,funcs

pe24,secs24,funcs24=load(ROOT/r'bin\fm24\fm.exe')
pe27,secs27,funcs27=load(ROOT/r'bin\game_plugin.dll')

def dis(pe,rva,end):
    return list(md.disasm(pe.get_data(rva,end-rva),rva))

def rip_t(insn):
    m=re.search(r'rip \+ (0x[0-9a-f]+)',insn.op_str)
    if m: return insn.address+insn.size+int(m.group(1),16)
    m=re.search(r'rip - (0x[0-9a-f]+)',insn.op_str)
    if m: return insn.address+insn.size-int(m.group(1),16)
    return None

# 1) FM24 8520 table access segment: print insns 0x21AD000..0x21AD2D0
print("=== FM24 8520 segment 21AD000..21AD2D0 (float/mov/lea/cmp lines) ===")
ins=dis(pe24,0x21ACE00,0x21AD2D0)
for i in ins:
    if i.address>=0x21AD000 and (i.mnemonic in ('movss','movsd','mulss','mulsd','addss','divss','maxss','lea','cmp','test') or 'rip' in i.op_str):
        t=rip_t(i)
        extra=''
        if t and i.mnemonic in ('movss','movsd','mulss','mulsd','addss','divss','maxss'):
            try:
                v=struct.unpack('<d',pe24.get_data(t,8))[0] if ('sd' in i.mnemonic and 'ss' not in i.mnemonic) else struct.unpack('<f',pe24.get_data(t,4))[0]
                extra=f'  ; ->{hex(t)}={v!r}'
            except Exception: pass
        print(f"{i.address:#x} {i.mnemonic:<8} {i.op_str}{extra}")

# 2) FM24 6290 key lines
print("\n=== FM24 6290 key lines ===")
ins=dis(pe24,0x21AA9D0,0x21AAC91)
for i in ins:
    if any(s in i.op_str for s in ['0x39','0x328','0x1fe','rip','0x198','0x3d8','0x400']) or i.mnemonic=='lea':
        t=rip_t(i)
        print(f"{i.address:#x} {i.mnemonic:<8} {i.op_str}"+(f' ;->{hex(t)}' if t else ''))

# 3) FM24 6560 thresholds
print("\n=== FM24 6560 cmp imm lines (1b57-1b59, 257, 1c1, 42c1d80) ===")
ins=dis(pe24,0x21AACA0,0x21AB0B7)
for i in ins:
    if any(s in i.op_str for s in ['0x1b59','0x1b58','0x1b57','0x257','0x1c1','0x42c1d80','0x76c']):
        print(f"{i.address:#x} {i.mnemonic:<8} {i.op_str}")

# 4) FM24 81D0 key lines
print("\n=== FM24 81D0 key lines ===")
ins=dis(pe24,0x21ACB10,0x21ACDF1)
for i in ins:
    if any(s in i.op_str for s in ['0x800e','0x10014','0x1e0','0x1ec','0x10]','0x11e1a300']):
        print(f"{i.address:#x} {i.mnemonic:<8} {i.op_str}")

# 5) FM24 4460 jump table full 44 + dispatch line
print("\n=== FM24 4460 jump table @21C6000 ===")
tbl=struct.unpack('<44i',pe24.get_data(0x21C6000,176))
print(tbl)
print('distinct targets:',[(i,hex(0x21C6000+v)) for i,v in enumerate(tbl) if v!=tbl[1]])
print('FM27 tbl distinct:')
tbl27=struct.unpack('<44i',pe27.get_data(0x4E8BE44,176))
print([(i,hex(0x4E8BE44+v)) for i,v in enumerate(tbl27) if v!=tbl27[1]])
ins=dis(pe24,0x21C53E0,0x21C60B0)
for i in ins:
    if '21c6000' in i.op_str or (i.mnemonic=='lea' and rip_t(i)==0x21C6000):
        print('4460 lea',hex(i.address),i.op_str,'->',hex(rip_t(i)))
    if i.mnemonic=='jmp' and 'rax' in i.op_str:
        print('4460 jmp rax at',hex(i.address))

# 6) FM27 7620 jump targets decode
print("\n=== FM27 7620 jump table targets ===")
base=0x4E8BD20
for idx,v in enumerate(struct.unpack('<9i',pe27.get_data(base,36))):
    print(idx,hex(base+v))
print("=== FM24 7620 jump table targets ===")
base=0x21AC5A8
for idx,v in enumerate(struct.unpack('<9i',pe24.get_data(base,36))):
    print(idx,hex(base+v))

# 7) descriptor pointer from pool records qword+8
print("\n=== FM24 pool descriptor pointers ===")
capdir=ROOT/r'captures\wave4_fm24'
for pool in ['fm24_pool1_t0','fm24_pool0_t0','fm24_pool2_t0']:
    meta=json.loads((capdir/f'{pool}.json').read_text())
    blob=(capdir/f'{pool}.bin').read_bytes()
    descs=collections.Counter()
    vals=[]
    for r in meta['records'][:3000]:
        raw=blob[r['bin_offset']:r['bin_offset']+1024]
        if len(raw)<1024: continue
        dp=struct.unpack_from('<Q',raw,8)[0]-0x140000000
        descs[dp]+=1
        vals.append(struct.unpack_from('<i',raw,0x1D0)[0])
    vals=np.array(vals)
    print(pool,'desc RVA top:',[(hex(k),v) for k,v in descs.most_common(6)],'value -1:',int((vals==-1).sum()),'0:',int((vals==0).sum()),'300M:',int((vals==300000000).sum()),'ordinary:',int(((vals>0)&(vals<300000000)).sum()))
    for d,_ in descs.most_common(4):
        try:
            print(f"  desc {hex(d)} bytes {pe24.get_data(d,24).hex()} int32s {struct.unpack('<6i',pe24.get_data(d,24))}")
        except Exception as e:
            print('  desc read fail',e)

# 8) t1 matched by ptr pool1
print("\n=== FM24 pool1 t0->t1 by ptr ===")
def load_pool(name):
    meta=json.loads((capdir/f'{name}.json').read_text())
    blob=(capdir/f'{name}.bin').read_bytes()
    d={}
    for r in meta['records']:
        raw=blob[r['bin_offset']:r['bin_offset']+1024]
        if len(raw)<1024: continue
        d[r['ptr']]=(struct.unpack_from('<i',raw,0x1D0)[0],struct.unpack_from('<h',raw,0x200)[0],struct.unpack_from('<h',raw,0x202)[0])
    return d
t0=load_pool('fm24_pool1_t0'); t1=load_pool('fm24_pool1_t1')
common=set(t0)&set(t1)
print('common ptrs',len(common),'t0 n',len(t0),'t1 n',len(t1))
chg=sum(1 for p in common if t0[p][0]!=t1[p][0])
print('value changed',chg,'up',sum(1 for p in common if t1[p][0]>t0[p][0]),'down',sum(1 for p in common if t1[p][0]<t0[p][0]))
for state,name in [(-1,'-1'),(0,'0'),(300000000,'300M')]:
    print(f' t1 {name}:',sum(1 for p in t1 if t1[p][0]==state))

# 9) -1 writer search: bytes for mov [reg+0x1D0],-1 pattern disp32=0x1D0 followed by FF FF FF FF within next 2 bytes
print("\n=== FM24 mov [reg+0x1D0],-1 raw pattern ===")
data24=open(ROOT/r'bin\fm24\fm.exe','rb').read()
code_va,code_raw,code_sz=secs24['.sdata']
code=data24[code_raw:code_raw+code_sz]
pat=struct.pack('<I',0x1D0)+b'\xff\xff\xff\xff'
idx=[]; s=0
while True:
    j=code.find(pat,s)
    if j<0: break
    idx.append(code_va+j); s=j+1
print('hits disp+imm-1 adjacent:',[hex(x) for x in idx])
for r in idx:
    # containing func
    starts=sorted(funcs24); ii=bisect.bisect_right(starts,r)-1
    print(hex(r),'func',hex(starts[ii]) if ii>=0 else None)
    # disasm around -10 bytes try alignments: disasm from func start find insn covering r
    if ii>=0:
        f=starts[ii]
        for insn in md.disasm(pe24.get_data(f,funcs24[f]-f),f):
            if insn.address<=r<insn.address+insn.size:
                print('  insn:',hex(insn.address),insn.mnemonic,insn.op_str, insn.bytes.hex())
                break

# FM27 -1 writer pattern for reference (0x234)
pat27=struct.pack('<I',0x234)+b'\xff\xff\xff\xff'
code27_va,code27_raw,code27_sz=secs27['.xtext']
data27=open(ROOT/r'bin\game_plugin.dll','rb').read()
code27=data27[code27_raw:code27_raw+code27_sz]
idx=[]; s=0
while True:
    j=code27.find(pat27,s)
    if j<0: break
    idx.append(code27_va+j); s=j+1
print('FM27 hits disp0x234+imm-1:',[hex(x) for x in idx[:20]],'count',len(idx))

# 10) base entry globals RIP targets FM24 (first cmps at 219763C,2197645) and A690 globals
print("\n=== FM24 base/A690 global cmp targets ===")
for pe_,rva in [(pe24,0x219763C),(pe24,0x2197645),(pe24,0x21976A0)]:
    ins=list(md.disasm(pe_.get_data(rva,16),rva))
    if ins: print(hex(rva),ins[0].mnemonic,ins[0].op_str,'->',hex(rip_t(ins[0])) if rip_t(ins[0]) else None, 'sec', [n for n,(va,_,sz) in secs24.items() if va<=rip_t(ins[0])<va+sz] if rip_t(ins[0]) else None)
for rva in [0x21BC681,0x21BC68E,0x21BC720,0x21BC72D]:
    ins=list(md.disasm(pe24.get_data(rva,16),rva))
    if ins: print(hex(rva),ins[0].mnemonic,ins[0].op_str,'->',hex(rip_t(ins[0])) if rip_t(ins[0]) else None)

# 11) 21A5F80 cache helper raw
print("\n=== FM24 21A5F80 raw first 40 insns ===")
for insn in list(md.disasm(pe24.get_data(0x21A5F80,0x200),0x21A5F80))[:40]:
    print(hex(insn.address),insn.mnemonic,insn.op_str)
print("containing pdata:", [hex(s) for s in sorted(funcs24) if s<=0x21A5F80<funcs24[s]])

# 12) 212FD60 resolver
print("\n=== FM24 212FD60 resolver ===")
for insn in dis(pe24,0x212FD60,0x212FE3E):
    print(hex(insn.address),insn.mnemonic,insn.op_str)

# 13) 21ACA20 and 21AC860 full (S9 candidates)
for label,rva in [('21ACA20',0x21ACA20),('21AC860',0x21AC860)]:
    end=funcs24[rva]
    print(f"\n=== FM24 {label} {hex(rva)}..{hex(end)} full ===")
    for insn in dis(pe24,rva,end):
        print(f"{insn.address:#x} {insn.mnemonic:<8} {insn.op_str}")

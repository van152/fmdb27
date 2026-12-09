import pefile, struct, bisect, collections, re, capstone as cs

def load(path):
    pe=pefile.PE(path, fast_load=True)
    secs={}
    for s in pe.sections:
        secs[s.Name.rstrip(b'\x00').decode()]=(s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData)
    exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    exc_data=pe.get_data(exc.VirtualAddress, exc.Size)
    funcs={}
    for a,b,u in struct.iter_unpack('<III', exc_data):
        funcs[a]=b
    return pe,secs,funcs

md=cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_64)

def dis(pe,rva,n=120):
    data=pe.get_data(rva, 0x2000)
    ins=list(md.disasm(data,rva))
    return ins[:n]

for label,path,rva in [('FM24main?','bin/fm24/fm.exe',0x21953E0),('FM27main','bin/game_plugin.dll',0x166E970),
                      ('FM24base?','bin/fm24/fm.exe',0x2197620),('FM27base','bin/game_plugin.dll',0x16721F0),
                      ('FM24rep?','bin/fm24/fm.exe',0x21AA640),('FM27rep','bin/game_plugin.dll',0x1685FB0)]:
    pe,secs,funcs=load(path)
    print(f"\n===== {label} {hex(rva)} first 90 =====")
    for insn in dis(pe,rva,90):
        print(f"{insn.address:#x}  {insn.bytes.hex():<22} {insn.mnemonic:<8} {insn.op_str}")

# sequential pdata starts in FM24 region 0x21AA640 .. 0x21B2000
pe,secs,funcs=load(r'bin\fm24\fm.exe')
starts=sorted(funcs)
print("\n===== FM24 starts 0x21AA000..0x21B4000 =====")
for s in starts:
    if 0x21AA000 <= s < 0x21B4000:
        print(hex(s),'size',hex(funcs[s]-s))
print("\n===== FM24 starts 0x2194000..0x2199000 =====")
for s in starts:
    if 0x2194000 <= s < 0x2199000:
        print(hex(s),'size',hex(funcs[s]-s))
print("\n===== FM27 starts 0x1685000..0x168A000 =====")
pe27,secs27,funcs27=load(r'bin\game_plugin.dll')
for s in sorted(funcs27):
    if 0x1685000 <= s < 0x168A000:
        print(hex(s),'size',hex(funcs27[s]-s))

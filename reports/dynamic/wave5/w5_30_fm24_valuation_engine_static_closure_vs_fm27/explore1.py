import struct, pefile, os, collections, re

def rva_of(pe, foff):
    for s in pe.sections:
        if s.PointerToRawData <= foff < s.PointerToRawData+s.SizeOfRawData:
            return s.VirtualAddress + (foff - s.PointerToRawData), s.Name.rstrip(b'\x00').decode()
    return None,None

def foff_of(pe, rva):
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress+max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress), s.Name.rstrip(b'\x00').decode()
    return None,None

fm24_path=r'bin\fm24\fm.exe'
fm27_path=r'bin\game_plugin.dll'
pe24=pefile.PE(fm24_path, fast_load=True)
pe27=pefile.PE(fm27_path, fast_load=True)
data24=open(fm24_path,'rb').read()
data27=open(fm27_path,'rb').read()

rep=[10,100,1000,5000,10000,30000,50000,100000,200000,300000,400000,500000,1000000,5000000,15000000,30000000,50000000,70000000,85000000,95000000,100000000]
pat=b''.join(struct.pack('<i',x) for x in rep)
for label,data,pe in [('FM24',data24,pe24),('FM27',data27,pe27)]:
    i=data.find(pat)
    rva,sec=rva_of(pe,i)
    print(label,'rep21 file',hex(i),'RVA',hex(rva),sec)
    print(' ctx int32 -4..+24', struct.unpack_from('<29i', data, i-16))

# Search immediate 0x11E1A300 =300M as little endian bytes in code: patterns cmp eax, imm etc not just raw?
# Scan for byte sequence of imm32 LE
for imm_name,imm in [('300M',300_000_000),('120M',120_000_000),('90M',90_000_000),('60M',60_000_000),('65M',65_000_000)]:
    b=struct.pack('<I',imm)
    for label,data,pe in [('FM24',data24,pe24),('FM27',data27,pe27)]:
        idx=[]; s=0
        while True:
            j=data.find(b,s)
            if j<0: break
            idx.append(j); s=j+1
            if len(idx)>5000: break
        # translate to RVA
        rvas=[rva_of(pe,x)[0] for x in idx[:10]]
        print(imm_name, hex(imm), label, 'count raw imm bytes', len(idx), 'first RVA', [hex(x) if x else None for x in rvas])

# Category table bytes (10,9,8,7,7,7,6,6,5,4,4,4,3,2,8,7,7,7,7,7,5,1)
cat=bytes([10,9,8,7,7,7,6,6,5,4,4,4,3,2,8,7,7,7,7,7,5,1])
for label,data,pe in [('FM24',data24,pe24),('FM27',data27,pe27)]:
    idx=[]; s=0
    while True:
        j=data.find(cat,s)
        if j<0: break
        idx.append(j); s=j+1
    print(label,'cat table bytes', [(hex(x), hex(rva_of(pe,x)[0]) if rva_of(pe,x)[0] else None, rva_of(pe,x)[1]) for x in idx])

# Also as paired? FM27 cat table @0x4E8B6C4 per W5-25. Check bytes there.
print('FM27 cat at expected RVA:')
fo,_=foff_of(pe27,0x4E8B6C4)
print(hex(fo), list(data27[fo:fo+32]))

# Search float tables from FM27 W5-25 known: A@0x4DFF158 etc in FM24 by value pattern (float pairs)
def fpat(vals):
    return b''.join(struct.pack('<f',x) for x in vals)
tables={
 '1688520_A [1.0,1.2]':[1.0,1.2],
 '1688520_B [0.9,1.1]':[0.9,1.1],
 '1688520_C [1.1,1.3]':[1.1,1.3],
 '1688520_D [1.05,1.25]':[1.05,1.25],
 '1687620_add2 [-0.1x4,-0.2,-0.3,-0.3,-0.35]':[-0.1,-0.1,-0.1,-0.1,-0.2,-0.3,-0.3,-0.35],
 '1687620_add3 [+0.1x4,None,-0.1,-0.1,-0.2] partial':[0.1,0.1,0.1,0.1],
 '4DFF080 cat factor [0.95,1.0,1.03,0,1.03,1.02]':[0.95,1.0,1.03,0.0,1.03,1.02],
 '4E8B660 rate [0.75,0.5,0.25,2,2,2.5,3]':[0.75,0.5,0.25,2.0,2.0,2.5,3.0],
 '1686290 jump [27,0,0,27,27,28] int32':None,
}
for name,vals in tables.items():
    if vals is None:
        b=b''.join(struct.pack('<i',x) for x in [27,0,0,27,27,28])
    else:
        b=fpat(vals)
    for label,data,pe in [('FM24',data24,pe24),('FM27',data27,pe27)]:
        idx=[]; s=0
        while True:
            j=data.find(b,s)
            if j<0: break
            idx.append(j); s=j+1
            if len(idx)>20: break
        rvas=[(hex(x), hex(rva_of(pe,x)[0]) if rva_of(pe,x)[0] else None) for x in idx[:10]]
        print(name, label, len(idx), rvas)

# League IDs
for imm_name,imm in [('AUS_MEN_FM27',0x1FBC1),('AUS_WOMEN_FM27',0x77378F8F),('AUS_NATION',0x59B)]:
    b=struct.pack('<I',imm)
    for label,data,pe in [('FM24',data24,pe24),('FM27',data27,pe27)]:
        cnt=data.count(b)
        print('ID',imm_name,hex(imm),label,'raw count',cnt)

print('done')

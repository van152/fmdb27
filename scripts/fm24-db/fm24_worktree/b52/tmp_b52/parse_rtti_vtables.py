import pefile, struct, collections, json
from pathlib import Path
PE_PATH=Path('input/editor.exe'); raw=PE_PATH.read_bytes(); pe=pefile.PE(str(PE_PATH),fast_load=True); base=pe.OPTIONAL_HEADER.ImageBase
sections=[]
for s in pe.sections:
    sections.append({'name':s.Name.rstrip(b'\0').decode('latin1'),'start':base+s.VirtualAddress,'end':base+s.VirtualAddress+max(s.Misc_VirtualSize,s.SizeOfRawData),'raw':s.PointerToRawData,'size':s.SizeOfRawData,'flags':s.Characteristics})
def offset(va):
    for s in sections:
        if s['start']<=va<s['start']+s['size']:
            return s['raw']+va-s['start']
    return None
def read(va,n):
    o=offset(va); return raw[o:o+n] if o is not None else b''
def qword(va):
    b=read(va,8); return struct.unpack('<Q',b)[0] if len(b)==8 else None
execs=[(s['start'],s['start']+s['size'],s['name']) for s in sections if s['flags']&0x20000000]
# RUNTIME_FUNCTION starts: 3 x u32 entries in exception directory.
pe.parse_data_directories(directories=[3]); exc=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
unwind=set()
if exc.VirtualAddress and exc.Size:
    data=pe.get_data(exc.VirtualAddress,exc.Size)
    for begin,end,info in struct.iter_unpack('<III',data): unwind.add(base+begin)
print('unwind entries',len(unwind),'exec sections',[(hex(a),hex(b),n) for a,b,n in execs])
# Scan dword-aligned data for valid x64 Complete Object Locator records.
cols=[]
for s in sections:
    buf=raw[s['raw']:s['raw']+s['size']]
    for off in range(0,len(buf)-24+1,4):
        sig,ofs,cd,td,chd,selfrva=struct.unpack_from('<6I',buf,off)
        if sig!=1: continue
        col_va=s['start']+off
        if selfrva != col_va-base: continue
        td_va=base+td; name_bytes=read(td_va+16,160)
        if not name_bytes.startswith((b'.?AV',b'.?AU')): continue
        name=name_bytes.split(b'\0',1)[0].decode('ascii','replace')
        if offset(base+chd) is None: continue
        cols.append({'va':col_va,'td':td_va,'type':name,'offset':ofs,'cd_offset':cd,'chd':base+chd})
print('valid COLs',len(cols),'types',len(set(c['type'] for c in cols)))
# Find COL pointer occurrences at qword boundaries in all sections.
col_by_va={c['va']:c for c in cols}; vtables=[]
for s in sections:
    buf=raw[s['raw']:s['raw']+s['size']]
    for off in range(0,len(buf)-8+1,8):
        v=struct.unpack_from('<Q',buf,off)[0]
        c=col_by_va.get(v)
        if c is None: continue
        slot_va=s['start']+off+8
        count=0; targets=[]
        while count<2048:
            ptr=qword(slot_va+8*count)
            if ptr is None or not any(a<=ptr<b for a,b,_ in execs): break
            targets.append(ptr); count+=1
        vtables.append({'address':slot_va,'col':c['va'],'type':c['type'],'offset':c['offset'],'cd_offset':c['cd_offset'],'length':count,'slot80':targets[80] if count>80 else None,'slot_targets':targets})
print('vtable points',len(vtables),'length >=81',sum(v['length']>80 for v in vtables),'long lengths',collections.Counter(v['length'] for v in vtables).most_common(20))
slots=[v for v in vtables if v['length']>80]
print('slot80 target uniques',len(set(v['slot80'] for v in slots)),'vftables with slot80',len(slots))
print('type names top',collections.Counter(v['type'] for v in slots).most_common(30))
for target, rows in sorted({t: [v for v in slots if v['slot80']==t] for t in {v['slot80'] for v in slots}}.items()):
    print('SLOT80_TARGET',hex(target),'count',len(rows),'types',[x['type'] for x in rows][:30])
for v in sorted(slots,key=lambda x:(x['type'],x['address']))[:100]:
    print(hex(v['address']),v['length'],v['type'], 'offset',v['offset'],'slot80',hex(v['slot80']), 'unwind',v['slot80'] in unwind)
Path('tmp_b52/vtable_raw_scan.json').write_text(json.dumps({'unwind_count':len(unwind),'col_count':len(cols),'vtables':vtables},indent=2),encoding='utf8')

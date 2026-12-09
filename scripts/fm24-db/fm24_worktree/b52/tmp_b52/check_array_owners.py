import idapro,ida_hexrays,ida_funcs,idautils,pefile,struct,collections
from pathlib import Path
root=Path(__file__).resolve().parents[1]; p=root/'tmp_b52'/'editor_merge_v2.i64';print('open',idapro.open_database(str(p),False),flush=True)
exe=root/'input'/'editor.exe';raw=exe.read_bytes();pe=pefile.PE(str(exe),fast_load=True);base=pe.OPTIONAL_HEADER.ImageBase;s=next(s for s in pe.sections if s.Name.rstrip(b'\0')==b'.debug');off=s.PointerToRawData+0x141943e40-(base+s.VirtualAddress)
refs=set(); call_sites=[]
for x in idautils.XrefsTo(0x140809040,0):
 f=ida_funcs.get_func(x.frm)
 if f: refs.add(f.start_ea);call_sites.append((x.frm,f.start_ea))
print('helper callers',len(refs),'xrefs',len(call_sites),flush=True)
rows=[];miss=[]
for i in range(762):
 va=struct.unpack_from('<Q',raw,off+i*8)[0];f=ida_funcs.get_func(va);owner=f.start_ea if f else None
 if owner in refs: rows.append((i,va,owner))
 elif owner is None:miss.append((i,va))
print('array helper callers',len(rows),'missing funcs',len(miss),'sample',[(i,hex(v),hex(o)) for i,v,o in rows[:30]],flush=True)
print('unique helper owner in arr',len(set(o for i,v,o in rows)))
print('valid owners',sum(ida_funcs.get_func(struct.unpack_from('<Q',raw,off+i*8)[0]) is not None for i in range(762)))
# Find any xrefs to array address and inferred pointer values to the table itself
import ida_xref
for a in [0x141943e40,0x141943e38,0x141943e48]:print('xref',hex(a),[(hex(x.frm),x.type) for x in idautils.XrefsTo(a)][:50])
idapro.close_database(False)

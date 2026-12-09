import idapro, ida_funcs, ida_name, idautils, ida_xref
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tmp_b52'/'editor_merge_v2.i64'
rc=idapro.open_database(str(p),False); print('open',rc,flush=True)
for target in [0x140809040,0x140809040]:
    print('TARGET',hex(target),ida_name.get_name(target),flush=True)
    refs=[]; owners=set()
    for xr in idautils.XrefsTo(target,0):
        f=ida_funcs.get_func(xr.frm)
        row=(xr.frm, f.start_ea if f else 0, xr.type)
        refs.append(row)
        if f: owners.add(f.start_ea)
    print('xrefs',len(refs),'owner funcs',len(owners),flush=True)
    print('first',[(hex(x),hex(y),z) for x,y,z in refs[:50]],flush=True)
    print('ownerlist',','.join(hex(x) for x in sorted(owners)[:100]),flush=True)
idapro.close_database(False)

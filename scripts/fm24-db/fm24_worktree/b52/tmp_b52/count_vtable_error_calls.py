import idapro,ida_funcs,idautils,json,collections
from pathlib import Path
root=Path(__file__).resolve().parents[1];print('open',idapro.open_database(str(root/'tmp_b52'/'editor_merge_v2.i64'),False),flush=True)
allp=set(); owner_to_vts=collections.defaultdict(list)
for v in json.loads((root/'tmp_b52'/'vtable_raw_scan.json').read_text(encoding='utf8'))['vtables']:
 for p in v['slot_targets']:
  f=ida_funcs.get_func(p)
  if f:
   allp.add(f.start_ea);owner_to_vts[f.start_ea].append((v['address'],v['type']))
refs=set();
for x in idautils.XrefsTo(0x140809040,0):
 f=ida_funcs.get_func(x.frm)
 if f:refs.add(f.start_ea)
print('vtable unique owner funcs',len(allp),'helper caller funcs',len(refs),'intersection',len(allp&refs),flush=True)
print('sicomps unique',len({f.start_ea for v in json.loads((root/'tmp_b52'/'vtable_raw_scan.json').read_text(encoding='utf8'))['vtables'] if '@sicomps@@' in v['type'] for p in v['slot_targets'] if (f:=ida_funcs.get_func(p))}),'inter',len(allp&refs))
idapro.close_database(False)

import idapro
import ida_segment, ida_funcs, ida_name
from pathlib import Path
p = Path(__file__).resolve().parents[1] / 'tmp_b52' / 'editor_merge_v2.i64'
print('opening', p, flush=True)
rc = idapro.open_database(str(p), False)
print('rc', rc, 'funcs', ida_funcs.get_func_qty(), flush=True)
seg = ida_segment.get_first_seg()
while seg:
    print(hex(seg.start_ea), hex(seg.end_ea), ida_segment.get_segm_name(seg), hex(seg.perm), flush=True)
    seg = ida_segment.get_next_seg(seg.start_ea)
for ea in [0x1418d9bcc, 0x140981e38, 0x140981550, 0x141c64000, 0x143000000]:
    print(hex(ea), ida_name.get_name(ea), hex(ida_segment.getseg(ea).start_ea) if ida_segment.getseg(ea) else None, flush=True)
idapro.close_database(True)
print('closed', flush=True)

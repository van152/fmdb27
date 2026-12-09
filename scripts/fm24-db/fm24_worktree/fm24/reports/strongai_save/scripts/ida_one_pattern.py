import sys
from pathlib import Path
sys.path.insert(0, r"<ida-root> Professional 9.4\idalib\python")
import idapro, ida_auto, ida_bytes, ida_segment, idautils, ida_idaapi, ida_funcs
p=r"D:\tmp\fm24\reports\strongai_save\inputs\ida_reference\fm_base.i64"
print("OPENING", p, flush=True)
idapro.enable_console_messages(True)
rc=idapro.open_database(p, False)
print("RC",rc,flush=True)
if rc==0:
    ida_auto.enable_auto(False)
    print("FUNCS",ida_funcs.get_func_qty(),flush=True)
    for ea in idautils.Segments():
        seg=ida_segment.getseg(ea)
        if not seg: continue
        print("SEG",hex(int(seg.start_ea)),hex(int(seg.end_ea)),ida_segment.get_segm_name(seg),flush=True)
        hit=ida_bytes.find_bytes(b"fmf.", int(seg.start_ea), range_end=int(seg.end_ea))
        print("FMF_HIT",hex(int(hit)) if hit!=ida_idaapi.BADADDR else None,flush=True)
    idapro.close_database(save=False)
    print("CLOSED_FALSE",flush=True)
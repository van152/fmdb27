#!/usr/bin/env python3
"""Verified T34 primitives only; explicitly not a complete FM27 manager/owner model.

Confidence blend transcribes the floating-point instruction sequence reported at
0x21CC046..0x21CC36C and 0x21CC5D1..0x21CC5E7. IEEE-754 single precision
rounding is applied at each SSE-equivalent operation. It does not model the
unrecovered caller-specific component getters or dismissal/takeover state machines.
"""
from __future__ import annotations
import argparse, json, math, struct, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FMRTE = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(FMRTE)); sys.path.insert(0, str(FMRTE / "research"))

def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]

def trunc_i32(x: float) -> int:
    # SSE CVTTSS2SI: truncate toward zero (finite, in-range inputs only).
    if not math.isfinite(x) or x < -2147483648 or x >= 2147483648:
        raise ValueError("CVTTSS2SI input outside finite signed-i32 domain")
    return math.trunc(x)

def confidence_weight(rating: int) -> float:
    """0x21CBDD0: f32((rating-1)*0.55f/19.0f + 0.05f)."""
    t = f32(float(int(rating) - 1))
    t = f32(t * f32(0.55))
    t = f32(t / f32(19.0))
    return f32(t + f32(0.05))

def weighted_confidence_score(a: int, b: int, rating: int) -> int:
    """Two truncating weighted terms then signed clamp [1,1000]."""
    w = confidence_weight(rating)
    left = trunc_i32(f32(f32(int(a)) * w))
    right = trunc_i32(f32(f32(int(b)) * f32(f32(1.0) - w)))
    return max(1, min(1000, left + right))

def combine_confidence(first: int, second: int) -> int:
    """Reported 0.6/0.4 combination, each SSE product truncated before addition."""
    x = trunc_i32(f32(f32(int(first)) * f32(0.6)))
    y = trunc_i32(f32(f32(int(second)) * f32(0.4)))
    return x + y

def _scan_live(pid: int) -> dict:
    from t25_live_broker import connect_fm, valid_ptr
    pid, mod, profile, mem = connect_fm(pid)
    try:
        base = mod.base
        arrays = profile.get("arrays", {})
        out = {"pid": pid, "module_base": hex(base), "size_of_image": hex(mod.size), "profile": profile.get("name"), "date_raw": None}
        staff_n = 0
        staff_stats = {k: {"min": None, "max": None} for k in ("home_rep", "current_rep", "world_rep", "CA", "PA", "JPA", "JPP")}
        staff_attr_hist = [Counter() for _ in range(28)]
        staff_vtables = Counter(); bad_staff = 0
        for name, rva in (("staff", int(arrays["staff"])), ("clubs", int(arrays["clubs"]))):
            pair = mem.read_bytes(base + rva, 16)
            if not pair or len(pair) != 16: raise RuntimeError(f"cannot read {name} array pair")
            beg, end = struct.unpack("<QQ", pair)
            if end < beg or (end-beg) % 8: raise RuntimeError(f"invalid {name} array bounds")
            count = (end-beg)//8
            ptr_blob = mem.read_bytes(beg, count*8)
            if ptr_blob is None or len(ptr_blob) != count*8: raise RuntimeError(f"cannot read {name} pointer array")
            ptrs = struct.unpack(f"<{count}Q", ptr_blob)
            out[name+"_count"] = count
            if name == "staff":
                for p in ptrs:
                    if not valid_ptr(p): bad_staff += 1; continue
                    raw = mem.read_bytes(p, 0xE0)
                    if raw is None or len(raw) < 0xE0: bad_staff += 1; continue
                    vt = struct.unpack_from("<Q", raw, 0)[0]
                    staff_vtables[hex(vt-base) if base <= vt < base+mod.size else "outside_module"] += 1
                    vals = {"home_rep":struct.unpack_from("<H",raw,0xD4)[0], "current_rep":struct.unpack_from("<H",raw,0xD6)[0], "world_rep":struct.unpack_from("<H",raw,0xD8)[0], "CA":struct.unpack_from("<h",raw,0xDA)[0], "PA":struct.unpack_from("<h",raw,0xDC)[0], "JPA":raw[0x2C], "JPP":raw[0x2D]}
                    for k,v in vals.items():
                        d=staff_stats[k]; d["min"]=v if d["min"] is None else min(d["min"],v); d["max"]=v if d["max"] is None else max(d["max"],v)
                    for i,v in enumerate(raw[0x10:0x2C]): staff_attr_hist[i][v]+=1
                    staff_n += 1
                out["staff_valid_records"] = staff_n; out["staff_unreadable_or_invalid"] = bad_staff
                out["staff_vtable_counts"] = dict(staff_vtables)
                out["staff_field_ranges"] = staff_stats
                out["coaching_attribute_byte_ranges"] = [{"offset":hex(0x10+i),"min":min(h) if h else None,"max":max(h) if h else None,"distinct_values":len(h)} for i,h in enumerate(staff_attr_hist)]
            else:
                vts=Counter(); invalid=0
                for p in ptrs:
                    if not valid_ptr(p): invalid+=1; continue
                    head=mem.read_bytes(p,8)
                    if not head or len(head)!=8: invalid+=1; continue
                    vt=struct.unpack("<Q",head)[0]
                    vts[hex(vt-base) if base<=vt<base+mod.size else "outside_module"]+=1
                out["club_valid_records"]=count-invalid; out["club_invalid_records"]=invalid; out["club_vtable_counts"]=dict(vts)
        out["scan_timestamp_utc"] = datetime.now(timezone.utc).isoformat()
        out["scope_note"] = "Full pointer-array traversal. Staff fields are distribution checks only, not proof of growth; club heads classify objects only, not confidence/finance semantics."
        return out
    finally: mem.close()

def main():
    p=argparse.ArgumentParser(); p.add_argument("--pid",type=int,default=29412); p.add_argument("--scan-live",action="store_true"); p.add_argument("--out",default=None); a=p.parse_args()
    demo={"rating_weight_examples":{str(r):confidence_weight(r) for r in (1,10,20)},"score_examples":[weighted_confidence_score(500,500,r) for r in (1,10,20)],"combined_example":combine_confidence(500,500),"model_scope":"Verified numeric primitives only; not full confidence model."}
    result={"module":"reimpl_manager_board_owner.py","confidence_primitive_examples":demo,"live_scan":_scan_live(a.pid) if a.scan_live else None}
    text=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
    if a.out: Path(a.out).write_text(text,encoding="utf-8")
    print(text)
if __name__=="__main__": main()

#!/usr/bin/env python3
"""Read-only live verification for FM27 scouting Knowledge records.

Uses only scripts/t25_live_broker.py's PROCESS_VM_READ-only access path; no
writes, debug attachment, breakpoints, or broad process dumps. Writes a JSON
result beside this script. The local formula checks cover only confirmed code.
"""
from __future__ import annotations
import json, struct, sys, time
from pathlib import Path

ROOT = Path(r"<fm27game>")
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
import t25_live_broker as broker  # noqa: E402
from reimpl_scouting_knowledge_focus import (  # noqa: E402
    Knowledge, clamp_level, elapsed_days_365, is_stale,
    set_if_higher, update_by_delta,
)

PID = 29412
KNOWLEDGE_RVA = 0x0586C258
KNOWLEDGE_ARRAY_RVA = 0x0586C200
CURRENT_DATE_RVA = 0x058268E0
MAX_SCAN_BYTES = 2 * 1024 * 1024


def u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def read_exact(mem, addr: int, size: int) -> bytes:
    b = mem.read_bytes(addr, size)
    if b is None or len(b) != size:
        raise RuntimeError(f"read failed at 0x{addr:X} size={size}")
    return b


def run() -> dict:
    checks = []
    def add(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    # Pure behavior-level regression tests; these don't contact or alter the game.
    d1, d2 = (2027 << 16) | 200, (2027 << 16) | 20
    add("clamp_1_100", clamp_level(-9) == 1 and clamp_level(101) == 100,
        "Observed lower/upper bounds are 1 and 100")
    add("stale_threshold_180", is_stale(d1, d2) and not is_stale((2027 << 16) | 199, d2),
        f"elapsed={elapsed_days_365(d1,d2)}; boundary is 180 days")
    k = update_by_delta(None, key=1, current_date=1, delta=10, update_secondary=True)
    update_by_delta(k, key=1, current_date=2, delta=-30, update_secondary=True)
    add("delta_update", (k.level, k.secondary, k.date) == (1, 11, 2),
        "Create + signed int8 delta; level clamps, optional secondary adds new level")
    k2 = Knowledge(key=2, date=10, level=40)
    set_if_higher(k2, key=2, current_date=11, requested_level=39, aux08="no")
    no_op = (k2.date == 10 and k2.level == 40 and k2.aux08 is None)
    set_if_higher(k2, key=2, current_date=11, requested_level=60,
                  aux08="a", aux10="b", aux18="c")
    add("set_only_if_higher", no_op and
        (k2.date, k2.level, k2.aux08, k2.aux10, k2.aux18) == (11,60,"a","b","c"),
        "No-op for requested<=current; otherwise refresh date, level and auxiliary pointers")

    with broker.FileLock(broker.LOCK_PATH):
        pid, mod, prof, mem = broker.connect_fm(PID)
        try:
            base = mod.base
            date_raw = struct.unpack("<I", read_exact(mem, base + CURRENT_DATE_RVA, 4))[0]
            date = broker.decode_fm_date(date_raw)
            # Native pool header field positions as used by the T25 pool scanner.
            kh = read_exact(mem, base + KNOWLEDGE_RVA, 0x40)
            ah = read_exact(mem, base + KNOWLEDGE_ARRAY_RVA, 0x40)
            ku, kf, ks, kc = struct.unpack_from("<IIII", kh, 0x30)
            au, af, ass, ac = struct.unpack_from("<IIII", ah, 0x30)
            kvec_beg, kvec_end, kvec_cap = struct.unpack_from("<QQQ", kh, 0x10)
            avec_beg, avec_end, avec_cap = struct.unpack_from("<QQQ", ah, 0x10)
            kchunk = struct.unpack("<Q", read_exact(mem, kvec_beg, 8))[0] if kvec_end > kvec_beg else 0
            achunk = struct.unpack("<Q", read_exact(mem, avec_beg, 8))[0] if avec_end > avec_beg else 0
            add("live_build_and_pid", pid == PID and mod.size == 0x1849A000,
                {"pid":pid,"module_base":hex(base),"size_of_image":hex(mod.size),"profile":prof["name"]})
            add("live_date_readable", date_raw != 0,
                {"raw":hex(date_raw),"decoded":date})
            add("knowledge_pool_header", ks == 40 and ku + kf == kc and kc > 0 and
                kvec_end >= kvec_beg and (kvec_end-kvec_beg) % 8 == 0 and kchunk != 0,
                {"used":ku,"free":kf,"slot_size":ks,"capacity":kc,"chunks":(kvec_end-kvec_beg)//8,"chunk0":hex(kchunk)})
            add("knowledge_array_pool_header", ass == 24 and au + af == ac and ac > 0 and
                avec_end >= avec_beg and (avec_end-avec_beg) % 8 == 0 and achunk != 0,
                {"used":au,"free":af,"slot_size":ass,"capacity":ac,"chunks":(avec_end-avec_beg)//8,"chunk0":hex(achunk)})
            # Confirm representative allocated 40-byte slots and their date/level format.
            slots = []
            scan_count = min(kc, 64)
            scan_size = scan_count * ks
            if scan_size > MAX_SCAN_BYTES:
                raise RuntimeError("refusing oversized Knowledge read")
            raw = read_exact(mem, kchunk, scan_size)
            for i in range(scan_count):
                rec = raw[i*ks:(i+1)*ks]
                d = u32(rec, 0x20)
                year, doy = (d >> 16) & 0xFFFF, d & 0x1FF
                level = rec[0x24]
                owner = struct.unpack_from("<Q", rec, 0)[0]
                if 2000 <= year <= 2100 and 1 <= doy <= 366 and 1 <= level <= 100:
                    slots.append({"index":i,"date_raw":hex(d),"year":year,"day_of_year":doy,
                                  "level":level,"source_ptr":hex(owner)})
            add("knowledge_record_fields", bool(slots),
                {"sampled_slots":scan_count,"valid_records":len(slots),"examples":slots[:5],
                 "expected_date_offset":"+0x20","expected_level_offset":"+0x24"})
            # The secondary byte is only required to be present in the 40-byte slot;
            # its business semantics deliberately are not asserted.
            add("knowledge_record_extent", ks >= 0x26,
                {"slot_size":ks,"secondary_byte_offset":"0x25","semantic_status":"unresolved"})
            summary = {
                "pid":pid,"current_date":date,"knowledge_used":ku,
                "knowledge_array_used":au,"knowledge_valid_sample_records":len(slots),
                "decay_formula_status":"unresolved beyond >=180-day gate; not asserted",
                "safety":"read-only broker; no process memory writes"
            }
        finally:
            mem.close()
    all_pass = all(c["passed"] for c in checks)
    result = {"all_pass":all_pass,"checks":checks,"summary":summary,
              "generated_at":time.strftime("%Y-%m-%d %H:%M:%S"),
              "evidence_scope":"Static confirmed behavior plus live read-only structural checks; recruitment-focus AI and exact periodic decay remain unresolved."}
    (OUT / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["all_pass"] else 1)

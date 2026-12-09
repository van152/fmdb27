#!/usr/bin/env python3
"""Read PLAYER_PROGRESS_OBSERVATION pool header + sample records live (read-only)."""
import sys, struct, time
sys.path.insert(0, r"<fm27game>/scripts")
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr, read_u32, read_u64

PID = 2436
POOL_RVA = 0x0586FD18

def ptr_chain(mem, base, levels):
    p = base
    for lv in levels:
        if not valid_ptr(p):
            return None
        p = read_u64(mem, p + lv) or 0
    return p

with FileLock(LOCK_PATH):
    pid, mod, prof, mem = connect_fm(PID)
    base = mod.base
    pool_va = base + POOL_RVA
    raw = mem.read_bytes(pool_va, 0x50) or b""
    (name_ptr, flags, ch_beg, ch_end, ch_cap, first_free,
     free_cnt, used_cnt, slot_sz, chunk_slots, first_chunk_slots, growth_pct, extra_flags) = struct.unpack_from("<QQQQQQIIIIIIQ", raw, 0)
    print("POOL HEADER @", hex(pool_va))
    print("  name_ptr", hex(name_ptr), "flags", hex(flags))
    print("  chunks_beg", hex(ch_beg), "chunks_end", hex(ch_end), "chunks_cap", hex(ch_cap))
    print("  first_free", hex(first_free))
    print("  free", free_cnt, "used", used_cnt, "slot_size", slot_sz,
          "chunk_slots", chunk_slots, "first_chunk_slots", first_chunk_slots,
          "growth_pct", growth_pct, "extra", hex(extra_flags))

    # read name
    if valid_ptr(name_ptr):
        nraw = mem.read_bytes(name_ptr, 32) or b""
        nul = nraw.find(b"\x00")
        print("  pool_name:", nraw[:nul if nul>=0 else 32].decode("latin1","replace"))

    # chunks array -> first chunk -> objects
    n_chunks = (ch_end - ch_beg)//8 if ch_end >= ch_beg and (ch_end-ch_beg)%8==0 else 0
    print("  n_chunks", n_chunks)
    samples = []
    if valid_ptr(ch_beg):
        cptrs = mem.read_bytes(ch_beg, min(8, n_chunks*8)) or b""
        if len(cptrs) == 8:
            first_chunk = struct.unpack_from("<Q", cptrs, 0)[0]
            print("  first_chunk ptr", hex(first_chunk), "valid", valid_ptr(first_chunk))
            if valid_ptr(first_chunk):
                n = min(40, used_cnt)
                recb = mem.read_bytes(first_chunk, n * slot_sz) or b""
                for i in range(n):
                    off = i * slot_sz
                    rec = recb[off:off+slot_sz]
                    if len(rec) < slot_sz: break
                    p0 = struct.unpack_from("<Q", rec, 0)[0]
                    p8 = struct.unpack_from("<Q", rec, 8)[0]
                    d10 = struct.unpack_from("<I", rec, 0x10)[0]
                    b14 = rec[0x14]
                    rest = rec[0x15:0x18].hex()
                    samples.append({"i": i, "p0": hex(p0), "p0_valid": valid_ptr(p0),
                                    "p8": hex(p8), "d10": d10, "d10_hex": hex(d10), "b14": b14, "rest": rest})
    # try to find a player array to validate p0 pointers
    # Also read what call 0x7ff9bbe55820 is (first bytes)
    tgt = base + 0x1E55820  # 0x7ff9bbe55820 - base
    tb = mem.read_bytes(base + 0x1E55820, 12) if False else None
    print("\nFIRST 40 RECORDS:")
    for s in samples:
        print(s)
    mem.close()

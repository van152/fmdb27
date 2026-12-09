#!/usr/bin/env python3
"""T29 live exploration: sample WEATHER pool + STADIUM pool fields on PID 2436 (read-only)."""
import sys, struct, json, time
from pathlib import Path
FM27 = Path(r"<fm27game>")
sys.path.insert(0, str(FM27 / "scripts"))
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr  # noqa

WEATHER_POOL_RVA = 0x5879F70
STADIUM_POOL_RVA = 0x587B760
STADIUM_VT = 0x4F52B58
WEATHER_VT = 0x4DF42C8

def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]

def main():
    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(2436)
        base = mod.base
        print("PID", pid, "base", hex(base), "size", hex(mod.size), "profile", prof["name"])

        # ---- WEATHER pool ----
        print("\n===== WEATHER pool =====")
        pr = mem.read_bytes(base + WEATHER_POOL_RVA, 0x40)
        cb = struct.unpack_from("<Q", pr, 0x10)[0]
        fc, uc = struct.unpack_from("<II", pr, 0x30)
        ss, ts = struct.unpack_from("<II", pr, 0x38)
        print(f"pool chunks_beg={hex(cb)} used={uc} free={fc} slot={ss} total={ts}")
        wea_samples = []
        n = min(uc, 40)
        for i in range(n):
            addr = cb + i * ss
            raw = mem.read_bytes(addr, ss)
            if not raw:
                continue
            vt = struct.unpack_from("<Q", raw, 0)[0]
            vtr = vt - base if base <= vt < base + mod.size else 0
            if vtr != WEATHER_VT:
                continue
            # interpret first 48 bytes as mix of f32/i32/u8
            vals = {}
            for off in range(0, 48, 4):
                v = struct.unpack_from("<I", raw, off)[0]
                f = struct.unpack_from("<f", raw, off)[0]
                vals[off] = {"u32": v, "f32": round(f, 4)}
            wea_samples.append({"idx": i, "addr": hex(addr), "vt_rva": hex(vtr), "first48": vals})
        print(json.dumps(wea_samples[:8], indent=1)[:4000])
        print("weather samples collected:", len(wea_samples))

        # ---- STADIUM pool ----
        print("\n===== STADIUM pool =====")
        sr = mem.read_bytes(base + STADIUM_POOL_RVA, 0x40)
        cb2 = struct.unpack_from("<Q", sr, 0x10)[0]
        fc2, uc2 = struct.unpack_from("<II", sr, 0x30)
        ss2, ts2 = struct.unpack_from("<II", sr, 0x38)
        print(f"pool chunks_beg={hex(cb2)} used={uc2} free={fc2} slot={ss2} total={ts2}")
        # scan for plausible pitch fields: f32 len in [90,115], width in [60,75], u8 cond in [1,20]
        pitch_hits = []
        cond_hits = []
        scanned = 0
        for i in range(min(uc2, 6000)):
            addr = cb2 + i * ss2
            raw = mem.read_bytes(addr, ss2)
            if not raw or len(raw) < ss2:
                continue
            vt = struct.unpack_from("<Q", raw, 0)[0]
            vtr = vt - base if base <= vt < base + mod.size else 0
            if vtr != STADIUM_VT:
                continue
            scanned += 1
            # look at all f32 in [90,115] (length) and [60,75] (width)
            for off in range(0, ss2 - 4, 4):
                f = struct.unpack_from("<f", raw, off)[0]
                if 90.0 < f < 115.0:
                    pitch_hits.append({"idx": i, "addr": hex(addr), "off": hex(off), "f32": round(f, 3), "label": "?len?"})
                if 60.0 < f < 75.0:
                    pitch_hits.append({"idx": i, "addr": hex(addr), "off": hex(off), "f32": round(f, 3), "label": "?width?"})
            # u8 condition 1..20
            for off in range(0, ss2, 1):
                b = raw[off]
                if 1 <= b <= 20:
                    cond_hits.append({"idx": i, "addr": hex(addr), "off": hex(off), "u8": b})
            if scanned >= 40:
                break
        print("stadium scanned:", scanned)
        print("pitch f32 hits (sample):", json.dumps(pitch_hits[:40], indent=1))
        print("u8 1..20 hits (sample):", json.dumps(cond_hits[:60], indent=1))

        mem.close()

if __name__ == "__main__":
    main()

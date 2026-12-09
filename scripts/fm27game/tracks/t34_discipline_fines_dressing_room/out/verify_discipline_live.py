#!/usr/bin/env python3
"""T34-04 static + live read-only verification for FM27 discipline research.

Only uses PluginToolkit's read-only file mapping and t25_live_broker's
read_only=True Win32ProcessMemory. No debugger, writes, suspensions, or dumps.
"""
from __future__ import annotations
import argparse, json, struct, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "runtime" / "live_t25"))
from t25_live_broker import FileLock, LOCK_PATH, connect_fm  # noqa: E402
from t25_re_toolkit import PluginToolkit  # noqa: E402

EXPECTED_BUILD_SIZE = 0x1849A000
PID_DEFAULT = 29412
FINE_MANAGER_GLOBAL = 0x0587C5E0
FINE_MANAGER_VT = 0x5035158
DATE_RVA = 0x058268E0
PLAYER_HAPPINESS_POOL = 0x05881D68
AWOL_POOL = 0x0588C8C8


def check(name, passed, detail):
    return {"name": name, "pass": bool(passed), "detail": detail}


def rd(mem, addr, fmt):
    b = mem.read_bytes(addr, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def cstring(mem, ptr, limit=128):
    if not ptr or ptr < 0x10000:
        return None
    raw = mem.read_bytes(ptr, limit)
    if not raw:
        return None
    return raw.split(b"\0", 1)[0].decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, default=PID_DEFAULT)
    ap.add_argument("--out", default=str(HERE / "verify_result.json"))
    args = ap.parse_args()
    started = time.time()
    checks = []
    tk = PluginToolkit()
    try:
        float_specs = {
            "f32_0.9": (0x4DFD068, "<f", 0.9),
            "f32_1.1": (0x4C5D400, "<f", 1.1),
            "f32_0.2": (0x4C5D3D8, "<f", 0.2),
            "f64_-100": (0x4E59690, "<d", -100.0),
            "f64_1": (0x4C59B20, "<d", 1.0),
        }
        vals = {}
        for name, (rva, fmt, expect) in float_specs.items():
            raw = tk.read_rva(rva, struct.calcsize(fmt))
            value = struct.unpack(fmt, raw)[0] if len(raw) == struct.calcsize(fmt) else None
            ok = value is not None and abs(value - expect) < 1e-6
            vals[name] = {"rva": hex(rva), "value": value, "expected": expect, "pass": ok}
        checks.append(check("static_float_constants", all(v["pass"] for v in vals.values()), vals))
        tables = {
            "grade_table_0x050352B8": list(tk.read_rva(0x050352B8, 4)),
            "grade_table_0x050352D8": list(tk.read_rva(0x050352D8, 4)),
        }
        table_ok = tables["grade_table_0x050352B8"] == [1, 0, 0, 0] or tables["grade_table_0x050352B8"][0] == 1
        # The instruction sequence addresses an indexed, wider table; assert only observed first byte.
        table_ok = tables["grade_table_0x050352B8"][0] == 1 and tables["grade_table_0x050352D8"] == [0, 0, 0, 0]
        checks.append(check("static_lookup_table_bytes", table_ok, {
            "raw_first_four_bytes": tables,
            "note": "byte view; wider/strided table values are interpreted by instruction indexing"
        }))
    except Exception as exc:
        checks.append(check("static_read", False, {"error": repr(exc)}))
    finally:
        tk.close()

    try:
        with FileLock(LOCK_PATH):
            pid, mod, profile, mem = connect_fm(args.pid)
            try:
                base = mod.base
                fp = rd(mem, base + FINE_MANAGER_GLOBAL, "<Q")
                vt = rd(mem, fp, "<Q") if fp and 0x10000 <= fp < 0x00007FFFFFFFFFFF else None
                vt_rva = vt - base if vt and base <= vt < base + mod.size else None
                checks.append(check("fine_manager_singleton", vt_rva == FINE_MANAGER_VT, {
                    "pid": pid, "module_base": hex(base), "object": hex(fp) if fp else None,
                    "vtable_rva": hex(vt_rva) if vt_rva is not None else None,
                    "expected_vtable_rva": hex(FINE_MANAGER_VT)
                }))
                date = rd(mem, base + DATE_RVA, "<I")
                checks.append(check("runtime_date_read", date is not None, {
                    "rva": hex(DATE_RVA), "raw": hex(date) if date is not None else None,
                    "year": (date >> 16) & 0xFFFF if date is not None else None,
                    "day_of_year": date & 0x1FF if date is not None else None,
                    "note": "variable game date; not asserted against a stale sample"
                }))
                strings = {}
                for label, pointer_rva in (("daily_update", 0x0584CBF0), ("process_match", 0x0584CC38)):
                    p = rd(mem, base + pointer_rva, "<Q")
                    strings[label] = {"pointer_rva": hex(pointer_rva), "pointer": hex(p) if p else None,
                                      "text": cstring(mem, p) if p else None}
                strings_ok = strings["daily_update"]["text"] == "/GAME/FINES/DAILY_UPDATE" and strings["process_match"]["text"] == "/GAME/FINES/PROCESS_MATCH"
                checks.append(check("fine_manager_registered_strings", strings_ok, strings))
                pool_name_ptr = rd(mem, base + PLAYER_HAPPINESS_POOL, "<Q")
                pool_name = cstring(mem, pool_name_ptr) if pool_name_ptr else None
                pool_raw = mem.read_bytes(base + PLAYER_HAPPINESS_POOL, 0x48)
                checks.append(check("player_happiness_pool_name", pool_name == "PLAYER_HAPPINESS", {
                    "pool_rva": hex(PLAYER_HAPPINESS_POOL), "name": pool_name,
                    "header_hex": pool_raw.hex() if pool_raw else None,
                    "note": "name pointer verified; pool counter/slot layout not asserted in this verifier"
                }))
                awol_name_ptr = rd(mem, base + AWOL_POOL, "<Q")
                awol_name = cstring(mem, awol_name_ptr) if awol_name_ptr else None
                checks.append(check("awol_pool_name", awol_name == "AWOL_PLAYER_DATA", {
                    "pool_rva": hex(AWOL_POOL), "name": awol_name,
                    "note": "pool internals/count intentionally not asserted; observed header parsing is unstable"
                }))
                checks.append(check("target_build", mod.size == EXPECTED_BUILD_SIZE, {
                    "size_of_image": hex(mod.size), "expected": hex(EXPECTED_BUILD_SIZE),
                    "profile": profile.get("name") if isinstance(profile, dict) else str(profile)
                }))
            finally:
                mem.close()
    except Exception as exc:
        checks.append(check("live_connection", False, {"pid": args.pid, "error": repr(exc)}))

    all_pass = all(c["pass"] for c in checks)
    result = {
        "all_pass": all_pass,
        "checks": checks,
        "summary": {
            "task": "T34-04",
            "pid_requested": args.pid,
            "safety_mode": "read-only; t25_live_broker + static read-only mmap",
            "passed": sum(1 for c in checks if c["pass"]),
            "failed": sum(1 for c in checks if not c["pass"]),
            "elapsed_seconds": round(time.time() - started, 3),
            "limitation": "Verification confirms selected static bytes and live structures, not the full simulated discipline state machine."
        }
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())

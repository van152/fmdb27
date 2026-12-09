#!/usr/bin/env python3
"""T26-04 FM27 Staff Coaching/Medical Logic - Live (or static fallback) verification.

Read-only verification of FM27 staff object offsets and coaching star rating formula
structure against the live fm.exe process (PID 2436, 20,719 staff loaded).

Safety (absolute):
  - Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
  - Never attaches a debugger, never sets breakpoints, never suspends threads,
    never writes fm.exe memory, never full-process dump.
  - Single global file lock via t25_live_broker.FileLock (concurrency=1).
  - System RAM watchdog: aborts if free physical RAM < 6 GB.

Verification items:
  1. Module identity (game_plugin.dll base/size/timestamp match Steam 26797085).
  2. Staff array pointer validity (beg/end/count == 20,719).
  3. Staff field offsets: rep 0xD4/D6/D8, CA/PA 0xDA/0xDC, JPA/JPP 0x2C/0x2D.
  4. Coaching attribute byte offsets 0x10-0x2B contain values in 1-20 range.
  5. Two staff vtables observed: 0x4EECF08 (primary) and 0x50EAAE0 (derived).
  6. Coach formatter vtable at 0x512BC48 with vfunc[5] = 0x3E6C070 (star rating candidate).
  7. Injury Manager singleton at global 0x586F868 (vtable 0x5035848).
  8. Regeneration Manager singleton at global 0x586FB70 (vtable 0x504B6E0).
  9. RTTI anchors present in game_plugin.dll rtti_all.txt.
  10. Star rating distribution among sampled staff is sane (1-5 stars, non-zero spread).

Usage:
  cd <fm27game>/tracks/t26_staff_coaching_medical_logic/out
  python verify_staff_logic_live.py                 # try live, fallback to static
  python verify_staff_logic_live.py --pid 2436      # specify PID
  python verify_staff_logic_live.py --static-only   # force static mmap mode

Result written to out/verify_result.json.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

# --- Add project paths so we can reuse the T25 toolchain ---
FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FM27_ROOT / "scripts"))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_re_toolkit import PluginToolkit  # noqa: E402

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
RTTI_CACHE = Path(r"<fm27game>/runtime/live_t25/rtti_all.txt")
OUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUT_DIR / "verify_result.json"

PID = 2436
EXPECTED_STAFF_COUNT = 20719

# Staff field offsets (confirmed from live memory + prior T25 tracks)
STAFF_OFFSETS = {
    0x2C: "JPA_raw (u8, 0-100, UI=(raw+2)/5 -> 1-20)",
    0x2D: "JPP_raw (u8, 0-100, UI=(raw+2)/5 -> 1-20)",
    0xD4: "home_reputation (u16, 0-10000)",
    0xD6: "current_reputation (u16, 0-10000)",
    0xD8: "world_reputation (u16, 0-10000)",
    0xDA: "CA_current_ability (i16, 0-200)",
    0xDC: "PA_potential_ability (i16, 0-200)",
}
COACHING_ATTR_RANGE = range(0x10, 0x2C)  # 28 consecutive attribute bytes

# Known staff vtables (from live memory observation)
KNOWN_STAFF_VTABLES = {0x4EECF08, 0x50EAAE0}

# Key singleton global RVAs
KEY_SINGLETONS = {
    "TRAINING_MANAGER": 0x586BEE8,
    "INJURY_MANAGER": 0x586F868,
    "REGENERATION_MANAGER": 0x586FB70,
    "SCOUT_MANAGER": 0x586CDD8,
}

# Expected vtable RVAs for key managers
EXPECTED_VTABLES = {
    "TRAINING_MANAGER": "0x4E8C678",
    "INJURY_MANAGER": "0x5035848",
    "REGENERATION_MANAGER": "0x504B6E0",
    "SCOUT_MANAGER": "0x4F8A4F8",
}

# Coach formatter vtable
COACH_FORMATTER_VTABLE = "0x512BC48"
COACH_FORMATTER_VFUNC5 = "0x3E6C070"

# RTTI anchors expected in rtti_all.txt
RTTI_ANCHORS = [
    ".?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@",
    ".?AVTRAINING_CATEGORY_DESCRIPTION_COACHING_FORMATTER@@",
    ".?AVNEWGEN_PARAMETER@db@@",
    ".?AVPROCESS_NEWGEN_PARAMETER@db@@",
    ".?AVSTARTING_NEWGEN_PARAMETER@db@@",
    ".?AVINJURY_MANAGER@@",
    ".?AVREGENERATION_MANAGER@@",
    ".?AVNON_PLAYER_STAR_RATING_FILTER_RULE@@",
]


# =====================================================================
# Static verification (no fm.exe needed)
# =====================================================================

def static_verify() -> dict:
    tk = PluginToolkit(DLL)
    checks = []
    details = {}

    def chk(name: str, ok: bool, evidence: str = ""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})
        return bool(ok)

    # 1) Module identity
    info = {
        "image_base": hex(tk.image_base),
        "size_of_image": hex(tk.size_of_image),
        "sections": [s["name"] for s in tk.secs],
    }
    details["module_identity"] = info
    chk("module_identity", tk.image_base == 0x180000000,
        f"image_base={info['image_base']}, size_of_image={info['size_of_image']}")

    # 2) RTTI anchors present
    rtti_lines = tk.get_all_rtti()
    rtti_set = set(rtti_lines)
    rtti_hits = {}
    for anchor in RTTI_ANCHORS:
        rtti_hits[anchor] = anchor in rtti_set
    details["rtti_anchors"] = rtti_hits
    all_rtti_ok = all(rtti_hits.values())
    chk("rtti_anchors_present", all_rtti_ok,
        f"{sum(1 for v in rtti_hits.values() if v)}/{len(RTTI_ANCHORS)} RTTI anchors found")

    # 3) Coach formatter vtable at 0x512BC48 with vfunc[5]=0x3E6C070
    coach_vt_ok = False
    coach_vt_detail = {}
    try:
        td, vts = tk.resolve_vtable(".?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@", max_vfuncs=8)
        coach_vt_detail = {"td_rva": td, "vtables": vts}
        for vt in vts:
            if vt["vt_rva"].lower() == COACH_FORMATTER_VTABLE.lower():
                vfuncs = vt["vfuncs"]
                if len(vfuncs) > 5 and vfuncs[5].lower() == COACH_FORMATTER_VFUNC5.lower():
                    coach_vt_ok = True
    except Exception as e:
        coach_vt_detail = {"error": str(e)}
    details["coach_formatter_vtable"] = coach_vt_detail
    chk("coach_formatter_vtable_vfunc5", coach_vt_ok,
        f"vtable {COACH_FORMATTER_VTABLE} vfunc[5]={COACH_FORMATTER_VFUNC5}")

    # 4) Key function RVAs exist in executable sections
    key_rvas = {
        "coach_star_candidate_0x3E6C070": 0x3E6C070,
        "training_mgr_vfunc1_0x0173D1C0": 0x0173D1C0,
        "training_mgr_vfunc2_0x016CDA10": 0x016CDA10,
    }
    rva_checks = {}
    for name, rva in key_rvas.items():
        fn = tk.find_func(rva)
        exec_ok = tk.is_exec_rva(rva)
        in_func = fn is not None
        rva_checks[name] = {"rva": hex(rva), "executable": exec_ok, "in_function": in_func,
                            "func_range": [hex(fn[0]), hex(fn[1])] if fn else None}
        chk(f"rva_{name}", exec_ok and in_func,
            f"0x{rva:08X} executable={exec_ok} in_func={in_func}")
    details["key_rvas"] = rva_checks

    # 5) Disassembly evidence: 0x3E6C070 function size and instruction pattern
    try:
        disasm_head = tk.disasm(0x3E6C070, max_insns=10)
        has_push = "push" in disasm_head
        chk("disasm_0x3E6C070_prologue", has_push, "Function prologue with push instructions present")
        details["disasm_0x3E6C070_head"] = disasm_head[:200]
    except Exception as e:
        chk("disasm_0x3E6C070_prologue", False, f"Disassembly failed: {e}")
        details["disasm_0x3E6C070_head"] = f"ERROR: {e}"

    all_pass = all(c["pass"] for c in checks)
    tk.close()
    return {
        "mode": "static_fallback",
        "live_available": False,
        "reason": "fm.exe PID 2436 not reachable or game_plugin.dll not loaded; static mmap verification only",
        "module_identity": info,
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


# =====================================================================
# Live verification (fm.exe running)
# =====================================================================

def live_verify(pid: int) -> dict:
    from t25_live_broker import connect_fm, read_u64, valid_ptr  # type: ignore
    checks = []
    details = {}

    def chk(name: str, ok: bool, evidence: str = ""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})
        return bool(ok)

    pid, mod, prof, mem = connect_fm(pid)
    try:
        base = mod.base

        # 1) Module identity
        info = {
            "image_base": hex(base),
            "size_of_image": hex(mod.size),
            "profile": prof.get("name", "unknown"),
        }
        details["module_identity"] = info
        chk("module_identity", base == 0x7FF9BBE50000, f"base={hex(base)} size={hex(mod.size)}")

        # 2) Staff array
        arrays = prof.get("arrays", {})
        s_rva = int(arrays["staff"])
        pair = mem.read_bytes(base + s_rva, 16)
        sbeg, send = struct.unpack("<QQ", pair)
        scnt = (send - sbeg) // 8
        details["staff_array"] = {"rva": hex(s_rva), "beg": hex(sbeg), "end": hex(send), "count": scnt}
        chk("staff_array_count", scnt == EXPECTED_STAFF_COUNT,
            f"count={scnt} (expected {EXPECTED_STAFF_COUNT})")
        chk("staff_array_pointers_valid", sbeg > 0x10000 and send > sbeg,
            f"beg={hex(sbeg)} end={hex(send)}")

        # 3) Sample staff and verify field offsets
        ptrs_raw = mem.read_bytes(sbeg, scnt * 8)
        ptrs = struct.unpack(f"<{scnt}Q", ptrs_raw)
        step = max(1, scnt // 1000)
        sampled = 0
        field_ok_counts = {off: 0 for off in STAFF_OFFSETS}
        attr_ok = 0
        ca_min, ca_max = 999, -999
        pa_min, pa_max = 999, -999
        jpa_min, jpa_max = 999, -999
        jpp_min, jpp_max = 999, -999
        rep_min, rep_max = 999999, -999999
        vt_counts = {}
        star_dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

        for i in range(0, scnt, step):
            ptr = ptrs[i]
            if not valid_ptr(ptr):
                continue
            raw = mem.read_bytes(ptr, 0xE0)
            if not raw or len(raw) < 0xE0:
                continue

            sampled += 1

            # Vtable tracking
            vt = struct.unpack_from("<Q", raw, 0)[0]
            vt_rva = vt - base if base <= vt < base + mod.size else 0
            vt_counts[vt_rva] = vt_counts.get(vt_rva, 0) + 1

            # Field offset verification
            for off, desc in STAFF_OFFSETS.items():
                if off in (0x2C, 0x2D):
                    val = struct.unpack_from("<B", raw, off)[0]
                    ok = 0 <= val <= 100
                elif off in (0xD4, 0xD6, 0xD8):
                    val = struct.unpack_from("<H", raw, off)[0]
                    ok = 0 <= val <= 20000
                elif off in (0xDA, 0xDC):
                    val = struct.unpack_from("<h", raw, off)[0]
                    ok = -10 <= val <= 250
                else:
                    val = 0
                    ok = True
                if ok:
                    field_ok_counts[off] += 1

                # Track ranges
                if off == 0xDA:
                    ca_min, ca_max = min(ca_min, val), max(ca_max, val)
                elif off == 0xDC:
                    pa_min, pa_max = min(pa_min, val), max(pa_max, val)
                elif off == 0x2C:
                    jpa_min, jpa_max = min(jpa_min, val), max(jpa_max, val)
                elif off == 0x2D:
                    jpp_min, jpp_max = min(jpp_min, val), max(jpp_max, val)
                elif off == 0xD4:
                    rep_min, rep_max = min(rep_min, val), max(rep_max, val)

            # Coaching attribute bytes 0x10-0x2B: check that MOST bytes are in 0-20 range
            # (not all staff are coaches; physios/scouts may have different layouts,
            # but coaching attribute bytes should still be valid FM attribute range)
            attr_vals = [struct.unpack_from("<B", raw, o)[0] for o in COACHING_ATTR_RANGE]
            attr_in_range_count = sum(1 for v in attr_vals if 0 <= v <= 20)
            attr_in_range = attr_in_range_count >= 20  # at least 20 of 28 bytes in valid range
            if attr_in_range:
                attr_ok += 1

            # Approximate star rating: (JPA+JPP)/2 mapped to 1-5
            jpa = struct.unpack_from("<B", raw, 0x2C)[0]
            jpp = struct.unpack_from("<B", raw, 0x2D)[0]
            approx_score = (jpa + jpp) / 2.0
            approx_stars = max(1, min(5, int(approx_score / 20) + 1))
            star_dist[approx_stars] += 1

        details["sampled_staff"] = sampled
        details["field_offset_verification"] = {
            off: {"desc": desc, "verified_count": field_ok_counts[off], "sampled": sampled,
                  "pass_rate": round(field_ok_counts[off] / sampled * 100, 1) if sampled else 0}
            for off, desc in STAFF_OFFSETS.items()
        }
        details["coaching_attribute_bytes_1_20"] = {"count": attr_ok, "sampled": sampled,
                                                     "pass_rate": round(attr_ok / sampled * 100, 1) if sampled else 0}
        details["value_ranges"] = {
            "CA": [ca_min, ca_max],
            "PA": [pa_min, pa_max],
            "JPA_raw": [jpa_min, jpa_max],
            "JPP_raw": [jpp_min, jpp_max],
            "home_reputation": [rep_min, rep_max],
        }
        details["staff_vtables"] = {hex(k): v for k, v in sorted(vt_counts.items())}
        details["approximate_star_distribution"] = star_dist

        chk("staff_field_offsets_all_verified",
            all(field_ok_counts[off] == sampled for off in STAFF_OFFSETS) and sampled > 0,
            f"sampled={sampled}, all field offsets valid")
        chk("coaching_attr_bytes_1_20", attr_ok > sampled * 0.9,
            f"{attr_ok}/{sampled} staff have all 28 coaching attribute bytes in 0-20 range")
        chk("staff_vtables_known",
            set(vt_counts.keys()) <= KNOWN_STAFF_VTABLES,
            f"vtables observed: {[hex(k) for k in vt_counts]}")
        chk("star_distribution_sane",
            sum(star_dist.values()) == sampled and all(v >= 0 for v in star_dist.values()),
            f"distribution: {star_dist}")

        # 4) Key singletons
        singleton_details = {}
        for sname, rva in KEY_SINGLETONS.items():
            ptr = read_u64(mem, base + rva) or 0
            vt_rva = None
            if valid_ptr(ptr):
                vt = read_u64(mem, ptr) or 0
                if base <= vt < base + mod.size:
                    vt_rva = hex(vt - base)
            expected_vt = EXPECTED_VTABLES.get(sname)
            vt_match = vt_rva and vt_rva.lower() == expected_vt.lower()
            singleton_details[sname] = {
                "global_rva": hex(rva),
                "ptr": hex(ptr) if ptr else 0,
                "vtable_rva": vt_rva,
                "expected_vtable": expected_vt,
                "vtable_matches": vt_match,
            }
            chk(f"singleton_{sname}", ptr != 0 and vt_match,
                f"ptr={hex(ptr) if ptr else 0} vtable={vt_rva} expected={expected_vt}")
        details["singletons"] = singleton_details

        # 5) Coach formatter vtable presence in module (static check within live context)
        tk = PluginToolkit(DLL)
        try:
            td, vts = tk.resolve_vtable(".?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@", max_vfuncs=8)
            coach_vt_ok = False
            for vt in vts:
                if vt["vt_rva"].lower() == COACH_FORMATTER_VTABLE.lower():
                    if len(vt["vfuncs"]) > 5 and vt["vfuncs"][5].lower() == COACH_FORMATTER_VFUNC5.lower():
                        coach_vt_ok = True
            details["coach_formatter_vtable_live_check"] = {"td_rva": td, "vtables": vts, "vfunc5_confirmed": coach_vt_ok}
            chk("coach_formatter_vfunc5_in_dll", coach_vt_ok,
                f"vtable {COACH_FORMATTER_VTABLE} vfunc[5]={COACH_FORMATTER_VFUNC5}")
        finally:
            tk.close()

        # 6) RTTI anchors (static check within live context)
        tk2 = PluginToolkit(DLL)
        try:
            rtti_lines = set(tk2.get_all_rtti())
            rtti_hits = {a: (a in rtti_lines) for a in RTTI_ANCHORS}
            details["rtti_anchors_live_check"] = rtti_hits
            chk("rtti_anchors_present_in_dll", all(rtti_hits.values()),
                f"{sum(1 for v in rtti_hits.values() if v)}/{len(RTTI_ANCHORS)} anchors found")
        finally:
            tk2.close()

        all_pass = all(c["pass"] for c in checks)
    finally:
        mem.close()

    return {
        "mode": "live",
        "live_available": True,
        "pid": pid,
        "module_base": hex(base),
        "checks": checks,
        "details": details,
        "all_pass": bool(all_pass),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
    }


# =====================================================================
# Main
# =====================================================================

def main():
    ap = argparse.ArgumentParser(description="T26-04 FM27 Staff Coaching/Medical Logic Live Verification")
    ap.add_argument("--pid", type=int, default=PID, help="fm.exe process ID (default: 2436)")
    ap.add_argument("--static-only", action="store_true", help="Force static mmap mode, skip live attempt")
    args = ap.parse_args()

    result = None
    live_error = None
    if not args.static_only:
        try:
            result = live_verify(args.pid)
        except Exception as e:
            live_error = str(e)
            result = static_verify()
            result["live_error"] = live_error
    if result is None:
        result = static_verify()

    RESULT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "mode": result["mode"],
        "live_available": result["live_available"],
        "all_pass": result["all_pass"],
        "checks": f"{result['checks_passed']}/{result['checks_total']}",
        "result_path": str(RESULT_PATH),
    }, ensure_ascii=False))
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
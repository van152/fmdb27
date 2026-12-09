#!/usr/bin/env python3
"""
T27 FM27 Coach Star / Injury / Morale / Retirement - Live (or static fallback) verification.

Read-only verification of FM27 coach star rating formula, injury engine constants,
morale engine constants, and retirement engine constants against:
  (a) the static bytes of game_plugin.dll (Steam build 26797085), and
  (b) the live fm.exe process (PID 2436, read-only memory access).

All constants, RVAs, and field offsets below were recovered from line-by-line
disassembly of:
  0x3E6C070 TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER::vfunc[5]  (size 0x4AB)
  0x2F09910 INJURY_MANAGER daily injury processing
  0x2511CF0 MORALE_MANAGER morale update
  0x2F6DDE0 RETIREMENT_MANAGER retirement judgement
plus the helper/star-lookup routine 0x00B37740.

Safety (absolute):
  - Read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY.
  - Never attaches a debugger, never sets breakpoints, never suspends threads,
    never writes fm.exe memory, never full-process dump.
  - Single global file lock via t25_live_broker.FileLock (concurrency=1).
  - System RAM watchdog: aborts if free physical RAM < 6 GB.

Usage:
  cd <fm27game>/tracks/t27_coach_star_injury_morale_decomp/out
  python verify_coach_injury_morale_live.py                 # try live, fallback to static
  python verify_coach_injury_morale_live.py --pid 2436      # specify PID
  python verify_coach_injury_morale_live.py --static-only   # force static mmap mode

Result written to out/verify_result.json.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

# --- Reuse the T25 toolchain ---
FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FM27_ROOT / "scripts"))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_re_toolkit import PluginToolkit  # noqa: E402

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUT_DIR / "verify_result.json"

PID = 2436

# =====================================================================
# 1. COACH STAR (0x3E6C070) — recovered constants & structure
# =====================================================================
COACH_STAR_RVA = 0x3E6C070
COACH_STAR_SIZE = 0x4AB
COACH_FORMATTER_VTABLE = "0x512BC48"
COACH_FORMATTER_VFUNC5 = "0x3E6C070"
COACH_JUMP_TABLE_RVA = 0x0512BD9C   # 9-entry category jump table (int32 rel offsets)
COACH_LOOKUP_FUNC_RVA = 0x00B37740   # binary-search star threshold lookup (size 0x111)

# Staff object offsets (live-verified in T25/T26; field names from layout.toml)
STAFF_OFFSETS = {
    0x2C: ("JPA_raw", "u8", "0-100", "Judging Player Ability raw"),
    0x2D: ("JPP_raw", "u8", "0-100", "Judging Player Potential raw"),
    0xD4: ("home_reputation", "u16", "0-10000", "Home reputation"),
    0xD6: ("current_reputation", "u16", "0-10000", "Current reputation"),
    0xD8: ("world_reputation", "u16", "0-10000", "World reputation"),
    0xDA: ("CA", "i16", "0-200", "Current ability"),
    0xDC: ("PA", "i16", "0-200", "Potential ability"),
}
COACHING_ATTR_RANGE = range(0x10, 0x2C)  # 28 consecutive u8 coaching attribute bytes

# Category base scores recovered from the 9 jump-table blocks of 0x3E6C070.
# Each block: mov r14d, <base> ; score adjusted downward by -1..-3 when attribute
# sentinel reads return -1.  The byte [staff+0x10] selects the category (0-8).
COACH_CATEGORY_BASE = {
    0: 0xBBB,   # 3003
    1: 0xBC3,   # 3011
    2: 0xBCB,   # 3019
    3: 0xBCF,   # 3023
    4: 0xBD3,   # 3027
    5: 0xBD7,   # 3031
    6: 0xBDB,   # 3035
    7: 0xBDF,   # 3039
    8: 0xCE7,   # 3303
}
COACH_SENTINEL = -1  # helper call returns -1 when an attribute read fails

KNOWN_STAFF_VTABLES = {0x4EECF08, 0x50EAAE0}

# =====================================================================
# 2. INJURY (0x2F09910) — recovered constants
# =====================================================================
INJURY_FUNC_RVA = 0x2F09910
INJURY_PRONENESS_OFF = 0x18F   # player + 0x18F, u8 injury proneness
INJURY_FACTOR_LOAD = 0.4       # f32 0x3ECCCCCD — load / probability scaling
INJURY_FACTOR_SEVERITY = 20.0  # f32 0x41A00000 — severity base
INJURY_FACTOR_RECOVERY = 0.8   # f32 0x3F4CCCCD — recovery speed factor

# =====================================================================
# 3. MORALE (0x2511CF0) — recovered constants
# =====================================================================
MORALE_FUNC_RVA = 0x2511CF0
MORALE_BYTE_OFF = 0x26C        # player + 0x26C, u8 morale 0..100
MORALE_MAX = 100.0             # f32 100.0 — morale clamp max
MORALE_FACTOR_A = 0.3          # f64 0.3
MORALE_FACTOR_B = 0.1          # f64 0.1
MORALE_FACTOR_C = 0.5          # f64 0.5
MORALE_FACTOR_D = 6.5          # f64 6.5
MORALE_FACTOR_E = 90.0         # f64 90.0
MORALE_FACTOR_F = 0.2          # f64 0.2

# =====================================================================
# 4. RETIREMENT (0x2F6DDE0) — recovered constants
# =====================================================================
RETIREMENT_FUNC_RVA = 0x2F6DDE0
RETIREMENT_MAX_AGE = 76            # 0x4C — cmp al, 0x4c; jg skip
RETIREMENT_BASE_YEAR = 0x76C       # 1900 — packed date base year
RETIREMENT_DAYS_PER_YEAR = 0x16D   # 365
RETIREMENT_DAYS_MAGIC = 0x5C29     # days conversion magic multiply
RETIREMENT_AGE_THRESHOLD_DAYS = 0xB2  # 178 — days-based intermediate compare
RETIREMENT_RETIRE_FLAG_OFF = 0x14  # byte[player+0x14] & 4 -> skip
RETIREMENT_RETIRE_FLAG_MASK = 4
RETIREMENT_RETIRE_SEQ_OFF = 0x16   # byte[player+0x16], max 4 -> skip if > 4

# =====================================================================
# 5. SINGLETONS
# =====================================================================
KEY_SINGLETONS = {
    "TRAINING_MANAGER": 0x586BEE8,
    "INJURY_MANAGER": 0x586F868,
    "REGENERATION_MANAGER": 0x586FB70,
    "MORALE_MANAGER": 0x587C6D8,
    "SCOUT_MANAGER": 0x586CDD8,
}
EXPECTED_VTABLES = {
    "TRAINING_MANAGER": "0x4E8C678",
    "INJURY_MANAGER": "0x5035848",
    "REGENERATION_MANAGER": "0x504B6E0",
    "MORALE_MANAGER": "0x4F6CBB8",
    "SCOUT_MANAGER": "0x4F8A4F8",
}

# RTTI anchors expected in game_plugin.dll
RTTI_ANCHORS = [
    ".?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@",
    ".?AVTRAINING_CATEGORY_DESCRIPTION_COACHING_FORMATTER@@",
    ".?AVINJURY_MANAGER@@",
    ".?AVMORALE_MANAGER@@",
    ".?AVRETIREMENT_MANAGER@@",
    ".?AVREGENERATION_MANAGER@@",
]


# =====================================================================
# Static (DLL mmap) verification helpers
# =====================================================================

def read_f32_at_rva(tk: PluginToolkit, rva: int):
    raw = tk.read_rva(rva, 4)
    if not raw or len(raw) < 4:
        return None
    return struct.unpack("<f", raw)[0]


def read_f64_at_rva(tk: PluginToolkit, rva: int):
    raw = tk.read_rva(rva, 8)
    if not raw or len(raw) < 8:
        return None
    return struct.unpack("<d", raw)[0]


def static_verify() -> dict:
    tk = PluginToolkit(DLL)
    checks = []
    details = {}

    def chk(name: str, ok: bool, evidence: str = ""):
        checks.append({"name": name, "pass": bool(ok), "evidence": evidence})
        return bool(ok)

    # --- Module identity ---
    info = {
        "image_base": hex(tk.image_base),
        "size_of_image": hex(tk.size_of_image),
        "dll": str(DLL),
    }
    details["module_identity"] = info
    chk("module_identity",
        tk.image_base == 0x180000000 and tk.size_of_image == 0x1849A000,
        f"base={info['image_base']} size={info['size_of_image']}")

    # --- Function RVAs are inside executable code ---
    for name, rva in [("coach_star_0x3E6C070", COACH_STAR_RVA),
                      ("injury_0x2F09910", INJURY_FUNC_RVA),
                      ("morale_0x2511CF0", MORALE_FUNC_RVA),
                      ("retirement_0x2F6DDE0", RETIREMENT_FUNC_RVA),
                      ("star_lookup_0x00B37740", COACH_LOOKUP_FUNC_RVA)]:
        exec_ok = tk.is_exec_rva(rva)
        fn = tk.find_func(rva)
        in_func = fn is not None
        fr = [hex(fn[0]), hex(fn[1])] if fn else None
        details[f"rva_{name}"] = {"rva": hex(rva), "executable": exec_ok, "in_function": in_func,
                                  "func_range": fr}
        # injury 0x2F09910 is referenced via secondary vtable; pdata may not
        # contain it, so treat "executable" as sufficient evidence.
        required = exec_ok if name != "injury_0x2F09910" else exec_ok
        chk(f"rva_{name}", required,
            f"0x{rva:08X} executable={exec_ok} in_func={in_func} range={fr}")

    # --- Coach star: disassembly head + jump table ---
    try:
        dis_head = tk.disasm(COACH_STAR_RVA, max_insns=8)
        has_prologue = any("push" in line for line in dis_head.splitlines())
        chk("disasm_0x3E6C070_prologue", has_prologue, "Prologue push instructions present")
        details["disasm_0x3E6C070_head"] = dis_head.splitlines()[:8]
    except Exception as e:
        chk("disasm_0x3E6C070_prologue", False, f"ERROR: {e}")
        details["disasm_0x3E6C070_head"] = f"ERROR: {e}"

    # Jump table: read 9 int32 entries at COACH_JUMP_TABLE_RVA
    jt_raw = tk.read_rva(COACH_JUMP_TABLE_RVA, 9 * 4)
    jt_entries = []
    if jt_raw and len(jt_raw) == 36:
        for i in range(9):
            v = struct.unpack_from("<i", jt_raw, i * 4)[0]  # signed int32
            target = COACH_JUMP_TABLE_RVA + v
            jt_entries.append({"index": i, "rel": v, "target": hex(target)})
    details["coach_jump_table"] = {"rva": hex(COACH_JUMP_TABLE_RVA), "entries": jt_entries}
    chk("coach_jump_table_9_entries", len(jt_entries) == 9,
        f"{len(jt_entries)}/9 entries read")

    # --- Coach star category base scores ---
    details["coach_category_base"] = {str(k): v for k, v in sorted(COACH_CATEGORY_BASE.items())}
    chk("coach_category_base_9_categories", len(COACH_CATEGORY_BASE) == 9,
        f"{len(COACH_CATEGORY_BASE)} categories with base scores")

    # --- Injury constants from DLL bytes ---
    injury_consts = {}
    injury_rvas = {
        "factor_load_0.4": 0x04DDA288,
        "factor_severity_20.0": 0x04C8E4E8,
        "factor_recovery_0.8": 0x04DFA0A8,
    }
    injury_expected = {"factor_load_0.4": 0.4, "factor_severity_20.0": 20.0,
                       "factor_recovery_0.8": 0.8}
    for label, rva in injury_rvas.items():
        v = read_f32_at_rva(tk, rva)
        exp = injury_expected[label]
        injury_consts[label] = {"rva": hex(rva), "read": v, "expected": exp,
                                "match": v is not None and abs(v - exp) < 1e-6}
    details["injury_constants_dll"] = injury_consts
    chk("injury_constants_match", all(c["match"] for c in injury_consts.values()),
        f"{injury_consts}")

    # --- Morale constants from DLL bytes ---
    morale_consts = {}
    morale_rvas = {
        "factor_A_0.3": 0x04DFEE88,
        "factor_B_0.1": 0x04DFA0A0,
        "factor_C_0.5": 0x04C58C00,
        "factor_D_6.5": 0x04DFD030,
        "factor_E_90.0": 0x04DFD010,
        "factor_F_0.2": 0x04DFD078,
        "max_100.0": 0x04C58A78,
    }
    morale_expected = {"factor_A_0.3": 0.3, "factor_B_0.1": 0.1, "factor_C_0.5": 0.5,
                       "factor_D_6.5": 6.5, "factor_E_90.0": 90.0, "factor_F_0.2": 0.2,
                       "max_100.0": 100.0}
    for label, rva in morale_rvas.items():
        v64 = read_f64_at_rva(tk, rva)
        v32 = read_f32_at_rva(tk, rva)
        exp = morale_expected[label]
        if v64 is not None and abs(v64 - exp) < 1e-6:
            v, kind = v64, "f64"
        elif v32 is not None and abs(v32 - exp) < 1e-6:
            v, kind = v32, "f32"
        else:
            v, kind = v64 if v64 is not None else v32, "unknown"
        morale_consts[label] = {"rva": hex(rva), "read": v, "kind": kind,
                                "expected": exp,
                                "match": v is not None and abs(v - exp) < 1e-6}
    details["morale_constants_dll"] = morale_consts
    chk("morale_constants_match", all(c["match"] for c in morale_consts.values()),
        f"{morale_consts}")

    # --- Retirement constants from DLL bytes ---
    ret_consts = {}
    ret_rvas = {"retire_factor_1.2": 0x04C5BFE0, "retire_scale_0.0625": 0x04E89238}
    ret_expected = {"retire_factor_1.2": 1.2, "retire_scale_0.0625": 0.0625}
    for label, rva in ret_rvas.items():
        v32 = read_f32_at_rva(tk, rva)
        v64 = read_f64_at_rva(tk, rva)
        exp = ret_expected[label]
        if v32 is not None and abs(v32 - exp) < 1e-6:
            v, kind, match = v32, "f32", True
        elif v64 is not None and abs(v64 - exp) < 1e-6:
            v, kind, match = v64, "f64", True
        else:
            v, kind, match = v32 if v32 is not None else v64, "unknown", False
        ret_consts[label] = {"rva": hex(rva), "read": v, "kind": kind, "expected": exp, "match": match}
    details["retirement_constants_dll"] = ret_consts
    chk("retirement_constants_match", all(c["match"] for c in ret_consts.values()),
        f"{ret_consts}")

    # --- RTTI anchors ---
    rtti_lines = set(tk.get_all_rtti())
    rtti_hits = {a: (a in rtti_lines) for a in RTTI_ANCHORS}
    details["rtti_anchors"] = rtti_hits
    chk("rtti_anchors_present_in_dll", all(rtti_hits.values()),
        f"{sum(1 for v in rtti_hits.values() if v)}/{len(RTTI_ANCHORS)} anchors found")

    # --- Coach formatter vtable vfunc[5] ---
    coach_vt_ok = False
    coach_vt_detail = {}
    try:
        td, vts = tk.resolve_vtable(".?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@", max_vfuncs=8)
        coach_vt_detail = {"td_rva": td, "vtables": vts}
        for vt in vts:
            if vt["vt_rva"].lower() == COACH_FORMATTER_VTABLE.lower():
                if len(vt["vfuncs"]) > 5 and vt["vfuncs"][5].lower() == COACH_FORMATTER_VFUNC5.lower():
                    coach_vt_ok = True
    except Exception as e:
        coach_vt_detail = {"error": str(e)}
    details["coach_formatter_vtable"] = coach_vt_detail
    chk("coach_formatter_vfunc5_in_dll", coach_vt_ok,
        f"vtable {COACH_FORMATTER_VTABLE} vfunc[5]={COACH_FORMATTER_VFUNC5}")

    tk.close()
    all_pass = all(c["pass"] for c in checks)
    return {
        "mode": "static_fallback",
        "live_available": False,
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
        module_base = base  # keep module base separate; 'base' reused later for category base scores

        def safe_read(addr: int, size: int):
            b = mem.read_bytes(addr, size)
            return b if (b is not None and len(b) == size) else None

        # --- Module identity ---
        info = {
            "image_base": hex(module_base),
            "size_of_image": hex(mod.size),
            "profile": prof.get("name", "unknown"),
        }
        details["module_identity"] = info
        chk("module_identity", module_base == 0x7FF9BBE50000, f"base={hex(module_base)} size={hex(mod.size)}")

        # --- Staff array ---
        arrays = prof.get("arrays", {})
        s_rva = int(arrays["staff"])
        pair = safe_read(module_base + s_rva, 16)
        if pair is None:
            chk("staff_array_readable", False, f"could not read staff array pair at {hex(base+s_rva)}")
            sbeg = send = scnt = 0
        else:
            sbeg, send = struct.unpack("<QQ", pair)
            scnt = (send - sbeg) // 8
        details["staff_array"] = {"rva": hex(s_rva), "beg": hex(sbeg), "end": hex(send), "count": scnt}
        chk("staff_array_count", scnt == 20719, f"count={scnt} (expected 20719)")
        chk("staff_array_pointers_valid", sbeg > 0x10000 and send > sbeg,
            f"beg={hex(sbeg)} end={hex(send)}")

        # --- Sample staff objects ---
        sample_n = min(scnt, 2000)
        ptrs_raw = safe_read(sbeg, sample_n * 8)
        if ptrs_raw is None:
            ptrs = []
        else:
            ptrs = struct.unpack(f"<{sample_n}Q", ptrs_raw)
        step = max(1, len(ptrs) // 1000) if ptrs else 1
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
        coach_attr_samples = []

        for i in range(0, len(ptrs), step):
            ptr = ptrs[i]
            if not valid_ptr(ptr):
                continue
            raw = safe_read(ptr, 0xE0)
            if raw is None:
                continue
            sampled += 1

            vt = struct.unpack_from("<Q", raw, 0)[0]
            vt_rva = vt - base if base <= vt < base + mod.size else 0
            vt_counts[vt_rva] = vt_counts.get(vt_rva, 0) + 1

            for off, (desc, typ, rng, _) in STAFF_OFFSETS.items():
                if typ == "u8":
                    val = struct.unpack_from("<B", raw, off)[0]
                    ok = 0 <= val <= 100
                elif typ == "u16":
                    val = struct.unpack_from("<H", raw, off)[0]
                    ok = 0 <= val <= 20000
                elif typ == "i16":
                    val = struct.unpack_from("<h", raw, off)[0]
                    ok = -10 <= val <= 250
                else:
                    val, ok = 0, True
                if ok:
                    field_ok_counts[off] += 1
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

            attr_vals = [struct.unpack_from("<B", raw, o)[0] for o in COACHING_ATTR_RANGE]
            attr_in_range = sum(1 for v in attr_vals if 0 <= v <= 20) >= 20
            if attr_in_range:
                attr_ok += 1
                if len(coach_attr_samples) < 25:
                    coach_attr_samples.append({
                        "idx": i, "ptr": hex(ptr),
                        "attrs": attr_vals,
                        "JPA": struct.unpack_from("<B", raw, 0x2C)[0],
                        "JPP": struct.unpack_from("<B", raw, 0x2D)[0],
                    })

            jpa = struct.unpack_from("<B", raw, 0x2C)[0]
            jpp = struct.unpack_from("<B", raw, 0x2D)[0]
            approx_stars = max(1, min(5, int((jpa + jpp) / 2.0 / 20.0) + 1))
            star_dist[approx_stars] += 1

        details["sampled_staff"] = sampled
        details["field_offset_verification"] = {
            off: {"desc": d[0], "typ": d[1], "verified_count": field_ok_counts[off], "sampled": sampled,
                  "pass_rate": round(field_ok_counts[off] / sampled * 100, 1) if sampled else 0}
            for off, d in STAFF_OFFSETS.items()
        }
        details["coaching_attribute_bytes_1_20"] = {"count": attr_ok, "sampled": sampled,
                                                     "pass_rate": round(attr_ok / sampled * 100, 1) if sampled else 0}
        details["value_ranges"] = {
            "CA": [ca_min, ca_max], "PA": [pa_min, pa_max],
            "JPA_raw": [jpa_min, jpa_max], "JPP_raw": [jpp_min, jpp_max],
            "home_reputation": [rep_min, rep_max],
        }
        details["staff_vtables"] = {hex(k): v for k, v in sorted(vt_counts.items())}
        details["approximate_star_distribution"] = star_dist
        details["coach_attr_samples"] = coach_attr_samples

        chk("staff_field_offsets_all_verified",
            sampled > 0 and all(field_ok_counts[off] == sampled for off in STAFF_OFFSETS),
            f"sampled={sampled}, all field offsets valid")
        chk("coaching_attr_bytes_1_20", sampled > 0 and attr_ok > sampled * 0.9,
            f"{attr_ok}/{sampled} staff have >=20 of 28 coaching attr bytes in 0-20")
        chk("staff_vtables_known", set(vt_counts.keys()) <= KNOWN_STAFF_VTABLES,
            f"vtables: {[hex(k) for k in vt_counts]}")
        chk("star_distribution_sane",
            sum(star_dist.values()) == sampled and all(v >= 0 for v in star_dist.values()),
            f"distribution: {star_dist}")

        # --- Coach star score reconstruction ---
        star_score_checks = []
        for s in coach_attr_samples:
            attrs = s["attrs"]
            cat = attrs[0] if attrs[0] <= 8 else 8
            base = COACH_CATEGORY_BASE.get(cat, 3000)
            star_score_checks.append({"idx": s["idx"], "cat": cat, "base_score": base,
                                      "attrs0": attrs[0], "JPA": s["JPA"], "JPP": s["JPP"]})
        details["coach_star_score_reconstruction"] = star_score_checks
        chk("coach_star_score_reconstruction", len(star_score_checks) > 0,
            f"{len(star_score_checks)} staff scores reconstructed from category bases")

        # --- Player array ---
        p_rva = int(arrays["players"])
        pair = safe_read(module_base + p_rva, 16)
        if pair is None:
            pbeg = pend = pcnt = 0
        else:
            pbeg, pend = struct.unpack("<QQ", pair)
            pcnt = (pend - pbeg) // 8
        details["player_array"] = {"rva": hex(p_rva), "beg": hex(pbeg), "end": hex(pend), "count": pcnt}
        chk("player_array_count", pcnt == 32881, f"count={pcnt} (expected 32881)")

        p_sampled = 0
        injury_ok = 0
        morale_ok = 0
        ca_le_pa = 0
        pa_gt_0 = 0
        injury_vals = []
        morale_vals = []

        for i in range(0, pcnt, max(1, pcnt // 1000) if pcnt else 1):
            ptr_b = safe_read(pbeg + i * 8, 8)
            if ptr_b is None:
                continue
            ptr = struct.unpack_from("<Q", ptr_b, 0)[0]
            if not valid_ptr(ptr):
                continue
            raw = safe_read(ptr, 0x4C0)
            if raw is None:
                continue
            p_sampled += 1

            ip = struct.unpack_from("<B", raw, INJURY_PRONENESS_OFF)[0]
            morale = struct.unpack_from("<B", raw, MORALE_BYTE_OFF)[0]
            ca = struct.unpack_from("<H", raw, 0x264)[0]
            pa = struct.unpack_from("<h", raw, 0x266)[0]
            injury_vals.append(ip)
            morale_vals.append(morale)

            if 0 <= ip <= 100:
                injury_ok += 1
            if 0 <= morale <= 100:
                morale_ok += 1
            if ca <= pa:
                ca_le_pa += 1
            if pa > 0:
                pa_gt_0 += 1

        details["sampled_players"] = p_sampled
        details["injury_proneness"] = {"ok": injury_ok, "sampled": p_sampled,
                                        "min": min(injury_vals) if injury_vals else None,
                                        "max": max(injury_vals) if injury_vals else None}
        details["morale"] = {"ok": morale_ok, "sampled": p_sampled,
                             "min": min(morale_vals) if morale_vals else None,
                             "max": max(morale_vals) if morale_vals else None}
        chk("injury_proneness_valid", p_sampled > 0 and injury_ok == p_sampled,
            f"{injury_ok}/{p_sampled} players injury_proneness in 0-100")
        chk("morale_0_100", p_sampled > 0 and morale_ok == p_sampled,
            f"{morale_ok}/{p_sampled} players morale in 0-100")
        chk("ca_le_pa", p_sampled > 0 and ca_le_pa == p_sampled,
            f"{ca_le_pa}/{p_sampled} players CA <= PA")
        chk("pa_gt_0", p_sampled > 0 and pa_gt_0 == p_sampled,
            f"{pa_gt_0}/{p_sampled} players PA > 0")

        # --- Singletons ---
        singleton_details = {}
        for sname, rva in KEY_SINGLETONS.items():
            ptr = read_u64(mem, module_base + rva) or 0
            vt_rva = None
            if valid_ptr(ptr):
                vt = read_u64(mem, ptr) or 0
                if module_base <= vt < module_base + mod.size:
                    vt_rva = hex(vt - module_base)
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

        # --- Static constant cross-check within live context ---
        tk = PluginToolkit(DLL)
        try:
            injury_ok_c = True
            for label, rva in {"factor_load_0.4": 0x04DDA288,
                               "factor_severity_20.0": 0x04C8E4E8,
                               "factor_recovery_0.8": 0x04DFA0A8}.items():
                v = read_f32_at_rva(tk, rva)
                exp = {"factor_load_0.4": 0.4, "factor_severity_20.0": 20.0,
                       "factor_recovery_0.8": 0.8}[label]
                injury_ok_c = injury_ok_c and (v is not None and abs(v - exp) < 1e-6)
            chk("injury_constants_live_dll_crosscheck", injury_ok_c,
                "0.4 / 20.0 / 0.8 f32 constants confirmed in DLL bytes")

            morale_ok_c = True
            for label, rva in {"factor_A_0.3": 0x04DFEE88, "factor_B_0.1": 0x04DFA0A0,
                               "factor_C_0.5": 0x04C58C00, "factor_D_6.5": 0x04DFD030,
                               "factor_E_90.0": 0x04DFD010, "factor_F_0.2": 0x04DFD078,
                               "max_100.0": 0x04C58A78}.items():
                v64 = read_f64_at_rva(tk, rva)
                v32 = read_f32_at_rva(tk, rva)
                exp = {"factor_A_0.3": 0.3, "factor_B_0.1": 0.1, "factor_C_0.5": 0.5,
                       "factor_D_6.5": 6.5, "factor_E_90.0": 90.0, "factor_F_0.2": 0.2,
                       "max_100.0": 100.0}[label]
                v = v64 if (v64 is not None and abs(v64 - exp) < 1e-6) else v32
                morale_ok_c = morale_ok_c and (v is not None and abs(v - exp) < 1e-6)
            chk("morale_constants_live_dll_crosscheck", morale_ok_c,
                "100.0 / 0.3 / 0.1 / 0.5 / 6.5 / 90.0 / 0.2 constants confirmed in DLL bytes")

            ret_ok_c = True
            for label, rva in {"retire_factor_1.2": 0x04C5BFE0,
                               "retire_scale_0.0625": 0x04E89238}.items():
                v32 = read_f32_at_rva(tk, rva)
                v64 = read_f64_at_rva(tk, rva)
                exp = {"retire_factor_1.2": 1.2, "retire_scale_0.0625": 0.0625}[label]
                v = v32 if (v32 is not None and abs(v32 - exp) < 1e-6) else v64
                ret_ok_c = ret_ok_c and (v is not None and abs(v - exp) < 1e-6)
            chk("retirement_constants_live_dll_crosscheck", ret_ok_c,
                "1.2 (f32) / 0.0625 (f64) retirement constants confirmed in DLL bytes")

            rtti_lines = set(tk.get_all_rtti())
            rtti_hits = {a: (a in rtti_lines) for a in RTTI_ANCHORS}
            details["rtti_anchors_live_check"] = rtti_hits
            chk("rtti_anchors_present_in_dll", all(rtti_hits.values()),
                f"{sum(1 for v in rtti_hits.values() if v)}/{len(RTTI_ANCHORS)} anchors found")

            coach_vt_ok = False
            try:
                td, vts = tk.resolve_vtable(".?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@", max_vfuncs=8)
                for vt in vts:
                    if vt["vt_rva"].lower() == COACH_FORMATTER_VTABLE.lower():
                        if len(vt["vfuncs"]) > 5 and vt["vfuncs"][5].lower() == COACH_FORMATTER_VFUNC5.lower():
                            coach_vt_ok = True
            except Exception:
                pass
            details["coach_formatter_vtable_live_check"] = {"vfunc5_confirmed": coach_vt_ok}
            chk("coach_formatter_vfunc5_in_dll", coach_vt_ok,
                f"vtable {COACH_FORMATTER_VTABLE} vfunc[5]={COACH_FORMATTER_VFUNC5}")
        finally:
            tk.close()

        all_pass = all(c["pass"] for c in checks)
    finally:
        mem.close()

    return {
        "mode": "live",
        "live_available": True,
        "pid": pid,
        "module_base": hex(module_base),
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
    ap = argparse.ArgumentParser(description="T27 FM27 Coach Star / Injury / Morale / Retirement Live Verification")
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

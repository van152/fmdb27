#!/usr/bin/env python3
"""Wave 1 Serialized Dynamic Collector for FM27 (build 26797085).

Uses capstone-verified 70-byte Win32 x64 batch trampoline (VirtualAllocEx +
CreateRemoteThread) for zero-CUA direct native function oracle calls, plus
fresh live dumps of all players, clubs, staff, contracts, agents, singletons,
and role registry.
"""
from __future__ import annotations

import ctypes
import json
import pathlib
import struct
import sys
import time
import traceback

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fmrte" + "/" + "fmrte2.0")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fmrte" + "/" + "fmrte2.0" + "/" + "research")

from t38_kernel import Kernel, k32  # noqa: E402
import t25_live_broker as broker  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave1")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MEM_COMMIT_RESERVE = 0x3000
MEM_RELEASE = 0x8000
PAGE_EXECUTE_READWRITE = 0x40

k32.VirtualAllocEx.restype = ctypes.c_void_p
k32.VirtualAllocEx.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32,
]
k32.VirtualFreeEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32]
k32.WriteProcessMemory.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t),
]
k32.CreateRemoteThread.restype = ctypes.c_void_p
k32.CreateRemoteThread.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
]
k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]


def build_batch_trampoline() -> bytes:
    prolog = bytes([
        0x53,                   # push rbx
        0x56,                   # push rsi
        0x57,                   # push rdi
        0x48, 0x83, 0xEC, 0x20, # sub rsp, 0x20
        0x48, 0x8B, 0x39,       # mov rdi, [rcx+0x00] ; count
        0x48, 0x8B, 0x71, 0x08, # mov rsi, [rcx+0x08] ; entries
    ])
    body = bytes([
        0x48, 0x8B, 0x4E, 0x00,             # mov rcx, [rsi+0x00]
        0x48, 0x8B, 0x56, 0x08,             # mov rdx, [rsi+0x08]
        0x4C, 0x8B, 0x46, 0x10,             # mov r8,  [rsi+0x10]
        0x4C, 0x8B, 0x4E, 0x18,             # mov r9,  [rsi+0x18]
        0x48, 0x8B, 0x46, 0x20,             # mov rax, [rsi+0x20]
        0xFF, 0xD0,                         # call rax
        0x48, 0x89, 0x46, 0x28,             # mov [rsi+0x28], rax
        0x66, 0x48, 0x0F, 0x7E, 0x46, 0x30, # movq [rsi+0x30], xmm0
        0x48, 0x83, 0xC6, 0x40,             # add rsi, 0x40
        0x48, 0xFF, 0xCF,                   # dec rdi
    ])
    epilog = bytes([
        0x48, 0x83, 0xC4, 0x20, # add rsp, 0x20
        0x5F,                   # pop rdi
        0x5E,                   # pop rsi
        0x5B,                   # pop rbx
        0x31, 0xC0,             # xor eax, eax
        0xC3,                   # ret
    ])
    jz_disp = len(body) + 2
    jmp_disp = -(3 + 2 + len(body) + 2) & 0xFF
    loop = bytes([0x48, 0x85, 0xFF, 0x74, jz_disp]) + body + bytes([0xEB, jmp_disp])
    return prolog + loop + epilog


def raw_write(hproc, addr: int, data: bytes):
    written = ctypes.c_size_t(0)
    ok = k32.WriteProcessMemory(hproc, addr, data, len(data), ctypes.byref(written))
    if not ok or written.value != len(data):
        raise OSError(f"WriteProcessMemory({addr:#x}, {len(data)}) failed: err={ctypes.get_last_error()}")


class NativeOracle:
    def __init__(self, k: Kernel, page_size: int = 0x200000):
        self.k = k
        self.page_size = page_size
        self.base = k32.VirtualAllocEx(
            k.h, None, page_size, MEM_COMMIT_RESERVE, PAGE_EXECUTE_READWRITE
        )
        assert self.base, f"VirtualAllocEx failed: {ctypes.get_last_error()}"
        self.code_addr = self.base
        self.header_addr = self.base + 0x100
        self.entries_addr = self.base + 0x200
        self.data_addr = self.base + 0x80000  # 1.5 MB scratch for input structs
        self.data_cursor = self.data_addr
        raw_write(k.h, self.code_addr, build_batch_trampoline())

    def reset_data(self):
        self.data_cursor = self.data_addr

    def alloc_bytes(self, blob: bytes, align: int = 16) -> int:
        addr = (self.data_cursor + (align - 1)) & ~(align - 1)
        end = addr + len(blob)
        assert end < self.base + self.page_size, "Oracle scratch page overflow"
        raw_write(self.k.h, addr, blob)
        self.data_cursor = end
        return addr

    def run_batch(self, calls: list[tuple[int, int, int, int, int]], timeout_ms: int = 15000):
        if not calls:
            return []
        max_entries = (self.data_addr - self.entries_addr) // 64
        results = []
        for start in range(0, len(calls), max_entries):
            chunk = calls[start : start + max_entries]
            buf = bytearray()
            for fn, a1, a2, a3, a4 in chunk:
                buf.extend(struct.pack("<QQQQQQQQ", a1, a2, a3, a4, fn, 0, 0, 0))
            raw_write(self.k.h, self.entries_addr, bytes(buf))
            raw_write(self.k.h, self.header_addr, struct.pack("<QQ", len(chunk), self.entries_addr))
            ht = k32.CreateRemoteThread(
                self.k.h, None, 0, self.code_addr, self.header_addr, 0, None
            )
            assert ht, f"CreateRemoteThread failed: {ctypes.get_last_error()}"
            w = k32.WaitForSingleObject(ht, timeout_ms)
            k32.CloseHandle(ht)
            if w != 0:
                raise RuntimeError(f"Batch oracle timeout/error: wait={w}")
            raw_out = self.k.read(self.entries_addr, len(chunk) * 64)
            for i in range(len(chunk)):
                rax, xmm0 = struct.unpack_from("<QQ", raw_out, i * 64 + 0x28)
                results.append((rax, xmm0))
        return results

    def close(self):
        if self.base:
            k32.VirtualFreeEx(self.k.h, self.base, 0, MEM_RELEASE)
            self.base = 0


def valid_ptr(p: int) -> bool:
    return 0x10000 <= p < 0x00007FFFFFFFFFFF


def safe_read(k: Kernel, addr: int, size: int) -> bytes:
    try:
        return k.read(addr, size)
    except Exception:
        return b""


def collect_role_registry(k: Kernel, gp_base: int):
    rbeg, rend = struct.unpack("<QQ", k.read(gp_base + 0x587ED58, 16))
    size = rend - rbeg if rend >= rbeg and valid_ptr(rbeg) else 0
    rec_count = size // 0x58 if size > 0 else 0
    raw = safe_read(k, rbeg, min(size, 0x200000)) if size > 0 else b""
    (OUT_DIR / "role_registry_raw.bin").write_bytes(raw)
    records = []
    for i in range(min(rec_count, len(raw) // 0x58)):
        chunk = raw[i * 0x58 : (i + 1) * 0x58]
        u32s = list(struct.unpack("<22I", chunk))
        f32s = [round(x, 5) if abs(x) < 1e6 else None for x in struct.unpack("<22f", chunk)]
        u64s = [hex(x) for x in struct.unpack("<11Q", chunk)]
        # Probe if any u64 inside record points to sub-arrays or strings
        derefs = {}
        for qi in range(11):
            qv = struct.unpack_from("<Q", chunk, qi * 8)[0]
            if valid_ptr(qv):
                d = safe_read(k, qv, 64)
                if d:
                    derefs[f"+{qi*8:#x}"] = d.hex()
        records.append({
            "index": i,
            "addr": hex(rbeg + i * 0x58),
            "key_u32": u32s[0],
            "u32": u32s,
            "f32": f32s,
            "u64": u64s,
            "derefs_64b": derefs,
        })
    neighbors = {}
    nb_raw = safe_read(k, gp_base + 0x587ED00, 0x100)
    for off in range(0, len(nb_raw), 8):
        val = struct.unpack_from("<Q", nb_raw, off)[0]
        neighbors[hex(0x587ED00 + off)] = hex(val)
    return {
        "beg": hex(rbeg),
        "end": hex(rend),
        "byte_len": size,
        "stride": 0x58,
        "count_0x58": rec_count,
        "remainder": size % 0x58 if size > 0 else 0,
        "neighbors": neighbors,
        "records": records,
    }


def collect_staff_and_managers(k: Kernel, gp_base: int, gp_size: int):
    out = {}
    # 1. Staff pointer array at 0x587B900
    sbeg, send = struct.unpack("<QQ", k.read(gp_base + 0x587B900, 16))
    staff_count = (send - sbeg) // 8 if valid_ptr(sbeg) and send >= sbeg else 0
    staff_rows = []
    if staff_count > 0:
        ptrs_raw = safe_read(k, sbeg, min(staff_count, 5000) * 8)
        ptrs = struct.unpack(f"<{len(ptrs_raw)//8}Q", ptrs_raw)
        for ptr in ptrs[:3000]:
            if not valid_ptr(ptr):
                continue
            blob = safe_read(k, ptr, 0x120)
            if len(blob) < 0x100:
                continue
            vt = struct.unpack_from("<Q", blob, 0)[0]
            vt_rva = hex(vt - gp_base) if gp_base <= vt < gp_base + gp_size else None
            staff_rows.append({
                "ptr": hex(ptr),
                "vt_rva": vt_rva,
                "jpa_2c": blob[0x2C],
                "jpp_2d": blob[0x2D],
                "people_mgmt_2e": blob[0x2E],
                "physio_30": blob[0x30],
                "sports_sci_31": blob[0x31],
                "ca_da": struct.unpack_from("<H", blob, 0xDA)[0],
                "pa_dc": struct.unpack_from("<H", blob, 0xDC)[0],
                "raw_20_60": blob[0x20:0x60].hex(),
            })
    out["staff_total"] = staff_count
    out["staff_sampled"] = len(staff_rows)
    (OUT_DIR / "staff_live_3000.json").write_text(
        json.dumps({"total": staff_count, "sampled": len(staff_rows), "staff": staff_rows}, separators=(",", ":")),
        encoding="utf-8",
    )

    # 2. Check key manager singletons with FRESH module base (fixes T26 stale-base bug)
    mgr_rvas = {
        "FINANCE_MANAGER": 0x587C600,
        "BOARD_TAKEOVER_MANAGER": 0x587C6F8,
        "TRANSFER_MANAGER": 0x586CA40,
        "TACTICS_MANAGER": 0x586F940,
        "TRAINING_MANAGER": 0x586BEE8,
        "RETIREMENT_MANAGER": 0x586F870,
        "GAME_UI": 0x587C470,
    }
    mgr_info = {}
    for name, rva in mgr_rvas.items():
        ptr = struct.unpack("<Q", k.read(gp_base + rva, 8))[0]
        vt_rva = None
        if valid_ptr(ptr):
            vt = struct.unpack("<Q", safe_read(k, ptr, 8) or b"\x00" * 8)[0]
            if gp_base <= vt < gp_base + gp_size:
                vt_rva = hex(vt - gp_base)
        mgr_info[name] = {"rva": hex(rva), "ptr": hex(ptr), "vtable_rva": vt_rva}
    out["managers"] = mgr_info

    # 3. Walk CONTRACT & AGENT pools from pools_live.json (freshly captured by broker)
    pools_path = OUT_DIR / "live_snapshot" / "pools_live.json"
    if pools_path.exists():
        pools = json.loads(pools_path.read_text(encoding="utf-8"))
        interesting = {}
        for pname, pinfo in pools.items():
            low = pname.lower()
            if any(kw in low for kw in ["contract", "agent", "injury", "scout", "report", "role", "tactic", "transfer", "promise", "finance", "medical"]):
                interesting[pname] = pinfo
        out["interesting_pools"] = interesting

        # Dump live samples from CONTRACT and AGENT pools using chunk/slot walk
        # MEMORY_POOL layout (per T25 fix): +0x00 vtable, +0x08 slot_size?, check actual header
        for target_kw, out_name in [("contract", "contracts_pool_live.json"), ("agent", "agents_pool_live.json"), ("injury", "injuries_pool_live.json")]:
            matched = [(n, info) for n, info in pools.items() if target_kw in n.lower() and info.get("used", 0) > 0]
            dumped = []
            for pname, info in matched[:5]:
                rva_i = int(info["rva"], 16) if isinstance(info.get("rva"), str) else info.get("rva", 0)
                if not rva_i:
                    continue
                hdr = safe_read(k, gp_base + rva_i, 0x48)
                dumped.append({
                    "pool_name": pname,
                    "rva": hex(rva_i),
                    "used": info.get("used"),
                    "capacity": info.get("capacity"),
                    "slot_size": info.get("slot_size"),
                    "hdr_hex": hdr.hex(),
                })
            (OUT_DIR / out_name).write_text(json.dumps(dumped, indent=2), encoding="utf-8")
    return out


def collect_oracles_pure(oracle: NativeOracle, gp_base: int, live_players_p69: list[dict]):
    out = {}

    # 1. 0x0175C030 Position Slot Penalty (234 combinations)
    oracle.reset_data()
    b1_ptr = oracle.alloc_bytes(b"\x00" * 16)
    b2_ptr = oracle.alloc_bytes(b"\x00" * 16)
    fn_pen = gp_base + 0x0175C030
    pen_inputs, pen_calls = [], []
    masks = [0, 1, 2, 3, 4, 7, 8, 0xF, 0x15, 0x1F, 0x3F, 0x55, 0x7F, 0xFF, 0x1FF, 0x3FF, 0x7FF, 0x3FFF]
    sums = [0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 140]
    for m in masks:
        for s in sums:
            pen_inputs.append((m, s))
            pen_calls.append((fn_pen, s, m, b1_ptr, b2_ptr))
    pen_res = oracle.run_batch(pen_calls)
    out["pos_slot_penalty_0x0175C030"] = [
        {"mask": m, "sum_minus_10": s, "penalty": rax & 0xFFFFFFFF}
        for (m, s), (rax, _) in zip(pen_inputs, pen_res)
    ]

    # 2. 0x017590D0 Native CA/RCA Solver — Synthetic Sweeps
    oracle.reset_data()
    fn_ca = gp_base + 0x017590D0
    synth_cases, synth_calls = [], []

    def make_person_block(pos15: list[int], attrs54: list[int]) -> bytes:
        return b"\x00" * 8 + bytes(pos15) + bytes(attrs54) + b"\x00" * 16

    for pos_name, pos_idx in [("GK", 0), ("DC", 3), ("MC", 7), ("ST", 12)]:
        for base_attr in [50, 70, 85]:
            for wf in [1, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100]:
                pos15 = [1] * 15
                pos15[pos_idx] = 20
                attrs = [base_attr] * 54
                attrs[24] = wf
                attrs[25] = 100
                ptr = oracle.alloc_bytes(make_person_block(pos15, attrs))
                synth_cases.append({
                    "suite": "weak_foot_sweep", "pos": pos_name, "pos_idx": pos_idx,
                    "base_attr": base_attr, "left_foot": wf, "right_foot": 100,
                })
                synth_calls.append((fn_ca, ptr, 150, pos_idx, 0))

    for a_idx in range(54):
        pos15 = [1] * 15
        pos15[12] = 20
        attrs = [60] * 54
        attrs[24] = 50
        attrs[25] = 100
        attrs[a_idx] = 90
        ptr = oracle.alloc_bytes(make_person_block(pos15, attrs))
        synth_cases.append({"suite": "st_single_attr_bump", "pos_idx": 12, "attr_idx": a_idx, "base": 60, "val": 90})
        synth_calls.append((fn_ca, ptr, 150, 12, 0))

    for extra_pos in [0, 1, 2, 3, 5, 8, 12]:
        pos15 = [1] * 15
        pos15[12] = 20
        added = 0
        for p_i in [10, 9, 11, 7, 6, 8, 5, 3, 2, 4, 13, 14]:
            if added >= extra_pos:
                break
            pos15[p_i] = 20
            added += 1
        attrs = [70] * 54
        attrs[24] = 60
        attrs[25] = 100
        ptr = oracle.alloc_bytes(make_person_block(pos15, attrs))
        synth_cases.append({"suite": "multi_pos_sweep", "extra_20_positions": extra_pos, "pos15": pos15})
        synth_calls.append((fn_ca, ptr, 150, 12, 0))

    ca_res = oracle.run_batch(synth_calls)
    for case, (rax, _) in zip(synth_cases, ca_res):
        case["native_rca"] = rax & 0xFFFF
    out["ca_solver_0x017590D0_synthetic"] = synth_cases

    # 3. 0x017590D0 & 0x0175CC50 on 500 REAL LIVE PLAYERS!
    if live_players_p69:
        oracle.reset_data()
        live_calls_90d0, live_calls_cc50, live_meta = [], [], []
        fn_best = gp_base + 0x0175CC50
        for lp in live_players_p69[:500]:
            blob = bytes.fromhex(lp["person_block_hex"])
            ptr = oracle.alloc_bytes(blob)
            live_meta.append(lp)
            live_calls_90d0.append((fn_ca, ptr, lp["ca"], lp["best_pos_idx"], 0))
            live_calls_cc50.append((fn_best, ptr, lp["ca"], 0, 0))
        res_90d0 = oracle.run_batch(live_calls_90d0)
        res_cc50 = oracle.run_batch(live_calls_cc50)
        out["live_players_native_ca_oracle_500"] = [
            {
                "uid": m["uid"],
                "stored_ca": m["ca"],
                "stored_pa": m["pa"],
                "best_pos_idx": m["best_pos_idx"],
                "native_0x017590D0_rca": r1 & 0xFFFF,
                "native_0x0175CC50_best_rca": r2 & 0xFFFF,
                "valuation_0x1f4": m.get("valuation"),
            }
            for m, (r1, _), (r2, _) in zip(live_meta, res_90d0, res_cc50)
        ]

    return out


def main():
    t0 = time.time()
    summary = {"timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "errors": []}
    k = Kernel.attach("fm.exe")
    try:
        mods = k.modules()
        gp_base, gp_size = mods["game_plugin.dll"]
        dt = struct.unpack("<I", k.read(gp_base + 0x58268E0, 4))[0]
        summary["pid"] = k.pid
        summary["game_plugin_base"] = hex(gp_base)
        summary["game_plugin_size"] = hex(gp_size)
        summary["current_date_raw"] = dt
        summary["current_date_str"] = f"{(dt>>16)&0xFFFF:04d}-d{dt&0x1FF:03d}"

        # 1. Role registry live capture
        role_data = collect_role_registry(k, gp_base)
        (OUT_DIR / "role_registry_live.json").write_text(
            json.dumps(role_data, indent=2), encoding="utf-8"
        )
        summary["role_registry_count_0x58"] = role_data["count_0x58"]

        # 2. Broker snapshot — capture ALL live players (up to 15,000) & 5,000 clubs!
        live_players_p69 = []
        try:
            snap_dir = OUT_DIR / "live_snapshot"
            broker.capture_snapshot(snap_dir, pid=k.pid, max_players=15000, max_clubs=5000)
            meta = json.loads((snap_dir / "meta.json").read_text(encoding="utf-8"))
            summary["broker_snapshot"] = {
                "date": meta.get("current_date_str"),
                "pools_total_read": meta.get("pools_total_read"),
                "pools_nonzero_used": meta.get("pools_nonzero_used"),
                "players_sampled": meta.get("players_sampled"),
                "clubs_sampled": meta.get("clubs_sampled"),
                "arrays": meta.get("arrays"),
            }
            pbin = snap_dir / "players_sample.bin"
            pidx = snap_dir / "players_index.json"
            if pbin.exists() and pidx.exists():
                raw_p = pbin.read_bytes()
                idx_list = json.loads(pidx.read_text(encoding="utf-8"))
                corpus = []
                for rec in idx_list:
                    off = rec.get("bin_offset", 0)
                    sz = rec.get("size", 0x3C8)
                    if off + 0x3C0 > len(raw_p):
                        continue
                    blob = raw_p[off : off + sz]
                    pos15 = list(blob[0x150:0x15F])
                    attrs54 = list(blob[0x15F:0x195])
                    ca, pa = struct.unpack_from("<Hh", blob, 0x264)
                    rep_cur, rep_home, rep_world = struct.unpack_from("<hhh", blob, 0x25E)
                    val_i32 = struct.unpack_from("<i", blob, 0x1F4)[0]
                    ppm_u64 = struct.unpack_from("<Q", blob, 0x348)[0]
                    cons = blob[0x18B]
                    imp_m = blob[0x18E]
                    vers = blob[0x190]
                    height = struct.unpack_from("<H", blob, 0x22E)[0]
                    uid = rec.get("uid", struct.unpack_from("<I", blob, 0x294)[0])
                    best_p = max([i for i in range(15) if i != 1], key=lambda i: pos15[i])
                    corpus.append({
                        "uid": uid, "ptr": rec.get("ptr"), "ca": ca, "pa": pa,
                        "rep_cur": rep_cur, "rep_home": rep_home, "rep_world": rep_world,
                        "valuation": val_i32, "ppm_mask": hex(ppm_u64),
                        "consistency_raw": cons, "imp_matches_raw": imp_m,
                        "versatility_raw": vers, "height_u16": height,
                        "left_foot_raw": attrs54[24], "right_foot_raw": attrs54[25],
                        "best_pos_idx": best_p, "pos15": pos15, "attrs54": attrs54,
                    })
                    if len(live_players_p69) < 500 and 1 <= ca <= 200:
                        live_players_p69.append({
                            "uid": uid, "ca": ca, "pa": pa, "best_pos_idx": best_p,
                            "valuation": val_i32,
                            "person_block_hex": blob[0x148 : 0x148 + 96].hex(),
                        })
                (OUT_DIR / "players_corpus_all.json").write_text(
                    json.dumps({"count": len(corpus), "players": corpus}, separators=(",", ":")),
                    encoding="utf-8",
                )
                summary["players_corpus_count"] = len(corpus)
        except Exception as e:
            summary["errors"].append(f"broker_snapshot: {e}\n{traceback.format_exc()}")

        # 3. Staff, managers, and contract/agent/injury pools
        try:
            sm_info = collect_staff_and_managers(k, gp_base, gp_size)
            summary["staff_and_managers"] = {
                "staff_total": sm_info["staff_total"],
                "staff_sampled": sm_info["staff_sampled"],
                "managers": sm_info["managers"],
                "interesting_pools_count": len(sm_info.get("interesting_pools", {})),
            }
            (OUT_DIR / "managers_and_pools_meta.json").write_text(
                json.dumps(sm_info, indent=2), encoding="utf-8"
            )
        except Exception as e:
            summary["errors"].append(f"staff_and_managers: {e}\n{traceback.format_exc()}")

        # 4. Direct Native Oracles via verified 70-byte x64 batch trampoline
        oracle = NativeOracle(k)
        try:
            oracles = collect_oracles_pure(oracle, gp_base, live_players_p69)
            (OUT_DIR / "native_oracles_wave1.json").write_text(
                json.dumps(oracles, indent=2), encoding="utf-8"
            )
            summary["oracle_counts"] = {kk: len(vv) for kk, vv in oracles.items()}
        finally:
            oracle.close()

    finally:
        k.close()

    summary["elapsed_s"] = round(time.time() - t0, 2)
    (OUT_DIR / "wave1_capture_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

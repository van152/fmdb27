#!/usr/bin/env python3
"""Read-only live verifier & generator for FM27 Global Singletons + Active Object Pools.

Safety guarantees:
- Read-only Win32 OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION) ONLY via t25_live_broker.
- Global FileLock(LOCK_PATH) ensures concurrency=1 across all agents.
- RAM watchdog aborts if free physical RAM < 6 GB.
- Only reads small writable PE sections (~1.07 MB total) + tiny 8B..64KB probes.
- Never attaches a debugger, never sets breakpoints, never writes memory, never dumps GBs.
"""
from __future__ import annotations

import json
import re
import struct
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
from t25_live_broker import FileLock, LOCK_PATH, connect_fm, valid_ptr, free_ram_gb

OUT_DIR = Path(r"<fm27game>/tracks/t25_live_singletons_pools/out")
POOLS_CATALOG_JSON = Path(r"<work-root>/fmrte/fmrte2.0/research/pools_transfer/fm27_object_pools.json")
SNAPSHOT_POOLS_JSON = Path(r"<fm27game>/runtime/live_t25/snapshot_t0/pools_live.json")


def demangle_msvc_simple(mangled: str) -> str:
    if not mangled or not mangled.startswith(".?A"):
        return mangled
    body = mangled[4:]
    if body.endswith("@@"):
        body = body[:-2]
    parts = [p for p in body.split("@") if p]
    if not parts:
        return mangled
    if parts[0].startswith("?$"):
        tname = parts[0][2:]
        rest = parts[1:]
        return f"{tname}<{', '.join(rest)}>"
    return "::".join(reversed(parts))


def classify_domain(name: str) -> str:
    u = name.upper()
    rules = [
        ("Match & Tactics", ["MATCH", "TACTIC", "SET_PIECE", "PITCH", "SIMATCH", "HIGHLIGHT", "REPLAY", "REFEREE", "INJURY", "GOAL", "PLAYING", "LINEUP", "FORMATION"]),
        ("Transfers & Contracts", ["TRANSFER", "CONTRACT", "LOAN", "AGENT", "OFFER", "BID", "CLAUSE", "SQUAD_REGISTRATION", "WORK_PERMIT", "DRAFT", "TRIAL", "SIGNING", "TRADE"]),
        ("Scouting & Recruitment", ["SCOUT", "RECRUIT", "SHORTLIST", "KNOWLEDGE", "ANALYST", "DATA_HUB", "ASSIGNMENT", "TARGET_DATA"]),
        ("Finance & Board", ["FINANCE", "FINANCIAL", "BOARD", "TAKEOVER", "SPONSOR", "BUDGET", "FFP", "OWNER", "EXPECTATION", "CLUB_VISION", "WAGE", "DEBT", "INCOME", "EXPEND", "COEFFICIENT"]),
        ("Training & Youth", ["TRAINING", "YOUTH", "INTAKE", "MENTOR", "ACADEMY", "DEVELOPMENT", "COACHING", "NEWGEN", "RECOVERY"]),
        ("Schedule & Competitions", ["CALENDAR", "FIXTURE", "COMP", "SCHEDULE", "DATE", "EVENT_MANAGER", "SEASON", "STAGE", "DRAW", "LEAGUE", "CUP", "TABLE", "ROUND", "GROUP", "DERBY", "DIVISION"]),
        ("Media & Press & News", ["MEDIA", "NEWS", "PRESS", "SOCIAL", "INTERVIEW", "JOURNALIST", "INBOX", "MAIL", "COMMENT", "HEADLINE", "RUMOUR"]),
        ("Awards & History & Records", ["AWARD", "ACHIEVEMENT", "HALL_OF_FAME", "HOF_", "RECORD", "HISTORY", "TROPHY", "LANDMARK", "MILESTONE", "RETIRE", "STAT", "CAREER", "HONOUR", "SNAPSHOT"]),
        ("National Teams & International", ["INTERNATIONAL", "NATION", "WORLD_CUP", "CONTINENT"]),
        ("Players, Staff, Clubs & Dynamics", ["AI_", "DYNAMIC", "MORALE", "PROMISE", "INTERACTION", "TALK", "MEETING", "BACKROOM", "ADVICE", "STAFF", "HUMAN", "AWOL", "DISCIPLIN", "SQUAD", "PLAYER", "NON_PLAYER", "PERSON", "CLUB", "TEAM", "MANAGER", "HAPPINESS", "UNHAPPINESS", "RELATIONSHIP", "OPINION", "JOB", "STADIUM", "CITY", "KIT", "POSITION", "RESPONSIBILITY"]),
        ("UI & Graphics & Audio", ["UI", "WIDGET", "SCREEN", "PANEL", "SKIN", "GRAPHICS", "RENDER", "ANIM", "AUDIO", "SOUND", "CAMERA", "SCENE", "SHADER", "FONT", "INPUT", "CURSOR", "WINDOW", "DIALOG", "TOOLTIP", "NAVIGAT", "FILTER"]),
        ("Database & Save & Core", ["DATABASE", "SAVE", "GAME", "WORLD", "MEMORY", "THREAD", "JOB", "FILE", "RESOURCE", "STRING", "LANGUAGE", "LOCALIS", "TRANSLAT", "CONFIG", "PREF", "APP", "SYSTEM", "AUDIT", "LOG", "PROFIL", "TIME", "NET", "MULTIPLAYER", "STEAM", "EPIC", "PLATFORM", "DISTRIBUTION", "WORKSHOP", "PATCHER", "EDITOR"]),
    ]
    for cat, kws in rules:
        if any(kw in u for kw in kws):
            return cat
    return "Core / Other"


def get_vtable_vfuncs(tk: PluginToolkit, vt_rva: int, max_vfuncs: int = 32) -> list[str]:
    off = tk.rva2off(vt_rva)
    if off is None:
        return []
    vfuncs = []
    for k in range(max_vfuncs):
        if off + (k + 1) * 8 > len(tk.mm):
            break
        q = struct.unpack_from("<Q", tk.mm, off + k * 8)[0]
        r = q - tk.image_base
        if tk.is_exec_rva(r):
            vfuncs.append(hex(r))
        else:
            break
    return vfuncs


def parse_pool_at(buf: bytes, off: int) -> dict | None:
    if off + 0x50 > len(buf):
        return None
    (
        name_ptr,
        flags,
        ch_beg,
        ch_end,
        ch_cap,
        first_free,
        free_cnt,
        used_cnt,
        slot_sz,
        chunk_slots,
        first_ch,
        growth_pct,
        extra_flags,
    ) = struct.unpack_from("<QQQQQQIIIIIIQ", buf, off)

    if flags not in (0, 0x1000):
        return None
    if not valid_ptr(name_ptr):
        return None
    if slot_sz == 0 or slot_sz > 0x200000:
        return None
    if extra_flags not in (0, 0x100, 0x1, 0x10, 0x1000):
        return None
    if ch_end < ch_beg or ch_cap < ch_end or (ch_end - ch_beg) % 8 != 0:
        return None
    n_chunks = (ch_end - ch_beg) // 8
    if n_chunks > 100000:
        return None
    if first_ch == 0 or first_ch > 10_000_000:
        return None
    if growth_pct > 10000:
        return None
    if n_chunks > 0:
        if not valid_ptr(ch_beg):
            return None
        if free_cnt + used_cnt == 0:
            return None
        if free_cnt > 50_000_000 or used_cnt > 50_000_000:
            return None
    return {
        "name_ptr": name_ptr,
        "flags": flags,
        "extra_flags": extra_flags,
        "chunks_beg": ch_beg,
        "chunks_end": ch_end,
        "chunks_cap": ch_cap,
        "first_free": first_free,
        "free": free_cnt,
        "used": used_cnt,
        "slot_size": slot_sz,
        "chunk_slots": chunk_slots,
        "total_slots": free_cnt + used_cnt,
        "first_chunk_slots": first_ch,
        "growth_pct": growth_pct,
        "chunks": n_chunks,
    }


def run_all(out_dir: Path = OUT_DIR) -> tuple[dict, dict]:
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    tk = PluginToolkit()
    all_rtti = tk.get_all_rtti()

    manual_singletons_rtti = sorted([n for n in all_rtti if "MANUAL_SINGLETON" in n])
    manager_rtti = sorted([n for n in all_rtti if re.search(r"MANAGER@@", n, re.I)])
    manager_ns_rtti = sorted([n for n in all_rtti if re.search(r"MANAGER@", n, re.I)])
    engine_ns_rtti = sorted([n for n in all_rtti if re.search(r"ENGINE@", n, re.I)])
    system_ns_rtti = sorted([n for n in all_rtti if re.search(r"SYSTEM@", n, re.I)])

    writable_secs = [s for s in tk.secs if (s["chars"] & 0x80000000) and s["vsz"] <= 16 * 1024 * 1024]
    rdata_ranges = [(s["va"], s["va"] + s["rsz"]) for s in tk.secs if not (s["chars"] & 0x20000000) and s["rsz"] > 0]

    def in_rdata(rva: int) -> bool:
        return any(a <= rva < b for a, b in rdata_ranges)

    vt_cache: dict[int, str | None] = {}

    def lookup_vt(vt_rva: int) -> str | None:
        if vt_rva in vt_cache:
            return vt_cache[vt_rva]
        if not in_rdata(vt_rva):
            vt_cache[vt_rva] = None
            return None
        name = tk.vtable_to_rtti(vt_rva)
        vt_cache[vt_rva] = name if (name and name.startswith(".?A")) else None
        return vt_cache[vt_rva]

    snap_pools = json.loads(SNAPSHOT_POOLS_JSON.read_text(encoding="utf-8"))
    snap_nonzero = {k: v for k, v in snap_pools.items() if v.get("used", 0) > 0}
    cat_pools = json.loads(POOLS_CATALOG_JSON.read_text(encoding="utf-8"))["pools"]
    cat_by_rva = {int(p["pool_rva"], 16): p for p in cat_pools}

    live_pointer_singletons = []
    notable_embedded_globals = []
    discovered_pools = []
    meta_info = {}

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm()
        try:
            base = mod.base
            mod_end = base + mod.size
            meta_info = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "pid": pid,
                "profile": prof["name"],
                "module_base": hex(base),
                "size_of_image": hex(mod.size),
                "free_ram_gb": round(free_ram_gb(), 2),
            }

            xdata_buf = None
            xdata_va = 0

            # --- Part A: Scan all writable PE sections for live global pointers & notable embedded objects ---
            for s in writable_secs:
                sec_buf = mem.read_bytes(base + s["va"], s["vsz"])
                if not sec_buf:
                    continue
                if s["name"] == ".xdata":
                    xdata_buf = sec_buf
                    xdata_va = s["va"]

                n_qwords = len(sec_buf) // 8
                qwords = struct.unpack(f"<{n_qwords}Q", sec_buf[: n_qwords * 8])
                ptr_to_rvas: dict[int, list[int]] = {}

                for i, q in enumerate(qwords):
                    rva = s["va"] + i * 8
                    if base <= q < mod_end:
                        vt_rva = q - base
                        rtti_name = lookup_vt(vt_rva)
                        if rtti_name and rtti_name != ".?AVtype_info@@" and "CLASS_INFO_TEMPLATE" not in rtti_name and "TYPED_TRAITS" not in rtti_name and "_Func_impl" not in rtti_name:
                            notable_embedded_globals.append({
                                "global_rva": hex(rva),
                                "section": s["name"],
                                "kind": "embedded_global_object",
                                "ptr": hex(base + rva),
                                "vtable_rva": hex(vt_rva),
                                "rtti_mangled": rtti_name,
                                "class_name": demangle_msvc_simple(rtti_name),
                                "domain": classify_domain(rtti_name),
                            })
                    elif valid_ptr(q) and (q & 0x7) == 0:
                        ptr_to_rvas.setdefault(q, []).append(rva)

                for ptr, rvas in ptr_to_rvas.items():
                    b32 = mem.read_bytes(ptr, 32)
                    if not b32 or len(b32) < 8:
                        continue
                    vt = struct.unpack_from("<Q", b32, 0)[0]
                    if base <= vt < mod_end:
                        vt_rva = vt - base
                        rtti_name = lookup_vt(vt_rva)
                        if rtti_name:
                            # Check secondary vtables at +0x08, +0x10, +0x18
                            sec_vts = []
                            for soff in (8, 16, 24):
                                if soff + 8 <= len(b32):
                                    svt = struct.unpack_from("<Q", b32, soff)[0]
                                    if base <= svt < mod_end:
                                        sr = lookup_vt(svt - base)
                                        if sr:
                                            sec_vts.append({"offset": hex(soff), "vtable_rva": hex(svt - base), "rtti": sr})
                            for rva in rvas:
                                live_pointer_singletons.append({
                                    "global_rva": hex(rva),
                                    "section": s["name"],
                                    "kind": "global_pointer",
                                    "ptr": hex(ptr),
                                    "vtable_rva": hex(vt_rva),
                                    "rtti_mangled": rtti_name,
                                    "class_name": demangle_msvc_simple(rtti_name),
                                    "domain": classify_domain(rtti_name),
                                    "secondary_vtables": sec_vts,
                                    "is_manual_singleton": False,
                                    "manual_singleton_rtti": None,
                                })

            # --- Part B: Scan .xdata for ALL live MEMORY_POOL structs & probe chunk 0 ---
            if xdata_buf:
                for off in range(0, len(xdata_buf) - 0x50, 8):
                    parsed = parse_pool_at(xdata_buf, off)
                    if not parsed:
                        continue
                    sraw = mem.read_bytes(parsed["name_ptr"], 96)
                    if not sraw:
                        continue
                    nul = sraw.find(b"\x00")
                    if nul < 2:
                        continue
                    try:
                        pname = sraw[:nul].decode("ascii")
                    except UnicodeDecodeError:
                        continue
                    if not re.match(r"^[A-Za-z0-9_ :<>\\/\-]+$", pname):
                        continue

                    pool_rva = xdata_va + off
                    rec = {
                        "name": pname,
                        "pool_rva": hex(pool_rva),
                        "pool_flags": hex(parsed["flags"]),
                        "extra_flags": hex(parsed["extra_flags"]),
                        "in_snapshot_t0_224": pname in snap_nonzero,
                        "in_catalog_537": pool_rva in cat_by_rva,
                        "used": parsed["used"],
                        "free": parsed["free"],
                        "total_slots": parsed["total_slots"],
                        "slot_size": parsed["slot_size"],
                        "chunk_slots": parsed["chunk_slots"],
                        "approx_live_bytes": parsed["used"] * parsed["slot_size"],
                        "chunks": parsed["chunks"],
                        "first_chunk_slots": parsed["first_chunk_slots"],
                        "chunks_beg": hex(parsed["chunks_beg"]),
                        "first_free": hex(parsed["first_free"]),
                        "domain": classify_domain(pname),
                        "chunk0_va": None,
                        "has_vtable": False,
                        "primary_vtable_rva": None,
                        "primary_rtti": None,
                        "primary_class": None,
                        "observed_vtables": [],
                        "vtable_offset": None,
                        "sample_slots_checked": 0,
                        "sample_hex_32": None,
                    }

                    if parsed["chunks"] > 0 and valid_ptr(parsed["chunks_beg"]) and parsed["used"] > 0:
                        ch0_raw = mem.read_bytes(parsed["chunks_beg"], 8)
                        if ch0_raw and len(ch0_raw) == 8:
                            ch0_va = struct.unpack("<Q", ch0_raw)[0]
                            if valid_ptr(ch0_va):
                                rec["chunk0_va"] = hex(ch0_va)
                                slot_sz = parsed["slot_size"]
                                max_slots = min(parsed["first_chunk_slots"], parsed["total_slots"], 32, max(1, 65536 // max(slot_sz, 1)))
                                sample_raw = mem.read_bytes(ch0_va, max_slots * slot_sz)
                                if sample_raw:
                                    n_read = len(sample_raw) // slot_sz
                                    rec["sample_slots_checked"] = n_read
                                    vt_counts: Counter[tuple[int, int, str]] = Counter()
                                    first_nonfree_hex = None
                                    ch0_end = ch0_va + parsed["first_chunk_slots"] * slot_sz

                                    for i in range(n_read):
                                        s_off = i * slot_sz
                                        slot_bytes = sample_raw[s_off : s_off + min(slot_sz, 64)]
                                        if len(slot_bytes) < 8:
                                            continue
                                        q0 = struct.unpack_from("<Q", slot_bytes, 0)[0]
                                        is_free_node = (ch0_va <= q0 < ch0_end) and ((q0 - ch0_va) % slot_sz == 0)
                                        if not is_free_node and first_nonfree_hex is None and any(b != 0 for b in slot_bytes[: min(32, len(slot_bytes))]):
                                            first_nonfree_hex = slot_bytes[: min(32, len(slot_bytes))].hex()

                                        for voff in (0, 8, 16):
                                            if voff + 8 > len(slot_bytes):
                                                break
                                            qv = struct.unpack_from("<Q", slot_bytes, voff)[0]
                                            if base <= qv < mod_end:
                                                rtti = lookup_vt(qv - base)
                                                if rtti:
                                                    vt_counts[(voff, qv - base, rtti)] += 1
                                                    if voff == 0 and first_nonfree_hex is None:
                                                        first_nonfree_hex = slot_bytes[: min(32, len(slot_bytes))].hex()
                                                    break

                                    if first_nonfree_hex is None and len(sample_raw) >= 8:
                                        first_nonfree_hex = sample_raw[: min(32, slot_sz)].hex()
                                    rec["sample_hex_32"] = first_nonfree_hex

                                    if vt_counts:
                                        rec["has_vtable"] = True
                                        ordered = sorted(vt_counts.items(), key=lambda kv: (kv[0][0] != 0, -kv[1]))
                                        (best_off, best_vt, best_rtti), _ = ordered[0]
                                        rec["vtable_offset"] = best_off
                                        rec["primary_vtable_rva"] = hex(best_vt)
                                        rec["primary_rtti"] = best_rtti
                                        rec["primary_class"] = demangle_msvc_simple(best_rtti)
                                        rec["observed_vtables"] = [
                                            {
                                                "offset": vo,
                                                "vtable_rva": hex(vr),
                                                "rtti": rn,
                                                "class_name": demangle_msvc_simple(rn),
                                                "sample_hits": cnt,
                                            }
                                            for (vo, vr, rn), cnt in ordered
                                        ]

                    discovered_pools.append(rec)
        finally:
            mem.close()

    # Enrich vfuncs for singletons
    live_pointer_singletons.sort(key=lambda x: int(x["global_rva"], 16))
    for item in live_pointer_singletons:
        vfuncs = get_vtable_vfuncs(tk, int(item["vtable_rva"], 16), max_vfuncs=32)
        item["vfunc_count"] = len(vfuncs)
        item["vfuncs"] = vfuncs

    notable_embedded_globals.sort(key=lambda x: int(x["global_rva"], 16))
    for item in notable_embedded_globals:
        vfuncs = get_vtable_vfuncs(tk, int(item["vtable_rva"], 16), max_vfuncs=32)
        item["vfunc_count"] = len(vfuncs)
        item["vfuncs"] = vfuncs

    # Cross-match MANUAL_SINGLETON<T> against live global pointers
    live_by_rtti: dict[str, list[dict]] = {}
    for x in live_pointer_singletons:
        live_by_rtti.setdefault(x["rtti_mangled"], []).append(x)

    # Known derived subclass overrides (e.g., MANUAL_SINGLETON<siapplication::APPLICATION> instantiated as game_plugin::APPLICATION)
    subclass_aliases = {
        ".?AVAPPLICATION@siapplication@@": ".?AVAPPLICATION@game_plugin@@",
    }

    ms_alignment = []
    matched_ms = 0
    for ms in manual_singletons_rtti:
        m = re.match(r"^\.\?AV\?\$MANUAL_SINGLETON@([VU].+?)@@sicore@@$", ms)
        inner_token = m.group(1) if m else ""
        candidate_rtti = f".?A{inner_token}@" if inner_token else ""
        hits = live_by_rtti.get(candidate_rtti, [])
        if not hits and candidate_rtti in subclass_aliases:
            alt = subclass_aliases[candidate_rtti]
            hits = live_by_rtti.get(alt, [])
            if hits:
                candidate_rtti = alt
        if hits:
            matched_ms += 1
            for h in hits:
                h["is_manual_singleton"] = True
                h["manual_singleton_rtti"] = ms
        ms_alignment.append({
            "manual_singleton_rtti": ms,
            "inner_rtti": candidate_rtti,
            "class_name": demangle_msvc_simple(candidate_rtti) if candidate_rtti else demangle_msvc_simple(ms),
            "domain": classify_domain(ms),
            "live_verified": len(hits) > 0,
            "live_instances": [
                {"global_rva": h["global_rva"], "ptr": h["ptr"], "vtable_rva": h["vtable_rva"], "vfunc_count": h["vfunc_count"]}
                for h in hits
            ],
        })

    # Deduplicated unique live singleton instances (grouping aliased RVAs pointing to same object ptr)
    by_ptr: dict[str, dict] = {}
    for x in live_pointer_singletons:
        p = x["ptr"]
        if p not in by_ptr:
            by_ptr[p] = {
                "ptr": p,
                "class_name": x["class_name"],
                "rtti_mangled": x["rtti_mangled"],
                "domain": x["domain"],
                "is_manual_singleton": x["is_manual_singleton"],
                "vtable_rva": x["vtable_rva"],
                "vfunc_count": x["vfunc_count"],
                "global_rvas": [x["global_rva"]],
            }
        else:
            by_ptr[p]["global_rvas"].append(x["global_rva"])
            by_ptr[p]["is_manual_singleton"] = by_ptr[p]["is_manual_singleton"] or x["is_manual_singleton"]

    unique_instances = sorted(by_ptr.values(), key=lambda u: int(u["global_rvas"][0], 16))
    by_domain_s: dict[str, int] = {}
    for x in unique_instances:
        by_domain_s[x["domain"]] = by_domain_s.get(x["domain"], 0) + 1

    singletons_payload = {
        "meta": meta_info,
        "summary": {
            "live_global_pointer_slots": len(live_pointer_singletons),
            "unique_live_singleton_instances": len(unique_instances),
            "unique_live_singleton_classes": len(live_by_rtti),
            "notable_embedded_globals": len(notable_embedded_globals),
            "manual_singleton_rtti_total": len(manual_singletons_rtti),
            "manual_singleton_live_verified": matched_ms,
            "manager_rtti_total": len(manager_rtti),
            "manager_ns_rtti_total": len(manager_ns_rtti),
            "engine_ns_rtti_total": len(engine_ns_rtti),
            "system_ns_rtti_total": len(system_ns_rtti),
            "unique_instances_by_domain": dict(sorted(by_domain_s.items(), key=lambda kv: -kv[1])),
        },
        "manual_singleton_catalog": ms_alignment,
        "unique_live_instances": unique_instances,
        "live_global_pointers": live_pointer_singletons,
        "notable_embedded_globals": notable_embedded_globals,
    }

    # Finalize pools payload
    found_names = {p["name"] for p in discovered_pools}
    missing_from_xdata = sorted(set(snap_nonzero.keys()) - found_names)
    active_pools = sorted([p for p in discovered_pools if p["used"] > 0], key=lambda p: (-p["used"], p["name"]))
    inactive_pools = sorted([p for p in discovered_pools if p["used"] == 0], key=lambda p: p["name"])

    by_domain_p: dict[str, dict] = {}
    for p in active_pools:
        d = by_domain_p.setdefault(p["domain"], {"pools": 0, "total_used": 0, "total_bytes": 0, "with_vtable": 0})
        d["pools"] += 1
        d["total_used"] += p["used"]
        d["total_bytes"] += p["approx_live_bytes"]
        if p["has_vtable"]:
            d["with_vtable"] += 1

    pools_payload = {
        "meta": {
            **meta_info,
            "snapshot_t0_nonzero_count": len(snap_nonzero),
            "catalog_total_entries": len(cat_pools),
        },
        "pool_struct_layout": {
            "total_size": "0x50 (+0x50 = 4-byte MSVC TLS init guard, stride 0x58)",
            "fields": {
                "+0x00": "const char* name",
                "+0x08": "uint64_t flags (0x1000 = freelist-enabled, 0x0 = bump/no-freelist)",
                "+0x10": "void** chunks_beg",
                "+0x18": "void** chunks_end",
                "+0x20": "void** chunks_cap",
                "+0x28": "void* first_free",
                "+0x30": "uint32_t free_count",
                "+0x34": "uint32_t used_count",
                "+0x38": "uint32_t slot_size",
                "+0x3C": "uint32_t chunk_slots (slots per chunk)",
                "+0x40": "uint32_t first_chunk_slots",
                "+0x44": "uint32_t growth_pct",
                "+0x48": "uint64_t extra_flags (0 or 0x100)",
            },
            "note": (
                "Corrects two issues in snapshot_t0/pools_live.json: "
                "(1) +0x10 struct shift bug in t25_live_broker.py (omitted +0x00 name_ptr and +0x08 flags); "
                "(2) 14 entries in fm27_object_pools.json had misaligned RVAs pointing to TLS guards rather than pool headers."
            ),
        },
        "summary": {
            "total_live_pools_discovered_in_xdata": len(discovered_pools),
            "active_pools_used_gt_0": len(active_pools),
            "inactive_initialized_pools_used_eq_0": len(inactive_pools),
            "active_pools_with_vtable_rtti": sum(1 for p in active_pools if p["has_vtable"]),
            "active_pools_pod_no_vtable": sum(1 for p in active_pools if not p["has_vtable"]),
            "total_live_objects_across_active_pools": sum(p["used"] for p in active_pools),
            "total_live_memory_mb": round(sum(p["approx_live_bytes"] for p in active_pools) / (1024 * 1024), 2),
            "snapshot_t0_224_matched": len(set(snap_nonzero.keys()) & found_names),
            "snapshot_t0_224_unmatched_count": len(missing_from_xdata),
            "snapshot_t0_224_unmatched_names": missing_from_xdata,
            "by_domain": dict(sorted(by_domain_p.items(), key=lambda kv: -kv[1]["total_used"])),
        },
        "active_pools": active_pools,
        "inactive_initialized_pools": inactive_pools,
    }

    (out_dir / "live_singletons.json").write_text(json.dumps(singletons_payload, indent=2), encoding="utf-8")
    (out_dir / "active_pools_enriched.json").write_text(json.dumps(pools_payload, indent=2), encoding="utf-8")
    summary = singletons_payload["summary"]
    pool_summary = pools_payload["summary"]
    verify_checks = [
        {"name": "live_pid", "status": "PASS" if meta_info.get("pid") == 29412 else "FAIL", "detail": f"PID={meta_info.get('pid')}"},
        {"name": "singleton_instances", "status": "PASS" if summary.get("unique_live_singleton_instances", 0) > 0 else "FAIL", "detail": f"{summary.get('unique_live_singleton_instances')} unique instances"},
        {"name": "active_pools", "status": "PASS" if pool_summary.get("active_pools_used_gt_0", 0) > 0 else "FAIL", "detail": f"{pool_summary.get('active_pools_used_gt_0')} active pools"},
        {"name": "pool_objects", "status": "PASS" if pool_summary.get("total_live_objects_across_active_pools", 0) > 0 else "FAIL", "detail": f"{pool_summary.get('total_live_objects_across_active_pools')} live objects"},
    ]
    verify_result = {"all_pass": all(c["status"] == "PASS" for c in verify_checks), "checks": verify_checks,
                     "summary": {"total": len(verify_checks), "passed": sum(c["status"] == "PASS" for c in verify_checks),
                                 "failed": sum(c["status"] != "PASS" for c in verify_checks)}}
    (out_dir / "verify_result.json").write_text(json.dumps(verify_result, indent=2), encoding="utf-8")
    tk.close()

    print(f"[OK] Completed in {time.time() - t0:.2f}s (PID={meta_info['pid']}, base={meta_info['module_base']}, free_ram={meta_info['free_ram_gb']}GB)")
    print(f"  Singletons: {len(live_pointer_singletons)} live global pointers -> {len(unique_instances)} unique instances, "
          f"{matched_ms}/{len(manual_singletons_rtti)} MANUAL_SINGLETONs verified")
    print(f"  Pools: {len(discovered_pools)} discovered in .xdata, {len(active_pools)} active (used>0), "
          f"{pools_payload['summary']['active_pools_with_vtable_rtti']} with vtable RTTI, "
          f"{pools_payload['summary']['total_live_objects_across_active_pools']:,} live objects ({pools_payload['summary']['total_live_memory_mb']} MB)")
    return singletons_payload, pools_payload


if __name__ == "__main__":
    run_all()

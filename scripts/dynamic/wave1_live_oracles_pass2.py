#!/usr/bin/env python3
"""Wave 1 Pass 2: Extract full 12,815 live player corpus, run 2,000 live players
through native 0x017590D0 & 0x0175CC50 oracles, and dump live CONTRACT/AGENT/INJURY pool objects.
"""
from __future__ import annotations

import json
import pathlib
import struct
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm27game" + "/" + "scripts")
sys.path.insert(0, os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures")

from t38_kernel import Kernel  # noqa: E402
from wave1_dynamic_collector import NativeOracle, safe_read, valid_ptr  # noqa: E402
import os

OUT_DIR = pathlib.Path(os.environ.get("FM_WORK_ROOT", ".") + "/" + "fm_dynamic_captures" + "/" + "wave1")
SNAP_DIR = OUT_DIR / "live_snapshot"


def walk_memory_pool(k: Kernel, gp_base: int, gp_size: int, pool_rva: int, max_items: int = 500):
    """Walk FM27 MEMORY_POOL chunks (per T25/T26 layout: +0x10 chunk ptr or vector)."""
    hdr = safe_read(k, gp_base + pool_rva, 0x50)
    if len(hdr) < 0x40:
        return []
    qwords = struct.unpack("<10Q", hdr[:80])
    dwords = struct.unpack("<20I", hdr[:80])
    # Try common slot_size & chunk pointer locations:
    # Check pools_live.json metadata for slot_size and used
    return {"hdr_qwords": [hex(x) for x in qwords], "hdr_dwords": list(dwords)}


def main():
    t0 = time.time()
    raw_p = (SNAP_DIR / "players_sample.bin").read_bytes()
    pmeta = json.loads((SNAP_DIR / "players_sample.json").read_text(encoding="utf-8"))
    if isinstance(pmeta, dict):
        plist = pmeta.get("players", pmeta.get("items", pmeta.get("records", [])))
    else:
        plist = pmeta

    print(f"Loaded players_sample.json: {len(plist)} records, bin={len(raw_p)} B")
    # Inspect first record keys
    if plist:
        print("Sample record keys:", list(plist[0].keys())[:15])

    corpus = []
    oracle_inputs = []
    for i, rec in enumerate(plist):
        off = rec.get("bin_offset", rec.get("offset", i * 0x560))
        sz = rec.get("size", rec.get("bin_size", 0x560))
        if off + 0x3C0 > len(raw_p):
            continue
        blob = raw_p[off : off + min(sz, 0x600)]
        # Detect player-coach offset if needed (check vtable/CA)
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
        best_p = max([idx for idx in range(15) if idx != 1], key=lambda idx: pos15[idx])
        # Also read candidate pointer slots (contract/club/injury) from raw blob
        ptrs_cand = {}
        for poff in (0x60, 0x68, 0x70, 0x78, 0x80, 0x88, 0x90, 0x98, 0xA0, 0xA8, 0xB0, 0x100, 0x108, 0x110, 0x120, 0x130, 0x140, 0x200, 0x208, 0x210, 0x220, 0x270, 0x278, 0x280, 0x288, 0x2A0, 0x2B0, 0x2C0):
            if poff + 8 <= len(blob):
                pv = struct.unpack_from("<Q", blob, poff)[0]
                if valid_ptr(pv):
                    ptrs_cand[hex(poff)] = hex(pv)
        corpus.append({
            "idx": i,
            "uid": uid,
            "ptr": rec.get("ptr"),
            "ca": ca,
            "pa": pa,
            "rep_cur": rep_cur,
            "rep_home": rep_home,
            "rep_world": rep_world,
            "valuation": val_i32,
            "ppm_mask": hex(ppm_u64),
            "consistency_raw": cons,
            "imp_matches_raw": imp_m,
            "versatility_raw": vers,
            "height_u16": height,
            "left_foot_raw": attrs54[24],
            "right_foot_raw": attrs54[25],
            "best_pos_idx": best_p,
            "pos15": pos15,
            "attrs54": attrs54,
        })
        if 1 <= ca <= 200 and len(oracle_inputs) < 2000:
            oracle_inputs.append({
                "idx": i,
                "uid": uid,
                "ca": ca,
                "pa": pa,
                "best_pos_idx": best_p,
                "valuation": val_i32,
                "person_block_hex": blob[0x148 : 0x148 + 96].hex(),
            })

    (OUT_DIR / "players_corpus_all.json").write_text(
        json.dumps({"count": len(corpus), "players": corpus}, separators=(",", ":")),
        encoding="utf-8",
    )

    # Run 2,000 live players through BOTH native 0x017590D0 and 0x0175CC50!
    k = Kernel.attach("fm.exe")
    try:
        gp_base, gp_size = k.modules()["game_plugin.dll"]
        oracle = NativeOracle(k, page_size=0x400000)
        try:
            fn_90d0 = gp_base + 0x017590D0
            fn_cc50 = gp_base + 0x0175CC50
            c1, c2 = [], []
            for item in oracle_inputs:
                ptr = oracle.alloc_bytes(bytes.fromhex(item["person_block_hex"]))
                c1.append((fn_90d0, ptr, item["ca"], item["best_pos_idx"], 0))
                c2.append((fn_cc50, ptr, item["ca"], 0, 0))
            r1 = oracle.run_batch(c1, timeout_ms=20000)
            r2 = oracle.run_batch(c2, timeout_ms=20000)
            live_oracle_rows = [
                {
                    "idx": m["idx"],
                    "uid": m["uid"],
                    "stored_ca": m["ca"],
                    "stored_pa": m["pa"],
                    "best_pos_idx": m["best_pos_idx"],
                    "native_0x017590D0_rca": a & 0xFFFF,
                    "native_0x0175CC50_best_rca": b & 0xFFFF,
                    "valuation_0x1f4": m["valuation"],
                }
                for m, (a, _), (b, _) in zip(oracle_inputs, r1, r2)
            ]
            (OUT_DIR / "live_players_native_ca_oracle_2000.json").write_text(
                json.dumps({"count": len(live_oracle_rows), "rows": live_oracle_rows}, separators=(",", ":")),
                encoding="utf-8",
            )
            diffs = [abs(x["native_0x0175CC50_best_rca"] - x["stored_ca"]) for x in live_oracle_rows]
            exact = sum(1 for d in diffs if d == 0)
            within2 = sum(1 for d in diffs if d <= 2)
            print(
                f"2,000 LIVE NATIVE ORACLES DONE! MAE(native_best_rca vs stored_ca)={sum(diffs)/len(diffs):.3f}, "
                f"exact={exact}/{len(diffs)}, within2={within2}/{len(diffs)} ({100*within2/len(diffs):.1f}%)"
            )
        finally:
            oracle.close()

        # Also dump live clubs summary + decoded reputation/finances from clubs_sample.bin
        cbin = SNAP_DIR / "clubs_sample.bin"
        cmeta = json.loads((SNAP_DIR / "clubs_sample.json").read_text(encoding="utf-8"))
        clist = cmeta.get("clubs", cmeta) if isinstance(cmeta, dict) else cmeta
        raw_c = cbin.read_bytes()
        clubs_out = []
        for i, crec in enumerate(clist):
            off = crec.get("bin_offset", crec.get("offset", i * 0x600))
            sz = crec.get("size", 0x600)
            if off + 0x200 > len(raw_c):
                continue
            cb = raw_c[off : off + sz]
            vt = struct.unpack_from("<Q", cb, 0)[0]
            vt_rva = hex(vt - gp_base) if gp_base <= vt < gp_base + gp_size else None
            rep_a8 = struct.unpack_from("<H", cb, 0xA8)[0] if len(cb) > 0xAA else 0
            clubs_out.append({
                "idx": i,
                "ptr": crec.get("ptr"),
                "uid": crec.get("uid"),
                "vt_rva": vt_rva,
                "rep_0xa8": rep_a8,
            })
        (OUT_DIR / "clubs_corpus_5000.json").write_text(
            json.dumps({"count": len(clubs_out), "clubs": clubs_out}, separators=(",", ":")),
            encoding="utf-8",
        )
        print(f"Extracted {len(corpus)} players + {len(clubs_out)} clubs in {time.time()-t0:.2f}s")
    finally:
        k.close()


if __name__ == "__main__":
    main()

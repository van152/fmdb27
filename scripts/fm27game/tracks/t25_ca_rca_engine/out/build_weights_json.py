#!/usr/bin/env python3
"""T25 - consolidate every constant / table recovered from game_plugin.dll into one JSON.

Inputs
------
  weights_live_raw.json   live read-only extraction of the W[p][a] int8 table
  fm27_ca_engine.py       the verified Python port (pos_factor, POS_BIT, ...)

Output
------
  weights_extracted.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT))

import fm27_ca_engine as E  # noqa: E402


def main() -> None:
    raw = json.loads((OUT / "weights_live_raw.json").read_text(encoding="utf-8"))
    recs = {r["index"]: r for r in raw["records"]}

    # live field facts: prefer the full 32,881-player run, fall back to the
    # 5,548-player snapshot baked into live_extract_meta.json
    vr = OUT / "verify_result.json"
    if vr.exists():
        facts = json.loads(vr.read_text(encoding="utf-8"))["live_field_facts"]
        gate = json.loads(vr.read_text(encoding="utf-8"))["solver_gate_ca_below_11"]
        facts_src = "verify_result.json (live, full player array)"
    else:
        facts = {"ca_min": 1, "ca_max": 196, "pa_min": 3, "pa_max": 197,
                 "negative_pa_count": 0, "pa_below_ca_count": 0,
                 "pa_equal_ca_count": 153}
        gate = {"count": 56}
        facts_src = "live_players.json (5,548-player snapshot)"

    # ---------------------------------------------------------------- W table
    weight_table = {}
    for i, pos in enumerate(E.POS_ARRAY):
        r = recs.get(i)
        weight_table[pos] = {
            "index": i,
            "record_ptr": r["ptr"] if r else None,
            "available": r is not None,
            "weights_int8": r["weights_int8"] if r else None,
            "nonzero": r["weights_nonzero"] if r else None,
            "sum": r["weights_sum"] if r else None,
            "by_attribute": (
                {E.ATTRS[a]: r["weights_int8"][a] for a in range(54)} if r else None
            ),
        }

    # ------------------------------------------------------- pos_factor table
    pos_factor_table = {str(k): E.pos_factor(k) for k in range(1, 21)}

    doc = {
        "schema": "fm27-ca-rca-engine/1",
        "source": {
            "binary": r"<game-root>/Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll",
            "steam_build": 26797085,
            "size_of_image": "0x1849A000",
            "image_bytes": 406938072,
            "executable_sections": [".xtext", ".tls$", ".text", ".text1", ".xcode"],
            "weights_source": "live read-only read of fm.exe (t25_live_broker, read_only=True)",
            "weights_live_module_base": raw["module_base"],
            "weights_live_pid": raw["pid"],
            "weights_live_profile": raw["profile"],
        },

        "rva_chain": [
            {
                "rva": "0x01762EE0",
                "role": "caller / entry point",
                "signature": "f(player, out_person69, r8b, r9b, arg5)",
                "note": "rcx = player, edx = CA @ player+0x264, "
                        "inline copy of the 0x0175CC50 best-position loop",
            },
            {
                "rva": "0x0175CC50",
                "role": "best-position / recommended-CA selector",
                "signature": "f(person69, level, r8d, r9b, out_bestpos, xmm6, out_ability, "
                             "hidden_ability_buf, ..., rbx)",
                "note": "iterates POS_ORDER, skips SW (index 1), requires rating >= 12, "
                        "keeps max of 0x017590D0(person69, CA, p, 0)",
            },
            {
                "rva": "0x017590D0",
                "role": "attribute -> CA solver",
                "signature": "f(rcx=person69, edx=level, r8d=mode, r9d=flags) -> u16",
                "note": "mode 0xFF = all-position weighted; mode p = single position forced to 20",
            },
            {
                "rva": "0x017581E0",
                "role": "per-position weight accumulator",
                "signature": "f(rcx=person69, rdx=out[207 f32], r8=weights_vector, r9d=mode)",
                "note": "out[15+a] += W[p][a] * (rating_p - 10) / 10 for rating_p >= 10, SW skipped",
            },
            {
                "rva": "0x0175C030",
                "role": "positional-slot penalty",
                "signature": "f(edx=mask, rcx=sum(rating-10), r8=&b1, r9=&b2) -> eax 0..100",
                "note": "returns 0 for every single-position mask, so K_eff == 0 on the RCA path",
            },
        ],

        "person69_layout": {
            "player_offset": "0x148",
            "size": 69,
            "position_ratings_offset": "0x150",
            "position_ratings_count": 15,
            "position_ratings_range": [1, 20],
            "attributes_offset": "0x15F",
            "attributes_count": 54,
            "attributes_range": [1, 100],
            "position_array_order": E.POS_ARRAY,
            "attribute_order": E.ATTRS,
        },

        "static_constants": {
            "POS_ORDER": {
                "rva": "0x04E98EAE",
                "type": "u8[14]",
                "value": E.POS_ORDER,
                "resolved": [E.POS_ARRAY[p] for p in E.POS_ORDER],
                "used_by": ["0x01762EE0", "0x0175CC50"],
            },
            "FALLBACK": {
                "rva": "0x04E98ED8",
                "type": "f32[15]",
                "value": E.FALLBACK,
                "note": "foot-slot weight used when max(W[p][24], W[p][25]) <= 0 "
                        "(always the case in the live table, where both are 0)",
            },
            "THRESHOLDS": {
                "rva": "0x04E98EA0",
                "type": "u16[7]",
                "value": E.THRESHOLDS,
                "used_by": [],
                "note": "DEAD DATA - zero RIP-relative xrefs anywhere in the image; "
                        "not the star-rating ladder",
            },
            "K_375": {"rva": "0x04E17740", "type": "f64", "value": E.K_375},
            "F_6": {"rva": "0x04C5ECF0", "type": "f32", "value": float(E.F_6)},
            "D_5": {"rva": "0x04CC3190", "type": "f64", "value": E.D_5},
            "D_20": {"rva": "0x04C8E4E0", "type": "f64", "value": E.D_20},
            "F_20": {"rva": "0x04C8E4E8", "type": "f32", "value": float(E.F_20)},
            "D_100": {"rva": "0x04C58BF8", "type": "f64", "value": E.D_100},
            "D_HALF": {"rva": "0x04C58C00", "type": "f64", "value": E.D_HALF},
            "DELTA_BIAS": {"rva": "0x04E98D20", "type": "f64[2]",
                           "value": list(E.DELTA_BIAS)},
            "D_NEG6": {"rva": "0x04E98D30", "type": "f64", "value": E.D_NEG6},
            "CLAMP_LO": {"rva": "0x04E98F14", "type": "f32[5]", "value": E.CLAMP_LO,
                         "note": "only read when 0x017581E0 arg5 != 0; arg5 is hard-wired "
                                 "to 0 on the 0x017590D0 path, so this block never runs"},
            "CLAMP_HI": {"rva": "0x04E98F28", "type": "f32[5]", "value": E.CLAMP_HI,
                         "note": "same as CLAMP_LO - unreachable on the RCA path"},
        },

        "position_bitmask": {
            "jump_tables": ["0x04E993E8", "0x04E993AC"],
            "note": "index 1 (SW) has no entry - the table points at the loop-continue label",
            "groups": {
                "0x1C": "DR|DL|DC (defenders)",
                "0xE0": "WBR|WBL|DM (wing-backs + DM)",
                "0x700": "MR|ML|MC (midfielders)",
                "0x3800": "AMR|AML|AMC (attacking midfielders)",
                "0x1C000": "ST (+2 spare bits)",
            },
            "bits": {E.POS_ARRAY[p]: hex(b) for p, b in sorted(E.POS_BIT.items())},
            "raw": {str(p): b for p, b in sorted(E.POS_BIT.items())},
        },

        "weight_table_source": {
            "vector_rva": raw["weights_vector_rva"],
            "vector_beg": raw["weights_vector_beg"],
            "vector_end": raw["weights_vector_end"],
            "entry_count": raw["entry_count"],
            "record_layout": raw["record_layout"],
            "read_method": "t25_live_broker.FileLock + Win32ProcessMemory(read_only=True)",
        },

        "weight_table": weight_table,

        "pos_factor_table": {
            "description": "0x0175957B..0x01759A19 - position-proficiency -> percentage factor",
            "input": "original proficiency rating 1..20 of the target position",
            "note": "rating >= 18 -> 100; the ladder is the engine's own halving loop, "
                    "not a linear formula",
            "table": pos_factor_table,
        },

        "pa_observations": {
            "note": "No negative PA value exists in the loaded save, so the reported "
                    "-1..-10 potential-ability encoding could not be observed empirically.",
            "source": facts_src,
            "live_pa_min": facts["pa_min"],
            "live_pa_max": facts["pa_max"],
            "negative_pa_count": facts["negative_pa_count"],
            "live_ca_min": facts["ca_min"],
            "live_ca_max": facts["ca_max"],
            "ca_below_solver_gate_count": gate["count"],
            "pa_below_ca_count": facts["pa_below_ca_count"],
            "pa_equal_ca_count": facts["pa_equal_ca_count"],
            "final_clamp": "1..200 (u16, signed-compare clamped)",
        },

        "solver": {
            "max_iterations": 101,
            "gate": "level >= 11, otherwise dx = 10 (no solve)",
            "k_penalty": "pos_slot_penalty(mask, s) // 3 via imul 0x55555556 / shr 32; "
                         "0 for every single-position mask",
            "t_penalty": "3.75 * mean(non-zero out[2..68])",
            "target": "5.0 * f32(f32((dx - min(dx>>2, k_eff)) / 20.0 + 6.0))",
            "seed": "trunc((avg / 5.0 - 6.0) * 20.0), floored at 1",
            "delta": "trunc(target - avg + (+0.5 if raw >= 0 else -0.5)), "
                     "clamped to a window that shrinks by 1 every 10 iterations from +-5",
            "damping": "halve when |cur - prev| >= 6; sign-follow; "
                       "no step when |prev| < |cur|",
        },
    }

    p = OUT / "weights_extracted.json"
    p.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {p}  ({p.stat().st_size} bytes)")
    print("pos_factor:", pos_factor_table)


if __name__ == "__main__":
    main()

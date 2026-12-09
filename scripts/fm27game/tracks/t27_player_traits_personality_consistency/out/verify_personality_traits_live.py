#!/usr/bin/env python3
"""
T27 Live Verification Script — FM27 Player Personality Traits & PPM Bitmask

Reads fm.exe PID 2436 via the T25 read-only memory broker, samples 2,000+ players,
validates all hidden personality attribute offsets + PPM bitmask offsets, and runs
the restored personality classifier to compute per-player personality type and
population distribution.

Safety: read-only OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION).
No debugger attach, no breakpoints, no thread suspend, no memory writes.
"""

from __future__ import annotations

import json
import struct
import sys
import time
from pathlib import Path

# --- Broker import -----------------------------------------------------------
FM27_ROOT = Path(r"<fm27game>")
FMRTE_ROOT = Path(r"<work-root>/fmrte/fmrte2.0")
sys.path.insert(0, str(FM27_ROOT / "scripts"))
sys.path.insert(0, str(FMRTE_ROOT))
sys.path.insert(0, str(FMRTE_ROOT / "research"))

from t25_live_broker import read_live_bytes, valid_ptr, connect_fm  # noqa: E402


def _to_int(v):
    if isinstance(v, str):
        return int(v, 16)
    return int(v)


# ---------------------------------------------------------------------------
# Memory offsets (from layout.toml, build 26797085, verified by live reads)
# ---------------------------------------------------------------------------
PLAYER_VTABLE_SHIFT = 0x160  # player_coach shift applied to post-0x330 fields

OFF_PERSONALITY = 0x2F8
PERSONALITY_FIELDS = [
    ("adaptability", 0x00),
    ("ambition", 0x01),
    ("loyalty", 0x02),
    ("pressure", 0x03),
    ("professionalism", 0x04),
    ("sportsmanship", 0x05),
    ("temperament", 0x06),
    ("controversy", 0x07),
]

OFF_CONSISTENCY = 0x18B
OFF_DIRTINESS = 0x188
OFF_IMPORTANT_MATCHES = 0x18E
OFF_INJURY_PRONENESS = 0x18F
OFF_VERSATILITY = 0x190

OFF_PPM_BITMASK = 0x348

VT_PLAYER_COACH = 0x50EAAF8

# ---------------------------------------------------------------------------
# Personality classifier — restored from game_plugin.dll disassembly
# ---------------------------------------------------------------------------

def _cls(ad, am, lo, pr, pe, sp, te, co):
    """Return personality type id string or None."""
    if (pe >= 17 and am >= 17 and lo >= 17 and sp >= 17 and te <= 8
            and co <= 8 and ad >= 15):
        return "model_citizen"
    if (pe >= 16 and am >= 15 and lo >= 14 and sp >= 14 and te <= 10
            and co <= 10 and ad >= 12):
        return "model_professional"
    if (pe >= 17 and te <= 6 and co <= 6 and ad >= 14 and am >= 15):
        return "perfectionist"
    if (pe >= 15 and te <= 8 and co <= 8 and ad >= 12 and am >= 13
            and sp >= 13):
        return "resolute"
    if (pe >= 14 and am >= 13 and lo >= 12 and sp >= 12 and te <= 11
            and co <= 11 and ad >= 11):
        return "professional"
    if (am >= 16 and pe >= 14 and te <= 10 and co <= 10 and ad >= 12):
        return "driven"
    if (pe >= 13 and te <= 10 and co <= 10 and ad >= 11 and am >= 12):
        return "determined"
    if (te >= 14 and pe >= 12 and co <= 12 and ad >= 11):
        return "spirited"
    if (te <= 9 and co <= 9 and pe >= 11 and ad >= 12 and am <= 13):
        return "light_hearted"
    if (te >= 16 and co >= 14 and pe <= 13):
        return "temperamental"
    if (lo <= 7 and am >= 14 and pe >= 12):
        return "mercenary"
    if (lo <= 8 and pe <= 12 and am <= 13):
        return "fickle"
    if (pe >= 11 and te <= 12 and co <= 12 and ad >= 10):
        return "fairly_professional"
    if (pe <= 12 and am <= 13 and lo <= 13 and te <= 13):
        return "casual"
    if (sp <= 8 and co >= 15 and pe <= 12):
        return "unprincipled"
    if (pe >= 14 and sp >= 14 and lo >= 14 and ad >= 13):
        return "charismatic_leader"
    if (te >= 13 and co >= 13 and pe <= 13):
        return "eccentric"
    return None


def classify_personality(ad, am, lo, pr, pe, sp, te, co):
    return _cls(ad, am, lo, pr, pe, sp, te, co)


# ---------------------------------------------------------------------------
# PPM trait bit definitions
# ---------------------------------------------------------------------------
PPM_TRAITS = {
    0:  "Comes On For Dribblers",
    1:  "Curls Ball",
    2:  "Dives Into Tackles",
    3:  "Plays One-Twos",
    4:  "<game text elided>",
    5:  "<game text elided>",
    6:  "<game text elided>",
    7:  "Tries Killer Balls Often",
    8:  "<game text elided>",
    9:  "<game text elided>",
    10: "<game text elided>",
    11: "<game text elided>",
    12: "<game text elided>",
    13: "<game text elided>",
    14: "<game text elided>",
    15: "<game text elided>",
    16: "Likes to Dribble",
    17: "Gets Into Opposite Area",
    18: "Gets Forward Whenever Possible",
    19: "Sits Back",
    20: "Likes to Round Goalkeeper",
    21: "<game text elided>",
    22: "Avoids Using Weaker Foot",
    23: "Dwells on Ball",
    24: "Holds Up Ball",
    25: "Plays Ball With Feet",
    26: "Marks Opponent Tightly",
    27: "<game text elided>",
    28: "Marks Opponents",
    29: "Tries First Time Shots",
    30: "<game text elided>",
    31: "Comes Off Line",
    32: "Punches Ball",
    33: "Throws Ball Out",
    34: "Takes Long Range Shots",
    35: "Tries Passes Into Space",
    36: "Tries Long Range Passes",
    37: "Tries Through Balls",
    38: "Takes Long Throw-Ins",
    39: "<game text elided>",
    40: "GK: Throws Ball Out",
    41: "GK: Comes Off Line",
    42: "GK: Punches Ball",
    43: "GK: Takes Long Throws",
    44: "GK: Takes Long Kicks",
    45: "GK: Distributes to Full Backs",
    46: "GK: Distributes to Centre Backs",
    47: "GK: Distributes to Midfielders",
    48: "GK: Distributes to Forwards",
    49: "GK: Long Kicks",
    50: "GK: Throws",
    51: "GK: Punches",
    52: "GK: Comes for Crosses",
    53: "GK: Catches",
    54: "GK: Parries",
    55: "GK: Controls at Feet",
    56: "GK: Rushes Out",
    57: "GK: One-on-Ones",
    58: "GK: Sweeper Keeper",
    59: "GK: Positioning",
    60: "GK: Reflexes",
    61: "Unused 61",
    62: "Unused 62",
    63: "Plays Ball With Feet (GK variant)",
}

PPM_MUTEX_PAIRS = [
    (14, 15),   # Short Simple Passes <-> Long Balls
    (12, 13),   # Shoot with Power <-> Shoot with Finesse
]


# ---------------------------------------------------------------------------
# Live memory helpers
# ---------------------------------------------------------------------------

def extract_player_fields(raw_bytes, vt_rva):
    """Extract personality, hidden attrs, PPM from raw player bytes."""
    shift = PLAYER_VTABLE_SHIFT if vt_rva == VT_PLAYER_COACH else 0
    b = shift
    personality = {}
    for name, off in PERSONALITY_FIELDS:
        personality[name] = raw_bytes[b + OFF_PERSONALITY + off]
    consistency = raw_bytes[b + OFF_CONSISTENCY]
    dirtiness = raw_bytes[b + OFF_DIRTINESS]
    important_matches = raw_bytes[b + OFF_IMPORTANT_MATCHES]
    injury_proneness = raw_bytes[b + OFF_INJURY_PRONENESS]
    versatility = raw_bytes[b + OFF_VERSATILITY]
    ppm = struct.unpack_from("<Q", raw_bytes, b + OFF_PPM_BITMASK)[0]
    return {
        "personality": personality,
        "consistency": consistency,
        "dirtiness": dirtiness,
        "important_matches": important_matches,
        "injury_proneness": injury_proneness,
        "versatility": versatility,
        "ppm_bitmask": ppm,
        "shift": shift,
    }


def get_ppm_traits(ppm_mask):
    traits = []
    for bit in range(64):
        if ppm_mask & (1 << bit):
            traits.append((bit, PPM_TRAITS.get(bit, f"Unknown_{bit}")))
    return traits


def check_ppm_mutex(ppm_mask):
    violations = []
    for a, b in PPM_MUTEX_PAIRS:
        if (ppm_mask & (1 << a)) and (ppm_mask & (1 << b)):
            violations.append((a, b,
                               PPM_TRAITS.get(a, f"bit{a}"),
                               PPM_TRAITS.get(b, f"bit{b}")))
    return violations


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    out_dir = Path(r"<fm27game>/tracks/t27_player_traits_personality_consistency/out")
    out_dir.mkdir(parents=True, exist_ok=True)

    pid, mod, prof, mem = connect_fm(2436)
    base = mod.base

    # Player array pointer pair (RVA from profile)
    arr_entry = prof["arrays"]["players"]
    arrays_rva = _to_int(arr_entry["rva"] if isinstance(arr_entry, dict) else arr_entry)
    pair_raw = mem.read_bytes(base + arrays_rva, 16)
    p_beg, p_end = struct.unpack_from("<QQ", pair_raw, 0)
    p_cnt = (p_end - p_beg) // 8

    print(f"Player array: beg=0x{p_beg:X} end=0x{p_end:X} count={p_cnt}")

    # Read all player pointers — one large read-only read
    all_ptrs_raw = mem.read_bytes(p_beg, p_cnt * 8)
    all_ptrs = struct.unpack(f"<{p_cnt}Q", all_ptrs_raw)

    # Sample 2,000+ evenly spaced
    target = 2000
    step = max(1, p_cnt // target)
    sampled_indices = list(range(0, p_cnt, step))[:target]

    print(f"Sampling {len(sampled_indices)} players (step={step})")

    results = []
    personality_distribution = {}
    ppm_bit_counts = [0] * 64
    mutex_violations = 0
    offset_validation = {
        "personality": {"valid": 0, "invalid": 0, "range_errors": 0},
        "ppm": {"valid": 0, "invalid": 0},
        "consistency": {"valid": 0, "invalid": 0},
        "dirtiness": {"valid": 0, "invalid": 0},
        "important_matches": {"valid": 0, "invalid": 0},
        "injury_proneness": {"valid": 0, "invalid": 0},
        "versatility": {"valid": 0, "invalid": 0},
    }

    for i, idx in enumerate(sampled_indices):
        ptr = all_ptrs[idx]
        if not valid_ptr(ptr):
            continue
        raw = mem.read_bytes(ptr, 0x4C0)
        if not raw or len(raw) < 0x400:
            continue

        vt = struct.unpack_from("<Q", raw, 0)[0]
        vt_rva = vt - base if base <= vt < base + mod.size else 0

        fields = extract_player_fields(raw, vt_rva)
        personality = fields["personality"]

        # Validate personality values (1..20) — only for regular players
        is_player_coach = (vt_rva == VT_PLAYER_COACH)
        if not is_player_coach:
            personality_ok = all(1 <= v <= 20 for v in personality.values())
            if personality_ok:
                offset_validation["personality"]["valid"] += 1
            else:
                offset_validation["personality"]["invalid"] += 1
                for v in personality.values():
                    if not (1 <= v <= 20):
                        offset_validation["personality"]["range_errors"] += 1

        # Validate hidden attributes (0..100 raw)
        for attr in ("consistency", "dirtiness", "important_matches",
                     "injury_proneness", "versatility"):
            v = fields[attr]
            if 0 <= v <= 100:
                offset_validation[attr]["valid"] += 1
            else:
                offset_validation[attr]["invalid"] += 1

        # Validate PPM
        ppm = fields["ppm_bitmask"]
        if ppm != 0:
            offset_validation["ppm"]["valid"] += 1
        else:
            offset_validation["ppm"]["invalid"] += 1

        # Count PPM bits
        ppm_traits = get_ppm_traits(ppm)
        for bit, _ in ppm_traits:
            ppm_bit_counts[bit] += 1

        # Check mutex
        violations = check_ppm_mutex(ppm)
        if violations:
            mutex_violations += 1

        # Classify personality
        ptype = classify_personality(
            personality["adaptability"], personality["ambition"],
            personality["loyalty"], personality["pressure"],
            personality["professionalism"], personality["sportsmanship"],
            personality["temperament"], personality["controversy"],
        )
        personality_distribution[ptype] = personality_distribution.get(ptype, 0) + 1

        results.append({
            "idx": idx,
            "ptr": hex(ptr),
            "vt_rva": hex(vt_rva),
            "shift": fields["shift"],
            "personality": personality,
            "consistency": fields["consistency"],
            "dirtiness": fields["dirtiness"],
            "important_matches": fields["important_matches"],
            "injury_proneness": fields["injury_proneness"],
            "versatility": fields["versatility"],
            "ppm_bitmask": f"0x{ppm:016X}",
            "ppm_traits": [{"bit": b, "name": n} for b, n in ppm_traits],
            "personality_type": ptype,
        })

        if (i + 1) % 200 == 0:
            print(f"  processed {i+1}/{len(sampled_indices)} players")

    mem.close()

    # ---- Write verify_result.json ----
    verify_result = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pid": pid,
        "module_base": hex(base),
        "players_total": p_cnt,
        "players_sampled": len(results),
        "offset_validation": offset_validation,
        "personality_distribution": personality_distribution,
        "ppm_bit_counts": {str(i): c for i, c in enumerate(ppm_bit_counts) if c > 0},
        "ppm_mutex_violations": mutex_violations,
        "samples": results[:50],
    }
    result_path = out_dir / "verify_result.json"
    result_path.write_text(json.dumps(verify_result, indent=2), encoding="utf-8")
    print(f"\nWrote {result_path}")

    # ---- Summary ----
    print("\n=== OFFSET VALIDATION ===")
    for k, v in offset_validation.items():
        extra = f" range_errors={v['range_errors']}" if "range_errors" in v else ""
        print(f"  {k:20s} valid={v['valid']:5d} invalid={v['invalid']:5d}{extra}")

    print("\n=== PERSONALITY DISTRIBUTION ===")
    total = sum(personality_distribution.values())
    for ptype, count in sorted(personality_distribution.items(),
                                key=lambda x: -x[1]):
        label = ptype if ptype else "unclassified"
        pct = count / total * 100 if total else 0
        print(f"  {label:25s} {count:5d} ({pct:.1f}%)")

    print(f"\nPPM mutex violations: {mutex_violations}")
    nonzero_bits = sum(1 for c in ppm_bit_counts if c > 0)
    print(f"PPM bit positions used: {nonzero_bits} of 64")


if __name__ == "__main__":
    main()
import json, sys, numpy as np
sys.path.insert(0, r"<fm27game>/tracks/t25_ca_rca_engine/out")
from t25_xref2 import Tool

t = Tool()
S = t.SECTIONS


def rd(rva, n, dt):
    for name, (va, rp, rsz) in S.items():
        if va <= rva < va + rsz:
            off = rp + (rva - va)
            return name, np.frombuffer(t.mm, dtype=dt, count=n, offset=off)
    return None, None


cands = []

# ---- candidate 1: .text stride-72 u32 struct array (scan_v5 GK-row family) ----
rva = 0x04D08250
sec, v = rd(rva, 12 * 72, "<u4")
v2 = v.reshape(12, 72)
cands.append({
    "rva": "0x%08X" % rva, "section": sec, "elem_type": "u32", "count": 864,
    "shape_guess": "[12][72] (stride-72 records, NOT [14][54])",
    "values": [int(x) for x in v],
    "row_sums": [int(x) for x in v2.sum(axis=1)],
    "xref_funcs": [],
    "confidence": "low",
    "why": ("scan_v5 (strict GK-row detector: all 18 outfield-only attrs zero AND >=8 of 20 GK attrs "
            "nonzero; all 8 element types x all alignments x all 13 sections) produced 1855 raw GK-row "
            "starts collapsing into 124 strided families, ALL inside .text 0x04D05341..0x04D0EF30. "
            "Decoding shows a 72-byte record array whose u32 view yields a fake GK row purely from zero "
            "padding plus 8-byte pointers (0x184A3A6F0, 0x184A3A920, 0x184A3BC80). No RIP-relative xrefs "
            "to the family start from .xtext/.text/.tls$. REJECTED: zero-padding coincidence; row width "
            "is 72 not 54 and the counts match none of 14/15/54/56/64.")
})

# ---- candidates 2-4: .tls$ serialized-database u8 windows (scan_v6 two-sided) ----
for rva in (0x17890B1C, 0x178919CC, 0x178A1C96):
    sec, v = rd(rva, 16 * 54, "<u1")
    v2 = v.reshape(16, 54)
    cands.append({
        "rva": "0x%08X" % rva, "section": sec, "elem_type": "u8", "count": 864,
        "shape_guess": "[16][54] window inside the .tls$ 0x1785B000..0x17ABB000 blob",
        "values": [int(x) for x in v],
        "row_sums": [int(x) for x in v2.sum(axis=1)],
        "xref_funcs": [],
        "confidence": "low",
        "why": ("scan_v6 (two-sided role signature: a GK row AND an outfield row in the same table, "
                "strides 54..128, rows 14..20) returned 41648 candidates, ALL confined to .tls$ "
                "0x1785B000..0x17A80000. Hexdump of that region shows an embedded serialized binary "
                "database (person IDs such as 0x5D6F, -1/-8 sentinels, 0xFF runs, arbitrary 0..255 "
                "payloads); the u8 window satisfies the GK/outfield nonzero test by chance. Row values "
                "are arbitrary 0..255 with no weight structure (row0 nnz=21 sum=3260; row1 nnz=38 "
                "sum=6848). No RIP-relative xrefs from .xtext/.text/.tls$. REJECTED: random database "
                "bytes, not weights.")
    })

# ---- candidate 5: 40x40 JOB_PREFERENCES matrix ----
rva = 0x04EF88D0
sec, v = rd(rva, 40 * 40, "<u1")
v2 = v.reshape(40, 40)
cands.append({
    "rva": "0x%08X" % rva, "section": sec, "elem_type": "u8", "count": 1600,
    "shape_guess": "[40][40] lower-triangular",
    "values": [int(x) for x in v],
    "row_sums": [int(x) for x in v2.sum(axis=1)],
    "xref_funcs": ["0x15387F0", "0x153C380", "0x171D310", "0x3BBAD30", "0x1542790", "0x1545360",
                   "0x1539840", "0x153AD80", "0x1B425F0", "0x3A66E20"],
    "confidence": "low",
    "why": ("40x40 u8 lower-triangular preference matrix (JOB_PREFERENCES) with 23 RIP-relative xrefs "
            "from .xtext. Dimensions are 40x40, matching none of 14/15 x 54/56/64, and the referencing "
            "functions handle staff job preference IDs. REJECTED: not a per-position player attribute "
            "weight table.")
})

# ---- candidate 6: col-major [54][16] u8 block in .xtext ----
rva = 0x04C354A5
sec, v = rd(rva, 54 * 16, "<u1")
v2 = v.reshape(54, 16)
cands.append({
    "rva": "0x%08X" % rva, "section": sec, "elem_type": "u8", "count": 864,
    "shape_guess": "[54][16] column-major",
    "values": [int(x) for x in v],
    "row_sums": [int(x) for x in v2.sum(axis=1)],
    "xref_funcs": [],
    "confidence": "low",
    "why": ("Col-major [54][16] u8 block that passed a naive row-sum heuristic in an earlier pass. "
            "Values are mixed noise (contains 0xFF runs and byte-coded data), there are no RIP-relative "
            "xrefs, and the 16-column width does not correspond to 14/15 positions. REJECTED.")
})

# ---- candidate 7: 'WEIGHTS' jump table (team selection) ----
rva = 0x050AB488
sec, v = rd(rva, 64, "<u4")
cands.append({
    "rva": "0x%08X" % rva, "section": sec, "elem_type": "u32", "count": 64,
    "shape_guess": "jump table (not a weight table)",
    "values": [int(x) for x in v],
    "row_sums": [],
    "xref_funcs": ["0x01200F0"],
    "confidence": "low",
    "why": ("Associated with the ASCII keys 'WEIGHTS' / 'WEIGHTS_DATA_VERSION' at 0x050AAD50 / 0x050AAD69. "
            "This is the team-selection-weighting jump table (TSF_*) consumed by func 0x01200F0 - it "
            "scores a whole XI, not per-position player attributes. REJECTED: wrong domain.")
})

notes = (
    "NEGATIVE RESULT - no static per-position attribute weight table exists in game_plugin.dll. "
    "Exhaustive scans performed (numpy + mmap over the full 406 MB image, all 13 sections, all "
    "alignments, element types u8/i8/u16/i16/u32/i32/f32/f64):\n"
    " * scan_v5 - strict GK-row signature (zero on all 18 outfield-only attributes AND >=8 of 20 GK "
    "attributes nonzero): 1855 raw starts -> 124 strided families, ALL in .text 0x04D05341..0x04D0EF30 "
    "(72-byte record array with 8-byte pointers; zero-padding coincidence). REJECTED.\n"
    " * scan_v6 - two-sided role signature (GK row AND outfield row in the same table, strides 54..128, "
    "rows 14..20): 41648 candidates, ALL in .tls$ 0x1785B000..0x17A80000, which hexdump shows to be an "
    "embedded serialized binary database (person IDs, -1/-8 sentinels, arbitrary 0..255 payloads). "
    "REJECTED.\n"
    " * bitmask_scan - 14..20 consecutive u64 per-position attribute bitmasks with GK/outfield "
    "constraints: 0 candidates.\n"
    " * float32 scans for plausible counts (54, 56, 64, 14, 15, 756, 810, 784, 896) with small-magnitude "
    "weight-like values and near-constant row/column sums: no table-shaped hit.\n"
    " * No 'WeGK/WeDL/WeDR/WeDC/WWBL/WWBR/WDMC/WeML/WeMR/WeMC/WAML/WAMR/WAMC/WeST' editor debug field "
    "strings exist anywhere in the image.\n"
    " * There is no 'RCA' / 'recommended current ability' concept; CA is u16 at player+0x264 and PA is "
    "i16 at +0x266. Only max_current_ability / min_current_ability / use_current_ability / "
    "PLAYER_CURRENT_ABILITY_FILTER_RULE / PLAYER_POTENTIAL_ABILITY_FILTER_RULE / "
    "NON_PLAYER_STAR_RATING_FILTER_RULE strings exist.\n\n"
    "WHAT THE ENGINE ACTUALLY DOES - the per-position/role attribute weighting is DATA-DRIVEN, not a "
    "static DLL table:\n"
    " * 0x03ADF110 (size 0x113) registers the QME player-ratings schema keys into globals "
    "0x058DBE10..0x058DBE78: player_ratings_data, coefficients, version, name, role_data, "
    "role_lookup_data, start_value, role, index, value, values, positive_multiplier, negative_multiplier, "
    "expected_score_data.\n"
    " * 0x04C2C810 (size 0xABB) registers qme_stat_relevant_attribute_data / qme_distribution_data and "
    "the keys values, relevant_attributes, possession, team_shots, opposition_shots, team_goals, "
    "opposition_goals, position, current_ability, minutes_played, stat_type, stat_value, attribute_score, "
    "attribute_window, ability_window, distribution_type, mean, variance into 0x058DBE80..0x058DBF18.\n"
    " * 0x00122B00 (size 0x1522) is the QME player-ratings consumer: it loads role_data / role_lookup_data "
    "/ start_value / positive_multiplier / negative_multiplier / expected_score_data and divides the "
    "multipliers by 1000.0 (movss xmm14,[rip+0x4b6e424]=1000.0 ; cvtsi2ss ; divss) to build a "
    "per-attribute multiplier array indexed by an attribute index read as 'movsx r12, byte ptr [rsi+0x20]'.\n"
    " * 0x00121520 (size 0x44E) builds the per-stat relevant-attribute lists: it fetches the "
    "'relevant_attributes' key (0x058DBE98) and resolves each entry as an ATTRIBUTE NAME STRING against "
    "a 69-entry (0x45) name->ID table at object+0x58 (loop bound 'cmp rbp, 0x45', strcmp via 0x04C35450), "
    "storing the resolved attribute ID as a byte. So the weights are keyed by attribute name, not by a "
    "fixed numeric matrix.\n"
    " * 0x00124F70 consumes the distribution mapping (position / attribute_score / attribute_window / "
    "ability_window).\n"
    " * All of the above are instantiated from the QME object constructor 0x04BFB570 (size 0xA81), which "
    "initialises 45 sub-objects at rsi+0x38..rsi+0x198 and calls 0x00121520 at 0x04BFBFCD and 0x00124F70 "
    "at 0x04BFBFD5.\n\n"
    "WHERE THE DATA IS NOT: the QME rating data is absent from every file in the FM27 install. A recursive "
    "walk of the install root for the strings player_ratings_data, role_lookup_data, relevant_attributes, "
    "role_data, positive_multiplier and attribute_score returned 0 hits. All 10 .fmf containers were "
    "decompressed (zstd, magic 28 b5 2f fd) and contain only small XML configs (achievements 77 KB, "
    "leaderboards 12 KB, media 1.4 KB, settings 343 B, store 768 B, constants 38 B, filters 60 B, "
    "training 112 B, profanity_filter 329 B; languages.fmf is a multi-frame stream yielding only 4096 B "
    "from a single frame). The rating data must therefore come from the runtime database / save game, "
    "not from a static asset.\n\n"
    "OTHER NOTES: .sdata (0x1A9000) is entirely zero in the file; .xdata (0xFA000) holds runtime-initialised "
    "globals that are also zero in the file. The 'attribute masking globals' previously reported at "
    "0x058700C8 / 0x05870108 / 0x0587E748 / 0x058791C8 are boolean debug flags registered by 0x05F34B0 "
    "(disable_attribute_masking etc.), NOT attribute bitmasks. 'JOB_WEIGHTING' / 'GK_WEIGHTING' / "
    "'OUTFIELD_WEIGHTING' (0x04F87356..0x04F87384) are staff job weighting keys, and "
    "'coefficient_weighting_list' / 'coefficient_weighting_value' (0x04DEC286 / 0x04DEC2A1) are "
    "competition config keys - neither is a player attribute weight table.\n\n"
    "Attribute name strings: alphabetical block .text 0x04E8CD2D..0x04E8CF09 (Acceleration, Aerial Reach, "
    "Aggression, Agility, Anticipation, Balance, Bravery, Command Of Area, Communication, Composure, "
    "Concentration, Crossing, Decisions, Dribbling, Finishing, First Touch, Flair, Handling, Heading, "
    "Injury Proneness, Jumping Reach, Kicking, Long Shots, Long Throws, Marking, Natural Fitness, "
    "One On Ones, Pace, Passing, Penalty Taking, Positioning, Reflexes, Stamina, Strength, Tackling, "
    "Technique, Throwing, Vision, Work Rate); plus Corners 0x04E8C970, Free Kicks 0x04E8C978, "
    "Leadership 0x04E9A04D, Dirtiness 0x05082409, Important Matches 0x05082413, Versatility 0x050823F1, "
    "Consistency 0x050823FD, Movement 0x05082437, Team Work 0x05082440, GK Eccentricity 0x050824B3, "
    "Rushing Out 0x050824CF, Tendency To Punch 0x050824E7."
)

out = {"candidates": cands, "notes": notes}
with open(r"<fm27game>/tracks/t25_ca_rca_engine/out/static_weights_scan.json",
          "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
print("wrote", len(cands), "candidates")
try:
    t.close()
except Exception as e:
    print("close:", e)

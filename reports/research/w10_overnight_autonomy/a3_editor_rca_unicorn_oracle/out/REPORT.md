# A3 — Official RCA / attribute-weight reverse engineering report

## Executive summary

**Status: HELD — no official RCA formula or certified weight table was located.** The static work found real position-code dispatchers and configuration/serialization references, but not a consumer proven to combine the 15 position scores and 54 player attributes into RCA/CA. No valid Unicorn call target, native object-offset map, or complete dependency model was available. Therefore no machine-code execution was attempted, no coefficients are reported as official, and no official residual distribution was fabricated.

O1 contains **521,500** `player_attributes` rows. All 521,500 UID-join to `basic_people` CA; 501,779 have CA > 0. This is sufficient coverage for a future cross-validation, but not a predictor. No `official_rca_oracle.py` was created.

## Evidence provenance

- Binary: `editor.exe`, SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`, ImageBase `0x140000000`.
- Static atlas: `scratch/w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite`, opened read-only.
- O1 warehouse: `scratch/w8_deep_overnight/o1_full_sqlite_warehouse/out/fm27_warehouse.sqlite`, opened read-only.
- Previous A3 evidence: `a3_rca_candidates.json`, `a3_round3_position_deep_trace.json`, `a3_round4_o1_validation.json` in this output directory.

## Exact VA and disassembly evidence

### Attribute accessors — not proven scorers

- Getter dispatcher: **`0x140FD9B90–0x140FD9FC5`**, 1,077 bytes / 289 indexed instructions.
  - `0x140FD9BA0: cmp edx, 0x50446a6c`
  - `0x140FD9BCB: lea rdx, [rip + 0xd73f2e]`
  - `0x140FD9BD2: movsxd rcx, dword ptr [rdx + rcx*4]`
  - `0x140FD9BD9: jmp rcx`
- Setter dispatcher: **`0x140FD78E0`**, 5,413 bytes / 1,372 indexed instructions.
- Atlas direct call sites: getter called at `0x140D71404` from `0x140D71390`; setter called at `0x140D14BD7` from `0x140D14B50`. Their callers/paths are consistent with general serialized database access; no evidence ties them to an RCA calculation.
- The getter/setter switches establish attribute access/dispatch, not attribute weighting or a CA/RCA formula.

### Position FourCC handling

Exact big-endian position identifiers occur in three code bodies:

- **`0x1415CEEF0`**: 2,367 bytes / 581 instructions; e.g. `0x1415CF0D3: cmp edx, 0x5765474b` (`WeGK`), plus corresponding `WeDL..WeST` comparisons.
- **`0x1415D0290`**: 9,610 bytes / 2,430 instructions; e.g. `0x1415D05FC: cmp edx, 0x5765474b`.
- **`0x1415D2820`**: 960 bytes / 245 instructions; e.g. `0x1415D2978: mov dword ptr [rbp - 0x10], 0x5765474b`.

These demonstrate position-code handling/dispatch. They do not, by themselves, establish a numerical score table or a consumer multiplying position/attribute values. The full hit list, instruction bodies, bytes, direct calls, direct callers, and RIP references are in `a3_round3_position_deep_trace.json` and `A3_ROUND3_TRACE.md`.

### Foot and CA-related candidates excluded

- **`0x1404CB280–0x1404CB57D`**, 765 bytes / 215 instructions. Exact references:
  - `0x1404CB2A0: lea rcx, [rip + 0x173ee0b]` → `left_hand`
  - `0x1404CB330: lea rcx, [rip + 0x173ed85]` → `right_hand`
  - `0x1404CB3C1: lea rcx, [rip + 0x173ecff]` → `left_foot`
  - `0x1404CB452: lea rcx, [rip + 0x173ec78]` → `right_foot`
  - `0x1404CB4E3: lea rcx, [rip + 0x173ebf2]` → `hips`
  These are string references in a serialized/config-name context; they do not establish native player-object loads or coefficients.
- **`0x1409612E0–0x1409624C2`**, 4,578 bytes / 1,228 instructions. References `domestic_average_rating`, `use_potential`, `use_current_ability`, and `ignore_condition`. Its recorded caller/callee and string evidence does not establish an RCA/CA predictor.
- Initial candidate ranking was heuristic because no separate “round 1 Top 15” artifact existed in the repository. These are candidates for inspection, not a certified top-15 scoring shortlist.

## Player block offsets and unresolved native layout

The verified serialized record block is 69 bytes: 15 positions followed by 54 `PD` attributes. In this serialized block, `PDlf` is byte offset **39** (record-body offset **69**) and `PDri` is byte offset **40** (record-body offset **70**). These are serialized offsets only. The native `ACTUAL_PLAYER` in-memory offsets and semantic left/right-foot coefficient use remain unknown. The full 69-field mapping is in `a3_rca_candidates.json`.

## Unicorn execution and O1 validation

- Unicorn oracle executions: **none**. No target function was proven to be the RCA consumer, and ABI/input state, native offsets, and required external calls were not closed. Feeding real or synthetic records to a speculative routine would not constitute an oracle result.
- Official predictions/residuals: **not computed**; official coefficients/formula are unavailable.
- O1 coverage: `player_attributes` **521,500** rows; `basic_people` **701,095**; UID join **521,500**; joined CA non-null **521,500**; CA > 0 **501,779**; CA range **0–192**; duplicate player-attribute UIDs **0**.
- Empirical regression coefficients from `scripts/w9_m1_ca_rca_exact_solver.py` are not official weights. PA is not treated as RCA, and no proxy residual histogram is mislabeled as an official comparison.

## Selftest results

All task verification scripts passed under the project Python launcher (`py -V:3.12 -B`):

| Script | Result |
|---|---|
| `scripts/a3_editor_rca_unicorn_oracle.py --selftest` | PASS |
| `scripts/a3_editor_rca_deep_trace.py --selftest` | PASS |
| `scripts/a3_official_rca_validation.py --selftest` | PASS |

The scripts also expose `--help`. No FM/editor process was started, and the external executable and O1/atlas databases were opened read-only.

## Closed and held boundaries

**Established:** editor binary identity/hash; exact attribute accessor entries; direct accessor call sites; exact position FourCC immediate comparisons/constants; 69-byte serialized layout; O1 row/join counts; heuristic candidates rejected as proof of scoring.

**Still held:** real RCA/CA scoring consumer; official position/attribute weights and referenced weight-table provenance; indirect/vtable dataflow; native ACTUAL_PLAYER field offsets; separate foot coefficients; exact RCA-to-CA transform; callable Unicorn ABI/dependency contract; official predicted-value residual distribution.

## Artifacts

- `REPORT.md` — this consolidated report.
- `A3_ROUND3_TRACE.md`, `a3_round3_position_deep_trace.json` — exact position FourCC and one-hop call/caller audit.
- `A3_ROUND4_VALIDATION.md`, `a3_round4_o1_validation.json` — O1 coverage and cross-validation disposition.
- `a3_rca_candidates.json` — top heuristic static candidates, full indexed instruction bodies and 69B serialized mapping.
- `DONE.md` — task status.

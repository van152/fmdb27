# b51 progress

## Scope and safety
- Branch: `work/b51-summary-hist`; starting HEAD `f66cd376b30972e0cca99f83ed0c85b21b55d52e`.
- Read the required main-tree `AGENTS.md` and `README.md`, plus worktree `reports/DBDAT_FORMAT.md`, `reports/dbdat_decode/HIST_DT.md`, `summary_dat.json`, and `summary_dat_read.json`.
- Game data is read-only; only this worktree may receive changes. `archive/`, `extracted/`, `ida/`, `input/`, and `resources_modding/` are junctions to the main tree and will remain untouched. No game/editor process or attach.
- Python 3.12.10 is available.

## Checkpoint 0 — 2026-11-17
- Starting evidence: summary.dat identity/layout and 54,086-record stream known; field meanings mostly unknown. Player history index/id alignment known; non-player relationship unresolved. Rare player row types ≥3 unresolved.
- 2430 source files exist on read-only `Z:`; analysis tools will use `py -V:3.12` and write generated artifacts only under this worktree.
- Next: infer/test non-player index↔id structure; sample rare history row types; conduct bounded summary field/IDA investigation; produce scripts, machine-readable maps, reports, handoff, and run 12-item regression.
- Evidence language follows L1/L2/L3/L4; no L4 claims.

## Checkpoint 1 — non-player history index complete
- Added `scripts/b51_nonpl_hist_index.py`; `--selftest` 5/5 true. Full analysis checks 10/10 true.
- `non_pl_hist_index`: 754,688 sorted pairs; 673,317 unique IDs, 81,371 duplicate-key entries, 8,145 `0xffffffff` sentinels. Its 746,543 valid ordinals are a one-to-one permutation of the 746,543 ranges in `non_pl_hist_id`.
- `non_pl_hist_id`: inclusive ranges, endpoints aligned to 24 bytes; all 746,542 adjacent gaps are exactly 24 bytes. `non_pl_hist_dt`: 3,212,443 24-byte rows; 2,465,900 covered records + 746,543 terminators; all next pointers and terminators valid; no trailing bytes.
- L1 structure conclusion documented in `reports/dbdat_decode/NONPL_HIST_INDEX.md`; machine output `reports/dbdat_decode/nonpl_hist_index.json`. No independent staff census/L2 claim.
- Next: rare row_type census + candidate named cross-checks; summary fields/serializer chain L3 investigation.

## Checkpoint 2 — rare history codes
- Added `scripts/b51_rare_hist.py`; synthetic selftest 4/4 true. Full 2430 census: 17 total row_type values, including 14 values >=3; counts include 515,581 terminal rows, while career rows are separately counted. All range/link checks pass.
- Machine evidence: `reports/dbdat_decode/rare_hist_types_b51.json`; report: `reports/dbdat_decode/HIST_RARE_TYPES_B51.md`. Named local-database samples were cross-linked for types 4/16/24, but no independent external L2 evidence justified a semantic name; explicit negative result is 0/14 rare codes L2-classified. Also searched repeated type-1 same-club rows and fee=0→later type-2 patterns; examples were not independent evidence for rare codes.
- Summary writer investigation completed; see Checkpoint 3. A temporary copy of `ida_focus.py` opened only `input/editor.exe` into `tmp_b51/ida_sandbox`; no protected `ida/*.i64` was opened. IDA's PDB provider attempted a lookup to `%LOCALAPPDATA%\\Temp\\ida\\editor.pdb\\...` and logged “Could not find PDB file”; no PDB symbols were loaded. Whether the failed resolver created empty temp-path entries is unverified; no outside-worktree cleanup/inspection was done, and no further IDA runs are planned. The focused IDB and sandbox were removed after evidence capture.

## Checkpoint 3 — summary.dat fields and L3 stopping point
- Added `scripts/b51_summary_fields.py`; synthetic selftest 5/5 true. Full read-only 2430 profile passes 6/6 checks: 1,648,018 B exact accounting, 54,087 delimiter occurrences / 54,086 candidate bodies, 53,742 17B bodies, 344 non-17B bodies, 117 extended candidates.
- `summary_field_map.json` lists 11 raw standard slots with offsets/widths/value profiles, plus block2, extension candidates and tail sections. No slot has an independent L2 name (0/11); L2 tests against pl_hist IDs and DBID candidates were weak/negative. `SUMMARY_SEMANTICS.md` records this as an explicit exhaustive negative, not a semantic success.
- L3 static editor.exe path: `sub_140FF3840` summary writer, caller `sub_140035F10` at xref `0x140036b0b`, `sub_14004AF40` summary log, nested vector helper `sub_140FF4420`. Source-member offsets/calls are identified, but no byte-for-byte mapping of each 17B raw slot to a semantic source member. L4 remains 0.
- `reports/DBDAT_FORMAT.md` updated to link the b51 closeout and accurately mark the remaining semantic gaps.

## Checkpoint 4 — verification and safe regression
- All three scripts pass `--help`, `--selftest --json`; actual `--json` output parsed successfully: summary (53,742 standard bodies), non-player (754,688 index / 746,543 ranges), rare history (17 row types / 4,515,803 physical rows).
- Full regression: **12 PASS / 0 FAIL / 0 SKIP**. To keep the main tree read-only, did not execute its runner in-place. The current main-tree runner was copied temporarily to `tmp_b51`, so its `ROOT` and generated outputs resolved to this worktree. Three temporary junctions exposed main-tree `dbc_decoded`, `decrypted`, and save samples as read-only inputs; all regression writes landed in worktree-local `dbc_encoded`, `repacked`, `save_decode/toc`, and `reports/qa`. Junctions were removed individually with `rmdir`; each target directory still existed afterward. Generated tracked test reports were restored after preserving the result here; temporary runner removed.
- The branch's older `scripts/run_regression.py` lacks the latest missing-input guards; an initial worktree run therefore produced 4 PASS / 6 SKIP / 2 missing-input FAIL. Those generated reports were restored; the safe full run above used the current main-tree runner copy and all inputs, then achieved 12/12 PASS.
- Handoff written: `reports/dbdat_decode/HANDOFF_B51.md`. All three acceptance tracks have explicit status: non-player L1 structure closed; rare types delivered as a 0/14 L2 negative; summary fields delivered as a 0/11 L2 negative with L3 writer path. The only unmet semantic discoveries are documented residuals, not silently promoted.
- Final actions: run final diff/check review, commit summary + handoff on this branch, then verify clean status. No further IDA or main-tree writes.
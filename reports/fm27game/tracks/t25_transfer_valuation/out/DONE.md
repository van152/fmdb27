# T25 Transfer Valuation — Delivery Summary

**Build**: Steam 26797085, game_plugin.dll base 0x7FF9BBE50000, fm.exe PID 2436  
**Method**: Read-only live memory via `t25_live_broker.py`; static analysis via `t25_re_toolkit.py`

## Deliverables (all in `tracks/t25_transfer_valuation/out/`)

| File | Contents |
|---|---|
| `REPORT.md` | Full technical report: clause structure, transfer value pipeline RVAs, clamping logic, position switch table, TRANSFER_MANAGER vtable, state machine, live results |
| `clause_kinds.json` | Raw kind/condition frequencies (28 kinds, 3,567 entries from 1,106 contracts), schema field names from binary, unresolved enum mapping |
| `verify_transfer_live.py` | Read-only live verification script (1,200 players, contracts, clauses) |
| `verify_result.json` | Live verification output: 1,200/1,200 players readable, transfer values and asking prices confirmed readable |

## What was confirmed

1. **Clause structure**: contract + 0x68 vector, 8-byte entries (u32 amount, u16 condition, u16 kind), 0xFFFFFFFF/0xFFFF sentinels. 28 distinct kind values observed with live frequencies (kind 32 = 818 entries, kind 38 = 797, kind 34 = 376, kind 22 = 357, kind 13 = 246, etc.). Condition 0xFFFF (65535) = none sentinel (2,459 entries).

2. **Clause field schema names**: Extracted from DLL data at RVA 0x4DEEDA1: `condition_kind`, `condition_polarity`, `condition_group`, `condition_param`, `condition_threshold`, `effect_kind`, `loan_effects`, `window_start`, `window_end`, `release_fee_rules`, etc.

3. **Transfer value calculation pipeline**:
   - Main calc: **0x1605D50** (writes initial value to player+0x1F4)
   - Clamp/sanitize: **0x1407F20** (clamps player+0x1F4 → player+0x234)
   - Final store: **0x1407FBB** (`mov [rcx+0x234], eax`)
   - Caller update loop: **0x31546D0** (iterates players, calls clamp)
   - Position switch table: **0x4E87920** (indices 0, 10, 20, 30, 40, 50, 60)
   - Clamp threshold: 250,001 GBP (0x3D091); window: 25,000 GBP (0x61A8)
   - Sentinel: 300,000,000 GBP = "Not for Sale"

4. **Transfer value fields**: `transfer_value` at player+0x234 (i32), `asking_price` at player+0x238 (i32, -1=unset). All 1,200 live players readable; 49 at exactly 300M GBP sentinel.

5. **State machine classes**: TRANSFER_MANAGER vtables at 0x4DFF2F8/0x4DFF308/0x4DFF338 (30 vfuncs, largest at 0xDBB790). FULL_CONTRACT 0x4C5DFB8, LOAN_CONTRACT 0x4F2A0F8, MOVE_TO_*_ACTION vtables (4 variants), TRANSFER_OFFER/LOAN_OFFER classes confirmed via RTTI.

## What remains unresolved

1. **Clause kind semantic names**: All 28 kind values unresolved — no name mapping found.
2. **Full valuation formula**: Inputs/weights/formula not fully decompiled; only pipeline structure and clamp params confirmed.
3. **TRANSFER_MANAGER vfunc semantics**: 30 methods not mapped to specific operations.
4. **Complete transfer mutation protocol**: Exact pool/registry/history/notification write order not traced.

## Safety compliance

- Zero memory writes to fm.exe
- No debugger attached, no breakpoints, no thread suspension
- Single-channel broker with file lock and RAM watchdog (>6GB free required)
- All data read via `Win32ProcessMemory(read_only=True)`

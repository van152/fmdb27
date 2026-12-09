# FM27 Transfer Valuation / Contract Clauses / Loan Engine — Reverse Engineering Report

**Build**: Steam 26797085 (game_plugin.dll, SizeOfImage=0x1849A000, link timestamp 0x6AFF57A2)  
**Target process**: fm.exe PID 2436, module base 0x7FF9BBE50000, ~32,881 players / ~19,064 clubs / ~20,719 staff  
**Method**: Read-only memory access via `t25_live_broker.py` (`Win32ProcessMemory(read_only=True)`), global file lock, RAM watchdog. No debugger, no breakpoints, no writes, no bulk dump.  
**Static analysis**: `t25_re_toolkit.py` (mmap PE parse, RTTI, vtable resolution, disassembly via capstone, xref call/data).

---

## 1. Contract Clause System

### 1.1 Clause data structure

Layout (from `layout.toml`, confirmed on live process):

| Field | Offset | Type | Notes |
|---|---|---|---|
| clauses vector | contract + 0x68 | (begin, end, capacity) | MSVC vector of 8-byte entries |
| entry + 0x00 | 0 | u32 amount | 0xFFFFFFFF = none sentinel |
| entry + 0x04 | 4 | u16 condition | 0xFFFF = none sentinel |
| entry + 0x06 | 6 | u16 kind | clause kind enum (unresolved) |

Contract size: 0xC8 bytes (db::FULL_CONTRACT).  
Loan contract size: 0x100 bytes (db::LOAN_CONTRACT).  
Loan terms (past shared fields): flags at +0xB0, option_fee +0xC0, monthly_fee +0xCC, unused_fee +0xD0.

### 1.2 Clause field schema names (from game_plugin.dll data)

Strings located at RVA 0x4DEEDA1–0x4DEEF1D describe the clause/condition/effect schema:

```
condition_kind, condition_polarity, condition_group, condition_param,
condition_threshold, window_start, window_end, loan_effects, effect_kind,
uses_bosman_rules, uses_chinese_first_contract_priority_rule,
bosman_highest_division_level, bosman_lowest_division_level,
main_contract_end_month, loan_contract_end_month,
loan_players_can_play_for_main_club, loan_players_can_have_loans_terminated,
loan_players_in_last_year_of_contract_have_no_future_fee,
loan_players_can_play_in_cup_matches, release_fee_rules, ...
```

### 1.3 Clause kind enumeration — LIVE STATISTICS

Sample: 1,200/32,881 players (evenly spaced), 1,106 unique contracts, 3,567 clause entries read. All 28 distinct `kind` values remain **semantically unresolved** — no switch-table or RTTI enum mapping was found that assigns names to these values.

| kind | frequency | kind | frequency | kind | frequency | kind | frequency |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 64 | 10 | 34 | 17 | 1 | 28 | 2 |
| 3 | 188 | 11 | 26 | 18 | 43 | 30 | 2 |
| 4 | 51 | 13 | 246 | 19 | 9 | 32 | 818 |
| 5 | 29 | 14 | 61 | 20 | 2 | 33 | 162 |
| 6 | 2 | 15 | 14 | 22 | 357 | 34 | 376 |
| 8 | 20 | 16 | 19 | 37 | 3 | 38 | 797 |
| | | | | 39 | 175 | 40 | 45 |
| | | | | 41 | 20 | 54 | 1 |

High-frequency values: 32 (818), 38 (797), 34 (376), 22 (357), 13 (246), 39 (175), 3 (188), 33 (162).

Condition raw values: 65535 (none sentinel, 2,459 entries) dominates; other observed values include 1 (354), 5 (173), 15 (188), 25 (277), 10 (60), 20 (19), 45 (10), 50 (8), and many singletons (35, 40, 75, 82, 100, 442, 559, 562, 771, 971, 1818).

### 1.4 Disassembly evidence for clause processing

- Clause serialization/deserialization at **RVA 0xA159B0**: reads `movzx eax, word ptr [r9 + 6]` (kind field at entry+6) with `rol ax, 8` byte-swap. Schema strings at RVA 0x4DEEDA1 (`condition_kind`) and 0x4DEEE1C (`effect_kind`).
- Clause-related RTTI classes: `IS_SELL_ON_CLAUSE_PRESENT_IN_TRANSFER_OFFER`, `IS_LOAN_BACK_CLAUSE_PRESENT_IN_TRANSFER_OFFER`, `BUY_BACK_CLAUSE_FOR_LOAN_USED_NEWS_ITEM`, `BUY_BACK_LOAN_CLAUSE_RESPONSE_OBJECT`, `CLAUSE_BUYOUT_NEWS`, `MIN_FEE_RELEASE_CLAUSE_*`, `OWN_PLAYER_SOLD_HAS_BUYBACK_CLAUSE`, `OWN_PLAYER_LOAN_HAS_RECALL_CLAUSE`.

---

## 2. Player Transfer Value / Asking Price — Original Algorithm

### 2.1 Field layout

| Field | Offset | Type | Notes |
|---|---|---|---|
| transfer_value | player + 0x234 | i32 GBP | 300,000,000 = "Not for Sale" sentinel |
| asking_price | player + 0x238 | i32 GBP | -1 = unset |

Live verification (1,200 players): 1,183 non-negative transfer values, 49 at exactly 300,000,000 (Not for Sale), 0 asking prices set.

### 2.2 Calculation pipeline (disassembled)

Three functions form the valuation pipeline:

| RVA | Role | Key behavior |
|---|---|---|
| **0x1605D50** | Main valuation calculation | Huge function (0x2B755 bytes). Computes initial transfer value and writes it to `player + 0x1F4` (working value) when currently `-1`. Contains a position-specific jump table at RVA 0x4E87920. |
| **0x1407F20** | Clamp / sanitize | Iterates player sub-objects, clamps values at source offsets 0x1EC–0x224 to destination offsets 0x22C–0x264. For transfer value: source `0x1F4` → destination `0x234`. |
| **0x1407FBB** | Final store | `mov dword ptr [rcx + 0x234], eax` — writes the clamped transfer value. |

### 2.3 Clamping logic (from disassembly of 0x1407F20, at 0x1407F89–0x1407FBB)

```
eax = [rcx + 0x1F4]        ; calculated transfer value
edx = [rcx + 0x234]        ; current stored transfer_value
if edx < 250001 (0x3D091):
    edx = eax              ; if current >= threshold, replace with calculated
r8d = eax + 25000 (0x61A8) ; upper window
if (edx < 250001) && (edx <= eax + 25000):
    skip write             ; keep current value if within window
else:
    eax = min(eax, edx)    ; clamp to upper bound
[rcx + 0x234] = eax        ; store result
```

Interpretation: if the current transfer value is below 250,001 GBP and within 25,000 GBP of the calculated value, it is left unchanged. Otherwise the calculated value (clamped to current + 25,000) is written. Threshold 250,001 GBP and window 25,000 GBP are hard-coded immediates.

### 2.4 Position-specific switch table

At RVA **0x4E87920**, a jump table indexed by a position/role-derived value dispatches to position-specific valuation code. Distinct targets observed:

| Index | Jump target (RVA) | Likely position |
|---|---|---|
| 0 | 0x10146F018 | (case 0 — possibly GK or default) |
| 10, 20 | 0x10146C73A | |
| 30, 40 | 0x10146DD83 | |
| 50 | 0x10146F06E | |
| 60 | 0x10146DE38 | |
| most others | 0x10146C5F4 | default |

Indices 0, 10, 20, 30, 40, 50, 60 align with the 15 position slots (GK, SW, DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR) at player + 0x150.

### 2.5 Caller

Function **0x31546D0** iterates player objects, calls the clamp function (0x1407F20) for each, and processes the clamped-vs-original difference. It checks global flags at 0x58791C6 and reads the game date from 0x58268E0 (same address as broker's `current_date`).

### 2.6 Algorithm status

The **full formula** (CA/PA, age, reputation, league coefficient, position, nationality weighting) is **not yet fully decompiled**. The main calculation at 0x1605D50 is a 0x2B755-byte function with many sub-calls. What is confirmed:

- Initial value written to `player + 0x1F4` when unset (-1)
- Value clamped via `player + 0x1F4 → 0x234` with threshold 250,001 and window 25,000
- Position-specific dispatch via jump table at 0x4E87920
- 300,000,000 GBP is the "Not for Sale" sentinel

### 2.7 Live cross-verification

Script `verify_transfer_live.py` read 1,200/1,200 players, 1,106 contracts, 3,567 clauses. All `transfer_value` (0x234) and `asking_price` (0x238) fields readable. 49 players at exactly 300,000,000 GBP confirm the sentinel. No asking prices were set in the sample (all -1).

---

## 3. Official Transfer / Loan State Machine

### 3.1 Key classes and vtables (from RTTI + vtable resolution)

| Class | VTable RVA | VFunc count | Notes |
|---|---|---|---|
| TRANSFER_MANAGER | 0x4DFF2F8 | 1 (offset 0) | Primary singleton |
| TRANSFER_MANAGER | 0x4DFF308 | 4 (offset 8) | Secondary interface |
| TRANSFER_MANAGER | 0x4DFF338 | 30 (offset 24) | Main interface — transfer/loan operations |
| FULL_CONTRACT (db::) | 0x4C5DFB8 | 41 (offset 0) | Full contract object |
| LOAN_CONTRACT (db::) | 0x4F2A0F8 | 32+ (offset 0) | Loan contract object |
| GAME_CONTRACT | 0x4E10658 | 7 (offset 0) | Base game contract |
| GAME_CONTRACT | 0x4E10698 | 7 (offset 8) | Secondary interface |
| BASIC_CONTRACT (db::) | 0x4C5E528 | 21 (offset 0) | Basic contract |
| MOVE_TO_OTHER_TEAM_ACTION | 0x4E320C8 | 11 (offset 0) | Transfer-out action |
| MOVE_TO_MY_TEAM_ACTION | 0x4E32008 | 11 (offset 0) | Transfer-in action |
| MOVE_TO_OTHER_TEAM_ON_LOAN_ACTION | 0x4E32248 | 11 (offset 0) | Loan-out action |
| MOVE_TO_MY_TEAM_ON_LOAN_ACTION | 0x4E32188 | 11 (offset 0) | Loan-in action |
| TRANSFER_OFFER | (REFERENCE_COUNTED) | — | Transfer offer object |
| LOAN_OFFER | — | — | Loan offer object |
| FULL_TRANSFER_OFFER | — | — | Full transfer offer |

TRANSFER_MANAGER singletons observed at live addresses 0x586B520 and 0x586CA40 (vtables 0x4DFF2F8 / 0x4DFF338).

### 3.2 TRANSFER_MANAGER main vtable (0x4DFF338, 30 vfuncs)

| Index | RVA | Likely role |
|---|---|---|
| 0 | 0xDE5270 | dtor / release |
| 1 | 0xDBB710 | query / check |
| 2 | 0xDBB750 | query / check |
| 3 | 0xDBB790 | **Large core function (0x2B07 bytes)** — transfer/loan processing |
| 4 | 0xDBE650 | — |
| 5 | 0xCAADD0 | — |
| 6 | 0xDE52B0 | — |
| 7–29 | 0xDA2B00 … 0xDC1B00 | Various transfer/loan/offer operations |

Function 0xDBB790 is the largest (0x2B07 bytes) and processes transfer-related data structures with reference counting and list manipulation.

### 3.3 Offer data structure (from layout.toml [transfers])

| Field | Offset | Type | Notes |
|---|---|---|---|
| offers vector | manager + 0x20 | (begin, end, capacity) | Pointers to FULL_TRANSFER_OFFER |
| due moves | manager + 0x50 | (begin, end, capacity) | Moves due on a day |
| offer fee | offer + 0x58 | u32 GBP | |
| offer state | offer + 0x8D | u8 | 19 = agreed/waiting, 20 = made |
| offer kind | offer + 0x86 | u8 | 2 = transfer with fee, 8 = free move, 1 = most loans |
| offer lapses | offer + 0x78 | date | 30 days from made |

Loan offer extras (LOAN_OFFER, size 0x128): wage share +0x100/0x108, option_fee +0x110, fee_kind +0x124, length +0x10C.

### 3.4 Move execution — safety concerns

Directly editing `player.team`, contract pointers, or roster vectors is **unsafe**: it bypasses vector allocation/capacity management, ownership updates, loan-record maintenance, squad registration, competition eligibility, relationships, promises, notifications, and UI caches. The engine's official path goes through TRANSFER_MANAGER → MOVE_TO_*_ACTION → offer acceptance → move execution on the due date.

RTTI confirms action classes: `MOVE_TO_OTHER_TEAM_ACTION`, `MOVE_TO_MY_TEAM_ACTION`, `MOVE_TO_OTHER_TEAM_ON_LOAN_ACTION`, `MOVE_TO_MY_TEAM_ON_LOAN_ACTION`, plus `ASK_INTERMEDIARIES_TO_OFFER_PLAYER_TO_CLUBS_ACTION`, `OFFER_TO_CLUBS_ACTION`, `WITHDRAW_TRANSFER_OFFER_ACTION`, `WITHDRAW_PLAYER_TRANSFER_OFFER_ACTION`, `OFFER_EXTEND_LOAN_ACTION`, `MAKE_BUY_BACK_OFFER_ACTION`.

### 3.5 Unresolved aspects of state machine

- Exact vfunc→semantic mapping for TRANSFER_MANAGER's 30 methods (no symbol names)
- Precise call graph edges between TRANSFER_MANAGER, offer objects, contract pools, and notification systems
- Complete list of object pools mutated during a transfer (roster vectors, contract pool, loan pool, history, news)
- Whether transfer value recalculation (0x31546D0 → 0x1407F20) is triggered as part of a move or runs on a separate schedule

---

## 4. Live Verification Results

**Script**: `tracks/t25_transfer_valuation/out/verify_transfer_live.py`  
**Timestamp**: 2026-12-04 02:38:37  
**Results**: `verify_result.json`

| Check | Result |
|---|---|
| Build identity matched | PASS |
| 1,200/1,200 players readable | PASS |
| transfer_value (0x234) readable | PASS |
| asking_price (0x238) readable | PASS |
| 1,106 unique contracts found | PASS |
| 3,567 clause entries read | PASS |
| 94 invalid/unreadable clause vectors | noted |
| Memory writes | NONE (read-only) |
| Debugger attached | NONE |
| Full coverage claimed | NO |

Transfer value distribution: 1,183 non-negative, 17 negative, 49 at exactly 300,000,000 (Not for Sale sentinel), 0 asking prices set.

---

## 5. Deliverables

| File | Status |
|---|---|
| `REPORT.md` | This document |
| `clause_kinds.json` | Raw kind/condition frequencies, schema names, unresolved enum |
| `verify_transfer_live.py` | Read-only live verification script |
| `verify_result.json` | Live verification results |
| `DONE.md` | Delivery summary |

---

## 6. Known Limitations

1. **Clause kind enum**: All 28 distinct kind values remain semantically unresolved. No name↔value mapping was found in RTTI, strings, or switch tables.
2. **Transfer value formula**: The full computation (inputs, weights, formula) is not fully decompiled. Only the pipeline structure (main calc → clamp → store) and clamping parameters (threshold 250,001, window 25,000) are confirmed.
3. **State machine**: TRANSFER_MANAGER vfuncs not semantically mapped; complete transfer mutation protocol not traced.
4. **Coverage**: 1,200/32,881 players sampled (~3.6%); not full-save coverage.

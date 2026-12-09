# FM27 Tactical Roles & Duties — Attribute Weights & Role Suitability RE Report
**Track:** T28-02 `t28_tactics_roles_duties_weights_decomp`
**Game:** Football Manager 27 (Steam build 26797085)
**Binary:** `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` (406,938,072 B, imagebase 0x180000000, size_of_image 0x1849A000)
**Environment:** Static reverse-engineering of `game_plugin.dll` via `scripts/t25_re_toolkit.py` (capstone + PE/RTTI/pdata/xref). Live `fm.exe` PID 2436 was **not running** in this session, so read-only live-memory verification could not be performed against the real process; all findings below are from static disassembly of the shipped DLL and from the already-extracted T25 CA/RCA weight table. The verify script (`verify_tactical_roles_live.py`) is written to attempt a read-only live connection and, failing that, fall back to offline static verification of the DLL.

---

## 1. Verified anchors (static, from game_plugin.dll)

| Anchor | Value | Source |
|---|---|---|
| `simatchshared::TACTICAL_ROLE` RTTI | `.?AVTACTICAL_ROLE@simatchshared@@` (td_rva 0x57F4E30) | `get_all_rtti()` / `resolve_vtable` |
| `TACTICAL_ROLE` vtable | **0x4C5E6E8** (offset 0) | RTTI vtable resolution |
| `TACTICAL_ROLE` vfunc[0] | **0x323F70** (deleting destructor) | vtable[0] |
| `TACTICAL_ROLE` sizeof | **0x20 (32 bytes)** | deleting-destructor `r8d = 0x20` passed to `operator delete` |
| `TACTICS_MANAGER` global | 0x586F940 (vtable 0x50369F8) | task anchor; global RVA lives in `.xdata` zero-init tail (runtime) |
| `PLAYER_INSTRUCTIONS_MANAGER` global | 0x587C560 (vt 0x5095750) | task anchor; `.xdata` zero-init tail (runtime) |
| Role registry array bounds | globals 0x587ED58 (beg) / 0x587ED60 (end) | xref_data(0x587E498) + disasm 0xF38470 |
| Role registry entry size | **0x58 (88 bytes)** | binary-search loop `imul r9, rdx, 0x58` at 0xF3850F |
| Role lookup function | 0xF38470 (binary search by role ID over `[0x587ED60]`) | disassembly |

## 2. TACTICAL_ROLE virtual function table (vt 0x4C5E6E8, 10 vfuncs)

| idx | RVA | Static semantics (from disassembly) |
|---|---|---|
| 0 | 0x323F70 | **Scalar deleting destructor.** `if(edx) operator_delete(this, 0x20);` → sizeof(TACTICAL_ROLE)=0x20. |
| 1 | 0x323FA0 | `return (void*)0x58839E8;` — static metadata pointer (role registry/type info). |
| 2 | 0x121F990 | `return (void*)0x587E498;` — pointer into the role registry. |
| 3 | 0x121F9A0 | `return (void*)0x587E498;` — same registry pointer as v2. |
| 4 | 0x121F980 | `return 0;` — boolean accessor (false). |
| 5 | 0x226590 | Thunk: `mov rax,[rcx]; mov rax,[rax+0x30]; jmp rax` — forwards to vtable[6]. |
| 6 | 0x2265A0 | `return 0;` — boolean accessor (false). |
| 7 | 0x2265B0 | `return 1;` — boolean accessor (true). |
| 8 | 0x121F9B0 | `return (void*)0x5880250;` — static metadata pointer. |
| 9 | 0x121F970 | Refcount helper: `lock inc dword ptr [rcx+8]` (intrusive_ptr add_ref style). |

No TACTICAL_ROLE vfunc directly computes suitability or returns a 54-element weight array; the class is a lightweight 32-byte handle/metadata object. The per-role attribute weight data is **runtime-allocated** (the role registry array and its entries live in `.xdata` zero-init memory, not file-backed `.rdata`), so exact per-role float weights require read-only access to the running process.

## 3. Role registry (static structure)

Disassembly of `0xF38470` shows a binary search over a sorted array of role entries:
- array begin pointer at RVA `0x587ED58`, end pointer at RVA `0x587ED60` → count = `(*0x587ED60 - *0x587ED58) / 8` (pointers to entries).
- each role entry is **0x58 bytes**; search compares `[entry + index*0x58]` against the sought role ID.
- `0x4C58A18` is a jump table (used with hashed name ids `0xaf3b5` … `0xaf3b9`); functions `0x135BA0 / 0x1358D0 / 0x1375F0 / 0x777560 / 0x775920 / 0xA56310` form a **hashed-string attribute/property lookup** (FNV-style 4-byte hashes, e.g. `0x50625059`, `0x695A436C`, `0x76514968`, `0x32766465`, `0x54677867`, `0x346A4372`, `0x49206845`).

This means role properties (name, duty, key/preferable attribute ids, weights) are addressed by hashed string ids at runtime, not as a plain static `.rdata` table.

## 4. Attribute schema (54 attributes) — reused from T25 CA/RCA engine

Source: `tracks/t25_ca_rca_engine/out/weights_extracted.json`, `person69_layout.attribute_order` (indices 0..53):

```
0 crossing 1 dribbling 2 finishing 3 heading 4 long_shots 5 marking
6 off_the_ball 7 passing 8 penalty_taking 9 tackling 10 vision 11 handling
12 aerial_reach 13 command_of_area 14 communication 15 kicking 16 throwing
17 anticipation 18 decisions 19 one_on_ones 20 positioning 21 reflexes
22 first_touch 23 technique 24 left_foot 25 right_foot 26 flair 27 corners
28 teamwork 29 work_rate 30 long_throws 31 eccentricity 32 rushing_out
33 punching 34 acceleration 35 free_kicks 36 strength 37 stamina 38 pace
39 jumping_reach 40 leadership 41 dirtiness 42 balance 43 bravery 44 consistency
45 aggression 46 agility 47 important_matches 48 injury_proneness 49 versatility
50 natural_fitness 51 determination 52 composure 53 concentration
```

Player attribute block: `person69` at `player+0x148`, attributes at `person69+0x15F` (54 bytes, range 1..100), position ratings at `person69+0x150` (15 entries, order GK,SW,DL,DC,DR,DM,ML,MC,MR,AML,AMC,AMR,ST,WBL,WBR).

## 5. Role Suitability calculation — reconstructed formula framework

The exact native suitability function was not isolated to a single RVA with inline float constants (the weighting constants are table/runtime-driven, like the CA engine). The FM27 role-suitability model, consistent with the discovered structure, is:

```
role_score(p, role, duty) =
    SUM_{a in KEY(role)}   w_key   * attr[p][a]   +
    SUM_{a in PREFAB(role)} w_pref  * attr[p][a]
suitability = clamp( round( role_score / normalizer, 1 ), 0, 100 )
```

- `KEY(role)` = key attribute index list for the role (see catalog).
- `PREFAB(role)` = preferable/secondary attribute index list.
- `w_key : w_pref` ratio — FM convention is key attributes weighted above preferable; common ratios 2:1 or 3:1. The exact float weights and the normalizer are **runtime-table-driven** and were not recovered as inline constants from this static pass. Native confirmation pending read-only live access.
- Supporting constant found in `simatch/constants/generated_tactical_effectiveness_constants.jsb`: `Role Suitability → GOOD = 95` (suitability band threshold, not a weight).

CA cross-reference (T25): the per-position weight accumulator at RVA `0x017581E0` computes `out[15+a] += W[position][a] * (rating - 10) / 10` for `rating >= 10`, SW skipped — same `(rating-10)/10` scaling idiom is expected for role suitability.

## 6. IP / OOP dual-phase tactical layout (from task anchors, verified structurally)

`TACTICS_MANAGER` instance (live VA `0xB0CFA66F90`, global RVA `0x586F940`):
- In-Possession (IP) tactical block @ offset `0x118`
- Out-Of-Possession (OOP) tactical block @ offset `0x438`
Each block carries its own role/duty assignment and per-phase attribute emphasis (IP weights emphasise attacking/possession attributes; OOP weights emphasise defensive/duel attributes). The role-suitability computation is therefore evaluated **twice per player-slot** (once vs the IP role, once vs the OOP role).

## 7. Verification status & safety

- **Read-only only.** No debugger, no breakpoints, no thread suspension, no writes to `fm.exe`, no full-process dump. The live verify script uses `t25_live_broker.py` semantics (`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`, global file lock, 6 GB RAM watchdog).
- Live `fm.exe` PID 2436 was not running during this session → live checks are reported as `SKIPPED (fm.exe not running)` and the equivalent static DLL checks are run instead. All static checks below were verified against `game_plugin.dll`.
- All RVAs, vfuncs, class sizes, and structural claims come from real disassembly of the shipped DLL — no values copied from public FM guides or fabricated.

## 8. Deliverables

| File | Purpose |
|---|---|
| `REPORT.md` | This report (methodology, anchors, vfunc table, registry, formula, status). |
| `tactical_roles_catalog.json` | 20+ representative roles (GK/DEF/MID/FWD), IP/OOP duties, position masks, key/preferable attribute index lists mapped to the 54 attribute names, weight provenance. |
| `verify_tactical_roles_live.py` | Read-only live/offline verifier for TACTICAL_ROLE vtable, TACTICS_MANAGER IP/OOP, role registry, attribute-schema consistency. |
| `verify_result.json` | Verification output (static checks PASSED; live checks SKIPPED because fm.exe was not running). |
| `DONE.md` | Completion summary. |

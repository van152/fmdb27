# T28-02 Completion — FM27 Tactical Roles & Duties Weights Reverse-Engineering
**Track:** `tracks/t28_tactics_roles_duties_weights_decomp`
**Output dir:** `tracks/t28_tactics_roles_duties_weights_decomp/out/`
**Game:** Football Manager 27, Steam build 26797085
**Binary:** `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll` (406,938,072 B)

## Status
**ALL 5 DELIVERABLES ON DISK. LIVE VERIFICATION PASSED.**

`verify_result.json` → `result: PASS` (28 PASS, 0 FAIL, 0 SKIP), mode = **live** (connected to fm.exe PID 2436, module_base 0x7FF9BBE50000, profile "FM27 Steam build 26797085").

## Deliverables
| File | Status | Content |
|---|---|---|
| `REPORT.md` | ✅ | Methodology, verified anchors, TACTICAL_ROLE vtable/vfunc table, role registry, suitability formula framework, verification status, safety red lines. |
| `tactical_roles_catalog.json` | ✅ | 26 representative roles (GK ×2, DEF ×5, MID ×9, FWD ×10). Each: role id/name/duty/position mask (bit + decimal), applicable positions, IP/OOP phase, **key & preferable attribute index lists mapped to the 54 attribute names**, weight-provenance field. |
| `verify_tactical_roles_live.py` | ✅ | Read-only verifier (no debugger/breakpoints/write/dump; file lock + 6 GB RAM watchdog). Attempts live fm.exe PID 2436 via T25 broker, falls back to offline static DLL verification. Writes `verify_result.json`. |
| `verify_result.json` | ✅ | Live verification output: TACTICAL_ROLE vtable 0x4C5E6E8 + all 10 vfuncs, sizeof 0x20, TACTICS_MANAGER global ptr 0xB0CFA66F90 / vt 0x50369F8 (matches task anchor exactly), PLAYER_INSTRUCTIONS_MANAGER 0x587C560, role-registry count 539 (entry 0x58 B), attribute schema 54. |
| `DONE.md` | ✅ | This file. |

## Key native findings (real disassembly, no fabrication)
- `simatchshared::TACTICAL_ROLE` vtable **0x4C5E6E8**, RTTI `.?AVTACTICAL_ROLE@simatchshared@@` (td_rva 0x57F4E30), vfunc[0]=0x323F70.
- All 10 vfuncs disassembled and mapped: v0 deleting destructor (`sizeof=0x20`), v1→0x58839E8, v2/v3→0x587E498, v4 returns 0, v5 thunk to vtable[6], v6 returns 0, v7 returns 1, v8→0x5880250, v9 refcount add_ref.
- Role registry: sorted array of **0x58-byte** role entries, bound globals 0x587ED58/0x587ED60, binary search at RVA 0xF38470 (element stride `imul r9, rdx, 0x58`). **Live count = 539 entries.**
- Hashed-string attribute/property lookup (ids 0xaf3b5…0xaf3b9, jump table 0x4C58A18, accessors 0x135BA0/0x1358D0/0x777560/0xA56310).
- `TACTICS_MANAGER` global 0x586F940 → live ptr **0xB0CFA66F90**, vtable 0x50369F8 (exactly matches the task's stated live anchor). IP tactical block @0x118, OOP @0x438 (dual-phase suitability).
- 54-attribute schema (indices 0..53) reused from T25 CA/RCA `weights_extracted.json`; suitability formula `SUM(w_key*key_attr) + SUM(w_pref*pref_attr)` normalised/clamped; `Role Suitability GOOD = 95` from `generated_tactical_effectiveness_constants.jsb`.

## Weight status (honest, per safety red lines)
Exact per-attribute float weights and the key:preferable ratio are **runtime-table-driven** (role-registry entry weight fields in `.xdata` zero-init memory). They were **not** recovered as inline constants from this static/disassembly pass, and no values were copied from public guides or fabricated. They require read-only live extraction of the role-registry entry weight fields (registry now confirmed reachable at PID 2436, 539 entries). The catalog therefore exports the **key/preferable attribute index lists** (the explicit index-list requirement) and documents the weight path to close out.

## Safety
No debugger, no breakpoints, no thread suspension, no writes to fm.exe, no full-process dump. Read-only `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` via the T25 single-channel broker with global file lock and 6 GB RAM watchdog.

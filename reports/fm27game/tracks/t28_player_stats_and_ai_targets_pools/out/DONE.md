# T28 Completion Summary — FM27 Player Stats & AI Targets Pools

**Status**: ALL 5 DELIVERABLES FALLON + LIVE VERIFICATION PASSED  
**Track**: t28_player_stats_and_ai_targets_pools  
**Build**: FM27 Steam 26797085 (`game_plugin.dll`, base 0x7FF9BBE50000)  
**Target**: `fm.exe` PID 2436 (read-only, no debugger, no write, no suspend)

---

## Deliverables (all in `out/`)

| File | Status | Description |
|------|--------|-------------|
| `REPORT.md` | ✅ | Full reverse engineering report — pool headers, record layouts, function RVAs, AI scoring logic, average rating calc |
| `stats_targets_catalog.json` | ✅ | Machine-readable catalog of pools, records, fields, functions, cross-pool relationships, disassembly evidence |
| `verify_stats_targets_live.py` | ✅ | Read-only live verification script connecting to PID 2436 via `t25_live_broker.py` |
| `verify_result.json` | ✅ | Output of live verification — all cross-validations PASSED |
| `DONE.md` | ✅ | This file |

---

## Key Findings

### Pool Headers (verified via live read-only memory)

| Pool | RVA | used_cnt | slot_size | first_chunk | Matches Expected |
|------|-----|----------|-----------|-------------|------------------|
| TARGET_DATA | 0x587EA90 | 151,811 | 8 | 10,240 | ✅ |
| PLAYER_STATS | 0x58841E8 | 149,974 | 32 | 10,240 | ✅ |
| FULL_PLAYER_STATS_ARRAY | 0x588CD10 | 131,446 | 136 | 1,024 | ✅ |

All three `used_cnt` values from live memory match the track prompt exactly.

### Pool Header Format (64 bytes, reverse engineered)

| Offset | Type | Field |
|--------|------|-------|
| 0x00 | QWORD | chunks_beg |
| 0x08 | QWORD | chunks_end |
| 0x10 | QWORD | chunks_cap |
| 0x18 | QWORD | first_free |
| 0x20 | QWORD | unk1 |
| 0x28 | QWORD | unk2 |
| 0x30 | DWORD | free_cnt |
| 0x34 | DWORD | used_cnt |
| 0x38 | DWORD | slot_size |
| 0x3C | DWORD | first_chunk |

### Key Functions (from capstone disassembly of game_plugin.dll .xtext)

| RVA | Function |
|-----|----------|
| 0x01C81200 | PLAYER_STATS alloc/sample (slot_size=0x20, pool 0x58841E8) |
| 0x030BA490 | PLAYER_STATS field reader (max field index 0xA3) |
| 0x030BD4F0 | PLAYER_STATS slot getter |
| 0x030BD7F0 | Average rating calc (default 6.5 from 0x4DFD030, field index 0x54) |
| 0x00ED23F0 | TARGET_DATA alloc/manage (large function, 0x8C0C bytes) |
| 0x00EDB330 | TARGET_DATA reader |
| 0x00EDE430 | TARGET_DATA reader 2 |

### AI Target Scoring (0xED23F0)

Reads target object fields: `dword[rdi+0x78]` (score), `qword[rdi+0x20]` (passed to comparison at 0x52CDD40), `byte[rdi+0x48]` (flag), `dword[rdi+0x40]` (refcount, lock dec), `byte[rdi+0x61]` (flag). Threshold-based prioritization.

### Average Rating Calculation (0x30BD7F0)

Loads f64=6.5 default from `0x4DFD030`. Calls field reader `0x30BA490(record, field_index=0x54, type=5/0/4)`. Returns default if all return -1.0. Minimum appearance threshold enforced via non-null record check and minutes_played > 0.

---

## Safety Compliance

- ✅ Read-only OpenProcess (PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)
- ✅ No debugger attached, no breakpoints set
- ✅ No threads suspended
- ✅ No bytes written to fm.exe memory
- ✅ No full process dump
- ✅ Global file lock via t25_live_broker.py (concurrency=1)
- ✅ RAM watchdog checked (39.26 GB free at time of run)

---

## Live Verification Results

`verify_result.json` confirms:
- All 3 pool headers read correctly from live memory
- All `used_cnt` values match expected (151811 / 149974 / 131446)
- TARGET_DATA: 500 target groups sampled
- PLAYER_STATS: 500 records sampled
- FULL_PLAYER_STATS_ARRAY: 261 records sampled (partial read due to sparse chunk mapping)
- `all_passed: true`
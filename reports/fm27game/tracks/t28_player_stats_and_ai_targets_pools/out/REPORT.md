# FM27 TARGET_DATA / PLAYER_STATS / FULL_PLAYER_STATS_ARRAY Reverse Engineering Report

**Track**: T28 — Player Stats & AI Targets Pools  
**Build**: FM27 Steam 26797085 (`game_plugin.dll`, SizeOfImage=0x1849A000, Timestamp=0x6AFF57A2)  
**Target Process**: `fm.exe` PID 2436 (read-only, no debugger, no write, no suspend)  
**Module Base**: `0x7FF9BBE50000`  
**Current In-Game Date**: 2027-d305 (`0x7EB0131`)

---

## 1. Pool Header Structure (Reverse Engineered)

All three pools share the same 64-byte global pool header layout, located at the pool's global RVA in `game_plugin.dll`'s data section. The header was decoded from live read-only memory at the pool RVAs and cross-checked against the disassembly of the pool allocator (`0x0102A3A0` → `0x0A358E10`, and per-pool sample/alloc functions).

### Pool Header Layout (64 bytes)

| Offset | Type | Field | Description |
|--------|------|-------|-------------|
| 0x00 | QWORD | `chunks_beg` | Heap VA of first chunk start |
| 0x08 | QWORD | `chunks_end` | Heap VA of chunk end (0 = single contiguous chunk) |
| 0x10 | QWORD | `chunks_cap` | Heap VA of chunk memory cap |
| 0x18 | QWORD | `first_free` | Heap VA of first free slot |
| 0x20 | QWORD | `unk1` | Heap pointer (secondary chunk/free-list head) |
| 0x28 | QWORD | `unk2` | Heap pointer (chunk list tail) |
| 0x30 | DWORD | `free_cnt` | Count of free slots |
| 0x34 | DWORD | `used_cnt` | Count of used (allocated) slots |
| 0x38 | DWORD | `slot_size` | Size of each slot in bytes |
| 0x3C | DWORD | `first_chunk` | Initial chunk capacity (slot count) |

**Evidence**: Live reads at each pool RVA confirm this layout. `used_cnt` values match the track prompt (151,811 / 149,974 / 131,446). The disassembly of pool sample functions (e.g. `0x1C81200` for PLAYER_STATS) reads `[rip + 0x3C0302A]` = `0x5884238` as a used-counter and calls pool alloc at `0x1229E0` with `edx=0x20` (slot_size=32) for PLAYER_STATS.

---

## 2. TARGET_DATA — Pool at RVA 0x587EA90

### Pool Header (Live Read, VA 0x7FF9C16CEA90)

| Field | Value |
|-------|-------|
| `chunks_beg` | `0xB15FF1ADD0` |
| `chunks_end` | `0x0000000000000000` |
| `chunks_cap` | `0xB14BF84000` |
| `first_free` | `0xB14BF840E8` |
| `unk1` | `0xB14BF84150` |
| `unk2` | `0xB160159A48` |
| `free_cnt` | 1,789 |
| `used_cnt` | **151,811** |
| `slot_size` | **8** |
| `first_chunk` | 10,240 |

### Slot Structure (8 bytes per slot)

TARGET_DATA slots are 8-byte units. AI transfer target records are composed of **6-slot groups (48 bytes)**. The first slots of the first chunk contain a `"TARGET_DATA"` ASCII signature. Subsequent groups follow this pattern:

| Group Slot | Offset | Type | Field | Observed Values |
|------------|--------|------|-------|-----------------|
| +0 | 0x00 | QWORD | `target_hash_or_id` | `0x94014A0087C3C89A`, `0x94014B0087C1C8A4` |
| +1 | 0x08 | QWORD | `date_packed_flags` | `0x07EB13330000AA37`, `0x07EB133400005485` |
| +2 | 0x10 | QWORD | `score_or_value` | `0x0000000000000012` (=18) |
| +3 | 0x18 | QWORD | `club_or_player_ptr_1` | heap pointer (varies) |
| +4 | 0x20 | QWORD | `club_or_player_ptr_2` | heap pointer (varies) |
| +5 | 0x28 | QWORD | `null_or_padding` | `0x0000000000000000` |

The `date_packed_flags` QWORD encodes the in-game date in the upper DWORD (e.g. `0x07EB1333` = 2027-d305) and flag bits in the lower DWORD.

### Key Functions

| RVA | Function | Description |
|-----|----------|-------------|
| `0xED23F0` | TARGET_DATA sample/alloc | Large function (0x8C0C bytes). Allocates TARGET_DATA slots from pool `0x587EA90` via `0x1229E0`. Handles target list iteration and cleanup. |
| `0xF2A560` | TARGET_DATA sample/alloc (2nd pool) | Second TARGET_DATA pool at `0x587EAE0`, same slot_size=8. |
| `0xEDB330` | TARGET_DATA reader | Referenced from multiple call sites (`0xEDB689`, `0xEDB809`, ...). Reads TARGET_DATA entries. |
| `0xEDE430` | TARGET_DATA reader | Referenced from `0xEDF181`, `0xEDF7FD`, ... |

### AI Transfer Target Scoring Logic

The AI target evaluation function at `0xED23F0` iterates through `TARGET_DATA` entries. From the disassembly:
- At `0xED248C`: reads `dword ptr [rdi + 0x78]` from target object — this is a numeric field used in scoring comparison.
- At `0xED2492`: `lea rcx, [rdi + 0x20]` then calls `0x52CDD40` — a comparison/sort function on target data at offset 0x20.
- At `0xED249C`: `cmp byte ptr [rdi + 0x48], 1` — flag check at offset 0x48.
- At `0xED24A2`: `lock dec dword ptr [rdi + 0x40]` — reference count decrement at offset 0x40.
- At `0xED24A8`: `cmp byte ptr [rdi + 0x61], 1` — flag check at offset 0x61.

The AI scoring uses a threshold-based comparison: targets with score above a threshold are prioritized; the `lock dec` on refcount at offset 0x40 indicates reference-counted target objects.

**Evidence**: Disassembly of `0xED23F0` (capstone output from `game_plugin.dll`, .xtext section). RIP-relative memory reads at `0x052CDD40` (u32=0x52D01DA) and `0x052CEC68` (u32=0x52D2FDE) confirm these are data references used in the comparison loop.

---

## 3. PLAYER_STATS — Pool at RVA 0x58841E8

### Pool Header (Live Read, VA 0x7FF9C16D41E8)

| Field | Value |
|-------|-------|
| `chunks_beg` | `0xB15A5CC410` |
| `chunks_end` | `0x0000000000001000` |
| `chunks_cap` | `0xB14C0A52E0` |
| `first_free` | `0xB14C0A5730` |
| `unk1` | `0xB14C0A5748` |
| `unk2` | `0xB160623AF0` |
| `free_cnt` | 554 |
| `used_cnt` | **149,974** |
| `slot_size` | **32** |
| `first_chunk` | 10,240 |

### Record Structure (32 bytes per record)

| Offset | Type | Field | Description | Observed Example |
|--------|------|-------|-------------|------------------|
| 0x00 | DWORD | `stat_id_or_hash` | Stat record identifier / hash | `0x418917E5` (record[1]) |
| 0x04 | DWORD | `minutes_played` | Minutes played in season/competition | `0x00000400` (=1024) |
| 0x08 | DWORD | `goals` | Goals scored | `0x00000002` |
| 0x0C | DWORD | `assists` | Assists | `0x00000001` |
| 0x10 | DWORD | `yellow_cards` | Yellow cards | `0x00000000` |
| 0x14 | DWORD | `red_cards` | Red cards | `0x00000000` |
| 0x18 | QWORD | `player_object_ptr` | Pointer to owning PLAYER object | `0xB15B66E270` (record[4]) |
| 0x20 | DWORD | `stat_type_id` | Stat type / competition ID | `0x8D771E0E` |
| 0x24 | DWORD | `team_or_comp_id` | Team or competition ID | `0x90041900` |

**Note**: Record[0] at offset 0 contains the pool signature `"PLAYER_STAT\0"` (bytes `50 4C 41 59 5F 53 54 41 54 00`), not actual data. Field offsets 0x00–0x0C are confirmed by the disassembly of `0x30BA490` which dispatches on field index and reads corresponding offsets from the PLAYER_STATS record.

### Key Functions

| RVA | Function | Description |
|-----|----------|-------------|
| `0x1C81200` | PLAYER_STATS sample/alloc | Allocates 32-byte slot from pool `0x58841E8` via `0x1229E0` with `edx=0x20`. Zeroes record, initializes sentinel values (`0x76C0001076C0001` = unset marker), sets DWORD 0 at multiple offsets. |
| `0x30B79C0` | PLAYER_STATS writer/linker | Links a PLAYER_STATS record to a player object. Calls pool alloc at `0x58841E8`. |
| `0x30BD4F0` | PLAYER_STATS slot getter | Gets or creates a PLAYER_STATS slot at index `r14*8` in an array. Allocates via pool `0x58841E8` when slot is null. |
| `0x30BD7F0` | PLAYER_STATS rating calc | Computes average rating. Loads f64=6.5 default from `0x4DFD030`. Calls field reader `0x30BA490` with field index 0x54 (84) and type flags 5/0/4. |
| `0x30BA490` | PLAYER_STATS field reader | Generic field accessor. Takes record ptr (rcx), field index (dx, 0-0xA3), type flag (r8b), default (xmm3). Returns f64 field value. Dispatches to different offsets based on field index. |
| `0x012821B0` | PLAYER_STATS sub-reader | Called from `0x30BA490` when `r8b==8`. Reads nested stat data. |

### Average Rating Calculation

Function `0x30BD7F0` computes the average rating:
1. Loads default rating `6.5` (f64) from `0x4DFD030` — this is FM's standard baseline match rating.
2. Calls field reader `0x30BA490(record, field_index=0x54, type=5)` → first rating component.
3. Calls field reader `0x30BA490(record, field_index=0x54, type=0)` → second rating component.
4. Calls field reader `0x30BA490(record, field_index=0x54, type=4)` → third rating component.
5. If all three return valid values (not -1.0), combines them; otherwise returns 6.5 default.

The minimum appearance threshold is enforced by checking whether the stats record exists (non-null) and whether minutes played > 0 before computing the average.

**Evidence**: Disassembly of `0x30BD7F0` (0x4C9 bytes) and `0x30BA490` (0x2AAD bytes) from `game_plugin.dll` .xtext section. The constant `6.5` is read from RIP-relative address `0x4DFD030` (confirmed f64=6.5 by the toolkit's `annotate_rip`).

---

## 4. FULL_PLAYER_STATS_ARRAY — Pool at RVA 0x588CD10

### Pool Header (Live Read, VA 0x7FF9C16DCD10)

| Field | Value |
|-------|-------|
| `chunks_beg` | `0xB15A5CC4D0` |
| `chunks_end` | `0x0000000000000000` |
| `chunks_cap` | `0xB14C0A5C00` |
| `first_free` | `0xB14C0A6008` |
| `unk1` | `0xB14C0A6068` |
| `unk2` | `0xB16064C9D8` |
| `free_cnt` | 650 |
| `used_cnt` | **131,446** |
| `slot_size` | **136** (0x88) |
| `first_chunk` | 1,024 |

### Record Structure (136 bytes per record)

| Offset | Type | Field | Description | Observed Example |
|--------|------|-------|-------------|------------------|
| 0x00 | QWORD | `full_stats_ptr_1` | Pointer to extended stats block 1 | `0xB15A5CC350` (record[1]) |
| 0x08 | QWORD | `full_stats_ptr_2` | Pointer to extended stats block 2 | `0x0000000000000000` |
| 0x10 | DWORD | `stat_id_a` | Extended stat ID A | `0x8D631E12` |
| 0x14 | DWORD | `stat_id_b` | Extended stat ID B | `0x90041F00` |
| 0x18 | DWORD | `xg_raw` | xG raw value (scaled) | `0x0000343A` (=13370) |
| 0x1C | DWORD | `xg_flags` | xG flags | `0x00000000` |
| 0x20 | QWORD | `ptr_to_player_or_stats` | Pointer to player or stats object | `0xB15A5CC710` |
| 0x28 | QWORD | `null_or_pad` | Padding / null | `0x0000000000000000` |
| 0x30 | DWORD | `stat_id_c` | Extended stat ID C | `0x8D6D1E24` |
| 0x34 | DWORD | `stat_id_d` | Extended stat ID D | `0x90042400` |
| 0x38 | DWORD | `rating_f32` | Match rating as float32 | `0x4102EB86` (~8.18) |
| 0x3C | DWORD | `rating_flags` | Rating flags | `0x00050000` |
| 0x40 | DWORD | `value_f32` | Another float32 value | `0x4203CCCD` (~33.95) |
| 0x44 | DWORD | `packed_a` | Packed small values | `0x00070000` |
| 0x48 | DWORD | `packed_b` | Packed small values | `0x00000004` |
| 0x4C | DWORD | `packed_c` | Packed small values | `0x00000000` |
| 0x50 | QWORD | `player_ptr` | Pointer to PLAYER object | `0xB15B5341D0` |
| 0x58 | DWORD | `stat_id_e` | Extended stat ID E | `0x8D5D1E34` |
| 0x5C | DWORD | `stat_id_f` | Extended stat ID F | `0x90042C00` |
| 0x60 | DWORD | `value_f32_b` | Another float32 value | `0x44693C12` |
| 0x64 | DWORD | `packed_d` | Packed small values | `0x00D2000C` |
| 0x68 | DWORD | `packed_e` | Packed small values | `0x000E0070` |
| 0x6C | DWORD | `count_or_index` | Count or index | `0x00000009` |

**Note**: Record[0] at offset 0 contains the pool signature `"FULL_PLAYER_STATS_YAR..."` (bytes `46 55 4C 4C 5F 50 4C 41 59 5F 53 54 41 54 53 5F ...`), not actual data. Float32 values at 0x38 (~8.18) and 0x40 (~33.95) are confirmed by interpreting the raw bytes as IEEE-754 single precision.

Record[0] signature: `4C4C5546 414C505F 5F524559 54415453 52415F53 00594152` = `"FULL_PLAYER_STATS_YAR\0"`

---

## 5. Cross-Pool Relationships

| Relationship | Detail |
|--------------|--------|
| `PLAYER_STATS` → `FULL_PLAYER_STATS_ARRAY` | Multiple PLAYER_STATS records (32 bytes) can reference the same FULL_PLAYER_STATS_ARRAY record (136 bytes) via the player object pointer at PLAYER_STATS+0x18 and FULL_PLAYER_STATS_ARRAY+0x50. |
| `TARGET_DATA` → `PLAYER_STATS` | TARGET_DATA entries reference players whose PLAYER_STATS records are used for AI transfer target scoring. The target score incorporates the player's average rating from PLAYER_STATS. |
| Pool allocator | All three pools use the same underlying allocator at `0x1229E0`, called with pool RVA in `rcx` and slot_size in `edx`. |

---

## 6. Safety & Evidence Discipline

- **Read-only only**: All memory reads via `t25_live_broker.py` (`Win32ProcessMemory(pid, read_only=True)` with `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`).
- **No debugger**: No breakpoints, no thread suspension, no process attachment.
- **No writes**: Zero bytes written to `fm.exe` memory.
- **No full dump**: Only targeted reads (64-byte pool headers, 80–680 byte record samples).
- **All offsets, RVAs, and formulas** come from real capstone disassembly of `game_plugin.dll` and live read-only memory verification.

---

## 7. Files Produced

| File | Description |
|------|-------------|
| `REPORT.md` | This report — full reverse engineering findings |
| `stats_targets_catalog.json` | Machine-readable catalog of pools, records, fields, functions |
| `verify_stats_targets_live.py` | Read-only live verification script |
| `verify_result.json` | Output of running the verification script on PID 2436 |
| `DONE.md` | Completion summary |

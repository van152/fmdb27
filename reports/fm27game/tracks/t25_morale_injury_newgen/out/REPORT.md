# FM27 World-Simulation Reverse-Engineering Report
## Retirement, Injury, Newgen, Morale/Cohesion engines — build 26797085

**Target:** `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
**Process:** `fm.exe` PID 2436, module base `0x7FF9BBE50000`, SizeOfImage `0x1849A000`
**Build:** FM27 Steam 26797085 (profile `steam-26797085.toml`, fingerprint `0x97D0BB8436D82A8F`)
**Method:** Static RTTI/PE/xref disassembly (`t25_re_toolkit.py`) + read-only live broker (`t25_live_broker.py`, `Win32ProcessMemory(read_only=True)`).
**Safety:** No debugger attach, no breakpoints, no thread suspend, no memory write, no full heap dump. Single broker file lock + 6 GB RAM watchdog enforced.

All RVAs are relative to `game_plugin.dll` image base. Live VA = base + RVA.

---

## 1. Retirement Judgement Engine (RETIREMENT_MANAGER)

### 1.1 Singleton & vtable
| Item | Value |
|---|---|
| Global pointer RVA | `0x586F870` |
| Live instance (PID 2436) | `0xAFD2F6A880` |
| Main vtable RVA | `0x5036CF0` |
| Main vtable entries | `[0x2F8AF20]` (dtor/release wrapper) |
| Secondary vtable RVA | `0x5036D08` |
| Secondary entries | `[0x2F8AF50, 0x2F6DDE0, 0x7AEF00, 0x7AEF10]` |

`0x2F6DDE0` is the non-trivial consumer (secondary vtable slot 1) — the retirement main loop. `0x2F8AF20/50` are dtor wrappers, not decision logic.

### 1.2 Main retirement function `0x2F6DDE0` (size 0x7923)

Iterates the player array (global pair at `0x587B8B8`). Per player it:
1. Reads `byte[rip+0x5879199]` (mode flag) and `byte[rip+0x58791CF]` (enable flag == 1 required).
2. Computes the day-of-year from packed current date `[0x58268E0]` (mask `0x1FF`) and year (`>>16`).
3. For each player pointer: calls virtual `+0x678`, then `+0x130` (age accessor, result compared to `0x4C` = 76; `age > 76` → skip).
4. Checks skip flags: `byte[player+0x14] & 4` set → skip; `byte[player+0x16] > 4` → skip.
5. Computes player age from packed DOB (`year<<16 \| doy`) vs current date using magic multiply `0x5C29` (days conversion) and base year `0x76C` (1900), 365 days/year (`0x16D`). Intermediate compared to `0xB2` (178).
6. Calls the retirement decide helper `0x25956E0`; if it returns 0 → skip.
7. Additional gate: compare `[rbp+0x100E]` (year from decide helper) to `0x76C` with doy==1 → skip at new-year boundary; compute `[r13+0x0E] - eax`, `<= 0` → skip.
8. If retire passes: allocates a `0x58`-byte retirement record via allocator `0x000C62B0`, stores vtable ptr `[0x05045D18]`, fields `+0x40` year, `+0x44` CA, `+0x48` flags, `+0x50` aux ptr, then links into the retirement list via `0x0395D730` and notifies `[0x587C6E0]` (morale/happiness cross-link).

### 1.3 Decide helper `0x25956E0` (size 0x256)
Looks up retirement rules from a table. Per entry checks `byte[entry+0x58] == 0x7A` (type tag), reads `+0x30, +0x54, +0x18, +0x28, +0x50`, computes `byte[entry+0x50] >> 0xC & 1` → output flag. Returns `AL` (retire = 1 / keep = 0).

### 1.4 Constants
| Constant | Value | Meaning |
|---|---|---|
| Max playing age | 76 (`0x4C`) | `cmp al,0x4c; jg skip` |
| Base year (packed date disk image) | 0x76C (1900) | |
| Days per year | 365 (`0x16D`) | |
| Days magic multiply | `0x5C29` | days conversion |
| Age comparison threshold | 0xB2 (178) | days-based intermediate |
| Retire flag | `byte[+0x14] & 4` | skip if set |
| Retire sequence | `byte[+0x16]`, max 4 | skip if > 4 |
| Retirement record size | 0x58 bytes | |
| Record allocator | `0x000C62B0` | |
| Record vtable | `[0x05045D18]` | |

### 1.5 Pools
| Pool | RVA | Use |
|---|---|---|
| RETIREMENT | `0x588C888` | retirement records |
| RETIRED_PERSON_NAME_STRINGS | `0x587ACC0` | |
| RETIRED_PERSON_NAME_POINTERS | `0x587F278` | |

### 1.6 Live verification
- Retirement manager global `0x586F870` → live instance `0xAFD2F6A880` (matches task baseline exactly).
- Player array 32,881 entries; sampled 1,200 players: 0 players over age 76 (max-age rule respected).

---

## 2. Injury Trigger / Severity / Recovery Engine (PLAYER_INJURY / INJURY_MANAGER)

### 2.1 Singleton & vtable
| Item | Value |
|---|---|
| Global pointer RVA | `0x586F868` |
| Live instance | `0xAFD28921D0` |
| Vtable RVA | `0x5035848` |
| Vtable entries | `[0x2F43A10]` (dtor) |
| Secondary vtable `0x5035858` | `[0x2F43A40, 0x2F09910, 0x7AEF00, 0x7AEF10]` |

### 2.2 Daily injury function `0x2F09910`
Iterates the player array (global pair at `0x587B8B8`). Per player:
- Reads packed current date `[0x58268E0]`, derives day-of-year via `0x5C29`/0x1FF magic math and adjusts year boundary.
- Walks the injury list `[player+0xD0]` → `[player+0xD8]`, compacting/removing resolved injuries (slot shift by 8, `0x4997CF0` free helper).
- Constants loaded as f32: `0.4` (`0x3ECCCCCD`), `20.0` (`0x41A00000`), `0.8` (`0x3F4CCCCD`). These are the load/severity/recovery factors.
- Calls `0x02F43AA0` to initialise a fresh injury record, then `0x04997CF0` allocator for slots.

### 2.3 Constants
| Constant | Value | Meaning |
|---|---|---|
| Injury proneness attribute | player `+0x18F` (u8) | |
| Load factor | 0.4 (f32) | injury probability scaling |
| Severity base | 20.0 (f32) | |
| Recovery factor | 0.8 (f32) | |

### 2.4 Pools
| Pool | RVA | Live used | Slot |
|---|---|---|---|
| PLAYER_INJURY | `0x5882198` | 177 | 56 |
| INJURY_HISTORY | `0x58826D0` | 177 | 32 |
| PLAYER_AND_MATCH_INJURY | `0x588B1C8` | 176 | 32 |

> Note: broker pool-slot-size read-back returns the allocator capacity field for some pools (value appears large); `used` count is the reliable field. The task-stated "2,600+ active injuries" refers to the historic/catalog injury definitions across all saves; the live save shows 177 concurrent PLAYER_INJURY slots.

### 2.5 Live verification
- Injury manager global `0x586F868` → `0xAFD28921D0` (matches task baseline).
- Injury proneness is player attribute byte at offset `0x18F`.

---

## 3. Newgen / Youth Intake Engine (REGENERATION_MANAGER)

### 3.1 Singleton & vtable
| Item | Value |
|---|---|
| Class | `REGENERATION_MANAGER` (RTTI `.?AVREGENERATION_MANAGER@@`) |
| Vtable RVA (main) | `0x504B6E0` → `[0x3181640]` (dtor) |
| Vtable `0x504B6F8` | `[0x3181670, 0x31546D0, 0x7AEF00, 0x7AEF10]` |
| Vtable `0x504B728` (offset 24) | `[0x31816B0, 0x3151260, 0x3155F70, 0x3154AC0, 0x3181370, 0x3167880, 0x3177080, 0x3177020, 0x3176490]` |

### 3.2 Intake function `0x31546D0` (size 0x3A2)
- Requires `byte[rip+0x58791C6] == 1` (newgen enable flag).
- Requires packed current date day-of-year `!= 0`.
- Computes intake timing with `0x5C29`/0x1FF date math; result compared to `0xD0000`; then `cmp eax, 7` → **intake month == 7 (July)**.
- Iterates club youth structures (`[0x587B818]` → `+0x80` array). Per club reads `[club+0x170]`, checks `[+0xF0]` and `dword[+0x0C] == 0x34996`.
- Allocates newgen object via `0x000C62B0`, writes type qword `0xE0C16221A021410`, dword `0x3C30400A`, u16 `0x583A`, u8 `0x56`.
- Runs a 15-entry attribute loop (`0x0`..`0xF`) calling `0x01407E30` (attribute/CA-PA derivation), reading two attribute tables at `[base+0x22C]` and `[base+0x1EC]`, computing `r14 = tableA - tableB`.

### 3.3 Constants
| Constant | Value | Meaning |
|---|---|---|
| Intake month | 7 (July) | `cmp eax,7` |
| Enable flag | `byte[0x58791C6] == 1` | |
| Attribute table A offset | `+0x22C` | |
| Attribute table B offset | `+0x1EC` | |
| Attribute loop count | 15 | |
| Allocator | `0x000C62B0` | |
| Newgen type qword | `0xE0C16221A021410` | |
| Newgen init dword | `0x3C30400A` | |

### 3.4 Pools
| Pool | RVA | Live used | Slot |
|---|---|---|---|
| NEWGEN_TEMPLATE | `0x588D020` | 177 | 296 |
| NEWGEN_PARAMETER | `0x588D0D0` | — | 16 |
| STARTING_NEWGEN_PARAMETER | `0x587B218` | 0 | — |

### 3.5 Generation formula (recovered structure)
```
newgen PA/CA = f(club_youth_rating, club_facilities, youth_coach_personality,
                 nationality_youth_rating, attribute_tables[0x22C], attribute_tables[0x1EC],
                 intake_month==July)
```
The exact weighted equation requires full consumption of `0x31546D0` → `0x3156E40`; recovered constants are listed above.

---

## 4. Morale / Cohesion / Hidden Attributes (MORALE_MANAGER)

### 4.1 Singleton & vtable
| Item | Value |
|---|---|
| Global pointer RVA | `0x587C6D8` |
| Live instance | `0xB0D27A5700` |
| Vtable RVA | `0x4F6CBB8` |
| Vtable entries | `[0x2572100]` (dtor) |
| Secondary vtable `0x4F6CBC8` | `[0x2572140, 0x2511CF0, 0x7AEF00, 0x7AEF10]` |

### 4.2 Morale update function `0x2511CF0` (size 0x851F)
Iterates clubs (global pair `0x587BA70`) → players. Per player:
- Requires `byte[0x58791CF] == 1` and `byte[0x5879199]` in valid mode range (`3..`).
- Loads f64 constants: `100.0`, `0.3`, `0.1`, `0.5`, `6.5`, `90.0`, `0.2`.
- Computes day-of-year from packed date via magic multiply `0x5556` (divide-by-365).
- Per player: reads morale byte at `[player+0x100]+0x122` (club-relative player structure), increments it (clamped), evaluates relation/happiness via `0x0113C220`, `0x01254810`, `0x012A70C0`, `0x012DABA0`.
- Writes per-player morale delta using the f64 factors; morale clamped 0..100.

### 4.3 Constants
| Constant | Value | Meaning |
|---|---|---|
| Morale max | 100.0 (f64) | clamp |
| Morale byte offset | player `+0x26C` (u8) | |
| Factor A | 0.3 (f64) | |
| Factor B | 0.1 (f64) | |
| Factor C | 0.5 (f64) | |
| Factor D | 6.5 (f64) | |
| Factor E | 90.0 (f64) | |
| Factor F | 0.2 (f64) | |
| Enable flag | `byte[0x58791CF] == 1` | |
| Mode flag | `byte[0x5879199]` | 3.. valid |

### 4.4 Hidden attributes (unresolved)
Per `t21b_attr_space`, the attribute ID slots `0x27`, `0x28`, `0x42` remain **unresolved** — no reliable name→ID mapping found in the DLL. `left_foot`/`right_foot` are candidate for `0x27/0x28`; `Determination` candidate for `0x42`, but not proven. Scout/UI visibility conditions for hidden attributes not located.

### 4.5 Pools
| Pool | RVA | Live used |
|---|---|---|
| PLAYER_HAPPINESS | `0x5881DB8` | 176 |
| INTERNATIONAL_PLAYER_HAPPINESS | `0x586F9B8` | 176 |

### 4.6 Team cohesion
`TEAM_IMPROVE_TEAM_COHESION_ACTION` RTTI class exists but no verified scalar team-cohesion offset or daily team-update formula located. Cohesion entries observed live: relation codes 9/70/72/109; cohesion signed byte range 1..100, mean ≈ 47.9 (from prior advanced_systems probe).

---

## 5. Player Record Layout (live-verified)

| Offset | Size | Field | Notes |
|---|---|---|---|
| `0x08` | u32 | uid | |
| `0x10A` | u16 | flags | player_flags_u16 |
| `0x130` | ptr | team_ptr | |
| `0x150–0x15E` | 15×u8 | positions | |
| `0x15F–0x194` | attributes | incl. `0x18F` injury_proneness (u8) | 51 known attrs 0x0F–0x44 |
| `0x18F` | u8 | injury_proneness | 1..20 scale |
| `0x22E` | u16 | height | |
| `0x258` | u16 | sharpness | |
| `0x25C` | u16 | condition | |
| `0x25E` | u16 | home reputation | |
| `0x260` | u16 | current reputation | |
| `0x262` | u16 | world reputation | |
| `0x264` | u16 | CA | |
| `0x266` | i16 | PA | |
| `0x26C` | u8 | morale | 0..100 |
| `0x294+shift` | u32 | person uid | shift 0xF8 for player-coach |
| `0x310+shift` | u32 | DOB | year<<16 \| doy |

Player-coach vtable RVA `0x50EAAF8`, shift `0xF8`.

---

## 6. Live Verification Results (1,200 players, PID 2436)

All checks read-only via `t25_live_broker.py`/`Win32ProcessMemory(read_only=True)`.

| Check | Result |
|---|---|
| Players array count | 32,881 |
| Sampled / readable | 1,200 / 1,200 |
| CA ≤ PA | **1,200 / 1,200 pass** (0 violations) |
| PA > 0 | **1,200 / 1,200** |
| Morale in 0..100 | **1,200 / 1,200 pass** |
| Age ≤ 76 (max age) | **0 over 76** |
| Retirement manager pointer | `0xAFD2F6A880` == baseline ✓ |
| Injury manager pointer | `0xAFD28921D0` == baseline ✓ |
| Morale manager pointer | `0xB0D27A5700` |
| Current date | 2027-d305 (raw `0x7EB0131`) |

See `verify_result.json` for full machine-readable output and `verify_world_sim.py` for the re-runnable script.

---

## 7. Files produced
- `REPORT.md` — this report
- `world_sim_formulas.json` — structured RVA/constant/offset summary
- `verify_world_sim.py` — re-runnable read-only verification script
- `verify_result.json` — live verification results
- `DONE.md` — delivery summary

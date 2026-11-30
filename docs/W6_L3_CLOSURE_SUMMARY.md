# L3 Closure Summary

Static L3 reverse-engineering summary for FM27 (`editor.exe` SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`, `L4 = 0`).

## 1. Core League Tables Coverage (W5-01B -> L3 Closure)

| Member | Total Cols | W5-01B Named | L3 Named | Delta | Confirmed Internal | Remaining Held |
|---|---:|---:|---:|---:|---:|---:|
| `server/3` (`CLUB`) | 131 | 30 | **36** | +6 | 4 (+4) | 91 (10 w/ slices) |
| `client/3` | 21 | 12 | **12** | +0 | 0 | 9 (4 w/ slices) |
| `server/9` (`NTC`) | 281 | 44 | **62** | +18 | 27 (+6) | 192 |
| `client/9` | 39 | 11 | **31** | +20 | 5 | 3 |
| `server/10` (`NATION`) | 108 | 15 | **52** | +37 | 2 (+2) | 54 |
| `client/10` | 43 | 7 | **31** | +24 | 0 | 12 |
| `server/21` (`STADIUM`) | 78 | 68 | **71** | +3 | 0 | 7 (2 w/ slices) |
| `client/21` | 8 | 5 | **5** | +0 | 0 | 3 (1 w/ slices) |
| `server/24` (`TEAM`) | 91 | 26 | **37** | +11 | 9 | 45 |
| `server/25` (`COMP`) | 188 | 69 | **74** | +5 | 1 (+1) | 113 |
| `client/25` | 63 | 29 | **30** | +1 | 0 | 33 |
| **Total (11 members)** | **1,051** | **316** | **441** | **+125** | **48 (+13)** | **562** |

## 2. Rules & `.fmf` Container L3 Breakthroughs

1. **`comps.dbc` Internal Rule Codes (15.0% -> 98.5%)**:
   - Located global rule identifier registry `0x140795a90 -> 0x140818470` (1,397 FourCC <-> English name registrations).
   - Out of 899 previously unnamed `comps.dbc` internal codes, **883** are now mapped (`registered_name: 869`, `static_use_verified: 10`, `generic_role_verified: 4`), 8 `partial`, and only **8** remain `unknown` (`cann`, `idms`, `16967d20`, `stan`, `CHst`, `YDpH`, `ifmh`, `vrvr`).
   - Combined with the 159 XML-declared codes, **1,042 / 1,058 (98.49%)** of official `comps.dbc` codes now have L3 static evidence.
2. **`details.aom` v4 Tail Block Decoded**:
   - `0x140355db0` confirms tail format: `u16 count + u16 revision(=1) + count * (u8 kind + u64 payload)`.
   - Writer chain `0x140257d10 -> 0x140355db0 -> 0x140229d00` queries `DISTRIBUTION_MANAGER` (`0x1402295e0`): `1=None`, `2=Steamworks` (Steam User ID), `3=Epic` (EOS Product User ID), `11=PlayFab` (Entity.Id).
   - Byte-exact round-trip verified (`diff=0`) across 22 real AFE v8 archives.
3. **25B Fixture Records & Unresolved Rule Enums**:
   - 68 blocks / 16,724 fixture rows decoded and round-tripped (`diff=0`), with 822/822 distinct team IDs matched to `teams.uid`.
   - `fixture_flag_byte` proven to be a priority delta (`0x1410bf45b`), not a bitmask.
   - `EdST` (26 explicit ints + dynamic filenames), `srdl` (89 items, excluding 31/42), and `subs` (91 items) registration points verified (`0x1401c0893` / `0x1401c2756` / `0x1401c2860`).

## 3. Exported Schemas

All sanitized JSON schemas are stored under `schemas/w6_l3_closure/`:
- `club_stadium_l3_delta.json`
- `comp_team_l3_delta.json`
- `ntc_nation_l3_delta.json`
- `comps_dbc_all899_l3.json`
- `details_aom_kinds_l3.json`
- `fixture_record_25b_l3.json`
- `fixture_partial_fields_l3.json`
- `unresolved_enums_l3.json`

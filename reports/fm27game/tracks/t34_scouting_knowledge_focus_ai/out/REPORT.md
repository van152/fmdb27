# FM27 Scouting Knowledge / Recruitment Focus — technical report

**Build:** Steam 26797085, `game_plugin.dll` (SizeOfImage `0x1849A000`, preferred base `0x180000000`).  
**Scope:** static reverse engineering of the specified functions plus a read-only live probe of `fm.exe` PID 29412.  
**Evidence boundary:** this report distinguishes instruction-level facts and observations from business semantics that remain unknown. It does not claim that the complete Recruitment Focus AI or periodic knowledge decay has been recovered.

## Executive summary

The most concrete recoverable layer is the Knowledge record update path:

- `0x3BA1880` (`size=0x347`) searches a sorted pointer list using a key at the referenced source object's `+0x0C`. It inserts a 40-byte record if absent, or refreshes its date and increments its main level by a signed 8-bit delta if present. The main level is clamped to 1..100.
- `0x3BA1BD0` (`size=0x33E`) inserts a record or raises an existing record only when a requested byte level is strictly greater than its current main level. On raise it refreshes date and replaces three auxiliary pointer fields.
- The large `0x2760BC0` maintenance function has a stale-age gate: entries at least 180 days old enter a further decay branch. That branch tests a virtual-getter-derived numerator for zero remainder against a computed integer divisor; the actual getter meaning and full periodic schedule are not proven. Therefore no daily decay rate is stated.
- Live verification found valid 40-byte Knowledge records, a 24-byte Knowledge Array pool, and matching one-chunk pool counts. It confirms structural layout, not the business meaning of every field.
- Recruitment Focus processing event strings are identified, but candidate ranking, budget/willingness constraints, and recommendation generation are not recovered.

## Runtime / global addresses

All addresses below are module-relative RVAs unless explicitly marked live VA.

| Symbol | RVA | Evidence / note |
|---|---:|---|
| `SCOUT_MANAGER` | `0x0586CDD8` | global pointer; vtable RVA `0x04F8A4F8` |
| `SHORTLIST_MANAGER` | `0x0586B6F0` | global pointer; vtable RVA `0x04E1E150` |
| `KNOWLEDGE_ARRAY` | `0x0586C200` | object-pool global, slot size 24 |
| `KNOWLEDGE` | `0x0586C258` | object-pool global, slot size 40 |
| `SCOUTED_PERSON` | `0x05887D58` | object-pool global, slot size 56 |
| `RECRUITMENT_FOCUS` | `0x0586FE88` | object-pool global, slot size 328 |
| current date | `0x058268E0` | FM u32 date; year high 16 bits, day-of-year low 9 bits |

The read-only run observed module base `0x7ff9bede0000`, date raw `0x07EB0138` = `2027-d312`, pool `KNOWLEDGE used=3065/free=43199/slot=40/capacity=46264`, and `KNOWLEDGE_ARRAY used=1590/free=19664/slot=24/capacity=21254`; each pool had one chunk. The 64 inspected first-chunk Knowledge slots had valid year/day fields at `+0x20` and levels 1..100 at `+0x24`. Earlier captures in `work/` were made at other dates and naturally show different values.

## Knowledge record and Knowledge Array

### 40-byte Knowledge record

| Offset | Confirmed description |
|---|---|
| `+0x00` | 8-byte source/container/object pointer, initialized from a caller argument on create. The live samples commonly refer into a related container structure. |
| `+0x08` | 8-byte auxiliary field; specific meaning not established. |
| `+0x10` | 8-byte auxiliary field; specific meaning not established. |
| `+0x18` | 8-byte auxiliary field; specific meaning not established. |
| `+0x20` | u32 FM date. The stale path reads year/day as two u16 halves; update functions write the current date here. |
| `+0x24` | u8 primary knowledge level, clamped to 1..100 by both insert/update functions. |
| `+0x25` | u8 secondary level/accumulator. `0x3BA1880` conditionally sets or increments/clamps it; semantic label is not known. |
| `+0x26..+0x27` | not established. |

The sorted array is a pointer vector, not the Knowledge slot array itself. Its comparison key is loaded from the referenced value/source object at `+0x0C`. The pointer-vector ownership and all tree/node types have not been fully mapped.

### 24-byte Knowledge Array slot

Observed as three pointer-sized fields at `+0x00`, `+0x08`, and `+0x10` in the global pool. A live walk found 1,590 pool slots and 3,337 contained node pointers at that observation. Exact type semantics and full nested layout are not closed. Do not confuse the 24-byte pool slot with the individual 40-byte Knowledge records.

## Function 0x3BA1880 — delta update

Static disassembly: `scripts/t25_re_toolkit.py disasm 0x3BA1880 --max 860`; also `work/f_18599c0.asm` contains multiple call sites in caller `0x18599C0`. Key instruction ranges:

- `0x3BA18D0..0x3BA1967`: binary search in a sorted array. Requested key comes from `[rdx+0x0C]`; comparisons dereference each array entry and compare its source object's dword at `+0x0C`.
- Existing item: `0x3BA196D..0x3BA199D` writes date `[record+0x20] = [0x058268E0]`; sign-extends `r8b`; sets `[record+0x24] = clamp(old_level + signed_delta, 1, 100)`.
- If `r9b != 0`, `0x3BA19A0..0x3BA19BC` adds the newly updated primary level to byte `[record+0x25]`, then clamps to 1..100.
- Missing item: `0x3BA1A2D..0x3BA1A83` allocates `0x28` bytes from `KNOWLEDGE`, zero-initializes pointer fields, writes source pointer at `+0x00`, initial clamped delta at `+0x24`, date at `+0x20`, and initializes `+0x25` to the initial primary level only when the `r9b` flag is true. Insertion into the ordered vector follows.

**Operational pseudocode (confirmed scope):**

```text
find record by source.key(+0x0C)
if absent:
    record.source = source
    record.date = current_date
    record.level = clamp(signed_int8(delta), 1, 100)
    record.secondary = record.level if update_secondary else 0
    insert record
else:
    record.date = current_date
    record.level = clamp(record.level + signed_int8(delta), 1, 100)
    if update_secondary:
        record.secondary = clamp(record.secondary + record.level, 1, 100)
```

Call sites in `0x18599C0` pass several delta constants, including `10` (`0x0A`), `100` (`0x64`), and `80` (`0x50`). The set of constants is not enough to map each call to a user-visible scouting activity; do not interpret them as a universal daily rate.

## Function 0x3BA1BD0 — set/raise path

Static disassembly: `scripts/t25_re_toolkit.py disasm 0x3BA1BD0 --max 830`.

- `0x3BA1C2B..0x3BA1CC8`: same sorted-key search pattern, key loaded from source `+0x0C`.
- Existing record `0x3BA1CCA..0x3BA1D07`: compares requested `r8b` with primary level at `+0x24`. It returns without changes if requested level is not greater. Otherwise it writes current date to `+0x20`, requested level clamped 1..100 to `+0x24`, and incoming values to `+0x08`, `+0x10`, `+0x18` (r9, stack argument, stack argument respectively).
- Missing record `0x3BA1D71..0x3BA1DC0`: allocates 40 bytes, initializes `+0x25=0`, source pointer at `+0x00`, date/primary level, and the same three auxiliary fields; then inserts it.

This function supplies a monotonic “only raise” rule for the main byte field, not a decay model.

## Function 0x2760BC0 — stale Knowledge processing

Full static dump: `work/f_2760bc0.asm` (5,544 lines; function size `0x5EAF`). Relevant instructions:

- `0x2764D93..0x2764DFF`: reads current year/day from `0x058268E0` and record year/day from `[record+0x20]`/`[record+0x22]`. It chooses the chronological ordering, multiplies the year difference by `0x16D` (365), combines the day-of-year difference, and compares resulting age against `0xB4` (180). Ages below 180 days skip this decay block.
- For stale records, `0x2764E05..0x2764ED9` computes date/year dependent integer terms using constants `0x640` (1600), `0x63D` (1597), `0x51EB851F`, `0x5C29` (23593), `0xA3E` (2622), `0xF` (15), `0x8E941`, and `0x6DB6DB6D`; it forms a positive divisor (`remainder modulo 7 plus one` according to the signed integer sequence), then executes signed `idiv` with a numerator previously returned through a virtual-call-dependent value. Only when the division remainder (`edx`) is zero does the routine continue into the record adjustment path.
- `0x2764FFD..0x2765004` obtains the matching Knowledge value (or zero if no match), computes `candidate = max(existing_value, current_record_level - 1)` (`0x2765004..0x2765012`), and writes a positive result to `[record+0x24]` after an upper clamp to 100. Thus a decrement by one is possible when the matched value does not hold the level up; a decrement is not guaranteed on every periodic pass. The route is conditional on the preceding search/periodic gate and array membership.
- `0x2764F18..0x2764FA4` binary-searches the per-entity sorted record list using the source key at `+0x0C`; the resulting comparison determines the decrement candidate.
- Multiple unrelated GC paths also occur in this very large function; the function is not purely a “knowledge decay” routine.

**What is established:** no entry reaches this adjustment from this branch before passing the 180-day gate; the adjustment takes the greater of the matched value and current level minus one, so it can decrease by at most one per qualifying processing visit, and can also remain unchanged.  
**What is not established:** the virtual getter's exact identity/meaning, the exact business calendar schedule, whether a UI notion of a “day” or another state selects numerator, and a generalized closed-form daily decay frequency. The divisor-looking constants alone do not prove a public-facing rate. The reimplementation explicitly refuses to invent one.

## Caller/event/string evidence

Event command strings in the `0x4F8Axxx` region:

| Command | String RVA |
|---|---:|
| `/GAME/SCOUTING/PROCESS_RECRUITMENT_FOCUSES` | `0x4F8A6E0` |
| `/GAME/SCOUTING/ASSIGN_MATCHES_TO_SCOUT_ASSIGNMENTS` | `0x4F8A70B` |
| `/GAME/SCOUTING/DEDUCT_SCOUTING_RANGE_COSTS` | `0x4F8A73E` |
| `/GAME/SCOUTING/PROCESS_SCOUT_UPDATES` | `0x4F8A769` |
| `/GAME/SCOUTING/PROCESS_SPECIFICALLY_SCOUTED_PEOPLE` | `0x4F8A78E` |
| `/GAME/SCOUTING/PROCESS_SPECIFICALLY_SCOUTED_CLUB_TEAMS` | `0x4F8A7C1` |
| `/GAME/SCOUTING/PROCESS_SPECIFICALLY_SCOUTED_INTERNATIONAL_TEAMS` | `0x4F8A7F8` |
| `/GAME/SCOUTING/REMOVE_OLD_MATCHES_WATCHED` | `0x4F8A838` |
| `/GAME/SCOUTING/PROCESS_ANALYST_SUGGESTIONS` | `0x4F8A862` |
| `/GAME/SCOUTING/PROCESS_MATCH` | `0x4F8A88D` |

Other static string clusters: Scout Manager patch strings `0x4F8A2D7..0x4F8A4A8` (including checks/fixes for human searches and retirement cleanup); attribute names `0x504CA40..0x504CAB4` (including adaptability at `0x504CA63`, ambition, loyalty, pressure, professionalism, sportsmanship, temperament and controversy). Their proximity to code is useful for future tracing, but does not independently prove per-attribute reveal thresholds.

## Verification and artifacts

- `verify_scouting_focus_live.py` uses `scripts/t25_live_broker.py` read-only access for PID 29412. It checked module identity, current date, pool headers, slot sizes/capacity arithmetic, chunk count, and Knowledge record date/level shape. `verify_result.json` is the generated machine-readable result; all 10 checks passed.
- `reimpl_scouting_knowledge_focus.py` implements only confirmed clamp, signed-delta update, raise-only update, date-age gate and a deliberately incomplete decay-gate interface. Its self-test passes.
- `scouting_knowledge_focus_catalog.json` records addresses, layout, evidence limits and unresolved items.
- `work/` retains the two disassemblies and prior live slot scans (`knowledge_slots_live.json`, `knowledge_used_live.json`) for further exploration.

## Explicitly unresolved / next reverse-engineering targets

1. Resolve the virtual getter preceding the `idiv` in the stale branch and prove the periodic predicate against controlled, read-only multi-date observations before publishing a decay schedule.
2. Trace individual `0x3BA1880` caller sites in `0x18599C0` back to business actions to explain delta constants and `r9b` secondary update behavior.
3. Decode the 24-byte Knowledge Array slot and all auxiliary Knowledge fields.
4. Follow `/GAME/SCOUTING/PROCESS_RECRUITMENT_FOCUSES` to its event handler and candidate rank/filter pipeline (including budget, willingness, packages/CScP, and UI list generation).
5. Locate attribute masking per-attribute decisions, report progress/reveal thresholds, and CA/PA star conversion.

No game state was changed during this work. The source game binaries / metadata remain read-only.

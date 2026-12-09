# T32-03 — Goalkeeper AI / match action analysis

## Executive summary and confidence boundary

This report records what the available `game_plugin.dll` disassembly and the earlier read-only live probe establish. It does **not** claim a complete or 1:1 goalkeeper simulator. In particular, the analyzed evidence does not establish save reaction delay, save coverage/radius, shot-angle weighting, catch/parry probability, rebound physics, or goalkeeper distribution target selection. Those topics remain explicitly unresolved rather than filled with invented constants or formulas. `reimpl_goalkeeper_ai.py` therefore reproduces only a few observed predicates and returns `None` for unknown physics/distribution behavior.

Target binary: Steam build 26797085; file size 406,938,072 bytes; PE `SizeOfImage=0x1849A000`. The previously observed live `fm.exe` PID was 29412 and module base `0x7ff9bede0000`. RVAs below are image-relative. Work files and source disassemblies are in `../work/`.

## Player layout and live evidence

The position-rating vector begins at `player+0x150` and has 15 bytes; goalkeeper is slot 0. The attribute block begins directly at `player+0x15f` (54 bytes, observed values 1..100). There is no established intermediate `person69` layer; interpretations that insert one are incorrect for this layout.

| Attribute | Player offset | GK mean | Field mean | Delta |
|---|---:|---:|---:|---:|
| Reflexes | `+0x174` | 60.79 | 10.50 | 50.29 |
| Aerial Reach | `+0x16b` | 59.05 | 10.55 | 48.50 |
| Handling | `+0x16a` | 58.03 | 10.45 | 47.58 |
| Kicking | `+0x16e` | 51.15 | 10.45 | 40.70 |
| One on Ones | `+0x172` | 50.93 | 10.52 | 40.41 |
| Command of Area | `+0x16c` | 50.47 | 10.53 | 39.94 |
| Rushing Out | `+0x17f` | 50.08 | 10.48 | 39.60 |
| Punching | `+0x180` | 48.93 | 10.62 | 38.31 |
| Communication | `+0x16d` | 47.98 | 10.69 | 37.29 |
| Throwing | `+0x16f` | 47.20 | 10.61 | 36.59 |
| Eccentricity | `+0x17e` | 34.00 | 10.62 | 23.38 |

Source: prior probe `work/gk_attr_validate.json`; 6,000 sampled players, 656 GK-rated and 5,344 outfield. It is distributional evidence that supports the offset interpretation; it is not a memory-layout proof for every player object. `verify_goalkeeper_ai_live.py` repeats this test using the read-only broker.

## Function findings

### `0x02858270` — GK/match action decision entry (candidate; size `0x9b1a`)

The disassembly begins with checks on match state and player-like data: `+0x175 == 1`; a value at `+0x12e` compared with signed byte `+0x14d`; and `(+0x145 - 1)` checked against 2. These are state bytes, not identified as player attributes. The routine then contains extensive match-state branching and calls `0x0287d990`, `0x02871f60`, and `0x02867960`.

Observed later branch predicates include:

* Kicking (`+0x16e`) == 1, anticipation (`+0x170`) == 1, a compared state-field difference at `+0x80` and `+0x78` >= 8, `(strength +0x183 & 5) != 0`, and rushing out (`+0x17f`) == 3. This branch passes action/event id `0x4c9d5` to helper `0x00135ba0` and continues at `0x0285e774`.
* Throwing (`+0x16f`) == 1, decisions (`+0x171`) == 1, state-field difference `(+0x68 - +0x60) >= 8`, `(punching +0x180 & 5) != 0`, and rushing out == 3. This branch passes id `0x4c9df`.
* The tail calls `0x02867960`; when its return value is <=3 and state `+0x146 >= 3`, it checks anticipation, decisions, strength and a state discriminator before passing id `0x5f71a`.

These branches are real conditions visible in disassembly, but their physical/action semantics are not fully established. In particular, ids passed to `0x00135ba0` cannot be equated with animation IDs without proving the helper's argument contract.

### `0x0287d990` — one-on-one/action subdecision (size `0x1be0`)

Reads punching (`+0x180`), penalty taking (`+0x167`), technique (`+0x176`), flair (`+0x179`), one-on-ones (`+0x172`), and several state fields. It contains branches on technique/flair thresholds (including 5), discrete one-on-one values, and pace (`+0x185`); calls `0x00135ba0` with internal IDs including `0x4bd0b`, `0x4bd0d`, `0x4c4c2`, `0x4bd1a`, and `0x4bd0c`. The action semantics of those IDs are not established here.

### `0x02867960` — GK action/subdecision (size `0x2415`)

Checks flags at `[state+0xc8]`, bytes `+0x15d..+0x160`, and state `+0x146`; reads handling, punching, eccentricity, aerial reach, command of area, and one-on-ones. The disassembly also allocates/constructs state-dependent strings and branches on these values. These offsets are not automatically player fields: the register/object being dereferenced must be tracked at each call site. Its precise return-code contract remains unresolved.

### Other routines and negative findings

* `0x04160c50` (size `0x4ef`) constructs a match-state snapshot and calls `0x01daa810`; this is not itself established as an in-match shot resolver.
* `0x01daa810` reads eight GK-related attributes and contains a multiply/add/shift/clamp conversion described in earlier notes as scaling to 1..20, an aggregate threshold `0x76` (118), and a separate state check `+0x262 <= 0x1c51` (7249). The routine's ultimate role is not conclusively established. Do not treat this as the save formula.
* `0x0288ba40` (size `0x908`) reads eccentricity, punching, rushing out and other fields while iterating a player container and calling target lookup routines; its relation to lineup selection versus match actions is unresolved.
* `0x0230d320` accumulates goalkeeper-match statistics; it is not identified as the save decision routine.
* A broad code-window scan (`work/match_region_attrs.json`) identifies `0x02858270`, `0x02867960`, and `0x0287d990` as attribute-consuming candidates, but also reports copy/serialization and snapshot functions. Attribute references alone do not prove simulation semantics.

## Action / animation map

`0x007da0a0` maps action IDs to descriptor/animation data. The primary relative-jump table is at `0x4ca5c7c`; a secondary table is at `0x4ca5d30`. Known GK animation entries are `0x13 GK_SAVE_CATCH`, `0x14 GK_SAVE_CATCH_DIVE`, `0x15 GK_SAVE_PARRY`, `0x16 GK_SAVE_PARRY_DIVE`, `0x19 GK_SAVE_BEATEN`, and `0x07 KICK_KEEPER_FROM_HANDS`. These describe action/animation mapping, not how a save succeeds. The decoder output is preserved at `work/action_enum_full.json`; individual cells with unresolved names/descriptors are not promoted to certain semantics.

## Unresolved tasks (material)

1. Locate and prove the actual shot-result calculation and its calling context.
2. Recover and validate reaction timing, save reach/coverage, catch/parry handling, near/far-corner terms, and rebound direction/speed.
3. Identify keeper restart decision and destination scoring for rollout/throw/short pass/long kick, including attribute weights.
4. Verify relevant code bytes and any constants by read-only live `read-rva`; the previous session verified live player structure and attributes, not every code RVA or float constant.
5. Determine whether `0x0288ba40` is lineup/keeper selection or another comparison path.

## Reproducibility and safety

`work/` contains prior disassemblies, decoding scripts, live sample output and candidate scans. `verify_goalkeeper_ai_live.py` performs read-only process access through the existing broker; it does not write process memory. The final `verify_result.json` reports the executed checks and does not claim unresolved formulas passed. The Python reimplementation is an evidence-limited predicate model, not a complete simulation implementation.

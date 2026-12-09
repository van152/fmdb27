# FM27 TI/PI exact multipliers — evidence report (build 26797085)

## Executive conclusion

**The requested exact match-engine TI/PI multiplier table is not recovered.** This report does not claim a complete simulation modifier reimplementation, and no per-instruction float multiplier or offset is guessed. `reimpl_ti_pi_modifiers.py` deliberately raises `NotImplementedError` for a full modifier-vector request. What was recovered in this pass is narrower: the configuration option inventory and a tactical-complexity constants table, a byte-for-byte tactic-block layout from adjacent build research, and a well-tested decoder of six tactical-familiarity option coordinates. These are not equivalent to match simulation effects.

## Build and live-process evidence

- Target: Steam `26797085`, `game_plugin.dll`, file size 406,938,072 B, `SizeOfImage=0x1849A000`, preferred image base `0x180000000`.
- Read-only live session: PID `29412`, module base `0x7FF9BEDE0000`, save raw date `0x07EB0131` (`2027-d305`).
- `TACTICS_MANAGER`: RTTI `.?AVTACTICS_MANAGER@@`, global RVA `0x586F940`, vtable RVA `0x50369F8`, live object `0x8248A29540`.
- `PLAYER_INSTRUCTIONS_MANAGER`: RTTI `.?AVPLAYER_INSTRUCTIONS_MANAGER@simatchshared@@`, global RVA `0x587C560`, vtable RVA `0x5095750`, secondary vtable `0x5095768`, live object `0x824B6DC480`.
- Reads used the established broker only. No debugger, breakpoint, process suspension, memory write, or full-process dump was used.

The machine-level anchors are in `ti_pi_multipliers_catalog.json` and `verify_result.json`. `verify_result.json: all_pass=true` remains an anchor/implementation-check result; it is not a statement that the requested multiplier reverse engineering is complete.

## Instruction inventory and data sources

The runtime tactical configuration strings were extracted from `shared/data/simatch.fmf`; the equivalent `simatchshared.fmf` contained no matching instruction labels in the checked strings scan. The config data supplies names and available choices, but does not by itself establish enum IDs or gameplay weights.

The neighboring decoded file `simatch/constants/generated_tactical_complexity_constants.jsb.json` has SHA-256 prefix `b9c9c961…`, 211 records overall. The catalog now preserves **198 scalar instruction-option leaves with fully-qualified paths**. Their values are integer tactical-complexity costs (e.g. MOVE_INTO_CHANNELS=2, SPECIFIC_PLAYER marking=3, PLAY_THROUGH_THE_PRESS=3, COUNTER_PRESS=3), not float match-engine modifiers. The separate tactical-effectiveness constants file contains context such as suitability/understanding/buy-in reference values and effectiveness weights; those are not proof of an instruction's direct match-event effect.

The available instruction family/choice strings include:

- PI: Attacking Width, Creative Freedom, Cross Frequency/From/To, Dribble/Dribbling, Marking, Pass, Positioning, Pressing Intensity, Risks, Shoot, Tackling.
- TI: Build up Play, Creative Freedom, Crossing, Defence Transition, Defending Crosses, Defensive Line, Dribbling, Focus Play, GK Distribution (goal kick/method/pace/target/line), Line of Engagement, Look For, Passing Strategy/Style, Pressing Intensity/Trap, Shooting, Tackling, Tempo, Transition, Waste Time, Width.

This list is a config-string inventory, not proof that all enum values or branches of the native consumer have been recovered. In particular, mentality and other plausible TI families have no recovered multiplier consumer here.

## Tactic data layout versus match-engine effects

Adjacent FM27 research in `<work-root>/fmrte/fmrte2.0/profiles/fm27/layout.toml` and `<work-root>/fmrte/community_refs/FMLibreEditor/docs/recon/fm27-tactics-and-value.md` documents, for Windows Steam build 26797085:

- tactic records: IP at `+0x118`, OOP at `+0x438`, 11 slots each, `0x48` bytes per slot; role mask at slot `+0x40`;
- team instruction masks at tactic `+0xE0`, two `u64` words;
- selected tactic list/current index in the manager's tactics structure (build-specific profile overrides `tactics=0x1018`, `current=0x1030`).

This is useful for locating configuration values but **not yet decoded from the present live PID**. PI manager `0x3793740` and tactics event candidate `0x2F5BBA0` remain unclosed as numerical scoring consumers. The latter's observed switch-like/string-label behavior and object accesses do not establish a per-option multiplier table.

## Recovered limited algorithm: familiarity-area option coordinates

`reimpl_ti_pi_modifiers.py:decode_training_area_options(first, second)` reproduces the six option-ID coordinates from the two team-instruction `u64` masks, as documented in FMLibreEditor's `crates/fmlibre-core/src/tactical_areas.rs`. The output order is line of engagement, pressing intensity, then four additional familiarity areas. It uses the observed priority rules and clamps five coordinates to at least one; the third coordinate chooses among 1/10/20. Source witnesses include:

- zero masks → `(10,10,10,10,10,10)`;
- saved tactic masks `0x8261100A108A1088`, `0x8064` → `(5,17,10,4,20,10)`;
- raising the line bits → `(19,17,10,4,20,10)`.

The source attributes the native implementation location `game_plugin+0x4845F0C` to a Mac 26340721 build. This workspace's Steam DLL independently disassembles containing function `0x4845E70..0x4846308`, but the observed routine is a generic map/hash operation and does **not independently prove** that the familiarity formula is the match simulation's TI/PI modifier path. Accordingly the decoder is labeled as familiarity-coordinate logic only.

Validation executed:

- 8 published-witness/edge-case checks;
- 5,000 deterministic synthetic masks compared with a separately structured transcription of the same rule set;
- 198 JSB scalar leaf availability/path checks;
- fail-closed check for the unavailable full engine vector.

These are implementation regression checks, **not** 5,000 live/native output backtests. No native expected output corpus was available; no 2–3 rounds of match-engine fit/feedback correction are claimed.

## Native reverse-engineering status and missing evidence

1. `0x3793740` is a `PLAYER_INSTRUCTIONS_MANAGER` object-processing function (size `0x1974`). Existing observations: global enable byte at `0x587BEC8`, context pointer `0x587C470`, comparison against `0x42` at `0x37938BA`, and object lookups. The enum identity/consumer semantics of these checks remain unknown.
2. `0x2F5BBA0` (size `0x1B9F`) accesses associated objects and has several switch-like fourcc/string labels, but no evidence yet connects it to TI/PI float modifiers.
3. The currently inspected `.jsb` constants are tactical complexity/effectiveness references. They are not a recovered per-instruction float32 table.
4. The current PID's selected tactic block and its instruction flags have not been read and decoded. Even doing so would validate configuration state, not match-event effect multipliers.
5. No per-case native scoring consumer, full callee chain at depth 3–5, exhaustive multiplier branch inventory, float table, or outcome calibration corpus is available in this deliverable.

## Reproduction

```bash
python tracks/t32_ti_pi_exact_multipliers/out/reimpl_ti_pi_modifiers.py
python -m py_compile tracks/t32_ti_pi_exact_multipliers/out/reimpl_ti_pi_modifiers.py
python tracks/t32_ti_pi_exact_multipliers/out/verify_ti_pi_live.py
```

The live verifier checks identity/anchors only. `compute_ti_pi_modifiers()` intentionally fails closed until the engine consumers and values are actually recovered.

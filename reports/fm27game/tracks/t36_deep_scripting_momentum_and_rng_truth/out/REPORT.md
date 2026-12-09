# T36 — Momentum / RNG / hidden adjustment audit

## Result and scope

**Status: partial, not a conclusive engine audit.** I performed the requested targeted static examination against build 26797085 using the existing mmap-backed `PluginToolkit` and disassembled selected RVAs. The existing T27/T28 artifacts contain useful prior analysis. This run does not claim a 1:1 match-engine reconstruction, a complete xref graph, or proof that comeback/clutch/derby/player-vs-AI adjustments do or do not exist.

Target: `<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll` (PE image base `0x180000000`, image size `0x1849A000`). No debugger or process-memory writes were used.

## Evidence examined

### Momentum

- Prior T27 report gives `?momentum_weightings_data` at RVA `0x4F81C9F`, and the shared simatch root at `0x586B5B8`. The string is a data/RTTI-style key; toolkit `xref-data` returned no direct code reference for that name, which is compatible with indirect table/key use but is **not** a complete xref proof.
- The same report locates a momentum processing region `0x34B0E0–0x34D3F8` and manager vtable `0x4F81D88`, vfunc `0x4C25FC0`. Targeted disassembly of the vfunc shows a small constructor wrapper: it calls `0x4C13990`, installs vtable `0x4E18C38`, and conditionally releases 0x20 bytes. It is not the event scoring implementation.
- Targeted disassembly at `0x34B0E0` begins with event/key dispatch and indirect container/data operations and references the shared root. This identifies a processing path, but does not by itself disclose the underlying momentum value's layout or downstream consumers.
- Prior T28 JSB catalog reports 48 event weightings and a peak weighting of 50. Native decay, clamp, feedback multiplier, and complete write/read sites remain unresolved here. No assertion that momentum is “display-only” is justified.

### PRNG

- A read-only `bytes.find` scan for exact bytes `2d 7f 95 4c 2d f4 51 58` (the little-endian representation of `0x5851F42D4C957F2D`) was attempted on the target DLL. There was no raw exact-byte hit in this binary image in the scan. That does not rule out an equivalent synthesized constant, another encoding, or instances in GameAssembly/other modules.
- Prior T28 artifacts attribute use of this multiplier to newgen generation core `0x3156E40`; its caller chain includes `0x31546D0` at callsite `0x3154986`. The present scan does not establish the full generator state transition, seed source, stream separation, or match reproducibility.
- `reimpl_momentum_rng_audit.py` includes a PCG-XSH-RR/64-bit-LCG *candidate helper* and event-weight addition only. Those are explicitly labeled candidate/scoped helpers, not a native exact replica.

### Score/time/competition asymmetries

No complete control-flow audit was performed for score differential, match minute/added time, derby, cup upset, or human-vs-AI branches. Therefore all remain **unresolved**. A scan for English strings or one multiplier cannot provide negative proof.

## Deliverables

- `momentum_rng_catalog.json`: structured findings, RVAs, provenance, and explicit unresolved states.
- `reimpl_momentum_rng_audit.py`: evidence-scoped helper functions; not a full engine clone.
- `verify_momentum_rng.py` and `verify_result.json`: deterministic local tests of helper behavior and evidence consistency. These are not live-engine/backtest validation.

## What is needed for a conclusive next pass

1. Trace the JSB data loader and runtime object field through the relevant manager, identify each field read/write, and walk callers/callees into decision/shot/error/morale/fitness functions.
2. Inspect binary sections/modules beyond the plugin for RNG constants; enumerate seed initialization and state storage, then validate output/state against read-only runtime samples.
3. Identify match simulation's decision entrypoints and dataflow sources for score, clock, competition type and control/player ownership; inspect full function chains and compare mirrored branches.
4. Only then write a native-equivalent model and large-scale verification suite. Until this work is done, no universal negative claims are warranted.

# Future interoperability work

These areas are intentionally on-demand. Do not expand scope until a concrete league-editing workflow needs the missing data.

## B1 — Competition and club detail

- `COMP (25)`: complete remaining competition format, history, and prize-list fields. Current coverage is 69/188 named fields, with 119 held for targeted analysis.
- `CLUB (3)`: complete finance and facility details. Current coverage is 30/131 named fields, with 101 held.
- `CLUB_FINANCE_BASE` entry point `0x14115fe40` is known.
- Trigger: bulk reads of exact transfer budgets, wage budgets, academy facility levels, or historical championship lists.

## B2 — Future regeneration and team routing

- `NTC (9)`: investigate `FUTURE_REGEN`; constructor `0x140f30640` and reader `0x140f31610` are known.
- `TEAM (24)`: complete tactical and pointer routing; 26/91 fields are currently named.
- Trigger: analysis or editing of national youth regeneration distributions, formations, or tactical presets.

## B3 — League XML builder warehouse integration

- Let generic league-building tools query a user-supplied `fm27_league_warehouse.sqlite`.
- Infer initial `odvl` values and validate `nation` to `NTC` migration fields and men's/women's UID conflicts.
- Trigger: recurring league XML validation errors that can be eliminated by database-driven defaults and checks.

## Current L4 boundary

The latest acceptance attempt launched a hash-verified editor copy in a one-time low-integrity sandbox with a kill-on-close job. Frida hooks became ready, but the editor exited with code `0x00000001` before database load or rule testing. All 28 protected file hashes remained unchanged, no editor process remains, and the sandbox was removed.

The four league fields (`Cyfn`, `Csnm`, `cnam`, `kickoff`) remain unverified; no runtime enum results were captured. Earlier attempts also exposed a restricted-token deletion-rights gap, which is why the launch was moved to a sandbox rather than weakening the probe. Do not report L4 acceptance until the early editor exit is diagnosed and the full native verification completes.

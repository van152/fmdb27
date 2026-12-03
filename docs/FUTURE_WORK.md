# Future interoperability work

These areas are intentionally on-demand. Do not expand scope until a concrete FMF league-authoring workflow needs the missing data.

## Priority and acceptance criterion

Prioritize semantic coverage of fields actually required to create, validate, import, and test FMF leagues. Full-database field coverage is not a goal: a field does not need to be reverse-engineered unless an FMF workflow depends on its meaning, type, valid values, or write behavior.

For each FMF milestone, track:

1. The concrete authoring workflow and required field set.
2. Semantic coverage: understood and documented fields divided by required fields.
3. Native validation evidence for fields used by that workflow.
4. Remaining blockers that prevent a league from being built or tested.

Do not use total database field counts or a 100% decoding target as the acceptance metric.

## XML-first tooling

- Official editor XML is the primary authoring format; JSON is an optional preset compiler only.
- `scripts/w4_06_xml_validator.py` validates rule-group instance paths and scalar types against `schemas/fmf_basic_instance_schema.json`.
- `docs/examples/fmf_required_fields.json` defines the initial basic-nation-rules workflow. Add new workflow manifests only when a concrete FMF scenario needs them.
- Structural validation and dictionary semantic candidates do not replace native editor evidence. The L4 boundary below still applies.

## B1 — Competition and club detail

- `COMP (25)`: investigate only competition format, history, or prize fields required by the active FMF workflow. Current named coverage is 69/188, with 119 fields intentionally left unanalyzed.
- `CLUB (3)`: investigate only finance and facility fields required by the active FMF workflow. Current named coverage is 30/131, with 101 fields intentionally left unanalyzed.
- `CLUB_FINANCE_BASE` entry point `0x14115fe40` is known.
- Trigger: bulk reads of exact transfer budgets, wage budgets, academy facility levels, or historical championship lists.

## B2 — Future regeneration and team routing

- `NTC (9)`: investigate `FUTURE_REGEN`; constructor `0x140f30640` and reader `0x140f31610` are known.
- `TEAM (24)`: investigate tactical and pointer routing only when an FMF workflow requires it; 26/91 fields are currently named.
- Trigger: analysis or editing of national youth regeneration distributions, formations, or tactical presets.

## B3 — League XML builder warehouse integration

- Let generic league-building tools query a user-supplied `fm27_league_warehouse.sqlite`.
- Infer initial `odvl` values and validate `nation` to `NTC` migration fields and men's/women's UID conflicts.
- Trigger: recurring league XML validation errors that can be eliminated by database-driven defaults and checks.

## Current L4 boundary

The latest acceptance attempt launched a hash-verified editor copy in a one-time low-integrity sandbox with a kill-on-close job. Frida hooks became ready, but the editor exited with code `0x00000001` before database load or rule testing. All 28 protected file hashes remained unchanged, no editor process remains, and the sandbox was removed.

The four league fields (`Cyfn`, `Csnm`, `cnam`, `kickoff`) remain unverified; no runtime enum results were captured. Earlier attempts also exposed a restricted-token deletion-rights gap, which is why the launch was moved to a sandbox rather than weakening the probe. Do not report L4 acceptance until the early editor exit is diagnosed and the full native verification completes.

## Backlog carried over from the imported W7–W11 research

These are evidence gaps recorded in the source reports, not tasks to start by default:

- Full name-pool join and flattened per-person field export remain partial (W7-01).
- `pack.cat` exact index format, JSB token 227/228, and TAC tail segment semantics remain held (W8-03).
- Training growth core and CA/PA native formulas were not established; empirical regression coefficients are not native evidence (W8-05/06, W10-03).
- Complete xG/runtime dataflow, feature construction, rating updates, and fatigue/injury formulas remain held (W8-07, W9-03).
- RTTI/vtable atlases are structural indices only; virtual call chains and algorithm semantics need stronger evidence (W9-04/05, W10-02).
- The experiment solver is verified on synthetic ground truth only; real tagged `multi-diff` samples are required before native claims (W11-02).

See `W7_W11_PROGRESS.md` for the full wave summary and `../reports/research/` for the original completion records.

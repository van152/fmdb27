# Deep investigation status

**Status: partial research delivery; the requested TI/PI match-engine multiplier reversal is not complete.** This file records the scope honestly rather than treating static anchors as completion.

Delivered/updated in this pass:
- `reimpl_ti_pi_modifiers.py`: fail-closed API for full modifier vectors; exact limited decoder for six familiarity-area coordinates, plus JSB complexity leaf lookup.
- `ti_pi_multipliers_catalog.json`: 198 fully qualified tactical-complexity option leaves and existing verified anchors.
- `REPORT.md`: scope, evidence, implemented subproblem, test coverage, and unresolved native chain.
- `verify_result.json`: original live/static anchor checks plus added implementation regression checks and explicit incomplete status.

Verified: 8 documented decoder examples/edge cases, 5,000 deterministic synthetic differential cases, JSB leaves present, Python compilation, and fail-closed behavior for unavailable engine modifiers.

Not delivered (still required for full task completion):
- The per-case native TI/PI consumer call chains at callee depth 3–5.
- The complete enum-to-branch mapping for scoring consumers and exact float32 multipliers/offsets/thresholds.
- A verified full engine-parameter vector reimplementation.
- At least 5,000 native/game-output calibration samples over 2–3 correction rounds. The 5,000 implemented tests are synthetic decoder tests, not native match backtests.
- Live decoding/validation of the active tactic's TI/PI flags and their simulation effect.

No unsupported multiplier values or full-completion claim have been added.

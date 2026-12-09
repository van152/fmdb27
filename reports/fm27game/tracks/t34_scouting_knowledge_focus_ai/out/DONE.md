# T34 Scouting Knowledge / Recruitment Focus — delivery status

Completed the requested five deliverables in this directory:

1. `REPORT.md` — technical report with build/RVAs, disassembly evidence, confirmed update behavior, stale-age constants, live pool observations, and explicit unresolved semantics.
2. `scouting_knowledge_focus_catalog.json` — machine-readable address/layout/evidence catalog.
3. `reimpl_scouting_knowledge_focus.py` — executable pure-Python model and self-test for confirmed Knowledge update paths; unresolved periodic decay is intentionally not guessed.
4. `verify_scouting_focus_live.py` and generated `verify_result.json` — read-only verification against `fm.exe` PID 29412 via the T25 broker; `all_pass: true` (10 checks).
5. This `DONE.md`.

**Important limitation:** exact periodic decay frequency, secondary-field business meaning, per-attribute reveal thresholds, and Recruitment Focus AI candidate ranking/filter logic remain unresolved and are identified as such in the report/catalog. Static event-string discovery is not presented as proof of those algorithms.

Validation run: reimplementation self-test passed; live read-only verifier passed. No game memory was written or modified.

# T32-03 handoff

All five requested output files are present in this directory. `verify_goalkeeper_ai_live.py` was executed against live PID 29412 through the read-only broker; `verify_result.json` reports 5/5 checks passing (DLL identity by size and 6,000-player live attribute-distribution checks).

**Scope caveat:** this is an evidence-bounded delivery, not a completed 1:1 reconstruction of goalkeeper AI. The discovered entry gates, candidate functions, attribute offsets and action-animation IDs are documented. Save physics and restart/distribution target selection were not proven and are explicitly marked unresolved in `REPORT.md` and the catalog. `reimpl_goalkeeper_ai.py` deliberately returns `None` for those unknowns instead of fabricating behavior. Verification passing confirms the stated checks only; it does not validate unresolved formulas or code RVAs against live memory.

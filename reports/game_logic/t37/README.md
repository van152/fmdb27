# T37 native-logic research reports (sanitized snapshot)

Fourteen text reports were prepared from the source workspace's T37 track reports and placed here to preserve the latest useful static findings and their explicit unknowns. Local absolute paths and process identifiers were removed; no verify JSON, memory snapshot, binary, IDA database, listing dump, or game asset is included.

This is a report snapshot, not an independent audit. The source workspace's file-presence checks and per-track outcomes were not rerun for this repository. `all_pass=false`, blocked sampling, and `unknown` findings are intentionally preserved; none of the reports should be read as a claim that all game logic has been recovered.

## Reports

- [Consistency and important-match pressure](t37_consistency_important_matches.md)
- [Contract negotiation follow-up](t37_contract_negotiation_fix.md)
- [Cross-day dynamics](t37_cross_day_diff_dynamics.md)
- [Reference implementation backtest status](t37_large_sample_backtest_all_reimpl.md)
- [Match duels and spatial math](t37_match_duels_math.md)
- [Medical and recovery analysis](t37_medical_roi_closure.md)
- [Opposition instructions and AI counters](t37_oi_ai_counter.md)
- [PPM co-occurrence and consumers](t37_ppm_mutex_consumers.md)
- [Role registry correction](t37_role_registry_fix.md)
- [Star rating and scouting error](t37_star_rating_formula.md)
- [Team-talk coefficients](t37_teamtalk_coefficients.md)
- [Transfer valuation closure](t37_valuation_closure.md)
- [VAR, offside, and stoppage time](t37_var_offside_closure.md)
- [Weak foot, position retraining, and growth](t37_weakfoot_retraining_growth.md)

See [the combined status report](../../../docs/FM27_RESEARCH_STATUS_2026-12-05.md) for context across the data, file-format, and native-logic research.

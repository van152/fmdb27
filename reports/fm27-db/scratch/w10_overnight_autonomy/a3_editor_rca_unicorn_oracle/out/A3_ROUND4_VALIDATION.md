# A3 Round 4 — O1 cross-validation status

## Result

**HELD: no official RCA formula or validated coefficient set is available.** Therefore no official predictions or residual distribution were computed, and no `official_rca_oracle.py` was fabricated. Empirical regression coefficients would not satisfy the requested official comparison.

## O1 coverage (read-only)
- Warehouse: `<fm27-db>\scratch\w8_deep_overnight\o1_full_sqlite_warehouse\out\fm27_warehouse.sqlite`
- `player_attributes`: 521,500 rows; `basic_people`: 701,095 rows.
- UID join rows: 521,500; joined CA non-NULL: 521,500; CA > 0: 501,779.
- CA range in joined data: 0–192; duplicate UIDs in `player_attributes`: 0.

The database supports the requested population-scale validation once an official executable formula exists. Coverage does not provide the missing predictor.

## Excluded candidates and held boundaries

- **confirmed** — editor.exe attribute getter/setter dispatchers at VA 0x140FD9B90 and 0x140FD78E0; their direct callers are serialization/persistence paths, not a proven RCA consumer.
- **confirmed_serialized_only** — O1/M7 69-byte block: 15 positions + 54 PD attributes. PDlf and PDri are block offsets 39 and 40, corresponding to record body offsets 69 and 70; native object offsets and foot-weight semantics remain unknown.
- **candidate_excluded** — editor.exe VA 0x1404CB280 references left_hand/right_hand/left_foot/right_foot/hips strings in a serialized/config-name context; no evidence of player object reads or arithmetic weights.
- **candidate_excluded** — editor.exe VA 0x1409612E0 references use_current_ability/use_potential/domestic_average_rating configuration names; its direct call graph and string references do not establish a CA/RCA predictor.
- **position_handlers_not_scoring** — editor.exe VAs 0x1415CEEF0, 0x1415D0290, 0x1415D2820 contain WeGK..WeST FourCC comparisons/constants; no proven numeric position-weight calculation or complete consumer dataflow.
- **held** — Indirect/vtable call edges, data-driven tables/initialization, native ACTUAL_PLAYER field offsets, separate left/right-foot coefficient behavior, and the final RCA-to-CA transform remain unclosed.
- **not_official** — O1 empirical regressions in scripts/w9_m1_ca_rca_exact_solver.py are observational proxies; PA is not RCA and those coefficients must not be treated as official weights.

## Validation disposition

- Official formula available: **No**.
- Predicted CA and residuals: **not computed** (there is no official predictor to apply).
- `official_rca_oracle.py`: **not created**.
- Required next closure: identify the native scoring consumer, prove its inputs/field offsets and weight-table provenance, reproduce its complete call contract in Unicorn, then compare predictions against the O1 join with a documented residual histogram/quantiles.

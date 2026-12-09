# T31-01 deep pass — deliverables and honest completion status

Files are present in this directory: `REPORT.md`, `il2cpp_star_rating_catalog.json`, `verify_il2cpp_star_rating.py`, `verify_result.json`, `reimpl_star_rating_scouting.py`, and this file. `build_star_catalog.py` reproduces the metadata/USYM census and disassembly windows.

## Completed evidence-backed work

- Corrected the v39 table parse using the repository's 31-table `(offset,size,count)` reader: 20,104 TypeDefs, 143,695 MethodDefs, 76-byte TypeDef records, 30-byte MethodDef records.
- Resolved `FM.UI.FMStarRatingSettings` (TypeDef index 2273) and `FM.UI.FMStarRatingTemp` (index 2423), their fields and methods, available USYM RVAs, plus relevant name-hit MethodDefs.
- Produced 86 short (64-byte) x64 disassembly windows for symbol-mapped census hits. These are explicitly not claimed as full method bodies or complete callee-depth disassemblies.
- Reproduced and tested one observed signed divide-by-two UI layout primitive. Unknown domain APIs fail closed instead of inventing formulas.
- Re-ran read-only verification after reclassifying the four overly strong completion assertions: 11 audit checks pass, `all_pass: true`. Three unresolved formula boundaries are asserted as disclosed + fail-closed, while PID 29412 is asserted as explicitly not claimed. This verifies the audit package, not game formulas or runtime behavior.

## Not completed

The required CA/PA star mapping and full thresholds, black/white uncertainty widths, JPA/JPP/Adaptability error distributions, recommendation weights/grades, native game_plugin call chain, depth-3–5 full-function disassembly, ≥5,000-sample backtest/metrics/iterations, and live PID 29412 validation remain **unresolved**. `all_pass: true` means only that the static audit and boundary disclosures pass; it does not mean the requested reverse-engineering objective is complete. No live game process was read and no native-precision claim is made.

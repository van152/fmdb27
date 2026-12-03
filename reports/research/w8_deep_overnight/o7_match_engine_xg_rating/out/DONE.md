# O7 status — function-level static pass

- Parsed 144,550 AMD64 `RUNTIME_FUNCTION` records from v27.0.1 `game_plugin.dll` exception directory; scanned code for verified RIP-relative references to target keys and disassembled 6 bounded functions.
- Confirmed L3 string-reference functions: xG field-key parser candidate `RVA 0x123720`; ratings key initializer candidate `0x3A99960`; OOP table key initializer candidate `0x3E267F0`; momentum table key initializer candidate `0x4BCDAC0`.
- Additional numeric candidate `0x16B30` has a weighted float accumulation and exp/logistic-form path; direct callers include `0x14AC0` and `0x615D3F0`. It is **not proven** to be the 198-model xG consumer.
- Still held: complete xG/runtime dataflow attribution, all feature construction, rating updates, momentum/OOP/fatigue/injury formulae. No L4 claims.
- Outputs: `REPORT.md`, `o7_function_xrefs.json` (function boundaries + Capstone disassembly), `o7_jsb_function_map.json`, `o7_match_engine_probe.json`.
- Selftests passed: `py -V:3.12 -B scripts/o7_match_engine_disasm.py --selftest` and `py -V:3.12 -B scripts/o7_match_engine_probe.py --selftest`.

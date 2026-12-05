# W6 baseline and later research waves

The previously published open-source snapshot stopped at Wave 6. The source database workspace continued with W7–W11; their sanitized scripts and reports are now in this repository. For the later combined database and game-logic snapshot, see [FM27 research status (2026-12-05)](FM27_RESEARCH_STATUS_2026-12-05.md). All numbered waves are offline/static research with `L4 = 0` unless a report explicitly says otherwise; the experimental editor workflow in the source workspace was not imported or independently rerun here.

| Wave | Scope | Status recorded in source reports |
| :--- | :--- | :--- |
| W6 (committed baseline) | CLUB/STADIUM/COMP/TEAM/NTC/NATION field closure; `comps.dbc` and `details.aom` | 5/5 checks PASS; 441 named fields across 11 members; 1,042/1,058 rule codes with evidence |
| W7 | People full read, 2700 all-table dictionary, FMF/JSB/XML inventory, simatch/TAC/PKM/BTA, Unity assets, IL2CPP schema bridge | People 701,095 rows diff 0; 810 bundles / 457,789 objects; full IL2CPP export; several items explicitly marked PARTIAL or held |
| W8 | Full SQLite warehouse, held-column probes, match/sianim forensics, plugin RVA atlas, training growth, CA/PA regression, xG/rating, transfer/finance, modding SDK | 9 tracks with DONE records; complete formulas not claimed; empirical coefficients labeled as non-native evidence |
| W9 | Regen/transfer deep RE, match engine, training vtables, full RTTI/vtable atlas, sim-core classes, editor.exe atlas, RCA trace | Static atlases and disassemblies produced; RCA/archive mapping held |
| W10 | Probe factory, match-meta RE, editor RCA oracle, unified SDK + documentation | Scaffold/selftests pass; no dynamic probe package declared ready; 20/20 documentation checks PASS |
| W11 | Live-diff experiment solver and FM27 bridge | Synthetic end-to-end tests pass (RCA error 0.0, training max error 1.25e-15); synthetic tests are not native formula evidence |

## Where to look

- New reusable tools: `scripts/` (file prefixes `w7_`, `w8_`, `w9_`, `w11_`, `m*`, `o*`, `a*`, `probe*`).
- IDA/Hex-Rays dependent helpers: `tools/reverse_engineering/`.
- Complete per-task reports and completion records: `reports/research/`.
- Engine-side codecs and verification tracks: `tools/game_engine/`.

## Honest boundaries carried over

- No L4 runtime verification was performed. Reports that mention an editor launch describe an earlier sandbox attempt that exited before database load; the four league fields under test remain unverified.
- Several tasks are explicitly PARTIAL or held: full name-pool joins, CAT index format, TAC tail semantics, complete training growth and CA/PA formulas, and dynamic/vtable call chains.
- Large generated outputs (Warehouse SQLite, RVA atlases, IDA databases, raw dumps) stay outside this repository. Scripts accept user-supplied paths or regenerate them locally.

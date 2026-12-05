# FM27 game-engine research (static, offline)

This repository now includes a sanitized import of the FM27 engine research workspace: 21 offline tracks covering the Unity front end, the native simulation plugin, archive formats, localization, and database containers. The full technical summary is in [`tools/game_engine/reports/FM27_GAME_MASTER_REPORT.md`](../tools/game_engine/reports/FM27_GAME_MASTER_REPORT.md); per-track reports are under `tools/game_engine/reports/tracks/`.

## What is included

The archive below describes the original T01–T21 format/tooling snapshot. Later T25–T37 native-logic work is summarized separately in [FM27 research status (2026-12-05)](FM27_RESEARCH_STATUS_2026-12-05.md), with sanitized T37 reports under [`reports/game_logic/t37/`](../reports/game_logic/t37/). Those reports are historical text snapshots and are not a claim that this toolkit includes the source workspace's native-logic reimplementations or raw evidence.

- `tools/game_engine/lib/` — 22 pure-Python codec/parser modules (JSB, FMF, TAC, PKM, BTA, sianim, LTF/LTC, UnityFS/SerializedFile/TypeTree, IL2CPP v39 metadata, USYM, PE/RIP static probes, database evolution).
- `tools/game_engine/scripts/` — 58 verification and research entry points. Most accept `--help`; game-dependent checks require your own installation and samples.
- `tools/game_engine/prompts/` and `reports/` — sanitized research task books and track reports. Local absolute paths and internal orchestration labels were removed.
- `tools/game_engine/data/` — small, sanitized structured evidence (anchors, inventories, decoded table JSON). No game archives or binary dumps are included.

## Selected results recorded in the source research

| Area | Evidence recorded |
| :--- | :--- |
| `.jsb` binary JSON | 295/295 samples decoded semantically and re-encoded byte-exact; 18 core tables |
| xG / ratings | 198 xG models (17 versions × 11 shot types); key tables decoded |
| Unity 6.3 | IL2CPP v39 metadata fully decoded; 2,143 enums / 19,340 members; 3.6M USYM records indexed |
| `.dat` containers | Eight database generations, five container families; 2700 record-level reads |
| Assets | 813 UnityFS bundles scanned read-only; TypeTree decoding with zero residual bytes |
| Localization | LTF ↔ LTC with 99.958% key alignment on the supplied sample; indexed Zstd frames |

Numbers above are historical results from the source research, not a claim that every checkout can reproduce them without the original game files. The source workspace recorded 26/26 passing final track checks.

## Boundaries

- All work was static and read-only. No game or editor process was launched or attached during the research, and no installation directory was modified.
- No game assets, executable images, dumped memory, localization corpora, IDA databases, or decompiler output are distributed here.
- Native algorithm semantics remain partially held: training growth, CA/PA formulas, complete xG dataflow, and several UI/skin call chains lack stronger evidence. L4 runtime acceptance is **not** claimed.
- Research scripts that need a real installation read `FM27_GAME_DIR` (see `.env.example`). Without it they are importable and `--help` works, but file-dependent checks cannot run.

## Reproducing checks

```bash
python tools/game_engine/lib/jsb_codec.py --help
python tools/game_engine/lib/unityfs_codec.py --help
```

`run_all_selftests.py` executes the full verification matrix; it has no `--help` mode and needs the original samples. Some historical `t22`/`t23` probes execute immediately and may attach to processes; they are reference material only, not offline validation. Run game-dependent checks only with legally obtained files you control. A failing check caused by missing samples is a configuration issue, not a format regression.

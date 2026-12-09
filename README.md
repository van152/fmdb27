# FM27 Database Toolkit

A pure-Python interoperability toolkit for Football Manager 27 database formats: DAT readers and writers, FMF/XML league tooling, field dictionaries, rule-group metadata, and league-warehouse queries.

This repository contains original tooling and sanitized interoperability metadata only. It contains no game assets, executable code, proprietary databases, localization text, container dumps, raw reverse-engineering exports, or decompiler output. See [DISCLAIMER.md](DISCLAIMER.md).

## Features

- Python readers, validators, and round-trip helpers for the 13 FM27 DAT files.
- SDK and CLI for querying people, competitions, clubs, history, and language tables.
- FMF archive codecs and XML-first league validation/editing utilities.
- Official-style XML instance-path validation with required-field coverage reporting.
- Rule-group and `db_changes` dictionaries with 4CC and field-type metadata.
- Sanitized, split JSON schemas with a deterministic local rebuild command.
- Cross-version FM23-FM27 DAT container inventory and transition reports.
- Offline LTF/LTC localization parsing, byte-exact uncompressed round trips, and indexed Zstd member compression.
- FM27 2700 record-level structural checks for ordinal tables, UID/name joins, and history offset grids.
- Localization token analysis for entity, brace, and angle forms with conservative structural classification.
- Offline synthetic-byte tests and a fail-closed release cleanliness audit.
- A sanitized game-engine research toolkit: JSB/FMF/TAC/PKM/BTA/LTF-LTC/UnityFS codecs, IL2CPP v39 metadata and USYM indexing, plus 21 offline track reports.
- W7–W11 database research tools, IDA-assisted helpers, and an indexed archive of completion reports.
- A 67-track FM27/FM24 black-box runtime reverse-engineering ledger with evidence grades, runnable re-implementations, verification scripts, and a unified truth registry.

## Requirements

- Python 3.12 or newer.
- Your own legally obtained FM27 installation and, for live editor workflows, the matching pre-game editor.
- Windows is recommended for editor integration; parsers and offline tests are cross-platform.

```bash
python -m pip install -e .
```

Optional emulation dependencies are available as `pip install -e '.[emulation]'`.

## Bring Your Own Game

Copy `.env.example` to `.env` or set the environment variables directly:

```bash
export FM27_GAME_DIR="/path/to/Football Manager 27"
export FM27_EDITOR_DIR="/path/to/FM27 Pre-Game Editor"
export FM27_DB_DIR="$FM27_GAME_DIR/shared/data/database/db/2700/2700_fm"
export FM27_WORK_DIR="$PWD/.work"
```

`FM27_FM24_DB_DIR` is only needed for FM24 migration. `FM27_LEAGUE_DB_DIR` is only needed when supplying a league warehouse. Missing game paths should produce a clear Bring Your Own FM27 Installation message when a game-dependent command runs; `--help` and offline codecs do not require an installation.

Never commit game files, generated databases, logs, credentials, or local paths.

## Quick start

Official editor XML is the primary authoring format. Copy an XML file from your own editor workflow, then validate it and inspect field semantics:

```bash
python scripts/w4_06_xml_validator.py validate /path/to/league.xml
python scripts/w4_06_xml_validator.py explain number_rounds
python scripts/w4_06_xml_validator.py coverage /path/to/league.xml --manifest docs/examples/fmf_required_fields.json
python scripts/w4_01_league_builder.py --help
python scripts/w5_02_rule_group_dict.py --help
```

The JSON league builder is an optional preset compiler for a checked subset of basic nation-rule overrides. It is not a second authoring format and should not be expanded ahead of XML validation.

```bash
python scripts/fm27_sdk.py --help
python scripts/w3_06_fm27_cli.py --help
python scripts/w4_07_xml_rename.py --help
python scripts/w6_01_db_evolution.py --help
python scripts/w6_02_ltc_codec.py --help
python scripts/w6_03_localization_tokens.py --help
python scripts/w7_01_db2700_reader.py --help
python scripts/w11_fm27_experiment_solver.py --help
python tools/game_engine/lib/jsb_codec.py --help
python tools/game_engine/lib/unityfs_codec.py --help
```

The scripts use flat sibling imports and can be run directly from any working directory. Generated data defaults to `.work/` unless `FM27_WORK_DIR` is set.

## Schemas and dictionaries

Machine-readable metadata lives in [`schemas/`](schemas/). Large source dictionaries are split into modules rather than committed as multi-megabyte monoliths. Rebuild a complete local copy for offline analysis with:

```bash
python scripts/rebuild_schemas.py --output .work/rebuilt
```

Start with the [project guide](docs/PROJECT_GUIDE.md). The [`docs/`](docs) directory includes the user guide, field dictionary, rule-group dictionary, league master dictionary, FMF guide, FM27/FM24 atlas, [database evolution research](docs/FM27_FORMAT_RESEARCH.md), and the combined [research status snapshot](docs/FM27_RESEARCH_STATUS_2026-12-05.md). Sanitized task books are kept in [`prompts/`](prompts) for provenance.

## Research archive

[`docs/FM27_GAME_ENGINE_RESEARCH.md`](docs/FM27_GAME_ENGINE_RESEARCH.md) indexes the engine-side codecs and early format research under `tools/game_engine/`. [`docs/W7_W11_PROGRESS.md`](docs/W7_W11_PROGRESS.md) covers later database research and [`docs/FM27_RESEARCH_STATUS_2026-12-05.md`](docs/FM27_RESEARCH_STATUS_2026-12-05.md) consolidates the latest database and T25–T37 native-logic status. Sanitized T37 report snapshots are under [`reports/game_logic/t37/`](reports/game_logic/t37/). IDA-dependent helpers are isolated in `tools/reverse_engineering/` and require user-supplied databases.

No game assets, installation paths, process dumps, IDA databases, Hex-Rays decompilation output, or large generated databases are distributed. All such inputs stay with the user and are configured through environment variables.

## Dynamic black-box research

[`reports/dynamic/`](reports/dynamic) holds the FM27 (`game_plugin.dll`) and FM24 (`fm.exe`) runtime
reverse-engineering ledger: 67 tracks over five waves (10 + 4 + 6 + 14 + 33), each carrying its
Chinese report, runnable re-implementation, and the `verification.json` emitted by its own script.
Start with the [workstream overview](reports/dynamic/OVERVIEW.md), then
[`docs/dynamic/TRUTH_TABLE.md`](docs/dynamic/TRUTH_TABLE.md) for confirmed addresses, offsets and
formulas — it is the only table to trust. Evidence grades, navigation and the capture procedure live
in [`docs/dynamic/`](docs/dynamic); dispatch prompts are preserved in
[`prompts/dynamic/`](prompts/dynamic) and the collectors in [`scripts/dynamic/`](scripts/dynamic).

Two delivery gaps are recorded rather than hidden: `wave3/w3_a1` ships a script without a report, and
`wave2/w2_d2` ships a report without `verification.json`.

Model capability scoring and dispatch rules are in
[`docs/dynamic/MODEL_SCORECARD.md`](docs/dynamic/MODEL_SCORECARD.md). Model identifiers are published;
the access channel or host behind each run is replaced by a `CH-*` alias and that mapping is not
released with the repository.

Raw memory snapshots, game binaries, disassembly listings, agent logs, session transcripts and every
kind of measured export table — byte heatmaps, per-object memory profiles, snapshot diffs, offset grids —
are excluded; regenerate them against your own installation with the collectors in `scripts/dynamic/`.
Each track ships its prose report, its re-implemented code, and the `verification.json` its own script wrote.

## Consolidated workstreams

Three further private worktrees are folded in as prose and code only — no data tables, no
binaries, no vendored third-party material:

| Source | Reports | Code | Volume | Content |
|---|---|---|---|---|
| `fm24-db` | `reports/fm24-db/` | `scripts/fm24-db/` | 1,815 + 6,604 files, 91.2 MiB | FM24 reference implementation: b38–b45 IDA sessions, t01–t160 task scripts, evidence and QA logs |
| `fm27-db` | `reports/fm27-db/` | `scripts/fm27-db/` | 235 + 758 files, 8.9 MiB | unpublished FM27 database passes, including the W12 dynamic work and the game-import side tooling |
| `fm27game` | `reports/fm27game/` | `scripts/fm27game/` | 414 + 994 files, 8.8 MiB | T01–T37 native game-logic tracks, runtime probes and the CA/RCA research line |

`fmrte` is deliberately absent: it integrates a third-party commercial editor and is not our work.
Vendored upstream documentation under `scratch/ext/` was dropped for the same reason, along with
two files that describe the private agent harness and three scratch scripts that do not parse.
The importer deduplicates by content hash, so nothing already published was copied again.

Imported paths use `<work-root>`-style placeholders, `<steam-lib>` or the environment variables
described above, and access-channel names were rewritten as `CH-*` exactly as in
`reports/dynamic/`. Treat `*/scratch/` subtrees as working archaeology: they record dead ends and
superseded attempts, and only the files under `*/reports/` carry the accepted conclusions.

## Validation

```bash
python -m unittest discover -s tests -v
python scripts/audit_oss_cleanliness.py
python -m compileall -q scripts tools
python tools/game_engine/lib/jsb_codec.py --help
```

The cleanliness audit fails on private paths, access-channel and orchestration terms, credentials,
prohibited game/binary extensions, non-UTF-8 text, files over 25 MiB, a payload of 512 MiB or more, and
any `.csv`/`.tsv` table or non-`verification.json` data blob under `reports/dynamic/`. Model names are
publishable; the channel or host used to reach a model is not. Scripts take their inputs from
`FM_DYNAMIC_ROOT`, `FM27_GAME_DIR` and `FM_WORK_ROOT` rather than a personal worktree path. Research
reports retain explicit unknowns and historical evidence limits.

## Runtime safety

Live editor integration is optional and platform-specific. Use isolated profiles, least-privilege tokens, kill-on-close jobs, and pre/post file hashes. Never attach to or terminate an editor process you did not launch for the test. If a write-protection probe fails, stop rather than bypassing it.

## License

Original contributions are released under [CC0-1.0](LICENSE). CC0 does not apply to third-party game assets, trademarks, patents, or other rights.

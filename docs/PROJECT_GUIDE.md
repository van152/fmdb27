# FM27 research repository guide

> Repository-level navigation for the sanitized public snapshot. Research status is historical and is not automatically refreshed by current game patches. See [FM27_RESEARCH_STATUS_2026-12-05.md](FM27_RESEARCH_STATUS_2026-12-05.md) for the latest consolidated database and native-logic report snapshot.

## Start by what you want to do

| Goal | Start here | Notes |
|---|---|---|
| Query or export database records | [User guide](USER_GUIDE.md), `scripts/w3_06_fm27_cli.py` | The manual documents a historical CLI; check the current script's `--help`. |
| Understand a database field or version difference | [Field dictionary](FM27_FIELD_DICTIONARY.md), [FM27/FM24 atlas](FM27_VS_FM24_ATLAS.md) | The field dictionary is an EXT1–EXT3 snapshot; later Wave 6 additions are listed separately. |
| Diagnose league XML and rule groups | [FMF/league guide](FM27_FMF_LEAGUE_GUIDE.md), [rule-group dictionary](FM27_RULE_GROUP_DICTIONARY.md), [database changes guide](LEAGUE_DB_CHANGES_GUIDE.md) | Offline validation or candidate output is not automatically an official, game-tested patch. |
| Inspect DAT containers and localization formats | [Format research](FM27_FORMAT_RESEARCH.md), `scripts/w6_01_db_evolution.py`, `scripts/w6_02_ltc_codec.py` | Uses user-supplied samples; unknown fields remain unknown. |
| Use codecs or inspect Unity/IL2CPP formats | [Game-engine research](FM27_GAME_ENGINE_RESEARCH.md), `tools/game_engine/` | The original archive focuses on static/offline tooling and format research. |
| Review native game-logic research | [Combined status report](FM27_RESEARCH_STATUS_2026-12-05.md), [T37 report archive](../reports/game_logic/t37/README.md) | T37 is text-only and historical; it includes held/failed checks and no raw runtime evidence. |
| Find prior database wave findings | [W7–W11 progress](W7_W11_PROGRESS.md), `reports/research/` | Check each report's sample version and explicit coverage boundary. |

## Repository map

- `scripts/`: database readers, codecs, command-line utilities, validators, and offline research helpers.
- `schemas/`: split machine-readable field, enum, and rule metadata.
- `docs/`: user instructions, format research, dictionaries, evidence boundaries, and project status.
- `reports/`: sanitized research results. Reports are not source assets or a guarantee that all source checks can be reproduced without the original samples.
- `tools/game_engine/`: game-file codec/parser research, tests, reports, and small sanitized metadata.
- `tools/reverse_engineering/`: helpers that need user-supplied analysis inputs; no IDA database is bundled.
- `prompts/`: sanitized task books for provenance; prompts are not evidence of a result.
- `.work/`: ignored local outputs. It is not a stable API and should not be committed.

## Evidence and interpretation

- **L1**: byte-level round trip or structural invariant for a stated input set. It does not establish business semantics.
- **L2**: independent or cross-version/cross-file comparison. Differences may still be sample-specific.
- **L3**: static binary analysis or machine-code emulation tied to a named build and stated address. It is not live program behavior.
- **L4**: validation inside the official program. Claim it only where a report describes a reproducible test and its artifacts; this repository's data-layer snapshot does not claim that L4 was run.

A `PASS` can mean only that the listed checks passed. Synthetic vectors, parsing round trips, static xrefs, and prior read-only observations are different evidence types. When a report says `held`, `unknown`, `partial`, or `all_pass=false`, preserve that status rather than filling the gap with a guess.

## Quick checks

From the repository root, with Python 3.12:

```bash
python -m unittest discover -s tests -v
python scripts/audit_oss_cleanliness.py
python -m compileall -q scripts tools
python tools/game_engine/lib/jsb_codec.py --help
```

Game-dependent commands require the user's own legally obtained files and environment configuration; offline `--help` and synthetic tests should not require them. Read the relevant tool documentation before running a command that accesses an editor or writes a generated file.

## Data and safety boundaries

This repository intentionally excludes game/editor binaries, original DAT/FMF/DBC files, full localization text, memory captures, process IDs, IDA databases, and decompiler source output. Generated database warehouses and user-specific mod files belong in ignored local work directories. Use backups and confirm destination paths before running any tool that writes files.

# Game-engine research toolkit

Sanitized, self-contained import of the FM27 engine research workspace. This directory contains original analysis code and small text evidence only — no game installation files, game assets, memory dumps, IDA databases, or decompiler output.

## Layout

- `lib/` — 22 pure-Python format and static-analysis modules. Flat sibling imports; run from any working directory.
- `scripts/` — 58 verification/research entry points, including `run_all_selftests.py`.
- `prompts/` — sanitized research task books, kept for provenance.
- `reports/` — master report, housekeeping notes, per-track reports and completion records.
- `data/` — small sanitized JSON evidence (anchors, inventories, decoded tables). Larger payloads are intentionally omitted.

## Bring your own game

```bash
export FM27_GAME_DIR="/path/to/your/Football Manager 27"
```

`--help` and synthetic codec checks do not need an installation. Checks that need real archives or samples will fail clearly when the required files are absent. Never point these tools at a directory you are not allowed to read, and never run a write probe against it.

## Checks

```bash
python tools/game_engine/lib/jsb_codec.py --help
python tools/game_engine/lib/il2cpp_v39.py --help
```

The historical 26/26 PASS result belongs to the source workspace with its original game samples. A fresh checkout without those samples is expected to skip or fail game-dependent checks. Several `t22`/`t23` files are historical runtime probes kept for provenance: they execute immediately, may attach to processes, and are **not** part of offline validation. Do not run them without an explicit, authorised test setup. Some research files need the optional `emulation` extra.

## Legal boundary

Reverse-engineering notes describe interoperability research. They do not grant rights to game assets, trademarks, or protected code. See `../../DISCLAIMER.md`.

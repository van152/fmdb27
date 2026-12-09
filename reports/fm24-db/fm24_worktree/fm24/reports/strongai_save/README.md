# FM24 Save Editor Research

Independent research workspace for understanding and safely editing Football Manager 2024 `.fm` saves. The current work is read-only. No writer is enabled until the archive loader, member semantics, and cross-member invariants are understood.

## Safety boundary

- `inputs/samples/` contains byte-for-byte copies of save samples. Treat them as immutable.
- `inputs/extracted/` contains reference extractions from the previous workspace.
- `reports/save_decode/` contains fresh parses and extraction outputs produced inside this workspace.
- `experiments/` is for disposable copies and future round-trip tests only.
- The source `fm.exe` and IDA database remain at `D:\tmp\fm24\input\fm.exe` and `D:\tmp\fm24\ida\fm.i64`. A verified copy of `fm.i64` is staged under `inputs/ida_reference/fm_base.i64`; IDA analysis must close with `save=False`.
- FMRTE decompiled sources remain outside this project at `D:\tmp\fmrte\fmrte_legal`. Only factual observations may enter reports; never copy its code or assets.

## First commands

```powershell
cd D:\tmp\fm24\reports\strongai_save
python -I scripts\modding_read_save.py --list "inputs\samples\1 1-大连人.fm"
python -I scripts\modding_read_save.py --toc "inputs\samples\1 1-大连人.fm"
python -I scripts\modding_read_save.py --extract "inputs\samples\1 1-大连人.fm" game_db.dat
```

IDA 9.4 IDALib is installed at `<ida-root> Professional 9.4\idalib\python`. The read-only probe script uses that database copy and never saves the IDB.

## North star

Build a standalone save editor that can parse, modify, validate, and rebuild a `.fm` archive. Offline save editing and in-match live-memory editing are separate goals; this workspace starts with offline save compatibility.

See `docs/PLAN.md`, `docs/SAFETY_PROTOCOL.md`, and `docs/EVIDENCE_LEDGER.md`.
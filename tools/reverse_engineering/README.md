# Reverse-engineering helpers

These Python helpers drive locally installed IDA/Hex-Rays tooling against a **user-supplied copy** of an editor binary database. This repository does not include an `.i64` database, decompiler output, executable images, or any game file.

## Requirements

- Your own legally obtained editor binary and a copy of its IDA database, stored outside this repository.
- `FM27_IDA_LIB_DIR` pointing to your local `idalib/python` directory, plus the optional `emulation` extra (`capstone`, `unicorn`, `pefile`, `iced-x86`).
- A writable local work directory via `FM27_WORK_DIR`; generated evidence belongs there.

## Safety

- Work only on a copy of the database. Never modify the original IDB or any game/editor installation directory.
- Do not launch or attach to game/editor processes from these helpers.
- `scripts/` in the repository root contains the portable, game-independent tools; helpers here are optional research aids and may need local adaptation.

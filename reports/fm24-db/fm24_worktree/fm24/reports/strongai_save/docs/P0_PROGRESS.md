# P0 progress — 2026-11-15

## What is now reproducible

- Four immutable `.fm` sample copies are SHA-256 matched to their prior workspace copies.
- Four save TOCs have 4,460 total members fully decompressed and frame checksums verified; 705,198,099 decoded bytes in aggregate.
- All four member data regions are contiguous and end exactly at the TOC prefix boundary; no gaps or overlaps were found.
- A new independent `tmc.` decoder consumes all 10,646 `person_db_changes.cmt` records to EOF and emits JSONL with offsets, raw field codes, wire types, values, and nested records.
- The CMT decoded hash is identical across all four saves; the record set is dominated by person names and appears to be a shared version-level overlay.
- `game_info.dat` contains build/version and a stable set of patch-like strings; `memory_pools.dat` is a compact pool descriptor/metadata table, not a raw object heap dump.

## Still blocking a writer

- `fm.exe` loader call chain has not yet been recovered. The variable 9-byte TOC prefix is not understood and must not be hard-coded.
- The semantics of the two per-pool u32 values, the final short pool entry, and any cross-member pool invariants remain unconfirmed.
- CMT apply order, `DELE`, `UpAC`, and version semantics remain unconfirmed.
- No archive writer, no save mutation, and no FM24 load test exist yet.

## Next actions

1. Finish targeted IDA search for `fmf.` / `ZSTD` / member names and decompile the loader functions.
2. Trace how the loader consumes `game_info.dat`, `memory_pools.dat`, and `person_db_changes.cmt`.
3. Derive the 9-byte TOC prefix from the loader/writer path; compare it with sample hashes and file metadata.
4. Build a read-only semantic consistency validator before any writer code.
# Research plan

## P0 — offline `.fm` save writer

### P0.1 Loader / validation chain (active)
1. Recover the `fm.exe` save-load path from the existing FM24 IDA database.
2. Trace outer `fmf.` header and TOC handling, member bounds, Zstandard frame decode, and the point where decoded members are consumed.
3. Identify checks that reject a malformed archive versus checks that only protect an individual frame.
4. Determine whether archive rebuild requires offsets, packed sizes, decoded sizes, timestamps, a member count, a global checksum, or other fields to be recomputed.
5. Produce a byte-level save-write completeness checklist. Do not claim load compatibility until a test copy is accepted by FM24.

### P0.2 `memory_pools.dat` and `game_info.dat`
- Establish complete binary layout, version markers, pointer/reference semantics, and whether pool data is a serialized heap snapshot or a set of allocator/type pools.
- Determine which values are process-relative, archive-relative, or stable identifiers.
- Identify version/build fingerprint fields and their validation role.

### P0.3 `person_db_changes.cmt` / `tmc.`
- Reconstruct the full typed-value grammar and record semantics.
- Explain the 10,646 records by table type, property code, ID, version, and new value.
- Determine ordering, duplicate/update/delete semantics, and whether the game applies these records as an overlay to `game_db.dat`.
- Build a minimal independent decoder first; do not emit modified `.cmt` records until field semantics are evidenced.

## P1 — FMRTE cross-examination

1. Trace the actual memory write path and any offline save path.
2. Compare FMRTE's public business-property inventory against our schema and wire-code tables.
3. Compare runtime object offsets with disk record layouts only through independently anchored IDs and values.
4. Compare its DBID/entity lookup behavior with our lookup implementation.
5. Inspect backup, atomic-write, recovery, and validation behavior.
6–10. Additional questions remain open; the supplied brief currently specifies questions 4–8 only.

## Work order

1. Establish immutable baselines and reproduce the save TOC/member validation in this workspace.
2. Map `fm.exe` loader call graph and record exact function VAs, xrefs, instruction bytes, and decompilation evidence.
3. Analyze `memory_pools.dat` and `game_info.dat` in parallel with the loader trace.
4. Decode `.cmt` independently and correlate it with `game_db.dat`.
5. Design a writer only after P0.1–P0.3 constraints are known.
6. Test only on a disposable duplicate, with pre/post hashes, independent reparse, and a game-load test before calling it compatible.

## Explicitly out of scope for the first milestone

- Editing the user's original `.fm` file.
- Claiming in-match live editing from offline archive changes.
- Reusing FMRTE implementation code or its embedded resources.
- Assuming a valid Zstandard checksum means the game accepts a save.
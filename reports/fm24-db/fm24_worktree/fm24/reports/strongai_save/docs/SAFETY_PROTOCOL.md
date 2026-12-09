# Safety and experiment protocol

1. Source samples under `inputs/samples/` are immutable. Record SHA-256 before every experiment and confirm it is unchanged afterward.
2. Never overwrite an original save. Future writer tests must write to a new file under `experiments/`; source and baseline copies remain untouched.
3. Each experiment gets a unique directory containing input hash, command, tool version, output hash, validation result, and notes.
4. Before any archive rewrite, preserve every unknown member byte-for-byte unless a traced dependency requires changing it.
5. Rebuild offsets and sizes from the final packed member stream, not from guessed deltas. Check overlap, bounds, alignment, and TOC placement.
6. Decompress and verify every output member, require exactly one expected frame per entry unless the format evidence says otherwise, and compare decoded hashes for untouched members.
7. Keep Zstandard frame checksum, archive integrity, semantic consistency, and game acceptance as separate validation levels.
8. Any future in-game load test uses a disposable save copy and a rollback backup. No live game or user Documents path is modified by these scripts.
9. IDA work opens only the staged `fm_base.i64` copy. Use `idapro.close_database(save=False)`; never save annotations or database changes into the source IDB.
10. FMRTE is a factual reference only. Do not copy decompiled source, binary assets, proprietary algorithms, or expressive implementation details into this project.
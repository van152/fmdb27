# Work log

## 2026-11-15 — workspace bootstrap

- Created independent workspace `D:\tmp\fm24\reports\strongai_save`.
- Copied four save samples from the prior workspace and verified all four SHA-256 values match their source copies.
- Copied six Dalian member baselines and prior format/schema reports; source files remain untouched.
- Copied `fm.i64` to `inputs\ida_reference\fm_base.i64`; source and staged copy SHA-256 both equal `4e9664332721e9d62aaa4f32c7756e3af0cd1b5e8f40332f9b4176a30645c479`.
- Re-ran the save parser in this workspace. Dalian sample: 1,092/1,092 members decompressed, 1,092/1,092 frame checksums verified, 126,470,562 decoded bytes.
- Prior TOC records show the other three saves fully validated too: 1,122 / 1,120 / 1,126 members; aggregate 4,460 members and 705,198,099 decoded bytes across four samples.
- IDALib opening the original IDB in place failed with rc=4 because it found unpacked sidecars and reported permission denied on `fm.id0`. Original database and sidecars were not modified. A byte-identical packed copy is staged for analysis.
- No archive writer or save mutation has been created.
## 2026-11-15 — save corpus and member semantics

- Built `analyze_toc_corpus.py`: all four saves have contiguous member data regions, no gaps/overlaps; the TOC prefix varies by sample and must not be hard-coded.
- Built `decode_tmc.py` and `analyze_tmc_semantics.py`: all 10,646 `tmc.` records decode to EOF. The record sequence is stable (`dtty/duni/prty/nwvl/vers/UpAC`); 5,261 unique DUNI; 5,255 first+second name pairs; 91 common names; 38 full names; 4 `DELE` markers.
- `person_db_changes.cmt` decoded SHA-256 is identical across all four saves. Treat as shared version-level person data overlay candidate until a controlled user-edit sample proves otherwise.
- Built `compare_small_members.py`: `game_info.dat` is TAD v42, contains `24.3.0+0` and 42 patch-like strings identical across samples. Its early binary fields differ by save, so it likely combines a common build/patch fingerprint with per-save metadata.
- Built `parse_memory_pools_corpus.py`: `memory_pools.dat` count at offset 8 matches 465/517/515/522 pool entries. Each entry has a name plus two u32 metadata values in the common case; 105 `SMALL_OBJECT_POOL` entries per save. Working hypothesis: pool occupancy/type-size descriptors, not a raw heap dump. The numeric semantics and final 4-byte terminal entry still need fm.exe loader confirmation.
- Built `check_cmt_dates.py`: one Pird opaque4 date value independently decodes to 2022-08-01 under the current 0x20 formula; this is a useful cross-check, not a complete proof.
- IDALib's broad `Strings.setup()` scan was too expensive/unstable on the 2.38GB IDB copy. Replaced it with targeted byte-pattern search in `ida_targeted_probe.py`; continue from the staged IDB only, close with save=False.
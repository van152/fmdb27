# Evidence ledger

| ID | Claim | Evidence | Status / limit |
|---|---|---|---|
| SAVE-001 | The sample is an unencrypted `fmf.` save container | `SAVE_FORMAT.md`; fresh parse in `reports/save_decode/toc/1 1-大连人.toc.json` | Confirmed for the four staged samples |
| SAVE-002 | Dalian save has 1,092 directory entries | Fresh `--toc` run; directory fully consumed | Confirmed |
| SAVE-003 | Every Dalian member is one Zstandard frame with frame checksum | Fresh `--toc`: 1,092/1,092 decompressed, 1,092/1,092 checksum flags, 126,470,562 decoded bytes | Confirmed for this sample; not a global semantic-integrity proof |
| SAVE-004 | Three additional career saves have 1,122 / 1,120 / 1,126 members, all fully decompressed and checksummed | Copied TOC reports under `inputs/ida_reference/` | Confirmed by recorded validation summaries; source samples hash-matched |
| SAVE-005 | `game_db.dat` is 83,432,017 decoded bytes, `tad.` v3569 | extraction record and SHA-256 | Confirmed |
| SAVE-006 | `person_db_changes.cmt` is `tmc.` v3569 with 10,646 records | `integrity_cmt_assessment.json` | Generic typed-value stream fully consumed; field semantics remain partial |
| IDA-001 | Source `fm.i64` is a 2,385,800,251-byte IDA database | file metadata and SHA-256 `4e9664332721e9d62aaa4f32c7756e3af0cd1b5e8f40332f9b4176a30645c479` | Verified copy staged as `inputs/ida_reference/fm_base.i64` |
| IDA-002 | Original IDB cannot currently be opened by IDALib in place | `idapro.open_database` returned rc=4; IDA reports unpacked `.id0` permission denied | Use staged copy; do not alter original sidecars |
| FMRTE-001 | FMRTE has ReadProcessMemory / WriteProcessMemory based live-edit capability | Static declarations in `Ajr.cs` / `Ajo.cs` | Does not establish offline `.fm` writer path |

## Validation levels

- L0: file/hash observation.
- L1: structural parse and bounds checks.
- L2: complete member decompression and frame checksum.
- L3: semantic cross-member consistency.
- L4: independent rebuild/reparse equivalence.
- L5: actual FM24 load acceptance.

No L4 or L5 save-write claim exists yet.
## 2026-11-15 follow-up findings

| ID | Claim | Evidence | Status / limit |
|---|---|---|---|
| SAVE-007 | Across all four samples, member data frames form a contiguous region from relative offset 0 to `toc_offset - data_base`, with no gaps or overlaps | `reports/toc_corpus_summary.json` | Confirmed for four samples; useful writer invariant |
| SAVE-008 | The 9-byte TOC prefix varies by save; header byte 25 is `0x03` in all four samples | Four TOC JSON reports and corpus summary | Prefix meaning unresolved; never hard-code a sample prefix |
| GAMEINFO-001 | `game_info.dat` is TAD v42, includes `24.3.0+0` and 42 patch-like strings identical across four samples | `reports/small_member_corpus.json`, `game_info_diff.json`, `game_info_byte_diffs.json` | Strong build/patch fingerprint candidate; first 256 bytes include per-save differences |
| POOL-001 | `memory_pools.dat` TAD v0 has a u16 count at offset 8 matching the number of pool-name entries: 465 / 517 / 515 / 522 | `reports/memory_pools_corpus.json` | Confirmed count/name-run alignment in four samples |
| POOL-002 | Each memory-pool entry appears to carry a name and two u32 metadata values; 105 `SMALL_OBJECT_POOL` entries occur in every sample | `reports/memory_pools_corpus.json` | Layout strongly supported; numeric semantics (occupancy/count vs size class/type size) still require loader-code confirmation. Not a raw heap byte image |
| CMT-002 | Independent `tmc.` decoder parses all 10,646 records to EOF | `scripts/decode_tmc.py`, `reports/cmt_decoded.jsonl`, `reports/cmt_summary.json` | Confirmed generic typed-value grammar and record boundaries |
| CMT-003 | CMT has 5,261 unique DUNI values; 5,255 have both Pfna/Psna; 91 Pcna, 38 Pfln, 4 DELE records | `reports/cmt_semantics.json` | Strongly resembles a person/player-name and person-field overlay; exact apply semantics remain open |
| CMT-004 | The decoded CMT SHA-256 is identical across all four save samples | `reports/toc_corpus_summary.json` | Strong evidence of a shared version-level baseline/overlay, not proof that CMT can never contain user edits |
| DATE-001 | CMT contains one Pird opaque4 value `00d5cc0f`, which decodes under the current 0x20 date candidate formula to 2022-08-01 | `reports/cmt_date_checks.json` | Independent single-value support; broader date corpus validation still required |
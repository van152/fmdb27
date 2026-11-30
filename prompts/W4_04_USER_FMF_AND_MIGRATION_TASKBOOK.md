# W4-04 Taskbook: Close User `.fmf` (`afe.`) / `.tmp` (`pmt.`) + Standard Editor `.xml` Codec & Migrate `世界0.3.8` (FM24 → FM27)

## Hard Rules
1. **STRICTLY READ-ONLY external paths**: NEVER modify anything under:
   - `<user documents>/Sports Interactive/`
   - `<game root>/`
   - `<fm24 worktree>\`
   - `<fm27 worktree>/fm27main\`
2. **ALL outputs and working files** must stay inside `<source repo>\` (code in `scripts/`, artifacts/outputs/logs/IDA copy in `scratch/w4_04_user_migration/`).
3. **IDA DB isolation**: Copy `<fm27 worktree>/fm27main\ida\fm27_editor.i64` to `scratch/w4_04_user_migration/fm27_editor_work.i64` (create if missing) and open ONLY the private copy via IDA 9.4 `idalib` (`<IDA install>/idalib/python`). NEVER open the source IDB directly.
4. **100% Static / Offline**: Do NOT launch `editor.exe` or attach any debugger. Label `L4 = 0` honestly on offline static proofs.
5. **Honest Evidence**: Do NOT guess unknown binary fields or hide unresolved mismatches. If any field or transformation is not statically proven from `editor.exe` / `format.fmf` / real samples, record it explicitly in the migration report.
6. **Do NOT run `git commit`**. Leave clean, tested scripts and reports in place for review.

---

## Real Samples Available (Read-Only)
1. **User's FM24 Advanced Rules + DB Changes XML**:
   - `<user documents>/Sports Interactive/Football Manager 2024\editor data\世界0.3.8.xml` (4,956,001 B, 128,940 lines: 14 advanced rules `<list id="files">`, `<record id="rule_group">`, 12,493 `<list id="db_changes">`, `svvs="2430"`, `version="3569"`, `rule_group_version="1536"`).
2. **User's Paired FM24 Binary `.fmf` (`afe.`)**:
   - `<user documents>/Sports Interactive/Football Manager 2024\editor data\世界0.3.8.fmf` (130,812 B, header `02 01 afe. 08 00 ...`, has AES-128-CTR header structure right after).
   - Other FM24 `.fmf` samples in the same folder (`中国入欧洲.fmf` + `中国入欧洲.xml`, `世界0.3.7.fmf` + `世界0.3.7.xml`, etc.) for cross-checking!
3. **Real FM27 Editor Binary Rules Sample**:
   - `<user documents>/Sports Interactive/Editor 27\editor data\unsaved_current_rules.tmp` (919 B, header `03 01 pmt. 06 00 00` + Zstd stream; decompresses to 1,883 B with `srev = 3754 (0x0eaa)`, `itan = 110`, and node type `0x01/0x15` at offset `0x27d`).
4. **FM27 Reference Assets**:
   - `<game root>/FootballManager27Pre-GameEditor_0.9.58.0\data\format.fmf`
   - `<game root>/FootballManager27Pre-GameEditor_0.9.58.0\shared\data\editor.fmf`
   - `<source repo>\scratch\w2_03_warehouse\out\fm27_warehouse.sqlite` (FM27 SQLite warehouse, 89 tables, 11.98M rows)
   - `<fm24 worktree>\scratch\t152\out\fm24_warehouse_v2.sqlite` (FM24 reference warehouse, read-only)
   - `<source repo>\reports\ext2_fm27_new_fields.json` (412 FM27 vs FM24 field diffs)
   - `<source repo>\reports\ext3_master_l3_schema_v2.json`
   - `<source repo>\scripts\w4_01_fmf_codec.py`, `w4_02_dbc_fmf_codec.py`, `w4_03_user_fmf_xml.py`

---

## Core Objectives

### Objective 1: Crack User `.fmf` (`afe.`) & `.tmp` (`pmt.`) Wire Format + Missing Node Types
Using IDA 9.4 `idalib` on `fm27_editor_work.i64` and the real samples (`世界0.3.8.fmf`, `中国入欧洲.fmf`, `unsaved_current_rules.tmp`):
1. Reverse-engineer the `afe.` (Editor File Archive, user `.fmf`) container format in `editor.exe` (around `0x14010C2A0` / `0x14010E270` / `0x1408C1700` / string search `"afe."`, `"pmt."`, `0x2e656661`, `0x2e746d70`):
   - Exact header layout for FM24 (`02 01 afe. v8`) and FM27 (`03 01 afe.` or `02 01 afe.` — prove exact version, magic, encryption/compression layer, inner stream structure!).
   - Prove the exact payload wire format and ALL node types (including `0x15` seen at `0x27d` in `unsaved_current_rules.tmp` and any other node types in `editor.exe`'s record reader/writer).
2. Implement **`scripts/w4_04_user_fmf_codec.py`**:
   - Decode & roundtrip (`diff == 0` on plaintext / container rebuild) `世界0.3.8.fmf`, `中国入欧洲.fmf`, and `Editor 27\unsaved_current_rules.tmp`!
   - Implement **Standard Editor `.xml` ↔ Binary Record Tree (`afe.` / `pmt.` / `cbd.`)** lossless/verified conversion, cross-checked directly against the paired `世界0.3.8.fmf` ↔ `世界0.3.8.xml` and `中国入欧洲.fmf` ↔ `中国入欧洲.xml`!
   - Support writing valid **FM27** user `.fmf` (`afe.` with FM27's exact version/header/compression/encryption proven from `editor.exe`) AND standard FM27 Editor `.xml`.

### Objective 2: Static Verification of FM27 `editor.exe` XML/FMF Import Rules & Schema Diff
Using `fm27_editor_work.i64` + `format.fmf` + `editor.fmf`:
1. **Verify exact `database_table_type` enum (0..65) in FM27 vs FM24**:
   - Specifically prove whether `0, 1, 2, 3, 10, 21, 25, 27, 55` (every `database_table_type` used in `世界0.3.8.xml`) have the EXACT same numeric IDs in FM27 or if any shifted due to `national_team_container` or other new FM27 tables!
   - Extract and save the full FM27 `database_table_type` table to `scratch/w4_04_user_migration/out/fm27_database_table_types.json`.
2. **Verify FM27 top-level header / version constants**:
   - Prove exact FM27 values for `svvs` (`2700`), `version` (`3754` seen in `unsaved_current_rules.tmp` — verify in `editor.exe`!), `rule_group_version`, `EDvb`, `XSvC`, `EdBr`, and how `editor.exe` handles loading an XML/FMF with older `version` / `svvs`.
3. **Verify all 137 `property` 4CCs used in `世界0.3.8.xml`** (especially the 10 `tt=10` Nation 4CCs: `Ne10, Necf, Neu6, Neu7, Nfap, Nnfr, Nnsi, Nntp, Nrgi, Ntxr`):
   - Prove whether each 4CC belongs to the same table in FM27 (and check if any of those 10 Nation 4CCs moved to `national_team_container` in FM27!).
4. **Verify UID & `db_unique_id` rules in FM27**:
   - Prove how `db_unique_id` 64-bit `(uid << 32) | dbid` works on `ADDR`/`COPY` and modifications, and whether FM27 allows an `ADDR`-created Competition (`tt=25`, e.g. `2000341001..2000341019`) to share a numeric DBID with an existing FM27 `ACTUAL_PLAYER` (`tt=1`) — or if global UID collision causes issues and must be remapped to a clean FM27 free range (e.g. `2003000000+`).
5. **Verify `<list id="files">` (14 advanced rules files) & date/year migration**:
   - Audit all 14 rule files against FM27 `format.fmf` and `editor.exe` advanced rule parser.
   - Check how FM24 dates (`2023`, `2033`, `2026`, `2036`, `year=2022`, `base_year=2000`, `season_update_day`, contract start/expiry dates, person DOBs) should be handled for FM27 (note: FM27 starts in **2026**, +3 years after FM24's 2023 start! Clearly distinguish DOBs which should NOT be shifted vs contract dates / rule years where shifting or keeping matters — verify with `editor.exe` and official FM27 `sicomps/comps.dbc` / `basic comps.fmf`!).

### Objective 3: End-to-End FM24 → FM27 Migrator (`scripts/w4_04_fm24_to_fm27_migrator.py`) & Run on `世界0.3.8.xml`
Build a production-quality, general-purpose CLI tool `scripts/w4_04_fm24_to_fm27_migrator.py` that can migrate ANY FM24 `.xml` or `.fmf` (`afe.`) custom league to FM27, and run it on `世界0.3.8.xml` (read-only input!) producing outputs in `scratch/w4_04_user_migration/out/`:
1. **Comprehensive Entity Audit & Safe Migration**:
   - Remap any `database_table_type` IDs if FM27 shifted them (proven from Objective 2).
   - Handle **3 missing FM24 clubs**:
     - `2000337887`, `2000337888` (inspect what they were in FM24 `fm24_warehouse_v2.sqlite`, and safely prune no-op `Cdvi`/`Cndi` clears on nonexistent clubs).
     - **`2000339433` ("西北人")**: Inspect in FM24 warehouse & XML; since it's a core active league club renamed/configured by the user (`Cnam="西北人"`, city `43669`, stadium `24163`, rep `1500`, etc.) that disappeared from FM27 base DB, **automatically convert it into a newly created club via `ADDR`** (with a clean free FM27 UID if needed, updating all references across `db_changes` and `<list id="files">`) so the league does NOT lose a team!
   - Handle **4 missing FM24 competitions** (`2000340050, 2000340055, 2000340056, 2000340059`): inspect what they were in FM24 and safely prune no-op `ccti` clears (or report if referenced in rules).
   - Handle **227 missing FM24 people** (`tt=1`): inspect what changes were made to them (e.g., club transfers/clears vs active key roles), safely prune orphan edits targeting nonexistent FM27 people while logging every single one cleanly in the report!
   - Handle **8 created competition IDs (`2000341001..2000341019`) colliding with FM27 `basic_people`**: remap them cleanly (if needed per Objective 2 findings, or provide `--remap-global-collisions` default-on safe mode!) consistently across EVERY occurrence in `<list id="db_changes">`, `<list id="files">`, and `<record id="rule_group">` (both 32-bit `DBID` and 64-bit `large` `db_unique_id` / `competition` values!).
   - Upgrade top-level metadata (`svvs=2700`, `version=3754`, `rule_group_version` per FM27 proof, `db_changes` per-record `version=3754`) and handle FM24→FM27 date/contract/rule-year adjustments cleanly (with clear flags & documentation).
2. **Outputs to generate in `scratch/w4_04_user_migration/out/`**:
   - `世界0.3.8_fm27.xml` — Ready-to-import FM27 Editor standard `.xml` (well-formed, clean UTF-8, re-parsed and verified).
   - `世界0.3.8_fm27.fmf` — Ready-to-load FM27 `.fmf` (`afe.`) archive (if Objective 1 proves FM27 `afe.` header/encryption 100%; verify roundtrip decode back to identical AST!).
   - `世界0.3.8_migration_report.md` (concise Chinese report for the user) & `世界0.3.8_migration_report.json` (full machine-readable audit).
3. **Also update `scripts/w4_03_user_fmf_xml.py` or wire `w4_04_user_fmf_codec.py`** so `inspect-fmf`, `to-xml`, and `to-fmf` all work cleanly on real `.fmf` (`afe.`) and `.xml` files.

### Objective 4: Verification & Selftest
1. `py -V:3.12 -B scripts/w4_04_user_fmf_codec.py --selftest` must pass EXIT 0 (verifying `世界0.3.8.fmf`, `中国入欧洲.fmf`, `Editor 27\unsaved_current_rules.tmp` decode & roundtrip, plus XML ↔ binary conversion).
2. `py -V:3.12 -B scripts/w4_04_fm24_to_fm27_migrator.py --selftest` must pass EXIT 0 (verifying all migration transformations, zero dangling UIDs, zero global UID collisions, zero invalid 4CCs, and roundtrip of migrated XML & FMF).
3. Write `scratch/w4_04_user_migration/out/DONE.md` with exact command outputs, IDA addresses proven, all audit counts, and any remaining caveats (`L4 = 0` until the user opens it in FM27 Pre-Game Editor).

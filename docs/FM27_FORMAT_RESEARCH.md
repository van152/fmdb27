# FM27 format research: database evolution and localization codecs

This batch packages two offline, byte-backed research results without game assets, extracted databases, localization text, executable code, or private paths. The implementations fail closed on malformed structures and keep unknown fields opaque.

## Database container evolution

`scripts/w6_01_db_evolution.py` scans a bring-your-own database tree containing `<version>/<version>_fm/*.dat`. The observed version sequence is `2300`, `2330`, `2340`, `2400`, `2430`, `2600`, `2620`, and `2700`.

The research scan covered 65 top-level `.dat` instances and 3,682 FMF members. It distinguishes five container families:

| Family | Structural evidence |
|---|---|
| FMF | Embedded FMF v8 magic, relative TOC/base offsets, compressed directory tree, contiguous member frames |
| ZSTD1 | One or more closed Zstd frames, optionally separated by legacy compressed-size words |
| TADC | 8-byte `tadc` shell, seekable multi-frame Zstd payload, trailing skippable seek table |
| TAD | Raw uncompressed table bytes after the shell |
| SUMMARY | `tad.` shell with `FF FF FF FF 07` record separators |

The scanner records exact header prefixes, shell lengths, frame boundaries, member sizes, declared inner counts, and arithmetic stride candidates. It does not turn an exact division into a semantic record layout.

Three FM27 `2700` members also passed direct per-row checks:

| Member | Declared rows | stride | ordinal offset | trailing bytes |
|---|---:|---:|---:|---:|
| `server_db.dat:server_db/table_21.dat` | 52,406 | 181 | 170 | 10 |
| `client_db.dat:client_db/table_21.dat` | 52,406 | 38 | 27 | 10 |
| `client_db.dat:client_db/table_25.dat` | 8,084 | 127 | 116 | 10 |

For each member, every checked row contains its zero-based ordinal at the listed offset. This establishes those row widths for the scanned build; it does not establish the meaning of the other fields or prove that historical versions share the same layout.

## Localization containers

`scripts/w6_02_ltc_codec.py` implements offline LTF parsing, uncompressed LTC decode/encode, indexed multi-frame Zstd members, and LTP preload pairs.

The compiled `.ltc` v0x10 layout is:

```text
0x00  8B   magic 03 01 "ctl." 10 00
0x08  u32  data_size; index starts at 8 + data_size
0x0C  u32  flags
0x10  u32  name_len + UTF-8 language name
data   u32  version + contiguous records
record u8   nstr + nstr * (u32 byte_len + UTF-8 text)
index u32  count + count * (u32 id, u32 offset)
tail   repeated u16 table_count + table entries
```

The index is `[count][id][offset]`, not `[offset][id]`. The first record byte is the inline string count `nstr`, not an opaque flag. The id is `(tag << 28) | key_id`; the offset is relative to file offset 8 and may carry an uninterpreted high-bit flag. Index keys are non-decreasing and records are contiguous in index order.

Language members use 4096-byte plaintext Zstd frames followed by one skippable frame. Its payload stores per-frame compressed size, plaintext size, low 32 bits of the XXH64 content checksum, and a trailer. `pack_ltc` reproduces this framing and index format. Compression is semantically equivalent, not guaranteed byte-identical to the game's encoder.

Validation against five languages produced byte-exact `decode_ltc` → `encode_ltc` round trips. LTF neutral text aligned with English tag-1 entries for 197,829 of 197,912 common keys (99.958%); the remaining 83 differences were version drift, not format ambiguity.

## FM27 record-level structure

`scripts/w7_01_db2700_reader.py` builds on the T12 container scanner and adds record-level structural checks for the 13 `2700_fm` database files. Its real-data smoke pass reproduced:

- 13 top-level `.dat` files and 908 FMF members across the four FMF archives.
- The three fixed-stride ordinal tables from the previous section.
- The observed 44-byte player-history and 24-byte non-player-history offset grids.
- Non-decreasing, grid-aligned offset streams and the trailing history-index pair layout.
- Equal declared row counts between language table 21 and the stadium server/client tables, and between language table 25 and the competition client/server tables.

The reader distinguishes four evidence levels:

| Observation | Meaning in this repository |
|---|---|
| Inner header | Literal `tad.` magic, opaque version word, declared row count |
| Ordinal invariant | Every u32 at the specified row offset equals `0..row_count-1` |
| UID/name join | A language key and matching name bytes are found near one another |
| Opaque remainder | Any other word has no claimed type, name, or business meaning |

Candidate name rows are selected by strictly increasing keys in physical order. Nation table 9 is an explicit exception: its observed candidate stream contains two name-shaped records per declared row, so even-numbered candidates are selected while its one-to-one entity-row boundary remains unresolved.

## Localization token DSL

`scripts/w6_03_localization_tokens.py` counts three observed string forms:

```text
[%entity#slot[-modifier]]
{command}
<tag> ... </tag>
```

Brace commands are deliberately classified only by structural evidence:

| Classification | Evidence |
|---|---|
| `observed_engine_lexeme` | Appears in the cross-language set of short lexical forms such as `s`, `an`, `m`, `upper`, `lower`, and `lowercase` |
| `declension_table_key` | Its exact content appears among keys in that language's trailing `.ltc` declension tables |
| `unknown` | Neither structural rule applies; no grammatical meaning is invented |

The real-data smoke pass classified all 19,754 English brace tokens as observed lexemes. In Russian, its 351 trailing-table keys accounted for 12,670 of 18,525 brace tokens, with 5,734 observed lexemes and 121 unclassified occurrences. The classifier also counts entity types, modifiers, numeric and named slots, and angle markup. It explicitly reports that no conditional syntax is inferred from these counts.

## Explicit limits

- The high bit in an LTC offset is preserved but its semantics remain unknown.
- Grammar selector classifications remain inferred where no engine behavior was observed.
- T12 stride quotients are arithmetic candidates unless a separate per-row invariant was checked.
- The bounded people-name prefix scan is not a full people count and does not establish gender or field semantics.
- T17 establishes outer containers, selected name-row candidates, ordinal tables, UID-pair byte joins, and history offset grids; it does not close variable-width server table boundaries or basic-people attribute semantics.
- These tools do not provide live-editor or L4 validation.

## Offline use

```bash
py -V:3.12 -B scripts/w6_01_db_evolution.py --selftest
py -V:3.12 -B scripts/w6_02_ltc_codec.py --selftest
py -V:3.12 -B scripts/w6_03_localization_tokens.py --selftest
py -V:3.12 -B scripts/w7_01_db2700_reader.py --selftest

py -V:3.12 -B scripts/w6_01_db_evolution.py \
  --db-root <database-root> \
  --versions 2600 2620 2700 \
  --output .work/db_evolution

py -V:3.12 -B scripts/w7_01_db2700_reader.py --inspect \
  --db-dir <2700-fm-database-dir> \
  --output .work/db2700

py -V:3.12 -B scripts/w6_03_localization_tokens.py --ltc <uncompressed.ltc> --json
py -V:3.12 -B scripts/w6_03_localization_tokens.py --ltf <template.ltf> --json
```

The database root is the directory containing version folders, not an individual `2700_fm` folder. If `--db-root` is omitted, the scanner uses `FM27_DATABASE_ROOT` or derives the location from `FM27_GAME_DIR`. The record reader uses `--db-dir` or `FM27_DB_DIR`. These tools default their output under `.work`, and the database tools refuse to write inside the source database tree or a configured game directory.

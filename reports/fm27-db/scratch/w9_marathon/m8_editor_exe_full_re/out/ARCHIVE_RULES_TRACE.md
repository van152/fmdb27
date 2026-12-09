# M8 第3轮：summary/extra 与 comps.dbc 原生读写 / 校验器追踪

- PE: `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`
- SHA-256: `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`
- Atlas: `<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`

## 摘要 / extra 既有字节基线

`summary.dat`：32 bodies，opaque bytes=5204977；W2 reconstruction `see W2-05 result: SHA-256 equal, diff 0`。本任务未将 L1 字节闭合误称为语义已知。

- body offset `0x24`, length `1931`, family `table`
- body offset `0x7b4`, length `145640`, family `table`
- body offset `0x240a1`, length `193677`, family `table`
- body offset `0x53533`, length `193422`, family `chain`
- body offset `0x828c6`, length `188149`, family `table`
- body offset `0xb07c0`, length `159426`, family `chain`
- body offset `0xd7687`, length `51`, family `chain`
- body offset `0xd76bf`, length `23`, family `chain`
- body offset `0xd76db`, length `23742`, family `chain`
- body offset `0xdd39e`, length `289`, family `chain`
- body offset `0xdd4c4`, length `9`, family `chain`
- body offset `0xdd4d2`, length `440891`, family `table`
- body offset `0x148f12`, length `208954`, family `chain`
- body offset `0x17bf51`, length `36864`, family `table`
- body offset `0x184f56`, length `103`, family `chain`
- body offset `0x184fc2`, length `526003`, family `table`
- body offset `0x20567a`, length `44`, family `table`
- body offset `0x2056ab`, length `2639`, family `table`
- body offset `0x2060ff`, length `22627`, family `named_multi`
- body offset `0x20b967`, length `14969`, family `named_multi`
- body offset `0x20f3e5`, length `43`, family `named_single`
- body offset `0x20f415`, length `240190`, family `named_multi`
- body offset `0x249e58`, length `488581`, family `table`
- body offset `0x2c12e2`, length `359807`, family `chain`
- body offset `0x319066`, length `683197`, family `table`
- body offset `0x3bfd28`, length `234826`, family `chain`
- body offset `0x3f9277`, length `112`, family `named_single`
- body offset `0x3f92ec`, length `560291`, family `named_multi`
- body offset `0x481f94`, length `863385`, family `table`
- body offset `0x554c32`, length `1003`, family `chain`
- body offset `0x555022`, length `33642`, family `chain`
- body offset `0x55d391`, length `59681`, family `chain`

Extra members（W7 inventory）：
- `server/simple_vars`: 66669 B, SHA-256 `16f44f00f4c48e3c539f75f53c9b5017747477d3def4482ccd08f332c446dc44`; `parsed by W2-04; see parser result/output; opaque values retained where not named`
- `server/table_extra_3`: 43356551 B, SHA-256 `221e7895834e439cc3031c06950a46af27dc909943382c60325681b6abc77a44`; `parsed by W2-04; see parser result/output; opaque values retained where not named`
- `server/table_extra_9`: 267948 B, SHA-256 `bf15ea42527a2fdb3a64c7a04f86e166e2182b04c5fbef90e14dc1d1f86c8d44`; `parsed by W2-04; see parser result/output; opaque values retained where not named`
- `client/simple_vars`: 44 B, SHA-256 `a8d0a1e2ec409252071a1ced0596383dbb7ddd05a34810ad16a498ab741ccfb5`; `parsed by W2-04; see parser result/output; opaque values retained where not named`
- `client/table_extra_3`: 17205714 B, SHA-256 `91697fa54c39bc94dc4dc2421afd83058b499b8e2853afd88e323e1bb552f859`; `parsed by W2-04; see parser result/output; opaque values retained where not named`
- `client/table_extra_9`: 229037 B, SHA-256 `fcd4725415fba38d3d3044506d2ba06c57fdfe1cd79924d9e9c13b913d73b096`; `parsed by W2-04; see parser result/output; opaque values retained where not named`

## Summary 原生类 / 函数

- vftable `0x141d25918` `.?AVDATABASE_SUMMARY@db@@`: 1 slot(s): 0x140c86880
- vftable `0x141b36590` `.?AV?$MANUAL_SINGLETON@VDATABASE_SUMMARY@db@@@sicore@@`: 1 slot(s): 0x1400921d0
- `summary_registration`: `0x140c8fbf0`–`0x140c8fcec`; 41 instructions; string refs=[{'site_va': '0x140c8fbfc', 'target_va': '0x141b237b8', 'text': '.dbc'}, {'site_va': '0x140c8fc0f', 'target_va': '0x141b237bd', 'text': '.dbs'}, {'site_va': '0x140c8fc22', 'target_va': '0x141b237c2', 'text': '.dat'}, {'site_va': '0x140c8fc2e', 'target_va': '0x141d258f0', 'text': 'fm_db_summary'}, {'site_va': '0x140c8fc72', 'target_va': '0x141d258fe', 'text': 'fmt_db_summary'}]
- `summary_expected_position_consumer`: `0x140c86f80`–`0x140c870bf`; 94 instructions; string refs=[{'site_va': '0x140c87036', 'target_va': '0x141d259c9', 'text': 'ENABLE_FAKE_NATIONAL_TEAM_FOR_COMP'}, {'site_va': '0x140c87077', 'target_va': '0x141d259ec', 'text': 'DB_SUMMARY_EXPECTED_POSITION'}]
- `database_summary_ctor`: `0x140c80d70`–`0x140c80e28`; 39 instructions; string refs=[]
- `database_summary_dtor`: `0x140c86880`–`0x140c868ab`; 16 instructions; string refs=[]

The RTTI class vftable has one recorded slot, which is destructor-like; the strings associate summary metadata/expected-position handling, but this atlas evidence does not map a specific summary.dat body index/opaque byte range to a read/write method.

## comps.dbc rule loader / checks

- `comps_folder_validator`: `0x1400442a0`–`0x1400443ff`; 81 instructions; exact string refs=[('0x1400442cd', "Select a 'sicomps' folder containing comps.dbc"), ('0x14004433b', 'Create Comps DBC')]
- `comps_version_check_and_load`: `0x1401123b0`–`0x140112b88`; 446 instructions; exact string refs=[('0x14011292c', "File [%string#1] doesn't match with stored version in comps.dbc, using the xml file version for now"), ('0x14011296a', 'Error loading xml file')]
- `legacy_rules_import`: `0x1401112b0`–`0x140111c08`; 547 instructions; exact string refs=[('0x1401117da', 'Imported old format rules into Advanced Settings'), ('0x140111803', 'Load Rules'), ('0x140111bc3', 'merged_data')]

The folder-selection path references the exact comps.dbc error and Create Comps DBC labels; the 0x1401123B0 routine references the stored-version mismatch warning and dispatches rule/member/file helpers. It is a file/rules load-validation path. Full parse semantics of all rule payloads are not established by these functions alone.

## Generic binary reader/writer vtables

### `%MemoryReader@bx@@`
- `0x141b854a8` `.?AVMemoryReader@bx@@`: slot0=0x1403b1870 (12 instructions), slot1=0x1403b18a0 (56 instructions)
- `0x141b854c8` `.?AVMemoryReader@bx@@`: slot0=0x1403b1960 (13 instructions)
### `%StaticMemoryBlockWriter@bx@@`
- `0x141b7c058` `.?AVStaticMemoryBlockWriter@bx@@`: slot0=0x1403b0fe0 (12 instructions), slot1=0x1403b1010 (79 instructions)
- `0x141b7c078` `.?AVStaticMemoryBlockWriter@bx@@`: slot0=0x1403b1110 (13 instructions)
### `%STREAMED_STRING_READER_IMPLEMENTATION@D%`
- `0x141d25118` `.?AV?$STREAMED_STRING_READER_IMPLEMENTATION@D@sicore@@`: slot0=0x140c7bb90 (24 instructions), slot1=0x140c7bbe0 (176 instructions), slot2=0x140c7be50 (105 instructions), slot3=0x140c7c010 (109 instructions), slot4=0x140c7c190 (95 instructions)
### `%STREAMED_STRING_READER_IMPLEMENTATION@_S%`
- `0x141d25248` `.?AV?$STREAMED_STRING_READER_IMPLEMENTATION@_S@sicore@@`: slot0=0x140c7c340 (24 instructions), slot1=0x140c7c390 (117 instructions), slot2=0x140c7c520 (186 instructions), slot3=0x140c7c820 (24 instructions), slot4=0x140c7c880 (103 instructions)
### `%STREAMED_STRING_WRITER_IMPLEMENTATION@D%`
- `0x141d5fb78` `.?AV?$STREAMED_STRING_WRITER_IMPLEMENTATION@D@sicore@@`: slot0=0x1410b1640 (71 instructions), slot1=0x1410b17b0 (48 instructions), slot2=0x1410b1890 (60 instructions), slot3=0x1410b19a0 (10 instructions)
### `%STREAMED_STRING_WRITER_IMPLEMENTATION@_S%`
- `0x141d5fc08` `.?AV?$STREAMED_STRING_WRITER_IMPLEMENTATION@_S@sicore@@`: slot0=0x1410b19c0 (71 instructions), slot1=0x1410b1b30 (50 instructions), slot2=0x1410b1c10 (63 instructions), slot3=0x1410b1d20 (10 instructions)
### `%FileWriterImpl@bx@@`
- `0x141b9d198` `.?AVFileWriterImpl@bx@@`: slot0=0x140446f40 (31 instructions), slot1=0x140446fb0 (60 instructions)
- `0x141b9d1b8` `.?AVFileWriterImpl@bx@@`: slot0=0x140447090 (32 instructions), slot1=0x140447110 (14 instructions)
- `0x141b9d1d8` `.?AVFileWriterImpl@bx@@`: slot0=0x140447140 (32 instructions), slot1=0x1404471c0 (47 instructions)
- `0x141b9d1f8` `.?AVFileWriterImpl@bx@@`: slot0=0x140447260 (32 instructions), slot1=0x1404472e0 (9 instructions)

## Chain completeness / honest boundary

- The reader/writer vtables are proven RTTI types and their slots are exact Exception Directory function starts. No direct file-name literal exists for summary_db.dat/server_extra_db.dat/client_extra_db.dat in the atlas.
- No indexed direct-call edge from a named archive-specific entry point to these generic slot functions establishes that a particular target file uses that exact implementation. Indirect virtual calls require object/data-flow or runtime evidence.
- O2 refers to summary.dat (not summary_db.dat), plus extra members table_extra_3 and table_extra_9; recovered archive header/body offsets and W2 byte closure are context only, not semantic decoding.
- No FMF/archive write was performed; no editor process launched; L4=0.

All full instruction bodies, bytes, references and direct callers are in `archive_rules_trace.json`; the SQLite atlas was opened read-only. RTTI/vftable identity proves function ownership by ABI table, not which archive is passed at runtime. The specific opaque summary body/member-to-native-reader mapping remains held until an archive-specific caller/data-flow chain is proven.

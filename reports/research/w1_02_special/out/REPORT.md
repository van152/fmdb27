# w1_02 — FM27 全部非编号特殊成员与 summary.dat 零误差解码

- 成员数 **30**，字节精确闭合 **24/30**
- 归档：FM27 12B 文件头 (`03 01 74 61 64 2e a0 0f` + 额外 4B) + FMF 目录，`data_base + offset` 定位、
  `packed_size` 界定、`size` 选帧；`summary.dat` 为独立 tad 文件直接读取。
- 脚本：`scripts/w1_02_special_members.py`（`--help` / `--selftest` / `--build`，退出码 0/1/2）

## 闭合汇总表

| 成员 | 侧 | 载荷字节 | 申明字节 | 行/记录 | 布局 | 头 (B) | 行宽 (B) | 尾 (B) | 差值 diff | 闭合 |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| `name_table_0` | `server` | 3,859,992 | 3,859,992 | 321,665 | 12B 定长 | 12B | 12 | 0B | 0 | ✅ |
| `name_table_1` | `server` | 7,739,484 | 7,739,484 | 644,956 | 12B 定长 | 12B | 12 | 0B | 0 | ✅ |
| `name_table_2` | `server` | 1,158,600 | 1,158,600 | 96,549 | 12B 定长 | 12B | 12 | 0B | 0 | ✅ |
| `name_table_extra_0` | `server` | 4,998,189 | 4,998,189 | 321,665 | variable_stride | 12B | — | 0B | 0 | ✅ |
| `name_table_extra_1` | `server` | 10,379,019 | 10,379,019 | 644,956 | variable_stride | 12B | — | 0B | 0 | ✅ |
| `name_table_extra_2` | `server` | 1,849,984 | 1,849,984 | 96,549 | variable_stride | 12B | — | 0B | 0 | ✅ |
| `common_name_links` | `server` | 54,362 | 54,362 | 5,435 | 10B 定长 | 12B | 10 | 0B | 0 | ✅ |
| `club_links` | `server` | 629,060 | 629,060 | 13,384 | 47B 定长 | 12B | 47 | 0B | 0 | ✅ |
| `simple_vars` | `server` | 66,669 | 66,669 | 24,255 | variable_stride | 34B | — | 19B | 19 | ❌ |
| `potential_targets` | `server` | 12 | 12 | 0 | empty | 12B | — | 0B | 0 | ✅ |
| `non_player_bans` | `server` | 12 | 12 | 0 | empty | 12B | — | 0B | 0 | ✅ |
| `manager_player_preferences` | `server` | 408 | 408 | 18 | 22B 定长 | 12B | 22 | 0B | 0 | ✅ |
| `table_for_old_save_23` | `server` | 4,054 | 4,054 | 288 | 14B 定长 | 15B | 14 | 7B | 0 | ✅ |
| `table_for_old_save_25` | `server` | 1,612,496 | 1,612,496 | 8,084 | variable_stride | 12B | — | 9B | 0 | ✅ |
| `fantasy_draft_future_regens` | `server` | 5,654 | 5,654 | 40 | variable_stride | 12B | — | 31B | 0 | ✅ |
| `table_extra_3` | `server` | 43,356,551 | 43,356,551 | 100,432 | variable_stride (best-effort probe) | 12B | — | 43356539B | 43,356,539 | ❌ |
| `table_extra_9` | `server` | 267,948 | 267,948 | 502 | variable_stride (best-effort probe) | 12B | — | 267936B | 267,936 | ❌ |
| `table_extra_24` | `server` | 8,276,272 | 8,276,272 | 100,930 | 82B 定长 | 12B | 82 | 0B | 0 | ✅ |
| `name_table_0` | `client` | 3,859,992 | 3,859,992 | 321,665 | 12B 定长 | 12B | 12 | 0B | 0 | ✅ |
| `name_table_1` | `client` | 7,739,484 | 7,739,484 | 644,956 | 12B 定长 | 12B | 12 | 0B | 0 | ✅ |
| `name_table_2` | `client` | 1,158,600 | 1,158,600 | 96,549 | 12B 定长 | 12B | 12 | 0B | 0 | ✅ |
| `name_table_extra_0` | `client` | 4,998,189 | 4,998,189 | 321,665 | variable_stride | 12B | — | 0B | 0 | ✅ |
| `name_table_extra_1` | `client` | 10,379,019 | 10,379,019 | 644,956 | variable_stride | 12B | — | 0B | 0 | ✅ |
| `name_table_extra_2` | `client` | 1,849,984 | 1,849,984 | 96,549 | variable_stride | 12B | — | 0B | 0 | ✅ |
| `simple_vars` | `client` | 44 | 44 | 0 | variable_stride | 34B | — | 10B | 10 | ❌ |
| `table_for_old_save_23` | `client` | 4,054 | 4,054 | 288 | 14B 定长 | 15B | 14 | 7B | 0 | ✅ |
| `table_for_old_save_25` | `client` | 994,354 | 994,354 | 8,084 | variable_stride | 12B | — | 9B | 0 | ✅ |
| `table_extra_3` | `client` | 17,205,714 | 17,205,714 | 100,432 | variable_stride (best-effort probe) | 12B | — | 17205702B | 17,205,702 | ❌ |
| `table_extra_9` | `client` | 229,037 | 229,037 | 502 | variable_stride (best-effort probe) | 12B | — | 229025B | 229,025 | ❌ |
| `summary` | `standalone` | 5,717,172 | 5,717,172 | 32 | separator_framed | 36B | — | 32765B | 0 | ✅ |

## 逐成员格式与样本

### `name_table_0.dat` (`server`)

- 来源：server_db.dat (FMF member name_table_0.dat)；载荷 3,859,992 B；申明 3,859,992 B；匹配 是；SHA-256 `e69ebbab2574e1c3…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 81 e8 04 00`
- 结构：12 B 定长行 × 321,665
  - `+0` u16 `meta_a` — unresolved
  - `+2` u32 `string_ordinal` — row index == name_table_extra_<pool> uid
  - `+6` u16 `meta_c` — unresolved
  - `+8` u16 `meta_d` — unresolved
  - `+10` u16 `meta_e` — unresolved flag word
- 闭合：`12 + 321665*12 = 3859992` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "meta_b_distinct": 321665, "meta_d_distinct": 71, "meta_c_max": 5208}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "meta_a": 65535,
  "string_ordinal": 0,
  "meta_c": 122,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 1,
  "meta_a": 65535,
  "string_ordinal": 1,
  "meta_c": 123,
  "meta_d": 1,
  "meta_e": 0,
  "meta_e_hex": "0x0000"
 },
 {
  "row": 2,
  "meta_a": 65535,
  "string_ordinal": 2,
  "meta_c": 123,
  "meta_d": 1,
  "meta_e": 1792,
  "meta_e_hex": "0x0700"
 },
 {
  "row": 3,
  "meta_a": 65535,
  "string_ordinal": 3,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 1280,
  "meta_e_hex": "0x0500"
 },
 {
  "row": 4,
  "meta_a": 65535,
  "string_ordinal": 4,
  "meta_c": 125,
  "meta_d": 2,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 }
]
```

### `name_table_1.dat` (`server`)

- 来源：server_db.dat (FMF member name_table_1.dat)；载荷 7,739,484 B；申明 7,739,484 B；匹配 是；SHA-256 `f5aafd406e68ae89…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 5c d7 09 00`
- 结构：12 B 定长行 × 644,956
  - `+0` u16 `meta_a` — unresolved
  - `+2` u32 `string_ordinal` — row index == name_table_extra_<pool> uid
  - `+6` u16 `meta_c` — unresolved
  - `+8` u16 `meta_d` — unresolved
  - `+10` u16 `meta_e` — unresolved flag word
- 闭合：`12 + 644956*12 = 7739484` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "meta_b_distinct": 644956, "meta_d_distinct": 68, "meta_c_max": 2031}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "meta_a": 65535,
  "string_ordinal": 0,
  "meta_c": 122,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 1,
  "meta_a": 65535,
  "string_ordinal": 1,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 2,
  "meta_a": 65535,
  "string_ordinal": 2,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 3,
  "meta_a": 65535,
  "string_ordinal": 3,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 4,
  "meta_a": 65535,
  "string_ordinal": 4,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 }
]
```

### `name_table_2.dat` (`server`)

- 来源：server_db.dat (FMF member name_table_2.dat)；载荷 1,158,600 B；申明 1,158,600 B；匹配 是；SHA-256 `d28de487adb8f5a3…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 25 79 01 00`
- 结构：12 B 定长行 × 96,549
  - `+0` u16 `meta_a` — unresolved
  - `+2` u32 `string_ordinal` — row index == name_table_extra_<pool> uid
  - `+6` u16 `meta_c` — unresolved
  - `+8` u16 `meta_d` — unresolved
  - `+10` u16 `meta_e` — unresolved flag word
- 闭合：`12 + 96549*12 = 1158600` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "meta_b_distinct": 96549, "meta_d_distinct": 10, "meta_c_max": 292}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "meta_a": 65535,
  "string_ordinal": 0,
  "meta_c": 93,
  "meta_d": 1,
  "meta_e": 65280,
  "meta_e_hex": "0xff00"
 },
 {
  "row": 1,
  "meta_a": 65535,
  "string_ordinal": 1,
  "meta_c": 96,
  "meta_d": 1,
  "meta_e": 65280,
  "meta_e_hex": "0xff00"
 },
 {
  "row": 2,
  "meta_a": 65535,
  "string_ordinal": 2,
  "meta_c": 100,
  "meta_d": 15,
  "meta_e": 65408,
  "meta_e_hex": "0xff80"
 },
 {
  "row": 3,
  "meta_a": 65535,
  "string_ordinal": 3,
  "meta_c": 100,
  "meta_d": 10,
  "meta_e": 65408,
  "meta_e_hex": "0xff80"
 },
 {
  "row": 4,
  "meta_a": 65535,
  "string_ordinal": 4,
  "meta_c": 100,
  "meta_d": 10,
  "meta_e": 65408,
  "meta_e_hex": "0xff80"
 }
]
```

### `name_table_extra_0.dat` (`server`)

- 来源：server_db.dat (FMF member name_table_extra_0.dat)；载荷 4,998,189 B；申明 4,998,189 B；匹配 是；SHA-256 `e7d035b801567951…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 81 e8 04 00`
- 结构：variable_stride，321,665 条记录
  - `+0` u32 `string_uid` — pool-local zero-based ordinal, 1:1 with name_table_<pool> row index
  - `+4` u32 `byte_len`
  - `+8` utf8 `text`
- 闭合：`12 + sum(8+len) = 4998189` → 差值 diff 0 B
- 事实：`{"uid_equals_row_index": true, "max_byte_len": 31, "ascii_only_rows": 294936}`

前 5 条解码样本：

```json
[
 {
  "uid": 0,
  "byte_len": 8,
  "text": "Oldřich"
 },
 {
  "uid": 1,
  "byte_len": 4,
  "text": "Miko"
 },
 {
  "uid": 2,
  "byte_len": 5,
  "text": "Lucas"
 },
 {
  "uid": 3,
  "byte_len": 10,
  "text": "Muhd Sobri"
 },
 {
  "uid": 4,
  "byte_len": 6,
  "text": "Helmut"
 }
]
```

### `name_table_extra_1.dat` (`server`)

- 来源：server_db.dat (FMF member name_table_extra_1.dat)；载荷 10,379,019 B；申明 10,379,019 B；匹配 是；SHA-256 `4d416e15e039b352…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 5c d7 09 00`
- 结构：variable_stride，644,956 条记录
  - `+0` u32 `string_uid` — pool-local zero-based ordinal, 1:1 with name_table_<pool> row index
  - `+4` u32 `byte_len`
  - `+8` utf8 `text`
- 闭合：`12 + sum(8+len) = 10379019` → 差值 diff 0 B
- 事实：`{"uid_equals_row_index": true, "max_byte_len": 44, "ascii_only_rows": 559819}`

前 5 条解码样本：

```json
[
 {
  "uid": 0,
  "byte_len": 8,
  "text": "Nejedlý"
 },
 {
  "uid": 1,
  "byte_len": 6,
  "text": "Haller"
 },
 {
  "uid": 2,
  "byte_len": 6,
  "text": "Walter"
 },
 {
  "uid": 3,
  "byte_len": 7,
  "text": "Morlock"
 },
 {
  "uid": 4,
  "byte_len": 4,
  "text": "Rahn"
 }
]
```

### `name_table_extra_2.dat` (`server`)

- 来源：server_db.dat (FMF member name_table_extra_2.dat)；载荷 1,849,984 B；申明 1,849,984 B；匹配 是；SHA-256 `efb8a4e8385f8dbd…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 25 79 01 00`
- 结构：variable_stride，96,549 条记录
  - `+0` u32 `string_uid` — pool-local zero-based ordinal, 1:1 with name_table_<pool> row index
  - `+4` u32 `byte_len`
  - `+8` utf8 `text`
- 闭合：`12 + sum(8+len) = 1849984` → 差值 diff 0 B
- 事实：`{"uid_equals_row_index": true, "max_byte_len": 36, "ascii_only_rows": 84561}`

前 5 条解码样本：

```json
[
 {
  "uid": 0,
  "byte_len": 10,
  "text": "Stiven Rua"
 },
 {
  "uid": 1,
  "byte_len": 9,
  "text": "Tre' Ming"
 },
 {
  "uid": 2,
  "byte_len": 7,
  "text": "Juanito"
 },
 {
  "uid": 3,
  "byte_len": 5,
  "text": "Cundo"
 },
 {
  "uid": 4,
  "byte_len": 5,
  "text": "Villo"
 }
]
```

### `common_name_links.dat` (`server`)

- 来源：server_db.dat (FMF member common_name_links.dat)；载荷 54,362 B；申明 54,362 B；匹配 是；SHA-256 `a1deed79b016c0c1…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 3b 15 00 00`
- 结构：10 B 定长行 × 5,435
  - `+0` u32 `name_ordinal` — ordinal into the three name pools; 0xFFFFFFFF = no name
  - `+4` u8 `flag` — 0/1
  - `+5` u8 `opaque_b5` — unresolved
  - `+6` u16 `nation` — nation code
  - `+8` u16 `lang_x256` — language code << 8
- 闭合：`12 + 5435*10 = 54362` → 差值 diff 0 B
- 事实：`{"sentinel_rows": 281, "flag_distinct": [0, 1], "nation_max": 373, "nation_distinct": 39, "lang_distinct": 42}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "name_ordinal": 198489,
  "is_sentinel": false,
  "flag": 1,
  "opaque_b5": 113,
  "nation": 210,
  "lang_code": 10
 },
 {
  "row": 1,
  "name_ordinal": 394731,
  "is_sentinel": false,
  "flag": 0,
  "opaque_b5": 197,
  "nation": 208,
  "lang_code": 10
 },
 {
  "row": 2,
  "name_ordinal": 375923,
  "is_sentinel": false,
  "flag": 0,
  "opaque_b5": 55,
  "nation": 210,
  "lang_code": 10
 },
 {
  "row": 3,
  "name_ordinal": 184194,
  "is_sentinel": false,
  "flag": 1,
  "opaque_b5": 241,
  "nation": 208,
  "lang_code": 10
 },
 {
  "row": 4,
  "name_ordinal": 397264,
  "is_sentinel": false,
  "flag": 0,
  "opaque_b5": 214,
  "nation": 210,
  "lang_code": 10
 }
]
```

### `club_links.dat` (`server`)

- 来源：server_db.dat (FMF member club_links.dat)；载荷 629,060 B；申明 629,060 B；匹配 是；SHA-256 `098c64f3e4c21d59…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 48 34 00 00`
- 结构：47 B 定长行 × 13,384
  - `+0` u32 `club_uid` — club identity
  - `+4` bytes `opaque_a`
  - `+9` u32 `linked_uid` — linked club identity
  - `+13` bytes `wire_subobject` — fixed-shape wire sub-object
- 闭合：`12 + 13384*47 = 629060` → 差值 diff 0 B
- 事实：`{"club_uid_max": 99935, "linked_uid_max": 100397, "constant_byte_positions": 23}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "club_uid": 1270,
  "linked_uid": 11292,
  "mid_bytes": "04 e2 81 80 04",
  "tail_prefix": "01 00 6c 07 01 00 6c 07"
 },
 {
  "row": 1,
  "club_uid": 1250,
  "linked_uid": 11308,
  "mid_bytes": "04 e2 c7 89 01",
  "tail_prefix": "b6 00 aa 07 01 00 6c 07"
 },
 {
  "row": 2,
  "club_uid": 1251,
  "linked_uid": 15909,
  "mid_bytes": "04 e2 81 80 00",
  "tail_prefix": "01 00 6c 07 01 00 6c 07"
 },
 {
  "row": 3,
  "club_uid": 1405,
  "linked_uid": 3712,
  "mid_bytes": "03 6c 06 00 00",
  "tail_prefix": "01 00 6c 07 01 00 6c 07"
 },
 {
  "row": 4,
  "club_uid": 9612,
  "linked_uid": 11177,
  "mid_bytes": "10 00 00 00 00",
  "tail_prefix": "01 00 6c 07 01 00 6c 07"
 }
]
```

### `simple_vars.dat` (`server`)

- 来源：server_db.dat (FMF member simple_vars.dat)；载荷 66,669 B；申明 66,669 B；匹配 是；SHA-256 `16f44f00f4c48e3c…`
- 头（34 B）：`03 01 74 61 64 2e a0 0f 00 00 08 00 00 00 a9 0e 09 00 04 00 00 00 32 37 30 30 1f 37 ea 07 79 46 08 00`
- 结构：variable_stride，24,255 条记录
  - `+0` u8 `key` — opaque variable id
  - `+1` u8 `len`
  - `+2` bytes `value`
- footer（19 B）：`14 c4 11 12 13 14 14 c6 12 13 14 14 14 c7 13 14 14 14 14`
- 说明：(u8 key, u8 len, value) 文法在文件末尾处断点，余下尾巴未能按此语法闭合
- 闭合：`34 + sum(2+len) = 66650` → 差值 diff 19 B
- 事实：`{"distinct_keys": 156}`

前 5 条解码样本：

```json
[
 {
  "record": 0,
  "offset": 34,
  "key": 0,
  "len": 126,
  "value_hex": "4a 4c 24 3a 00 00 ea 07 38 03 01 00 6c 07 00 00"
 },
 {
  "record": 1,
  "offset": 162,
  "key": 0,
  "len": 0,
  "value_hex": ""
 },
 {
  "record": 2,
  "offset": 164,
  "key": 0,
  "len": 0,
  "value_hex": ""
 },
 {
  "record": 3,
  "offset": 166,
  "key": 0,
  "len": 0,
  "value_hex": ""
 },
 {
  "record": 4,
  "offset": 168,
  "key": 3,
  "len": 7,
  "value_hex": "00 04 00 03 02 00 00"
 }
]
```

### `potential_targets.dat` (`server`)

- 来源：server_db.dat (FMF member potential_targets.dat)；载荷 12 B；申明 12 B；匹配 是；SHA-256 `4316165709ed3d40…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 00 00 00 00`
- 结构：empty，0 条记录
- 闭合：`12 (0 rows)` → 差值 diff 0 B
- 事实：`{"row_count": 0}`

前 5 条解码样本：

```json
[]
```

### `non_player_bans.dat` (`server`)

- 来源：server_db.dat (FMF member non_player_bans.dat)；载荷 12 B；申明 12 B；匹配 是；SHA-256 `4316165709ed3d40…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 00 00 00 00`
- 结构：empty，0 条记录
- 闭合：`12 (0 rows)` → 差值 diff 0 B
- 事实：`{"row_count": 0}`

前 5 条解码样本：

```json
[]
```

### `manager_player_preferences.dat` (`server`)

- 来源：server_db.dat (FMF member manager_player_preferences.dat)；载荷 408 B；申明 408 B；匹配 是；SHA-256 `bf4049ccd7b5e979…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 12 00 00 00`
- 结构：22 B 定长行 × 18
  - `+0` u32 `f1` — unresolved
  - `+4` u32 `marker` — constant marker
  - `+8` u32 `f3` — unresolved
  - `+12` u32 `f4` — unresolved
  - `+16` u32 `f5` — unresolved
  - `+20` u16 `f6` — unresolved
- 闭合：`12 + 18*22 = 408` → 差值 diff 0 B
- 事实：`{"f1_distinct_sample": 2}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "f1_u32": 387,
  "marker": "0x07eb0130",
  "f3_u32": 450263,
  "f4_u32": 38264,
  "f5_u32": 128,
  "f6_u16": 155
 },
 {
  "row": 1,
  "f1_u32": 387,
  "marker": "0x07eb0130",
  "f3_u32": 134928,
  "f4_u32": 38264,
  "f5_u32": 4096,
  "f6_u16": 155
 },
 {
  "row": 2,
  "f1_u32": 387,
  "marker": "0x07eb0130",
  "f3_u32": 450263,
  "f4_u32": 38264,
  "f5_u32": 1024,
  "f6_u16": 155
 },
 {
  "row": 3,
  "f1_u32": 438,
  "marker": "0x07eb0130",
  "f3_u32": 404400,
  "f4_u32": 39244,
  "f5_u32": 4096,
  "f6_u16": 137
 },
 {
  "row": 4,
  "f1_u32": 438,
  "marker": "0x07eb0130",
  "f3_u32": 404400,
  "f4_u32": 39244,
  "f5_u32": 8192,
  "f6_u16": 135
 }
]
```

### `table_for_old_save_23.dat` (`server`)

- 来源：server_db.dat (FMF member table_for_old_save_23.dat)；载荷 4,054 B；申明 4,054 B；匹配 是；SHA-256 `be8b36294be6ab9e…`
- 头（15 B）：`03 01 74 61 64 2e a0 0f 20 01 00 00 00 00 00`
- 结构：14 B 定长行 × 288
  - `+0` u32 `ordinal` — equals row index
  - `+4` u32 `uid_a`
  - `+8` u32 `uid_b` — always == uid_a
  - `+12` u16 `flag` — always 0
- footer（7 B）：`00 00 01 73 07 3e 77`
- 闭合：`15 + 288*14 + 7 = 4054` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "rows_with_equal_uids": 288, "rows_with_zero_flag": 288}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "ordinal": 0,
  "uid_a": 1,
  "uid_b": 1,
  "flag": 0
 },
 {
  "row": 1,
  "ordinal": 1,
  "uid_a": 2,
  "uid_b": 2,
  "flag": 0
 },
 {
  "row": 2,
  "ordinal": 2,
  "uid_a": 3,
  "uid_b": 3,
  "flag": 0
 },
 {
  "row": 3,
  "ordinal": 3,
  "uid_a": 4,
  "uid_b": 4,
  "flag": 0
 },
 {
  "row": 4,
  "ordinal": 4,
  "uid_a": 5,
  "uid_b": 5,
  "flag": 0
 }
]
```

### `table_for_old_save_25.dat` (`server`)

- 来源：server_db.dat (FMF member table_for_old_save_25.dat)；载荷 1,612,496 B；申明 1,612,496 B；匹配 是；SHA-256 `4de2de77849fd9f0…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 94 1f 00 00`
- 结构：variable_stride，8,084 条记录
  - `+0` bytes `body`
  - `+row_len-12` u32 `ordinal` — equals row index (row-frame witness)
  - `+row_len-8` u32 `uid_a`
  - `+row_len-4` u32 `uid_b` — always == uid_a
- footer（9 B）：`00 00 00 00 01 cc 96 3e 77`
- 闭合：`12 + sum(rowlen) + 9 = 1612496` → 差值 diff 0 B
- 事实：`{"unique_dp_path": true, "missing_ordinals": [], "row_len_min": 97, "row_len_max": 1644}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "start": 12,
  "byte_len": 97,
  "identity_offset": 97,
  "ordinal": 0,
  "uid_a": 4294967295,
  "uid_b": 4294967295
 },
 {
  "row": 1,
  "start": 109,
  "byte_len": 1644,
  "identity_offset": 1741,
  "ordinal": 1,
  "uid_a": 2,
  "uid_b": 2
 },
 {
  "row": 2,
  "start": 1753,
  "byte_len": 455,
  "identity_offset": 2196,
  "ordinal": 2,
  "uid_a": 3,
  "uid_b": 3
 },
 {
  "row": 3,
  "start": 2208,
  "byte_len": 455,
  "identity_offset": 2651,
  "ordinal": 3,
  "uid_a": 4,
  "uid_b": 4
 },
 {
  "row": 4,
  "start": 2663,
  "byte_len": 759,
  "identity_offset": 3410,
  "ordinal": 4,
  "uid_a": 6,
  "uid_b": 6
 }
]
```

### `fantasy_draft_future_regens.dat` (`server`)

- 来源：server_db.dat (FMF member fantasy_draft_future_regens.dat)；载荷 5,654 B；申明 5,654 B；匹配 是；SHA-256 `d57319df900c97ae…`
- 头（12 B）：`03 01 74 61 64 2e a9 0e 28 00 00 00`
- 结构：variable_stride，40 条记录
  - `+0` bytes `body` — u32 长度前缀 + utf8 名称等字段
  - `+row_len-4` bytes `terminator`
- footer（31 B）：`10 ff ff 07 01 06 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ff ff ff ff 9b 05 00 00 01 00 00`
- 闭合：`12 + sum(rowlen) [5611] + 31 = 5654` → 差值 diff 0 B
- 事实：`{"header_count": 40, "markers_found": 40, "rows_derived": 40, "tail_len": 31}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "start": 12,
  "byte_len": 99,
  "hex_head": "05 08 00 00 00 4b 75 64 73 6b 20 46 43 0d 00 00 00 4b 75 64 73 6b 20 53"
 },
 {
  "row": 1,
  "start": 111,
  "byte_len": 143,
  "hex_head": "10 ff ff 0d 03 0e 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ff ff ff ff"
 },
 {
  "row": 2,
  "start": 254,
  "byte_len": 145,
  "hex_head": "10 ff ff 07 01 07 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ff ff ff ff"
 },
 {
  "row": 3,
  "start": 399,
  "byte_len": 139,
  "hex_head": "10 ff ff 07 03 14 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ff ff ff ff"
 },
 {
  "row": 4,
  "start": 538,
  "byte_len": 140,
  "hex_head": "10 ff ff 0d 01 07 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ff ff ff ff"
 }
]
```

### `table_extra_3.dat` (`server`)

- 来源：server_db.dat (FMF member table_extra_3.dat)；载荷 43,356,551 B；申明 43,356,551 B；匹配 是；SHA-256 `221e7895834e439c…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 50 88 01 00`
- 结构：variable_stride (best-effort probe)，100,432 条记录
  - `+0` bytes `row_body` — 变长行，内部语义未在此脚本复现（待 L3 重放）
- footer（43356539 B）：`00 00 00 00 03 07 00 00 00 01 00 00 00 00 00 00 00 00 00 01 00 6c 07 01 00 6c 07 01 00 6c 07 01`
- 说明：Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向；余下字节如实报告断点
- 闭合：`12 + <variable rows> ; 未闭合余下 43356539 B` → 差值 diff 43,356,539 B
- 事实：`{"row_count": 100432, "unclosed_bytes": 43356539}`

前 5 条解码样本：

```json
[]
```

### `table_extra_9.dat` (`server`)

- 来源：server_db.dat (FMF member table_extra_9.dat)；载荷 267,948 B；申明 267,948 B；匹配 是；SHA-256 `bf15ea42527a2fdb…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f f6 01 00 00`
- 结构：variable_stride (best-effort probe)，502 条记录
  - `+0` bytes `row_body` — 变长行，内部语义未在此脚本复现（待 L3 重放）
- footer（267936 B）：`00 00 00 00 0b 00 00 00 4c 65 73 20 46 65 6e 6e 65 63 73 2d 02 00 00 00 00 12 01 01 8d 1e ff 7f`
- 说明：Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向；余下字节如实报告断点
- 闭合：`12 + <variable rows> ; 未闭合余下 267936 B` → 差值 diff 267,936 B
- 事实：`{"row_count": 502, "unclosed_bytes": 267936}`

前 5 条解码样本：

```json
[]
```

### `table_extra_24.dat` (`server`)

- 来源：server_db.dat (FMF member table_extra_24.dat)；载荷 8,276,272 B；申明 8,276,272 B；匹配 是；SHA-256 `13a3934e52ae7f7a…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 42 8a 01 00`
- 结构：82 B 定长行 × 100,930
  - `+0` bytes `row_body` — 82B 定长行，内部槽位语义未命名（wire 保真）
- 闭合：`12 + 100930*82 = 8276272` → 差值 diff 0 B

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "lead_u32": 0,
  "hex_head": "00 00 00 00 ff ff ff ff 00 00 00 00 10 27 00 00 00 00 6c 07 00 01 00 f4"
 },
 {
  "row": 1,
  "lead_u32": 1,
  "hex_head": "01 00 00 00 ff ff ff ff 00 00 00 00 10 27 00 00 00 00 6c 07 00 01 00 f4"
 },
 {
  "row": 2,
  "lead_u32": 2,
  "hex_head": "02 00 00 00 ff ff ff ff 00 00 00 00 10 27 00 00 00 00 6c 07 00 01 00 f4"
 },
 {
  "row": 3,
  "lead_u32": 3,
  "hex_head": "03 00 00 00 ff ff ff ff 00 00 00 00 10 27 00 00 00 00 6c 07 00 01 00 f4"
 },
 {
  "row": 4,
  "lead_u32": 4,
  "hex_head": "04 00 00 00 ff ff ff ff 00 00 00 00 10 27 00 00 00 00 6c 07 00 01 00 f4"
 }
]
```

### `name_table_0.dat` (`client`)

- 来源：client_db.dat (FMF member name_table_0.dat)；载荷 3,859,992 B；申明 3,859,992 B；匹配 是；SHA-256 `e69ebbab2574e1c3…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 81 e8 04 00`
- 结构：12 B 定长行 × 321,665
  - `+0` u16 `meta_a` — unresolved
  - `+2` u32 `string_ordinal` — row index == name_table_extra_<pool> uid
  - `+6` u16 `meta_c` — unresolved
  - `+8` u16 `meta_d` — unresolved
  - `+10` u16 `meta_e` — unresolved flag word
- 闭合：`12 + 321665*12 = 3859992` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "meta_b_distinct": 321665, "meta_d_distinct": 71, "meta_c_max": 5208}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "meta_a": 65535,
  "string_ordinal": 0,
  "meta_c": 122,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 1,
  "meta_a": 65535,
  "string_ordinal": 1,
  "meta_c": 123,
  "meta_d": 1,
  "meta_e": 0,
  "meta_e_hex": "0x0000"
 },
 {
  "row": 2,
  "meta_a": 65535,
  "string_ordinal": 2,
  "meta_c": 123,
  "meta_d": 1,
  "meta_e": 1792,
  "meta_e_hex": "0x0700"
 },
 {
  "row": 3,
  "meta_a": 65535,
  "string_ordinal": 3,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 1280,
  "meta_e_hex": "0x0500"
 },
 {
  "row": 4,
  "meta_a": 65535,
  "string_ordinal": 4,
  "meta_c": 125,
  "meta_d": 2,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 }
]
```

### `name_table_1.dat` (`client`)

- 来源：client_db.dat (FMF member name_table_1.dat)；载荷 7,739,484 B；申明 7,739,484 B；匹配 是；SHA-256 `f5aafd406e68ae89…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 5c d7 09 00`
- 结构：12 B 定长行 × 644,956
  - `+0` u16 `meta_a` — unresolved
  - `+2` u32 `string_ordinal` — row index == name_table_extra_<pool> uid
  - `+6` u16 `meta_c` — unresolved
  - `+8` u16 `meta_d` — unresolved
  - `+10` u16 `meta_e` — unresolved flag word
- 闭合：`12 + 644956*12 = 7739484` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "meta_b_distinct": 644956, "meta_d_distinct": 68, "meta_c_max": 2031}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "meta_a": 65535,
  "string_ordinal": 0,
  "meta_c": 122,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 1,
  "meta_a": 65535,
  "string_ordinal": 1,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 2,
  "meta_a": 65535,
  "string_ordinal": 2,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 3,
  "meta_a": 65535,
  "string_ordinal": 3,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 },
 {
  "row": 4,
  "meta_a": 65535,
  "string_ordinal": 4,
  "meta_c": 125,
  "meta_d": 1,
  "meta_e": 65416,
  "meta_e_hex": "0xff88"
 }
]
```

### `name_table_2.dat` (`client`)

- 来源：client_db.dat (FMF member name_table_2.dat)；载荷 1,158,600 B；申明 1,158,600 B；匹配 是；SHA-256 `d28de487adb8f5a3…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 25 79 01 00`
- 结构：12 B 定长行 × 96,549
  - `+0` u16 `meta_a` — unresolved
  - `+2` u32 `string_ordinal` — row index == name_table_extra_<pool> uid
  - `+6` u16 `meta_c` — unresolved
  - `+8` u16 `meta_d` — unresolved
  - `+10` u16 `meta_e` — unresolved flag word
- 闭合：`12 + 96549*12 = 1158600` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "meta_b_distinct": 96549, "meta_d_distinct": 10, "meta_c_max": 292}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "meta_a": 65535,
  "string_ordinal": 0,
  "meta_c": 93,
  "meta_d": 1,
  "meta_e": 65280,
  "meta_e_hex": "0xff00"
 },
 {
  "row": 1,
  "meta_a": 65535,
  "string_ordinal": 1,
  "meta_c": 96,
  "meta_d": 1,
  "meta_e": 65280,
  "meta_e_hex": "0xff00"
 },
 {
  "row": 2,
  "meta_a": 65535,
  "string_ordinal": 2,
  "meta_c": 100,
  "meta_d": 15,
  "meta_e": 65408,
  "meta_e_hex": "0xff80"
 },
 {
  "row": 3,
  "meta_a": 65535,
  "string_ordinal": 3,
  "meta_c": 100,
  "meta_d": 10,
  "meta_e": 65408,
  "meta_e_hex": "0xff80"
 },
 {
  "row": 4,
  "meta_a": 65535,
  "string_ordinal": 4,
  "meta_c": 100,
  "meta_d": 10,
  "meta_e": 65408,
  "meta_e_hex": "0xff80"
 }
]
```

### `name_table_extra_0.dat` (`client`)

- 来源：client_db.dat (FMF member name_table_extra_0.dat)；载荷 4,998,189 B；申明 4,998,189 B；匹配 是；SHA-256 `e7d035b801567951…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 81 e8 04 00`
- 结构：variable_stride，321,665 条记录
  - `+0` u32 `string_uid` — pool-local zero-based ordinal, 1:1 with name_table_<pool> row index
  - `+4` u32 `byte_len`
  - `+8` utf8 `text`
- 闭合：`12 + sum(8+len) = 4998189` → 差值 diff 0 B
- 事实：`{"uid_equals_row_index": true, "max_byte_len": 31, "ascii_only_rows": 294936}`

前 5 条解码样本：

```json
[
 {
  "uid": 0,
  "byte_len": 8,
  "text": "Oldřich"
 },
 {
  "uid": 1,
  "byte_len": 4,
  "text": "Miko"
 },
 {
  "uid": 2,
  "byte_len": 5,
  "text": "Lucas"
 },
 {
  "uid": 3,
  "byte_len": 10,
  "text": "Muhd Sobri"
 },
 {
  "uid": 4,
  "byte_len": 6,
  "text": "Helmut"
 }
]
```

### `name_table_extra_1.dat` (`client`)

- 来源：client_db.dat (FMF member name_table_extra_1.dat)；载荷 10,379,019 B；申明 10,379,019 B；匹配 是；SHA-256 `4d416e15e039b352…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 5c d7 09 00`
- 结构：variable_stride，644,956 条记录
  - `+0` u32 `string_uid` — pool-local zero-based ordinal, 1:1 with name_table_<pool> row index
  - `+4` u32 `byte_len`
  - `+8` utf8 `text`
- 闭合：`12 + sum(8+len) = 10379019` → 差值 diff 0 B
- 事实：`{"uid_equals_row_index": true, "max_byte_len": 44, "ascii_only_rows": 559819}`

前 5 条解码样本：

```json
[
 {
  "uid": 0,
  "byte_len": 8,
  "text": "Nejedlý"
 },
 {
  "uid": 1,
  "byte_len": 6,
  "text": "Haller"
 },
 {
  "uid": 2,
  "byte_len": 6,
  "text": "Walter"
 },
 {
  "uid": 3,
  "byte_len": 7,
  "text": "Morlock"
 },
 {
  "uid": 4,
  "byte_len": 4,
  "text": "Rahn"
 }
]
```

### `name_table_extra_2.dat` (`client`)

- 来源：client_db.dat (FMF member name_table_extra_2.dat)；载荷 1,849,984 B；申明 1,849,984 B；匹配 是；SHA-256 `efb8a4e8385f8dbd…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 25 79 01 00`
- 结构：variable_stride，96,549 条记录
  - `+0` u32 `string_uid` — pool-local zero-based ordinal, 1:1 with name_table_<pool> row index
  - `+4` u32 `byte_len`
  - `+8` utf8 `text`
- 闭合：`12 + sum(8+len) = 1849984` → 差值 diff 0 B
- 事实：`{"uid_equals_row_index": true, "max_byte_len": 36, "ascii_only_rows": 84561}`

前 5 条解码样本：

```json
[
 {
  "uid": 0,
  "byte_len": 10,
  "text": "Stiven Rua"
 },
 {
  "uid": 1,
  "byte_len": 9,
  "text": "Tre' Ming"
 },
 {
  "uid": 2,
  "byte_len": 7,
  "text": "Juanito"
 },
 {
  "uid": 3,
  "byte_len": 5,
  "text": "Cundo"
 },
 {
  "uid": 4,
  "byte_len": 5,
  "text": "Villo"
 }
]
```

### `simple_vars.dat` (`client`)

- 来源：client_db.dat (FMF member simple_vars.dat)；载荷 44 B；申明 44 B；匹配 是；SHA-256 `a8d0a1e2ec409252…`
- 头（34 B）：`03 01 74 61 64 2e a0 0f 00 00 08 00 00 00 a9 0e 09 00 04 00 00 00 32 37 30 30 1f 37 ea 07 79 46 08 00`
- 结构：variable_stride，0 条记录
  - `+0` u8 `key` — opaque variable id
  - `+1` u8 `len`
  - `+2` bytes `value`
- footer（10 B）：`00 7e 4a 4c 24 3a 00 00 ea 07`
- 说明：(u8 key, u8 len, value) 文法在文件末尾处断点，余下尾巴未能按此语法闭合
- 闭合：`34 + sum(2+len) = 34` → 差值 diff 10 B
- 事实：`{"distinct_keys": 0}`

前 5 条解码样本：

```json
[]
```

### `table_for_old_save_23.dat` (`client`)

- 来源：client_db.dat (FMF member table_for_old_save_23.dat)；载荷 4,054 B；申明 4,054 B；匹配 是；SHA-256 `be8b36294be6ab9e…`
- 头（15 B）：`03 01 74 61 64 2e a0 0f 20 01 00 00 00 00 00`
- 结构：14 B 定长行 × 288
  - `+0` u32 `ordinal` — equals row index
  - `+4` u32 `uid_a`
  - `+8` u32 `uid_b` — always == uid_a
  - `+12` u16 `flag` — always 0
- footer（7 B）：`00 00 01 73 07 3e 77`
- 闭合：`15 + 288*14 + 7 = 4054` → 差值 diff 0 B
- 事实：`{"ordinal_equals_row_index": true, "rows_with_equal_uids": 288, "rows_with_zero_flag": 288}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "ordinal": 0,
  "uid_a": 1,
  "uid_b": 1,
  "flag": 0
 },
 {
  "row": 1,
  "ordinal": 1,
  "uid_a": 2,
  "uid_b": 2,
  "flag": 0
 },
 {
  "row": 2,
  "ordinal": 2,
  "uid_a": 3,
  "uid_b": 3,
  "flag": 0
 },
 {
  "row": 3,
  "ordinal": 3,
  "uid_a": 4,
  "uid_b": 4,
  "flag": 0
 },
 {
  "row": 4,
  "ordinal": 4,
  "uid_a": 5,
  "uid_b": 5,
  "flag": 0
 }
]
```

### `table_for_old_save_25.dat` (`client`)

- 来源：client_db.dat (FMF member table_for_old_save_25.dat)；载荷 994,354 B；申明 994,354 B；匹配 是；SHA-256 `d7515707658dff3f…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 94 1f 00 00`
- 结构：variable_stride，8,084 条记录
  - `+0` bytes `body`
  - `+row_len-12` u32 `ordinal` — equals row index (row-frame witness)
  - `+row_len-8` u32 `uid_a`
  - `+row_len-4` u32 `uid_b` — always == uid_a
- footer（9 B）：`00 00 00 00 01 cc 96 3e 77`
- 闭合：`12 + sum(rowlen) + 9 = 994354` → 差值 diff 0 B
- 事实：`{"unique_dp_path": true, "missing_ordinals": [], "row_len_min": 123, "row_len_max": 124}`

前 5 条解码样本：

```json
[
 {
  "row": 0,
  "start": 12,
  "byte_len": 124,
  "identity_offset": 124,
  "ordinal": 0,
  "uid_a": 1,
  "uid_b": 1
 },
 {
  "row": 1,
  "start": 136,
  "byte_len": 123,
  "identity_offset": 247,
  "ordinal": 1,
  "uid_a": 2,
  "uid_b": 2
 },
 {
  "row": 2,
  "start": 259,
  "byte_len": 123,
  "identity_offset": 370,
  "ordinal": 2,
  "uid_a": 3,
  "uid_b": 3
 },
 {
  "row": 3,
  "start": 382,
  "byte_len": 123,
  "identity_offset": 493,
  "ordinal": 3,
  "uid_a": 4,
  "uid_b": 4
 },
 {
  "row": 4,
  "start": 505,
  "byte_len": 123,
  "identity_offset": 616,
  "ordinal": 4,
  "uid_a": 6,
  "uid_b": 6
 }
]
```

### `table_extra_3.dat` (`client`)

- 来源：client_db.dat (FMF member table_extra_3.dat)；载荷 17,205,714 B；申明 17,205,714 B；匹配 是；SHA-256 `91697fa54c39bc94…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f 50 88 01 00`
- 结构：variable_stride (best-effort probe)，100,432 条记录
  - `+0` bytes `row_body` — 变长行，内部语义未在此脚本复现（待 L3 重放）
- footer（17205702 B）：`00 00 00 00 9b 07 ff ff ff ff 00 00 00 00 00 00 0a 01 01 ff 7f 5a 01 ff 7f 21 04 ff 7f 25 ff ff`
- 说明：Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向；余下字节如实报告断点
- 闭合：`12 + <variable rows> ; 未闭合余下 17205702 B` → 差值 diff 17,205,702 B
- 事实：`{"row_count": 100432, "unclosed_bytes": 17205702}`

前 5 条解码样本：

```json
[]
```

### `table_extra_9.dat` (`client`)

- 来源：client_db.dat (FMF member table_extra_9.dat)；载荷 229,037 B；申明 229,037 B；匹配 是；SHA-256 `fcd4725415fba38d…`
- 头（12 B）：`03 01 74 61 64 2e a0 0f f6 01 00 00`
- 结构：variable_stride (best-effort probe)，502 条记录
  - `+0` bytes `row_body` — 变长行，内部语义未在此脚本复现（待 L3 重放）
- footer（229025 B）：`00 00 00 00 0b 00 00 00 4c 65 73 20 46 65 6e 6e 65 63 73 2d 02 00 00 00 00 12 01 01 8d 1e ff 7f`
- 说明：Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向；余下字节如实报告断点
- 闭合：`12 + <variable rows> ; 未闭合余下 229025 B` → 差值 diff 229,025 B
- 事实：`{"row_count": 502, "unclosed_bytes": 229025}`

前 5 条解码样本：

```json
[]
```

### `summary.dat` (`standalone`)

- 来源：summary.dat (standalone tad file)；载荷 5,717,172 B；申明 5,717,172 B；匹配 是；SHA-256 `b58640737e781146…`
- 头（36 B）：`03 01 74 61 64 2e 03 00 06 00 00 00 ff ff ff ff 02 01 00 00 00 7d 00 02 00 00 00 ff ff ff ff 07 43 f1 01 00`
- 结构：separator_framed，32 条记录
  - `+0` u32 `lead_u32` — body lead word
  - `+4` bytes `body_payload`
- footer（32765 B）：`00 00 00 37 00 00 00 08 00 00 00 02 00 00 00 52 00 00 00 ff ff ff ff 09 48 e4 c7 00 01 04 15 0b 03 00 70 15 09 ff 7f 84 68 ff 7f 00 ff ff ff ff 09 49 e4 c7 00 01 04 07 0b 03 fd 2a 3f 3b fd 2a fd 2a ff 7f 00 ff ff ff ff 09 4a e4 c7 00 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 4b e4 c7 00 02 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 4c e4 c7 00 03 04 01 0b 05 d4 00 ff 7f 00 00 39 67 ef 3d 00 ff ff ff ff 09 4d e4 c7 00 01 04 01 0b 03 40 7f 21 04 21 04 48 7f 00 00 00 ff ff ff ff 09 4e e4 c7 00 01 04 02 0b 03 00 70 ff 7f 00 70 65 64 ff 7f 00 ff ff ff ff 09 4f e4 c7 00 02 04 18 0b 04 c0 7f ea 2a ea 2a 60 7f ea 2a 00 ff ff ff ff 09 50 e4 c7 00 03 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 51 e4 c7 00 01 04 1c 0b 03 5a 01 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 52 e4 c7 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 53 e4 c7 00 01 04 19 0b 03 67 02 48 7f 48 7f 67 02 48 7f 00 ff ff ff ff 09 54 e4 c7 00 02 04 36 0b 03 57 01 fb 4e fb 4e c8 79 00 00 00 ff ff ff ff 09 55 e4 c7 00 01 04 01 0b 03 d4 00 ff 7f 00 00 00 00 48 7f 00 ff ff ff ff 09 af eb c7 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 77 9a c8 00 03 04 02 0b 04 5a 01 ff 7f ff 7f b6 15 ff 7f 00 ff ff ff ff 09 39 37 c9 00 02 04 01 0b 04 40 7f 63 3a 63 3a 8a 7f 48 3a 00 ff ff ff ff 09 3a 37 c9 00 02 04 01 0b 04 84 0c ff 7f ff 7f 84 0c ff 7f 00 ff ff ff ff 09 3b 37 c9 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 3c 37 c9 00 01 04 19 0b 03 00 70 40 7f 40 7f 65 64 ff 7f 00 ff ff ff ff 09 3d 37 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 3e 37 c9 00 01 04 01 0b 03 8c 00 ff 7f 1f 33 56 15 ff 7f 00 ff ff ff ff 09 3f 37 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 40 37 c9 00 01 04 19 0b 03 2a 1e ff 7f ff 7f 2a 1e ff 7f 00 ff ff ff ff 09 41 37 c9 00 02 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 42 37 c9 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 89 80 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 00 00 ff 7f 00 ff ff ff ff 09 8a 80 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 8b 80 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 8c 80 c9 00 01 04 10 0b 03 40 7f 5a 01 d4 00 3b 19 8a 7f 00 ff ff ff ff 09 8d 80 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 8e 80 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 8f 80 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 90 80 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 91 80 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 84 a4 c9 00 02 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 be a4 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 bf a4 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 88 26 39 77 02 04 04 0b 03 ff 7f 5a 01 5a 01 db 1d ff 7f 00 ff ff ff ff 09 89 26 39 77 01 04 01 0b 03 5a 01 5a 01 5a 01 8a 7f 7d 26 00 ff ff ff ff 09 aa 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 8a 7f 00 00 00 ff ff ff ff 09 ab 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 84 0c 39 67 00 ff ff ff ff 09 ac 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f 7d 26 00 ff ff ff ff 09 ad 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f c6 5c 00 ff ff ff ff 09 ae 35 39 77 02 04 01 0b 05 d4 00 ff 7f 00 00 8a 7f f7 1d 00 ff ff ff ff 09 af 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f 86 44 00 ff ff ff ff 09 b0 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 af 53 05 01 00 ff ff ff ff 09 b1 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f d2 19 00 ff ff ff ff 09 b2 35 39 77 02 04 01 0b 03 d4 00 ff 7f 00 00 ff 7f 52 01 00 ff ff ff ff 09 b3 35 39 77 03 04 01 0b 04 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b4 35 39 77 03 04 01 0b 04 d4 00 ff 7f 00 00 ff 7f 84 68 00 ff ff ff ff 09 b5 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f 00 00 00 ff ff ff ff 09 b6 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 8a 7f 00 00 00 ff ff ff ff 09 b7 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 86 4c 00 00 00 ff ff ff ff 09 b8 35 39 77 03 04 01 0b 04 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b9 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 33 01 84 68 00 ff ff ff ff 09 ba 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 20 7f 00 00 00 ff ff ff ff 09 bb 35 39 77 02 04 01 0b 03 d4 00 ff 7f 00 00 ff 7f 0f 00 00 ff ff ff ff 09 bc 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 48 7f 45 7a 00 ff ff ff ff 09 bd 35 39 77 02 04 01 0b 03 d4 00 ff 7f 00 00 a0 7d 00 00 00 ff ff ff ff 09 be 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 af 53 27 32 00 ff ff ff ff 09 bf 35 39 77 02 04 01 0b 05 d4 00 ff 7f 00 00 ef 3d 33 01 00 ff ff ff ff 09 c0 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f 00 00 00 ff ff ff ff 09 c1 35 39 77 02 04 01 0b 05 d4 00 ff 7f 00 00 48 7f db 1d 00 ff ff ff ff 09 c2 35 39 77 01 04 02 0b 03 00 58 ff 7f 00 58 ff 7f 42 50 00 ff ff ff ff 09 c3 35 39 77 03 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f ab 00 00 ff ff ff ff 09 c4 35 39 77 02 04 01 0b 03 d4 00 ff 7f 00 00 84 68 3b 19 00 ff ff ff ff 09 c5 35 39 77 03 04 01 0b 04 d4 00 ff 7f 00 00 39 67 84 68 00 ff ff ff ff 09 c6 35 39 77 02 04 01 0b 03 d4 00 ff 7f 00 00 ff 7f 84 68 00 ff ff ff ff 09 c7 35 39 77 02 04 01 0b 04 d4 00 ff 7f 00 00 ff 7f 84 68 00 ff ff ff ff 09 33 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 91 33 48 7f 00 ff ff ff ff 09 34 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 48 7f 7d 26 00 ff ff ff ff 09 35 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 05 01 08 77 00 ff ff ff ff 09 37 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 47 61 84 0c 00 ff ff ff ff 09 38 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 56 15 ea 32 00 ff ff ff ff 09 3a 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 b0 77 6e 3b 00 ff ff ff ff 09 3f 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 ff 7f b6 15 00 ff ff ff ff 09 40 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 3e 79 ff 7f 00 ff ff ff ff 09 41 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 8a 7f 84 0c 00 ff ff ff ff 09 42 0f 3b 77 02 24 01 0b 03 d4 00 ff 7f 00 00 9c 1d 8a 7f 00 ff ff ff ff 09 04 a2 3b 77 02 04 01 0b 03 d4 00 ff 7f 00 00 29 1e ff 7f 00 ff ff ff ff 09 ae 17 3e 77 02 04 01 0b 06 d4 00 ff 7f 00 00 48 7f db 1d 00 01 08 09 00 00 00 02 99 d9 3c 77 07 00 00 00 4b 68 61 6d 69 73 69 08 00 00 00 4d 77 69 6e 6a 75 6d 61 47 e4 c7 00 47 e4 c7 00 04 00 00 00 35 00 15 03 02 10 32 e6 00 09 00 00 00 56 61 6c 65 6e 74 69 6e 6f 04 00 00 00 59 75 65 6c 84 17 c8 00 84 17 c8 00 00 50 00 00 5e 00 1f 03 02 99 d9 3c 77 07 00 00 00 4b 68 61 6d 69 73 69 08 00 00 00 4d 77 69 6e 6a 75 6d 61 47 e4 c7 00 47 e4 c7 00 04 00 00 00 35 00 15 04 02 0e eb 3c 77 04 00 00 00 59 69 61 6e 06 00 00 00 47 61 74 62 65 6c 84 17 c8 00 84 17 c8 00 00 18 00 00 3e 00 11 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 02 00 00 00 5b f9 c7 00 01 01 61 f9 c7 00 01 01 00 00 00 00 00 00 e1 07 86 07 0b 01 08 09 00 00 00 02 10 32 e6 00 09 00 00 00 56 61 6c 65 6e 74 69 6e 6f 04 00 00 00 59 75 65 6c 84 17 c8 00 84 17 c8 00 00 50 00 00 5e 00 1f 03 02 ff ca c8 00 07 00 00 00 44 6f 6d 69 6e 69 63 04 00 00 00 41 62 6f 79 84 17 c8 00 84 17 c8 00 00 40 00 00 5a 00 24 03 02 0e eb 3c 77 04 00 00 00 59 69 61 6e 06 00 00 00 47 61 74 62 65 6c 84 17 c8 00 84 17 c8 00 00 18 00 00 3e 00 11 04 02 c0 a5 3c 77 05 00 00 00 4e 68 69 61 6b 05 00 00 00 41 67 61 6e 79 84 17 c8 00 84 17 c8 00 00 40 00 00 37 00 11 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 e1 07 86 07 0b 0a 00 00 00 ff ff ff ff 01 08 39 5f 01 e5 59 c8 00 0b ff ff ff ff 01 da 26 39 77 da 59 c8 00 00 ff ff ff ff 01 dd 26 39 77 ff ff ff ff 00 ff ff ff ff 01 e5 26 39 77 ff ff ff ff 00 ff ff ff ff 01 09 39 5f 01 ff ff ff ff 02 ff ff ff ff 01 db 26 39 77 ff ff ff ff 00 ff ff ff ff 01 dc 26 39 77 ff ff ff ff 00 ff ff ff ff 01 de 26 39 77 ff ff ff ff 00 ff ff ff ff 01 e0 26 39 77 ff ff ff ff 00 ff ff ff ff 01 e1 26 39 77 ff ff ff ff 00 08 f0 00 00 00 84 17 c8 00 fa 2a 38 77 8f 00 00 00 0d 00 00 00 01 00 00 00 85 17 c8 00 ff 7f ff 7f 06 64 ff 7f 65 64 f0 3d b6 00 a9 00 c9 00 86 17 c8 00 02 00 00 00 08 00 00 00 02 00 00 00 53 00 00 00 ff ff ff ff 09 67 1e c8 00 02 04 19 0b 03 2c 02 ff 7f ff 7f ce 1e ff 7f 00 ff ff ff ff 09 7a 21 c8 00 02 04 01 0b 03 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 7b 21 c8 00 02 04 22 0b 03 ff 01 ff 7f ff 7f f7 1d ff 7f 00 ff ff ff ff 09 7c 21 c8 00 03 04 01 0b 03 d4 00 ff 7f 00 00 27 2e ff 7f 00 ff ff ff ff 09 7d 21 c8 00 02 04 0c 0b 03 06 03 ff 7f 06 03 cc 2a ff 7f 00 ff ff ff ff 09 7f 21 c8 00 02 04 01 0b 03 d4 00 ff 7f 00 00 20 7f 67 01 00 ff ff ff ff 09 80 21 c8 00 03 04 01 0b 03 d4 00 ff 7f 00 00 a8 71 32 01 00 ff ff ff ff 09 81 21 c8 00 02 04 01 0b 03 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 bd 52 c8 00 02 04 0f 0b 03 c0 7f 5a 01 5a 01 8a 7f b6 15 00 ff ff ff ff 09 bf 52 c8 00 02 04 14 0b 03 42 68 5a 01 5a 01 3b 19 00 7c 00 ff ff ff ff 09 c0 52 c8 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 81 9a c8 00 02 04 0a 0b 03 00 70 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 88 d7 c8 00 02 04 30 0b 03 21 04 c0 7f 21 04 00 00 48 7f 00 ff ff ff ff 09 da 37 c9 00 02 04 19 0b 03 c0 7d ff 7f ff 7f 45 7a 00 00 00 ff ff ff ff 09 e3 43 c9 00 03 04 07 0b 03 00 70 21 04 21 04 1b 7b 00 00 00 ff ff ff ff 09 f4 43 c9 00 03 04 01 0b 03 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 f5 43 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 f6 43 c9 00 03 04 01 0b 03 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 f7 43 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 27 2e ff 7f 00 ff ff ff ff 09 f8 43 c9 00 03 04 01 0b 06 d4 00 ff 7f 00 00 00 00 ff 7f 00 ff ff ff ff 09 f9 43 c9 00 03 04 01 0b 05 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 fa 43 c9 00 02 04 01 0b 03 00 70 00 70 c0 7f 02 70 c0 7f 00 ff ff ff ff 09 94 49 c9 00 02 04 01 0b 03 d4 00 ff 7f 00 00 ea 46 ff 7f 00 ff ff ff ff 09 57 60 c9 00 03 04 01 0b 05 c0 7f 1f 33 1f 33 8a 7f 7d 26 00 ff ff ff ff 09 58 60 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 8a 7f 00 00 00 ff ff ff ff 09 59 60 c9 00 02 04 01 0b 03 d4 00 ff 7f 00 00 22 6c ff 7f 00 ff ff ff ff 09 3d 6e c9 00 03 04 01 0b 05 21 04 c0 7f 21 04 00 00 8a 7f 00 ff ff ff ff 09 47 6e c9 00 03 04 01 0b 05 ff 01 21 04 21 04 f7 1d 84 0c 00 ff ff ff ff 09 73 80 c9 00 03 04 01 0b 04 d4 00 ff 7f 00 00 48 7c ff 7f 00 ff ff ff ff 09 74 80 c9 00 02 04 01 0b 03 21 04 ff 7f ff 7f 00 00 ff 7f 00 ff ff ff ff 09 75 80 c9 00 02 04 01 0b 03 d4 00 ff 7f 00 00 60 7f 00 00 00 ff ff ff ff 09 76 80 c9 00 03 04 01 0b 03 d4 00 ff 7f 00 00 5e 47 ff 7f 00 ff ff ff ff 09 34 97 c9 00 02 04 01 0b 03 d4 00 ff 7f 00 00 3b 19 65 64 00 ff ff ff ff 09 7f a2 c9 00 02 04 19 0b 03 c0 7d c0 7f c0 7f 48 7f 65 64 00 ff ff ff ff 09 80 a2 c9 00 02 04 21 0b 03 ff 7f 68 12 68 12 e2 02 ff 7f 00 ff ff ff ff 09 0b c0 c9 00 03 04 01 0b 05 d4 00 ff 7f 00 00 af 53 ff 7f 00 ff ff ff ff 09 72 4a 37 77 03 04 01 0b 03 ff 7f ff 7f 06 02 ff 7f ce 1e 00 ff ff ff ff 09 73 4a 37 77 02 04 02 0b 03 fd 2a fd 2a ff 7f 5d 2f ff 7f 00 ff ff ff ff 09 8f 95 38 77 02 04 0a 0b 03 bc 21 ff 7f ff 7f db 1d ff 7f 00 ff ff ff ff 09 7a 97 39 77 03 04 01 0b 03 d4 00 ff 7f 00 00 8f 47 ff 7f 00 ff ff ff ff 09 7b 97 39 77 02 04 01 0c 03 40 7f 00 70 00 70 22 6c c0 7f 00 ff ff ff ff 09 7c 97 39 77 03 04 01 0b 03 d4 00 ff 7f 00 00 af 53 ff 7f 00 ff ff ff ff 09 7d 97 39 77 03 04 28 0b 03 1f 33 ff 7f ff 7f 9e 4b ff 7f 00 ff ff ff ff 09 7e 97 39 77 03 04 18 0b 03 ff 7f 21 04 21 04 00 00 ff 7f 00 ff ff ff ff 09 7f 97 39 77 02 04 21 0b 03 bd 53 9a 41 9a 41 31 11 ff 7f 00 ff ff ff ff 09 b5 f9 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b6 f9 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b7 f9 3a 77 03 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b8 f9 3a 77 03 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b9 f9 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 ba f9 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 bb f9 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 bc f9 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 59 5a 3b 77 01 04 01 0c 03 40 48 ff 7f 40 7f 84 48 ff 7f 00 ff ff ff ff 09 d2 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 e2 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 e9 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 ea 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 ed 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 ee 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 f0 47 3c 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 4a 9d 3c 77 02 04 10 0b 03 ff 7f 1f 52 1f 52 d7 20 ff 7f 00 ff ff ff ff 09 56 9d 3c 77 02 04 1d 0b 03 c0 7f ff 7f ff 7f 9c 1d ff 7f 00 ff ff ff ff 09 5e 9d 3c 77 02 04 01 0b 03 ff 7f 00 70 00 70 ff 7f c6 5c 00 ff ff ff ff 09 64 9d 3c 77 02 04 0a 0b 03 d4 00 1f 33 1f 33 08 21 08 77 00 ff ff ff ff 09 6e a0 3c 77 03 04 26 0b 03 88 73 9c 1d 9c 1d 48 7f 9c 1d 00 ff ff ff ff 09 77 a0 3c 77 03 04 19 0b 03 ff 7f 86 01 86 01 bd 33 f7 1d 00 ff ff ff ff 09 78 a0 3c 77 03 04 19 0b 03 84 68 ff 7f ff 7f 84 68 ff 7f 00 ff ff ff ff 09 a2 a3 3c 77 03 04 19 0b 03 d4 00 ff 7f ff 7f ab 08 ff 7f 00 ff ff ff ff 09 a8 a3 3c 77 03 04 19 0b 03 ea 22 ff 7f ff 7f 8f 33 ff 7f 00 ff ff ff ff 09 eb c3 3d 77 03 04 14 0b 03 00 70 3b 19 3b 19 3b 19 ff 7f 00 ff ff ff ff 09 8e d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 8f d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 90 d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 91 d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 92 d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 93 d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 94 d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 95 d9 3d 77 02 24 01 0b 03 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 77 e5 3d 77 03 24 01 0b 04 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 78 e5 3d 77 02 24 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 5e f4 3d 77 02 04 22 0b 03 a2 7d 1f 33 a2 7d b0 00 20 7d 00 ff ff ff ff 09 f5 14 3e 77 02 04 01 0b 03 d4 00 ff 7f 00 00 ea 3a 88 73 00 01 08 09 00 00 00 02 28 b9 54 77 00 00 00 00 12 00 00 00 4c 75 69 73 20 57 69 6c 6c 69 61 6d 20 4d 61 6b 65 72 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 05 02 09 e3 c9 00 05 00 00 00 50 65 74 65 72 05 00 00 00 4d 61 6b 65 72 84 17 c8 00 84 17 c8 00 10 00 00 00 50 00 20 01 02 10 32 e6 00 09 00 00 00 56 61 6c 65 6e 74 69 6e 6f 04 00 00 00 59 75 65 6c 84 17 c8 00 84 17 c8 00 00 50 00 00 5e 00 1f 03 02 ff ca c8 00 07 00 00 00 44 6f 6d 69 6e 69 63 04 00 00 00 41 62 6f 79 84 17 c8 00 84 17 c8 00 00 40 00 00 5a 00 24 03 02 0e eb 3c 77 04 00 00 00 59 69 61 6e 06 00 00 00 47 61 74 62 65 6c 84 17 c8 00 84 17 c8 00 00 18 00 00 3e 00 11 04 02 c0 a5 3c 77 05 00 00 00 4e 68 69 61 6b 05 00 00 00 41 67 61 6e 79 84 17 c8 00 84 17 c8 00 00 40 00 00 37 00 11 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 03 00 00 00 07 58 3e 02 00 ff ff ff ff ea 07 eb 07 09 00 07 58 3e 02 00 ff ff ff ff ec 07 ed 07 09 00 07 08 87 01 00 ff ff ff ff eb 07 ed 07 09 00 02 00 00 00 13 49 37 77 03 01 61 f9 c7 00 02 01 00 00 00 00 dc 07 dc 07 db 07 0b 01 08 09 00 00 00 02 75 15 3b 77 03 00 00 00 41 6d 79 04 00 00 00 4c 61 73 75 84 17 c8 00 84 17 c8 00 10 00 00 00 00 00 1e 01 02 ec 14 3b 77 06 00 00 00 44 65 62 6f 72 61 09 00 00 00 41 6c 77 6f 72 6f 6e 67 61 84 17 c8 00 84 17 c8 00 00 00 00 00 52 00 17 03 02 e9 15 3c 77 05 00 00 00 44 6f 72 6b 61 05 00 00 00 47 72 65 61 6c 84 17 c8 00 84 17 c8 00 04 00 00 00 00 00 18 03 02 e5 15 3c 77 05 00 00 00 46 69 6c 64 61 07 00 00 00 41 6d 61 64 72 69 6f 84 17 c8 00 84 17 c8 00 04 00 00 00 00 00 1a 04 02 f6 15 3c 77 04 00 00 00 4d 61 72 79 05 00 00 00 41 6e 67 65 72 84 17 c8 00 84 17 c8 00 00 40 00 00 00 00 1e 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 00 00 00 07 0b 6a 3a 77 ff ff ff ff ea 07 eb 07 09 00 07 5b 5c 38 77 ff ff ff ff ec 07 ec 07 09 00 00 00 00 00 00 00 00 00 dc 07 dc 07 db 07 0b 11 00 00 00 ff ff ff ff 01 56 60 c9 00 52 89 b8 00 00 ff ff ff ff 01 85 17 c8 00 52 89 b8 00 01 ff ff ff ff 01 e6 17 c8 00 55 89 b8 00 00 ff ff ff ff 01 ed 17 c8 00 4e 89 b8 00 00 ff ff ff ff 01 85 97 39 77 ff ff ff ff 00 ff ff ff ff 01 86 97 39 77 ff ff ff ff 00 ff ff ff ff 01 ea 17 c8 00 4d 89 b8 00 00 ff ff ff ff 01 e9 17 c8 00 4f 89 b8 00 00 ff ff ff ff 01 e8 17 c8 00 44 f3 e5 00 00 ff ff ff ff 01 ec 17 c8 00 51 89 b8 00 00 ff ff ff ff 01 e7 17 c8 00 53 89 b8 00 00 ff ff ff ff 01 eb 17 c8 00 54 89 b8 00 00 ff ff ff ff 01 50 60 c9 00 58 89 b8 00 00 ff ff ff ff 01 51 60 c9 00 56 89 b8 00 00 ff ff ff ff 01 53 60 c9 00 53 89 b8 00 00 ff ff ff ff 01 45 f3 e5 00 44 f3 e5 00 00 ff ff ff ff 01 ee 17 c8 00 50 89 b8 00 00 08 f1 00 00 00 26 24 c8 00 fb 2a 38 77 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff d4 00 ff 7f 00 00 56 15 ff 7f 00 00 00 00 00 00 00 00 ff ff ff ff 00 00 00 00 00 00 00 00 01 08 09 00 00 00 02 87 54 60 01 08 00 00 00 4a 6f 65 20 57 61 6e 67 06 00 00 00 4d 69 6c 6c 65 72 6e 00 00 00 6e 00 00 00 00 40 00 00 23 00 25 03 02 8e 5e 64 01 08 00 00 00 53 75 6e 2d 6a 6f 6f 6e 07 00 00 00 54 65 6e 6f 72 69 6f 94 15 5f 01 94 15 5f 01 00 60 00 00 1e 00 19 03 02 c4 8b 3a 77 05 00 00 00 52 75 62 65 6e 08 00 00 00 47 75 65 72 72 65 72 6f 94 15 5f 01 94 15 5f 01 00 00 00 00 15 00 14 04 02 84 8b 3a 77 07 00 00 00 41 6e 74 68 6f 6e 79 07 00 00 00 41 75 73 74 72 69 61 94 15 5f 01 94 15 5f 01 00 04 00 00 14 00 12 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 01 08 09 00 00 00 02 87 54 60 01 08 00 00 00 4a 6f 65 20 57 61 6e 67 06 00 00 00 4d 69 6c 6c 65 72 6e 00 00 00 6e 00 00 00 00 40 00 00 23 00 25 03 02 8e 5e 64 01 08 00 00 00 53 75 6e 2d 6a 6f 6f 6e 07 00 00 00 54 65 6e 6f 72 69 6f 94 15 5f 01 94 15 5f 01 00 60 00 00 1e 00 19 03 02 c4 8b 3a 77 05 00 00 00 52 75 62 65 6e 08 00 00 00 47 75 65 72 72 65 72 6f 94 15 5f 01 94 15 5f 01 00 00 00 00 15 00 14 04 02 84 8b 3a 77 07 00 00 00 41 6e 74 68 6f 6e 79 07 00 00 00 41 75 73 74 72 69 61 94 15 5f 01 94 15 5f 01 00 04 00 00 14 00 12 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 00 00 00 00 08 f2 00 00 00 43 de e5 00 fc 2a 38 77 00 00 00 00 00 00 00 00 05 00 00 00 4e de e5 00 1e 4b ff 7f 1e 4b fe 42 ff 7f 08 ba 01 00 00 00 00 00 6d d1 4e 05 01 00 00 00 08 00 00 00 17 00 00 00 ff ff ff ff 09 52 40 2d 02 03 04 01 0b 04 52 7e 52 7e 52 7e ce 7d 84 0c 00 ff ff ff ff 09 53 40 2d 02 03 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 54 40 2d 02 03 04 01 0b 04 21 04 21 04 c0 7f 84 0c ff 7f 00 ff ff ff ff 09 d2 40 2d 02 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 96 46 2d 02 02 04 01 0b 04 ff 7f ff 7f ff 7f ff 7f 84 0c 00 ff ff ff ff 09 97 46 2d 02 02 04 01 0b 04 df 6f df 6f df 6f df 6f 00 00 00 ff ff ff ff 09 98 46 2d 02 02 04 01 0b 04 00 72 00 72 00 72 45 7a 84 0c 00 ff ff ff ff 09 99 46 2d 02 02 04 01 0b 04 00 70 00 70 00 70 65 64 ff 7f 00 ff ff ff ff 09 71 d1 4e 05 03 04 01 0b 04 e0 7f e0 7f e0 03 8a 7f 84 0c 00 ff ff ff ff 09 72 d1 4e 05 03 04 01 0b 03 c0 7f c0 7f 21 04 8a 7f 84 0c 00 ff ff ff ff 09 73 d1 4e 05 03 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 77 d1 4e 05 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 78 d1 4e 05 03 04 01 0b 03 06 02 06 02 c0 7f ce 1e 84 0c 00 ff ff ff ff 09 79 d1 4e 05 03 04 02 0b 04 f4 34 f4 34 c0 7f 98 38 ff 7f 00 ff ff ff ff 09 7a d1 4e 05 03 04 01 0b 04 8c 00 8c 00 8c 00 31 11 ff 7f 00 ff ff ff ff 09 7b d1 4e 05 03 04 01 0b 04 8c 00 8c 00 8c 00 31 11 ff 7f 00 ff ff ff ff 09 1a 47 38 77 03 04 01 0b 04 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 02 30 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 ce 1e 84 0c 00 ff ff ff ff 09 73 7c 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 ab 08 5d 2f 00 ff ff ff ff 09 75 7c 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 b6 15 8f 47 00 ff ff ff ff 09 76 7c 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 31 11 ff 7f 00 ff ff ff ff 09 7a 7c 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 84 0c ff 7f 00 ff ff ff ff 09 7b 7c 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 c6 49 25 49 00 01 08 09 00 00 00 02 87 54 60 01 08 00 00 00 4a 6f 65 20 57 61 6e 67 06 00 00 00 4d 69 6c 6c 65 72 6e 00 00 00 6e 00 00 00 00 40 00 00 23 00 25 03 02 8e 5e 64 01 08 00 00 00 53 75 6e 2d 6a 6f 6f 6e 07 00 00 00 54 65 6e 6f 72 69 6f 94 15 5f 01 94 15 5f 01 00 60 00 00 1e 00 19 03 02 c4 8b 3a 77 05 00 00 00 52 75 62 65 6e 08 00 00 00 47 75 65 72 72 65 72 6f 94 15 5f 01 94 15 5f 01 00 00 00 00 15 00 14 04 02 84 8b 3a 77 07 00 00 00 41 6e 74 68 6f 6e 79 07 00 00 00 41 75 73 74 72 69 61 94 15 5f 01 94 15 5f 01 00 04 00 00 14 00 12 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 01 08 09 00 00 00 02 87 54 60 01 08 00 00 00 4a 6f 65 20 57 61 6e 67 06 00 00 00 4d 69 6c 6c 65 72 6e 00 00 00 6e 00 00 00 00 40 00 00 23 00 25 03 02 8e 5e 64 01 08 00 00 00 53 75 6e 2d 6a 6f 6f 6e 07 00 00 00 54 65 6e 6f 72 69 6f 94 15 5f 01 94 15 5f 01 00 60 00 00 1e 00 19 03 02 c4 8b 3a 77 05 00 00 00 52 75 62 65 6e 08 00 00 00 47 75 65 72 72 65 72 6f 94 15 5f 01 94 15 5f 01 00 00 00 00 15 00 14 04 02 84 8b 3a 77 07 00 00 00 41 6e 74 68 6f 6e 79 07 00 00 00 41 75 73 74 72 69 61 94 15 5f 01 94 15 5f 01 00 04 00 00 14 00 12 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 06 00 00 00 ff ff ff ff 01 3f 28 62 01 ff ff ff ff 00 ff ff ff ff 01 4e de e5 00 4a de e5 00 00 ff ff ff ff 01 6c d1 4e 05 4c de e5 00 00 ff ff ff ff 01 6b d1 4e 05 4d de e5 00 00 ff ff ff ff 01 6a d1 4e 05 4a de e5 00 00 ff ff ff ff 01 b8 de e5 00 4b de e5 00 00 08 f3 00 00 00 94 15 5f 01 fd 2a 38 77 0d 00 00 00 0d 00 00 00 02 00 00 00 95 15 5f 01 9f 5b 1e 4b 1e 4b 5e 47 ff 7f f6 ac 00 00 00 00 00 00 33 fb 3a 77 01 00 00 00 08 00 00 00 37 00 00 00 ff ff ff ff 09 68 18 5f 01 03 04 01 0b 06 ff 7f d4 00 ff 7f ff 7f 56 15 00 ff ff ff ff 09 69 18 5f 01 03 04 01 0b 06 00 70 ff 7f 00 70 65 64 ff 7f 00 ff ff ff ff 09 62 44 5f 01 03 04 01 0b 06 d4 00 ff 7f d4 00 56 15 ff 7f 00 ff ff ff ff 09 00 5b 5f 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 01 5b 5f 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 02 5b 5f 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 03 5b 5f 01 03 04 01 0b 06 00 70 d4 00 d4 00 65 64 56 15 00 ff ff ff ff 09 04 5b 5f 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 05 5b 5f 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 06 5b 5f 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 07 5b 5f 01 03 04 01 0b 06 00 70 d4 00 00 70 65 64 56 15 00 ff ff ff ff 09 a2 54 60 01 03 04 0e 0b 05 42 08 c5 6e c5 6e 8a 7f 69 02 00 ff ff ff ff 09 a3 54 60 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 a5 54 60 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 a6 54 60 01 03 04 01 0b 06 00 7d 21 04 00 7d 89 79 84 0c 00 ff ff ff ff 09 a7 54 60 01 03 04 25 0b 06 00 64 5a 01 40 7f 86 4c b6 15 00 ff ff ff ff 09 a8 54 60 01 03 04 1b 0b 03 88 04 ff 7f ff 7f 31 11 ff 7f 00 ff ff ff ff 09 e8 56 60 01 03 04 24 0b 05 00 70 5a 01 ff 7f 31 11 8a 7f 00 ff ff ff ff 09 66 6a 61 01 03 04 31 0b 04 00 70 21 04 21 04 86 4c ff 7f 00 ff ff ff ff 09 67 6a 61 01 03 04 03 0b 06 21 04 ff 7f 21 04 84 0c ff 7f 00 ff ff ff ff 09 d3 c3 61 01 03 04 01 0b 03 d4 00 21 04 21 04 56 15 84 0c 00 ff ff ff ff 09 d4 c3 61 01 03 04 02 0b 06 06 03 42 08 42 08 cc 2a 84 0c 00 ff ff ff ff 09 2f ec 61 01 03 04 01 0b 05 a2 7d 21 04 21 04 45 7a 84 0c 00 ff ff ff ff 09 4a ec 61 01 03 04 01 0b 06 06 02 c0 7f 06 02 ce 1e 8a 7f 00 ff ff ff ff 09 a5 23 63 01 03 04 01 0b 06 ff 7f 00 70 ff 7f ff 7f 7d 26 00 ff ff ff ff 09 a6 23 63 01 03 04 01 0b 06 14 50 21 04 14 50 97 5c 84 0c 00 ff ff ff ff 09 8a d7 63 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 3f 03 66 01 03 04 01 0b 05 d4 00 ff 7f ff 7f d4 00 ff 7f 00 ff ff ff ff 09 40 03 66 01 03 04 01 0b 05 1a 1c d0 7c d0 7c ff 7f 84 0c 00 ff ff ff ff 09 41 03 66 01 03 04 37 0b 03 ff 7f 00 70 ff 7f ff 7f 00 70 00 ff ff ff ff 09 42 03 66 01 03 04 31 0b 06 cc 57 ff 7f 21 04 cc 57 ff 7f 00 ff ff ff ff 09 c7 c8 35 77 03 04 01 0b 05 00 00 00 00 ff 7f 00 00 ff 7f 00 ff ff ff ff 09 c9 c8 35 77 02 04 01 0b 05 d4 00 ff 7f 00 00 fd 2a ff 7f 00 ff ff ff ff 09 ca c8 35 77 02 04 01 0b 05 d4 00 ff 7f 00 00 ff 7f 33 01 00 ff ff ff ff 09 cb c8 35 77 03 04 01 0b 05 d4 00 ff 7f 00 00 84 48 84 0c 00 ff ff ff ff 09 78 cc 35 77 02 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 f7 e7 36 77 03 04 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 f8 e7 36 77 03 04 24 0b 05 86 01 40 7f 40 7f b6 15 ff 7f 00 ff ff ff ff 09 fa e7 36 77 03 04 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 fb e7 36 77 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 90 ea 37 77 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 95 ea 37 77 03 04 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 96 ea 37 77 02 04 01 0b 05 d4 00 ff 7f 00 00 b6 15 ff 7f 00 ff ff ff ff 09 64 7b 3a 77 03 04 01 0b 05 9d 1e 00 00 8c 00 ac 22 00 00 00 ff ff ff ff 09 e7 fa 3a 77 03 24 01 0b 05 42 08 c5 6e c5 6e 8a 7f 69 02 00 ff ff ff ff 09 e8 fa 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 e9 fa 3a 77 03 24 01 0b 05 00 70 21 04 21 04 86 4c ff 7f 00 ff ff ff ff 09 ea fa 3a 77 03 24 01 0b 05 88 04 ff 7f ff 7f 31 11 ff 7f 00 ff ff ff ff 09 eb fa 3a 77 03 24 01 0b 05 d4 00 21 04 21 04 56 15 84 0c 00 ff ff ff ff 09 ec fa 3a 77 03 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 ed fa 3a 77 03 24 01 0b 05 a2 7d 21 04 21 04 45 7a 84 0c 00 ff ff ff ff 09 fa fa 3a 77 03 24 01 0b 05 88 04 ff 7f ff 7f 31 11 ff 7f 00 ff ff ff ff 09 4e fb 3a 77 03 24 01 0b 05 9d 1e 00 00 8c 00 ac 22 00 00 00 ff ff ff ff 09 65 ef 3d 77 03 04 1b 0b 05 9f 5b 00 00 21 04 5e 47 ff 7f 00 ff ff ff ff 09 67 ef 3d 77 03 04 01 0b 05 00 70 00 00 00 70 ff 7f f7 1d 00 01 08 09 00 00 00 02 63 d7 63 01 05 00 00 00 4a 69 72 65 68 06 00 00 00 59 6f 62 65 63 68 94 15 5f 01 94 15 5f 01 00 04 00 00 1b 00 1d 01 02 87 54 60 01 08 00 00 00 4a 6f 65 20 57 61 6e 67 06 00 00 00 4d 69 6c 6c 65 72 6e 00 00 00 6e 00 00 00 00 40 00 00 23 00 25 03 02 8e 5e 64 01 08 00 00 00 53 75 6e 2d 6a 6f 6f 6e 07 00 00 00 54 65 6e 6f 72 69 6f 94 15 5f 01 94 15 5f 01 00 60 00 00 1e 00 19 03 02 c4 8b 3a 77 05 00 00 00 52 75 62 65 6e 08 00 00 00 47 75 65 72 72 65 72 6f 94 15 5f 01 94 15 5f 01 00 00 00 00 15 00 14 04 02 84 8b 3a 77 07 00 00 00 41 6e 74 68 6f 6e 79 07 00 00 00 41 75 73 74 72 69 61 94 15 5f 01 94 15 5f 01 00 04 00 00 14 00 12 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 03 00 00 00 07 ff de 55 00 ff ff ff ff eb 07 eb 07 09 00 07 d4 db 55 00 ff ff ff ff ec 07 ec 07 09 00 07 06 87 01 00 ff ff ff ff eb 07 ed 07 09 00 01 00 00 00 d2 06 af 02 02 01 00 00 00 00 00 00 d8 07 d5 07 0b 01 08 09 00 00 00 02 cd 25 3b 77 03 00 00 00 50 69 61 07 00 00 00 4e 67 65 77 61 6b 6c 94 15 5f 01 94 15 5f 01 00 00 00 00 00 00 13 03 02 c6 25 3b 77 06 00 00 00 4b 65 6c 73 65 79 09 00 00 00 4d 63 43 6c 65 6c 6c 61 6e 94 15 5f 01 94 15 5f 01 04 00 00 00 00 00 23 03 02 9d 25 3b 77 06 00 00 00 44 65 73 65 68 61 08 00 00 00 4d 65 6e 64 69 6f 6c 61 94 15 5f 01 94 15 5f 01 01 00 00 00 00 00 13 04 02 cb 25 3b 77 06 00 00 00 53 75 6d 6d 65 72 08 00 00 00 4d 61 6e 61 68 61 6e 65 94 15 5f 01 94 15 5f 01 00 00 00 00 00 00 14 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 d8 07 d5 07 0b 03 00 00 00 ff ff ff ff 01 95 15 5f 01 ff ff ff ff 00 ff ff ff ff 01 45 51 36 77 ff ff ff ff 00 ff ff ff ff 01 46 51 36 77 ff ff ff ff 00 08 f4 00 00 00 e8 4d 60 01 fe 2a 38 77 06 00 00 00 00 00 00 00 05 00 00 00 e9 4d 60 01 1f 33 c0 7f 1f 33 7d 26 8a 7f ae 25 00 00 00 00 00 00 ea 4d 60 01 01 00 00 00 08 00 00 00 19 00 00 00 ff ff ff ff 09 19 55 60 01 03 04 03 0b 03 ff 7f 00 70 ff 7f ff 7f 65 64 00 ff ff ff ff 09 c3 02 61 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 c4 02 61 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 c5 02 61 01 03 04 30 0b 03 21 04 00 70 ff 7f 84 0c 65 64 00 ff ff ff ff 09 c6 02 61 01 03 04 24 0b 03 21 04 ff 7f ff 7f 84 0c ff 7f 00 ff ff ff ff 09 c7 02 61 01 03 04 03 0b 06 00 70 ff 7f 21 04 84 68 ff 7f 00 ff ff ff ff 09 15 2e 62 01 03 04 01 0b 03 40 7f ff 7f ff 7f 8a 7f 84 0c 00 ff ff ff ff 09 69 2e 62 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 6a 2e 62 01 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 62 37 35 02 03 04 04 0b 03 86 02 ff 7f ff 7f cc 2a ff 7f 00 ff ff ff ff 09 63 37 35 02 03 04 01 0b 03 d4 00 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 64 37 35 02 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 65 37 35 02 03 04 01 0b 03 ff 7f 00 00 ff 7f ff 7f 84 0c 00 ff ff ff ff 09 66 37 35 02 03 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 28 f7 37 77 03 04 01 0b 04 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 4c ce 3a 77 03 24 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 4d ce 3a 77 03 24 01 0b 05 98 38 c0 7f c0 7f 98 38 8a 7f 00 ff ff ff ff 09 4e ce 3a 77 03 24 01 0b 05 d4 00 ff 7f d4 00 db 1d ff 7f 00 ff ff ff ff 09 4f ce 3a 77 03 24 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 50 ce 3a 77 03 24 0b 0b 05 21 04 ff 7f 21 04 ff 7f 00 00 00 ff ff ff ff 09 51 ce 3a 77 03 24 01 0b 05 10 40 21 04 10 40 10 40 21 04 00 ff ff ff ff 09 52 ce 3a 77 03 24 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 53 ce 3a 77 03 24 01 0b 04 d4 00 ff 7f 00 00 ff 7f 84 68 00 ff ff ff ff 09 54 ce 3a 77 03 24 01 0b 05 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 04 d4 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 84 68 ff 7f 00 01 08 09 00 00 00 02 18 41 3f 05 05 00 00 00 4a 61 73 6f 6e 05 00 00 00 41 6c 61 6d 61 e8 4d 60 01 e8 4d 60 01 48 00 00 00 3b 00 17 03 02 a1 3f 3f 05 07 00 00 00 46 61 6c 61 69 6d 61 06 00 00 00 4d 6f 6b 65 6e 69 9e 05 00 00 9e 05 00 00 00 04 00 00 30 00 18 03 02 e5 a0 c9 05 04 00 00 00 4a 6f 68 6e 07 00 00 00 54 75 69 6c 61 67 69 e8 4d 60 01 e8 4d 60 01 10 00 00 00 10 00 1c 04 02 a1 3f 3f 05 07 00 00 00 46 61 6c 61 69 6d 61 06 00 00 00 4d 6f 6b 65 6e 69 9e 05 00 00 9e 05 00 00 00 04 00 00 30 00 18 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 bb 07 0b 01 08 09 00 00 00 02 17 80 b3 03 04 00 00 00 41 64 61 6d 09 00 00 00 4d 61 72 75 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 24 00 00 00 8f 00 21 03 02 2e 08 b5 03 06 00 00 00 4e 69 6b 6f 6c 61 09 00 00 00 4b 72 73 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 8e 00 1a 03 02 6f a2 39 77 07 00 00 00 41 6e 64 72 69 6a 61 0a 00 00 00 42 75 6c 61 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 00 00 00 7c 00 13 04 02 6f d8 3b 77 06 00 00 00 41 6e 64 72 65 6a 07 00 00 00 4b 6f 73 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 6b 00 13 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 bb 07 0b 13 00 00 00 ff ff ff ff 01 e9 4d 60 01 ff ff ff ff 00 ff ff ff ff 01 2c 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 36 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 28 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 29 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 2f 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 8c 51 3c 77 ff ff ff ff 00 ff ff ff ff 01 29 f7 37 77 ff ff ff ff 00 ff ff ff ff 01 35 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 27 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 08 d4 3a 77 ff ff ff ff 00 ff ff ff ff 01 26 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 2d 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 2e 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 30 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 31 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 32 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 33 2e 62 01 ff ff ff ff 00 ff ff ff ff 01 34 2e 62 01 ff ff ff ff 00 08 f5 00 00 00 06 50 bc 01 ff 2a 38 77 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff d4 00 ff 7f 00 00 56 15 ff 7f 00 00 00 00 00 00 00 00 ff ff ff ff 00 00 00 00 00 00 00 00 01 08 09 00 00 00 02 17 80 b3 03 04 00 00 00 41 64 61 6d 09 00 00 00 4d 61 72 75 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 24 00 00 00 8f 00 21 03 02 2e 08 b5 03 06 00 00 00 4e 69 6b 6f 6c 61 09 00 00 00 4b 72 73 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 8e 00 1a 03 02 6f a2 39 77 07 00 00 00 41 6e 64 72 69 6a 61 0a 00 00 00 42 75 6c 61 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 00 00 00 7c 00 13 04 02 6f d8 3b 77 06 00 00 00 41 6e 64 72 65 6a 07 00 00 00 4b 6f 73 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 6b 00 13 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 01 08 09 00 00 00 02 17 80 b3 03 04 00 00 00 41 64 61 6d 09 00 00 00 4d 61 72 75 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 24 00 00 00 8f 00 21 03 02 2e 08 b5 03 06 00 00 00 4e 69 6b 6f 6c 61 09 00 00 00 4b 72 73 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 8e 00 1a 03 02 6f a2 39 77 07 00 00 00 41 6e 64 72 69 6a 61 0a 00 00 00 42 75 6c 61 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 00 00 00 7c 00 13 04 02 6f d8 3b 77 06 00 00 00 41 6e 64 72 65 6a 07 00 00 00 4b 6f 73 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 6b 00 13 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 00 00 00 00 08 f6 00 00 00 63 d3 19 03 00 2b 38 77 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff d4 00 ff 7f 00 00 56 15 ff 7f 00 00 00 00 00 00 00 00 ff ff ff ff 00 00 00 00 00 00 00 00 01 08 09 00 00 00 02 17 80 b3 03 04 00 00 00 41 64 61 6d 09 00 00 00 4d 61 72 75 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 24 00 00 00 8f 00 21 03 02 2e 08 b5 03 06 00 00 00 4e 69 6b 6f 6c 61 09 00 00 00 4b 72 73 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 8e 00 1a 03 02 6f a2 39 77 07 00 00 00 41 6e 64 72 69 6a 61 0a 00 00 00 42 75 6c 61 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 00 00 00 7c 00 13 04 02 6f d8 3b 77 06 00 00 00 41 6e 64 72 65 6a 07 00 00 00 4b 6f 73 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 6b 00 13 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 01 08 09 00 00 00 02 17 80 b3 03 04 00 00 00 41 64 61 6d 09 00 00 00 4d 61 72 75 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 24 00 00 00 8f 00 21 03 02 2e 08 b5 03 06 00 00 00 4e 69 6b 6f 6c 61 09 00 00 00 4b 72 73 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 8e 00 1a 03 02 6f a2 39 77 07 00 00 00 41 6e 64 72 69 6a 61 0a 00 00 00 42 75 6c 61 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 00 00 00 7c 00 13 04 02 6f d8 3b 77 06 00 00 00 41 6e 64 72 65 6a 07 00 00 00 4b 6f 73 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 6b 00 13 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 00 00 00 00 08 f7 00 00 00 cf 13 b2 03 01 2b 38 77 24 02 00 00 70 00 00 00 03 00 00 00 6c db 13 00 01 60 c0 7e 40 7f 65 64 8a 7f 11 8b 09 00 50 00 56 00 7b db 13 00 03 00 00 00 74 00 00 00 17 00 00 00 3e 00 00 00 6f 00 00 00 ff ff ff ff 09 0b ff 01 00 02 04 0a 0c 05 f5 14 c0 7f c0 7f f5 14 8a 7f 00 ff ff ff ff 09 30 00 02 00 02 04 02 0c 05 8c 00 a9 10 ff 7f 31 11 ff 7f 00 ff ff ff ff 09 1a 15 02 00 01 04 0c 0d 04 a9 10 ff 7f ff 7f 31 11 ff 7f 00 ff ff ff ff 09 1b 15 02 00 02 04 01 0c 04 b6 15 ff 7f ff 7f b6 15 ff 7f 00 ff ff ff ff 09 1c 15 02 00 02 04 0a 0b 05 00 64 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 1d 15 02 00 01 04 08 0c 04 00 64 ff 7f ff 7f 84 68 ff 7f 00 ff ff ff ff 09 54 21 06 00 01 04 01 0e 03 d6 11 ff 7f ff 7f b6 15 ff 7f 00 ff ff ff ff 09 6b d2 10 00 01 04 30 0d 03 d4 00 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 0d 99 57 00 02 04 30 0c 04 00 70 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 7c a0 57 00 03 04 01 0c 05 00 64 ff 7f ff 7f 86 4c ff 7f 00 ff ff ff ff 09 80 a1 57 00 02 04 08 0c 05 ff 7f 00 70 00 70 ff 7f 65 64 00 ff ff ff ff 09 84 a1 57 00 02 04 30 0c 05 ff 7f 21 04 21 04 00 00 ff 7f 00 ff ff ff ff 09 87 a1 57 00 01 04 01 0d 04 ff 7f d4 00 d4 00 ff 7f f5 14 00 ff ff ff ff 09 93 a1 57 00 01 04 01 0c 04 00 70 ff 7f ff 7f 65 64 31 11 00 ff ff ff ff 09 96 a1 57 00 02 04 01 0c 04 ff 7f 5a 01 5a 01 ff 7f 56 15 00 ff ff ff ff 09 b7 a8 57 00 01 04 19 0d 03 78 19 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 e9 a8 57 00 01 04 01 0d 03 fd 2a a9 10 a9 10 fd 2a ab 08 00 ff ff ff ff 09 cf ac 57 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 18 ad 57 00 01 04 31 0d 03 78 19 bc 21 ff 7f 31 11 ff 7f 00 ff ff ff ff 09 b3 b1 57 00 03 04 01 0b 05 90 00 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 56 ba 57 00 02 04 01 0c 05 d4 00 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 66 c9 57 00 03 04 01 0b 06 c0 7f d4 00 d4 00 8a 7f 56 15 00 ff ff ff ff 09 6d c9 57 00 03 04 01 0b 05 ff 7f 5a 01 5a 01 ff 7f b6 15 00 ff ff ff ff 09 74 c9 57 00 01 04 38 0d 03 d4 00 ff 7f ff 7f f5 14 ff 7f 00 ff ff ff ff 09 8b cc 57 00 03 04 02 0b 05 ff 7f 5a 01 5a 01 ff 7f b6 15 00 ff ff ff ff 09 78 cd 57 00 03 04 01 0b 06 00 70 06 02 21 04 65 64 ce 1e 00 ff ff ff ff 09 3a ce 57 00 03 04 0a 0b 06 00 58 ff 7f ff 7f 86 4c ff 7f 00 ff ff ff ff 09 5f cf 57 00 02 04 19 0c 04 7f 3f ff 7f ff 7f 7d 26 ff 7f 00 ff ff ff ff 09 63 cf 57 00 03 04 24 0b 05 5a 01 21 04 21 04 b6 15 84 0c 00 ff ff ff ff 09 fa d0 57 00 02 04 01 0b 05 1f 33 ff 7f ff 7f 7d 26 ff 7f 00 ff ff ff ff 09 fc d0 57 00 02 04 03 0b 05 d4 00 40 7f 40 7f 56 15 8a 7f 00 ff ff ff ff 09 00 d1 57 00 02 04 02 0b 05 00 64 c0 7f ff 7f 86 4c ff 7f 00 ff ff ff ff 09 02 d1 57 00 02 04 0a 0b 05 90 00 ff 7f ff 7f f5 14 ff 7f 00 ff ff ff ff 09 05 d1 57 00 02 04 1b 0b 05 ff 7f 00 70 00 70 ff 7f 65 64 00 ff ff ff ff 09 06 d1 57 00 02 04 01 0b 05 ff 7f 8c 00 8c 00 ff 7f 65 64 00 ff ff ff ff 09 1b d5 57 00 02 04 24 0c 05 8c 00 ff 7f ff 7f fd 2a f5 14 00 ff ff ff ff 09 a2 d8 57 00 01 04 01 0d 03 5a 01 ff 7f ff 7f 3b 19 ff 7f 00 ff ff ff ff 09 fc 18 58 00 01 04 01 0d 03 00 64 21 04 21 04 84 68 84 0c 00 ff ff ff ff 09 a4 26 58 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 18 2f 58 00 03 04 04 0b 06 ff 7f d4 00 d4 00 ff 7f 56 15 00 ff ff ff ff 09 39 51 58 00 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 4e 3e b2 03 03 04 01 0b 05 00 70 d4 00 d4 00 65 64 56 15 00 ff ff ff ff 09 ae 74 b2 03 03 04 01 0b 05 d4 00 ff 7f ff 7f 56 15 8a 7f 00 ff ff ff ff 09 79 7c b2 03 03 04 29 0b 05 5a 01 7d 26 5a 01 7d 26 ff 7f 00 ff ff ff ff 09 be df b2 03 03 04 02 0b 05 c0 7f 21 04 21 04 48 7f 00 00 00 ff ff ff ff 09 41 e2 b2 03 03 04 1b 0b 06 ff 7f a9 10 a9 10 ff 7f ab 08 00 ff ff ff ff 09 f9 e6 b2 03 03 04 01 0b 06 c0 7f d4 00 c0 7f 8a 7f 56 15 00 ff ff ff ff 09 93 32 b3 03 03 04 0a 0b 05 5a 01 ff 7f ff 7f b6 15 ff 7f 00 ff ff ff ff 09 9c 32 b3 03 03 04 30 0b 05 21 04 ff 7f ff 7f 84 0c ff 7f 00 ff ff ff ff 09 a6 32 b3 03 03 04 15 0b 05 00 70 21 04 ff 7f 65 64 ff 7f 00 ff ff ff ff 09 b0 32 b3 03 03 04 19 0b 05 c0 7f ff 01 ff 01 8a 7f f7 1d 00 ff ff ff ff 09 b9 32 b3 03 03 04 01 0b 06 ff 7f 90 00 90 00 ff 7f 56 15 00 ff ff ff ff 09 be 32 b3 03 02 04 24 0b 05 00 78 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 c4 32 b3 03 03 04 10 0b 05 c0 7f 5a 01 5a 01 8a 7f b6 15 00 ff ff ff ff 09 c9 32 b3 03 03 04 19 0c 05 0f 27 ff 7f ff 7f cc 2a ff 7f 00 ff ff ff ff 09 ea 89 b3 03 03 04 0a 0b 06 00 70 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 f0 89 b3 03 03 04 01 0b 06 ff 7f 8c 00 8c 00 ff 7f 31 11 00 ff ff ff ff 09 f6 89 b3 03 03 04 12 0b 06 00 58 ff 7f ff 7f 86 4c ff 7f 00 ff ff ff ff 09 fc 89 b3 03 03 04 30 0b 06 00 70 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 02 8a b3 03 03 04 25 0b 06 c0 7f 21 04 21 04 8a 7f 84 0c 00 ff ff ff ff 09 f3 fa b3 03 03 04 02 0b 06 5a 01 ff 7f 00 70 b6 15 ff 7f 00 ff ff ff ff 09 00 42 b4 03 03 04 03 0b 06 86 02 ff 7f ff 7f cc 2a ff 7f 00 ff ff ff ff 09 09 42 b4 03 02 04 01 0b 05 c0 7f 21 04 21 04 8a 7f 84 0c 00 ff ff ff ff 09 10 42 b4 03 03 04 11 0b 05 21 04 6f 6c 6f 6c 65 64 ff 7f 00 ff ff ff ff 09 b3 cd b4 03 02 04 01 0b 06 d4 00 ff 7f 00 00 56 15 ff 7f 00 ff ff ff ff 09 f5 d1 b4 03 03 04 01 0b 05 5a 01 ff 7f ff 7f b6 15 ff 7f 00 ff ff ff ff 09 0f 13 b5 03 02 04 24 0c 04 c0 7f b6 11 b6 11 8a 7f 65 64 00 ff ff ff ff 09 68 1b b5 03 03 04 02 0b 05 00 70 00 70 00 70 ff 7f 65 64 00 ff ff ff ff 09 d7 78 b5 03 03 04 09 0b 05 90 00 00 64 00 64 84 68 3b 19 00 ff ff ff ff 09 89 d7 b5 03 01 05 0d 0b 05 00 64 ff 7f ff 7f 84 68 ff 7f 00 ff ff ff ff 09 dd dc b5 03 01 05 03 0b 05 d4 00 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 eb dc b5 03 01 05 01 0b 05 7f 3f ff 7f ff 7f 7d 26 ff 7f 00 ff ff ff ff 09 a8 e6 35 77 01 04 01 0d 03 8a 7f d4 00 d4 00 8a 7f 31 11 00 ff ff ff ff 09 fe 02 36 77 02 04 01 0c 05 45 68 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 68 13 36 77 03 04 01 0b 05 8c 00 ff 7f 00 70 ab 08 84 68 00 ff ff ff ff 09 84 ea 36 77 02 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 d8 9c 38 77 02 04 02 0b 05 b6 15 c0 7f c0 7f b6 15 88 73 00 ff ff ff ff 09 8d 21 39 77 03 24 24 0b 05 d4 00 ff 7f ff 7f f5 14 ff 7f 00 ff ff ff ff 09 16 3c 39 77 02 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 a9 a2 39 77 02 04 02 0c 05 c9 6e 8c 00 8c 00 c9 6e f5 14 00 ff ff ff ff 09 2c d4 39 77 01 24 04 0d 03 d4 00 ff 7f ff 7f 56 15 ff 7f 00 ff ff ff ff 09 41 d4 39 77 02 24 19 0c 03 00 64 ff 7f ff 7f 84 68 56 15 00 ff ff ff ff 09 43 d4 39 77 02 24 0e 0c 03 00 64 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 45 d4 39 77 03 24 02 0b 04 fd 2a 31 11 31 11 fd 2a 31 11 00 ff ff ff ff 09 47 d4 39 77 03 24 19 0b 03 84 68 ff 7f 21 04 84 68 ff 7f 00 ff ff ff ff 09 e6 d7 39 77 02 04 01 0c 05 f7 30 ff 7f ff 7f f7 30 ff 7f 00 ff ff ff ff 09 ab 89 3a 77 03 04 19 0b 05 c0 7f 5a 01 5a 01 b0 77 9c 1d 00 ff ff ff ff 09 ba d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 9e 4b 08 21 00 ff ff ff ff 09 d2 d1 3a 77 03 24 01 0b 04 ab 08 ff 7f ff 7f ab 08 ff 7f 00 ff ff ff ff 09 d4 d1 3a 77 03 24 19 0b 04 00 70 ff 7f ff 7f 65 64 ff 7f 00 ff ff ff ff 09 d5 d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 d6 d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 d9 d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 f7 1d ff 7f 00 ff ff ff ff 09 db d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 dc d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 de d1 3a 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 f8 26 3b 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 12 2c 3b 77 03 24 09 0b 04 ff 7f 00 70 1f 33 ff 7f 65 64 00 ff ff ff ff 09 a0 6d 3b 77 03 04 04 0c 05 8a 7f 84 0c 84 0c 8a 7f 84 0c 00 ff ff ff ff 09 cd 82 3b 77 02 04 02 0c 05 21 04 ff 7f ff 7f 84 0c ff 7f 00 ff ff ff ff 09 eb b3 3b 77 03 24 0e 0c 03 ff 7f 5a 01 5a 01 ff 7f b6 15 00 ff ff ff ff 09 ec b3 3b 77 03 24 01 0b 05 db 1d ff 7f ff 7f db 1d ff 7f 00 ff ff ff ff 09 f1 b3 3b 77 03 04 01 0c 05 db 1d ff 7f ff 7f db 1d ff 7f 00 ff ff ff ff 09 72 af 3c 77 03 24 02 0b 05 00 64 21 04 21 04 84 68 84 0c 00 ff ff ff ff 09 12 be 3c 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 13 be 3c 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 14 be 3c 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 15 be 3c 77 02 24 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 45 24 3e 77 03 24 04 0b 03 8a 7f 84 0c 84 0c 8a 7f 84 0c 00 ff ff ff ff 09 64 24 3e 77 03 24 38 0e 03 84 0c 8a 7f 8a 7f 84 0c 8a 7f 00 ff ff ff ff 09 b5 27 3e 77 02 04 01 0c 05 d4 00 ff 7f ff 7f ff 7f 56 15 00 01 08 09 00 00 00 02 a0 bb 54 77 00 00 00 00 11 00 00 00 44 65 6a 61 6e 20 53 61 76 69 c4 87 65 76 69 c4 87 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 05 02 a1 bb 54 77 00 00 00 00 12 00 00 00 50 72 65 64 72 61 67 20 4d 69 6a 61 74 6f 76 69 c4 87 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 05 02 6d ac 0c 00 05 00 00 00 4d 69 72 6b 6f 09 00 00 00 56 75 c4 8d 69 6e 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 00 00 00 00 00 00 05 02 4f 55 58 00 06 00 00 00 53 74 65 76 61 6e 08 00 00 00 4a 6f 76 65 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 7d 00 24 01 02 97 3c b2 03 06 00 00 00 53 74 65 66 61 6e 06 00 00 00 53 61 76 69 c4 87 22 03 00 00 22 03 00 00 10 00 00 00 78 00 23 02 02 17 80 b3 03 04 00 00 00 41 64 61 6d 09 00 00 00 4d 61 72 75 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 24 00 00 00 8f 00 21 03 02 2e 08 b5 03 06 00 00 00 4e 69 6b 6f 6c 61 09 00 00 00 4b 72 73 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 8e 00 1a 03 02 6f a2 39 77 07 00 00 00 41 6e 64 72 69 6a 61 0a 00 00 00 42 75 6c 61 74 6f 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 00 00 00 7c 00 13 04 02 6f d8 3b 77 06 00 00 00 41 6e 64 72 65 6a 07 00 00 00 4b 6f 73 74 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 6b 00 13 04 03 00 00 00 07 0d 87 01 00 ff ff ff ff eb 07 eb 07 09 00 07 5a 00 00 00 ff ff ff ff ea 07 ec 07 09 00 07 8c db 13 00 ff ff ff ff ec 07 ec 07 09 00 00 00 00 00 00 00 00 00 d7 07 d7 07 8b 07 0f 01 08 09 00 00 00 02 06 f2 3a 77 06 00 00 00 41 72 6d 69 73 61 04 00 00 00 4b 75 c4 8d cf 13 b2 03 cf 13 b2 03 00 40 00 00 73 00 22 02 02 06 de 38 77 06 00 00 00 4d 65 64 69 6e 61 07 00 00 00 44 65 c5 a1 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 40 00 00 87 00 20 03 02 86 1a 3b 77 05 00 00 00 4d 61 c5 a1 61 0b 00 00 00 54 6f 6d 61 c5 a1 65 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 80 24 00 00 86 00 12 03 02 b9 26 3b 77 06 00 00 00 4a 65 6c 65 6e 61 0a 00 00 00 4e 69 6b c4 8d 65 76 69 c4 87 cf 13 b2 03 cf 13 b2 03 40 00 00 00 5e 00 12 04 02 0d 29 3b 77 05 00 00 00 44 75 6e 6a 61 08 00 00 00 42 6f 6a 61 6e 69 c4 87 cf 13 b2 03 cf 13 b2 03 00 08 00 00 5c 00 12 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 03 00 00 00 07 69 6a 3a 77 ff ff ff ff eb 07 eb 07 09 00 07 24 d9 39 77 ff ff ff ff ec 07 ec 07 09 00 07 5b 5c 38 77 ff ff ff ff ec 07 ec 07 09 00 00 00 00 00 00 00 00 00 dc 07 dc 07 8b 07 0e 21 00 00 00 ff ff ff ff 01 6c db 13 00 ff ff ff ff 05 ff ff ff ff 01 2b 00 02 00 ff ff ff ff 01 ff ff ff ff 01 0f ff 01 00 ff ff ff ff 00 ff ff ff ff 01 ed 97 57 00 ff ff ff ff 00 ff ff ff ff 01 02 15 02 00 ff ff ff ff 01 ff ff ff ff 01 eb 97 57 00 ff ff ff ff 01 ff ff ff ff 01 08 15 02 00 ff ff ff ff 00 ff ff ff ff 01 89 a1 57 00 ff ff ff ff 01 ff ff ff ff 01 c5 97 57 00 ff ff ff ff 00 ff ff ff ff 01 86 a1 57 00 ff ff ff ff 00 ff ff ff ff 01 32 00 02 00 ff ff ff ff 00 ff ff ff ff 01 ec 97 57 00 ff ff ff ff 01 ff ff ff ff 01 ee 97 57 00 ff ff ff ff 01 ff ff ff ff 01 f3 97 57 00 ff ff ff ff 00 ff ff ff ff 01 01 15 02 00 ff ff ff ff 02 ff ff ff ff 01 1a ad 57 00 ff ff ff ff 01 ff ff ff ff 01 58 ba 57 00 ff ff ff ff 00 ff ff ff ff 01 6f c9 57 00 ff ff ff ff 00 ff ff ff ff 01 5a 19 58 00 ff ff ff ff 01 ff ff ff ff 01 1d d5 57 00 ff ff ff ff 00 ff ff ff ff 01 83 ee b2 03 ff ff ff ff 00 ff ff ff ff 01 af 32 b3 03 ff ff ff ff 00 ff ff ff ff 01 b5 b1 57 00 ff ff ff ff 00 ff ff ff ff 01 85 b6 57 00 ff ff ff ff 00 ff ff ff ff 01 eb a8 57 00 ff ff ff ff 01 ff ff ff ff 01 d8 45 b2 03 ff ff ff ff 00 ff ff ff ff 01 74 f2 57 00 ff ff ff ff 00 ff ff ff ff 01 b5 af 57 00 ff ff ff ff 00 ff ff ff ff 01 95 a1 57 00 ff ff ff ff 01 ff ff ff ff 01 50 3e b2 03 ff ff ff ff 00 ff ff ff ff 01 04 d1 57 00 ff ff ff ff 00 ff ff ff ff 01 fe d0 57 00 ff ff ff ff 00 ff ff ff ff 01 ab af 57 00 ff ff ff ff 00 08 f8 00 00 00 67 1a b2 03 02 2b 38 77 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff d4 00 ff 7f ff 7f f5 14 ff 7f 00 00 00 00 00 00 00 00 77 db 13 00 02 00 00 00 17 00 00 00 05 00 00 00 00 00 00 00 01 08 09 00 00 00 02 75 88 e4 04 06 00 00 00 52 6f 6d 61 69 6e 08 00 00 00 47 61 72 64 65 74 74 65 de 7a e4 04 de 7a e4 04 90 00 00 00 30 00 2b 03 02 8d 16 3c 77 06 00 00 00 4d 65 6c 76 69 6e 05 00 00 00 4c 65 64 65 65 de 7a e4 04 de 7a e4 04 00 40 00 00 29 00 1d 03 02 75 88 e4 04 06 00 00 00 52 6f 6d 61 69 6e 08 00 00 00 47 61 72 64 65 74 74 65 de 7a e4 04 de 7a e4 04 90 00 00 00 30 00 2b 04 02 8d 16 3c 77 06 00 00 00 4d 65 6c 76 69 6e 05 00 00 00 4c 65 64 65 65 de 7a e4 04 de 7a e4 04 00 40 00 00 29 00 1d 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 03 00 00 00 8b db 13 00 01 01 a9 65 02 00 01 01 1e 30 03 00 01 01 00 00 00 00 00 00 00 00 00 00 0b 01 08 09 00 00 00 02 75 88 e4 04 06 00 00 00 52 6f 6d 61 69 6e 08 00 00 00 47 61 72 64 65 74 74 65 de 7a e4 04 de 7a e4 04 90 00 00 00 30 00 2b 03 02 8d 16 3c 77 06 00 00 00 4d 65 6c 76 69 6e 05 00 00 00 4c 65 64 65 65 de 7a e4 04 de 7a e4 04 00 40 00 00 29 00 1d 03 02 75 88 e4 04 06 00 00 00 52 6f 6d 61 69 6e 08 00 00 00 47 61 72 64 65 74 74 65 de 7a e4 04 de 7a e4 04 90 00 00 00 30 00 2b 04 02 8d 16 3c 77 06 00 00 00 4d 65 6c 76 69 6e 05 00 00 00 4c 65 64 65 65 de 7a e4 04 de 7a e4 04 00 40 00 00 29 00 1d 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0b 00 00 00 00 08 f9 00 00 00 de 7a e4 04 03 2b 38 77 00 00 00 00 00 00 00 00 04 00 00 00 df 7a e4 04 ff 7f de 7b de 7b ff 7f 84 0c a4 29 00 00 00 00 00 00 e0 7a e4 04 02 00 00 00 0a 00 00 00 08 00 00 00 0f 00 00 00 ff ff ff ff 09 ef 7a e4 04 03 04 01 0b 03 ff 7f 00 70 00 70 ff 7f 00 70 00 ff ff ff ff 09 f2 7a e4 04 03 04 01 0b 03 1f 33 1f 33 21 04 c9 6e ff 7f 00 ff ff ff ff 09 f4 7a e4 04 03 04 01 0b 06 52 7e 21 04 21 04 52 7e 21 04 00 ff ff ff ff 09 f6 7a e4 04 03 04 01 0b 03 ff 7f 06 02 21 04 ce 1e ff 7f 00 ff ff ff ff 09 30 88 e4 04 03 04 2a 0b 03 00 70 00 70 21 04 84 68 84 0c 00 ff ff ff ff 09 33 88 e4 04 03 04 32 0b 06 1f 33 d4 00 d4 00 1f 33 ff 7f 00 ff ff ff ff 09 7b 88 e4 04 03 04 01 0b 03 00 72 ff 7f ff 7f 00 72 ff 7f 00 ff ff ff ff 09 9a 88 e4 04 03 04 0e 0b 03 ff 7f d2 39 d2 39 ff 7f d2 39 00 ff ff ff ff 09 a0 88 e4 04 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 a1 88 e4 04 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 a3 88 e4 04 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 b3 88 e4 04 03 04 01 0b 06 c0 7f 00 70 00 70 c0 7f 00 70 00 ff ff ff ff 09 97 8b e4 04 03 04 01 0b 06 d4 00 ff 7f 00 00 d4 00 ff 7f 00 ff ff ff ff 09 be 17 3b 77 03 24 0f 0b 03 8a 7f 31 11 31 11 8a 7f 31 11 00 ff ff ff ff 09 22 31 3c 77 03 24 01 0b 03 5a 6b df 7e df 7e ff 7f 29 1e 00 01 08 09 00 00 00 02 75 88 e4 04 06 00 00 00 52 6f 6d 61 69 6e 08 00 00 00 47 61 72 64 65 74 74 65 de 7a e4 04 de 7a e4 04 90 00 00 00 30 00 2b 03 02 8d 16 3c 77 06 00 00 00 4d 65 6c 76 69 6e 05 00 00 00 4c 65 64 65 65 de 7a e4 04 de 7a e4 04 00 40 00 00 29 00 1d 03 02 75 88 e4 04 06 00 00 00 52 6f 6d 61 69 6e 08 00 00 00 47 61 72 64 65 74 74 65 de 7a e4 04 de 7a e4 04 90 00 00 00 30 00 2b 04 02 8d 16 3c 77 06 00 00 00 4d 65 6c 76 69 6e 05 00 00 00 4c 65 64 65 65 de 7a e4 04 de 7a e4 04 00 40 00 00 29 00 1d 04 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 da 07 0b 01 08 09 00 00 00 02 bf be 54 77 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 05 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 da 07 0b 02 00 00 00 ff ff ff ff 01 e1 7a e4 04 ff ff ff ff 00 ff ff ff ff 01 df 7a e4 04 ff ff ff ff 00 08 fa 00 00 00 ec 7a e4 04 04 2b 38 77 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff d4 00 ff 7f ff 7f ff 7f 56 15 00 00 00 00 00 00 00 00 50 dd 52 00 02 00 00 00 07 00 00 00 08 00 00 00 00 00 00 00 01 08 09 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 a6 07 a9 07 a6 07 0b 01 08 09 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 02 ff ff ff ff 00 00 00 00 00 00 00 00 ff ff ff ff ff ff ff ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 a6 07 a9 07 a6 07 0b 00 00 00 00 e2 09 00 00 a4 63 02 00 d6 63 02 00 d7 63 02 00 d8 63 02 00 d9 63 02 00 da 63 02 00 db 63 02 00 dc 63 02 00 dd 63 02 00 0e b8 b7 00 0f b8 b7 00 10 b8 b7 00 11 b8 b7 00 12 b8 b7 00 13 b8 b7 00 14 b8 b7 00 15 b8 b7 00 16 b8 b7 00 17 b8 b7 00 18 b8 b7 00 19 b8 b7 00 1a b8 b7 00 1b b8 b7 00 1c b8 b7 00 1d b8 b7 00 1e b8 b7 00 1f b8 b7 00 20 b8 b7 00 21 b8 b7 00 22 b8 b7 00 24 b8 b7 00 25 b8 b7 00 26 b8 b7 00 27 b8 b7 00 28 b8 b7 00 29 b8 b7 00 2a b8 b7 00 2b b8 b7 00 2c b8 b7 00 2d b8 b7 00 2e b8 b7 00 2f b8 b7 00 30 b8 b7 00 31 b8 b7 00 32 b8 b7 00 33 b8 b7 00 34 b8 b7 00 35 b8 b7 00 36 b8 b7 00 37 b8 b7 00 38 b8 b7 00 39 b8 b7 00 3a b8 b7 00 3b b8 b7 00 3c b8 b7 00 3d b8 b7 00 3e b8 b7 00 e6 50 b8 00 e7 50 b8 00 e8 50 b8 00 e9 50 b8 00 ea 50 b8 00 eb 50 b8 00 ec 50 b8 00 ed 50 b8 00 ee 50 b8 00 ef 50 b8 00 f0 50 b8 00 f1 50 b8 00 f2 50 b8 00 f3 50 b8 00 f4 50 b8 00 f5 50 b8 00 f6 50 b8 00 f7 50 b8 00 f8 50 b8 00 f9 50 b8 00 fa 50 b8 00 fb 50 b8 00 fc 50 b8 00 fd 50 b8 00 fe 50 b8 00 ff 50 b8 00 00 51 b8 00 b0 67 b8 00 b1 67 b8 00 b2 67 b8 00 b3 67 b8 00 b4 67 b8 00 b5 67 b8 00 b6 67 b8 00 b7 67 b8 00 b8 67 b8 00 b9 67 b8 00 ba 67 b8 00 bb 67 b8 00 bc 67 b8 00 bd 67 b8 00 be 67 b8 00 bf 67 b8 00 c0 67 b8 00 c1 67 b8 00 c2 67 b8 00 c3 67 b8 00 c4 67 b8 00 c5 67 b8 00 c6 67 b8 00 c7 67 b8 00 c8 67 b8 00 c9 67 b8 00 ca 67 b8 00 cb 67 b8 00 cc 67 b8 00 cd 67 b8 00 ce 67 b8 00 cf 67 b8 00 d0 67 b8 00 d1 67 b8 00 d2 67 b8 00 d3 67 b8 00 d4 67 b8 00 d5 67 b8 00 d6 67 b8 00 d7 67 b8 00 d8 67 b8 00 d9 67 b8 00 da 67 b8 00 db 67 b8 00 dc 67 b8 00 dd 67 b8 00 de 67 b8 00 df 67 b8 00 e0 67 b8 00 e1 67 b8 00 e2 67 b8 00 e3 67 b8 00 59 88 b8 00 5a 88 b8 00 5b 88 b8 00 5c 88 b8 00 5d 88 b8 00 5e 88 b8 00 5f 88 b8 00 60 88 b8 00 61 88 b8 00 62 88 b8 00 63 88 b8 00 64 88 b8 00 65 88 b8 00 66 88 b8 00 67 88 b8 00 68 88 b8 00 69 88 b8 00 6a 88 b8 00 6b 88 b8 00 6c 88 b8 00 6d 88 b8 00 6e 88 b8 00 6f 88 b8 00 70 88 b8 00 71 88 b8 00 72 88 b8 00 73 88 b8 00 74 88 b8 00 75 88 b8 00 76 88 b8 00 77 88 b8 00 78 88 b8 00 79 88 b8 00 7a 88 b8 00 7b 88 b8 00 7c 88 b8 00 7d 88 b8 00 7e 88 b8 00 7f 88 b8 00 80 88 b8 00 81 88 b8 00 82 88 b8 00 83 88 b8 00 84 88 b8 00 85 88 b8 00 86 88 b8 00 87 88 b8 00 88 88 b8 00 89 88 b8 00 8a 88 b8 00 8b 88 b8 00 8c 88 b8 00 8d 88 b8 00 8f 88 b8 00 91 88 b8 00 92 88 b8 00 93 88 b8 00 94 88 b8 00 95 88 b8 00 96 88 b8 00 97 88 b8 00 98 88 b8 00 99 88 b8 00 9a 88 b8 00 9b 88 b8 00 9c 88 b8 00 9d 88 b8 00 9e 88 b8 00 9f 88 b8 00 a0 88 b8 00 a1 88 b8 00 a2 88 b8 00 a3 88 b8 00 ae 88 b8 00 af 88 b8 00 b0 88 b8 00 b1 88 b8 00 b2 88 b8 00 b3 88 b8 00 b4 88 b8 00 b5 88 b8 00 b6 88 b8 00 b7 88 b8 00 b8 88 b8 00 b9 88 b8 00 ba 88 b8 00 bb 88 b8 00 bc 88 b8 00 bd 88 b8 00 be 88 b8 00 bf 88 b8 00 c0 88 b8 00 c1 88 b8 00 c2 88 b8 00 c3 88 b8 00 c4 88 b8 00 c5 88 b8 00 c6 88 b8 00 c7 88 b8 00 c8 88 b8 00 c9 88 b8 00 ca 88 b8 00 cb 88 b8 00 cc 88 b8 00 da 88 b8 00 db 88 b8 00 dc 88 b8 00 dd 88 b8 00 de 88 b8 00 df 88 b8 00 e0 88 b8 00 e1 88 b8 00 e2 88 b8 00 e3 88 b8 00 e4 88 b8 00 e5 88 b8 00 e6 88 b8 00 e7 88 b8 00 e8 88 b8 00 e9 88 b8 00 ee 88 b8 00 ef 88 b8 00 f0 88 b8 00 f1 88 b8 00 f2 88 b8 00 f3 88 b8 00 f4 88 b8 00 f5 88 b8 00 f6 88 b8 00 f7 88 b8 00 f8 88 b8 00 f9 88 b8 00 00 89 b8 00 01 89 b8 00 02 89 b8 00 03 89 b8 00 04 89 b8 00 05 89 b8 00 06 89 b8 00 07 89 b8 00 08 89 b8 00 09 89 b8 00 0a 89 b8 00 0b 89 b8 00 0c 89 b8 00 0d 89 b8 00 0e 89 b8 00 0f 89 b8 00 10 89 b8 00 11 89 b8 00 12 89 b8 00 13 89 b8 00 14 89 b8 00 15 89 b8 00 16 89 b8 00 17 89 b8 00 18 89 b8 00 1d 89 b8 00 1e 89 b8 00 1f 89 b8 00 20 89 b8 00 21 89 b8 00 22 89 b8 00 23 89 b8 00 24 89 b8 00 25 89 b8 00 26 89 b8 00 28 89 b8 00 29 89 b8 00 2a 89 b8 00 2b 89 b8 00 2c 89 b8 00 2d 89 b8 00 2e 89 b8 00 2f 89 b8 00 30 89 b8 00 31 89 b8 00 32 89 b8 00 33 89 b8 00 34 89 b8 00 35 89 b8 00 36 89 b8 00 37 89 b8 00 38 89 b8 00 39 89 b8 00 3a 89 b8 00 3b 89 b8 00 3c 89 b8 00 3d 89 b8 00 3e 89 b8 00 3f 89 b8 00 40 89 b8 00 41 89 b8 00 42 89 b8 00 43 89 b8 00 44 89 b8 00 45 89 b8 00 46 89 b8 00 47 89 b8 00 48 89 b8 00 49 89 b8 00 4a 89 b8 00 4b 89 b8 00 4c 89 b8 00 4d 89 b8 00 4e 89 b8 00 4f 89 b8 00 50 89 b8 00 51 89 b8 00 52 89 b8 00 53 89 b8 00 54 89 b8 00 55 89 b8 00 56 89 b8 00 57 89 b8 00 58 89 b8 00 ae f7 c7 00 af f7 c7 00 b0 f7 c7 00 b1 f7 c7 00 b2 f7 c7 00 b3 f7 c7 00 b4 f7 c7 00 b5 f7 c7 00 d2 f7 c7 00 d3 f7 c7 00 d4 f7 c7 00 d5 f7 c7 00 d6 f7 c7 00 e1 f7 c7 00 e2 f7 c7 00 e3 f7 c7 00 e4 f7 c7 00 e5 f7 c7 00 e6 f7 c7 00 e7 f7 c7 00 e8 f7 c7 00 e9 f7 c7 00 0f f8 c7 00 10 f8 c7 00 11 f8 c7 00 12 f8 c7 00 13 f8 c7 00 14 f8 c7 00 15 f8 c7 00 16 f8 c7 00 17 f8 c7 00 18 f8 c7 00 19 f8 c7 00 1a f8 c7 00 1b f8 c7 00 1c f8 c7 00 1d f8 c7 00 85 f9 c7 00 86 f9 c7 00 87 f9 c7 00 88 f9 c7 00 89 f9 c7 00 8a f9 c7 00 8b f9 c7 00 8c f9 c7 00 8d f9 c7 00 8e f9 c7 00 8f f9 c7 00 90 f9 c7 00 94 f9 c7 00 95 f9 c7 00 96 f9 c7 00 97 f9 c7 00 98 f9 c7 00 99 f9 c7 00 c0 f9 c7 00 c1 f9 c7 00 c2 f9 c7 00 c3 f9 c7 00 c4 f9 c7 00 c5 f9 c7 00 c6 f9 c7 00 c7 f9 c7 00 c8 f9 c7 00 c9 f9 c7 00 ca f9 c7 00 10 fa c7 00 11 fa c7 00 12 fa c7 00 13 fa c7 00 14 fa c7 00 15 fa c7 00 16 fa c7 00 17 fa c7 00 18 fa c7 00 19 fa c7 00 34 fc c7 00 35 fc c7 00 36 fc c7 00 37 fc c7 00 38 fc c7 00 39 fc c7 00 3a fc c7 00 3b fc c7 00 3c fc c7 00 82 fc c7 00 83 fc c7 00 84 fc c7 00 85 fc c7 00 86 fc c7 00 87 fc c7 00 88 fc c7 00 89 fc c7 00 8a fc c7 00 8b fc c7 00 51 fd c7 00 52 fd c7 00 53 fd c7 00 54 fd c7 00 55 fd c7 00 56 fd c7 00 57 fd c7 00 58 fd c7 00 59 fd c7 00 5a fd c7 00 5b fd c7 00 5c fd c7 00 5d fd c7 00 5e fd c7 00 5f fd c7 00 60 fd c7 00 61 fd c7 00 62 fd c7 00 63 fd c7 00 64 fd c7 00 65 fd c7 00 66 fd c7 00 67 fd c7 00 68 fd c7 00 69 fd c7 00 7c fd c7 00 85 fd c7 00 86 fd c7 00 87 fd c7 00 88 fd c7 00 89 fd c7 00 8a fd c7 00 8b fd c7 00 8c fd c7 00 8d fd c7 00 8e fd c7 00 90 fd c7 00 91 fd c7 00 92 fd c7 00 93 fd c7 00 94 fd c7 00 95 fd c7 00 96 fd c7 00 97 fd c7 00 98 fd c7 00 99 fd c7 00 9a fd c7 00 9b fd c7 00 9c fd c7 00 9d fd c7 00 9e fd c7 00 9f fd c7 00 a0 fd c7 00 a9 fd c7 00 aa fd c7 00 ab fd c7 00 ac fd c7 00 ad fd c7 00 ae fd c7 00 af fd c7 00 b0 fd c7 00 b1 fd c7 00 b5 fd c7 00 b6 fd c7 00 b7 fd c7 00 b8 fd c7 00 b9 fd c7 00 ba fd c7 00 bb fd c7 00 bc fd c7 00 bd fd c7 00 be fd c7 00 bf fd c7 00 c0 fd c7 00 c1 fd c7 00 c2 fd c7 00 c3 fd c7 00 c4 fd c7 00 c5 fd c7 00 c6 fd c7 00 c7 fd c7 00 c8 fd c7 00 c9 fd c7 00 ca fd c7 00 cb fd c7 00 cc fd c7 00 f3 fd c7 00 f4 fd c7 00 f5 fd c7 00 f6 fd c7 00 f7 fd c7 00 f8 fd c7 00 f9 fd c7 00 fa fd c7 00 fb fd c7 00 fc fd c7 00 fd fd c7 00 fe fd c7 00 ff fd c7 00 00 fe c7 00 01 fe c7 00 02 fe c7 00 03 fe c7 00 04 fe c7 00 05 fe c7 00 06 fe c7 00 07 fe c7 00 08 fe c7 00 09 fe c7 00 0a fe c7 00 0b fe c7 00 0c fe c7 00 0d fe c7 00 0e fe c7 00 0f fe c7 00 10 fe c7 00 11 fe c7 00 12 fe c7 00 13 fe c7 00 14 fe c7 00 15 fe c7 00 16 fe c7 00 17 fe c7 00 41 fe c7 00 42 fe c7 00 43 fe c7 00 44 fe c7 00 45 fe c7 00 46 fe c7 00 47 fe c7 00 48 fe c7 00 49 fe c7 00 4a fe c7 00 46 01 c8 00 47 01 c8 00 48 01 c8 00 49 01 c8 00 4a 01 c8 00 4b 01 c8 00 4c 01 c8 00 4d 01 c8 00 4e 01 c8 00 4f 01 c8 00 50 01 c8 00 51 01 c8 00 52 01 c8 00 53 01 c8 00 54 01 c8 00 55 01 c8 00 56 01 c8 00 57 01 c8 00 58 01 c8 00 59 01 c8 00 5a 01 c8 00 5b 01 c8 00 5c 01 c8 00 5d 01 c8 00 5e 01 c8 00 5f 01 c8 00 60 01 c8 00 61 01 c8 00 17 08 c8 00 18 08 c8 00 19 08 c8 00 1a 08 c8 00 1b 08 c8 00 1c 08 c8 00 1d 08 c8 00 28 53 c8 00 29 53 c8 00 2a 53 c8 00 2b 53 c8 00 2c 53 c8 00 2d 53 c8 00 2e 53 c8 00 2f 53 c8 00 30 53 c8 00 31 53 c8 00 c8 59 c8 00 c9 59 c8 00 ca 59 c8 00 cb 59 c8 00 cc 59 c8 00 cd 59 c8 00 ce 59 c8 00 cf 59 c8 00 d0 59 c8 00 d1 59 c8 00 d2 59 c8 00 d3 59 c8 00 d4 59 c8 00 d5 59 c8 00 d6 59 c8 00 d7 59 c8 00 d8 59 c8 00 d9 59 c8 00 da 59 c8 00 db 59 c8 00 dc 59 c8 00 dd 59 c8 00 de 59 c8 00 df 59 c8 00 e0 59 c8 00 e1 59 c8 00 e2 59 c8 00 e3 59 c8 00 e4 59 c8 00 e5 59 c8 00 ce 9a c8 00 cf 9a c8 00 d0 9a c8 00 d1 9a c8 00 d2 9a c8 00 d3 9a c8 00 d4 9a c8 00 d5 9a c8 00 d6 9a c8 00 d7 9a c8 00 d8 9a c8 00 d9 9a c8 00 da 9a c8 00 db 9a c8 00 dc 9a c8 00 dd 9a c8 00 de 9a c8 00 df 9a c8 00 e0 9a c8 00 e1 9a c8 00 e2 9a c8 00 e3 9a c8 00 64 c8 c8 00 65 c8 c8 00 66 c8 c8 00 67 c8 c8 00 68 c8 c8 00 69 c8 c8 00 6a c8 c8 00 6b c8 c8 00 6c c8 c8 00 7d c8 c8 00 7e c8 c8 00 0c f7 c8 00 0d f7 c8 00 0e f7 c8 00 0f f7 c8 00 10 f7 c8 00 11 f7 c8 00 12 f7 c8 00 13 f7 c8 00 14 f7 c8 00 15 f7 c8 00 16 f7 c8 00 17 f7 c8 00 18 f7 c8 00 19 f7 c8 00 1a f7 c8 00 1b f7 c8 00 1c f7 c8 00 1d f7 c8 00 1e f7 c8 00 1f f7 c8 00 20 f7 c8 00 21 f7 c8 00 22 f7 c8 00 23 f7 c8 00 24 f7 c8 00 25 f7 c8 00 26 f7 c8 00 ea 2d c9 00 eb 2d c9 00 ec 2d c9 00 ed 2d c9 00 ee 2d c9 00 ef 2d c9 00 f0 2d c9 00 f1 2d c9 00 f2 2d c9 00 f3 2d c9 00 f4 2d c9 00 f5 2d c9 00 4a 46 c9 00 4b 46 c9 00 4c 46 c9 00 14 7b c9 00 15 7b c9 00 16 7b c9 00 17 7b c9 00 18 7b c9 00 19 7b c9 00 1a 7b c9 00 1b 7b c9 00 1c 7b c9 00 1d 7b c9 00 1e 7b c9 00 1f 7b c9 00 20 7b c9 00 21 7b c9 00 93 b3 d5 00 94 b3 d5 00 95 b3 d5 00 96 b3 d5 00 97 b3 d5 00 98 b3 d5 00 99 b3 d5 00 9a b3 d5 00 9b b3 d5 00 9c b3 d5 00 9d b3 d5 00 9e b3 d5 00 9f b3 d5 00 a0 b3 d5 00 a1 b3 d5 00 a2 b3 d5 00 a3 b3 d5 00 a4 b3 d5 00 a5 b3 d5 00 a6 b3 d5 00 a7 b3 d5 00 a8 b3 d5 00 a9 b3 d5 00 b6 f1 e4 00 b7 f1 e4 00 b8 f1 e4 00 b9 f1 e4 00 ba f1 e4 00 bb f1 e4 00 bc f1 e4 00 bd f1 e4 00 be f1 e4 00 02 de e5 00 4a de e5 00 4b de e5 00 4c de e5 00 4d de e5 00 44 f3 e5 00 80 5b f4 00 81 5b f4 00 82 5b f4 00 83 5b f4 00 84 5b f4 00 85 5b f4 00 86 5b f4 00 87 5b f4 00 88 5b f4 00 a1 c2 f6 00 a5 c2 f6 00 af c2 f6 00 bb c2 f6 00 bc c2 f6 00 bd c2 f6 00 be c2 f6 00 bf c2 f6 00 c0 c2 f6 00 c1 c2 f6 00 c2 c2 f6 00 da c2 f6 00 78 c9 f6 00 79 c9 f6 00 7a c9 f6 00 7b c9 f6 00 81 c9 f6 00 82 c9 f6 00 83 c9 f6 00 84 c9 f6 00 85 c9 f6 00 86 c9 f6 00 87 c9 f6 00 88 c9 f6 00 89 c9 f6 00 8a c9 f6 00 8b c9 f6 00 8c c9 f6 00 8d c9 f6 00 8e c9 f6 00 8f c9 f6 00 90 c9 f6 00 91 c9 f6 00 92 c9 f6 00 93 c9 f6 00 94 c9 f6 00 95 c9 f6 00 96 c9 f6 00 97 c9 f6 00 98 c9 f6 00 99 c9 f6 00 9a c9 f6 00 9b c9 f6 00 9c c9 f6 00 9d c9 f6 00 9e c9 f6 00 9f c9 f6 00 a0 c9 f6 00 a1 c9 f6 00 a2 c9 f6 00 a3 c9 f6 00 a4 c9 f6 00 a5 c9 f6 00 a6 c9 f6 00 a7 c9 f6 00 a8 c9 f6 00 a9 c9 f6 00 aa c9 f6 00 ab c9 f6 00 ac c9 f6 00 ad c9 f6 00 ae c9 f6 00 af c9 f6 00 b0 c9 f6 00 b1 c9 f6 00 b2 c9 f6 00 b3 c9 f6 00 b4 c9 f6 00 b5 c9 f6 00 b6 c9 f6 00 b7 c9 f6 00 b8 c9 f6 00 b9 c9 f6 00 ba c9 f6 00 bb c9 f6 00 bc c9 f6 00 bd c9 f6 00 be c9 f6 00 bf c9 f6 00 c0 c9 f6 00 c1 c9 f6 00 c2 c9 f6 00 c3 c9 f6 00 c4 c9 f6 00 c5 c9 f6 00 c6 c9 f6 00 c7 c9 f6 00 c8 c9 f6 00 c9 c9 f6 00 ca c9 f6 00 cb c9 f6 00 cc c9 f6 00 cd c9 f6 00 ce c9 f6 00 cf c9 f6 00 d0 c9 f6 00 d1 c9 f6 00 8b 71 03 01 8c 71 03 01 8d 71 03 01 8e 71 03 01 8f 71 03 01 90 71 03 01 67 c7 12 01 68 c7 12 01 e6 5d 13 01 0b 61 13 01 0c 61 13 01 0d 61 13 01 0e 61 13 01 0f 61 13 01 10 61 13 01 11 61 13 01 12 61 13 01 13 61 13 01 88 bc 13 01 33 4d 22 01 34 4d 22 01 35 4d 22 01 36 4d 22 01 37 4d 22 01 38 4d 22 01 39 4d 22 01 3a 4d 22 01 3b 4d 22 01 3c 4d 22 01 3d 4d 22 01 3e 4d 22 01 3f 4d 22 01 40 4d 22 01 41 4d 22 01 42 4d 22 01 43 4d 22 01 44 4d 22 01 45 4d 22 01 46 4d 22 01 47 4d 22 01 48 4d 22 01 49 4d 22 01 4a 4d 22 01 4b 4d 22 01 4c 4d 22 01 4d 4d 22 01 2f 6d 31 01 30 6d 31 01 32 6d 31 01 33 6d 31 01 34 6d 31 01 35 6d 31 01 36 6d 31 01 37 6d 31 01 38 6d 31 01 39 6d 31 01 3a 6d 31 01 3b 6d 31 01 3c 6d 31 01 3d 6d 31 01 3e 6d 31 01 3f 6d 31 01 40 6d 31 01 41 6d 31 01 42 6d 31 01 43 6d 31 01 44 6d 31 01 45 6d 31 01 46 6d 31 01 47 6d 31 01 48 6d 31 01 49 6d 31 01 4a 6d 31 01 4b 6d 31 01 4c 6d 31 01 4d 6d 31 01 4e 6d 31 01 4f 6d 31 01 50 6d 31 01 51 6d 31 01 52 6d 31 01 53 6d 31 01 54 6d 31 01 55 6d 31 01 56 6d 31 01 57 6d 31 01 58 6d 31 01 59 6d 31 01 5a 6d 31 01 5b 6d 31 01 5c 6d 31 01 5d 6d 31 01 5e 6d 31 01 5f 6d 31 01 60 6d 31 01 61 6d 31 01 62 6d 31 01 63 6d 31 01 64 6d 31 01 65 6d 31 01 66 6d 31 01 67 6d 31 01 68 6d 31 01 69 6d 31 01 6a 6d 31 01 6b 6d 31 01 6c 6d 31 01 47 cf 38 01 32 cb 4f 01 33 cb 4f 01 34 cb 4f 01 35 cb 4f 01 70 44 5f 01 71 44 5f 01 72 44 5f 01 73 44 5f 01 74 44 5f 01 75 44 5f 01 76 44 5f 01 77 44 5f 01 78 44 5f 01 79 44 5f 01 7a 44 5f 01 7b 44 5f 01 7c 44 5f 01 7d 44 5f 01 7e 44 5f 01 7f 44 5f 01 80 44 5f 01 81 44 5f 01 82 44 5f 01 83 44 5f 01 84 44 5f 01 85 44 5f 01 86 44 5f 01 87 44 5f 01 88 44 5f 01 89 44 5f 01 8a 44 5f 01 8b 44 5f 01 8c 44 5f 01 8d 44 5f 01 8e 44 5f 01 8f 44 5f 01 90 44 5f 01 91 44 5f 01 92 44 5f 01 93 44 5f 01 94 44 5f 01 95 44 5f 01 96 44 5f 01 97 44 5f 01 98 44 5f 01 99 44 5f 01 9a 44 5f 01 9b 44 5f 01 9c 44 5f 01 9d 44 5f 01 9e 44 5f 01 9f 44 5f 01 a0 44 5f 01 a1 44 5f 01 a2 44 5f 01 a3 44 5f 01 a4 44 5f 01 a5 44 5f 01 a6 44 5f 01 a7 44 5f 01 a8 44 5f 01 a9 44 5f 01 aa 44 5f 01 ab 44 5f 01 ac 44 5f 01 ad 44 5f 01 ae 44 5f 01 af 44 5f 01 b0 44 5f 01 6f 49 5f 01 70 49 5f 01 71 49 5f 01 72 49 5f 01 73 49 5f 01 74 49 5f 01 75 49 5f 01 76 49 5f 01 77 49 5f 01 78 49 5f 01 79 49 5f 01 7a 49 5f 01 7b 49 5f 01 7c 49 5f 01 7d 49 5f 01 7e 49 5f 01 7f 49 5f 01 80 49 5f 01 45 5c 5f 01 46 5c 5f 01 47 5c 5f 01 48 5c 5f 01 49 5c 5f 01 4a 5c 5f 01 4b 5c 5f 01 4c 5c 5f 01 4d 5c 5f 01 4e 5c 5f 01 4f 5c 5f 01 50 5c 5f 01 51 5c 5f 01 52 5c 5f 01 53 5c 5f 01 54 5c 5f 01 a0 62 61 01 a1 62 61 01 a2 62 61 01 a3 62 61 01 a4 62 61 01 a5 62 61 01 a7 62 61 01 90 71 61 01 f5 df 61 01 f6 df 61 01 f7 df 61 01 f8 df 61 01 f9 df 61 01 fa df 61 01 fb df 61 01 40 2b 62 01 41 2b 62 01 42 2b 62 01 43 2b 62 01 44 2b 62 01 ec 2b 62 01 ed 2b 62 01 ee 2b 62 01 ef 2b 62 01 f0 2b 62 01 f1 2b 62 01 b5 8c 62 01 b6 8c 62 01 b7 8c 62 01 b8 8c 62 01 b9 8c 62 01 ba 8c 62 01 bb 8c 62 01 ba 8f 62 01 bb 8f 62 01 bc 8f 62 01 bd 8f 62 01 be 8f 62 01 bf 8f 62 01 c0 8f 62 01 c1 8f 62 01 c2 8f 62 01 c3 8f 62 01 c4 8f 62 01 c5 8f 62 01 c6 8f 62 01 fd 8f 62 01 fe 8f 62 01 ff 8f 62 01 00 90 62 01 01 90 62 01 02 90 62 01 03 90 62 01 04 90 62 01 05 90 62 01 30 92 62 01 31 92 62 01 32 92 62 01 33 92 62 01 34 92 62 01 35 92 62 01 18 9e 62 01 19 9e 62 01 1a 9e 62 01 1b 9e 62 01 1c 9e 62 01 1d 9e 62 01 1e 9e 62 01 1f 9e 62 01 20 9e 62 01 21 9e 62 01 22 9e 62 01 23 9e 62 01 24 9e 62 01 25 9e 62 01 26 9e 62 01 27 9e 62 01 28 9e 62 01 29 9e 62 01 2a 9e 62 01 2b 9e 62 01 2c 9e 62 01 2d 9e 62 01 2e 9e 62 01 2f 9e 62 01 30 9e 62 01 31 9e 62 01 32 9e 62 01 33 9e 62 01 34 9e 62 01 35 9e 62 01 36 9e 62 01 93 ce 62 01 90 98 63 01 91 98 63 01 92 98 63 01 93 98 63 01 94 98 63 01 95 98 63 01 96 98 63 01 97 98 63 01 98 98 63 01 99 98 63 01 9a 98 63 01 9b 98 63 01 9c 98 63 01 9d 98 63 01 9e 98 63 01 9f 98 63 01 a0 98 63 01 a1 98 63 01 a2 98 63 01 a3 98 63 01 a4 98 63 01 a5 98 63 01 a6 98 63 01 a7 98 63 01 a8 98 63 01 a9 98 63 01 aa 98 63 01 ab 98 63 01 ac 98 63 01 ad 98 63 01 ae 98 63 01 af 98 63 01 b0 98 63 01 b1 98 63 01 b2 98 63 01 b3 98 63 01 b4 98 63 01 b5 98 63 01 b6 98 63 01 b7 98 63 01 b8 98 63 01 b9 98 63 01 ba 98 63 01 bb 98 63 01 bc 98 63 01 bd 98 63 01 be 98 63 01 bf 98 63 01 c0 98 63 01 c1 98 63 01 c2 98 63 01 c3 98 63 01 c4 98 63 01 c5 98 63 01 c6 98 63 01 c7 98 63 01 c8 98 63 01 c9 98 63 01 ca 98 63 01 cb 98 63 01 cc 98 63 01 cd 98 63 01 ce 98 63 01 54 b5 63 01 55 b5 63 01 56 b5 63 01 57 b5 63 01 58 b5 63 01 59 b5 63 01 5a b5 63 01 5b b5 63 01 5c b5 63 01 5d b5 63 01 5e b5 63 01 5f b5 63 01 60 b5 63 01 1c 02 64 01 1d 02 64 01 1e 02 64 01 1f 02 64 01 20 02 64 01 21 02 64 01 22 02 64 01 23 02 64 01 24 02 64 01 25 02 64 01 26 02 64 01 27 02 64 01 28 02 64 01 29 02 64 01 2a 02 64 01 2b 02 64 01 2c 02 64 01 2d 02 64 01 2e 02 64 01 2f 02 64 01 dd 6b 64 01 de 6b 64 01 df 6b 64 01 e0 6b 64 01 e1 6b 64 01 e2 6b 64 01 e3 6b 64 01 e4 6b 64 01 e5 6b 64 01 e6 6b 64 01 e7 6b 64 01 e8 6b 64 01 e9 6b 64 01 ea 6b 64 01 eb 6b 64 01 ec 6b 64 01 ed 6b 64 01 ee 6b 64 01 ef 6b 64 01 f0 6b 64 01 f1 6b 64 01 f2 6b 64 01 f3 6b 64 01 f4 6b 64 01 f5 6b 64 01 f6 6b 64 01 f7 6b 64 01 f8 6b 64 01 f9 6b 64 01 fa 6b 64 01 fb 6b 64 01 fc 6b 64 01 fd 6b 64 01 fe 6b 64 01 ff 6b 64 01 00 6c 64 01 01 6c 64 01 02 6c 64 01 03 6c 64 01 04 6c 64 01 05 6c 64 01 06 6c 64 01 07 6c 64 01 08 6c 64 01 09 6c 64 01 0a 6c 64 01 0b 6c 64 01 0c 6c 64 01 0d 6c 64 01 0e 6c 64 01 0f 6c 64 01 10 6c 64 01 11 6c 64 01 12 6c 64 01 13 6c 64 01 14 6c 64 01 15 6c 64 01 16 6c 64 01 17 6c 64 01 18 6c 64 01 19 6c 64 01 1a 6c 64 01 1b 6c 64 01 1c 6c 64 01 1d 6c 64 01 1e 6c 64 01 1f 6c 64 01 20 6c 64 01 21 6c 64 01 22 6c 64 01 23 6c 64 01 24 6c 64 01 25 6c 64 01 26 6c 64 01 27 6c 64 01 28 6c 64 01 29 6c 64 01 2a 6c 64 01 2b 6c 64 01 2c 6c 64 01 2d 6c 64 01 2e 6c 64 01 91 cf 64 01 92 cf 64 01 93 cf 64 01 94 cf 64 01 95 cf 64 01 96 cf 64 01 97 cf 64 01 98 cf 64 01 99 cf 64 01 9a cf 64 01 9b cf 64 01 9c cf 64 01 9d cf 64 01 9e cf 64 01 9f cf 64 01 a0 cf 64 01 a1 cf 64 01 a2 cf 64 01 a3 cf 64 01 a4 cf 64 01 a5 cf 64 01 a6 cf 64 01 e9 fc 64 01 ea fc 64 01 eb fc 64 01 ec fc 64 01 ed fc 64 01 ee fc 64 01 ef fc 64 01 f0 fc 64 01 f1 fc 64 01 f2 fc 64 01 f3 fc 64 01 f4 fc 64 01 f5 fc 64 01 f6 fc 64 01 f7 fc 64 01 f8 fc 64 01 f9 fc 64 01 fa fc 64 01 fb fc 64 01 fc fc 64 01 fd fc 64 01 fe fc 64 01 ff fc 64 01 00 fd 64 01 01 fd 64 01 7d 02 65 01 7e 02 65 01 7f 02 65 01 80 02 65 01 81 02 65 01 82 02 65 01 83 02 65 01 84 02 65 01 85 02 65 01 86 02 65 01 87 02 65 01 88 02 65 01 89 02 65 01 0f 17 65 01 10 17 65 01 11 17 65 01 12 17 65 01 13 17 65 01 14 17 65 01 15 17 65 01 16 17 65 01 17 17 65 01 18 17 65 01 19 17 65 01 1a 17 65 01 1b 17 65 01 1c 17 65 01 1d 17 65 01 1e 17 65 01 1f 17 65 01 20 17 65 01 08 4d 65 01 20 a3 65 01 21 a3 65 01 22 a3 65 01 23 a3 65 01 24 a3 65 01 25 a3 65 01 26 a3 65 01 27 a3 65 01 28 a3 65 01 a1 52 66 01 3a 42 6e 01 3b 42 6e 01 3c 42 6e 01 3d 42 6e 01 3e 42 6e 01 ef 53 7e 01 f1 53 7e 01 f3 53 7e 01 f5 53 7e 01 f7 53 7e 01 f9 53 7e 01 fb 53 7e 01 fd 53 7e 01 ff 53 7e 01 01 54 7e 01 03 54 7e 01 05 54 7e 01 07 54 7e 01 09 54 7e 01 6c d1 9c 01 6d d1 9c 01 6e d1 9c 01 6f d1 9c 01 70 d1 9c 01 95 95 f7 01 96 95 f7 01 97 95 f7 01 98 95 f7 01 99 95 f7 01 9a 95 f7 01 64 96 f7 01 c3 08 07 02 c7 08 07 02 ca 08 07 02 cd 08 07 02 ce 08 07 02 d1 08 07 02 d3 08 07 02 d6 08 07 02 a4 7d 25 02 a5 7d 25 02 a6 7d 25 02 a7 7d 25 02 a8 7d 25 02 a9 7d 25 02 aa 7d 25 02 ab 7d 25 02 ac 7d 25 02 ad 7d 25 02 ae 7d 25 02 af 7d 25 02 b0 7d 25 02 29 6d 35 02 2a 6d 35 02 2b 6d 35 02 2c 6d 35 02 2d 6d 35 02 2e 6d 35 02 2f 6d 35 02 30 6d 35 02 31 6d 35 02 32 6d 35 02 33 6d 35 02 34 6d 35 02 00 d5 35 02 06 e3 43 02 07 e3 43 02 08 e3 43 02 09 e3 43 02 0a e3 43 02 0b e3 43 02 0c e3 43 02 a4 29 53 02 a5 29 53 02 a6 29 53 02 a7 29 53 02 a8 29 53 02 a9 29 53 02 aa 29 53 02 ab 29 53 02 2b 61 62 02 2c 61 62 02 2d 61 62 02 2e 61 62 02 2f 61 62 02 30 61 62 02 1a ad 71 02 1b ad 71 02 1c ad 71 02 1d ad 71 02 1e ad 71 02 1f ad 71 02 20 ad 71 02 21 ad 71 02 22 ad 71 02 23 ad 71 02 24 ad 71 02 25 ad 71 02 26 ad 71 02 27 ad 71 02 28 ad 71 02 29 ad 71 02 2a ad 71 02 2b ad 71 02 2c ad 71 02 2d ad 71 02 2e ad 71 02 2f ad 71 02 30 ad 71 02 31 ad 71 02 32 ad 71 02 33 ad 71 02 34 ad 71 02 35 ad 71 02 36 ad 71 02 37 ad 71 02 38 ad 71 02 2e c1 71 02 2f c1 71 02 3a 66 72 02 39 f6 80 02 a8 2b 81 02 a9 2b 81 02 42 3c 81 02 43 3c 81 02 44 3c 81 02 45 3c 81 02 46 3c 81 02 47 3c 81 02 d5 3c 90 02 d6 3c 90 02 d7 3c 90 02 d8 3c 90 02 d9 3c 90 02 da 3c 90 02 db 3c 90 02 dc 3c 90 02 dd 3c 90 02 de 3c 90 02 df 3c 90 02 e0 3c 90 02 e1 3c 90 02 e2 3c 90 02 e3 3c 90 02 e4 3c 90 02 e5 3c 90 02 e6 3c 90 02 e7 3c 90 02 e8 3c 90 02 ef af ae 02 f0 af ae 02 f1 af ae 02 f2 af ae 02 f3 af ae 02 f4 af ae 02 f5 af ae 02 f6 af ae 02 f7 af ae 02 f8 af ae 02 f9 af ae 02 fa af ae 02 fb af ae 02 fc af ae 02 fd af ae 02 fe af ae 02 ff af ae 02 00 b0 ae 02 01 b0 ae 02 02 b0 ae 02 03 b0 ae 02 04 b0 ae 02 05 b0 ae 02 06 b0 ae 02 07 b0 ae 02 08 b0 ae 02 09 b0 ae 02 0a b0 ae 02 0b b0 ae 02 0c b0 ae 02 0d b0 ae 02 0e b0 ae 02 0f b0 ae 02 10 b0 ae 02 11 b0 ae 02 12 b0 ae 02 13 b0 ae 02 14 b0 ae 02 15 b0 ae 02 16 b0 ae 02 17 b0 ae 02 18 b0 ae 02 19 b0 ae 02 1a b0 ae 02 1b b0 ae 02 1c b0 ae 02 f7 b6 ae 02 05 e0 cd 02 4b 24 ce 02 28 ae fb 02 2c ae fb 02 2d ae fb 02 31 ae fb 02 33 ae fb 02 35 ae fb 02 2e 3a 0a 03 2f 3a 0a 03 30 3a 0a 03 31 3a 0a 03 32 3a 0a 03 33 3a 0a 03 34 3a 0a 03 35 3a 0a 03 37 3a 0a 03 38 3a 0a 03 39 3a 0a 03 3a 3a 0a 03 3b 3a 0a 03 3c 3a 0a 03 3d 3a 0a 03 3e 3a 0a 03 3f 3a 0a 03 40 3a 0a 03 41 3a 0a 03 42 3a 0a 03 43 3a 0a 03 44 3a 0a 03 45 3a 0a 03 46 3a 0a 03 47 3a 0a 03 48 3a 0a 03 49 3a 0a 03 4a 3a 0a 03 4b 3a 0a 03 4c 3a 0a 03 4e 3a 0a 03 29 59 0a 03 75 88 19 03 76 88 19 03 77 88 19 03 78 88 19 03 81 91 19 03 82 91 19 03 83 91 19 03 84 91 19 03 f0 c9 19 03 f1 c9 19 03 f2 c9 19 03 6a e8 28 03 6e e8 28 03 6f e8 28 03 5e e9 28 03 5f e9 28 03 60 e9 28 03 62 e9 28 03 63 e9 28 03 00 f3 28 03 02 f3 28 03 a3 ac 2a 03 a4 ac 2a 03 a6 ac 2a 03 a7 ac 2a 03 a8 ac 2a 03 a9 ac 2a 03 ac ac 2a 03 0a ae 2a 03 1c 05 38 03 1d 05 38 03 1e 05 38 03 1f 05 38 03 20 05 38 03 21 05 38 03 22 05 38 03 23 05 38 03 24 05 38 03 25 05 38 03 26 05 38 03 27 05 38 03 28 05 38 03 29 05 38 03 2a 05 38 03 2b 05 38 03 bf 1b 48 03 c0 1b 48 03 c5 1b 48 03 c6 1b 48 03 c7 1b 48 03 c8 1b 48 03 c9 1b 48 03 d0 1b 48 03 d1 1b 48 03 d2 1b 48 03 d3 1b 48 03 d5 1b 48 03 d7 1b 48 03 d8 1b 48 03 d9 1b 48 03 dc 1b 48 03 dd 1b 48 03 de 1b 48 03 df 1b 48 03 e1 1b 48 03 e2 1b 48 03 e3 1b 48 03 e4 1b 48 03 e5 1b 48 03 fb e0 65 03 fc e0 65 03 fd e0 65 03 fe e0 65 03 ff e0 65 03 00 e1 65 03 01 e1 65 03 02 e1 65 03 22 48 66 03 2d bc 66 03 5c bc 66 03 5f bc 66 03 62 bc 66 03 63 bc 66 03 64 bc 66 03 65 bc 66 03 66 bc 66 03 68 bc 66 03 69 bc 66 03 6a bc 66 03 6b bc 66 03 6c bc 66 03 6d bc 66 03 6e bc 66 03 6f bc 66 03 70 bc 66 03 71 bc 66 03 72 bc 66 03 73 bc 66 03 74 bc 66 03 75 bc 66 03 76 bc 66 03 77 bc 66 03 78 bc 66 03 79 bc 66 03 7a bc 66 03 7b bc 66 03 7c bc 66 03 7d bc 66 03 7e bc 66 03 7f bc 66 03 80 bc 66 03 88 3a 75 03 89 3a 75 03 8a 3a 75 03 8b 3a 75 03 8c 3a 75 03 8d 3a 75 03 8e 3a 75 03 8f 3a 75 03 90 3a 75 03 91 3a 75 03 92 3a 75 03 93 3a 75 03 94 3a 75 03 95 3a 75 03 96 3a 75 03 97 3a 75 03 98 3a 75 03 99 3a 75 03 9a 3a 75 03 9b 3a 75 03 9c 3a 75 03 9d 3a 75 03 9e 3a 75 03 9f 3a 75 03 a0 3a 75 03 a1 3a 75 03 a2 3a 75 03 a3 3a 75 03 a4 3a 75 03 a5 3a 75 03 a6 3a 75 03 a7 3a 75 03 a8 3a 75 03 a9 3a 75 03 aa 3a 75 03 ab 3a 75 03 ac 3a 75 03 ad 3a 75 03 ae 3a 75 03 af 3a 75 03 b0 3a 75 03 b1 3a 75 03 b2 3a 75 03 b3 3a 75 03 b4 3a 75 03 b5 3a 75 03 b6 3a 75 03 b7 3a 75 03 b8 3a 75 03 b9 3a 75 03 ba 3a 75 03 bb 3a 75 03 bc 3a 75 03 bd 3a 75 03 be 3a 75 03 bf 3a 75 03 c0 3a 75 03 c1 3a 75 03 c2 3a 75 03 c3 3a 75 03 c4 3a 75 03 c5 3a 75 03 c6 3a 75 03 c7 3a 75 03 c8 3a 75 03 c9 3a 75 03 ca 3a 75 03 cb 3a 75 03 cc 3a 75 03 cd 3a 75 03 ce 3a 75 03 cf 3a 75 03 d0 3a 75 03 d1 3a 75 03 d2 3a 75 03 d3 3a 75 03 d6 3a 75 03 d8 3a 75 03 d9 3a 75 03 da 3a 75 03 db 3a 75 03 dc 3a 75 03 dd 3a 75 03 dd 85 84 03 ed 85 84 03 ef 85 84 03 f0 85 84 03 f1 85 84 03 f2 85 84 03 f3 85 84 03 f4 85 84 03 f5 85 84 03 f6 85 84 03 f7 85 84 03 f8 85 84 03 f9 85 84 03 08 86 84 03 09 86 84 03 0b 86 84 03 0c 86 84 03 0d 86 84 03 13 86 84 03 23 86 84 03 2a 86 84 03 32 86 84 03 37 86 84 03 3d 86 84 03 41 86 84 03 46 86 84 03 48 86 84 03 49 86 84 03 4a 86 84 03 2c 87 84 03 2d 87 84 03 2e 87 84 03 2f 87 84 03 30 87 84 03 31 87 84 03 32 87 84 03 33 87 84 03 34 87 84 03 35 87 84 03 36 87 84 03 37 87 84 03 38 87 84 03 39 87 84 03 3b 89 84 03 3c 89 84 03 3d 89 84 03 3e 89 84 03 3f 89 84 03 40 89 84 03 41 89 84 03 42 89 84 03 43 89 84 03 44 89 84 03 45 89 84 03 46 89 84 03 80 80 85 03 13 92 85 03 15 92 85 03 17 92 85 03 19 92 85 03 1b 92 85 03 1d 92 85 03 1f 92 85 03 21 92 85 03 23 92 85 03 25 92 85 03 a7 e3 a2 03 a8 e3 a2 03 a9 e3 a2 03 aa e3 a2 03 ab e3 a2 03 ac e3 a2 03 ad e3 a2 03 ae e3 a2 03 af e3 a2 03 b0 e3 a2 03 c4 5c a3 03 c5 5c a3 03 c6 5c a3 03 fb 3e b2 03 fc 3e b2 03 fd 3e b2 03 fe 3e b2 03 ff 3e b2 03 0c 3f b2 03 0d 3f b2 03 0e 3f b2 03 14 2b d1 03 16 2b d1 03 17 2b d1 03 18 2b d1 03 19 2b d1 03 1c 2b d1 03 1d 2b d1 03 1e 2b d1 03 1f 2b d1 03 20 2b d1 03 22 2b d1 03 24 2b d1 03 8d 43 ef 03 8f 43 ef 03 90 43 ef 03 91 43 ef 03 92 43 ef 03 93 43 ef 03 94 43 ef 03 98 c3 ef 03 e4 b2 fe 03 e5 b2 fe 03 e6 b2 fe 03 e9 b2 fe 03 ea b2 fe 03 eb b2 fe 03 ec b2 fe 03 ed b2 fe 03 ee b2 fe 03 ef b2 fe 03 f0 b2 fe 03 f1 b2 fe 03 f2 b2 fe 03 f3 b2 fe 03 f4 b2 fe 03 f5 b2 fe 03 14 e9 1c 04 15 e9 1c 04 16 e9 1c 04 17 e9 1c 04 18 e9 1c 04 1a e9 1c 04 1b e9 1c 04 1c e9 1c 04 1d e9 1c 04 1e e9 1c 04 1f e9 1c 04 20 e9 1c 04 21 e9 1c 04 22 e9 1c 04 23 e9 1c 04 24 e9 1c 04 25 e9 1c 04 27 e9 1c 04 28 e9 1c 04 29 e9 1c 04 2a e9 1c 04 2b e9 1c 04 2c e9 1c 04 2d e9 1c 04 79 7a 2c 04 7a 7a 2c 04 7b 7a 2c 04 7c 7a 2c 04 7d 7a 2c 04 7e 7a 2c 04 7f 7a 2c 04 03 80 3b 04 04 80 3b 04 05 80 3b 04 06 80 3b 04 07 80 3b 04 08 80 3b 04 09 80 3b 04 0a 80 3b 04 0b 80 3b 04 0c 80 3b 04 0d 80 3b 04 0e 80 3b 04 0f 80 3b 04 10 80 3b 04 11 80 3b 04 12 80 3b 04 13 80 3b 04 14 80 3b 04 15 80 3b 04 16 80 3b 04 17 80 3b 04 18 80 3b 04 19 80 3b 04 1a 80 3b 04 1b 80 3b 04 1c 80 3b 04 f3 4b 69 04 f4 4b 69 04 f5 4b 69 04 f6 4b 69 04 f7 4b 69 04 f8 4b 69 04 f9 4b 69 04 fa 4b 69 04 fb 4b 69 04 86 a7 69 04 0a 82 78 04 0b 82 78 04 0c 82 78 04 0d 82 78 04 0e 82 78 04 0f 82 78 04 10 82 78 04 11 82 78 04 12 82 78 04 13 82 78 04 14 82 78 04 15 82 78 04 16 82 78 04 17 82 78 04 18 82 78 04 18 31 79 04 e5 b7 87 04 e6 b7 87 04 e7 b7 87 04 e8 b7 87 04 e9 b7 87 04 ea b7 87 04 e1 fc 96 04 e2 fc 96 04 e3 fc 96 04 e4 fc 96 04 e5 fc 96 04 e6 fc 96 04 e7 fc 96 04 e8 fc 96 04 e9 fc 96 04 ea fc 96 04 eb fc 96 04 ec fc 96 04 ed fc 96 04 ee fc 96 04 ef fc 96 04 f0 fc 96 04 f1 fc 96 04 f2 fc 96 04 f3 fc 96 04 f4 fc 96 04 f5 fc 96 04 f6 fc 96 04 f7 fc 96 04 f8 fc 96 04 12 fd 96 04 69 6b a6 04 6a 6b a6 04 6b 6b a6 04 6c 6b a6 04 6d 6b a6 04 6e 6b a6 04 6f 6b a6 04 70 6b a6 04 71 6b a6 04 72 6b a6 04 73 6b a6 04 74 6b a6 04 75 6b a6 04 76 6b a6 04 77 6b a6 04 78 6b a6 04 79 6b a6 04 7a 6b a6 04 7b 6b a6 04 86 7d b5 04 87 7d b5 04 88 7d b5 04 89 7d b5 04 8a 7d b5 04 8b 7d b5 04 6d fb d3 04 6e fb d3 04 6f fb d3 04 70 fb d3 04 71 fb d3 04 72 fb d3 04 73 fb d3 04 74 fb d3 04 75 fb d3 04 76 fb d3 04 77 fb d3 04 78 fb d3 04 79 fb d3 04 44 43 e3 04 45 43 e3 04 46 43 e3 04 47 43 e3 04 48 43 e3 04 cf 6e e4 04 d0 6e e4 04 d2 6e e4 04 9d 1a f4 04 d5 8e 2f 05 d6 8e 2f 05 d7 8e 2f 05 d8 8e 2f 05 d9 8e 2f 05 da 8e 2f 05 db 8e 2f 05 dc 8e 2f 05 dd 8e 2f 05 de 8e 2f 05 df 8e 2f 05 e0 8e 2f 05 e1 8e 2f 05 e2 8e 2f 05 88 92 2f 05 89 92 2f 05 8a 92 2f 05 8b 92 2f 05 8c 92 2f 05 8d 92 2f 05 8e 92 2f 05 8f 92 2f 05 90 92 2f 05 91 92 2f 05 92 92 2f 05 93 92 2f 05 94 92 2f 05 95 92 2f 05 96 92 2f 05 97 92 2f 05 98 92 2f 05 99 92 2f 05 7d c3 2f 05 7e c3 2f 05 7f c3 2f 05 80 c3 2f 05 81 c3 2f 05 82 c3 2f 05 83 c3 2f 05 84 c3 2f 05 85 c3 2f 05 86 c3 2f 05 87 c3 2f 05 88 c3 2f 05 89 c3 2f 05 8a c3 2f 05 8b c3 2f 05 8c c3 2f 05 8d c3 2f 05 8e c3 2f 05 8f c3 2f 05 90 c3 2f 05 91 c3 2f 05 92 c3 2f 05 fe 1b 3f 05 ff 1b 3f 05 01 1c 3f 05 02 1c 3f 05 03 1c 3f 05 04 1c 3f 05 05 1c 3f 05 06 1c 3f 05 07 1c 3f 05 08 1c 3f 05 02 8d 6c 05 03 8d 6c 05 04 8d 6c 05 05 8d 6c 05 06 8d 6c 05 07 8d 6c 05 08 8d 6c 05 09 8d 6c 05 0a 8d 6c 05 0b 8d 6c 05 0c 8d 6c 05 0d 8d 6c 05 0e 8d 6c 05 0f 8d 6c 05 10 8d 6c 05 11 8d 6c 05 43 60 8b 05 44 60 8b 05 e8 90 8b 05 e9 90 8b 05 ea 90 8b 05 eb 90 8b 05 ec 90 8b 05 ed 90 8b 05 ee 90 8b 05 ef 90 8b 05 f0 90 8b 05 f1 90 8b 05 f2 90 8b 05 f3 90 8b 05 f4 90 8b 05 f5 90 8b 05 f6 90 8b 05 f7 90 8b 05 f8 90 8b 05 f9 90 8b 05 fa 90 8b 05 89 59 aa 05 b2 82 c0 05 b3 82 c0 05 4d 94 35 77 52 94 35 77 57 94 35 77 5c 94 35 77 61 94 35 77 66 94 35 77 6b 94 35 77 73 94 35 77 78 94 35 77 7c 94 35 77 83 94 35 77 84 94 35 77 85 94 35 77 86 94 35 77 87 94 35 77 88 94 35 77 8b 94 35 77 90 94 35 77 96 94 35 77 98 94 35 77 99 94 35 77 9a 94 35 77 9b 94 35 77 9c 94 35 77 9e 94 35 77 9f 94 35 77 a0 94 35 77 63 98 35 77 69 98 35 77 6a 98 35 77 6b 98 35 77 c7 99 35 77 64 9b 35 77 65 9b 35 77 66 9b 35 77 67 9b 35 77 68 9b 35 77 69 9b 35 77 a9 9d 35 77 aa 9d 35 77 ab 9d 35 77 ac 9d 35 77 ad 9d 35 77 ae 9d 35 77 af 9d 35 77 b0 9d 35 77 b1 9d 35 77 b2 9d 35 77 b3 9d 35 77 a4 9f 35 77 a5 9f 35 77 a6 9f 35 77 a7 9f 35 77 a8 9f 35 77 a9 9f 35 77 02 a1 35 77 03 a1 35 77 04 a1 35 77 05 a1 35 77 06 a1 35 77 07 a1 35 77 08 a1 35 77 09 a1 35 77 0a a1 35 77 0b a1 35 77 90 a1 35 77 92 a1 35 77 95 a1 35 77 98 a1 35 77 9c a1 35 77 b0 a1 35 77 b4 a1 35 77 b7 a1 35 77 bc a1 35 77 c4 a1 35 77 c6 a1 35 77 cc a1 35 77 cd a1 35 77 d5 a1 35 77 d9 a1 35 77 4b a9 35 77 4c a9 35 77 4d a9 35 77 4e a9 35 77 4f a9 35 77 50 a9 35 77 51 a9 35 77 52 a9 35 77 53 a9 35 77 54 a9 35 77 55 a9 35 77 56 a9 35 77 57 a9 35 77 58 a9 35 77 59 a9 35 77 5b a9 35 77 5c a9 35 77 5d a9 35 77 5f a9 35 77 60 a9 35 77 61 a9 35 77 62 a9 35 77 8a bb 35 77 8b bb 35 77 8c bb 35 77 8e bb 35 77 8f bb 35 77 90 bb 35 77 92 bb 35 77 93 bb 35 77 d6 fe 35 77 d7 fe 35 77 d8 fe 35 77 4c 8c 36 77 ed 9b 36 77 ee 9b 36 77 ef 9b 36 77 f0 9b 36 77 f1 9b 36 77 f2 9b 36 77 f3 9b 36 77 f4 9b 36 77 f5 9b 36 77 f6 9b 36 77 f7 9b 36 77 dd f3 36 77 de f3 36 77 df f3 36 77 e0 f3 36 77 e1 f3 36 77 e2 f3 36 77 e3 f3 36 77 29 f5 36 77 2a f5 36 77 2b f5 36 77 2c f5 36 77 2d f5 36 77 2e f5 36 77 2f f5 36 77 30 f5 36 77 31 f5 36 77 32 f5 36 77 33 f5 36 77 34 f5 36 77 35 f5 36 77 36 f5 36 77 37 f5 36 77 38 f5 36 77 39 f5 36 77 3a f5 36 77 3b f5 36 77 3c f5 36 77 3d f5 36 77 3e f5 36 77 3f f5 36 77 40 f5 36 77 b4 f5 36 77 b5 f5 36 77 b6 f5 36 77 b7 f5 36 77 b8 f5 36 77 b9 f5 36 77 ba f5 36 77 bb f5 36 77 bc f5 36 77 e5 33 37 77 e6 33 37 77 73 4d 37 77 76 4d 37 77 77 4d 37 77 78 4d 37 77 7a 4d 37 77 7b 4d 37 77 7d 4d 37 77 9b 5d 37 77 9c 5d 37 77 9d 5d 37 77 9e 5d 37 77 9f 5d 37 77 57 c0 37 77 f1 3a 39 77 f2 3a 39 77 f3 3a 39 77 f4 3a 39 77 f5 3a 39 77 01 3b 39 77 a0 3d 39 77 a1 3d 39 77 a2 3d 39 77 aa 3e 39 77 75 40 39 77 26 41 39 77 ec 42 39 77 03 87 39 77 04 87 39 77 72 29 3a 77 73 29 3a 77 74 29 3a 77 75 29 3a 77 76 29 3a 77 77 29 3a 77 78 29 3a 77 79 29 3a 77 7a 29 3a 77 7b 29 3a 77 7c 29 3a 77 21 04 3b 77 22 04 3b 77 23 04 3b 77 24 04 3b 77 25 04 3b 77 26 04 3b 77 27 04 3b 77 28 04 3b 77 29 04 3b 77 2a 04 3b 77 2b 04 3b 77 2c 04 3b 77 2d 04 3b 77 2e 04 3b 77 2f 04 3b 77 3b 39 3b 77 b3 6d 3b 77 b4 6d 3b 77 b5 6d 3b 77 b6 6d 3b 77 b7 6d 3b 77 b8 6d 3b 77 b9 6d 3b 77 ba 6d 3b 77 bb 6d 3b 77 bc 6d 3b 77 bd 6d 3b 77 be 6d 3b 77 bf 6d 3b 77 c0 6d 3b 77 c1 6d 3b 77 c2 6d 3b 77 c3 6d 3b 77 c4 6d 3b 77 c5 6d 3b 77 c6 6d 3b 77 5f bf 3c 77 96 84 3d 77 97 84 3d 77 98 84 3d 77 7c 94 3d 77 c1 3b 3e 77 c2 3b 3e 77 c3 3b 3e 77 c4 3b 3e 77 c5 3b 3e 77 c6 3b 3e 77 7e 00 00 00 01 00 00 00 02 00 00 00 03 00 00 00 04 00 00 00 05 00 00 00 06 00 00 00 07 00 00 00 08 00 00 00 09 00 00 00 0a 00 00 00 0b 00 00 00 0c 00 00 00 0d 00 00 00 0e 00 00 00 0f 00 00 00 10 00 00 00 11 00 00 00 12 00 00 00 13 00 00 00 14 00 00 00 15 00 00 00 16 00 00 00 17 00 00 00 18 00 00 00 19 00 00 00 1a 00 00 00 1b 00 00 00 1c 00 00 00 1d 00 00 00 1e 00 00 00 1f 00 00 00 20 00 00 00 21 00 00 00 23 00 00 00 24 00 00 00 25 00 00 00 26 00 00 00 27 00 00 00 28 00 00 00 29 00 00 00 2a 00 00 00 2b 00 00 00 2c 00 00 00 2d 00 00 00 2e 00 00 00 2f 00 00 00 30 00 00 00 31 00 00 00 32 00 00 00 33 00 00 00 34 00 00 00 35 00 00 00 36 00 00 00 37 00 00 00 38 00 00 00 39 00 00 00 3a 00 00 00 3b 00 00 00 3c 00 00 00 3d 00 00 00 3e 00 00 00 3f 00 00 00 40 00 00 00 41 00 00 00 42 00 00 00 43 00 00 00 44 00 00 00 45 00 00 00 46 00 00 00 47 00 00 00 48 00 00 00 49 00 00 00 4a 00 00 00 4b 00 00 00 4c 00 00 00 4d 00 00 00 4e 00 00 00 4f 00 00 00 50 00 00 00 51 00 00 00 52 00 00 00 53 00 00 00 54 00 00 00 55 00 00 00 56 00 00 00 57 00 00 00 58 00 00 00 59 00 00 00 5a 00 00 00 5b 00 00 00 5c 00 00 00 5d 00 00 00 5e 00 00 00 5f 00 00 00 60 00 00 00 61 00 00 00 62 00 00 00 63 00 00 00 64 00 00 00 65 00 00 00 66 00 00 00 67 00 00 00 68 00 00 00 69 00 00 00 6a 00 00 00 6b 00 00 00 6c 00 00 00 6d 00 00 00 6e 00 00 00 6f 00 00 00 70 00 00 00 71 00 00 00 72 00 00 00 73 00 00 00 74 00 00 00 75 00 00 00 76 00 00 00 77 00 00 00 78 00 00 00 79 00 00 00 7a 00 00 00 40 42 0f 00 41 42 0f 00 42 42 0f 00 43 42 0f 00 44 42 0f 00 00 00 00 00 2c 01 00 00 5a 00 00 00 06 87 01 00 07 87 01 00 08 87 01 00 0d 87 01 00 0c 90 01 00 0d 90 01 00 0e 90 01 00 0f 90 01 00 1b 90 01 00 1d 90 01 00 1e 90 01 00 92 aa 01 00 e8 aa 01 00 de d7 01 00 1d d8 01 00 36 f1 01 00 43 f1 01 00 5f f8 01 00 5f f9 01 00 1a fa 01 00 70 fa 01 00 71 fa 01 00 c2 fb 01 00 ea fb 01 00 eb fb 01 00 ec fb 01 00 ec fc 01 00 72 fe 01 00 86 fe 01 00 72 ff 01 00 ea 00 02 00 05 13 02 00 06 13 02 00 68 13 02 00 d8 14 02 00 da 14 02 00 33 15 02 00 44 15 02 00 45 15 02 00 63 15 02 00 a4 1a 02 00 52 37 02 00 54 37 02 00 65 38 02 00 0e 3e 02 00 58 3e 02 00 ff 4c 02 00 02 4d 02 00 86 4d 02 00 7f 5d 02 00 a9 65 02 00 dd 65 02 00 de 65 02 00 f1 66 02 00 4c 7a 02 00 93 7a 02 00 dc 8e 02 00 1e 30 03 00 05 67 03 00 0b 67 03 00 c1 b9 04 00 7f d8 04 00 47 5a 06 00 42 60 06 00 43 60 06 00 e1 60 06 00 26 84 08 00 27 84 08 00 89 db 13 00 8b db 13 00 8c db 13 00 8d db 13 00 8e db 13 00 92 db 13 00 94 db 13 00 95 db 13 00 9b db 13 00 9c db 13 00 9e db 13 00 9f db 13 00 a2 db 13 00 a3 db 13 00 a4 db 13 00 a5 db 13 00 a6 db 13 00 a7 db 13 00 ab db 13 00 ad db 13 00 ae db 13 00 af db 13 00 b0 db 13 00 b2 db 13 00 b3 db 13 00 b5 db 13 00 b6 db 13 00 b7 db 13 00 3d 22 50 00 03 17 51 00 67 30 51 00 8b 55 52 00 83 d2 55 00 84 d2 55 00 86 d2 55 00 8c d4 55 00 a4 d4 55 00 c0 da 55 00 c4 da 55 00 db da 55 00 ea da 55 00 ef da 55 00 94 db 55 00 b4 db 55 00 c5 db 55 00 d4 db 55 00 e9 db 55 00 f1 db 55 00 fa db 55 00 ff de 55 00 0b e5 55 00 5f 78 56 00 ec 2f 72 00 2e 71 72 00 8b c0 72 00 74 0d 73 00 57 5c 73 00 6e a9 73 00 fb 93 74 00 e8 33 76 00 a7 a1 77 00 ae a1 77 00 22 ef 77 00 13 01 78 00 14 01 78 00 5e 3d 78 00 bd da 78 00 da e4 7a 00 32 bf 86 00 48 bf 86 00 53 bf 86 00 56 57 b7 00 a6 5f b7 00 5b e4 c7 00 63 e4 c7 00 64 e4 c7 00 7d e4 c7 00 87 e4 c7 00 1b f7 c7 00 5b f9 c7 00 61 f9 c7 00 66 f9 c7 00 82 19 c8 00 83 19 c8 00 21 25 c8 00 47 29 c8 00 88 69 c8 00 80 7b c8 00 a9 7f c9 00 b6 7f c9 00 75 84 c9 00 8d 84 c9 00 f4 4a d6 00 14 98 d6 00 6f aa e5 00 15 e4 e5 00 d1 95 03 01 e9 8b 23 01 4e 6c 24 01 19 51 25 01 45 6c 27 01 1f f4 5e 01 7d 4f 5f 01 09 b4 5f 01 5d 4f 61 01 20 53 61 01 78 70 61 01 d7 a7 61 01 22 27 62 01 09 67 62 01 51 8f 62 01 27 ba 62 01 cb da 62 01 ce dc 63 01 eb e8 64 01 68 e7 65 01 b1 0e 66 01 2e 39 bb 01 5d 68 bb 01 40 cf d9 01 41 8a f7 01 67 f2 2c 02 ef f3 2c 02 12 89 93 02 d2 06 af 02 35 6e cd 02 4a 6e cd 02 af c9 cd 02 48 f7 cd 02 11 3d 0a 03 d6 63 0b 03 8e 55 47 03 83 e3 b2 03 c8 e4 fe 03 30 bd 4a 04 21 ee 78 04 cc 2d 88 04 27 7a a7 04 cc bf a7 04 f0 75 e4 04 60 85 2f 05 f2 44 7c 05 57 97 d7 05 cc f9 35 77 b1 e8 36 77 13 49 37 77 5f db 37 77 23 fb 37 77 e3 ff 37 77 e3 39 38 77 2a 42 38 77 07 46 38 77 08 46 38 77 e6 4a 38 77 d3 51 38 77 d4 52 38 77 83 53 38 77 99 59 38 77 9d 59 38 77 1a 5c 38 77 5b 5c 38 77 7e 5f 38 77 4d 61 38 77 9b 6c 38 77 29 74 38 77 90 ce 38 77 54 fc 38 77 36 6e 39 77 9c 6e 39 77 68 93 39 77 7b ab 39 77 cf b1 39 77 0c c0 39 77 56 d3 39 77 c9 d5 39 77 23 d9 39 77 24 d9 39 77 25 d9 39 77 26 d9 39 77 d0 16 3a 77 5e 21 3a 77 d3 61 3a 77 d5 61 3a 77 4c 63 3a 77 4d 63 3a 77 5c 63 3a 77 90 69 3a 77 0b 6a 3a 77 66 6a 3a 77 69 6a 3a 77 6a 6a 3a 77 6b 6a 3a 77 6c 6a 3a 77 6d 6a 3a 77 6e 6a 3a 77 ff 74 3a 77 85 7c 3a 77 33 c1 3a 77 34 c1 3a 77 cb cb 3a 77 71 d7 3a 77 f0 d8 3a 77 80 e2 3a 77 81 e2 3a 77 e8 2d 3b 77 c1 44 3b 77 d6 56 3b 77 d3 5f 3b 77 d0 7e 3b 77 c2 c0 3b 77 d2 63 3c 77 8a 77 3c 77 84 af 3c 77 77 b3 3c 77 9d b3 3c 77 8e b4 3c 77 bf b8 3c 77 7a c2 3c 77 7c c2 3c 77 7e c2 3c 77 7f c2 3c 77 85 c2 3c 77 e4 c7 3c 77 fd fe 3c 77 77 00 3d 77 ea 3f 3d 77 93 97 3d 77 1e 23 3e 77 be 6c 3e 77 af 6f 3e 77 11 8e 3e 77 00 00 00 00 07 00 00 00 07 00 00 00 4d 4c 53 20 43 75 70 46 00 00 00 0d 00 00 00 4f 70 65 6e 69 6e 67 20 53 74 61 67 65 61 00 00 00 0d 00 00 00 43 6c 6f 73 69 6e 67 20 53 74 61 67 65 62 00 00 00 0b 00 00 00 46 69 72 73 74 20 50 68 61 73 65 9c 00 00 00 0c 00 00 00 53 65 63 6f 6e 64 20 50 68 61 73 65 9d 00 00 00 11 00 00 00 4e 57 53 4c 20 43 68 61 6d 70 69 6f 6e 73 68 69 70 55 26 3c 77 0e 00 00 00 4e 6f 72 74 68 20 53 74 61 72 20 43 75 70 3e b3 3d 77 32 00 00 00 bb 55 d6 42 01 00 00 00 04 df fe 44 02 00 00 00 af 77 f1 3f 1a 00 00 00 8f c2 9f 41 03 00 00 00 b8 1e 6a 42 04 00 00 00 3b 6e de 40 20 00 00 00 dc da 10 40 36 00 00 00 35 1d f0 3f 1c 00 00 00 ee aa 9d 44 21 00 00 00 d4 f0 10 41 1d 00 00 00 8c 71 85 45 3c 00 00 00 76 db 18 44 05 00 00 00 b6 7e 0b 41 22 00 00 00 2a 53 e1 41 06 00 00 00 5f 3b 0b 41 41 00 00 00 8a 98 89 42 07 00 00 00 44 01 95 3f 08 00 00 00 7b 14 0a 41 09 00 00 00 ec 51 18 41 0a 00 00 00 8f c2 35 40 0c 00 00 00 c3 35 f7 43 23 00 00 00 cc 29 29 41 24 00 00 00 fb 49 d6 43 27 00 00 00 26 ac 23 43 26 00 00 00 60 a0 ff 42 25 00 00 00 b8 b7 ba 46 0d 00 00 00 85 eb 91 3f 28 00 00 00 da b3 82 40 0e 00 00 00 00 98 2f 45 0f 00 00 00 3c 3c 57 43 3e 00 00 00 da 72 d5 3e 29 00 00 00 5b 72 ae 40 2a 00 00 00 32 65 b7 41 0b 00 00 00 cd cc 4c 40 38 00 00 00 8d 20 14 40 10 00 00 00 bf 56 49 41 1e 00 00 00 6c 1d 91 40 37 00 00 00 36 8f a8 42 11 00 00 00 cb 35 a1 40 12 00 00 00 33 73 91 43 3f 00 00 00 2d fc 9c 40 2b 00 00 00 a6 c1 c3 40 13 00 00 00 0b 46 eb 42 3a 00 00 00 a5 b7 a1 40 2d 00 00 00 b7 a1 db 3f 2e 00 00 00 73 68 f7 41 2f 00 00 00 ec 11 ae 43 2c 00 00 00 a0 78 ad 41 19 00 00 00 66 ba e5 44 14 00 00 00 85 6b 71 43 15 00 00 00 3f 0c 50 41 16 00 00 00 8c 91 8c 3f 30 00 00 00 b7 32 33 42 17 00 00 00 9e 28 82 42 3b 00 00 00 0b 66 9e 40 00 00 00 00 00 00 80 3f 18 00 00 00 c8 7e ac 3f 40 00 00 00 0f 69 09 47 31 00 00 00 93 8e 08 43 33 00 00 00 7c b7 11 40 34 00 00 00 c7 3c 8f 42 1f 00 00 00 21 fa 58 42 1b 00 00 00 b8 98 82 45 35 00 00 00 e6 92 70 42 ff ff ff ff`
- 闭合：`36 + sum(body+5) [5684407] + tail 32765 = 5717172` → 差值 diff 0 B
- 事实：`{"separator_count": 32, "dominant_body_len": 1931, "tail_len": 32765, "trailing_pairs": 64, "tail_pair_samples": [{"id": 50, "value": 107.167442}, {"id": 1, "value": 2038.969238}, {"id": 2, "value": 1.886465}, {"id": 26, "value": 19.969999}, {"id": 3, "value": 58.529999}]}`

前 5 条解码样本：

```json
[
 {
  "record": 0,
  "offset": 36,
  "byte_len": 1931,
  "lead_u32": 0,
  "hex_head": "00 00 00 00 00 00 00 00 7d ff 00 ff 7f 84 0c 45 7a 01 00 6c"
 },
 {
  "record": 1,
  "offset": 1972,
  "byte_len": 145640,
  "lead_u32": 33554432,
  "hex_head": "00 00 00 02 00 00 00 0a 00 00 00 50 00 00 00 b5 00 00 00 ff"
 },
 {
  "record": 2,
  "offset": 147617,
  "byte_len": 193677,
  "lead_u32": 33554432,
  "hex_head": "00 00 00 02 00 00 00 0a 00 00 00 50 00 00 00 8c 00 00 00 ff"
 },
 {
  "record": 3,
  "offset": 341299,
  "byte_len": 193422,
  "lead_u32": 4294967295,
  "hex_head": "ff ff ff ff 01 82 d1 0f 00 ff ff ff ff 00 ff ff ff ff 01 0f"
 },
 {
  "record": 4,
  "offset": 534726,
  "byte_len": 188149,
  "lead_u32": 268435459,
  "hex_head": "03 00 00 10 00 00 00 50 00 1c 03 02 ce 30 b0 02 06 00 00 00"
 }
]
```

## 证据边界与诚实说明

- `simple_vars`：(u8 key, u8 len) 文法在文件末尾处断点，余下尾巴字节如实报告，未强行跳字节。
- `table_extra_3` / `table_extra_9`：Extra 表为变长且含子对象/字符串，逐行语法尚未完全逆向，
  已报告头、行数与未闭合余下字节，断点精确，未伪装为已解字段。
- `summary.dat`：容器层（头 + 全部 body + 分隔符 + 尾块）已达 diff == 0；尾块内部中段含非 u32 对齐
  内容（如嵌入字符串），已如实标记 `mid_aligned_u32` 与 `parsed_ok`，未按未知语义拆分。
- `name_table_*` 的 `meta_a` / `meta_c` / `meta_d` / `meta_e` 保留原始槽位语义（未命名）；
  `string_ordinal` 已证与同序 `name_table_extra_*` 的 uid 1:1。
- `club_links` 第 13..46 字节为定形 wire 子对象，只列常量位置，不命名字段。
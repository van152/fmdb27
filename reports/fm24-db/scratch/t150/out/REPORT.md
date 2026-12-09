# t150 — 其余非主表语义目录普查

生成脚本：`scripts/t150_remaining_tables_semantics.py`
输出目录：`<fm24-db>/scratch/t150/out`

## 汇总
- 79 号编号表总数：79（table_id 0..78）
- 已排除（主表 [3, 9, 10, 25] + other_tables_schema 13 表 [0, 2, 5, 7, 8, 18, 19, 21, 24, 27, 41, 47, 56]）：17
- 剩余待普查表：62
-  其中有物理行（decoded）：42
-  其中无物理行（absent）：20

## 逐表身份与证据等级

| table_id | entity/RTTI | archives | rows(client/server) | kind | 4CC字段 | 外键边 | 等级 |
|---|---|---|---|---|---|---|---|
| 1 | - | - | - | - | 0 | 0 | L1 |
| 4 | - | - | - | - | 0 | 0 | L1 |
| 6 | INJURY | client,server | c=115 s=115 | fixed | 50 | 0 | L2 |
| 11 | - | - | - | - | 0 | 0 | L1 |
| 12 | STARTING_AWARD_HISTORY | server | s=28597 | variable | 36 | 2 | L2+L3 |
| 13 | - | - | - | - | 0 | 0 | L1 |
| 14 | - | - | - | - | 0 | 0 | L1 |
| 15 | - | - | - | - | 0 | 0 | L1 |
| 16 | - | - | - | - | 0 | 0 | L1 |
| 17 | - | - | - | - | 0 | 0 | L1 |
| 20 | - | - | - | - | 0 | 0 | L1 |
| 22 | STADIUM_CHANGE | client,server | c=449 s=449 | fixed | 74 | 0 | L2 |
| 23 | STAGE_NAME | client,server | c=278 s=278 | fixed | 8 | 0 | L2 |
| 26 | COMP_HISTORY_RECORD | server | s=90128 | fixed | 23 | 1 | L2+L3 |
| 28 | - | - | - | - | 0 | 0 | L1 |
| 29 | STARTING_LOAN | server | s=13278 | variable | 26 | 0 | L2 |
| 30 | STARTING_INJURY | server | s=72473 | fixed | 9 | 1 | L2+L3 |
| 31 | STARTING_CONFIDENCE | server | s=37283 | fixed | 9 | 0 | L2 |
| 32 | STARTING_FUTURE_TRANSFER | server | s=315 | variable | 49 | 0 | L2 |
| 33 | STARTING_CLUB_DEBT | server | s=32409 | fixed | 18 | 1 | L2+L3 |
| 34 | STARTING_TEAM_CUP_HISTORY | server | s=7115 | fixed | 11 | 0 | L2 |
| 35 | PLAYER_TYPE | client,server | c=890 s=890 | fixed | 6 | 0 | L2 |
| 36 | STARTING_MANAGER_HOF_RECORD | server | s=6535 | variable | 9 | 2 | L2+L3 |
| 37 | STARTING_TEAM_LEAGUE_HISTORY | server | s=465712 | fixed | 13 | 0 | L2 |
| 38 | STARTING_BAN | server | s=5241 | fixed | 9 | 2 | L2+L3 |
| 39 | STARTING_AVERAGE_POINTS | server | s=117 | fixed | 11 | 0 | L2 |
| 40 | - | - | - | - | 0 | 0 | L1 |
| 42 | STARTING_RETIREMENT | server | s=17721 | fixed | 2 | 1 | L2+L3 |
| 43 | STARTING_MONTHLY_INSTALLMENT | server | s=535 | fixed | 12 | 3 | L2+L3 |
| 44 | - | - | - | - | 0 | 0 | L1 |
| 45 | STARTING_RECORD | server | s=84477 | variable | 32 | 3 | L2+L3 |
| 46 | STARTING_DRAFT_TRANSFER | server | s=7 | fixed | 9 | 0 | L2 |
| 48 | STARTING_RECORD | server | s=5210 | variable | 32 | 0 | L2 |
| 49 | STARTING_PERSON_HISTORY | server | s=792149 | fixed | 16 | 0 | L2 |
| 50 | STARTING_MLS_TRADED_SLOT | server | s=45 | fixed | 9 | 0 | L2 |
| 51 | STARTING_MLS_GENERAL_ALLOCATION_MONEY | server | s=59 | fixed | 9 | 1 | L2+L3 |
| 52 | STARTING_PLAYER_HAPPINESS | server | s=0 | empty | 9 | 0 | L2 |
| 53 | - | - | - | - | 0 | 0 | L1 |
| 54 | - | - | - | - | 0 | 0 | L1 |
| 55 | - | - | - | - | 0 | 0 | L1 |
| 57 | FIXTURE_NAME | server | s=0 | empty | 9 | 0 | L2 |
| 58 | STARTING_WEEKLY_WAGE_CONTRIBUTION | server | s=8 | fixed | 11 | 0 | L2 |
| 59 | STARTING_MEDIA_EXPECTATIONS | server | s=9079 | variable | 9 | 0 | L2 |
| 60 | STARTING_MLS_TARGETED_ALLOCATION_MONEY | server | s=59 | fixed | 2 | 1 | L2+L3 |
| 61 | STARTING_ITALIAN_SERIE_A_CLUB_THAT_FREED_UP_NON_EU_SLOT | server | s=16 | fixed | 9 | 0 | L2 |
| 62 | STARTING_RESERVE_TEAM | server | s=37214 | fixed | 20 | 0 | L2 |
| 63 | STARTING_ITALIAN_SERIE_A_CLUB_NON_EU_SLOTS_NUMBER | server | s=2 | fixed | 9 | 0 | L2 |
| 64 | STARTING_CLUB_STAFF_JOB_STATUS | server | s=6946 | fixed | 9 | 0 | L2 |
| 65 | STARTING_NEWGEN_PARAMETER | server | s=1417 | fixed | 4 | 1 | L2+L3 |
| 66 | STARTING_CLUB_TRANSFER_PREFERENCE | server | s=753 | fixed | 5 | 2 | L2+L3 |
| 67 | STARTING_NEWGEN_PARAMETER | server | s=6826 | fixed | 4 | 1 | L2+L3 |
| 68 | STARTING_NEWGEN_PARAMETER | server | s=138 | fixed | 4 | 1 | L2+L3 |
| 69 | STARTING_NEWGEN_PARAMETER | server | s=230 | fixed | 4 | 1 | L2+L3 |
| 70 | STARTING_VISION_OBJECTIVE | server | s=10075 | fixed | 14 | 2 | L2+L3 |
| 71 | STARTING_PAST_TRANSFER | server | s=616665 | variable | 44 | 0 | L2 |
| 72 | STARTING_PAST_TRADE | server | s=138 | variable | 16 | 0 | L2 |
| 73 | STARTING_ITALIAN_SERIE_A_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT | server | s=1 | fixed | 9 | 0 | L2 |
| 74 | - | - | - | - | 0 | 0 | L1 |
| 75 | - | - | - | - | 0 | 0 | L1 |
| 76 | - | - | - | - | 0 | 0 | L1 |
| 77 | - | - | - | - | 0 | 0 | L1 |
| 78 | - | - | - | - | 0 | 0 | L1 |

## 说明
- `absent`：该 table_id 未在 client_db/server_db 数字表库中出现，无物理行可解码。
- `unnamed`：物理列存在但尚无 L2/L3 语义锚点，诚实占位，非结论。
- `candidate`：有初步线索但未达到 L2 独立事实对照，非结论。
- 4CC 字段偏移为 C++ 对象内偏移（mem_off），与行内偏移（row0_off）不等价，  两者仅做语义索引，不直接等号。
- 外键 `tier` 为 `code_corroborated`（L3 辅佐）或 `statistical`（L2 统计对照）。

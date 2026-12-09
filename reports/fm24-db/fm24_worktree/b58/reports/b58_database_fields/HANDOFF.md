# b58 HANDOFF — 非人员表字段解析：table_56 L2 + 四表语言层连接审计

日期：2026-11-17。工作树 `<work-root>\fm24_worktree\b58`。全部只读，无提交/推送/合并，无 GUI/attach。

## 1. 交付物

### 脚本（独占 `scripts/b58_*.py`）

| 文件 | 作用 | 自测 | 真实运行 |
|---|---|---|---|
| `scripts/b58_table56_oracle.py` | table_56 agreement L2 审计：官方 XML × 出厂 DAT × 语言层三方对照；其他表走结构性模式 | 11/11 rc 0 | 19/19 rc 0 |
| `scripts/b58_lang_entity_audit.py` | 语言层 identity ↔ client 行身份逐键连接；四表判定 | 8/8 rc 0 | 6 表 rc 0 |
| `scripts/b58_table_coverage.py` | 全表覆盖索引，四口径分离（proven/candidate/typed/traversable） | 8/8 rc 0 | rc 0 |

均支持 `--help` / `--source-root` / `--out` / `--table` / `--limit` / `--selftest`；exit 0/1/2；`--out` 强制限制在本 worktree（越界实测 rc 2）。

### 机读产物（`reports/b58_database_fields/`）

- `table56_agreement_oracle_audit.json` — 19 项检查、6 行原始字节、22 语言名称/短名、unknown spans、`evidence.L2` 与 `evidence.not_proven`。
- `lang_entity_join_audit.json` — 6 张表 × 22 语言的键集、槽位占用、join 率、框架判定。
- `ALL_TABLE_FIELD_COVERAGE.json` — 59 表覆盖索引 + `falsified_prior` 记录。
- `table56_lang8_cn.json`、`table25_structural_probe.json`。
- `HANDOFF.md`（本文件）、`../scratch/b58_database_fields/PROGRESS.md`。

## 2. 核心结论

### 2.1 table_56 = agreement（L2，已证）

三条独立官方产物交叉，identity 值逐字节相等：

1. 官方 Editor XML：`table=56`、`property=1095201646`、`db_unique_id=4294967297`、`odvl=EU`、`new_value=B56EU`、client+language 双 true。
2. 出厂 DAT：`client_db`/`server_db` table_56 均 6 行 ×13 B（`14+6*13+8=100`），row0 `+4..+11` = `0100000001000000` → u64 `4294967297`；两库 payload sha256 相同（`10b2fe7f…`）。
3. 出厂语言层：`lang_db_2400` 22 个语言包全 6 行，键 1..6；英文 row1 `European Union`/`EU`。

`property 1095201646` = 4cc `AGsn` → agreement.xml Short Name（b59 独立同结论）。

### 2.2 语言层 identity join（新，四表）

| table | 行 | join | 框架 | 语言槽 | 判定 |
|---:|---:|---|---|---|---|
| 23 | 278 | 278/278 | 定长 14 B | 3 | stage/round 名称表，L2 candidate |
| 35 | 890 | 890/890 | 定长 15 B | 0 | 纯身份表，**无名称** |
| 47 | 2488 | 2488/2488 | **变长 34–76 B** | 2 | 次国家级地区名，L2 candidate |
| 19 | 28 | 28/28 | 定长 | 1（空） | 名称在 variant 槽 |
| 22 | 449 | 无语言文件 | 定长 | — | 无语言层参照 |
| 56 | 6 | 6/6 | 定长 13 B | 2 | agreement，L2 proven |

### 2.3 推翻 b46 的 table_47 结论（重要负证据 → 正证据）

b46 `SMALL_TABLES.md`：table_47 = "11 B 前缀 + 44 B 定长行"。

实测对照：

| 假设 | 行序号命中 | 行内 identity 命中 | 连续闭合 |
|---|---:|---:|---|
| 定长 44 B | 3/2488 | 52/2488 | — |
| **变长（identity 锚定）** | **2488/2488** | **2488/2488** | **是，末行止于 payload-8** |

行长分布：41(1379) / 46(877) / 51(129) / 56(79) / 71(14) / 61(6) / 76(2) / 34(1) / 42(1)。
每行尾不变式：`[-12:-8]`=0-based 行序号、`[-8:]`=identity 重复 u32 对，均 2488/2488。

**44 B 只是总长度碰巧整除。** 已在 `ALL_TABLE_FIELD_COVERAGE.json` 的 `falsified_prior` 中显式记录，并未静默改写旧报告。

### 2.4 table_23 与 schema 槽位数吻合

`stage name.xml` 声明 **3 个 language slot**（SNna/SNsn/SNpn）；table_23 语言行恰好 **3 个字符串槽**。英文名是阶段标签（Replay/First Leg/Round of 16/League Phase/Upper Playoffs）。但英文 slot1/slot2 全空、简中 slot1 全有值，槽位定名仍需 oracle → 保持 candidate。

## 3. 诚实边界（必须随结论引用）

- **13 B 行内无 AGsn 文本偏移**；AGsn 是 client/language 字段，文本在语言层。
- `row+0` 序号/random id、`row+12` flag/padding、identity u64 哪一半是 unique id：**均未证明**。
- 语言层字符串后的 `0xFF`（132/132）、variant 计数 0：疑似 NULL 哨兵，**未证明**。
- 本机只装 22 语言包（1..5、9、13、14、20、23 不存在），**不可写"126 语言都有数据"**。
- `B56EU` 在出厂所有 payload 中不存在（仅 Editor 保存，未导出到游戏库）。
- **table 编号 → 实体** 除 table_56 外**均未证明**：23/47 是"内容 + 槽位数吻合"的 candidate，不是编号枚举证据。
- table_35 的"无名称"是**对语言层的否定结论**，不代表该表无任何字段。
- **无 L4**：本轮零 GUI、零游戏内验证。Terra 额度见底、b56 STOP。

## 4. 覆盖索引口径

`ALL_TABLE_FIELD_COVERAGE.json` 分四档，互不冒充：

| 档位 | 数字 | 定义 |
|---|---:|---|
| `raw_traversable` | 50/59 表 | 行框架/边界算术验证；**不含字段名** |
| `typed` | 4/59 表 | 逐字段字节偏移/宽度（2/3/21/25，来自 b47；47 因已证变长被清零） |
| `semantic_proven` | 13 表 / 18 锚点 | 官方产物逐值对照 |
| `semantic_candidate` | 4 表 / 6 锚点 | 证据一致但未排除替代映射 |

- 边界未解 9 张 server 表：12/24/32/36/45/48/59/71/72。
- b46/b47 继承的锚点保留原 hedging：table_21 Old Trafford 容量 74031 vs 公开 74140 **故意不匹配**，只标 candidate。
- `table_56.server.entity_mapping_superseded` 记录：server 侧旧 unknown 已被 client 侧 L2 + payload sha 相同取代。

## 5. 测试与真实退出码

```
py -V:3.12 -I scripts/b58_table56_oracle.py --help                                        rc 0
py -V:3.12 -I scripts/b58_table56_oracle.py --selftest                                    rc 0  (11/11)
py -V:3.12 -I scripts/b58_table56_oracle.py --out .../table56_agreement_oracle_audit.json rc 0  (19/19)
py -V:3.12 -I scripts/b58_table56_oracle.py --language 8 --language 1000002 --out ...     rc 0
py -V:3.12 -I scripts/b58_table56_oracle.py --table 25 --limit 2 --out ...                rc 0
py -V:3.12 -I scripts/b58_table56_oracle.py --out <work-root>\fm24\evil.json                 rc 2
py -V:3.12 -I scripts/b58_lang_entity_audit.py --help                                     rc 0
py -V:3.12 -I scripts/b58_lang_entity_audit.py --selftest                                 rc 0  (8/8)
py -V:3.12 -I scripts/b58_lang_entity_audit.py --table 23 --table 35 --table 47 \
             --table 19 --table 22 --table 56 --out .../lang_entity_join_audit.json        rc 0
py -V:3.12 -I scripts/b58_table_coverage.py --help                                        rc 0
py -V:3.12 -I scripts/b58_table_coverage.py --selftest                                    rc 0  (8/8)
py -V:3.12 -I scripts/b58_table_coverage.py --out .../ALL_TABLE_FIELD_COVERAGE.json       rc 0
```

审计自查出并修掉 10 个真实缺陷，其中 3 个会产生**假阳性**：`typed` 用 stride 判定、server `unresolved` 字符串为真被判可遍历、candidate 字段被计入 proven。

## 6. 剩余工作（按证据优先级）

1. **table_47 变长行内部结构**：行头 25 B 前缀 + 变长中段仍未解。有 2488 行真实样本可做多语言对齐，是当前最高价值的具体缺口。
2. **table_23 槽位定名**：需一次独立 oracle（改 SNsn/SNpn），Terra 不可用 → 待验证。
3. **table_25 competition**：127 B、duni@118、`ccti/cnti/cpcm` 已 L2；补 level/名称/国家关联，沿用 b47 slot_map。
4. **club table_3**：9 个 terminal auxiliary ordinal、Csti 单样本、Crep/颜色槽。
5. **server_db 9 张未解边界 + summary.dat**：无 L2，需独立参照。
6. **table_19 variant 槽**语义（非洲的/亚洲的…）未定名。

## 7. 未触碰

未改 `b57` 人员模块、`b59` schema/wire 模块、共享 `docs/STATUS.md`/`README.md`/`codec_tables.json`/`run_regression.py`；未写主树；未提交。

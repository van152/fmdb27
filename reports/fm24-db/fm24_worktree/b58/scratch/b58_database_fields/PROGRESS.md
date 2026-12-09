# b58 进度 — 非人员数据库表字段解析

scope = database_fields。工作树 `<work-root>\fm24_worktree\b58`，分支起点 `bca88d3`。

## 约束摘要（本通道）

- 只读游戏安装库（`<steam-lib>\...\db\2430\2430_fm` + `db\2400\2400_fm`）、主树资料（绝对路径）；所有输出只写本工作树。
- 不起 GUI、不 attach、不截图、不启动模型/子代理；GUI 只归 b56。
- 不改人员属性解析（b57）与 schema/wire 映射（b59）；可最小改 b46/b47/b50/b51 所属读取器。
- 不提交、不推送、不合并。
- 2026-11-17：Terra 额度见底、b56 已 STOP，**不再发需要即时 GUI 的 oracle 请求**；后续全部离线。

## 检查点

### C0 — 接手（2026-11-17）

已读本树 AGENTS.md、docs/STATUS.md、tmp_b46/b47/b50/b51 PROGRESS、reports/dbdat_decode 摘要。总线 b58 目录在接手时只有初轮 503 上游错误，无任何研究产物。

### C1 — table_56 Agreement 独立 oracle 首包（完成，rc 0）

**结论**：`table_56 = agreement` 升 L2（此前 b46/b50 均标 unknown）。

三条独立官方证据：

1. 官方 Editor XML（b56 `b56-oracle-eu-shortname-1407.xml`）：`database_table_type=56`、`property=1095201646`、`db_unique_id=4294967297`、`odvl=EU`、`new_value=B56EU`、client+language field 双 true。
2. 出厂 `client_db`/`server_db` `table_56.dat`：6 行 ×13 B，v3569；row0 `+4..+11` = `0100000001000000` → u64 `4294967297`，**与 XML db_unique_id 逐字节相等**。
3. 出厂基础语言层 `lang_db_2400` `{lang}_56.dat`：22 个已装语言包全部 6 行，键 1..6；英文 row1 = `European Union` / `EU`。

`property 1095201646` 大端 4cc = `AGsn` → `agreement.xml#agrm` Short Name（b59 独立同结论）。

**纠正**：`LANG_LAYER.md` 把 table 56 标为"（空）"，实为 **2430 更新层**为空；**2400 基础层有全量 6 行**。

**诚实边界**：13 B 行内无 AGsn 文本偏移（AGsn 是 client/language 字段，文本在语言层）；`row+0` 序号/random id、`row+12` 语义、identity u64 哪一半是 unique id 均未证明；本机只装 22 语言包；无 L4。

### C2 — 语言层 identity join 审计（完成，rc 0）

新 CLI `b58_lang_entity_audit.py`，对 6 张表做"语言层键 ↔ client 行身份"逐键连接：

| table | client 行 | 语言层键命中 | 行框架 | 名称槽 |
|---:|---:|---:|---|---|
| 19 | 28 | 28/28 | 定长 | 1（空槽，内容在 variant） |
| 22 | 449 | 语言层无文件 | 定长 | — |
| 23 | 278 | **278/278** | 定长 14 B | **3** |
| 35 | 890 | **890/890** | 定长 15 B | 0（纯身份表） |
| 47 | 2488 | **2488/2488** | **变长 34–76 B** | 2 |
| 56 | 6 | 6/6 | 定长 13 B | 2 |

#### 发现 1：table_23 是 stage/round 名称表（L2 candidate）

- 278/278 语言键与 client 行身份完全一致，22 种语言键集**完全相同**。
- 英文名：Replay / First Leg / Second Leg / Decider / First Round…Round of 16 / League Phase / Upper Playoffs / Lower Playoffs。
- 简中名：重赛 / 第一回合 / 第二轮 / 联赛阶段…
- `stage name.xml` 在 schema 中恰好声明 **3 个 language slot**（SNna/SNsn/SNpn），table_23 语言行恰好 **3 个字符串槽**。
- 但英文 slot1/slot2 **全空**（278/278），简中 slot1 **278/278 有值**、slot2 277/278。槽位对应关系仍需独立 oracle 才能定名 → 保持 candidate。

#### 发现 2：table_47 行是变长，b46 的 44 B 定长结论被推翻

- b46 `SMALL_TABLES.md` 称"11 字节前缀后 44 B 定长行"。实测：
  - 定长 44 B 假设：行序号仅在 **3/2488** 行命中，行内 identity 仅 **52/2488** 行命中。
  - 变长模型：**2488/2488** identity 命中、**字节完全连续**、末行精确止于 `payload_end - 8`。
  - 行长分布：34(1) / 41(1379) / 42(1) / 46(877) / 51(129) / 56(79) / 61(6) / 71(14) / 76(2)。
- 每行尾部不变式：`[-12:-8]` = 0-based 行序号（2488/2488）、`[-8:]` = identity 重复 u32 对（2488/2488）。
- 名称内容是**次国家级地区名**：London / West Midlands / South-East / Cantabria / North-West Bulgaria / Bandiagara。简中：英格兰东南、伦敦、中英格兰西。
- 因此 `table_47 = local_region` 是 L2 candidate（内容 + 2488/2488 键连接），但行布局已从"定长"改为**已证变长**。

#### 发现 3：table_35 有 890 个身份但**零名称**

- 890/890 键连接成立，22 语言键集相同，但所有语言的字符串槽**全空**（0 个非空）。
- 结论：这是纯身份/引用表，不含本地化名称。**不要**给它编字段名。

#### 发现 4：table_19 的名称在 variant 槽而非主槽

- 28 行；英文语言文件 count=0（无英文名），简中 28 行全部 `slot0=''` 但 **28/28 有 variant**，内容为 `非洲的`/`亚洲的`/`加勒比海的`/`中美洲的`/`中欧的`/`东欧的`。
- 语义像"大洲/地区形容词"，但 variant 的确切 schema 槽位未证明。

### C3 — 全表覆盖索引（完成，rc 0）

`ALL_TABLE_FIELD_COVERAGE.json`：client 20 表 + server 59 表，四口径分离（proven / candidate / typed / traversable）。

| 口径 | 数量 |
|---|---:|
| raw_traversable | 50/59 |
| typed | 4/59 |
| semantic_proven（表数） | 13 |
| semantic_candidate（表数） | 4 |
| proven 字段锚点 | 18 |
| candidate 字段锚点 | 6 |

边界未解 9 张 server 表（12/24/32/36/45/48/59/71/72）保持 `raw_traversable=false`。

## 已运行命令与真实退出码

```bash
py -V:3.12 -I scripts/b58_table56_oracle.py --help                                    # 0
py -V:3.12 -I scripts/b58_table56_oracle.py --selftest                                # 0, 11/11
py -V:3.12 -I scripts/b58_table56_oracle.py --out .../table56_agreement_oracle_audit.json  # 0, 19/19
py -V:3.12 -I scripts/b58_table56_oracle.py --language 8 --language 1000002 --out ...     # 0
py -V:3.12 -I scripts/b58_table56_oracle.py --table 25 --limit 2 --out ...                # 0 (仅结构)
py -V:3.12 -I scripts/b58_table56_oracle.py --out <work-root>\fm24\evil.json                 # 2 (越界拒绝)
py -V:3.12 -I scripts/b58_lang_entity_audit.py --help                                 # 0
py -V:3.12 -I scripts/b58_lang_entity_audit.py --selftest                             # 0, 8/8
py -V:3.12 -I scripts/b58_lang_entity_audit.py --table 23 --table 35 --table 47 \
             --table 19 --table 22 --table 56 --out .../lang_entity_join_audit.json     # 0
py -V:3.12 -I scripts/b58_table_coverage.py --help                                    # 0
py -V:3.12 -I scripts/b58_table_coverage.py --selftest                                # 0, 8/8
py -V:3.12 -I scripts/b58_table_coverage.py --out .../ALL_TABLE_FIELD_COVERAGE.json   # 0
```

### 自测/审计抓到的真实缺陷（已修）

1. 行边界断言硬编码 `+21`（应为 `14 + 13n + 8`）。
2. 语言 id 假设 1..126，实际只有 22 个已装包；改为枚举归档。
3. synth 载荷头漏 `header_extra` 2 字节。
4. `typed` 误用 stride 判定（框架≠字段类型）。
5. server `row_boundary: "unresolved"` 字符串为真被判可遍历；加 `is_resolved_boundary()`。
6. `tables` 键为 str，server 侧用 int 判断导致重复覆盖。
7. `language_label(1000002)` 误用 `LANGUAGE_ORDINALS[i-1]`；须走 `language_label()`。
8. 语言行 string slot 为空时 `s[0]` IndexError。
9. candidate 字段一度被计入 `semantic_proven`；已拆成 `proven`/`candidate` 两级。
10. table_47 被 b46 标为定长时仍残留 `typed` 信用；已用 `FALSIFIED_PRIOR` 强制清零。

## 下一步（按证据优先级）

1. table_23 三个 slot 的定名需要一次独立 oracle（改 SNsn 或 SNpn），当前 Terra 不可用 → 记待验证。
2. table_47 变长行的**内部字段结构**仍未解（行头 25 B 前缀 + 变长中段）；需要更多语言/样本对照。
3. table_25 competition 127 B：`ccti/cnti/cpcm` 已有 L2，补 level/名称/国家关联。
4. club table_3 的 9 个 terminal ordinal、Csti 单样本、Crep/颜色槽。
5. server_db 9 张未解边界 + summary.dat。

# 外部渠道 2 第二棒任务书（EXT-3 / ZCode）：FM27 大三主表 `soft / helper_computed` 深度清零 + `NTC`/`TEAM` 剩余槽位全闭合 + 15 硬枚举 & `table_extra_3/9/24` L3 语义总攻

> **任务定位**：接力你刚刚完美交付的 `EXT-2`（79/79 表 96.66% Wire Join + 412 新字段定级），向 **超越 FM24 的极限静态 L3 闭合** 发起终局冲刺！
> **工作区**：`<source repo>`（独立目录隔离，绝不与主仓库 `w*` 或 `EXT-1` 冲突）

---

## 一、五大核心目标（每一项都是超越 FM24 的实锤增量）

### 目标 1：大三主表 + NTC 共 **279 个 `soft / helper_computed / delegated` 4CC** 深度 2-hop / 3-hop 静态清零
- `EXT-2` 中 `big3_semantics.json` 尚留有 **279 个 `soft` 桶字段**：
  - `club`：**162 个**
  - `comp`：**87 个**
  - `national_team_container`：**25 个**
  - `nation`：**5 个**
- 逐条追踪它们的 2-hop / 3-hop helper、子对象指针解引用（如 `CLUB_FINANCE`、`CLUB_IN_GAME_DATA`、`COMP` 集合指针、`NATION+0x108 -> NTC`、`TEAM_CONTAINER`）、以及 `table_extra_3` / `table_extra_9` 承载槽位：
  - **可转正为真实持久化 L3 的**（找到真实 `mem_off` / `subobj_path` / `extra_table_off` / `child_table`）：全部升级为 `closed`（带精确 VA + 行号 + wire/extra 证据），把 `club` / `nation` / `ntc` / `comp` 的硬净覆盖率推向极限！
  - **真·纯计算/派生/编辑器规则层 UI 投影的**（如 `EDxx` 家族、聚合统计值、内存缓存）：逐条写明精确 `computed_reason` + 最终停止 VA（彻底终结“待定 `helper_computed`”状态，实现 **0 悬案**！）。

### 目标 2：`NTC`（`server/9`, `client/9`）剩余 21% 列表槽位 + `TEAM`（`server/24`）& 全 79 表剩余 `unmatched_reads` 清零
- `EXT-2` 的 `wire_join_79of79.json` 已达到 **96.66%（12,498 / 12,930）**，剩余未匹配高度集中在：
  - `server/9`（`NATIONAL_TEAM_CONTAINER`，未匹配 40 个簇 / 21% 列表区）；
  - `client/9`（`NATIONAL_TEAM_CONTAINER`，未匹配 40 个簇）；
  - `server/24`（`TEAM` / `NATIONAL_TEAM` / `TEAM_BASE`，未匹配 40 个簇）；
  - 以及其他表剩余全部未匹配 read 站点（总共仅 432 处！）。
- 请逐一反编译这些 `unmatched_reads` 对应的精确 `caller VA`（直接在你已有的 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 副本上反编译，无需重新复制！），查清：
  - `NTC` 行内 squad / competition / transfer_preference / tax_rule / agreement / ranking 列表区每个元素结构的真实字段语义与对应 4CC；
  - `TEAM` / `NATIONAL_TEAM` / `TEAM_BASE` 中每一处未匹配读流的精确成员偏移、语义与关联表；
  - 将全 79 表 Wire Join 匹配率从 **96.66% 推升至 ≥99%（目标是把所有真持久化字段 100% 具名闭合，余下仅纯内部控制字/保留字节并精确标注！）**。

### 目标 3：`table_extra_3.dat` / `table_extra_9.dat` / `table_extra_24.dat` 完整 L3 4CC 语义映射
- 定位 FM27 `editor.exe` 读写 `table_extra_3`（100,432 行，对应 `CLUB` 扩展子对象 / 22 个 `cnst` 契约状态投影 / 俱乐部名称与额外状态）、`table_extra_9`（502 行，对应 `NTC` 男/女足双容器名称与 `TCrs` 后缀）、`table_extra_24`（100,930 行 × 82B 定长，对应 `TEAM` 扩展记录）的真实 C 函数；
- 产出三大 Extra 表每个字段偏移的完整 L3 语义与 4CC 绑定（尤其把 `club.xml` 中落在 `table_extra_3` 里的 `cnst`/名称/扩展 4CC 全部收归 `closed`，直接拉高 `club` 净覆盖率！）。

### 目标 4：FM27 **15 个硬枚举（Hard Enums）** L3 整数值全量提取
- 前期 `<fm27 worktree>/fm27main\data\fm27_enum_diff.json` 证实：FM24 的 15 个硬枚举（经 FM24 IDA L3 提取）在 FM27 XML 中有 **6 个空占位（含 `mj+c`）+ 9 个缺失**。
- 在 FM27 `editor.exe`（`fm27_editor_work.i64`）中直接反编译这 15 个硬枚举的真实枚举注册/字符串表/switch 映射，逐个输出 FM27 的完整 `(enum_id, int_value, label, editor_va)`，并与 FM24 `enum_extras` 做精确 diff，补齐 FM27 枚举体系最后一块拼图！

### 目标 5：合并产出升级版 **FM27 Master L3 Schema v2**
- 将目标 1–4 的全部 L3 增量无损合并，生成：
  - `reports/ext3_master_l3_schema_v2.json`（完整覆盖 79 表 + 3 大 Extra 表 + 大三主表 0 悬案分桶 + 15 硬枚举）
  - `reports/ext3_hard_enums_l3.json`
  - `reports/ext3_deep_closure_report.md`（对比 `EXT-2 → EXT-3` 每一项覆盖率跃升表！）

---

## 二、复用资源与硬约束

- **工作区**：`<source repo>`（Python 一律 `py -V:3.12 -B`）
- **直接复用你 `EXT-2` 已经建好的工作副本（只读复用，绝不碰 `fm27main` 原始源）**：
  - `<source repo>\scratch\ext2_l3_semantics\fm27_editor_work.i64`
  - `<source repo>\scratch\ext2_l3_semantics\out\ida\funcs\*.c`（已有 1,308 个反编译函数）
  - `<source repo>\reports\ext2_master_l3_schema.json`
  - `<source repo>\scratch\ext2_l3_semantics\out\big3_semantics.json` & `big3_field_rows.json` & `wire_join_79of79.json`
- **主仓库已落盘可只读参考的新产物**：
  - `scripts/w2_01_grammar.py` & `scripts/w2_01_layouts.py`（79/79 纯 Python 精确行文法，含 `server/9`、`server/24`、`server/3`、`server/25` 精确字节结构！）
  - `scratch/w3_01_roundtrip/out/fk_graph_79tables.json`（44 条外键边实证）
  - `<fm27 worktree>/fm27main\data\fm27_enum_diff.json`（15 硬枚举清单与 FM24 参照）
  - `<fm24 worktree>\scripts\t71_club100_cnst.py`、`t82_extra3_remaining.py`、`t146_club_gaps_v5.py`、`t147_nation_gaps_v5.py`、`t148_comp_gaps_collections.py`、`t149_edfx_upstream.py`（FM24 缺口清零方法论参考）
- **文件隔离边界**：
  - 允许写：`scripts/ext3_*.py`、`scratch/ext3_deep_closure/**`、`reports/ext3_*`
  - **严禁修改**：`scripts/w*`、`scripts/ext1_*`、`scripts/ext2_*`、`scripts/fm27_config.py`、`AGENTS.md`、外部只读目录；**严禁启动游戏或编辑器**（纯静态 L3 任务，L4=0）。

---

## 三、硬验收门槛（完成前必须全过）

1. `py -V:3.12 -B scripts/ext3_big3_deep_closure.py --selftest` 退出码 `0`：279 个 `soft` 字段 100% 逐条完成终局裁决（转正为持久化 L3 或带精确停止 VA 的 `confirmed_computed_or_ui`，**0 模糊悬案**）。
2. `py -V:3.12 -B scripts/ext3_ntc_team_wire_closure.py --selftest` 退出码 `0`：`server/9`、`client/9`、`server/24` 及全 79 表剩余 `unmatched_reads` 全部追完 `caller VA`，全 79 表 Wire Join 匹配率跃升并给出完整逐簇证据。
3. `py -V:3.12 -B scripts/ext3_extra_tables_l3.py --selftest` 退出码 `0`：`table_extra_3`、`table_extra_9`、`table_extra_24` 全部给出精确 `editor.exe` 读写 VA 与字段 4CC 语义映射。
4. `py -V:3.12 -B scripts/ext3_hard_enums_l3.py --selftest` 退出码 `0`：15 个 FM27 硬枚举全部给出 L3 提取结果（若某枚举确认从 FM27 删除则保留精确负证据 VA）。
5. 产出 `scratch/ext3_deep_closure/out/DONE.md`、`reports/ext3_master_l3_schema_v2.json`、`reports/ext3_hard_enums_l3.json`、`reports/ext3_deep_closure_report.md`。

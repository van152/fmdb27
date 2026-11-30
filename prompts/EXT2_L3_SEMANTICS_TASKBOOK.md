# 外部渠道 2 任务书（EXT-2）：FM27 `editor.exe` 全 79 编号表 4CC ↔ 内存偏移 ↔ Wire 偏移 L3 语义大总账

> **任务定位**：FM27 数据库逆向工程中**另一条工作量最大、语义密度最高**的核心主线（彻底打通 FM27 3,307 个 Schema 字段代码与 79 张编号表二进制字段的 L3 语义映射，含 FM27 新增 354 字段与 `nation`/`national_team_container` 拆分！）。
> **工作区**：`<source repo>`（所有新建脚本与产物只写本任务专属目录）

---

## 一、核心目标（全部必须达成）

把 FM27 `server_db.dat`（59 张编号表 + `table_extra_3/9/24`）与 `client_db.dat`（20 张编号表 + `table_extra_3/9`）的二进制字段从“纯字节/匿名列”升级为**全量 L3 具名语义 Schema**，并彻底吃透 FM27 相对 FM24 的全部结构变化：

1. **全量 `db::*` 类的 `slot[2]` (`get_property`) / `slot[3]` (`set_property`) / `slot[5]` (`register_properties`) / `slot[19]` (`read_server`) / `slot[20]` (`read_client`) 1-hop & 2-hop 反编译与 4CC 提取引擎（`scripts/ext2_extract_4cc_l3.py`）**
   - 移植并升级 FM24 `t97_extract_4cc_mem.py` + `t108_extract_4cc_v2.py` 流水线到 FM27 `editor.exe`。
   - 对全部 `db::*` 表类提取每个 `case 0xXXXXXXXX`（4CC）到 `(mem_off, offset_space, width, type, helper_chain, role)` 的 L3 映射，支持 `this` 偏移、subobject 两级偏移、child_table 转发、以及 `confirmed_computed_or_ui` 诚实分类。
2. **大三主表（加 `national team container.xml` 拆分体）深度 L3 语义闭合（`scripts/ext2_big3_semantics.py`）**
   - **CLUB（`table_3` + `table_extra_3` + `club_links`）**：对标 FM27 `club.xml`（597 字段，含 20 个 FM27 新增字段），冲刺净覆盖率 ≥90%，全量闭合 `CLUB` 主行、子表及 `table_extra_3`（含 `cnst` 投影及 FM27 新增子对象）。
   - **NATION + NATIONAL_TEAM_CONTAINER（`table_10` + `table_9` + `table_extra_9`）**：FM27 的最大架构变更之一（FM24 `nation.xml` 414 字段拆分为 `nation.xml` 63 + `national team container.xml` 377，且 `table_9` 由 251 行增至 **502 行**，支持男足/女足双国家队容器！）。完整打通 `table_10` ↔ `table_9` ↔ `table_extra_9` 的所有字段 4CC 语义与男/女足关联关系，净覆盖率冲刺 ≥95%。
   - **COMP（`table_25`）**：对标 FM27 `comp.xml`，闭合主行全部 4CC 与集合层（`+0xe8/+0xc0/+0xc8/+0xd0/+0xd8/+0x100` 等在 FM27 中的新偏移与业务语义），净覆盖率冲刺 ≥90%。
3. **高频非主表 + 其余 60+ 编号表全量语义目录与槽位 L3 闭合（`scripts/ext2_all_tables_semantics.py`）**
   - 重点深度闭合：`table_21` (`STADIUM`)、`table_24`+`table_extra_24` (`TEAM`/`NATIONAL_TEAM`)、`table_0` (`AWARD`)、`table_2` (`CITY`)、`table_5` (`CONTINENT`)、`table_6` (`DERBY`)、`table_7` (`MEDIA_SOURCE`)、`table_8` (`LANGUAGE`)、`table_18` (`INJURY`)、`table_19` (`REGION`)、`table_22` (`WEATHER`)、`table_23` (`STAGE_NAME`)、`table_27` (`LOCAL_REGION`)、`table_35` (`AGREEMENT`)、`table_41` (`CURRENCY_RECORD`)。
   - 其余全部编号表（`table_1`, `12`, `26`, `29`..`73` 共 59+20=79 张）全部输出表身份（RTTI 类名、工厂 case ID、所属实体）+ `slot[2]/slot[3]/slot[19]` 槽位级 L3 语义映射（无 4CC 槽位诚实标注内存偏移、宽度、用途推断及是否服务端专有）。
4. **FM27 354 个新增 4CC 字段专项追踪（`scripts/ext2_fm27_new_fields.py`）**
   - 以 `<fm27 worktree>/fm27main\data\fm27_vs_fm24_fields.json` 中的 354 个 FM27 新增字段 + 2 个异型字段（`Nfrp`, `lpnd`）+ 56 个删除字段为逐条清单，在 `editor.exe` 中逐个定级：
     - 持久化在哪个表的哪个 `mem_off` / `wire_off`（L3）；
     - 还是仅在 `people_db`（标明交接给 EXT-1）；
     - 还是仅在规则组 `format.fmf` / UI 计算层无 `.dat` 槽位。
5. **与 Wire 偏移（Unicorn 轨迹 / `slot[19]` 静态读取计划）统一 Join 产出总账**
   - 若主仓库侧 `scratch/w1_01_unicorn/` 已产出 FM27 全 79 表 Unicorn `wire_traces`（含每次读流的 `wire_pos` + `obj_off`），直接做自动 Join 生成 `reports/ext2_master_l3_schema.json`！
   - 若启动时 `w1_01_unicorn` 尚未落盘，**不要等待**！先直接从 `fm27_editor_work.i64` 提取 `4CC <-> mem_off` 和静态 `slot[19]` `mem_off <-> wire_order` 映射表，等 `scratch/w1_01_unicorn/out/wire_traces_79of79.json` 出现后运行你的 `--join` 子命令 10 秒完成最终合并！

---

## 二、环境、路径与已有资产

- **工作区根目录**：`<source repo>`（先读 `AGENTS.md` 与 `scripts\fm27_config.py`）
- **Python 环境**：`py -V:3.12 -B`（已装 `zstandard`, `unicorn`, `capstone`, `pefile`, `sqlite3`, `lxml`, `numpy`）
- **IDA Pro 9.4 `idalib`**：`<IDA install>/idalib/python`
- **已建好的 FM27 `editor.exe` IDA 数据库（605 MB，只读源！）**：
  `<fm27 worktree>/fm27main\ida\fm27_editor.i64`
  > ⚠️ **强制要求**：必须先复制到 `<source repo>\scratch\ext2_l3_semantics\fm27_editor_work.i64` 再打开，严禁直接读写只读源！
- **FM27 已有 Schema 与 Diff（严格只读，直接当分母台账）**：
  - `<fm27 worktree>/fm27main\reports\fm27_schema_index.json`（106 XML 全部字段/枚举索引）
  - `<fm27 worktree>/fm27main\data\fm27_vs_fm24_fields.json`（3,307 distinct codes，含 354 新增 / 2 异型 / 56 删除 / `nation`→`national team container` 拆分全表）
  - `<fm27 worktree>/fm27main\data\fm27_enum_diff.json`
- **FM24 蓝本参考（严格只读）**：
  - `<fm24 worktree>\scripts\t95_ida_vtables.py`
  - `<fm24 worktree>\scripts\t97_extract_4cc_mem.py`
  - `<fm24 worktree>\scripts\t108_extract_4cc_v2.py`
  - `<fm24 worktree>\scripts\t109_big3_l3_join.py`
  - `<fm24 worktree>\scripts\t110_master_l3_schema.py`
  - `<fm24 worktree>\scripts\t117_big3_gap_closure.py` / `t125_big3_gap_closure.py` / `t136_big3_final_closure.py`
  - `<fm24 worktree>\scripts\t146_club_gaps_v5.py` / `t147_nation_gaps_v5.py` / `t148_comp_gaps_collections.py` / `t149_edfx_upstream.py`
  - `<fm24 worktree>\scripts\t150_remaining_tables_semantics.py` / `t156_highfreq_tables_l3.py`
  - `<fm24 worktree>\scratch\t121\out\master_79of79_l3.json`（FM24 79 表最终 L3 成果参照）
- **可共享读取的主仓库并行产物（只读，出现后即可直接复用）**：
  - `<source repo>\scratch\w1_03_ida\out\`（主仓库 `主任务` 的 IDA 批反编译缓存）
  - `<source repo>\scratch\w1_01_unicorn\out\`（主仓库 `主任务` 的 FM27 全表 RTTI 工厂 + Unicorn `wire_traces`）

---

## 三、文件隔离边界（严防冲突）

- **允许新建/修改**：
  - `<source repo>\scripts\ext2_*.py`
  - `<source repo>\scratch\ext2_l3_semantics\**`
  - 最终交付物：`<source repo>\reports\ext2_master_l3_schema.json`、`<source repo>\reports\ext2_fm27_new_fields.json`、`<source repo>\reports\ext2_l3_report.md`
- **禁止修改**：
  - 其他 `scripts/w*_*.py`、`scripts/ext1_*.py`、`scripts/fm27_config.py`、`AGENTS.md`
  - 任何外部只读目录（`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...`）
  - 完成后写 `scratch/ext2_l3_semantics/out/DONE.md`，由主仓库统一验收合入主分支。

---

## 四、推荐执行路线

1. **阶段 A（独立搭建 FM27 4CC 静态地图）**：复制 `fm27_editor.i64` → `scratch/ext2_l3_semantics/fm27_editor_work.i64`；定位表工厂（`switch table_type` 0..73）与全部 `db::*` RTTI/vtable（266 类），批量反编译 `slot[2]/slot[3]/slot[5]/slot[19]/slot[20]` + 1-hop/2-hop 辅助函数。
2. **阶段 B（4CC ↔ `mem_off` 全自动抽取 v2）**：跑通 `ext2_extract_4cc_l3.py`，覆盖全部 79 表类及辅助子对象（`CLUB_FINANCE`, `TEAM_CONTAINER`, `STADIUM_CHANGE`, `STARTING_*` 等），输出 `fourcc_mem_map.json`（含 `GET==SET` 一致性校验）。
3. **阶段 C（大三主表 + `NTC` 拆分深挖）**：重点攻克 `club`（597）、`nation`+`national team container`（63+377）、`comp`（255+），逐条清理 `helper_computed`、`subobject`、`bitfield`、`cnst` 投影、`table_extra_3/9` 与 `EDxx` UI-only 项，建立真实分母台账（参考 FM24 `t78_xml_denominator.py`）。
4. **阶段 D（高频非主表 + 剩余 60+ 表 + 354 新字段总清点）**：补齐 `stadium/team/award/city/continent/derby/media/language/injury/region/weather/stage_name/local_region/agreement/currency` 以及剩余全部编号表；逐条给 354 个 FM27 新增字段定级。
5. **阶段 E（Wire Join 终局闭合）**：读入 `scratch/w1_01_unicorn/out/` 的 FM27 Unicorn 轨迹（或自建静态 `slot[19]` 偏移序列），将 `(4CC <-> mem_off)` 与 `(mem_off <-> wire_off)` 精确 Join，产出可供主仓库 `fm27_reader` / `fm27_sdk` 直接消费的机读 JSON 总账 `reports/ext2_master_l3_schema.json`！

---

## 五、硬验收门槛（完成前必须全过）

1. `py -V:3.12 -B scripts/ext2_extract_4cc_l3.py --selftest` 退出码 `0`：覆盖 79/79 编号表对应类，所有 L3 条目附带 `editor.exe` 精确 VA、`mem_off`、`slot[2]/slot[3]` 互证状态。
2. `py -V:3.12 -B scripts/ext2_big3_semantics.py --selftest` 退出码 `0`：
   - 给出 `club` / `nation`+`ntc` / `comp` 真实分母台账与净覆盖率（目标 ≥90%）；
   - 明确闭合 `nation.xml` → `national team container.xml` 拆分与 `table_9` 502 行男/女足映射机制。
3. `py -V:3.12 -B scripts/ext2_all_tables_semantics.py --selftest` 退出码 `0`：79/79 编号表全部具备表身份与槽位语义目录。
4. `py -V:3.12 -B scripts/ext2_fm27_new_fields.py --selftest` 退出码 `0`：354 新增 + 2 异型字段 100% 定级无遗漏。
5. 产出 `scratch/ext2_l3_semantics/out/DONE.md`、`reports/ext2_master_l3_schema.json`、`reports/ext2_fm27_new_fields.json`、`reports/ext2_l3_report.md`（严守 L1/L2/L3 证据分级，保留所有负结果，严禁宣称 L4）。

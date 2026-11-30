# 外部渠道 1 任务书（EXT-1）：FM27 人物库 `people_db.dat` + `basic_people_db.dat` + 人物属性 L3 全量零误差解析

> **任务定位**：FM27 数据库逆向工程中**工作量最大、链路最深**的两条主线之一（独立闭环，与主仓其他并行线零文件冲突）。
> **工作区**：`<source repo>`（所有新建脚本与产物只写本任务专属目录）

---

## 一、核心目标（全部必须达成）

彻底拿下 FM27 人物子系统（**701,095 行人物**，含 FM27 新增的女足与 74 个球员新字段 / 22 个通用人物新字段），达成以下 5 项硬交付：

1. **FM27 `editor.exe` 人物工厂与多态 `slot[19]` 反编译与 L3 语法树**
   - 在 `editor.exe` 中定位人物工厂（FM24 对应 `sub_1410992C0`）及所有 `person_type`（1=NON_PLAYER, 2=PLAYER, 3=ACTUAL_PLAYER_AND_NON_PLAYER, 4=OFFICIAL, 5=RETIRED_PERSON, 6=JOURNALIST 以及 FM27 是否新增类型）的 `vtable`、`slot[19]`（read_db）、`slot[2]/slot[3]`（get/set property）与全部子对象 reader。
   - 梳理 FM27 `VERSION = 0x0FA0` (4000) 下相对 FM24 (`0x0DF1` = 3569) 的全部新增/变更条件分支（特别是 `player.xml` 新增 74 字段、`person.xml` 新增 22 字段、女足相关字段）。
2. **Unicorn x86_64 机器码仿真 Oracle（`scripts/ext1_people_unicorn.py`）**
   - 移植 FM24 `<fm24 worktree>\scripts\t120_people_unicorn.py` 的技术路线到 FM27 `editor.exe`，对前 ≥5,000 行（并覆盖全部 `person_type`）运行真实 `editor.exe` 机器码，记录每次读流的 `(wire_pos, n, obj_off, caller)`，作为零误差黄金真值（Oracle）。
3. **`people_db.dat` 全量 701,095 行纯 Python 零误差流式解码器（`scripts/ext1_people_pure_py.py`）**
   - 零外部逆向依赖（运行期仅依赖 `zstandard`），**严禁启发式跳字节**，逐字节忠实还原 `editor.exe` C 文法。
   - 解码全部 **701,095 行 + 尾部 footer**，达成 **`diff == 0`**（100% 字节精确闭合），并与 Unicorn Oracle 前 5,000 行逐行 `(offset, ptype, row_len, ordinal)` 100% 一致！
4. **`basic_people_db.dat` 全量 701,095 行零误差解码 + L3 完整字段语义（`scripts/ext1_basic_people.py`）**
   - 闭合 `basic_people_db.dat` 全部 701,095 行（`diff == 0`），并对照 `BASIC_PERSON` 反编译代码给出每个字节偏移的 L3 字段语义（CA/PA/DOB/UID/姓名索引/国籍/俱乐部/性别等）。
5. **人物属性与 4CC L3 完整语义映射 + 球星/名帅原盘直读验证（`scripts/ext1_people_attributes_l3.py`）**
   - 完整解码并 L3 证明 **球员全部技术/精神/身体/守门/隐藏属性（FM24 为 69B 块 54/54 `PDxx`，需核实 FM27 是否扩容或新增属性）** 以及 **非球员/主教练全部属性（FM24 为 34 项）**，全部验证 `GET == SET`（`slot[2]` 与 `slot[3]` 同偏移互证）。
   - 结合 `server_db.dat` 中的 `name_table_extra_{0,1,2}.dat` 解析人名，抽取 ≥20 位现役球星（男足+女足）+ ≥15 位名帅完整属性卡作为 L2/L3 交叉验证样本。
   - **加分/终局目标**：若时间允许，顺带完成 `people_db.dat` + `basic_people_db.dat` 的位级无损回写验证（参考 FM24 `t151_people_roundtrip.py`）。

---

## 二、环境、路径与已有资产（直接复用，严禁重复造轮子）

- **工作区根目录**：`<source repo>`（先读 `<source repo>\AGENTS.md` 与 `scripts\fm27_config.py`）
- **Python 环境**：`py -V:3.12 -B`（已装 `zstandard`、`unicorn`、`capstone`、`pefile`、`sqlite3`、`lxml`、`numpy`）
- **IDA Pro 9.4 `idalib`**：`<IDA install>/idalib/python`
- **已建好的 FM27 `editor.exe` IDA 数据库（605 MB，只读源！）**：
  `<fm27 worktree>/fm27main\ida\fm27_editor.i64`
  > ⚠️ **强制要求**：使用前必须先复制到 `<source repo>\scratch\ext1_people\fm27_editor_work.i64` 再打开，**绝对不要直接打开只读源文件**！
- **FM27 原始输入（严格只读）**：
  - `<game root>/Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\people_db.dat`（76,492,617 B；12 字节 `tad.` 头 `03017461642ea00fa90e0900` 后接 Zstd；解压后头 6 字节为 `00 00` + `u32 count = 701,095`）
  - `<game root>/Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\basic_people_db.dat`（12,541,437 B；12 字节 `tad.` 头后接 Zstd；解压后头 `u32 count = 701,095` + `0x00` + `0x11` 行标记）
  - `<game root>/FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（52,636,672 B，ImageBase `0x140000000`，含 266 个 `.?AV...@db@@` RTTI 类）
  - FM27 Schema 与 FM24 Diff：`<fm27 worktree>/fm27main\data\fm27_vs_fm24_fields.json`、`<fm27 worktree>/fm27main\reports\fm27_schema_index.json`
- **FM24 蓝本参考（严格只读，直接看实现思路与坑点）**：
  - `<fm24 worktree>\scripts\t113_people_db_ida.py` / `t113b_people_ida.py`
  - `<fm24 worktree>\scripts\t115_basic_people_full.py` / `t123_basic_people_l3.py`
  - `<fm24 worktree>\scripts\t120_people_unicorn.py` / `t120b_people_ida.py`
  - `<fm24 worktree>\scripts\t122_people_l3_schema.py`
  - `<fm24 worktree>\scripts\t126_player_attributes_l3.py`
  - `<fm24 worktree>\scripts\t135_star_player_cards.py`
  - `<fm24 worktree>\scripts\t137_non_player_managers_l3.py` / `t137d_manager_cards_full.py`
  - `<fm24 worktree>\scripts\t138_people_pure_py.py`
  - `<fm24 worktree>\scripts\t151_people_roundtrip.py`

---

## 三、文件隔离边界（严防与其他并行 Agent 冲突）

- **允许新建/修改**：
  - `<source repo>\scripts\ext1_*.py`
  - `<source repo>\scratch\ext1_people\**`
  - 最终验收通过后写入的专属报告：`<source repo>\reports\ext1_people_l3_schema.json` 与 `<source repo>\reports\ext1_people_report.md`
- **禁止修改**：
  - 其他 `scripts/w*_*.py`、`scripts/ext2_*.py`、`scripts/fm27_config.py`、`AGENTS.md`
  - 任何外部只读目录（`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...`）
  - 禁止执行 `git commit` 到主仓以外的分支，或不要动其他任务的未提交文件（你只需在 `scratch/ext1_people/out/DONE.md` 标记完成，由主仓库统一验收提交）。

---

## 四、推荐执行路线

1. **阶段 A（IDA 静态测绘）**：复制 `fm27_editor.i64` → `scratch/ext1_people/fm27_editor_work.i64`，扫描 `ACTUAL_PLAYER` / `ACTUAL_NON_PLAYER` / `ACTUAL_PLAYER_AND_NON_PLAYER` / `OFFICIAL` / `RETIRED_PERSON` / `JOURNALIST` / `ACTUAL_PERSON` / `ACTUAL_PERSON_BASE` / `BASIC_PERSON` 的 RTTI + vtable + 人物工厂 + `slot[2]/3/5/19/20/21` + 1-hop/2-hop callees 反编译，保存至 `scratch/ext1_people/ida/`。
2. **阶段 B（`basic_people_db.dat` 先行闭合）**：先拿下相对简单的 `basic_people_db.dat`（701,095 行 `diff == 0` + 全部偏移 L3 语义），立即获得全库 701,095 人的 `uid / ordinal / person_type / CA / PA / DOB` 对照表！
3. **阶段 C（Unicorn Oracle 跑通）**：基于阶段 A 找到的 FM27 `editor.exe` 人物工厂、全局版本变量 (`0x0FA0`)、字符串读取 hook、allocator stub，在 Unicorn 中无报错跑通前 ≥5,000 行 `people_db.dat`（涵盖所有 `person_type`），导出 `scratch/ext1_people/out/people_unicorn_oracle.json`。
4. **阶段 D（纯 Python 全量 701,095 行 `diff == 0` 闭合）**：把阶段 A 的 Hex-Rays C 文法完整转译为纯 Python 流式解码器 `scripts/ext1_people_pure_py.py`。先对标阶段 C 的 5,000 行 Oracle 做到逐行 0 差异，再全量扫 701,095 行；每遇到新的条件分支 `BranchError`，立刻回查 `fm27_editor_work.i64` 补齐真实 C 分支，直到 **701,095 / 701,095 行 + footer 达到 `diff == 0`**！
5. **阶段 E（属性与 4CC 全量 L3 闭合 + 球星/名帅验证）**：从 `slot[2]/slot[3]` 提取全部 `person.xml` + `player.xml` + `non player.xml` + `official.xml` 的 4CC ↔ 内存偏移 ↔ Wire 偏移映射，闭合全部球员属性（含 74 个 FM27 新字段检查）与非球员属性，输出球星/名帅原盘直读验证卡与完整 JSON Schema。

---

## 五、硬验收门槛（完成前必须全过）

1. `py -V:3.12 -B scripts/ext1_basic_people.py --selftest` 退出码 `0`，701,095 行闭合 `diff == 0`。
2. `py -V:3.12 -B scripts/ext1_people_unicorn.py --selftest` 退出码 `0`，覆盖全部观测到的 `person_type`。
3. `py -V:3.12 -B scripts/ext1_people_pure_py.py --selftest` 退出码 `0`：
   - 全部 **701,095 行 + footer 字节精确闭合（`diff == 0`）**；
   - 与 Unicorn Oracle 逐行长度、偏移、ptype 100% 匹配；
   - 零启发式跳过字节，零 Unicorn/IDA 运行期依赖。
4. `py -V:3.12 -B scripts/ext1_people_attributes_l3.py --selftest` 退出码 `0`：
   - 球员全部属性 `GET == SET` L3 闭合，非球员属性 L3 闭合，列出所有 FM27 相对 FM24 的属性/字段变化清单（带精确 VA）。
5. 产出 `scratch/ext1_people/out/DONE.md`、`reports/ext1_people_l3_schema.json`、`reports/ext1_people_report.md`（每条结论标注证据等级 L1/L2/L3 与精确 VA，保留所有负结果，严禁宣称 L4）。

# AGENTS.md — fm27-db

FM27（`2700_fm`，DB 版本 `0x0FA0` = 4000）全库 13 个 `.dat` 档案零误差二进制逆向、L3 语义映射、纯 Python 解析器与双向读写工程。**本文件是仓库唯一导航/主文档**；专题细节以 `reports/` 机读产物和各脚本 `--help` 为准。

## 0. 项目地图

| 路径 | 作用 |
|---|---|
| `AGENTS.md` | 唯一主文档：约定、地图、入口、边界 |
| `scripts/fm27_config.py` | 统一路径/依赖配置；所有脚本必须 `import fm27_config as cfg` |
| `scripts/w2_01_fm27_reader.py` | 79/79 编号表零误差解码（核心只读模块） |
| `scripts/w3_06_fm27_cli.py` | 历史查询/导出 CLI（§3.1） |
| `scripts/w4_15_pipeline.py` | XML → 编辑器验证 → `.fmf` → 回验一条龙（§3.3） |
| `scripts/w3_09_fm27_vs_fm24_atlas.py` | FM27 vs FM24 图谱生成脚本 |
| `scripts/` | 解码、字段映射、规则分析与专项研究脚本 |
| `docs/examples/` | 示例规则 XML / JSON |
| `reports/*.md` | EXT1–EXT3、W6 项目级研究总结 |
| `reports/*.json` | 字段词典、对照图谱、L3 schema 等机读产物（权威数据） |
| `scratch/w{1..10}_*/`、`scratch/ext*/` | 专项任务输出、SDK、回归矩阵；不是稳定 API |
| `scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py` | 统一研究 SDK（位于 scratch，非发布 API） |
| `fm27game_import/` | 早期游戏研究快照，不代表相邻 `fm27game` 的最新状态 |
| `prompts/`、`.pi/`、`explore*.log` | 工作计划与运行期材料，非技术结论的唯一证据 |

## 1. 硬约束（所有 Worker 与外部编辑器 渠道必须遵守）

1. **外部目录严格只读（零写入）**：
   - 游戏库：`<game-root>\Football Manager 27 v27.0.1`；编辑器：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0`
   - FM24 参考库：`<fm24-db>`（及 `<work-root>\fm24`）
   - FM27 前期成果：`<work-root>\fm27\fm27main`、`<work-root>\fm27\fm27game_main`
   - **进程边界**：常规并行 Worker（`w1_*`、`w2_*`、`w3_01` 等）禁止启动 `fm.exe` / `editor.exe`，禁止 attach 进程。**单点动态调试/L4 例外**（用户明确批准）：仅限主调度授权任务（如 `gpt-6.2-sol` 的 W3-02 或外部编辑器 专项）允许单点启动/挂载 `editor.exe`（或 `fm.exe`）执行 Frida Hook、`CreateFileW` 进程内只读重定向与 L4 验证；前提是绝不对 `<game-root>\` 或用户真实文档目录写入任何字节，且必须在 `try...finally` 中清理自身启动的进程。
2. **IDA 数据库隔离**：`<work-root>\fm27\fm27main\ida\fm27_editor.i64`（605 MB，已分析）严格只读；需要 `idalib` 时先复制到自己的 `scratch/<任务>/fm27_editor_work.i64`，禁止多个任务共享同一 `.i64`。
3. **路径与环境**：Python 一律 `py -V:3.12 -B`（预装 `zstandard`、`unicorn`、`capstone`、`pefile`、`sqlite3`、`lxml`、`numpy`）；所有脚本 `import fm27_config as cfg`，禁止硬编码绝对路径；核心脚本必须支持 `--help`、`--selftest`，退出码 `0=成功 / 1=校验失败 / 2=参数或致命错误`。
4. **并行写入隔离**：每个任务只写专属 `scripts/<task_prefix>_*.py` 与 `scratch/<task_dir>/`，不得改其他任务脚本或输出；正式汇总结论由调度侧合入 `reports/`，单任务在 `scratch/<task_dir>/out/` 产出 `*.json` + `REPORT.md` + `DONE.md`。
5. **证据分级与诚实原则**：
   - **L1** 字节级闭合/自检（diff == 0，不靠启发式跳字节）
   - **L2** 独立参照/跨档/FM24 对照
   - **L3** `editor.exe` 或 `game_plugin.dll` 静态反汇编/反编译/Unicorn 仿真（必须写明二进制名与精确 VA）
   - **L4** 官方程序真实加载/行为验证（当前记录 L4=0）
   - 遇到未覆盖分支或未知字段必须诚实报错/标 `unknown`/`held`，严禁猜测或跳过字节。

## 2. 已确证基线（2026-11-28 实测）

- **13 个 `.dat` 档案**（Game 与 Editor 目录字节一致）：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- **容器壳差异（相对 FM24）**：
  - `tad.` 头由 8 B 变为 **12 B**：`03 01 74 61 64 2e a0 0f a9 0e 09 00`（`ver=0x0FA0=4000` + 额外 4 B）；offset 12 起为 `FMF_MAGIC` (`0201666d662e080000`) 或 `ZSTD_MAGIC` (`28b52ffd`)。
  - `pl_hist_id.dat` / `non_pl_hist_id.dat`：FM24 未压缩 `tad.` → FM27 `tadc` + Seekable Zstd（8 B 头 `03 01 tadc 01 00`）。
  - `pl_hist_dt.dat` / `non_pl_hist_dt.dat`：仍为 `tadc` + Seekable Zstd（8 B 头 `03 01 tadc 03 00`），stride 44 B / 24 B。
  - `lang_db.dat` + `lang_db_general.dat`：各 **400 成员 = 25 语种 × 16 表类型**（共 800，FM24 为 22 语种）。
  - `server_db.dat`（77 成员 = 59 编号表 + 3 姓名表 + 15 特殊成员）/ `client_db.dat`（31 成员 = 20 编号表 + 3 姓名表 + 8 特殊成员），编号表 ID 集合与 FM24 完全一致（79 张）。
  - `people_db.dat`（76.5 MB）/ `basic_people_db.dat`（12.5 MB）：**701,095 行**（FM24 658,011，因新增女足等）。
  - `summary.dat`（5.7 MB）：`03 01 tad. 03 00 06 00 00 00 ff ff ff ff ...`。
- **二进制与 Schema 资源**：
  - `editor.exe`（52,636,672 B，ImageBase `0x140000000`）含 **266 个完整 `.?AV...@db@@` MSVC RTTI 类**。
  - IDA 9.4 数据库：`<work-root>\fm27\fm27main\ida\fm27_editor.i64`（只读源）。
  - 全量 Schema 与 FM24 Diff：`<work-root>\fm27\fm27main\reports\fm27_schema_index.json`（106 XML）、`data\fm27_vs_fm24_fields.json`（3,307 distinct codes：2,951 同码同型、2 异型、354 新增、56 删除）、`data\fm27_enum_diff.json`。
  - FM24 全套参考实现：`<fm24-db>\scripts\`（`t14`、`t95`、`t96c`、`t106`、`t108`、`t112`、`t119`、`t120`、`t126`、`t127`、`t128`、`t133`、`t137`、`t138`、`t140`、`t143`、`t151`、`t155`、`t157`、`t160`）。

## 3. 常用入口与命令

在仓库根目录运行。数据路径、依赖与覆盖方式见 `scripts/fm27_config.py`；运行前确认只读输入与专属输出目录。

### 3.1 查询与导出 CLI（`scripts/w3_06_fm27_cli.py`）

```powershell
py -V:3.12 -B scripts/w3_06_fm27_cli.py --help
py -V:3.12 -B scripts/w3_06_fm27_cli.py status
py -V:3.12 -B scripts/w3_06_fm27_cli.py club 680              # 按 UID；也支持英文名/中文名子串
py -V:3.12 -B scripts/w3_06_fm27_cli.py nation 765            # 国家 + 男女足 NTC 容器
py -V:3.12 -B scripts/w3_06_fm27_cli.py comp 11               # 赛事
py -V:3.12 -B scripts/w3_06_fm27_cli.py person 12345          # 人物基础卡 + 履历（用 UID）
py -V:3.12 -B scripts/w3_06_fm27_cli.py top-players --limit 20
py -V:3.12 -B scripts/w3_06_fm27_cli.py summary
py -V:3.12 -B scripts/w3_06_fm27_cli.py export-csv clubs --out scratch/w3_06_cli/out/clubs.csv --limit 5
py -V:3.12 -B scripts/w3_06_fm27_cli.py --selftest
```

`export-csv` 的 `<kind>`：`clubs`、`nations`、`comps`、`stadiums`、`top_players`；输出 UTF-8-SIG，Excel 友好。该 CLI 的 held 边界见 §7。

### 3.2 统一研究 SDK（scratch 内，非稳定 API）

```powershell
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py --help
```

### 3.3 FMF / 联赛规则一条龙（`scripts/w4_15_pipeline.py`）

```powershell
py -V:3.12 -B scripts/w4_01_fmf_codec.py --build-catalog      # 首次使用先生成静态目录
py -V:3.12 -B scripts/w4_15_pipeline.py check "世界v1.2(原版).xml"                          # 纯离线体检
py -V:3.12 -B scripts/w4_15_pipeline.py build "世界v1.2(原版).xml" --out-dir scratch/w4_15_pipeline/out/v12
py -V:3.12 -B scripts/w4_15_pipeline.py verify out/v12/世界v1.2(原版).fmf --source "世界v1.2(原版).xml"
py -V:3.12 -B scripts/w4_15_pipeline.py install out/v12/世界v1.2(原版).fmf --dest "…\editor data" --yes
py -V:3.12 -B scripts/w4_15_pipeline.py report
```

四段流程：离线体检（删除记录、重复标量、悬空 UID、大洲不一致、`crgt` 名单长度）→ 隔离沙箱启动 `editor.exe` 执行 Import XML / Prepare Rules / Test Rules（模拟 3 赛季）→ 编辑器写出 `.fmf` 与带 `verf` 绿勾的 `.xml` → 回验。`build` 参数：`--out-dir`、`--nation`（默认 110）、`--level`（默认 2）、`--timeout`（默认 240s）、`--convert-only`、`--no-reverify`；`install` 需 `--yes` 才真写。**回验目前仍失败（2026-12-07 记录）；`.resource.fmf` 是资源容器预览，不是已证实可载入的编辑器补丁。**

基础 FMF 工具：`scripts/w4_01_fmf_codec.py` 的 `--inspect` / `--unpack` / `--pack`（`comps.dbc` 有 1,340 成员 = 1,272 规则流 + 68 赛程块 / 16,724 条记录）。`manifest.json` 按索引对应成员，`archive.bin` 必须保留以恢复物理帧顺序；`wire.xml` / `wire.json` 是 `cbd.` v4 诊断表示，`<si-cbd-v4>` 不是官方编辑器导入 XML；`held.bin` / `held-inner.bin` 不得改写。

## 4. 字段词典速查

机读权威：`reports/fm27_field_dictionary.json`（9.4 MB）、`reports/ext2_master_l3_schema.json`、`reports/ext1_people_l3_schema.json`。证据 L1+L2+L3，**L4=0**；中文名按 FM 通用译名，XML 无定义的纯内部偏移标 `internal_no_xml_name`，不臆造业务含义。

| 指标 | 值 |
|---|---:|
| XML 实体文件 / 字段码 / 枚举表 | 106 / 2,229（2,085 有英文名）/ 179 |
| wire 字段总数 | 12,930 |
| 已挂官方英文名 | 10,708（82.82%） |
| 不同具名 4CC / wire 侧 4CC | 388 / 426（388 具名 + 38 无名） |
| XML 有定义但 wire 未读 | 1,697 |
| 球员属性 / 位置 / 非球员内部属性 / 教练公开属性 | 54 / 15 / 38 / 34 |
| 新增 schema `player_74` / `person_22` / `nonplayer_18` | 74 / 22 / 18 |
| 硬枚举 / 内部持久化偏移 | 15 / 36 |

- 名称状态：`xml_named`（官方 XML 名）、`xml_named_no_wire`、`xml_code_no_name`、`no_xml_definition`、`ext1_named`（L3 schema 名）、`internal_no_xml_name`。
- 统计口径：以每条 wire field 的 primary `fourcc` 为唯一主键；`fourcc_all` 中的候选码仅作证据展示，不参与主统计（早期 482/431 口径偏大，已弃用）。
- 重点实体速查：`3 CLUB`（100,432 行 / 84 wire 字段 / 具名 4CC `play`、`Cprs`）、`10 NATION`、`9 NATIONAL_TEAM_CONTAINER`、`25 COMP`、`24 TEAM`、`21 STADIUM`、`2 CITY`；逐字段偏移、C 类型、反编译 VA 见机读 JSON。
- 球员属性块：wire 偏移 29，69 B = 前 15 B 位置熟练度（`posm` 枚举：门将…前锋）+ 54 项属性（wire 44–97，如 `PDcr` Crossing 传中）。
- 教练公开属性 34 项（`Ncha` 进攻训练、`Nchd` 防守训练、`Ncte` 技术训练、`Ncta` 战术训练等，`NDxx` 为内部孪生）；**`Nrot`/`NDsr` = Squad Rotation 阵容轮换（1–20）、`Nint`/`NDin` = Interference / Use of Subs 使用替补（1–20）、`NT79` = Will use subs 特质、`NT16` = Select a substitute Goalkeeper**，在 `reports/ext1_people_l3_schema.json` 已验证到编辑器二进制级——这是每个 AI 主帅各自的换人倾向字段，不是全联盟统一行为。
- `TCrp` 专题：XML 无官方名，勿把它当成具名业务字段；FM24 交叉证据冲突保留未解决。

## 5. FM27 vs FM24 对照要点

机读：`reports/fm27_vs_fm24_atlas.json`；生成脚本 `scripts/w3_09_fm27_vs_fm24_atlas.py`。证据 L1+L2+L3，L4=0；样本版本 2026-11-28，后续 W7–W9/A4 增量未写回该快照。

- 13 档总体积：FM27 389,257,858 B vs FM24 328,388,522 B（+18.53%）。
- 79 张编号表：59 server + 20 client；65 张有变化、63 张行数变化、4 张定长 stride 变化（client 19 REGION 45→77、server 6 INJURY 40→48、server 19 REGION 46→79、server 29 STARTING_LOAN 51→79）；FM27 编号表总行数 3,301,147。
- `table_9` 拆分为 `nation.xml`（63）与 `national team container.xml`（377）。
- 语言库 22→25 语种：FM27 800 成员、6,411,068 行 / 12,577,229 字符串，800/800 `diff=0`；简体中文 827,414 行、繁体 260,758 行；新增/拆分 ID 58/78/1000002/1000003/1000004。
- 历史库 9,245,944 行（FM24 7,728,246），六个历史档 block-lossless + file-exact。
- 人物库 658,011 → 701,095 行（+6.55%）；`summary.dat` 5,717,172 B，FM27 已字段级解析 `diff=0`，FM24 为 0.00%。
- 4CC：354 新增 + 2 类型变更 + 56 移除 = 412 项；Wire Join 12,930/12,930（100% 全账本 resolved，字面 4CC 匹配 96.66%）。
- `editor.exe` 架构：表工厂 `0x1406fcab0`（FM24 `0x140F49530`）、跳转表 `0x141cf1f30`，74 case / 61 dedicated 类；RTTI 266 类，归档读取主槽 **17**（调用点 `0x1406e5374`），相对 FM24 的 slot[19] 偏移 −2；`slot[2]` 合并 get+set 属性处理器。与 `game_plugin.dll` 的 `DATABASE_TABLE` RTTI **61/61 完全一致**（精确 slot17 等价仍 held）。EXT-2 静态：422 个 `.?AV…@db@@` 类、1,308 反编译函数、2,074 distinct 4CC / 2,895 resolved 映射。

## 6. 报告入口与证据等级

| 入口 | 范围与状态 |
|---|---|
| `reports/ext1_people_report.md` | 人物基础数据与 L3 schema 摘要 |
| `reports/ext2_l3_report.md` | 编号表字段、schema/wire 关联和覆盖边界 |
| `reports/ext3_deep_closure_report.md` | EXT2 后字段与 extra 表闭合；保留 unknown/held |
| `reports/w6_master_summary.md` | 2026-11-30：CLUB/STADIUM、COMP/TEAM、NTC/NATION 与联赛规则/AOM 深度 L3 闭合 |
| `scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/MASTER_MORNING_REPORT.md` | 2026-12-03：W7–W9 与统一 SDK 总览；同目录 `verification_matrix.json` 记 20/20、`master_inventory.json` 为文件清单（本次未重跑） |
| `scratch/w7_datalayer_full/w{1..6}_*/out/REPORT.md` | W1–W6 数据层；另有历史 `scratch/w{1..6}_*` |
| `scratch/w8_deep_overnight/o{1..9}_*/out/REPORT.md` | W7 深层闭合 |
| `scratch/w9_marathon/m{1..8}_*/out/REPORT.md` | W8 Marathon，部分带 ROUND 报告 |

`DONE.md` 只表示工作记录落盘，不代表子问题 PASS 或被独立复核；查结论要读对应 `REPORT.md`、`verify_result.json` / 回归矩阵及其样本与哈希边界。

## 7. 边界与诚实声明

- **字段词典是 EXT1–EXT3 快照**；W6 后续对 CLUB/STADIUM/NTC/NATION/TEAM/COMP 和规则码的新增 L3 映射在单独报告中，尚未合并进词典及 JSON，勿把两份覆盖率直接相加。
- **查询 CLI 的 held**：人物姓名映射未建立（`name_table_extra_0/1/2` 与 UID），`top-players` / `person` 姓名列显示 `—`，`person <姓名>` 只返回名汽匹配；建议用 `person <UID>`。部分俱乐部 0/17 球场角色未命名、少数 CLUB_FINANCE held 分支；大洲序号未映射为名称。
- **FM24→FM27 迁移方向已于 2026-12-08 废弃**：`scripts/w4_01_fm24_migrator.py`、`scripts/w4_04_fm24_to_fm27_migrator.py`、`scratch/port_fm24/` 仅作历史记录，不再维护。
- `scratch/` 不是稳定 API；统一 SDK 和集成报告也在该目录，文档整理时不得清理、移动或覆盖其他任务文件。
- 最近整合报告记录 2026-12-03 的 20/20 检查通过；本次文档整理没有重跑测试或访问游戏/编辑器。
- 诊断 XML、`.resource.fmf`、联赛构建候选不是标准用户补丁；导入与编辑器验证边界见 §3.3。静态分析、字节往返或模型代理不等于已恢复全部游戏公式，也不等于官方补丁验证。
- 游戏逻辑（AI 排阵/换人）研究在相邻目录 `<fm27game>`，本仓库的 `fm27game_import/` 只是早期快照，不能据此判断其最新状态。

# W3-03 任务（gpt-6.2-sol）：攻破 FM27 `summary.dat` 真实 C 文法全字段 L3 解码 + 79/79 编号表全量具名语义绑定导出引擎

请先阅读 `AGENTS.md`、`scripts/fm27_config.py` 和 `scratch/w2_05_summary_equiv/out/REPORT.md`。所有路径必须从 `fm27_config` 派生，严禁修改任何外部只读目录及其他并行任务文件（本任务纯静态分析 + 纯 Python 离线解码，不启动任何外部游戏/编辑器进程）。

## 任务目标（双项超越 FM24 的重磅突破）

### 目标 A：攻破 `summary.dat`（5,717,172 B）真实 `editor.exe` C 文法逐字段 L3 解码（FM24 从未攻破的 0% 空白！）
- `W2-05` 已在 `editor.exe` 定位到关键线索：
  - 字符串 `"fm_db_summary"` 交叉引用点 `0x140c8fc2e`；
  - `DATABASE_SUMMARY` 单例 RTTI（同时存在于 `editor.exe` 和 `game_plugin.dll`）；
  - `summary.dat` 位于 `cfg.dat_path("summary.dat")`（5,717,172 B，SHA-256 `b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841`）。
- 请将只读源 `cfg.SRC_EDITOR_I64` 复制到本任务专属 `scratch/w3_03_summary_named/fm27_editor_work.i64`（严禁直接打开源文件），用 IDA 9.4 `idalib` 反编译 `0x140c8fc2e` 附近函数及 `DATABASE_SUMMARY` 的全部读/写函数（`slot[17]` / `load` / `save` / 子结构序列化器）。
- 编写 `scripts/w3_03_summary_l3.py`：
  - 严格按照真实 `editor.exe` C 文法（零启发式分隔符猜测、零 opaque 敷衍！），逐字段解码 `summary.dat` 全部 **5,717,172 字节**；
  - 实现 `decode_summary()` 与 `encode_summary()`，验证 **字段级重编码后整文件 SHA-256 与原盘 `summary.dat` 逐字节完全一致（`diff == 0`）**；
  - 输出每个区段、每个结构字段的精确 C 语义与统计摘要（例如各联赛/国家/人口统计、UID 索引、日期/浮点指标等）。

### 目标 B：79/79 编号表全量 L3 具名语义绑定与人类可读导出引擎（`scripts/w3_03_named_export.py`）
- 融合现成三大基建（全部只读输入）：
  1. `scripts/w2_01_fm27_reader.py`（79/79 编号表纯 Python 7.47s 零误差解码器）；
  2. `reports/ext2_master_l3_schema.json`（17.7 MB，全 79 表 `4CC <-> mem_off <-> wire_off` L3 映射总账）；
  3. `scripts/w3_01_fk_graph.py`（`scratch/w3_01_roundtrip/out/fk_graph_79tables.json`，44 条外键边）与 `scripts/w1_02_special_members.py`（姓名池）。
- 实现统一的 **79/79 编号表具名列绑定表** `scratch/w3_03_summary_named/out/fm27_named_columns_79of79.json`：
  - 将每张表的每个 wire 列（`row0_off` / 文法路径）自动绑定到已核验的 `4CC`、XML 英文名、数据类型、枚举/外键目标；
  - 统计每张表的**具名列覆盖率**（特别汇报大三主表 `server/3` CLUB、`server/10` NATION、`server/9` NTC、`server/25` COMP、`server/24` TEAM、`server/21` STADIUM、`server/2` CITY、`server/0` AWARD），若发现某些高频列在 `ext2_master_l3_schema.json` 仍漏绑但从 C 反编译或外键图谱能 L3 实锤补齐，一并补齐并标注来源 VA！
  - 用具名导出器直读并输出真实人类可读 JSON 样本卡（至少包含 5 家知名男足/女足俱乐部、5 个国家及其双性别 NTC 容器、5 个顶级联赛、5 座知名球场），交叉核验关键业务字段（如俱乐部名、所属国家/城市、主场、成立年、联赛名等）100% 语义自洽！

## 交付与验收

- 产出脚本：`scripts/w3_03_summary_l3.py`、`scripts/w3_03_named_export.py`（支持 `--help`、`--build`、`--selftest`，退出码 0/1/2）。
- 产出目录：`scratch/w3_03_summary_named/out/`，含 `summary_l3_full.json`、`fm27_named_columns_79of79.json`、`showcase_entities.json`、`REPORT.md`、`DONE.md`。
- 硬验收：两个脚本的 `--build` 与 `--selftest` 退出码均为 `0`；`summary.dat` 按真实 C 文法逐字段重编码 SHA-256 `diff == 0`。
- 只写 `scripts/w3_03_*.py` 和 `scratch/w3_03_summary_named/`。

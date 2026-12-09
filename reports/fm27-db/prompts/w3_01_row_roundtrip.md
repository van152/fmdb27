# W3-01 任务（gpt-6.2-sol）：FM27 79/79 编号表行级位精确回写编码器 + `editor.exe` 机器码实改回读验收 + 79 表跨表外键图谱

请先阅读 `AGENTS.md`、`scripts/fm27_config.py` 和 `scratch/w2_01_reader/out/REPORT.md`。所有路径必须从 `fm27_config` 派生，严禁修改任何外部只读目录及其他并行任务文件。

## 任务目标（打造真双向读写闭环 + 跨表引用图谱）

你刚刚在 `W2-01` 完成了 **79/79 编号表（3,301,147 行）纯 Python 7.47 秒零误差只读解码**。现在把 `server_db.dat` + `client_db.dat` 升级为**完整行级双向读写引擎**并完成 `editor.exe` 真实机器码回读证明（参照 FM24 只读蓝本 `<fm24-db>\scripts\t140_fm24_roundtrip.py`、`t142_fk_graph_audit.py`）：

1. **79/79 编号表行级编码器 + 位级 SHA-256 回环（`scripts/w3_01_table_roundtrip.py`）**
   - 基于 `w2_01_fm27_reader.py` / `w2_01_grammar.py` / `w2_01_layouts.py` 解码出来的结构化行数据，实现全部 **79/79 张编号表的纯 Python 重新序列化编码器**（`encode_table(arch, tid, header, rows, footer)`）。
   - **Stage 1（无损位级回环）**：对全部 79 张编号表执行 `decode -> encode`，证明 **79/79 张表重编码后的 payload 与原始解压 payload 逐字节 `SHA-256` 完全一致（`diff == 0`）**！
   - **Stage 2（真实字段修改 + `editor.exe` Unicorn 机器码回读 L3 验证）**：
     - 选取 ≥8 张代表性核心表（必须包含变长大表：`server/3` CLUB、`server/9` NTC、`server/10` NATION、`server/24` TEAM、`server/25` COMP、`server/71` PAST，以及定长表 `server/2` CITY、`server/21` STADIUM、`client/3` CLUB），对真实字符串字段（包括**变长字符串改短/改长**！）与整数字段执行实改 → 用 `encode_table` 重新序列化 → 喂入 `w1_01_unicorn_master` 的真实 FM27 `editor.exe` `slot[17]` 机器码回读！
     - 证明修改后的行依然被真实 `editor.exe` 机器码无错消费至精确行尾，且读出的字符串/整数值与修改值 100% 吻合！
2. **FM27 79 表全量外键与 UID 空间图谱审计（`scripts/w3_01_fk_graph.py`）**
   - 扫描全部 79 张表的 `uid`/`dbid` 集合与全量 `u32` 列值，自动建立 FM27 **跨表外键引用图谱**（识别 `club -> city/nation/stadium`、`comp -> nation/continent`、`team -> club/nation`、`ntc -> nation`、`stadium -> city`、`past_transfer -> club/person` 等全部高置信外键边），并检出 FM27 官方原盘自带的悬空引用（dangling refs）！
   - 核对 `server` 与 `client` 同 ID 表（20 对）的 `uid` 集合一致性与差异。

## 交付与验收

- 产出脚本：`scripts/w3_01_table_roundtrip.py`、`scripts/w3_01_fk_graph.py`（均支持 `--help`、`--build`、`--selftest`，退出码 0/1/2）。
- 产出目录：`scratch/w3_01_roundtrip/out/`，含 `table_roundtrip_79of79.json`、`fk_graph_79tables.json`、`REPORT.md`、`DONE.md`。
- 硬验收：两个脚本的 `--build` 与 `--selftest` 退出码均为 `0`；**79/79 表行级重编码 SHA-256 `diff == 0`**；全部 Stage 2 实改（含变长字符串改长/改短）通过真实 `editor.exe` Unicorn 机器码回读验证。
- 只写 `scripts/w3_01_*.py` 和 `scratch/w3_01_roundtrip/`。

# W2-05 任务（ #2）：FM27 `summary.dat` 深度字段级 L3 解码 + `game_plugin.dll` ≡ `editor.exe` 数据库层同源证明

请先阅读 `AGENTS.md`、`scripts/fm27_config.py` 和 `scratch/w1_06_census/out/REPORT.md`。所有路径必须从 `fm27_config` 派生，严禁修改其他并行任务文件。

## 任务目标（双线并行收口，零文件冲突）

### 部分 A：`summary.dat`（5,717,172 B）深度逐记录字段级 L3 闭合
- `W1-02` 仅做了容器级分隔符切分（32 个 body + 32,765 B 尾块），尚未真正解析每个块内部结构（FM24 的 `summary.dat` 实为 54,087 条按 `0xffffffff 0x03` 等分隔的摘要记录，参见只读参考 `<fm24 worktree>\scripts\t106_special_members.py` 与 `t153_special_members_catalog.py`）。
- 在 FM27 `editor.exe` 中定位 `summary.dat` 的真实读写函数（通过搜索 `"summary.dat"` 字符串 xref，可用 `pefile`+`capstone` 或把 `cfg.SRC_EDITOR_I64` 复制到 `scratch/w2_05_summary_equiv/fm27_editor_work.i64` 用 `idalib` 反编译——绝不直接打开只读源 `.i64`！）。
- 基于真实 C 文法，逐字段解码 `summary.dat` 全部 5,717,172 B（header、每类实体摘要区段、记录字段语义、尾部区块），达成 **字段级重建 `diff == 0`（SHA-256 100% 恒等）**！

### 部分 B：`game_plugin.dll`（398 MB）≡ `editor.exe`（52.6 MB）数据库层同源证明
- 参照 FM24 蓝本（只读参考：`<fm24 worktree>\scripts\t141_fm_vs_editor_diff.py`），对比 FM27 游戏引擎 `cfg.GAME_PLUGIN_DLL` 与编辑器 `cfg.EDITOR_EXE`（流式分块扫描，勿一次性浪费内存）：
  1. 对比全部 `.?AV...@db@@` RTTI 类集合（`editor.exe` 266 类 vs `game_plugin.dll` 对应集合的交集与差异）；
  2. 对比 `server_db.dat` / `client_db.dat` / `people_db.dat` / `summary.dat` / `table_%d.dat` 等数据库文件名字符串与版本门控 `0x0FA0` (4000) / `0x0EA9` (3753)；
  3. 验证 `game_plugin.dll` 中是否存在对应的数据库表工厂与 `slot[17]` 读取路径，给出 L3 级同源证明（明确哪些完全同源、哪些为 game-only / editor-only）。

## 交付与验收

- 产出脚本：`scripts/w2_05_summary_and_equiv.py`（支持 `--help`、`--build`、`--selftest`，退出码 0/1/2）。
- 产出目录：`scratch/w2_05_summary_equiv/out/`，含 `summary_l3_schema.json`、`game_vs_editor_equiv.json`、`REPORT.md`、`DONE.md`。
- 硬验收：`py -V:3.12 -B scripts/w2_05_summary_and_equiv.py --build` 和 `--selftest` 退出码均为 `0`；`summary.dat` 字段级重建 SHA-256 `diff == 0`。
- 只写 `scripts/w2_05_*.py` 和 `scratch/w2_05_summary_equiv/`。

# Track T12: FM23–FM27 八代数据库（`2300`→`2700`）`.dat` 二进制演化谱系全量差分

## 严格环境与离线规则
- **STRICT RULE: Pure offline local Python (`py -V:3.12 -B`) ONLY. NEVER run curl, wget, pip install, web search, or ANY network request.**
- 只读：`<steam-lib>\steamapps\common\Football Manager 27\shared\data\database\db\`（绝不写入）。
- 所有输出写入 `<fm27game>\tracks\t12_db_evolution\out\`，可复用库写入 `<fm27game>\lib\db_evolution.py`，自检脚本写入 `<fm27game>\scripts\t12_verify.py`。
- 严禁编造任何字段或版本号；全部基于真实二进制头部、区块表、记录数与跨版本差分证据。

## 分析目标
`<steam-lib>\steamapps\common\Football Manager 27\shared\data\database\db\` 下完整保留的 **8 个历史数据库版本目录**（`2300`, `2330`, `2340`, `2400`, `2430`, `2600`, `2620`, `2700`），涵盖核心二进制库文件：
- `server_db.dat`, `client_db.dat`, `people_db.dat`, `basic_people_db.dat`, `lang_db.dat`, `lang_update_db.dat`, `pl_hist_dt.dat`, `non_pl_hist_dt.dat` 等全部 `.dat` 文件。

## 具体任务
1. **八代数据库全量资产普查与头部结构破译**：
   - 扫描全部 8 个版本目录中的所有 `.dat` 文件（大小、魔数、头部前 128 字节、格式版本号、节/表目录偏移与计数）。
   - 解析 `server_db.dat` / `client_db.dat` / `people_db.dat` / `basic_people_db.dat` / `pl_hist_dt.dat` / `non_pl_hist_dt.dat` / `lang_db.dat` 的顶级容器头与内部子表边界（可参考二进制中相邻表的计数/签名规律，逐代对比 `2300` → `2400` → `2600` → `2700`）。
2. **关键跨代结构跃迁差分（尤其是 FM24 `2430` → FM26 `2600`/`2620` → FM27 `2700`）**：
   - 精确量化每个版本间：文件列表增减、头部版本号变化、核心表记录数增长（特别是男足+女足合库后的 `people_db.dat`、`pl_hist_dt.dat`、`server_db.dat` 规模跃迁）、单条记录字节宽度变化（揭示 FM26/FM27 新增的底层字段字节数）。
   - 重点识别 `2700_fm` 相比 `2620_fm` 与 `2430_fm` 新增/改动的二进制节区与表头特征。
3. **产物与自检**：
   - `<fm27game>\lib\db_evolution.py`（跨版本 `.dat` 头部与子表扫描器）
   - `<fm27game>\tracks\t12_db_evolution\out\db_versions_matrix.json`
   - `<fm27game>\tracks\t12_db_evolution\out\schema_transitions.json`
   - `<fm27game>\tracks\t12_db_evolution\out\REPORT.md` & `DONE.md`
   - `<fm27game>\scripts\t12_verify.py`（支持 `--selftest`，独立验证全部 8 个版本目录、所有 `.dat` 头部解析与跨代矩阵一致性，退出码 `0`）。完成后自行运行确认 `RC=0`。

# W6-03 — NTC (9) 与 NATION (10) 剩余 held 字段 L3 深度解析

## 1. 任务目标与背景
在 `<source repo>` 工作区中，承接 W5-01B（`scratch/w5_01_league6_wire/out/league6_wire_schema.json`）的成果，对 **NATIONAL_TEAM_CONTAINER (table 9)** 与 **NATION (table 10)** 的剩余 `held` 字段进行 L3 静态反编译深度闭合：
- `server/9` (NTC)：当前 44/281 具名（21 已证内部），**216 个 held**（含 `FUTURE_REGEN` 两个向量：构造器 `0x140f30640` / reader `0x140f31610`、国家青训、转会偏好、协议、国家联赛/奖杯/财政系数等）；
- `client/9` (NTC client)：当前 11/39 具名（5 已证内部），**23 个 held**；
- `server/10` (NATION)：当前 15/108 具名，**93 个 held**；
- `client/10` (NATION client)：当前 7/43 具名，**36 个 held**。

## 2. 硬约束（必须严格遵守 `AGENTS.md`）
1. **外部目录严格只读**：`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...` 禁止任何写入；禁止启动 `fm.exe` 或 `editor.exe`。
2. **并行写入隔离**：只写 `scripts/w6_03_*.py` 和 `scratch/w6_03_ntc_nation/`；严禁修改 `scratch/w5_01_league6_wire/` 或其他 `w6_01/02/04` 文件（可只读参考 `scratch/w5_01_league6_wire/out/league6_wire_schema.json`、`held-9.txt`、`held-10.txt`、`ida/funcs/*.c`）。
3. **IDA 数据库隔离**：如需调用 `idapro`（`sys.path.insert(0, str(cfg.IDA_LIB_DIR)); import idapro`），必须先将只读源 `cfg.SRC_EDITOR_I64` 复制到 `scratch/w6_03_ntc_nation/fm27_editor_work.i64` 后再打开，结束后 `idapro.close_database(False)`。
4. **证据诚实原则**：
   - 每个新具名字段必须给出精确的 `editor.exe` VA（读取点 + 属性 handler / 4CC 绑定点）、结构体/内存偏移或子对象路径、数据类型、4CC、英文名与人工中译；
   - 不使用全局偏移兜底或区间猜码；
   - 若经静态全量 handler 排查确证无 4CC，给出负证据并标 `internal_persisted_field`；仍无法确证的诚实保留 `held` 并写明阻塞 VA；
   - 保持 `L4 = 0`，严禁伪称真机验证。
5. **Python 规范**：使用 `py -V:3.12 -B`，脚本 `import fm27_config as cfg`，主脚本 `scripts/w6_03_ntc_nation_closure.py` 支持 `--help`、`--build`、`--selftest`（退出码 `0/1/2`）。

## 3. 推荐方法
1. 读取 `scratch/w5_01_league6_wire/out/league6_wire_schema.json` 中 `server/9`, `client/9`, `server/10`, `client/10` 的全部 `held` 列表，以及 `held-9.txt`、`held-10.txt` 和已导出的 `ida/funcs/*.c`。
2. 优先攻克高价值块：
   - `NTC (9)`：
     - `FUTURE_REGEN`（`0x140f30640` / `0x140f31610`）：追踪其元素布局及对应的属性 handler（或确证是否为仅引擎内部字段）；
     - 国家经济/税率/工资标准/青训/重要程度/转会值/入籍规则/欧盟与工作证等从 FM24 `nation` 搬迁到 FM27 `NTC` 的 367 条字段（可只读对照 `<fm27 worktree>/fm27main\data\fm27_vs_fm24_fields.json` 与 `0x140ad46f0` ↔ `0x140adcea0`）；
   - `NATION (10)`：`0x140abd160` ↔ `0x140ac2960` 剩余地理/语言/人口/名字分布/大洲/地区等字段。
3. 使用真实底库样本（China PR UID 110 / 女足 2000169488、England UID 765 / 女足 2000169621）做 L2 数值交叉核验。

## 4. 验收产物（全部写入 `scratch/w6_03_ntc_nation/out/`）
- `ntc_nation_l3_delta.json`：结构化增量 schema（逐列包含 `table`, `path`, `status`, `fourcc`, `english_name`, `chinese_name`, `value_type`, `reader_va`, `handler_va`, `evidence`, `sample_values`）
- `REPORT.md`：覆盖率前后对比表（`server/9`, `client/9`, `server/10`, `client/10`）、关键 L3 证据链、真实国家 L2 样本核验、剩余 held 与阻塞 VA
- `DONE.md`：自检命令结果与退出码确认

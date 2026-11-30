# W6-02 — COMP (25) 与 TEAM (24) 剩余 held 字段 L3 深度解析

## 1. 任务目标与背景
在 `<source repo>` 工作区中，承接 W5-01B（`scratch/w5_01_league6_wire/out/league6_wire_schema.json`）的成果，对 **COMP (table 25)** 与 **TEAM (table 24)** 的剩余 `held` 字段进行 L3 静态反编译深度闭合：
- `server/25` (COMP)：当前 69/188 具名，**119 个 held**（赛制子结构、历史冠军/纪录、奖金/奖项、纪律/注册/转播等列表）；
- `client/25` (COMP client)：当前 29/63 具名，**34 个 held**；
- `server/24` (TEAM)：当前 26/91 具名（9 已证内部），**56 个 held**（战术/阵型、+47/+48 指针路由与可写 4CC、球队归属与声望/球衣等）。

## 2. 硬约束（必须严格遵守 `AGENTS.md`）
1. **外部目录严格只读**：`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...` 禁止任何写入；禁止启动 `fm.exe` 或 `editor.exe`。
2. **并行写入隔离**：只写 `scripts/w6_02_*.py` 和 `scratch/w6_02_comp_team/`；严禁修改 `scratch/w5_01_league6_wire/` 或其他 `w6_01/03/04` 文件（可只读参考 `scratch/w5_01_league6_wire/out/league6_wire_schema.json`、`held-25.txt`、`held-24.txt`、`ida/funcs/*.c`）。
3. **IDA 数据库隔离**：如需调用 `idapro`（`sys.path.insert(0, str(cfg.IDA_LIB_DIR)); import idapro`），必须先将只读源 `cfg.SRC_EDITOR_I64` 复制到 `scratch/w6_02_comp_team/fm27_editor_work.i64` 后再打开，结束后 `idapro.close_database(False)`。
4. **证据诚实原则**：
   - 每个新具名字段必须给出精确的 `editor.exe` VA（读取点 + 属性 handler / 4CC 绑定点）、结构体/内存偏移或子对象路径、数据类型、4CC、英文名与人工中译；
   - 不使用全局偏移兜底或区间猜码；
   - 若经静态全量 handler 排查确证无 4CC，给出负证据并标 `internal_persisted_field`；仍无法确证的诚实保留 `held` 并写明阻塞 VA；
   - 保持 `L4 = 0`，严禁伪称真机验证。
5. **Python 规范**：使用 `py -V:3.12 -B`，脚本 `import fm27_config as cfg`，主脚本 `scripts/w6_02_comp_team_closure.py` 支持 `--help`、`--build`、`--selftest`（退出码 `0/1/2`）。

## 3. 推荐方法
1. 读取 `scratch/w5_01_league6_wire/out/league6_wire_schema.json` 中 `server/25`, `client/25`, `server/24` 的全部 `held` 列表，以及 `held-25.txt`、`held-24.txt` 和已导出的 `ida/funcs/*.c`。
2. 优先攻克高价值块：
   - `COMP (25)`：`0x1407ee200` → `0x14080b800` 及子函数（`0x1410d6203`, `0x1410d36b3`, `0x1410ae233` 等），闭合赛事级别、赛制/排名规则、历史冠军/纪录、奖金、媒体/版权、注册窗口等叶子字段；
   - `TEAM (24)`：追踪 `TEAM` / `TEAM_BASE` 属性 handler，厘清 +47/+48 指针路由、战术/阵型字段、球队类型/预备队/女足关联字段。
3. 使用真实底库样本（Premier League UID 11、La Liga UID 67、CSL UID 130931、Arsenal/Man Utd/China PR 球队行）做 L2 数值交叉核验。

## 4. 验收产物（全部写入 `scratch/w6_02_comp_team/out/`）
- `comp_team_l3_delta.json`：结构化增量 schema（逐列包含 `table`, `path`, `status`, `fourcc`, `english_name`, `chinese_name`, `value_type`, `reader_va`, `handler_va`, `evidence`, `sample_values`）
- `REPORT.md`：覆盖率前后对比表（`server/25`, `client/25`, `server/24`）、关键 L3 证据链、真实赛事/球队 L2 样本核验、剩余 held 与阻塞 VA
- `DONE.md`：自检命令结果与退出码确认

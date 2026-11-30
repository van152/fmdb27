# W6-01 — CLUB (3) 与 STADIUM (21) 剩余 held 字段 L3 深度解析

## 1. 任务目标与背景
在 `<source repo>` 工作区中，承接 W5-01B（`scratch/w5_01_league6_wire/out/league6_wire_schema.json`）的成果，对 **CLUB (table 3)** 与 **STADIUM (table 21)** 的剩余 `held` 字段进行 L3 静态反编译深度闭合：
- `server/3` (CLUB)：当前 30/131 具名，**101 个 held**（含 `CLUB_FINANCE_BASE` 入口 `0x14115fe40`、财务/转会预算/工资预算/赞助、球衣、设施、历史/关系等路径）；
- `client/3` (CLUB client)：当前 12/21 具名，**9 个 held**；
- `server/21` (STADIUM)：当前 68/78 具名，**10 个 held**；
- `client/21` (STADIUM client)：当前 5/8 具名，**3 个 held**。

## 2. 硬约束（必须严格遵守 `AGENTS.md`）
1. **外部目录严格只读**：`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...` 禁止任何写入；禁止启动 `fm.exe` 或 `editor.exe`。
2. **并行写入隔离**：只写 `scripts/w6_01_*.py` 和 `scratch/w6_01_club_stadium/`；严禁修改 `scratch/w5_01_league6_wire/` 或其他 `w6_02/03/04` 文件（可只读参考 `scratch/w5_01_league6_wire/out/league6_wire_schema.json`、`held-3.txt`、`ida/funcs/*.c`）。
3. **IDA 数据库隔离**：如需调用 `idapro`（`sys.path.insert(0, str(cfg.IDA_LIB_DIR)); import idapro`），必须先将只读源 `cfg.SRC_EDITOR_I64` 复制到 `scratch/w6_01_club_stadium/fm27_editor_work.i64` 后再打开，结束后 `idapro.close_database(False)`。
4. **证据诚实原则**：
   - 每个新具名字段必须给出精确的 `editor.exe` VA（读取点 + 属性 handler / 4CC 绑定点）、结构体/内存偏移或子对象路径、数据类型、4CC、英文名与人工中译；
   - 不使用全局偏移兜底或区间猜码；
   - 若经静态全量 handler 排查确证无 4CC，给出负证据并标 `internal_persisted_field`；仍无法确证的诚实保留 `held` 并写明阻塞 VA；
   - 保持 `L4 = 0`，严禁伪称真机验证。
5. **Python 规范**：使用 `py -V:3.12 -B`，脚本 `import fm27_config as cfg`，主脚本 `scripts/w6_01_club_stadium_closure.py` 支持 `--help`、`--build`、`--selftest`（退出码 `0/1/2`）。

## 3. 推荐方法
1. 读取 `scratch/w5_01_league6_wire/out/league6_wire_schema.json` 中 `server/3`, `client/3`, `server/21`, `client/21` 的全部 `held` 列表，以及 `scratch/w5_01_league6_wire/held-3.txt` 和已导出的 `ida/funcs/*.c`。
2. 优先攻克高价值块：
   - `CLUB_FINANCE_BASE`（已知 vtable `0x141d6ab78+24` → `0x14115fe40`）：追踪财务对象在 `CLUB` 属性 handler（`0x1408ed8b0` 及子 handler）中的 4CC 映射（转会预算、工资预算、结余、赞助、债务、球票/季票价、财政公平等）；
   - `CLUB` 球衣/队徽颜色列表（`0/14/*`, `0/15/*`）、俱乐部设施/声望/关系/历史列表（`0/19..0/26/*`）；
   - `STADIUM` 剩余 10+3 个 held 字段尽量全部闭合或给出明确负证据。
3. 使用真实底库样本（Arsenal UID 602、Man Utd UID 680、Barcelona UID 1708、Old Trafford UID 680 等）做 L2 数值交叉核验，确认每个新解析字段读出的实际数值合乎逻辑。

## 4. 验收产物（全部写入 `scratch/w6_01_club_stadium/out/`）
- `club_stadium_l3_delta.json`：结构化增量 schema（逐列包含 `table`, `path`, `status`, `fourcc`, `english_name`, `chinese_name`, `value_type`, `reader_va`, `handler_va`, `evidence`, `sample_values`）
- `REPORT.md`：覆盖率前后对比表（`server/3`, `client/3`, `server/21`, `client/21`）、关键 L3 证据链、真实球队/球场 L2 样本核验、剩余 held 与阻塞 VA
- `DONE.md`：自检命令结果与退出码确认

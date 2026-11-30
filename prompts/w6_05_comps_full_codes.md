# W6-05 — comps.dbc 剩余 679 个未具名内部码全量映射与 details.aom kind 分派表深挖

## 1. 任务目标与背景
承接已验收通过的 W6-04（`scratch/w6_04_rules_aom/out/`，只读参考，严禁修改 W6-04 文件），完成规则层最后一块拼图：
1. **`comps.dbc` 剩余 679 个未具名内部码（Rank 221..899）全量映射**：
   - W6-04 仅输出了 Top 220，利用其已验证的 `0x140795a90 → 0x140818470` 全局规则注册表（1,397 项）与 `editor.exe` 静态反编译，对全部 **899 个**未在 XML 声明中出现的 `comps.dbc` 语义码进行全量映射与人工中译；
   - 重点追查 W6-04 中 Top 220 剩余的 2 个 `unknown` 码以及 Rank 221..899 中未命中全局注册表的码，给出静态使用点 VA 或诚实负证据。
2. **`details.aom` 尾块 `kind` handler 分派表深挖**：
   - W6-04 已证实尾块结构为 `u16 count + u16 revision(=1) + count × (u8 kind + u64 payload)`（`0x140355db0`），读端经 `0x140355f10 → 0x14231c960 → 0x14234710c` 到 `0x1423471b3` 停止；
   - 在 `fm27_editor_work.i64` 中追踪 `0x14234710c` / 写端 `0x140257b30` 的所有 `kind` 分支枚举与对应 `u64 payload` 语义（并在 22 个真实 `.fmf` 样本中列出实测 `kind` 分布）。
3. **25B Fixture 剩余 3 个 partial 字段深挖**：
   - 追踪 `context_override`、`fixture_flag_byte`、`sequence_byte` 在 `0x140a3fca0` / `0x140bb0220` 及下游调用者中的具体使用位域或枚举语义。

## 2. 硬约束（必须严格遵守 `AGENTS.md`）
1. **外部目录严格只读**：`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...` 禁止任何写入；禁止启动 `fm.exe` 或 `editor.exe`。
2. **并行写入隔离**：只写 `scripts/w6_05_*.py` 和 `scratch/w6_05_comps_full_codes/`；严禁修改 `w6_01`~`w6_04` 文件（可只读引用 `scratch/w6_04_rules_aom/out/` 与 `scripts/w6_04_rules_aom_closure.py`）。
3. **IDA 数据库隔离**：如需调用 `idapro`，必须先将 `cfg.SRC_EDITOR_I64` 复制到 `scratch/w6_05_comps_full_codes/fm27_editor_work.i64` 后再打开，结束后 `idapro.close_database(False)`。
4. **证据诚实原则**：每条结论必须带精确 VA 与反编译证据，无法闭合的诚实标 `unknown`/`partial` 并记录停止 VA；保持 `L4 = 0`。
5. **Python 规范**：`py -V:3.12 -B`，`import fm27_config as cfg`，主脚本 `scripts/w6_05_comps_full_codes.py` 支持 `--help`、`--build`、`--selftest`（退出码 `0/1/2`）。

## 3. 验收产物（全部写入 `scratch/w6_05_comps_full_codes/out/`）
- `comps_dbc_all899_l3.json`：全部 899 个未在 XML 声明中出现的 `comps.dbc` 内部码全量 L3 词典
- `details_aom_kinds_l3.json`：`details.aom` 尾块 `kind` 分派表与 22 实档统计
- `fixture_partial_fields_l3.json`：`context_override` / `fixture_flag_byte` / `sequence_byte` 静态追查结果
- `REPORT.md` 与 `DONE.md`

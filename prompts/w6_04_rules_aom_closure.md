# W6-04 — comps.dbc 内部规则码、未解枚举与 details.aom 尾块 L3 解析

## 1. 任务目标与背景
在 `<source repo>` 工作区中，承接 W5-02（`scratch/w5_02_rule_group_dict/out/`）与 W4-02/W4-04 的成果，对 `.fmf` / `comps.dbc` 规则层剩下的 4 个未解黑盒进行 L3 静态反编译解析：
1. **`comps.dbc` 官方规则流高频内部码**：W5-02 统计出 `comps.dbc` 含 1,058 个不同语义码，其中仅 159 个在官方编辑器 XML 中声明，剩余 ~899 个（含高频 `mnsn`, `dyom`, `stgn`, `strl`, `crk`, `nmmt` 等）尚未建立语义映射。本任务重点攻克 **Top 200 高频未具名内部码**，从 `editor.exe` 静态反编译定位它们的读取/序列化函数、结构体归属、值类型与真实语义。
2. **`comps.dbc` 25 字节 fixture 固定长记录位域**：W5-02 统计出 68 个 fixtures 块共 16,724 条 25B 固定长记录。从 `editor.exe` 定位其反序列化函数，给出精确的逐字节/位域结构定义，并在真实 `comps.dbc` 样本上验证。
3. **3 个未解析规则枚举引用**：`EdST`, `srdl`, `subs`（见 `w5_02_rule_group_dict` 未解列表），从 `editor.exe` 静态追踪其枚举注册点、整数值域或负证据。
4. **`.fmf` 内 `details.aom` 尾块结构**：从 `editor.exe` 静态定位 `details.aom` 的序列化/反序列化函数，解析完整字段与尾块含义（当前仅知前半段版本/元数据，尾块为黑盒）。

## 2. 硬约束（必须严格遵守 `AGENTS.md`）
1. **外部目录严格只读**：`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>\...` 禁止任何写入；禁止启动 `fm.exe` 或 `editor.exe`。
2. **并行写入隔离**：只写 `scripts/w6_04_*.py` 和 `scratch/w6_04_rules_aom/`；严禁修改 `scratch/w5_02_rule_group_dict/` 或其他 `w6_01/02/03` 文件（可只读参考 `scratch/w5_02_rule_group_dict/out/` 与 `scripts/w4_02_dbc_fmf_codec.py`, `scripts/w4_04_user_fmf_codec.py`）。
3. **IDA 数据库隔离**：如需调用 `idapro`（`sys.path.insert(0, str(cfg.IDA_LIB_DIR)); import idapro`），必须先将只读源 `cfg.SRC_EDITOR_I64` 复制到 `scratch/w6_04_rules_aom/fm27_editor_work.i64` 后再打开，结束后 `idapro.close_database(False)`。
4. **证据诚实原则**：
   - 每个解析出来的内部码 / fixture 位域 / 枚举 / `details.aom` 字段必须附带精确 `editor.exe` VA 与反编译证据；
   - 无法静态闭合的诚实标 `unknown` / `registered_runtime_loaded` 并给出停止 VA，严禁猜测；
   - 保持 `L4 = 0`，严禁伪称真机验证。
5. **Python 规范**：使用 `py -V:3.12 -B`，脚本 `import fm27_config as cfg`，主脚本 `scripts/w6_04_rules_aom_closure.py` 支持 `--help`、`--build`、`--selftest`（退出码 `0/1/2`）。

## 3. 验收产物（全部写入 `scratch/w6_04_rules_aom/out/`）
- `comps_dbc_internal_codes_l3.json`：Top 200+ 高频未具名内部码的 L3 解析结果（`code`, `freq`, `status`, `owner_class`, `va`, `value_type`, `meaning_en`, `meaning_zh`, `evidence`）
- `fixture_record_25b_l3.json`：25B fixture 记录逐字节/位域结构与真实样本解码验证
- `unresolved_enums_l3.json`：`EdST`, `srdl`, `subs` 的 L3 追踪结果
- `details_aom_l3.json`：`details.aom` 完整结构与尾块 L3 解析结果
- `REPORT.md`：四大子目标汇总表、关键 VA 证据链与剩余边界
- `DONE.md`：自检命令结果与退出码确认

# W5-05 — FM27 联赛字段 L4 无头真机验收 + 15 硬枚举单点内存补采（Wave 2 #2）

> 执行模型：`gpt-6.2-sol@CH-B`（`thinking=high`）
> 目标工作区：`<fm27-db>`
> **单点动态调试/L4 授权**：依据 `AGENTS.md` §1.1 例外条款，本任务获调度侧单点授权启动/挂载 `cfg.EDITOR_EXE`（`editor.exe`），但必须**严格遵守全部安全红线**：
> 1. **`<game-root>\` 与用户真实文档目录绝对零写入（0 字节）**，运行前后校验原盘关键 `.dat` / `editor.exe` SHA-256 或 mtime/size 不变；
> 2. 每次启动的 `editor.exe` 必须放入 **Windows kill-on-close Job 对象** + 一次性隔离 `USERPROFILE/APPDATA/LOCALAPPDATA/TEMP`（全指向 `scratch/w5_05_l4_verify/runtime/`），并在 `try...finally` 中 100% 终止清理，严禁残留进程；
> 3. 严禁修改 Wave 1 或 `w5_04` 的脚本与目录，只写 `scripts/w5_05_*.py` 和 `scratch/w5_05_l4_verify/`；
> 4. Python 一律使用 `py -V:3.12 -B` 并 `import fm27_config as cfg`，所有结论诚实标注 L3/L4，禁止编造任何结果。

---

## 1. 已有本地资产（直接复用，避免重造轮子）

- `scripts/w4_06_headless_rule_tester.py`（已验证可用的无头 `editor.exe` 驱动：kill-on-close Job、隔离 profile、原生调用 `Import XML 0x14010E270` → `Prepare Rules 0x14014A1A0` → `Test Rules 0x1401511C0` 并捕获错误日志）
- `scripts/w3_02_frida_probe.py`、`scratch/w3_02_frida_l4/out/REPORT.md`（已验证本构建 `editor.exe` 基址固定 `0x140000000`、`ASLR delta = 0x0`，可脱离 MSIX 直接启动并由 Frida 挂载）
- `scratch/w5_03_league_changes/out/hard_enums_deep_audit.json`（已给出 15 个 FM27 硬枚举的精确注册站点 VA、枚举注册器 `0x1405F6E00`、x64 参数约定 `RCX=registry, RDX=code_int, R8=enum_collection_ptr` 以及需要 Hook 的目标列表 `crrp, mdjc, mdnj, nprl, ovrl` 等）
- `scratch/w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json`（80 规则 XML / 4,723 字段）
- `scratch/w5_03_league_changes/out/league_db_changes_dictionary.json`（`db_changes` 写入词典）
- `scratch/w4_05_world_rebuild/out/` 或 `docs/examples/`（可参考合法 FM27 最小 XML 信封格式，只读参考）

---

## 2. 两项核心任务

### 目标 A：单点 Frida 内存补采 15 个 FM27 硬枚举（把 L3 推进到 L4 实证）
- 启动单点隔离的 `editor.exe`（Frida 挂钩枚举注册器 `0x1405F6E00` 或对应注册调用点，注意 `editor.exe` 启动加载阶段就会触发枚举注册，适合 `frida.spawn` + 挂钩后 `resume`，等待注册完成即停止并清理进程）；
- 对全部 **15 个 FM27 硬枚举**（`Posi`, `afms`, `crrp`, `dfms`, `foms`, `mdbj`, `mdjc`, `mdjz`, `mdnj`, `mj+c`, `nprl`, `ovrl`, `pfms`, `sfms`, `subs`），捕获运行时注册进去的真实整数值列表与对应文本/标签（若某枚举不是在启动时而是在打开某界面/调用某构造器时惰性注册，诚实记录并尝试在内存/静态侧补证）；
- 与 `w5_03` 的静态结果逐条交叉比对，产出 `scratch/w5_05_l4_verify/out/hard_enums_l4_dump.json`（每条明确标注 `L4_EXTRACTED` / `L3_STATIC_ONLY` / `LAZY_NOT_TRIGGERED`）。

### 目标 B：无头真机 L4 联赛字段与规则验收
- 构造一份最小、干净的 **FM27 合成联赛字段验证 XML**（写入 `scratch/w5_05_l4_verify/test_league_fields.xml`，绝不碰用户真实 `editor data` 目录），专门验证 Wave 1 新解析出的联赛关键字段与规则节点，例如：
  - `db_changes` 侧：修改一家知名俱乐部（如 Manchester United `dbid=680`）的 `Cyfn`（成立年份）与短名/属性、修改一个赛事的字段（使用 `w5_03` 词典里的 4CC↔整数 `property`）；
  - `rule_group` 侧：带入一组基于 `w5_02` 词典核对过的合法基础/高级联赛规则节点（或在现有官方基础国家模板上叠加合法规则覆盖）；
- 复用 `w4_06_headless_rule_tester.py` 的无头真机流程，让原生 `editor.exe` 依次执行：
  1. `load_default_database`
  2. `Import XML`（`0x14010E270`）
  3. `Prepare Rules`（`0x14014A1A0`）
  4. `Test Rules`（`0x1401511C0`）
- 捕获完整返回状态、规则验证错误数（目标 0 致命错误）、验证耗时，并记录每项被验证字段的 **L4 实证结论** 到 `scratch/w5_05_l4_verify/out/l4_league_field_verify.json`；
- 若某字段或步骤真机报错，**诚实记录完整错误文本与根因**，排查修正测试 XML 语法后再复跑（严禁掩盖报错或伪造 L4 PASS）。

---

## 3. CLI 与硬验收

- 编写 `scripts/w5_05_l4_verify.py`（支持 `--help`、`--build`、`--selftest`）：
  - `--build`：执行上述目标 A + 目标 B（单点隔离运行，完整清理进程），写出全部 JSON、`REPORT.md`、`DONE.md`；
  - `--selftest`：默认离线复核已产出的 `hard_enums_l4_dump.json`、`l4_league_field_verify.json`、`REPORT.md`、原盘只读核验、无残留 `editor.exe` 进程（秒级退出码 0）；另提供 `--live` 参数可按需重新跑真机。
- 产出清单（`scratch/w5_05_l4_verify/out/`）：
  - `hard_enums_l4_dump.json`
  - `l4_league_field_verify.json`
  - `REPORT.md`（中文完整 L4 实证报告，含原盘零写入证明与进程清理证明）
  - `DONE.md`
- 最终跑通：
  - `py -V:3.12 -B scripts/w5_05_l4_verify.py --help`（rc=0）
  - `py -V:3.12 -B scripts/w5_05_l4_verify.py --build`（rc=0）
  - `py -V:3.12 -B scripts/w5_05_l4_verify.py --selftest`（rc=0）

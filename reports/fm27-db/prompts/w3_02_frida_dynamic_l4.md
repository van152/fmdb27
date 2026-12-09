# W3-02 任务（gpt-6.2-sol，已获用户明确授权单点动态调试）：FM27 `editor.exe` Frida 动态取证 + 顽固字段直采 + 真机 L4 加载闭环

> **权限说明**：用户已明确授权由 `gpt-6.2-sol` 单点执行动态调试（启动/挂载 `editor.exe` + Frida 自动化）。
> **绝对红线**：`<game-root>\Football Manager 27 v27.0.1` 与 `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0` 依然**严格只读（零写入、零原地改文件）**！任何测试数据库副本与日志只允许写在 `scratch/w3_02_frida_l4/` 内；脚本必须在 `try...finally` 中确保超时/结束时干净终止启动的 `editor.exe` 进程，严禁遗留后台窗口或僵尸进程！

请先阅读 `AGENTS.md`、`scripts/fm27_config.py`、以及只读前序动态锚点报告 `<work-root>\fm27\fm27main\reports\F3a_EDITOR_RECON.md`（含 `0x1405F0670`、`0x1401DCA30`、`0x1401DBC80` 等精确静态 VA）。

## 任务目标（全面超越 FM24：打破 `L4 = 0` 天花板！）

本机 `py -V:3.12` 已预装 **`frida`、`frida_tools`、`psutil`**。请编写并实测运行 FM27 动态取证与 L4 真机闭环套件：

### 1. Frida `editor.exe` 动态挂载与真机加载观测（`scripts/w3_02_frida_probe.py`）
- 调研并实测 `editor.exe`（`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`，注意检查是否 MSIX/Steam 依赖及是否支持命令行参数自动加载默认库，如 `EDITOR::process_command_line` `0x1401DCA30` / `load_default_database` `0x1401DB990` / `load_database` `0x1401DBC80`）。
- 若 `editor.exe` 可直接 `frida.spawn` 或 `subprocess.Popen` + `frida.attach`：
  - 自动计算 ASLR 偏移 `delta = base - 0x140000000`。
  - Hook **统一错误/日志输出 `0x1405F0670`**（读取 `a2` 字符串）、**数据库加载 `0x1401DBC80`**、以及 **归档读表点 `0x1406E5374` (`slot[17]`)**。
  - 实时录制真机加载 FM27 `2700_fm` 时的：
    - 实际加载的全部 `.dat` 文件路径（通过 Hook `CreateFileW`）；
    - 各编号表加载顺序、工厂返回值、真实全局版本号与运行时开关值；
    - 错误流（确认零致命错误）。
  - 若 `editor.exe` 因 MSIX 沙盒/Steam DRM/无头环境无法自动触发加载，请诚实记录精确报错与系统状态（如 ExitCode、Win32 错误码、Hook 到的最后函数），并尝试合法替代方案（如检查是否可通过已注册 AppUserModelID / `explorer.exe shell:AppsFolder\...` 启动并 attach，或分析 CLI flag）。

### 2. 真机 L4 透明重定向实改加载闭环（`scripts/w3_02_l4_roundtrip.py`）
- 利用我们刚验收的 `scripts/w3_01_table_roundtrip.py`（行级编码器）和 FMF 重打包（可复用 `w2_02_containers.py` 或自建轻量打包），在 `scratch/w3_02_frida_l4/mutated_db/` 生成修改后的 `server_db.dat`（与 `client_db.dat`）：
  - 例如把某个已知俱乐部（如 `table_3` row 0 或著名俱乐部）的整数字段/名称字段改成唯一特征哨兵值（如 `"FM27_L4_VERIFIED_CLUB"` 或特定整数）。
- 启动真机 `editor.exe`，通过 **Frida Hook `kernel32!CreateFileW` / `kernelbase!CreateFileW`**，将 `editor.exe` 对原盘 `2700_fm\server_db.dat` / `client_db.dat` 的只读打开请求**在进程内透明重定向到 `scratch/w3_02_frida_l4/mutated_db/`**（**对原盘 `<game-root>\` 零修改！**）。
- 验证 L4 真机闭环三项铁证：
  1. `CreateFileW` 确实命中重定向并返回有效句柄；
  2. `0x1405F0670` 错误输出在加载改写后的 `.dat` 时 **0 解析/校验错误**；
  3. 在真机 `editor.exe` 加载完成 `table_3` 后，通过 Frida 在进程内存读取该对象（或直接调用真实 `slot[2]` `get_property`）回读出我们写入的哨兵值，证明 **真机 100% 接受并正确解码了我们修改后的二进制 `.dat`！**

### 3. 运行时 `slot[2]` 动态属性直采（补刀静态顽固字段）
- 若 `editor.exe` 真机加载成功，顺手对加载进内存的典型 `CLUB` / `NATION` / `NATIONAL_TEAM_CONTAINER` / `COMP` 对象（各抽 3~5 个样本）批量探查关键 4CC 的运行时 `slot[2]` 返回值，对照 `reports/ext2_master_l3_schema.json`（若存在）交叉验证 L3→L4 一致性，并记录任何静态 `unmapped/held` 但在真机可直读的字段！

## 交付与验收

- 产出脚本：`scripts/w3_02_frida_probe.py`、`scripts/w3_02_l4_roundtrip.py`（支持 `--help`、`--selftest`、`--run`；注意 `--selftest` 在不长期阻塞的前提下运行快速验证或校验已采集的 L4 证据包）。
- 产出目录：`scratch/w3_02_frida_l4/out/`，含 `frida_dynamic_capture.json`、`l4_roundtrip_proof.json`、`REPORT.md`、`DONE.md`。
- 诚实分级：只有真机 `editor.exe` 真实加载了改写 `.dat` 且无报错回读出修改值，才标注 **`L4 = PASS`**；若遇到环境/权限/Steam/MSIX 阻断，必须保留精确报错日志并诚实标明阻断点与解决条件，严禁伪造 L4！
- 只写 `scripts/w3_02_*.py` 和 `scratch/w3_02_frida_l4/`。

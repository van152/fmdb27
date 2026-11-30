# AGENTS.md — fm27-db

FM27 (`2700_fm`, DB version `0x0FA0` = 4000) 全库 13 个 `.dat` 档案零误差二进制逆向、L3 语义映射、纯 Python 解析器与双向读写工程。

## 1. 硬约束（所有  与独立环境 渠道必须遵守）

1. **外部目录严格只读（零写入）**：
   - 游戏库：`<game root>/Football Manager 27 v27.0.1`
   - 编辑器：`<game root>/FootballManager27Pre-GameEditor_0.9.58.0`
   - FM24 参考库：`<fm24 worktree>`（及 `<local work>fm24`）
   - FM27 前期成果：`<fm27 worktree>/fm27main`、`<fm27 worktree>\fm27game_main`
   - **进程与动态调试边界**：
     - 常规并行 Worker（`w1_*`, `w2_*`, `w3_01` 等）**禁止启动 `fm.exe` 或 `editor.exe`，禁止 attach 进程**。
     - **单点动态调试/L4 授权例外（用户明确批准）**：仅限主仓库明确授权的动态调试任务（如 `` 执行的 `W3-02` 或独立环境 专项任务）允许单点启动/挂载 `editor.exe`（或 `fm.exe`）执行 Frida Hook、`CreateFileW` 进程内只读重定向与 L4 真机加载验证；前提是 **绝对不得向 `<game root>/` 或用户真实文档目录写入任何字节**，且必须在 `try...finally` 中清理自身启动的进程。
2. **IDA 数据库隔离**：
   - `<fm27 worktree>/fm27main\ida\fm27_editor.i64`（605 MB，已分析完毕）**严格只读**！
   - 任何需要 `idalib` 的任务，**必须**先将其复制到自己的 `scratch/<任务>/fm27_editor_work.i64` 再打开，禁止多个任务共享同一个 `.i64`。
3. **路径与环境**：
   - Python 一律使用 `py -V:3.12 -B`（已预装 `zstandard`、`unicorn`、`capstone`、`pefile`、`sqlite3`、`lxml`、`numpy`）。
   - 所有脚本必须 `import fm27_config as cfg`，禁止硬编码绝对路径。
   - 核心脚本必须支持 `--help`、`--selftest`，退出码 `0=成功 / 1=校验失败 / 2=参数或致命错误`。
4. **并行写入隔离**：
   - 每个任务只写自己专属的 `scripts/<task_prefix>_*.py` 与 `scratch/<task_dir>/`，严禁修改其他并行任务的脚本或输出目录。
   - 正式汇总结论由授权方合入 `reports/`；单个任务在各自 `scratch/<task_dir>/out/` 下产出 `*.json` + `REPORT.md` + `DONE.md`。
5. **证据分级与诚实原则**：
   - **L1**：字节级闭合/自检（diff == 0，不靠启发式跳字节）
   - **L2**：独立参照/跨档/FM24 对照
   - **L3**：`editor.exe`（或 `game_plugin.dll`）静态反汇编/反编译/Unicorn 机器码仿真（必须写明二进制名与精确 VA）
   - **L4**：真机完整加载（本工程默认 `L4=0`，禁止伪称 L4）
   - 遇到未覆盖分支或未知字段必须诚实报错/标 `unknown`/`held`，严禁猜测或跳过字节。

## 2. FM27 数据库已确证基线（2026-11-28 实测）

- **13 个 `.dat` 档案**（Game 与 Editor 目录字节完全一致）：
  `<game root>/Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- **容器壳差异（相对 FM24）**：
  - `tad.` 头由 FM24 的 8 字节变为 **12 字节**：`03 01 74 61 64 2e a0 0f a9 0e 09 00`（`ver=0x0FA0=4000` + 额外 4 字节 `a9 0e 09 00`），紧跟在 offset 12 的是 `FMF_MAGIC` (`0201666d662e080000`) 或 `ZSTD_MAGIC` (`28b52ffd`)。
  - `pl_hist_id.dat` / `non_pl_hist_id.dat` 由 FM24 的未压缩 `tad.` 变为 `tadc` + **Seekable Zstd**（8 字节头 `03 01 tadc 01 00`）。
  - `pl_hist_dt.dat` / `non_pl_hist_dt.dat` 仍为 `tadc` + **Seekable Zstd**（8 字节头 `03 01 tadc 03 00`），stride 仍为 44B / 24B。
  - `lang_db.dat` + `lang_db_general.dat`：各 **400 成员** = **25 语种 × 16 表类型**（共 800 成员，FM24 为 22 语种）。
  - `server_db.dat`（77 成员 = 59 编号表 + 3 姓名表 + 15 特殊成员）与 `client_db.dat`（31 成员 = 20 编号表 + 3 姓名表 + 8 特殊成员），**编号表 ID 集合与 FM24 完全一致（79 张）**！
  - `people_db.dat`（76.5 MB）与 `basic_people_db.dat`（12.5 MB）：**701,095 行**（FM24 为 658,011 行；因新增女足等）。
  - `summary.dat`（5.7 MB）：`03 01 tad. 03 00 06 00 00 00 ff ff ff ff ...`。
- **二进制与 Schema 资源**：
  - `editor.exe`（52,636,672 B，ImageBase `0x140000000`）：含 **266 个完整 `.?AV...@db@@` MSVC RTTI 类**。
  - 已构建好的 IDA 9.4 数据库：`<fm27 worktree>/fm27main\ida\fm27_editor.i64`（605 MB，只读源）。
  - 已提取好的 FM27 全量 Schema 与 FM24 Diff：
    - `<fm27 worktree>/fm27main\reports\fm27_schema_index.json`（106 XML）
    - `<fm27 worktree>/fm27main\data\fm27_vs_fm24_fields.json`（3,307 distinct codes：2,951 同码同型、2 异型、354 新增、56 删除；`nation.xml` 拆为 `nation.xml` 63 + `national team container.xml` 377）
    - `<fm27 worktree>/fm27main\data\fm27_enum_diff.json`
  - FM24 全套参考实现：`<fm24 worktree>\scripts\`（`t14`, `t95`, `t96c`, `t106`, `t108`, `t112`, `t119`, `t120`, `t126`, `t127`, `t128`, `t133`, `t137`, `t138`, `t140`, `t143`, `t151`, `t155`, `t157`, `t160`）。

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

## 3. 动态黑箱研究线（`reports/dynamic/`）

FM27 `game_plugin.dll` 与 FM24 `fm.exe` 的运行时逆向账本，五波共 67 轨（10 + 4 + 6 + 14 + 33），
每轨交付四件套：`REPORT.md` + `verify_<track>.py` + 脚本自产的 `verification.json` + 重实现代码。
定案地址/偏移/公式只认 `docs/dynamic/TRUTH_TABLE.md`；证据分级沿用本文件 §1.5 的 L1–L4 口径，
动态线的 `L4` 指真机内存实锤，与数据库线的 `L4=0` 默认互不覆盖。两处已知缺口（`w3_a1` 无报告、
`w2_d2` 无 `verification.json`）按缺口登记，不得补写伪证。

### 收录规则（2026-12 修订）

| 类别 | 处置 |
|---|---|
| 游戏二进制、`.dat`/`.fmf`/`.dbc` 容器、内存快照 `.bin`、`.i64`、反汇编全文、代理日志与会话原文 | **一律不入库**，按 `scripts/dynamic/` 采集器自行复现 |
| 本地化文案、DLL 内字符串表、真实实体名清单 | **一律不入库**（属游戏原生内容，与体积无关） |
| 逆向原始数据表（偏移、stride、计数、拟合常量、逐字节热图、快照差分） | **一律不入库**：留在私有工作区，公开树只放报告、代码与 `verification.json` |
| `verification.json` | 属四件套交付物，随轨道入库，不需登记 |

`scripts/audit_oss_cleanliness.py` 会直接拒绝 `reports/dynamic/` 下出现的 `.csv`/`.tsv` 与非
`verification.json` 的数据块。脚本读取真机数据一律走 `FM_DYNAMIC_ROOT` / `FM27_GAME_DIR` /
`FM_WORK_ROOT` 环境变量，不得写死个人工作区路径。

### 对外表述边界

模型标识（如 `gpt-6.2-astra:high`）可以出现在报告与评分表里；**渠道、宿主与调度工具名不得出现**，
统一写成 `CH-A`…`CH-H` 别名，映射表只留在私有工作区。代码里的个人绝对路径一律转成
`FM_DYNAMIC_ROOT` / `FM27_GAME_DIR` / `FM_WORK_ROOT` 环境变量读取，仅说明性文字保留
`<work-root>` 这类占位写法。

## 4. 其余三条工作线（2026-12 合并）

`fm24-db`、`fm27-db`、`fm27game` 的 markdown 与 Python 已按内容哈希去重后并入
`reports/<源>/` 与 `scripts/<源>/`，合计 10,820 个文件。
收录边界与 §3 完全一致：**只有 .md 与 .py**，原始数据表、二进制、游戏原生文案一律不带；
`fmrte`（第三方编辑器集成）与 `scratch/ext/`（上游项目文档）不在范围内。

`*/scratch/` 与 `*/out/` 是工作现场，包含被推翻的尝试，只为可追溯性保留；结论只看
`*/reports/` 与 `docs/`。新增导入前先跑 `scripts/audit_oss_cleanliness.py`，它会拦住
盘符路径、渠道名与数据表。


# 任务：动态调试 L4 尖兵 — `editor.exe` 全量运行时 4CC/枚举/字符串池/Getter-Setter 实测抓取与真机语义验证引擎

## 目标
这是全仓的 **L4 动态调试尖兵任务**。此前所有研究都是静态 L3（`L4=0`），W3-02 打通了 `editor.exe` 的 Frida 透明重定向但卡在 L4-value（`slot[2]` 多态访问器与字符串池）。本任务彻底打通 `editor.exe` 的动态逆向，产出**静态分析永远拿不到的运行时真值语义表**：
1. **运行时全量元数据 Dump**：用 Frida 启动独立隔离的 `editor.exe`（基址 `0x140000000`，ASLR=0），在 `load_database` (`0x1401DBC80`) 完成前后，Hook 或遍历内存中全部已注册的：
   - 全局 4CC ↔ 英文名标识符注册表（如 `0x140795a90` / `0x140818470` 及同类注册器）；
   - 运行时加载的全部枚举表（含 `Posi`, `crrp`, `mdbj`, `mdjc`, `mdjz`, `mdnj`, `mj+c`, `nprl`, `ovrl`, `subs` 等所有运行时枚举）；
   - 数据库表元信息 / 字段描述符 / property handler 注册表。
2. **彻底打通 L4-value 与字符串池**：
   - 逆向 `editor.exe` 的字符串池 / 字符串 ID 表结构（为什么 W3-02 在内存中搜不到明文，文本实际怎么解压与检索）；
   - 逆向并构造 `slot[2]` getter（如 CLUB `0x1408ED8B0`）的合法多态访问器对象，**或者**通过触发编辑器内部查询/打开详情/导出保存路径，实现对任意实体（CLUB/NATION/NTC/COMP/TEAM/STADIUM/PERSON）任意 4CC 字段的**运行时真实值读取**！
3. **跨实体 L4 字段真值实测矩阵**：
   - 选取代表性实体（如 Manchester United `680`、England、Premier League、Old Trafford、Haaland/Messi/Yamal 等），把 `editor.exe` 运行时内存对象各偏移的真实值与 `slot[2]` 返回值、以及 `.dat` 原始 wire 字段一一对齐，为全部 79 表 + 人物 + 特殊成员提供 L4 级动态真值锚点！

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- 可以自由尝试 Frida Hook、内存扫描、主动 `NativeFunction` 调用、UI/窗口消息触发、改写临时副本 `.dat` 重定向验证等任何手段！
- 也可以配合 `idalib`（IDA 9.4，从 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到你自己的输出目录再打开）与 `editor_atlas.sqlite` 精确定位要 Hook 的函数和数据结构！
- 注意：原始游戏/编辑器目录 `<game-root>\...` 保持只读，绝对不写回原盘；本机可能有用户自己打开的 `editor.exe`，**不要强杀用户现有进程**，只启动和清理你自己用 Job 对象创建的隔离 `editor.exe` 实例（参考 `scripts/w3_02_runtime.py`）。

## 原始材料与工具路径
- 仓库根目录：`<fm27-db>`（Python 一律 `py -V:3.12 -B`）
- 配置文件：`<fm27-db>\scripts\fm27_config.py`
- 编辑器二进制：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（ImageBase `0x140000000`）
- 13 个原始 `.dat`：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 现有动态调试基础代码：
  - `<fm27-db>\scripts\w3_02_runtime.py`
  - `<fm27-db>\scripts\w3_02_frida_probe.py`
  - `<fm27-db>\scripts\w3_02_l4_roundtrip.py`
  - `<fm27-db>\scratch\w3_02_frida_l4\out\REPORT.md`
  - `<fm27-db>\scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py`
- 静态分析库：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - SQLite 图谱：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w7_dynamic_l4_oracle\out\`

最终必须在该目录产出：
1. `l4_runtime_metadata_dump.json`（从运行中的 `editor.exe` 动态抓出的全部 4CC 注册表、运行时枚举表、字符串池机制与实测值矩阵）
2. `l4_probe_tool.py`（可复跑的动态探针脚本，支持对指定实体/字段做 L4 运行时读取验证）
3. `REPORT.md`（详细记录 L4 动态调试突破过程、字符串池/访问器逆向结论、实测结果与覆盖统计）
4. `DONE.md`（简短完工摘要与核心指标）

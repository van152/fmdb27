# b65 具体任务：静态定位 DAT 行序列化器（row serializer）

任务号 b65。工作树 `<work-root>\fm24_worktree\b65`。只写本树。

## 目标（唯一）
在 `editor.exe` 中找到**把一行 DAT 记录读进内存 / 写回磁盘**的序列化函数，
用它反推每个字段的字节偏移。这是目前唯一能系统性解决"每字节含义"的路径。

## 为什么这条路
- `master.json` 给了 2144 个字段名 + 类型，但**不给字节布局**。
- 猜布局已到瓶颈：b63 一轮 12 张表只定出 69 个偏移，且大量靠间接证据。
- 序列化器里的每个 `mov [rdi+N]` / `movsd [rbx+N]` **天然就是布局定义**。
  一旦定位，等于拿到权威 schema。

## 环境与资产
| 项 | 位置 |
|---|---|
| 目标 exe | `<work-root>\fm24\input\editor.exe`（74,807,296 B，sha256 `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`，x64，ImageBase `0x140000000`） |
| IDA Pro 9.4 | `<ida-root> Professional 9.4\idat.exe`（批处理） |
| IDA 库 | `<ida-root> Professional 9.4\idalib` |
| 已建 IDB（**共享只读**） | `<work-root>\fm24\ida\editor_merge_v2.i64`（524 MB） |
| 既有子系统地图 | `<work-root>\fm24\reports\editor_gen\EDITOR_EXE_MAP.md` + `editor_exe_map.json` |
| 既有 PE 工具 | `scripts/b38_pe_common.py`（PeImage/Unwind/disasm/strings）、`pe_xref_scan.py`、`ida_*.py` |

**IDB 使用纪律**：`editor_merge_v2.i64` 是共享原件，**绝不写**。要做注释/重命名，
复制一份到你自己的 `scratch/b65/` 下再开。IDB 524 MB，复制前先确认磁盘空间。

## 已排除/已知（不要重做）
- exe 里**没有** `table_3`/`client_db`/`server_db`/`lang_db` 等文件名字符串（已实测）。
  说明文件名是别处拼接或来自资源，不要靠字符串搜表名。
- exe 导入表有 `CreateFileW`/`WriteFile`/`MoveFileExW`；有 `create database`、`save database` 字符串。
- b38 已有 17 子系统 + 2,935 个 RTTI 描述符 + 50,141 个 unwind 函数。
- 数据库格式已知：`tad.` v3569 外壳 + 内嵌 FMF（Zstd）；行模板已解（`rdui@stride-13`）。
- **这些是前提，不是要你再证一遍。**

## 建议的搜索路径（按可行性排序）
1. **从文件 IO 反向追**：定位 `CreateFileW`/`WriteFile` 的调用点（IAT xref），
   向上追到"写数据库"的函数，再找它调用的行写出循环。
2. **按 stride 常量搜**：exe 里可能出现 `181`(t21 server)、`38`(t21 client)、`43`(t2)、`127`(t25)、
   `13`(t56) 等 stride 立即数，或 `stride-13` 的算术。注意这些是小数值，噪声大，
   需结合上下文（是否是 `imul`/`lea` 的乘数）。
3. **按字段宽度模式搜**：连续 `movss`/`movsd`（float 坐标）、连续 4 字节 `mov`、
   位域 `and`/`shr`（boolean/enum）。
4. **RTTI 找类**：`.?AV` 描述符里找与 database/table/record/row 相关的类名，
   其 vtable 方法里可能有 serializer。
5. **已有证据复用**：`reports/editor_gen/b42_evidence/` 里有 Hex-Rays 伪代码；
   `b39_evidence/` 有资源/行为链。

## 交付要求
- `scripts/b65_row_serializer.py` 或 `b65_*.py`：`--help/--selftest`，输出只写本树。
  至少能：给定 VA，导出反汇编 + 候选字段偏移表。
- `reports/b65_serializer/CANDIDATES.json`：每个候选函数
  `{va, rva, why_candidate, confidence, field_offsets:[{offset,width,evidence}], notes}`
- **必须**对至少一个已确认实体做交叉验证：比如 t21 stadium（client 38B，已知
  rdui@25 duni@29 Scti@3 Slat@17 Slon@21）。如果找到的 serializer 能推出这些偏移，
  就是强证据；推不出就要说明为什么。
- `HANDOFF.md`：真实命令、实际耗时、找到什么/没找到什么、已排除的假设。

## 纪律
- **只做静态**。不启动 Editor/游戏，不 attach，不跑 Frida，不做任何动态调试。
- 反汇编/IDA 分析可以在你自己的 IDB 副本上做；共享 IDB 只读。
- 每次 IDA 批处理记录真实命令和耗时；大分析先小范围试，不要一上来全量。
- 找不到就如实写"未找到 + 已排除哪些路径"，不要编造候选。
- 不提交、不推送、不改主树。

## 时间预期
这是硬任务，可能本轮找不到。**允许只交付"已排除的路径 + 下一步最可能的入口"**，
但要保证这些负结果是可复现的（给出命令和依据），不是"我觉得没有"。

---

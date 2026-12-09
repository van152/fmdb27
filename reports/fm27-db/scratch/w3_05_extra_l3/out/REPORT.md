# W3-05 — FM27 server 端 `table_extra_3` / `table_extra_9` / `simple_vars` 收尾报告

## 1. 执行状态（诚实呈现）

| 成员 | 侧 | 状态 | 依据（editor.exe L3 读取器 VA） |
|---|---|---|---|
| `table_extra_3` | client | closed ✅ | `0x1408CCDC0`（CLUB 行读取器） |
| `table_extra_3` | server | **held** | `0x1408CCDC0` CLUB server 扩展未完全还原 |
| `table_extra_9` | client | closed ✅ | `0x140A6C150`（NTC 容器读取器） |
| `table_extra_9` | server | **held** | `0x140A6C150` 多态容器 offset 551 处哨兵不为 0 |
| `table_extra_24` | server | closed ✅ | `0x140A9AA10`（TEAM 扩展） |
| `simple_vars` | client | closed ✅ | `0x1406E40F0`（公共前缀 44B） |
| `simple_vars` | server | **held** | `0x1406E40F0` offset 44 之后扩展未完全还原 |

脚本 `scripts/w3_05_extra_l3.py` 支持 `--help` / `--build` / `--selftest`，提供 `decode_*` / `encode_*` API（`decode_extra3` / `encode_extra3` / `decode_extra9` / `encode_extra9` / `decode_extra24` / `encode_extra24` / `decode_simple_vars` / `encode_simple_vars`）。

4 个已闭合成员逐字段重编码 SHA-256 `diff == 0`，秒级；3 个 server 端扩展因深层对象图子读取器未完全还原而标注 `held`，未伪造任何字节，未跳过任何字节。

## 2. 证据与已确证结构（L3，静态反编译，不启动编辑器/游戏）

所有分析基于任务私有 IDB 副本 `scratch/w3_05_extra_l3/fm27_editor_work.i64`（由 `<work-root>\fm27\fm27main\ida\fm27_editor.i64` 复制，严格只读，未触碰源 IDB），未启动 `editor.exe`/`fm.exe`，L4=0。

### 2.1 `simple_vars`（server，`0x1406E40F0`）

调用链：`sub_140705110` 打开 `simple_vars` 归档成员，传 `a3=1, a5=1, a6=0` 进入 `sub_1406E40F0`。

**公共前缀（client+server，文件 offset 8..44，client 已闭合）**
```
marker u16 @8
value_1776 u32 @10
value_1828 u16 @14
value_1830 u16 @16
tag_len u32 @18； tag[tag_len] @22..22+tag_len
date_1848 u32，value_1852 u32，value_1856 u64，year u16  (@22+tag_len .. +18)
```
client 长度恰 44B，已 `diff == 0`。

**server 扩展（offset 44 起，按 `sub_1406E40F0` 读取顺序）**
```
u16 v172                      @44  (a5=1 所以不落盘 a1+1834)
u32 v175                      @46  -> 全局 dword_142021838
u32 a1+1968                   @50
u8  a1+1929                   @54  (DB 版本 4000 >= 0xE5E，走真读分支)
u8  a1+1930                   @55
u32 a1+1924                   @56
sub_140EE31D0(a1+2192)        @60
sub_140ED2250(a1+2200)
sub_140F33440(a1+2336)
sub_140F34E10(a1+2344)
sub_140F350F0(a1+2352)
sub_140ED0C70(a1+2208)
u32 n1； n1 x sub_140001A00   (u32 长度 + 长度字节，指针型 blob)
u32 n2； n2 x sub_140001A00
u32 n3； n3 x sub_140EED940   (带字符串去重/插槽表的字符串对象读取器)
```

已验证可消耗的子读取器（按实际字节追踪）：
- `sub_140001A00` = `u32 长度` + (`长度 > 0` 时的 `长度` 字节) [IDA `140001a00.c`]
- `sub_140ED1690` = `u8` + `u32 计数` + 计数×`u32` [IDA `140ed1690.c`]
- `sub_140EE31D0` = `u8` + `u8 计数` + 计数×(`u8`；当 `u8==1` 时再读 `u8` + 69B) [IDA `140ee31d0.c`]
- `sub_140ED2250` = `u8` + `u32 计数` + 计数×`sub_140ED1690` [IDA `140ed2250.c`]
- `sub_140F34E10` = `u8` + `u32 计数` + 计数×(`u32` + `u8` + `u32` + (`u32 计数`×`u32`)) [IDA `140f34e10.c`]

失控点：`sub_140F350F0`（`140f350f0.c`）在文件 offset **55506** 处读到异常长度 `0x88000000` 字节，说明前面某子读取器（`sub_140F33440` / `sub_140F350F0` / `sub_140ED0C70` / `sub_140EED940`）的字节边界与真实 C 文Graph 不完全对齐。这三个读取器涉及树/堆对象、带去重的字符串插槽表（`sub_140EED940` 超过 700 行），需进一步 L3 反编译其被调子函数（`sub_140CA3110`、`sub_140F353F0`、`sub_140ED0FC0`、`sub_140777D50` 等）才能按字节复现。

### 2.2 `table_extra_9`（server，`0x140A6C150`）

客户端格式已闭合：`ordinal u32` + `first(u32-len utf8)` + `scalar u16` + `second(u32-len utf8)` + `kit_count u8` + `kit_count x KIT(27B)` + `flags 8B`，行首 ordinal 与行号严格相等，链式定界。

server 各行在 client 部分（以 flags 结束）之后仍有扩展。通过扫描下一行 ordinal 定位行边界，全部 502 行刚好消耗完文件（267,948 B）。绝大多数行（380 行）扩展为 38B 定长前缀 + 连续 `u32 长度 + UTF-8 字符串` + 尾字节；少数行（如行 6、行 10）扩展达 964B / 462B，进入 `sub_140A6C150` 的多态容器分支（`sub_141018940` 按类型标签分配 60+ 类对象，字段读取走虚表/其他读取器，未全部还原）。

失控点：`get_container_server` 在 `offset 551` 读到“多态容器计数 = 1”（原代码强制 `== 0`），即 server 多态容器非空，其内部对象图（FAN_BAN / 条目 / 标量 / kits / 字符串表）尚未按字节复现。

### 2.3 `table_extra_3`（server，`0x1408CCDC0`）

客户端格式已闭合：`ordinal u32` + `CLUB_PREFIX(u16+u32 @ CLUB+216/204)` + `scalar u16` + `second 字符串` + `kit_count u8` + `kit_count x KIT` + `flags 8B`。

server 各行在 client 部分之后仍有扩展。经扫描 ordinal 定位行边界，全部 100,432 行刚好消耗完文件（43,356,551 B）。绝大多数行扩展以重复的 `6c 07 01 00`（u16=1900, u16=1）4B 记录开头；少数俱乐部（如行 16、行 17、行 19）扩展极大（分别 53B、171,247B、1,104,242B），行 16 扩展内可见字符串 `"Job"`。这对应 CLUB server 子对象（成立年 `Cyfn` @ CLUB+216、22 个 `cnst` 契约状态投影、球衣/财务/额外属性）的多态对象图，未按字节复现。

**Cyfn（俱乐部成立年）**：由 `0x1408ED8B0` 转交 `0x1408C3710`，定位到 CLUB 子对象成员 `+216`；因 server `table_extra_3` 扩展未闭合，Cyfn 在 wire 中的确切位置与样本值暂未提取，未纳入已验证样本（诚实原则，未猜测）。

## 3. 产出

- `scripts/w3_05_extra_l3.py`：`--help` / `--build` / `--selftest`，退出码 0/1/2；`decode_*` / `encode_*` API 可供 `fm27_sdk` 导入。
- `scratch/w3_05_extra_l3/out/extra_l3_closure.json`：7 个成员的逐字段重编码 SHA-256 与 diff（4 closed / 3 held）。
- `scratch/w3_05_extra_l3/out/REPORT.md`：本文件。
- `scratch/w3_05_extra_l3/out/DONE.md`：执行摘要。
- `scratch/w3_05_extra_l3/out/club_founded_years_sample.json`：未产出（server `table_extra_3` 未闭合，Cyfn 样本未提取，诚实标注 held）。

## 4. 诚实边界

- 未启动 `editor.exe` / `fm.exe`，未 attach 任何进程，未向 `<game-root>\` 或真实文档目录写入任何字节（L4=0）。
- 未硬编码绝对路径，全部路径由 `fm27_config` 派生。
- 未遇分支/未知字段标注 `held`，未强制跳过字节，未以启发式代替 C 文法。
- 仅写 `scripts/w3_05_extra_l3.py` 与 `scratch/w3_05_extra_l3/`，未触碰其他并行任务或只读源 IDB。

## 5. 下一步建议

1. 继续 L3 反编译 `sub_140F350F0` / `sub_140F33440` / `sub_140ED0C70` / `sub_140EED940` 及其被调子函数（`140f350f0.c`、`140f33440.c`、`140ed0c70.c`、`140eed940.c`、`sub_140CA3110`、`sub_140F353F0`、`sub_140ED0FC0`、`sub_140777D50`），按字节确定 server `simple_vars` 剩余扩展。
2. 按 `scratch/w3_05_extra_l3/ida/1408ccdc0.c` 还原 CLUB server 扩展（Cyfn @ CLUB+216），并抽样校验 Arsenal/Man Utd/Barcelona/Bayern 成立年。
3. 按 `140a6c150.c` 还原 server `table_extra_9` 多态容器（offset 551 处的非零计数及其内部对象），校验 251 男足 + 251 女足容器。
4. 三者全部 `diff == 0` 后，`--build` 与 `--selftest` 退出码应为 0，达成 7/7。

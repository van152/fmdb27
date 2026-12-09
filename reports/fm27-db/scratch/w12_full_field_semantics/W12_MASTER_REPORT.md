# W12 — FM27 (`2700_fm`) 7 路 `gpt-6-luna:high` 并行字段语义深度解析总报告

- 执行时间：2026-12-05
- 调度模型：7 路并行 `gpt-6-luna:high@CH-B`（通过 CH-H CLI，独立 `--session-dir` 与输出目录）
- 原始只读目录（`<game-root>\...`）：**0 字节写入**
- 总产物：**7/7 主 JSON 全部校验通过**（共 38 个 JSON 产物），新增 **273 份 IDA 9.4 Hex-Rays 伪 C 反编译文件**，完成 **L4 实机只读内存抓取**（CLUB 976 对象、NTC 32 对象、NATION 32 对象）

## 1. 7 路子代理核心突破总表

| 轨道 | 负责范围 | 新增伪 C | 核心 L3 / L4 突破 | 仍保留的诚实边界 | 主产物 |
|---|---|---:|---|---|---|
| **w1_club_stadium** | CLUB (`server/3`, `client/3`) + STADIUM (`server/21`, `client/21`) + `table_extra_3` | 164 | **L4 只读抓取成功**：捕获 976 个实时 CLUB 对象（`ordinal 0–100431`，`attach_27880_readonly.json` 1.4 MB）；在 `0x140EC95F0` 复核 STADIUM 属性链（`SplR`→`+0x28`、容量→`+0x7c`、座椅色→`+0x88`、扩建→`+0x8c`、顶棚→`+0xb6` bit 0） | CLUB 剩余 91+9 held 列与 `table_extra_3` 逐字段业务名尚未完全闭合 | `w1_club_stadium/out/club_stadium_full_semantics.json` |
| **w2_ntc_nation** | NTC (`server/9`, `client/9`) + NATION (`server/10`, `client/10`) + `table_extra_9` | 20 | **L4 只读抓取成功**：捕获 32 个实时 NTC（ordinal 470–501）与 32 个 NATION（ordinal 219–250）快照；对 51 个 NTC 内存偏移完成字节分布实测并与 `0x140adcea0` 的 18 个 L3 handler 映射交叉核对（如 `Nmya` `+0x884`=`19/21`、`+0x87b`=`0/1/2`）；定位 `table_extra_9` 多态构造器 `0x140a6c150` | 261 个 NTC/NATION held 列与 `table_extra_9` 子类字段布局仍待深挖 | `w2_ntc_nation/out/ntc_nation_full_semantics.json` |
| **w3_comp_team** | COMP (`server/25`, `client/25`) + TEAM (`server/24`) + `table_extra_24` + `comps.dbc` 16 码 | 14 | 新增 `editor.exe!0x140F9D460` 的 **20 个 TEAM wire 读取偏移/宽度与版本门** L3 记录；反编译 9 个超大核心函数（含 `0x1407f8380` 305 KB、`0x14080b800` 164 KB、`0x1408ed8b0` 408 KB）；`table_extra_24` 确证 100,930 行 / 82B stride / diff=0；独立 Frida 启动 `editor.exe` 并安装 9 个 hook | COMP/TEAM 剩余 held 列、`table_extra_24` 字段名及 `comps.dbc` 8 unknown / 8 partial 仍待闭合 | `w3_comp_team/out/comp_team_full_semantics.json` |
| **w4_other73_enums** | 其余 73 张表未具名列 + 38 未具名 4CC + 10 运行时硬枚举 | 22 | **38 个未具名 4CC 全部关联到 176 条 class/property-handler 记录**（`field_handler_deep_join.json` 2.87 MB）；其余 73 张表 **854 / 1,238** 未解析字段获得精确 handler 绑定；确认 `mdbj`/`mdjz`/`mj+c` 的 `0..90` 值域 | 10 个运行时枚举的完整本地化标签与字段最终业务中文名仍待动态抓取 | `w4_other73_enums/out/other73_and_enums_full_semantics.json` |
| **w5_people_hist_lang** | `people_db` + `basic_people_db` + `pl_hist`/`non_pl_hist` + 人物属性 | 26 | 26 个函数 Hex-Rays 反编译；确认 `PPlS` getter 对对象 `+103` 字节 bit 4–6 的枚举转换、`PLag` 读取 `+106` 有符号字节、第四引用 wire/object 对应及 player reader 69B 属性块 | `people_db` 全部变长子段与 `basic_people_db` 剩余 unknown 字节尚未全部闭合 | `w5_people_hist_lang/out/people_full_semantics.json` |
| **w6_summary_special** | `summary.dat` (32 bodies) + `server_db`/`client_db` 23 个特殊成员 | 27 | **精确调和 30,598 B 差额**（W2 与 O2 32 个 body 逐字节一致，差额源于 whole-file vs body-only 统计：tail 16 B + header 36 B + 32×5 B delimiter，typed 差 2,363 B）；**定位 `summary.dat` 精确静态 reader VA `0x140C82870`**（由 `0x140711870` 调用，`DATABASE_SUMMARY` 析构槽 `0x140C86880`） | `summary.dat` 32 bodies 内部 opaque 业务语义与 server 端复合成员部分字段仍 held | `w6_summary_special/out/summary_and_special_semantics.json` |
| **w7_dynamic_l4_oracle** | 全量运行时 4CC/枚举/字符串池/`slot[2]` L4 尖兵 | 0 | 从 `0x140795A90` → `0x140818470` 提取 **1,398 条唯一 name/4CC 映射**（`static_field_registry_from_ida.json`）；定位符号管理器单例 `qword_1420CB170`（map `+0x18`、lock `+0x28`）；确认 `CreateMutexW` 单实例检测机制 | `slot[2]` 多态访问器主动调用、字符串池动态解码与全库运行时枚举 dump 仍待在单实例无冲突窗口下续跑 | `w7_dynamic_l4_oracle/out/l4_runtime_metadata_dump.json` |

## 2. 关键技术排障记录（供后续 `--continue` 续跑直接复用）

1. **IDA 9.4 `idapro` 路径**：本机已完整安装 IDA 9.4，脚本只需 `sys.path.insert(0, r'<ida-root> Professional 9.4\idalib\python')` 即可在私有 `.i64` 副本上直接批量调用 `ida_hexrays.decompile`。
2. **Frida 注入避坑**：
   - 不要使用 `CreateRestrictedToken`（会导致 `VirtualAllocEx ERROR_ACCESS_DENIED (0x5)`）；
   - `editor.exe` 存在单实例互斥锁检查：当本机已有 `editor.exe` 运行时，直接对已加载数据库的进程做只读 `frida.attach(pid)`（`w1`/`w2` 已实测成功抓出上千个真实对象），或等无冲突时用原生 `frida.spawn` 启动并传 `cwd=r"<game-root>\FootballManager27Pre-GameEditor_0.9.58.0"`。

## 3. 机器可读总索引

- 总索引：`<fm27-db>\scratch\w12_full_field_semantics\W12_MASTER_FIELD_SEMANTICS_INDEX.json`
- 汇总脚本：`<fm27-db>\scratch\w12_full_field_semantics\consolidate_w12.py`
- 所有 7 路子代理均保留独立 `--session-dir`（`scratch/w12_full_field_semantics/sessions/<worker>`），可随时用 `pi -p --continue` 沿着各自上下文继续深挖剩余 held 字段！

# CLUB / STADIUM / table_extra_3 字段语义盘点

## 结论与边界

本次产物整合了已有 W6-01 CLUB/STADIUM L3 分析及 EXT-5 `table_extra_3` 的闭合结果。**没有声称完成题目要求的逐字段全语义解析**：现有证据明确仍有 held 项，且 EXT-5 提供的是完整 wire 闭合和语义家族锚点，并非 `table_extra_3` 的逐路径、偏移、类型、双语字段字典。相应信息在 JSON 中以 `held` / `unmapped` 或限制说明保留，不按邻接字段猜测。

用户补充正式单点 L4 授权后，实际尝试了隔离动态运行：通过 `scripts/w3_02_runtime.py` 的受限 token / kill-on-close Job 启动独立 editor 子进程（未传数据库修改重定向），Frida attach 阶段失败：目标拒绝加载 frida-agent 或在注入期间退出。运行器 finally 已清理自启动进程（`process_cleaned_up=true`、`terminated_by_harness=true`）；未观察到任何 hook 事件，故不能称为动态验证，L4 仍为 0。完整捕获在 `frida_capture.json`。未触碰 <game-root> 文件写入，也未操作其他进程。

按要求使用 IDA 9.4 idalib 路径 `<ida-root> Professional 9.4\\idalib\\python`，成功打开本任务副本 `out/ida/fm27_editor_work.i64`，初始化 Hex-Rays，并对来自 held 证据链的 166 个 VA 批量反编译，164 个成功，2 个无可反编译函数/失败状态；清单在 `ida/decompile_manifest.json`，伪 C 在 `ida/decompiled/`。这是一轮新的可复核 L3 产物，但没有仅凭函数体变量/偏移臆测未闭合业务语义。

随后按用户指定原生 `frida.spawn` 流程（设置 cwd 与临时 APPDATA/TEMP/HOME）hook CLUB/STADIUM reader/handler。进程约 0.25 秒内结束/会话 detach；只收到 hooks-ready，无 reader hit；finally 的 `frida.kill(pid)` 成功。之后只读 attach 用户指定 PID 27880，确认 `editor.exe` 基址 `0x140000000`，扫描到 976 个 CLUB vtable 指针候选，ordinal 范围 0–100431；正常 detach，未 kill。此扫描仅捕获对象前 256 字节，不能证明 held 字段值；扩大读取尝试因目标进程 `VirtualAllocEx` access denied 而失败。记录见 `frida_native_capture.json`、`attach_27880_readonly.json`、`live_club_objects_readonly.json`；无数据库重定向、无原盘写入。

## 本轮伪 C 文件复核

用 `scripts/w12_analyze_decompiled.py` 阅读并建立 164 个伪 C 的调用目标、常量及字符串索引（`ida/analysis_index.json`），逐处检查 STADIUM handler `0x140EC95F0`。伪 C 给出可复核 member/property 链：`SplR` → `STADIUM+0x28` u32 日期；`Scpy`/`stadium_capacity` → +0x7c u32；`seat_colour` → +0x88 u32；`expansion_capacity` → +0x8c u32；拼写为 `statdium_covered` 的顶棚属性更新 +0xb6 u16 bit0。证据在 `ida/decompiled/0000000140ec95f0.c`。这批 STADIUM 映射/名称与既有 schema/W6 语义重合或细化，未将其冒充为 10 个剩余 held 列的新突破。CLUB 未具名列、Snft 等也未从本轮静态调用图中获得完整可发布的业务映射。

## CLUB / STADIUM 覆盖率（已有 W6-01）

| 表 | 总列 | 具名前→后 | held 剩余 | 备注 |
|---|---:|---:|---:|---|
| server/3 | 131 | 30→36 | 91 | 4 个已证内部持久字段；10 个 held 含已验证切片 |
| client/3 | 21 | 12→12 | 9 | 4 个 held 含已验证切片 |
| server/21 | 78 | 68→71 | 7 | 2 个 held 含已验证切片 |
| client/21 | 8 | 5→5 | 3 | 1 个 held 含已验证切片 |

W6-01 新增可命名项包括 server/3 `Wrep`（世界声望）、`Ccba`（俱乐部账户余额）、`Calt`（备用球场列表），以及 server/21 `Sowi`（球场所有者）、`Ssds`（球场看台）、`SplR`（上次重铺草皮日期）；精确路径、handler VA、样本见 `club_stadium_full_semantics.json` 的 W6 原始证据数据。

仍 held 的 CLUB/STADIUM 路径及阻塞 VA 逐项保留于 JSON。代表性边界：`TCng` 写入 TEAM_CONTAINER+184 的单字节，但 archive 读取覆盖 +184/+185；`Snft` 精确写字节但公开语义/枚举未证；`SplR` 是实际分派拼写，`Splr` 是 schema 显示别名。不能据这些局部事实推导完整属性域。对任务提及的 `TCrp`、`CccN`、`Cull` 等，没有在所引 W6 证据里形成已确证映射，故不补造解释。

## table_extra_3

EXT-5 报告 `0x1408CCDC0` reader；server 与 client 各 100,432 行，完整逐字段重编码 diff=0。跨 server/client 的 `Cyfn` 对照覆盖 100,432 行。已确认的语义锚点及精确可用范围写入 JSON：`Cyfn` 成立年份；随后 `CLUB+204` u32 业务语义尚未独证；服务端还存在选举、版本化子字段、UEFA 系数历史、贷款及嵌套 CLUB 多态对象。八种实测多态 tag（1/4/5/6/7/9/16/38）及 reader VA、次数、语义均列入 JSON。未出现/未验证类型保持严格失败，不能按 ordinal 扫过。

| 成员 | 行数 | 原始与重建字节 | diff |
|---|---:|---:|---:|
| client/table_extra_3 | 100,432 | 17,205,714 | 0 |
| server/table_extra_3 | 100,432 | 43,356,551 | 0 |

这证明 wire 文法可闭合，不等于所有字段的业务语义、C++ 属性、内存偏移及中英文名称均已得到证实。可用材料没有给出完整逐字段字典，故目标 4 未达成。

## 证据与输出

- CLUB/STADIUM：继承 W6-01 `L3 static + L2 real samples + L1 wire closure`，原报告 L4=0。
- table_extra_3：继承 EXT-5 `L1` 完整重编码闭合、`L2` 样本/跨档对照、`L3` 静态反编译与 Unicorn 行级轨迹；L4=0。
- `club_stadium_full_semantics.json`：保留 W6 详细 held 列/证据，并追加 EXT-5 table_extra_3 闭合指标、语义锚点与明确限制。

**状态：部分完成 / 诚实交付，不满足“全部剩余字段语义彻底解析”。** 后续需获得主调度 L4 动态授权，并取得/制作 table_extra_3 全路径反编译读写映射，才可推进 held 字段与逐字段双语名称闭合。

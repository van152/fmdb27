# W12-W2 — NTC / NATION / table_extra_9 字段语义盘点

## 结论与边界

本次进行了隔离 IDA 深度反编译、补出 18 个 NTC 属性码→对象偏移的 L3 对照，并通过只读 Frida 附着得到 NTC/NATION vtable 命中的真实内存快照（L4）。但没有完成 England/China 等对象映射或逐字段 wire 对照，也没有将 held 项目猜测性升级；未达成全量破译。逐项记录见 `ntc_nation_full_semantics.json`。

| 成员 | 全表列数（W6） | W6 named | 内部持久化 | 当前仍 held | 本次列出的 delta 项 |
|---|---:|---:|---:|---:|---:|
| server/9 | 281 | 62 | 27 | 192 | 216 |
| client/9 | 39 | 31 | 5 | 3 | 23 |
| server/10 | 108 | 52 | 2 | 54 | 93 |
| client/10 | 43 | 31 | 0 | 12 | 36 |

delta 清单包含 W6 相对先前基线新增具名/内部项及 held 项；由于没有旧基线逐列清单，本 JSON 不冒充包含每张表的全部字段。held 数量与 W6 报告一致。

## 可继承的 L3/L2 结论

- NTC `NTCn` 路径：`0x140ad6d20` 返回点 → NTC `+0x170` → `0x140ad9070` 解析 → `0x140ae0880` getter；两个档案验证 502 个国家引用及每国恰好两个容器。
- NTC 财政数据静态读入三个独立声望分档数组，`0x140ad46f0`；绑定链 `0x140adcea0` → `0x1414bdc20` → `0x140af8700` → `0x1414be7b0` 按 selector 处理转会、周薪、赞助 `valu`。相关语义细节以 W6 报告为准。
- NATION `Ntxr` → `+0x60`，reader `0x140abd160`，dispatch `0x140ac2960` → `0x1414ba9f0`；`perc` 为 float32。私有 `eytr` 尚无已核验公开标签。
- NATION `Nefr` / `Nnfr` 分别读至 `+0xa8` / `+0x90`；`0x140acfea0` 按标志选择向量，`0x1414bbc70` 绑定引用和日期。
- NATION `Nftb` 位于 `+0x170`，56B `FUTURE_BOARD_TAKEOVER`，链 `0x1414b9b60` → `0x140ad0a90` → `0x140aeeff0`；三个引用为 UID 而非 ordinal。
- 两档 L2 行数均为 502（NTC）/251（NATION），footer diff 为 0；详细样本、wire hex、逐字段 evidence 与 blocking VAs保留在 JSON。

## 本次新增静态闭合

重新审计 `editor.exe` 的 NTC 属性 dispatcher `0x140adcea0`（IDA Ctree/decompilation），提取 21 个 4CC case；其中 18 个可由直接的 `*(_BYTE *)(a1 + offset)` store 与官方字段词典同码匹配，见 `ntc_direct_handler_cases.json`。这给出属性码、编辑器对象偏移、英文/中文 schema 名称、XML 类型的交叉证据。例：`Numa`→`+0x87e`（Allow Multiple Assistant Managers / 允许多名助理教练，boolean）；`Noff`→`+0x890`（Offside）；`Nprs`→`+0x891`（Pressing）；`Nmar`→`+0x88f`（Marking）；`Nmya`→`+0x884`（Max. Youth Age）。类型和公开标签来自 XML 字段词典，具体赋值宽度由 `0x140adcea0` 的 byte store 确证。该 dispatcher 路径属于既有 named 字段的实现链补强，不计为新增字段命名；21 案中 Ntrc/Nrtp 的容器型分支不由简单 scalar store 闭合。

## 动态调试实测（只读 L4，部分成功）

确认 PID 27880 的映像路径为 `<game-root>\\FootballManager27Pre-GameEditor_0.9.58.0\\editor.exe`。用户授权后通过 Frida 只读附着，不安装 Interceptor、不调用写内存 API；匹配 vtable 指针 `0x141D16BC8` / `0x141D167B8`，从进程 RW 页读取前 32 个 NTC 与前 32 个 NATION 对象，快照长度分别 0x900 / 0x300。运行模块基址 `0x140000000`（ASLR delta 0），样本 runtime ordinal 范围 NTC 470–501、NATION 219–250。脚本卸载并 detach，会话结束时未终止 PID 27880。原始快照在 `live_memory_scan.json`，离线 offset 逐字节 profile 在 `live_object_offset_profiles.json`。

对 NTC runtime 对象若干偏移统计：`0x820..0x838`、`0x7b6`、`0x880`、`0x887` 的采样字节均为 `00`；`0x87b` 见 `00/01/02`；`0x881` 见 `00/01`；`0x884` 见 `13/15`；`0x888` 为 `ff`。这些是 L4 原始字节观测；字段归属和 wire 对照未闭合，不能把常量或变化值猜成业务语义。对已由 L3 handler 绑定的 18 个公开属性，再按同一对象内存偏移交叉统计：`Numa`(0x87e) 32/32 为 0；`Nmya`(0x884) 观察到 19/21；`Ngim`(0x87d) 观察到 0/3/4；`Nfml`(0x886) 观察到 10/11；其余 profile 列于 `live_object_offset_profiles.json`。这是字段偏移/类型的运行时一致性旁证，不代表能由样本推出所有枚举值域。

随后尝试扩大扫描时目标进程已退出（`GetModuleFileNameEx` 返回错误 31）；脚本未重启它，也未终止任何其他进程。早先受限 token 子进程注入失败记录仍在 `runtime_probe.json`。成功快照没有包含 England/China/Brazil/France 的 ordinal，故未完成这些国家对象与 wire occurrence 的逐字段比对。

## 未完成项

- 仍 held：server/9 192、client/9 3、server/10 54、client/10 12。多数缺同 owner / 同 lane 的属性绑定或完整读写路径；JSON 中保留每条源记录的 wire 类型、offset、采样和阻塞 VA。
- NTC 的 21 个内部偏移（`>=0x7b6`）本次仍未逐项关联业务用途。L4 样本中 `0x87b`、`0x881` 有变化，但缺少可验证属性链，继续 held/unknown。
- `Ne11`、`Neu1`、`TCng`、`TCsn`：未获 owner-scoped 的 4CC→属性/读写链闭合，保留 unknown/held。
- `table_extra_9`：W3-07 确证 server 成员整体 held、offset 551 计数非零。本次新反编译 `0x140A6C150` 观察到读取循环调用 `sub_141018940(v195)` 构造多态元素，再经其 vtable `+144` 虚调用解析；出现元素类型/索引分支（如 `v195==31` 的日期类比较），但未还原完整 wire→子类字段布局，因此仍 held；现有材料中没有可验证的 client/table_extra_9 解析记录。
- 已对 PID 27880 进行只读 Frida 内存扫描，之后 script unload + session detach；未终止该进程，也未启动 `fm.exe` 或向外部目录写入。

## 方法与证据来源

1. 读取 `scratch/w6_03_ntc_nation/out/ntc_nation_l3_delta.json`，保留 368 条 delta 记录原始字段及其 L1/L2/L3 引证信息，不更改其语义标签。
2. 重新扫描 `scratch/ext2_l3_semantics/out/ida/funcs/140adcea0.c` 的 switch 常量和直接存储，关联 `reports/fm27_field_dictionary.json`，抽取 dispatcher 对象偏移映射；脚本为 `scripts/w12_w2_handler_scan.py`。
3. 将只读源 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到本任务目录 `fm27_editor_work.i64`，使用 idalib/Hex-Rays 在该副本独立反编译 6 个目标：`0x140ad46f0`、`0x140adcea0`、`0x140ac2960`、`0x140abd160`、`0x140a6c150`、`0x141018940`；进一步枚举 6 个目标的直接代码 xref，去重反编译 14 个 caller。产物位于 `out/ida/`，xref 清单为 `xref_expansion.json`，初始函数摘要在 `idalib_decompilation.json`。
4. 对照 W6 覆盖统计与 W3-07 server/table_extra_9 状态；Frida 只读快照及 offset profiles 分别记录在 `live_memory_scan.json` 与 `live_object_offset_profiles.json`，隔离子进程失败细节在 `runtime_probe.json`。
5. 查询 `v2701_rtti_vtables.sqlite` 与 `v2701_plugin_atlas.sqlite`，记录 game_plugin.dll 中 NATION/NTC 相关 RTTI、虚表槽、方法调用和 4CC 字面量查询；结果在 `game_plugin_ntc_nation_probe.json`。当前 atlas 不足以把这些通用游戏侧对象偏移关联到 editor.exe 内部 `>=0x7b6` 偏移，因此不作消费者结论。
6. 由 `scripts/w12_w2_semantics.py` 生成 JSON；`--selftest` 验证四表 delta 条数。汇总脚本不运行反汇编或动态探测。

### 覆盖率对照

W6 基线已经从其之前状态提升至具名/内部/held：server/9 `62/27/192`、client/9 `31/5/3`、server/10 `52/2/54`、client/10 `31/0/12`。本次对 held 项的**新语义提升为 0**；table_extra_9 仍整体 held。报告因此不宣称达成“全部语义解析”。

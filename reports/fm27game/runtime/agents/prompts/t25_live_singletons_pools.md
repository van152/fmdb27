# 任务：FM27 全量全局单例（MANUAL_SINGLETON）与 224 个活跃对象池实机大地图

## 目标
为整个 FM27 原始逻辑逆向工程建立最完整的**「全局引擎单例 + 活跃对象池」动静对照总地图**：
1. 从 `<fm27game>\runtime\live_t25\rtti_all.txt` 中提取全部 `MANUAL_SINGLETON<*>`、`*MANAGER@@`、`*ENGINE@@`、`*SYSTEM@@` RTTI 类，反查它们在 `game_plugin.dll` 中的全局静态指针 RVA（类似 `TRAINING_MANAGER=0x586BEE8`, `TACTICS_MANAGER=0x586F940`, `RETIREMENT_MANAGER=0x586F870`）。
2. 通过只读实机读取 `fm.exe`（PID 2436，`base=0x7FF9BBE50000`），验证每一个候选全局静态指针在当前存档中是否非空、并读取其首 8 字节 `vtable` 反查 RTTI 类名，建立 100% 实证的**《FM27 活跃引擎管理器全局单例地址表》**（财务、转会、球探、青训、比赛、日程、媒体、奖杯、国家队、AI 主帅、董事会等）。
3. 结合 `<fm27game>\runtime\live_t25\snapshot_t0\pools_live.json` 中 224 个 `used > 0` 的活跃对象池，批量检查每个池首个 chunk 中的实机对象首 8 字节 vtable（如存在虚表），将 224 个活跃对象池与精确 C++ RTTI 类、slot_size、实机对象数、样本 hex 摘要对齐，找出最值得下一波深挖的高价值引擎子系统。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`
- 实机基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\pools_live.json`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁 GB 级全内存 Dump。
- 只读读取 `fm.exe` 时单次小块读取即可，避免并发爆内存。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_live_singletons_pools\out\`
必须产出：
1. `REPORT.md`：完整《FM27 全局单例与活跃对象池实机大地图》+ 下一波高价值逆向目标推荐清单。
2. `live_singletons.json`：实机验证通过的全部全局单例（类名、全局 RVA、实机指针、vtable RVA、核心虚函数列表）。
3. `active_pools_enriched.json`：224 个活跃对象池的实机校验与 RTTI 类对齐表。
4. `DONE.md`：简明交付摘要。

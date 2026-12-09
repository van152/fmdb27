# 任务：FM27 官方内置核武（In-Game Editor）全量 Handler 虚表与原语大普查

## 目标
此前在 `<work-root>\fmrte\fmrte2.0\research\re_official_editor_report.md` 中，通过 `RTTI → CompleteObjectLocator → vtable → *_ACTION_UI_HANDLER_SERVER::vfunc[7]` 与遥测函数 `0x041805F0`，已经极其高效地逆向了 5 个官方核武修改原语。
你的任务是**把全游戏所有官方内置核武 / 编辑器 Action Handler 一次性彻底普查完毕**：
1. 扫描 `<fm27game>\runtime\live_t25\rtti_all.txt`，找出全部 `*_ACTION_UI_HANDLER_SERVER`、`*IN_GAME_EDITOR*`、`*EDITOR*ACTION*` 等 RTTI 类，以及所有调用遥测函数 `0x041805F0` 的函数。
2. 批量解析每一个 Handler 的 `vtable` 和核心执行虚函数（如 `vfunc[7]` 及内部调用的目标 setter/mutator）。
3. 重点反汇编并提取尚未逆向的高价值原语：
   - 球衣颜色 / Kits & Colours 修改原语（定位运行时球队 kit 指针链与颜色字段偏移！）
   - 俱乐部财政 / 预算 / 球场 / 设施 / 声望 / 球迷 / 转会禁令原语
   - 球员状态（体能、锐度、士气、国籍、第二国籍、青训资格、位置熟练度、习惯、关系）修改原语
   - 球队战术熟练度 / 伤病 / 停赛 / 国家队征召原语
4. 编写实机只读验证脚本，对新发现的关键结构体偏移（尤其是球衣颜色、俱乐部设施/财政、球员青训/状态字段）在运行中的 `fm.exe`（PID 2436）上抽样核对。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`
- 已有方法论参考：`<work-root>\fmrte\fmrte2.0\research\re_official_editor_report.md`、`<work-root>\fmrte\fmrte2.0\research\re_rtti_vtable.py`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁 GB 级全内存 Dump。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_all_editor_handlers\out\`
必须产出：
1. `REPORT.md`：全量官方核武 Handler 清单 + 重点新原语的反汇编偏移与伪代码说明。
2. `editor_handlers_catalog.json`：结构化全量 Handler JSON（类名、vtable RVA、核心函数 RVA、涉及字段偏移）。
3. `verify_handlers_live.py` + `verify_result.json`：新偏移的实机只读验证脚本与结果。
4. `DONE.md`：简明交付摘要。

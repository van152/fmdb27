# Track T28-06: FM27 随机人/小牛（Newgen）生成引擎（REGENERATION_MANAGER 0x31546D0 + NEWGEN_PARAMETER）逐行反汇编

你是 FM27 资深逆向工程师。前序 `t25_morale_injury_newgen` 与 `t26_pa_stars_youth_intake_rating` 已精准锚定 FM27 新星生成引擎入口：
- **`REGENERATION_MANAGER`**: vtable **`0x504B6E0`**，核心函数 **`0x31546D0`**（已知使能标志 `0x58791C6`、属性模板偏移 `+0x22C` / `+0x1EC`、15 项位置循环、分配器 `0xC62B0`）
- **相关 RTTI 类**：`NEWGEN_PARAMETER@db`、`PROCESS_NEWGEN_PARAMETER@db`、`STARTING_NEWGEN_PARAMETER`、`REGENERATION_YOUTH_INTAKE_NEWS`

本任务目标：**结合静态反汇编（`game_plugin.dll` Steam build 26797085）与实机只读内存（`fm.exe` PID 2436，32,881 名球员）**，深入还原 FM27 **随机人（Newgen / 青训小牛）的完整生成逻辑**：

## 核心任务清单
1. **逐行反汇编 `REGENERATION_MANAGER` (`0x504B6E0`) 全部虚函数与 `0x31546D0`**：
   - 还原青训产出（Youth Intake）的触发日期/月份判定、俱乐部单次青训产出人数范围、以及决定新星 **PA 上限与初始 CA** 的加权输入（国家 `YOUTH_RATING`、俱乐部青训设施/招募/青训教练等级、俱乐部声望、HoYD 职员影响）。
   - 还原新星初始属性分配机制（`+0x22C` / `+0x1EC` 15 项位置模板如何生成技术/精神/身体初始属性、如何与 `0x017590D0` CA 求解器对齐、以及双脚/身高/体重/性格生成常量）。
2. **定位 `NEWGEN_PARAMETER@db` 对象池与实机数据**：
   - 从 `active_pools_enriched.json` 与 `rtti_all.txt` 定位 `NEWGEN_PARAMETER` 相关池/vtable，提取国家青训参数字段偏移。
3. **实机只读采样验证 15–18 岁年轻球员（Newgen 群体）分布**：
   - 编写 `verify_newgen_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 的 32,881 名球员中筛选所有 15–18 岁年轻球员（及高 PA≥150 妖人），统计 CA/PA 分布、性格（`+0x2F8`）分布、验证 `REGENERATION_MANAGER` vtable 与 `0x31546D0` 入口/常量字节，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存（只用 `t25_re_toolkit.py` 定点反汇编目标函数！）。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_newgen_generation_0x31546d0_decomp\out\`）
1. `REPORT.md`
2. `newgen_generation_catalog.json`
3. `verify_newgen_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。

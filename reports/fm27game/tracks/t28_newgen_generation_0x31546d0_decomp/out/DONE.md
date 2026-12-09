# T28-06 完成摘要 — FM27 随机人/小牛（Newgen）生成引擎逆向与实机核验

**状态**：✅ 全部 5 个交付物已落盘，实机只读验证 **20/20 全部通过**。

## 交付物（`tracks/t28_newgen_generation_0x31546d0_decomp/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 全量逆向报告：vtable/RTTI 锚点、0x31546D0 逐段还原（触发月份、15 位置循环、+0x22C/+0x1EC 模板、分配器 0xC62B0、池续容）、子函数 0x3156E40/0x1407E30/0x1407F20/0x3181640、对象池、球员字段布局、观测公式、实机结果、差异与未解边界、安全合规 |
| `newgen_generation_catalog.json` | ✅ | 结构化目录：模块身份、RTTI、vtable（0x504B6E0/0x504B6F8/0x504B728）、函数表、全局变量、对象池、初值常量、球员偏移、公式、UNLOCATED 项、实机验证摘要 |
| `verify_newgen_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读（无调试器/断点/写内存/全量dump） |
| `verify_result.json` | ✅ | 实机核验输出：`all_pass=true`，`live_available=true`，20/20 |
| `DONE.md` | ✅ | 本文件 |

辅助反汇编产物（同目录）：`disasm_31546D0.txt`、`disasm_3156E40.txt`、`disasm_1407E30.txt`、`disasm_3181640.txt`。

## 核心确认发现（带反汇编 + 实机双重证据）

1. **REGENERATION_MANAGER 类锚点**：RTTI `.?AVREGENERATION_MANAGER@@` 定位三张 vtable：`0x504B6E0`（主，vfunc[0]=0x3181640）、`0x504B6F8`（vfunc[1]=**0x31546D0** 核心入口）、`0x504B728`。
2. **0x31546D0**（size 0x3A2）逐段还原：
   - 使能标志 `0x58791C6 == 1`（实机 0x01 ✓）、第二标志 `0x58791CF == 1`（实机 0x01 ✓）、参数块 4CC `0x4754494D` @ +0x20。
   - 产生日期/月份判定：年内天数 `0x58268E0 & 0x1FF != 0`，年份 `0x58268E2`（实机 2027），乘法逆元日期换算后 **月份 == 7（7 月）** 方触发。
   - 源数组走访（`0x587B818 +0x80` beg/end），每对象经 `0x1407F20` 模板校验（+0x1EC/+0x22C 千分比模板，上界 0x3D091=250001，跨度 0x61A8=25000）。
   - **分配器 0xC62B0 申请 0xF 字节**，NEWGEN_PARAMETER 对象头常量 `+0x00=0x0E16221A02141010`、`+0x08=0x3C30400A`、`+0x0C=0x583A`、`+0x0E=0x56`。
   - **15 项位置循环**（`cmp rbx, 0xF`），位点解码 `0x1407E30`（跳转表 0x4E4E9CC），单位置生成次数 `count[pos] = u32[+0x22C+pos*4] - u32[+0x1EC+pos*4]`，属性生成委托 `0x3156E40` 调用 count 次。
   - 池续容：单件 `0x586B5B8` 池剩余 `>= 0x79` 字节，拷贝 0x78 字节，标志 `+0x48/+0x61`，调用 `0x5B80` 终结。
3. **对象池**：`NEWGEN_PARAMETER@db` RVA `0x588D080`，slot 16，实机 used 8,997；`NEWGEN_TEMPLATE` RVA `0x588CFD0`，slot 296，used 560。
4. **球员布局**（实机样本双重确认）：CA `0x264`、PA `0x266`、DOB `0x310`（packed）、性格 `0x2F8`（u8 0..20）、team_ptr `0x130`。

## 实机验证结果（PID 2436，只读，20/20）

- 模块基址 `0x7FF9BBE50000`，size `0x1849A000`；标志与日期均匹配（2027-d305）。
- `0x31546D0` 7 处关键站点字节与反汇编完全一致；`call rel32` 站点存在（实机目标 `0xFA2F1BC6` vs 磁盘文件 `0xC62B0`，已记录为文件–内存 delta）。
- 球员数组 32,881 名全量只读扫描全部可读；**15–18 岁 Newgen 群体 9,133 名**（15:544 / 16:3931 / 17:3315 / 18:1343）；CA [1,151] avg 54.84；PA [1,189] avg 87.32；PA≥150 妖人 263 名；负潜 PA 0；CA>PA 异常 0；性格分布 1..20 全覆盖。
- NEWGEN_PARAMETER 池 slot 16 / used 8,997 与反汇分配大小一致。

## 未解边界（已如实标注，未臆测）

- CA 求解器 `0x017590D0`：game_plugin.dll 无直接 xref，极可能在 GameAssembly/IL2CPP 层（UNLOCATED）。
- 双脚/身高/体重/性格生成常量：不在 0x31546D0 指令中；0x3156E40（0x2C70 字节）未在本轨迹逐行展开（UNLOCATED）。
- 负潜档位表：数据段未命中（与 t26 结论一致）；存档无负值 PA。
- REGEN 单件 vtable（`0xAFD2D96F80`）位于 plugin 映像外，列为跟踪项。

## 安全合规

✅ 未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未做全进程 dump、未做全 .text 反汇编。  
✅ 静态分析仅只读 mmap 定点反汇编；实机读取经 t25_live_broker.py（PROCESS_VM_READ|PROCESS_QUERY_INFORMATION、单通道文件锁、6 GB 空闲内存看门狗）。  
✅ 所有 RVA/常量/偏移来自真实反汇编指令与实机只读核验；推断内容标注为观测操作，未编造公式。
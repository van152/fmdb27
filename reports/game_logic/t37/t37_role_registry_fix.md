# T37-07 角色注册表修复审计

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 结论
前序 `t28_live_role_registry_539_dump` 的“539-entry 全量 dump”实现存在根本性边界解释错误。原验证输出中实际 **1 FAIL + 1 WARN**（不是两个 FAIL）：`live_good_threshold_95` 失败、`live_catalog_crosscheck_20plus` 仅 WARN。两者都来自错误地把 registry 视为 `u64*` 指针数组，并进一步把 `role_id` 字符串标签与 `u32` 作比较。

本轨修正了计数/读取模型，并对原 live 输出作了可复核的静态重算；但当前环境没有目标 `fm.exe`，broker 未能定位 `game_plugin.dll`，无法重新读取原始 record 或属性表。因此**不宣称完成 539 项角色映射/数值权重闭环，不宣称实机复测通过**。`verify_result.json` 按 fail-closed 如实标记 `all_pass=false`。

## 根因与反汇编证据

1. `game_plugin.dll` RVA `0xF38470` 二分查找函数：
   - `0xF384C3` 从 `[0x587ED60]` 取 end，`0xF384CA` 从 `[0x587ED58]` 取 begin。
   - `0xF384D4` 求 `end-begin`，`0xF384E0` 右移 3，随后 `0xF384E4` 乘 magic `0x2e8ba2e8ba2e8ba3`，换算记录数（等效于除以 0x58）。
   - `0xF3850F` 明确 `imul r9, rdx, 0x58`，`0xF38513` 比较 `[begin + index*0x58]` 与查找 key。
   - 因此 bounds 是连续 `0x58` byte records 的 `[begin,end)`，**不是** u64 指针数组。正确数目是 `(end-begin)/0x58`。
2. 前序实机结果记录的 bounds 长度为 `0x7E8 = 2024`：按 stride `0x58` 正确算得 **23 records**；错误地除以 8 得 253，正好产生旧结果中的 253 个“指针”。旧验证随后把这些 record 内部 qword 当地址重复读取，因此其字段解析、`+0x2C=95` 检查都没有语义效力。
3. `0xF38330`（callers）`0xF3836C/0xF38385/0xF3839E` 分别调用查找函数，后续按 lookup 返回值处理；这与键查找连续定长项相符。当前已追踪深度为 caller→lookup；更深的实际适配度消费者及其字段读写仍**未闭环**。

## 两个旧异常为何出现

- `live_good_threshold_95` FAIL：旧脚本将内存读取错位，解析的 `+0x2C` 浮点数包括 `8.946368e8` 及极大数值。它们是错误地址/错误 record 的字节，不可用来反驳或验证 95 常量。95 来源仍仅是已记录的 JSB 常量，不可声称 registry 字段 `+0x2C` 与之相同。
- `live_catalog_crosscheck_20plus` WARN：旧脚本先错误地只检查伪造的前 200 个指针记录；且 catalog 的 `role_id` 是字符串（如 `goalkeeper`），不能直接与读取的 `u32` ID 比较。正确验证需恢复本机 ID/哈希到 catalog 标识映射后比较。

此外，539 作为当前 registry count 没有成立证据：本次可重算的那次实机快照是 23。可能存在版本/上下文/注册阶段差异，但缺少第二份原始 bounds 快照，故**未闭环**；不能把 23 直接推广为所有运行态的恒定数量。

## 属性权重/位置适配状态

T28 catalog 仅列出 26 个代表性角色的 key/preferable 属性索引及位置 mask；它不是 539 项 dump，也不含 per-role 数值权重。前序报告声称 `+0x20/+0x24/+0x28/+0x30` 的字段语义，当前没有有效的正确地址 live 样本或消费函数反汇编支撑，故本轨将其全部视为**待证假设**。`GOOD=95` 也只保留为 JSB 常量证据，不据此推导角色评分阈值实现。

原始公式没有闭环：没有可确认的权重向量、归一化、舍入/截断规则、位置系数或 native score consumer。禁止用猜测公式替代。当前 `reimpl_role_registry.py` 是边界/record 切分工具，不是 suitability 公式模拟器。

## 验证及限制

- 已执行精确反汇编：`0xF38470`、`0xF38330`；证据 RVA 见上。
- 旧 live 输出可独立复算：长度 2024、stride 0x58 得 23；stride 8 得旧错误的 253。
- 本环境的只读 broker 查询无法定位 `game_plugin.dll`。未做任何调试器、内存写入、全进程 dump 或存档写操作。
- 实机样本数、误差 MAE/最大误差/命中率：**不可得**（没有合法原始输入/目标输出）。没有伪造 5000 样本回测。
- 未能确认完整注册表规模、所有职责/角色映射、位置适配规则、数值权重；`verify_result.json` 保持 `all_pass=false`。

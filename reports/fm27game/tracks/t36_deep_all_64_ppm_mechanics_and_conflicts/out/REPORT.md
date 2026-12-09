# T36-03 — PPM 引擎定点反汇编补充报告

## 状态

已按要求直接使用 `scripts/t25_re_toolkit.py`、其 `PluginToolkit` Capstone API 和二进制 `game_plugin.dll` 做定点扫描/反汇编，搜索现存 `rtti_all.txt`，解析多个相关 RTTI vtable，并从 `.rdata` 提取一张 PPM 相关 40 项规则表。**仍未闭合全部 64 个动作的比赛消费点/权重和训练学习、遗忘成功率公式**，故不是完整 1:1 引擎复刻，验证总体仍为 `all_pass=false`。

## 静态分析方法和直接结果

- 文件：`<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll`；image size `0x1849A000`。
- 没有全 `.text` 反汇编。`scan_ppm_static.py` 对 `.xtext` mmap 搜索立即数 `48 03 00 00`，将候选地址映射到 PE `.pdata` 函数边界，再只解码候选函数；排除 `rsp/rbp` 栈帧偏移后保存精确位移 `0x348` 的 operand 指令。计得 888 个候选 pdata 函数、1,529,365 条候选函数内指令、1,160 条非栈 `disp=0x348` operand 命中。它们包含大量 `call [reg+0x348]` vtable 调度和其他结构字段，**不能把全体命中等同于 PPM 字段读取**；没有找到直接 `bt [reg+0x348]` 形式。原始候选明细在 `ppm_static_evidence.json`。
- `rtti_all.txt` 直接命中 13 个含 `PREFERRED_MOVE`/`PLAYER_TRAIT`/`PPM` 名称的类。主要 RTTI/vtable：
  - `OWN_PLAYER_LEARN_PPM`: type descriptor `0x582A230`, vtable `0x4E74D48`, slots `0x15F4580`, `0x3E2C270`。
  - `OWN_PLAYER_UNLEARN_PPM`: descriptor `0x582A2A0`, vtable `0x4E74E18`, slots `0x15F45B0`, `0x3E2C390`。
  - `PLAYER_PREFERRED_MOVE_FILTER_RULE`: descriptor `0x58668A0`, vtable `0x52005A8`。
  - `PLAYER_TRAINING_PREFERRED_MOVE_ACTION`: descriptor `0x5822650`, vtable `0x4E2EF28`。
  - `IS_PLAYER_DOING_PPM_TRAINING`: descriptor `0x582B210`, vtable `0x4E76EE8`。
  - `MATCHES_PPM_FEEDBACK_REASON_RULE`: descriptor `0x5832110`, vtable `0x4E83B58`。

## 反汇编证据：learn/unlearn rule gate

### `OWN_PLAYER_LEARN_PPM` vfunc `0x03E2C270` (`0x3E2C270..0x3E2C38B`)

直接读取候选动作对象 `r8 + 0x74` 为 byte ID，并构造 `1 << id`（`0x3E2C2E3–0x3E2C2FB`）。另从 resolved object 的 `+0xA0` 取 u64 mask（`0x3E2C2FF–0x3E2C307`），相同位命中会跳至返回码 1（`test rdx,rcx` @ `0x3E2C312`）。随后遍历 `0x4F1BD50` 的 16-byte 记录，用 `test`/取反 mask 条件检查两个 qword。遍历终止时调用 `0x01660E00`，比较返回值 `0xFC18`，返回码为 1 或 2（`0x3E2C361–0x3E2C389`）。

调用链静态可见：`0x3E2C270 → 0x00B8FD20 → 0x04C35160`（查找/解析记录）；终止路径 `→ 0x01660E00`。机器码证明这是 learn action 的规则/状态 gate，但未从 caller 证实返回码 1/2 在上层对应“通过/拒绝”的哪种语义，故不伪造布尔含义。

### `OWN_PLAYER_UNLEARN_PPM` vfunc `0x03E2C390` (`0x3E2C390..0x3E2C444`)

同样读取 `+0x74` ID 并生成 one-hot mask，再与 resolved object `+0xA0` mask 做 AND (`0x3E2C403–0x3E2C429`)；依据 AND 是否等于 1，组装返回码 1 或 2 (`0x3E2C429–0x3E2C434`)。它的机器码当前只支持此 gate 结构，不含年龄/人格/教练概率公式。

### `.rdata` 规则数据 `0x04F1BD50`

由 `0x3E2C270` 和 `0x01659FA0` RIP-relative 引用。以 16-byte stride 解析为 **40 条非零记录**，terminator 是后续记录第二个 qword 为 0。每条保存两个 u64 mask；表和逐条掩码位在 `ppm_static_evidence.json` 与 `reimpl_ppm_64_engine.py`。记录含 bit 63（如 mask `0x8000000000000000`），进一步说明之前的“63 活跃/61、62 未用”旧描述不能当定论。

这张表确实是被 PPM/训练相关代码消费的静态规则数据，但相邻记录和 16-byte 遍历方式与其用户语义（互斥、组合 gate 或合法性过滤）的完全映射尚未通过上层 caller/游戏行为闭合。因此当前以原始 mask pair 原样记录，**不声称它是完整 mutex matrix**。

## PPM 位图 `+0x348` 搜索的注意点

直接位移扫描同时命中数据对象、局部对象和 vtable 虚调用。例如 `0x0165A113: call qword ptr [rdx+0x348]` 是通过对象 vtable 的 slot `+0x348` 调用，不是对球员 `player+0x348` PPM u64 的 load。把这种命中说成 PPM consumer 是错误的。静态扫描数据提供候选入口；仍需对每一项追踪对象类型和 caller，才能把动作位与比赛决策效果建立因果对应。

## 自动生成/随机路径证据，不等于训练成功率

较大的 `0x01659FA0` 函数反复读取对象派生的 `+0xA0` u64 mask，访问相同表 `0x4F1BD50`，并含 PRNG state 更新乘数 `0x5851F42D4C957F2D`；不同分支比较随机输出阈值（例如 `0x0165A36B cmp r8d,0xDA740D`）。此处确有概率门和将单 bit OR 入 `+0xA0` 的分支（示例 `0x0165A325`、`0x0165A3EB`），但目前没有 caller/符号证据证明它就是玩家训练“学习 PPM”的成功概率；不把这些阈值误称为年龄/Professionalism/Adaptability/教练系数公式。

## 实机核验与交付

`verify_ppm_64.py` 已在原有 32,886 条只读快照上运行，并新增检查：静态 table 40 条与 Python 常量一致、RTTI learn/unlearn/action 类存在。旧实时样本仍显示 bit12+bit13 共现 11 次，`verify_result.json` 总体 `all_pass=false`（静态结构检查通过、旧 mutex 假设被推翻、完整 64 项/学习公式尚未证明）。直接静态扫描可复现：

```powershell
python tracks/t36_deep_all_64_ppm_mechanics_and_conflicts/out/scan_ppm_static.py
python tracks/t36_deep_all_64_ppm_mechanics_and_conflicts/out/verify_ppm_64.py
```

## 未完成项目

1. 不能依据当前静态扫描将 1,160 个 `+0x348` 位移 hit 全归类为 PPM，更未闭合所有比赛传球/射门/盘带/跑位/防守/定位球/门将消费点及 weight delta。
2. 40 条 mask-pair 表已原样提取，完整上层语义与完整 mutex matrix 尚未确定。
3. 已锁定 learn/unlearn rule-gate vfunc，不等于得到了训练学习/遗忘成功率；年龄、Professionalism、Adaptability、教练沟通影响公式未解析。
4. 仍缺独立语义验证：32,886 的 array count 与前序报告 32,881 不同；之前的 `(12,13)` mutex claim 被 11 个 live mask 共现否定。

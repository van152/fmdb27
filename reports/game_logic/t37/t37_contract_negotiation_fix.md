# T37 合同/经纪人谈判修复报告（阶段性）

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 状态
**未闭环，`all_pass=false`。** 本轮以现有 T26/T29/T35 证据为起点，查明 T26 现场验证 `overall_ok=False` 的直接失败原因，并验证是否能够在当前执行环境复测。未将旧样本或不完整子公式冒充成完整谈判还原。

## T26 失败原因
`tracks/t26_contract_agent_negotiation/out/verify_result.json` 中失败项不是工资常量：

- `AGENT_MANAGER`、`CONTRACT_MANAGER` 的实读 vtable RVA 分别为 `0x7D8C6C0`、`0x7E84A88`，与静态/旧样本所记 `0x4DFC6C0`、`0x4EF4A88` 不同（差值均为 `0x29000000`）。
- 两个池头 slot size 符合（合同 200、经纪人 224），但 `samples=[]`、`sample_count=0`；工资分布和经纪人采样都为 0。
- 工资常数 `RVA 0x4C5D400 = cd cc 8c 3f = float32(1.1)` 通过，静态 xref 汇总也通过。

这表明 T26 验证脚本把旧模块基址/RVA 预期或旧池 chunk 解释与该次运行时映像混用，造成 vtable 校验失败和后续空采样；并非 1.1 常数错误。仅凭现存 JSON，无法区分模块版本/重定位差异、脚本映射假设错误或该进程生命周期问题。T35 另一历史进程的旧记录 vtable 匹配，不能用来覆盖 T26 失败事实。

## 已证实的逻辑片段及边界
- `0x2413CA0`：反汇编片段明确 float32 `cvtsi2ss -> mulss [0x4C5D400] -> cvttss2si`，续约工资候选按 float32 的 1.1 倍向零截断；不能证明这就是全部球员工资要求/谈判规则。
- `0x24136A0`：有 `base * factor` 的组件计算及 `0x1DCD6500` 上限分支，但资格选择、因子来源、条款更新路径未闭环。
- `contract+0x68` 条款向量格式和真实谈判接受/拒绝、签字费、解约金、经纪人佣金支付/报价公式均未由已有证据闭环。T29 的 kind→名称仍为 `UNCONFIRMED`；T35 明确未还原报价状态机。

## 本轨道新增静态追踪
定点 mmap 反汇编（DLL build 26797085）：

- `0x24136A0`（函数范围 `0x24136A0..0x2413AB2`）调用属性 getter `0x119BC70`、上下文/映射 helper `0x18AFAD0`，并对合同条目向量做 kind 去重/覆盖；`0x24137BE..0x24137D5` 才是 `signed wage * factor` 后与 30,000,000 比较选小值。factor 由 `0x119BC70` + 间接属性 getter 取得，组件/eligibility 依赖周围状态，不能等同工资要求通式。
- `0x2413CA0` (`0x2413CA0..0x2413EE8`) 先写 `contract+0x20=edx` 并调用 `0x24136A0`；1.1 倍候选仅在 `r8b` flag 非零时使用，否则 `cmove` 保留原值。随后处理向量中 kind `0x13` 和 `0x0D` 的条目、日期及下游更新，故只实现机器级候选片段。
- `0xDBB790` (`0xDBB790..0xDBE297`) 起始调用 `0x1AD84E0`；该函数读取合同提案字段，循环最多 `0x3C` 项，调用 `0x1AD8BE0`（kind 1–11 的相对跳表）及 `0x1D53250`（逐字段条件/状态检查），并继续经过虚函数 `vtable+0x70` 和 `0xCACBE0` 等 helper。上述链路证明该段为结构/状态验证而非简单独立阈值；关键 native 输入的语义、最终 accept 位赋值条件尚未闭环。未找到有证据支持的佣金/签字费/解约金完整金额公式。

`reimpl_contract_negotiation.py` 仅复刻两段可核对的算术片段。`verify_contract_negotiation.py` 的 5000 项是合成数值向量，检查 float32 运算重现性，并非游戏合同样本，也不产生相对 native 输出误差。

## 当前验证障碍
执行环境为 Linux (`os.name=nt` false)，而 `scripts/t25_live_broker.py` 使用 Windows `ctypes.windll`、Win32 ProcessMemory，只读实机接口无法从本环境调用。当前可 mmap 本地 DLL 做离线定点反汇编，但无法在此会话重新连接 fm.exe、刷新模块基址或采集新的实机原生输出。因此本轨道不声称完成实机回测或 5000 样本误差分析。

## 后续仍需完成
需在 Windows 实机用 broker 自动发现目标进程和模块基址，确认 PE build identity 后，重新计算 singleton vtable RVA（以本次模块基址为准），验证池 chunk/slot 迭代并恢复样本；随后追完 `0x24136A0`/`0x2413CA0`、报价判定入口及其 3–5 层 callee，才能对工资要求、签字费、解约金、经纪人佣金以及接受/拒绝规则做原生输出回测。缺少的链路/数值均保持未实现。

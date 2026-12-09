# T35-03 转会市场与合同经济：定点反汇编、参考实现与验证边界

## 状态摘要
已基于仓库现存成果，重新定点反汇编 `0xDBB790`、`0x24136A0`、`0x2413CA0`、`0xA16A0E` 和其已知 helper，扩充 64 项条件类型跳转目录，落盘可运行的边界化 Python 参考实现。随后通过只读 broker 对正在运行的 PID 29412 补做现场抽样：build `26797085`、module base `0x7ff9bede0000`；读取 5,000 名球员、4,601 份唯一合同与 14,265 条条款，AGENT pool 335/335 样本 vtable 一致，合同/转会管理器单件 vtable 也匹配。`verify_result.json` 的 7 项**现场结构/有限算术检查**均通过（`all_pass=true`）。

**这不代表完整 1:1 引擎已完成**：报价/谈判状态机、patience/加盟意愿函数和全部商业条款支付/估值语义仍未还原；现场检查是只读布局/样本一致性验证，不是原生引擎输出精度回测。`summary.task_complete_1_to_1=false` 对此明确标注。

## 二进制与证据出处
目标 build 为仓库既有证据中的 FM27 Steam build `26797085`。读取本地 DLL 使用 `scripts/t25_re_toolkit.py disasm RVA --max N` 定点扫描；历史只读运行时结果在 `tracks/t26_contract_agent_negotiation/out/`、`tracks/t27_loan_transfer_offer_ai_engine/out/`、`tracks/t29_contract_clauses_28_kinds_0xa159b0_decode/out/`。历史运行时样本是旧报告记录，不代表本次 PID 29412 实测。

## 关键静态结果

### 工资/合同组件（RVA `0x24136A0`、`0x2413CA0`）
- `0x24136A0` 中 `0x24137C0-0x24137D5` 与 `0x24138CE-0x24138E3` 两路对 signed 乘积使用 `0x1DCD6500` 上限并选择较小值。它不是单纯“输入周薪 clamp”：函数还选择组件、去重/更新 `contract+0x68` 向量并调用其它 getter/helper。
- `0x2413CA0` 的 `0x2413CC2-0x2413CDD` 明确执行 `cvtsi2ss`、`mulss [0x4C5D400]`、`cvttss2si`。常量 `0x3F8CCCCD` 为 float32 1.1；整数结果应按 float32 乘法、向零截断模拟。函数随后处理已有条目、候选门槛及日期/条款结构，故不能把完整续约谈判简化为该乘法。
- 旧静态/实机报告识别 `FULL_CONTRACT+0x20` 和组件/工资相关字段，但资格规则、乘数来源需要继续完整追调用链。

### 合同条目与 64 路条件类型分派
- 条目向量位于 `contract+0x68`。PID 29412 当前进程中 raw 8B 记录按 host little-endian 解码为 `u32 amount @+0`、`u16 condition @+4`、`u16 kind @+6`；哨兵 `amount=0xffffffff`、`condition=0xffff`。现场例子 `67 02 00 00 ff ff 20 00` 解为 `(615, 65535, 32)`。
- 反汇编 `rol ax,8` 是序列化/构造条件 payload 时的字节交换，不应应用于 `contract+0x68` 的 live 原生内存向量。此处纠正了此前将序列化字序套到内存记录的歧义；`Clause.from_record()` 现按 little-endian 解码。
- `0xA16A0E` 构造跳表基址 RVA `0x04DDBF40`，用有符号相对 32-bit 偏移间接分派。目录列全 64 个目标 RVA。
- `0xA16A1E..0xA16AEE`（索引 0–13 的实际目标）产生固定或条件依赖的标签，例如 `0x1F61`、`0x1F41`、`0x1FE2`、`0x2346`、`0x1FE3`、`0x21EA`、`0x2389`、`0x2122`、`0x23D6`；具体动态码见 `transfer_economy_catalog.json`。共同块 `0xA16AF2` 将字段组装后调用 `0x009FE120`。
- 此跳表是 condition/type 编码分发证据，不能据此推导为 64 种商业合同条款的名称/结算表。索引 14、17、21、63 有特殊目标，其余大多共享默认处理器 `0xA1B690`。商业 kind → 名称/触发/支付金额仍未证明。
- 旧轨道的实机条款样本共 3,894 entries / 1,029 contracts，见 `clauses_28_kinds_catalog.json`。30 个观察到的 raw 值都有频次与金额分类，但名称均 `UNCONFIRMED`；样本只涵盖观察值，不能声称全 64 种皆在合同中出现。

### 报价 AI（`TRANSFER_MANAGER::vfunc[3]`, `0xDBB790`）
- 当前定点反汇编确认入口调用 `0x1AD84E0`，其 false 返回进入 `0xDBB8BF` 拒绝返回；读取报价/候选数据通过虚调用，检查对象状态；之后会对最多 60 项序列遍历/扩容收集。
- `0x1AD84E0` 可见进一步检查候选项并下探 `0x1AD8BE0`、`0x1D53250` 及虚函数（`[vtable+0x70]`），但本次没有穷尽其判断谓词和后续目标函数语义，因此不会把它重命名成已知游戏规则。
- 尾部 `0xDBE281-0xDBE28C`：`test sil,sil; je reject; mov al,1`，能证明最终布尔返回编码，不能证明每个分支如何设置 `sil`。
- 已知调用者附近有类别字段读写、临时 vector 插入与上限 60。每条条款的让步步长、议价锚点、报价折现、最终接受条件和谈判轮次仍缺少精确模型。

### 经纪人/加盟意愿
旧报告定位 `AGENT` pool RVA `0x587F430`、slot size 224、8 字节字段 `AGENT+0x48`（历史实机观测），但性格 8 字节各分量的语义、Patience 消耗/破裂阈值及加盟意愿评分输入/权重没有可用的闭合调用链。实现只暴露原始字段，不做评分。

## 引擎实现与诚实边界
`reimpl_transfer_economy.py` 提供：
- 条款 8 字节 live memory record 的解析/编码与哨兵读取；原生结构按 little-endian。序列化 payload 的字节交换另行说明，不混同于对象内存布局。
- `renewal_wage()` 复刻 1.1f 的 float32 conversion/multiplication/truncation 三步。
- `capped_component()` 复刻已观察到的非负乘积上限选择；不是完整 `0x24136A0` 实现。
- 报价接受/拒绝和条款结算函数通过 `NotImplementedError` fail-closed，避免伪造 1:1。

## PID 29412 现场验证
脚本 `verify_transfer_economy_live.py` 使用 `t25_live_broker.connect_fm(29412)`，只读权限和 broker 全局文件锁；未写入游戏进程。

结果（`verify_result.json`）：PID 29412 / build 26797085 / base `0x7ff9bede0000`；transfer/contract manager 单件 vtable 均匹配；AGENT pool `used=335, slot=224` 且 335/335 vtable 一致；续约常量 RVA `0x4C5D400` raw=`cdcc8c3f`；在球员数组 32,881 名中均匀抽 5,000，全部可读，得到 4,601 个唯一合同及 14,265 条条目，坏向量/条目=0，kind 均在 0..63。实际发现空合同的 vector 合法表示为 `(0,0,0)`，已将其作为无条款空向量处理。

**7/7 smoke/regression checks PASS，故该验证文件 `all_pass=true`。** 这个字段表示脚本列出的现场结构/已知子公式检查通过，不等于整个 1:1 目标完成；`summary.task_complete_1_to_1=false`。

离线脚本 `verify_transfer_economy.py` 另做 5,000 个确定性合成条款记录 round-trip；结果写 `verify_synthetic_result.json`，避免覆盖 PID 现场结果。离线测试不是游戏样本。

## 仍需完成的真实逆向工作
1. 确认 PID 29412 当前存在、module base/build 对应后，通过既有只读 broker 读取合同与经纪人池；不得照搬历史 PID 2436 结果。
2. 沿 `0xDBB790 → 0x1AD84E0 → 0x1AD8BE0/0x1D53250/vfunc` 与所有设置 `sil` 的块追踪至少 3–5 层 callee，恢复输入结构、阈值、状态转移和随机/日期影响。
3. 从 `0x24136A0/0x2413CA0` 的调用者及子函数追出全部组件来源、kind 比较、赔率/比例计算及数值范围；区分周薪、签字费、奖金、解约金。
4. 以运行时结构与下游消费者为线索，把合同 raw kind 与 64 路 condition-code 表分开映射，逐一证实条款触发条件、付款/兑现规则、AI 折算，不从显示标签猜公式。
5. 找到 patience/加盟意愿真实函数和数据字段；形成可执行多轮状态机。
6. 对至少 5,000 个实机样本保存验证数据、误差指标；两轮针对离群值的独立纠偏后才可更新完成状态。

## 交付物
- `reimpl_transfer_economy.py`
- `transfer_economy_catalog.json`
- `verify_transfer_economy.py`
- `verify_result.json`
- `REPORT.md`
- `DONE.md`

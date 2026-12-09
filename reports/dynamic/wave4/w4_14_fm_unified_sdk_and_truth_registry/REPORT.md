# W4-14｜统一真值 SDK 与总账交付（范围受限版）

## 结论与证据纪律

本目录已落盘一套可导入的 `fm_truth_sdk` 原型、证据登记表及回归脚本。`verification.json` 中 `all_pass: true` 表示**本次脚本列出的 6 项 smoke/artifact 检查通过**，不表示任务书中的全功能 SDK 已完成。为遵守 fail-closed，本报告不声称完成未验证的 FM24 引擎比对、完整 T01–T37 总账、全部 OI 常量或完整 0x3C8 球员结构。未完成项列在“缺口”中。

证据层级沿用 `[L4-真机动态实锤]`、`[L3-静态反汇编确认]`、`[已证伪旧结论]`、`[待进一步动态验证]`。本轮只处理仓库内已存在的报告、代码和快照，不读取或修改二进制保护区段，也未触碰其他轨道输出。

## 输出文件

- `fm_truth_sdk/ca_engine.py`：原样复用 Wave2 已验证 FM27 CA 引擎；不得视为本轮重新验证二进制的证明。
- `fm_truth_sdk/contract_parser.py`：复用 W1-05 的 200B 合同解析及合同算术实现；保留其既有 numpy 导入和根目录常量。它不是独立脱离仓库目录的可移植安装包。
- `fm_truth_sdk/scouting_stars.py`：复用 W1-06 分支函数，UI 星级呈现仍按原模块标记 unresolved。
- `fm_truth_sdk/match_oi_momentum.py`：动量方程、所观察 PCG 型状态更新、QME 属性桶辅助函数；不声称涵盖所有 RNG 消费点。
- `fm_truth_sdk/player_struct.py`：实现指定 0x3C8 长度检查及 9 个 signed accumulator / +0x234 raw u32 的分离；其余字段不猜测。
- `fm_truth_sdk/finance_medical.py`：仅保留已有限验证的医疗数学碎片、club+0x18 原始指针读取；没有跨进程解引用或 ROI 全公式。
- `truth_registry.json`：记录本次复核的已确认、已证伪、未决条目。未能逐条审计的 T01–T37 结论没有补造。
- `verify_w4_14.py`、`verification.json`：可在仓库根目录上下文重新执行的范围限定测试及结构化结果。

## 量化结果

|项|样本/结果|证据边界|
|---|---:|---|
|FM27 CA 矩阵|1540 行；源 Wave2 verification 报告 exact 1540/1540、MAE 0|[L4-真机动态实锤] 引用已存在的 `wave2/.../verification.json`；本次没有重跑其 PE/Capstone 全验证器|
|独立 CA oracle|2000；源 Wave2 verification 报告 exact 2000/2000、MAE 0|同上|
|FM24 CA 文件库存|14 个位置、756 个 delta 值被本脚本统计|仅文件结构统计；**不是** FM24 与 SDK 输出的 parity 测试|
|本轮脚本检查|6/6 通过，`all_pass=true`|仅限 JSON 中列出的检查；包括已有证据 artifact 存在检查|

## 已登记结论摘录

1. **[L4-真机动态实锤]** Wave2 CA 引擎在原验证材料所列 1540 矩阵及 2000 独立 oracle 上 MAE=0。本目录复用其实现与结果文件，不更改公式。公式、权重常量及迭代过程以 `fm_truth_sdk/ca_engine.py` 为准。
2. **[L4-真机动态实锤]** W1-05 记录 9889 份 200B 合同对象及相应 vtable/字段统计。`+0x68/+0x80` 是 vector header 读取；条款元素的完整语义不在此处扩张。
3. **[L3-静态反汇编确认]** W1-06 对星级代码仅建模内部 11–20 档及 PA/JPA/JPP 等片段，映射到 UI 颜色/半星未闭合。
4. **[L3-静态反汇编确认]** W3-A5 动量：总权重为零输出 0，否则 `2A/(A+B)-1`。观察到 PCG 型更新 `S'=(S×0x5851F42D4C957F2D+inc) mod 2^64`，但其不是全局 RNG 模型。
5. **[已证伪旧结论]** `0x1DCD6500 = 500,000,000`，不是 30,000,000；来源 W1-05 RVA `0x24136A0` 相关说明。
6. **[已证伪旧结论]** W3-A5 将 `0x34B0E0` 归属为 `DB_SUMMARY_NATION_UI_HANDLER`，撤销其作为动量累加入口的旧解释。原报告仅覆盖注明的直接调用扫描范围，不等于排除所有间接路径。
7. **[已证伪旧结论]** PCG 乘数的字节命中数量不能直接解释为 RNG 调用数；应以指令边界与动态 RIP 证据分别判断。
8. **[待进一步动态验证]** `club+0x18 → team+0xA8` 的完整对象路径未在本包中动态解引用，ROI 和完整队医效率模型也未闭合。

## 使用方法

从仓库根目录运行：

```bash
python -B wave4/w4_14_fm_unified_sdk_and_truth_registry/verify_w4_14.py
```

在 Python 中可将该目录加入 `sys.path` 后导入：

```python
from fm_truth_sdk.ca_engine import ca_for_position, recommended_ca
from fm_truth_sdk.match_oi_momentum import momentum, pcg_step
from fm_truth_sdk.player_struct import parse_record
```

`parse_record` 要求恰好 0x3C8 字节。`recommended_ca` 等 CA 函数输入约束、非显式位置、范围检查见模块 docstring。合同解析器含既有环境路径定义，未承诺在任意目录独立运行。

## 未完成项 / 交付偏差

- `[待进一步动态验证]` 没有独立确认或搬入 FM24 对应引擎算法；FM24 JSON 只盘点结构，尚不能证明是逐球员原始输入/输出 oracle。
- `[待进一步动态验证]` 四类 OI 常量表未形成有来源的机器可读 SDK 表，故未填入推测常数。
- `[待进一步动态验证]` 未建立所有旧 T01–T37 的逐条证伪/确认项；目前账本只覆盖已经查阅并可追溯的若干纠偏。用户点名的 `cmovae`、假路径、零命中等不在已复核证据范围的项没有冒称完成。
- `[待进一步动态验证]` 整个球员 0x3C8 结构、财政解析、医务 ROI 等仅有片段或接口限制，不能称全量实现。
- 本次没有重跑原 W2 verifier，因为它依赖 PE/Capstone 并且写入原轨道目录；为避免越界，不执行会改写其他轨道结果的脚本。

因此，此交付诚实地满足了指定路径报告、验证脚本和非空 JSON 的落盘要求，但**不满足任务书对完整 SDK 和全量总账的全部功能性验收条件**。
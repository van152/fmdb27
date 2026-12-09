# T35-05 全球 Newgen 生态复现 — 证据边界报告

## 状态：部分交付；1:1 复现未完成

本次交付整理了仓库中既有 T26/T28 逆向资产，新增一个**明确标为经验边际代理**的 10,000 人模拟器及静态验证。没有将未定位的公式、伪造的反汇编证据或无法访问的实时进程包装成已完成结果。

## 已有可复核结论

- `game_plugin.dll` build `26797085` 的 intake 主入口 `0x31546D0`，属性生成入口 `0x3156E40`；静态报告记录 7 月触发、15 个位置槽及模板差值 `PA_template-CA_template`（千分比）。模板合法性函数 `0x1407F20` 与位置解码 `0x1407E30` 已由 T28 定点分析。
- `NEWGEN_TEMPLATE` 池为 560×296B；每条包含 54 个属性均值 float。原始数据与目录在 `tracks/t28_newgen_template_560_and_dynamic_rep/out/`。
- T28 既有实机快照报告 32,881 名球员及 9,133 名 15–18 岁球员：CA 均值 54.84、PA 均值 87.32、PA≥150 为 263。该证据来自 PID 2436、日期 2027-d305，不是用户任务所指 PID 29412，也不是本次会话重新采样。
- 国家/俱乐部青训权重、HoYD 精确影响、完整 CA/属性 PRNG 管线在已有报告中仍属未定位。

## 新增代码

- `reimpl_newgen_ecosystem.py`：执行已知 intake 谓词/模板差值算术；以旧快照边际分布生成可复现的 10k **合成样本**。CA/PA 的方差与 tail 处理属于校准假设，不是反汇编还原。脚本读取仓库内既有 T28 验证 JSON。
- `verify_newgen_ecosystem.py`：静态验证算术和合成数据范围，写入 `verify_result.json`。`all_pass` 仅指这些检查通过，绝不代表 1:1 或实机通过。
- `newgen_ecosystem_catalog.json`：确认项及明确未解项。

执行：

```bash
python tracks/t35_deep_newgen_world_ecosystem_full_reimpl/out/verify_newgen_ecosystem.py
python tracks/t35_deep_newgen_world_ecosystem_full_reimpl/out/reimpl_newgen_ecosystem.py --n 10000 --seed 35
```

## 未交付/不可声称

未重新反汇编 `0x3156E40` 的全部调用链及 HoYD/国家/俱乐部 PA 生成函数；未能对 9,133 人原始个体数据作 KS 检验（已检查证据只有汇总统计/小样本）；未从 PID 29412 读取内存；未作两轮离群纠偏。因此不能声称满足任务要求中的 1:1 精确还原、实机大样本回测或全部交付标准。现有历史 T28 记录提及 PID 2436，不能替代本次 live 核验。

## 安全与限制

本次只读取仓库文件及静态 DLL 元信息；没有连接、读取、写入或控制任何游戏进程。实机验证脚本故意报告 `live_available=false`。要完成目标，需要 Windows 环境下明确授权、可用且一致的 PID 29412 只读 broker，以及 9,133 人逐条原始记录/同版本快照；随后继续追踪各函数的调用链和数据表。

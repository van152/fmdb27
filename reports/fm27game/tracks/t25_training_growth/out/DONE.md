# T25 交付摘要

已产出本目录要求文件：

- `REPORT.md`：build 26797085 管理器布局、函数 RVA、静态/实机证据与模型限制。
- `training_formulas.json`：62 项课程名称-ID、59 项实机训练 session 类别权重、属性类别表及现存公式提取。
- `verify_training.py`：只读实机验证脚本。
- `verify_result.json`：PID 2436 基线验证记录，500 名球员样本，`all_checks_passed=true`。

已验证当前 build 的训练成长候选 RVA 为 `0x01450290`（旧版 `0x01407A80` 不可沿用），并核对 `TRAINING_MANAGER` 主/次 vptr 与关键成员计数。**限制：课程 name→ID 与类别权重不等于逐课程属性成长系数；教练/设施、比赛经验、PA 衰减和完整年龄/人格公式尚未全部独立证明。**报告按证据强度标记了待审计项。

# T27-03 交付总结 — FM27 球员成长/衰退核心引擎 (0x01450290 + PLAYER_PROGRESS_OBSERVATION)

**状态**：全部 5 个必交付物 + 1 份反汇编证据附件已落盘，实机只读验证 **通过 (`all_checks_passed = true`)**。

## 交付物（全部在 `<fm27game>\tracks\t27_training_0x1450290_growth_decomp\out\`）

| # | 文件 | 内容 |
|---|---|---|
| 1 | `REPORT.md` | 完整逆向报告：锚定地址表、0x01450290 逐条反汇编证据、实机浮点常量表、池结构、年龄段 PA−CA 曲线、已证实 vs 待确认边界 |
| 2 | `growth_decomp_catalog.json` | 结构化 RVAs、浮点常量、字段偏移、池几何、单件、实机验证摘要 |
| 3 | `verify_growth_decomp_live.py` | 只读实机验证脚本（OpenProcess 只读 + FileLock，无调试器/断点/写内存/dump） |
| 4 | `verify_result.json` | 实机验证结果，`all_checks_passed = true` |
| 5 | `DONE.md` | 本文件 |
| 附件 | `disasm_0x1450290_live.txt` | 实机 `0x01450290` 前 260 条指令逐条反汇编（带 RIP-relative 常量解析） |

## 关键实机结论（均经只读验证）

- `TRAINING_MANAGER`：全局槽 `0x0586BEE8` → ptr `0xAFD2F6B600`，vptr `0x4E8C678`/`0x4E8C688` 匹配，周计数器 `+0x18 = 94`。
- `PERSON_PROGRESSION_MANAGER`：全局槽 `0x0587C5D8` → ptr `0xB0CFB64700`，vptr 匹配。
- **`0x01450290` 为真实可执行成长函数入口**（VA `0x00007FF9BD2A0290`），大栈帧序言 `sub rsp,0x188`，+0xB9 课程字节索引 +0x108 对象表（与 t25 特征吻合），属性 ID 跳转表（`0x04E537B4` 等，48 属性分支），浮点常量经 RIP-relative 解析为实机值：**50.0 / 0.25 / 2.21 / 200000 / 0.9 / 0.35 / 600 / 0.425 / -0.0219978 等**。
- **`PLAYER_PROGRESS_OBSERVATION` 池**：`0x0586FD18` → 池名匹配，`used = 80,803`，`slot_size = 24`，1 个 chunk，与 t25 池报告一致；前 500 条 24 字节记录已原样采样（字段语义待读写函数反汇编确认）。
- **3,000 球员跨 5 年龄段统计**（16–20 / 21–24 / 25–29 / 30–34 / 35+）：平均 CA 70.09 / 94.88 / 97.17 / 90.94 / 81.64，平均 PA−CA +26.81 / +14.94 / +11.50 / +18.02 / +33.55；全部 2,998 有效样本满足 `CA <= PA`。

## 安全与证据

- 零调试器、零断点、零挂线、零写 `fm.exe`、零全进程 dump；全部走 `t25_live_broker.py` 只读单通道 `FileLock` + RAM 看门狗。
- 未经实机逐分支审计的数学公式（每属性权重、教练/设施乘数、PA 衰减、高龄差异化衰退、隐藏人格系数、记录字段语义）在 REPORT 中明确标记为“假说/待确认”，未编造。

## 后续建议

对 `0x01450290` 其余分支、`0x0166BF10`（年龄里程碑）、`0x03775D70`（progression 核心）、`0x037757A0`（late bloomer）及读写 `PLAYER_PROGRESS_OBSERVATION` 的函数做逐行审计，即可得到完整原生成长/衰退算法。

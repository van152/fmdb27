# T37-07 交付摘要

输出目录：`tracks/t37_role_registry_fix/out/`

- `REPORT.md`：指出 T28 旧校验的根因及静态反汇编依据。
- `reimpl_role_registry.py`：按原生 `0x58` stride 处理边界与 opaque records；不伪造字段语义/评分公式。
- `verify_role_registry_fix.py`：离线可运行的 fail-closed 验证脚本。
- `verify_result.json`：`all_pass=false`，6 项审计检查 PASS、2 项关键目标 UNRESOLVED。

关键修正：原 T28 记录的范围长度 `0x7E8` 被除以 8 算成 253 个“指针”；`0xF38470` 的反汇编表明其为连续 `0x58` stride records，正确重算为该次快照 23 条。旧阈值 FAIL 和 catalog WARN 都建立在错误解析基础上，不能视为有效实机校验。

没有可用的当前游戏进程及完整原始记录，故未完成全部角色/职责表、数值权重、native 评分公式或 ≥5000 样本回测。此轨道**部分完成，未通过完整性门槛**；不应把 23 条推广为其他运行状态的固定总数。

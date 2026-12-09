# T31 深挖收尾状态

已新增 `reimpl_ip_oop_tactics.py`，补充了 `0xF38330 -> 0xF38470` 的静态反汇编证据、PID 29412 的只读 registry/manager 采样，并遍历 OOP JSB：39 个 RolePosition 节点、2,832 条 literal proximity rows。解析/stride self-test 通过。

**状态：未达到用户列出的完整研究完成标准。** 目前没有完整解出球权转换/坐标插值/OOP联合适应度，也没有完整事件 ID→触发函数→payload→球员状态机→GameAssembly/Unity 消费链，因而不能声称 1:1 原生重实现，也没有可计算真实误差指标的引擎 ground truth。重实现明确将这些运算标记 unresolved；验证器的交付/数据 QA 为 12/12 PASS（`all_pass=true`），但单独标明 `domain_complete=false`，不以 QA 结果冒充研究闭合。另，当前 PID 29412 的 registry span 按原生 `0x58` stride 是 23 行，已只读读取全 2,024B；539 行数据对应旧 PID 2436 记录，不是当前 PID 的全量实测。

产物状态请以 `REPORT.md`、`verify_result.json` 为准；不要把局部 self-test 或实机可读性视为完整公式/状态机 PASS。

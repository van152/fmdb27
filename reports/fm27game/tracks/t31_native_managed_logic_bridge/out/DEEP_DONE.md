# T31 深挖状态（部分完成；未达到用户要求的“全部通过”）

已追加静态深挖资产：

- `reimpl_bridge_catalog_audit.py`：对 T19 callgraph 已选出的 351 个 `.pdata` 函数切片，使用目标 `GameAssembly.dll` 哈希核对字节，再用 Capstone 复解每条已记录 direct call/jmp RVA 与机器码。
- `deep_static_audit.json` / `deep_audit_result.json`：记录方法标签、函数范围、调用目标和验证结果。该**有界静态审计**为 3/3 PASS；不是全部托管方法覆盖，也不是实机测试。
- `REPORT.md` 增补了能由已有 T19 字节证据支持的托管战术命令、比赛事件实现片段及双向边界图，并逐条说明未知处。

仍未完成的硬性要求：全量 143,695 个 MethodDefinition 的业务逻辑筛选/反汇编、所有关键函数的 3–5 层 callee 深挖、全部 case/table 常量解码、可证明 1:1 的规则 Python 重实现、大样本实机误差回测，以及完整 P/Invoke/icall/原生回调调用图。现有 T19 仅抽取 351 个函数（比赛/战术等子集），有些 native body 同时映射多个托管标签，故无法诚实声称全量闭合。

进程检查脚本的文本编码问题随后已修复：tasklist 默认输出为 Windows 本机代码页，旧代码按 UTF-8 解码异常并错误地将 PID 判为缺失。现已用 `mbcs` 解码及 CSV PID 列匹配确认 PID 29412 存在，最新 `verify_result.json` 为 `all_pass=true`。这仅代表进程存在性 check 通过，未做进程内存读取；本文件仍记录深度分析范围未全量闭合。
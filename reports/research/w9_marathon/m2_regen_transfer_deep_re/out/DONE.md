# DONE

- O8 三个指定函数逐指令静态解码并保存 `regen_disassembly.json`。
- 对 create_newgens_for_club 用 O4 SQLite 收集直接调用目标，展开所有具有精确函数起点/范围者。
- 提取并保留 RIP-relative 目标字节窗口；识别出用于 CA 候选数值计算的 float32 `1.05`（RVA `0x4D8E68C`）。
- 报告记录结构偏移的已观察用途和证据边界。
- 未完成完整数量/PA/性格/位置算法恢复；间接调用、无精确边界的直接目标与后续递归 callee 为 held/unknown。
- 样本为只读离线静态分析，hash 与 O4/O8 一致。

## 第 3 轮追加

- 严格 O8 COL / O4 函数起点匹配 TRANSFER_MANAGER 三张虚表，覆盖 12 个槽函数；同时覆盖 PERSON_VALUE_FILTER_RULE 与 PERSON_WAGE_FILTER_RULE 的槽函数。
- 追踪直接 callees/callers、合同和 transfer-fee 字符串锚点，并分析 value-filter 字段锚点函数。
- `transfer_vtables.json`、`ROUND3_REPORT.md` 已生成；`scripts/m3_transfer_vtable.py --selftest` 通过。
- 1.05f 的浮点加载/运算可证，但只在 CA 类筛选分支，不据此宣称是货币估值因子。工资需求/AI 报价效用公式仍未闭合，保持 held。

## 第 4 轮追加

- `scripts/m4_scout_ffp.py`、`scripts/m4_scout_ffp_anchors.py` 的 `--selftest` 均通过；输出 `scout_ffp_callclosure.json`（manager vtable 深度 3，189 节点）及 `scout_ffp_anchors.json`（字符串/字段锚点深度 2，295 节点）。
- 确认 SCOUT_MANAGER 闭包接触 `SCOUTED_PERSON` 报告对象，但 `KNOWLEDGE_ARRAY` 相关路径更像字段/记录访问器；球探评估/知识度公式未闭合，held。
- FINANCIAL_FAIR_PLAY_MANAGER vtable 入口为容器/析构清理路径。独立 FFP 锚点可证年度阈值递增配置缺少 start year 会触发规则验证警告；FFP 计算/罚分公式和数值常量仍 held。
- 生成 `ROUND4_REPORT.md`；仅静态离线分析，无 L4、无外部目录写入。

## 第 5 轮追加

- 生成四轮总报告 `REPORT.md` 与结构化总典 `m2_compendium.json`，统一保留反汇编、引用、调用图、跳转表、浮点常量和证据受限伪代码。
- 汇总统计：530 个唯一函数 RVA，435 个有完整反汇编（136,189 条指令记录），10,242 个解码 direct-call edges；不代表全 DLL 覆盖。
- 新增 `scripts/m5_m2_compendium.py`，支持 `--build`、`--selftest`；本次逐指令与目标 PE 字节校验通过，源 artifact/hash 和轮次报告清单核验通过。
- 未提高业务结论证据等级；新人生成、估值/工资、球探 knowledge 评分及 FFP 罚分公式保持 held。
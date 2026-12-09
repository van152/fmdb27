# b42 progress

## 2026-11-16 — 阶段 0：现状盘点与证据入口

- 分支/HEAD：`work/b42-validator` @ `a5047bd`；工作树初始干净。未切分支、未合并、未 push。
- 已完整阅读 `<work-root>\fm24\AGENTS.md` 与 `README.md`，并读完当前校验器清单、preflight 代码、b39 parity、engine rules、B38/B39 handoff、IDA provenance 与 LSOP 报告。
- 恢复标记存在：`<work-root>\fm24\logs\recover_ida_editor.log` 第 34 行有 `Saved <work-root>\fm24\ida\editor_merge_v2.i64`。该库处在 worktree 外的 `ida/` 链接目标中；为遵守“写入仅限 worktree”，如需 IDB 分析将先复制到 `tmp_b42/`，不直接写共享原库。
- 基线输入：59 项候选详表在 `reports/editor_schema/EDITOR_VALIDATION_FULL.md` §2–3；9 条规则代码为 `scripts/editor_preflight.py::RULES`；b39 机器对照 `reports/editor_gen/validator_parity/RULE_PARITY.json`。现有文档明确指出映射未完成。原始 `exe_rule_evidence.json` 被 `.gitignore` 留盘，优先使用已跟踪的同源 `exe_rule_evidence.md` 与 59 条报告表。
- 引擎目标已核对：5 条来自 `reports/strongai_rules/reports/ENGINE_RULES.md`。已知先验提示重复候选至少涉及 #14/#18/#19/#44，待逐条检查并以映射表实际结论统计去重数；不把“相近主题”当同一规则。
- 证据等级固定按 README：静态代码仅 L3；已有 preflight 语料/自检是 L1/L2 证据，不升格为 L4。全项目 L4=0。
- 下一阶段：抽取各规则完整元数据、定位 master.json 规则字段定义，搭建 59×9 机读映射结构与人工审阅基准；验证输出路径均留在本 worktree。

## 2026-11-16 — 阶段 1：映射表、引擎访问审计与分派链

- 分支仍为 `work/b42-validator`；本阶段没有切分支、合并或 push；`input/`、游戏/用户数据、`editor_preflight.py`、`reports/editor_fmf/decrypted/` 均未写入。
- 新增可重跑生成器 `scripts/b42_validator_map.py`（`py -V:3.12 -I --help`、syntax check 通过），产出 `reports/editor_gen/validator_rule_map.json` 与 `VALIDATOR_PARITY_V2.md`。
- 覆盖静态 59 + preflight 9 + 引擎 5；59×9 **531** 个 pair 均有 verdict/rationale/evidence_refs。verdict：runtime context 不可映射 312、部分重合 3、相关但非同一 5、无直接语义匹配 149、不同来源域/非规则 62。
- 原始条目和 73；仅 #18/#19/#44 三条静态—引擎确认为精确重复，严格并集 **70**。静态—preflight 部分重叠 #1/#29/#37；#14 与 STAGE-DUP-INDEX 仅部分重合。没有把“79 条量级”伪报成 79 条完备断言。
- 5 条引擎函数的运行时字段语义：L3 直接证据钉住 backup sentinel `+0x32`、stage index `+0x4c`、games range bytes `+7/+8`（3/5）；ranking 和 stage resolver 的 row member/selector 未恢复。严格 runtime offset→规则组叶 FourCC 为 0/5：rule-group XML 长字段不是 DB property FourCC。不得声称 +0x32 已证明等于 backup_teams，或 games-range XML leaf 已找到。
- GUI standard-test 静态 UI 链：`sub_1400128A0` → `sub_14009CF00` → `sub_1400464A0` → `sub_1400415A0`；入口/门槛字符串有 code refs，逐业务断言 dispatch edge 未闭合。vtable+0x280 (slot 80) 谓词只得负结果，不能将 duplicate stage index 当无条件拒绝。
- IDA 9.4 本地副本跑 8 个 decomp；五个主要函数 + 三个 helper 及三份 IDB-free disassembly 归档在 `reports/editor_gen/b42_evidence/`。共享 editor_merge_v2 IDB SHA256 前后不变；`IDA_PROVENANCE.md §7` 已登记。IDB 副本和日志未纳入 Git。
- preflight 建议已写给 b44：当前不新增 DBC-only hard rule；需要 base DB、完整 rule-group XML 或生成赛程的项目逐一标注输入门槛。本轮未改 `editor_preflight.py`。
- 收尾回归：最终本 worktree `py -V:3.12 -I scripts/run_regression.py` **12/12 PASS，FAIL 0，SKIP 0**（190.0 秒）。脚本重写的 corpus/baseline/self-test 产物已逐项 `git restore` 回运行前状态；回归证据为终端摘要，避免提交与本任务无关的生成物。
- `reports/editor_gen/HANDOFF_B42.md` 已产出，列明交付物、去重口径、L3边界、回归结果与未闭合项；结构检查通过，阶段交付已提交。分支仍未合并、未 push。L4=0。

# 三路夜班派工登记（2026-11-17 凌晨，keeper 自动化）

调度侧：主会话（GLM 内置，主树 `e3c33cc`）。用户指令（00:19）：

- **CUA/L4 调试专用 pi `gpt-6.1terra`**（性能最好、贵，仅真机 CUA 用）；其余任务 = pi `gpt-6-luna` ×2-3 + 内置 GLM 子代理 ×1。
- 优先级：**数据库业务字段层全部解析完**（慢慢做，做到明天）→ 之后推进 FM27（`<work-root>\fm27\fm27main` + `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0`）。
- 没活自己找活。

## 现状核实（00:19–00:25）

- **b41 luna 会话已死**：无 pi 进程、`logs/pi_b41.log` 0 字节（假完成/中断形态）；worktree 完好（`5f42439` + 未提交 `scripts/modding_people_attrs.py`），PROGRESS 记到"下一步"。
- b44/b45 按 22:45 指令停跑中；恢复条件 = logfare 日配额 08:00 重置（现仍在配额枯竭窗口）。
- 前主会话 scratch 的 `retry_resume_v4.sh` 已随 scratch 清空消失，本轮重写守护。

## 本轮派工（00:30 起跑）

| 通道 | 执行体 | worktree | 分支 | 任务书 | 任务 |
|---|---|---|---|---|---|
| b41 | luna xhigh **续聊** | `fm24_worktree/b41` | `work/b41-attrblock` | `prompts/b41_attrblock.txt` + `b41_resume.txt` | people_db 属性块/位置向量续攻（P19 起点） |
| b46 | luna xhigh 全新 | `fm24_worktree/b46`（新建） | `work/b46-dbtables-small` | `prompts/b46_dbtables_small.txt` | client_db 16 张小表 + simple_vars + name_table 业务字段普查 |
| b47 | luna xhigh 全新 | `fm24_worktree/b47`（新建） | `work/b47-dbtables-big` | `prompts/b47_dbtables_big.txt` | 大表深攻 table_2/3/21/25 + table_extra_3 |
| F0 | 内置 GLM 子代理 | `<work-root>\fm27\fm27main`（新 git 仓） | — | Agent 派单 | FM27 兼容层 `fm27_compat.py` + 三件套冒烟（dat/dbc/schema） |
| b49 | pi `gpt-6.1terra` **未启动** | — | — | `prompts/b49_cua_l4_terra.txt` | CUA/L4 真机调试（0.3.6 口径；阶段 0 静态准备可先行，动态步骤待用户授权） |

luna 并发 = 3（上限 3）；b44/b45 由 keeper 于 08:00 自动续聊（45s 错峰）。

## keeper 守护（`keeper_v1.sh`，主会话 scratch）

- 5 通道统一管理：完成判据 = worktree `reports/dbdat_decode/HANDOFF_BXX.md` 存在；轮次上限 luna 15 / deepseek 30；deepseek logfare↔CH-G 互为后备（rc≠0 或日志 <200B 判失败切换）；全局 deadline 2026-11-17 22:00（此后不新起、等在跑进程自然结束）。
- 日志 `logs/keeper_20261117.log`；轮次日志 `logs/pi_b41*.log`（b41 覆盖旧 0 字节文件）、`pi_b46*.log`、`pi_b47*.log`、`pi_b4{4,5}_r*.log`。
- 状态持久化 `fm24_worktree/.keeper/`（round/pid/model/done），keeper 重启安全：fresh 只对 round=0 生效。
- 启动核实：00:30 三路 LAUNCH；00:32 三路 session jsonl 均在增长（b41 3.12MB 续聊成功，b46 336KB / b47 322KB 新会话）。

## 隔离规则（沿袭 2026-11-16 晚）

1. **表级分工**：b46 与 b47 表号不相交（b46=小表 0/5/6/7/8/9/10/18/19/22/23/27/35/41/47/56 + 辅助条目；b47=2/3/21/25/extra_3）；b41 只碰 people_db。
2. 主树 `<work-root>\fm24` 对执行体只读；worktree junction：archive/ extracted/ ida/ input/ resources_modding/ tools/（tools 内含 ghidra/jdk21/pip-cache/procmon/python/x64dbg 六个 junction）。
3. IDA 坏库 `editor.i64` 与 `editor_merge_v2.i64` 谁都不碰；exe 证据一律 `ida_focus.py --pe` 直读。
4. 不合并：各通道只在自己分支提交；合并由调度侧验收后执行。
5. FM27 F0 验收：三件套冒烟数字与考察报告对齐（或如实注明差异），全部 L1；FM24 工作区对 GLM 子代理只读（vendor 复制除外，目标在 fm27main 内）。

## 合并准入

- [ ] b41：沿袭原准入（PEOPLE_ATTRS.md + people_attr_map.json + ≥20 人 L2 或穷尽负结果；--selftest 全 true；HANDOFF_B41）
- [ ] b46：`db_tables_small.json` + DB_TABLES_SMALL.md（16 表行边界/槽位/映射三档结论）+ 脚本 selftest + 回归 12/12 + HANDOFF_B46
- [ ] b47：`db_tables_big.json` + DB_TABLES_BIG.md（五表验收线逐条）+ 脚本 selftest + 回归 12/12 + HANDOFF_B47
- [ ] F0：fm27main 三件套冒烟 + FM27_F0.md + AGENTS.md 骨架 + git 历史
- [ ] 合并后 main 权威回归 12/12；证据措辞抽查（L1 不冒充验证、L4=0 未虚报）

## 待办与风险

- `VERIFICATION_ROUTE_20261116.md` 被 PLAN 引用但**文件缺失**（全仓库 find 无）——待用户补或授权按 PLAN 顶部转述补写。
- `L4_CHECKLIST_20261116.md` / `L4_CUA_TASKBOOK_20261116.md` 仍是旧 5 产物口径，与 0.3.6 决议不一致——b49 已按新口径重写；旧两份待改或加作废头。
- PLAN 阶段 A 的 hook 骨架/`error_va_map.json` 已并入 b49 阶段 0（6.1terra 静态准备部分），主会话不再单列。
- luna 空响应（0 字节日志）风险：keeper 对 luna 仅记录 SUSPECT 并续聊重试，无 provider 后备（luna 无备选）；deepseek 有互切。
- 深夜/白天验收窗口：调度侧轮询 keeper 日志与 worktree PROGRESS，达标即验收合并；全失败通道按负结果验收。

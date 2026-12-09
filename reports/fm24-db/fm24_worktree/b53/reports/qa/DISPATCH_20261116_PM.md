# 五路并行派工登记（2026-11-16 晚，恢复后首轮）

调度侧：主会话（main @ `fbdbb02`）。前置：junction 穿透事故已恢复，权威回归 12/12 PASS（见 RECOVERY_20261116.md）。

执行体（用户指定并发上限：luna 3 / deepseek 2，本轮跑满 5）：
- 3 × `pi --model gpt-6-luna@CH-B --thinking xhigh`
- 2 × `pi --model logfare/deepseek-v4.1-flash-1017`

## 分工与隔离

| 通道 | 执行体 | worktree | 分支 | 任务书 | 任务 |
|---|---|---|---|---|---|
| b41 | luna xhigh | `<work-root>\fm24_worktree\b41` | `work/b41-attrblock` | `prompts/b41_attrblock.txt` | people_db 位置向量+属性块终攻（续 tmp_b36 P19），CA/PA 加固 |
| b42 | luna xhigh | `...\b42` | `work/b42-validator` | `prompts/b42_validator.txt` | 59↔9 校验规则映射 + 5 引擎规则字段钉死 + 分派链地图 |
| b43 | luna xhigh | `...\b43` | `work/b43-crrp-merge` | `prompts/b43_crrp_merge.txt` | crrp 静态硬啃（Unicorn/Ghidra）+ 多档合并视图 + DELE 提交层 |
| b44 | deepseek | `...\b44` | `work/b44-preflight-xml` | `prompts/b44_preflight_xml.txt` | preflight XML 直入口 + 等值证明 + 回归第 13 项 |
| b45 | deepseek | `...\b45` | `work/b45-lsop-corpus` | `prompts/b45_lsop_corpus.txt` | lsop 2/4/5 语料穷尽搜捕 + SCRIPTS_INVENTORY 核对 |

起始 HEAD 均为 `a5047bd`（任务书与恢复记录在 main `fbdbb02`，任务书以绝对路径引用）。

## 隔离规则

1. **IDA 独占**：`ida/editor_merge_v2.i64` 只许 b42 打开（重建已完成，标记 `Saved`）；b41/b43/b45 一律 `ida_focus.py --pe` 直读；`ida/editor.i64` 坏库谁都不碰；fm 侧 `--db input/fm.exe` 直读。
2. **文件独占**：`editor_preflight.py` / `run_regression.py` / 基线 JSON 归 b44；`modding_people_fields.py` 归 b41；其余通道只读不改。
3. **junction 只读**：8 个数据目录 + tools 子目录 + b41 的 tmp_b36；产物写各自 worktree。主树大数据（presets_semantics/strongai_save）按绝对路径只读。
4. **不合并**：各通道只在自己分支提交，禁止切分支/合并/push。
5. **回归**：期间定向自检，收尾全量一次（b44 为 13/13，其余 12/12）；基线抖动不提交（b44 新增项除外）。
6. **清理纪律**：本轮结束后清理 worktree 必须先 `rmdir` 各 junction 再 `git worktree remove`（AGENTS.md 硬约束 4）。

## 合并准入（调度侧执行，逐通道）

- [ ] b41：PEOPLE_ATTRS.md + people_attr_map.json + ≥20 人 L2 验证（或穷尽负结果）；--selftest 全 true；HANDOFF_B41
- [x] b42：validator_rule_map.json 覆盖 59+9 全条目；VALIDATOR_PARITY_V2.md；≥3 引擎规则钉死（L3）；HANDOFF_B42
  —— **已验收合并**（main `8761c39`）：531 对映射/70 严格源条目（不冒充 79 完备）；3/5 引擎规则 L3 运行时字段语义（严格 offset→FourCC 口径 0/5 如实报告）；GUI 分派链 + vtable+640 负结果；IDB 本地副本、共享库哈希未动；复验回归 12/12（187.7s）。
- [x] b43：CRRP_ATTACK.md（解出或边界负结果）+ MULTI_FILE_MERGE_VERDICT.md + DELE_COMMIT_CHAIN.md；HANDOFF_B43
  —— **已验收合并**（20:3x，main `3d0547f`）：crrp 20 桶 L3 + Unicorn 20/20；合并/DELE 诚实定界；b43 复验回归 12/12（190.6s）；措辞审计通过（L4=0、memmove thunk 纠正）。
- [ ] b44：XML/DBC 路线 verdict 逐条等值机读证明；≥3 真实 XML 实跑；回归 13/13；HANDOFF_B44
- [ ] b45：六范围 lsop 普查 JSON+报告（语料或穷尽负结果）；SCRIPTS_INVENTORY 核对；HANDOFF_B45
- [ ] 每通道收尾回归 PASS；合并后 main 权威回归（13/13，含 b44 新项）
- [ ] 证据措辞抽查：无 L1 冒充验证通过、L4=0 未虚报

## 日志与续聊

- 运行日志：`logs/pi_b4{1,2,3,4,5}.log`（pi -p 结束时落盘）
- 检查点：各 worktree `tmp_b4x/PROGRESS.md`；会话续聊在各 worktree 目录 `pi -c`
- 恢复期日志：`logs/recover_*.log`

## 限流与续跑记录（当晚）

- logfare 小时配额（200 req/h）约 19:49 耗尽，b44/b45 中断；按用户指令切换 `deepseek-v4.1-flash-free@CH-G` 续跑（`-c` 断点续聊 + `prompts/b4{4,5}_resume.txt`）。
- CH-G 免费上游间歇 503 饱和；deepseek 系偶发"纯思考空响应"（pi rc=0、日志 0 字节的假完成）。
- 守护：`retry_resume_v3.sh`（主会话 scratch）——CH-G 优先/logfare 后备、限流自动重试、空响应识别续跑、锁文件防双开。b44 挂 v3；b45 在 v2 下运行（若假完成换 v3）。
- 压缩：RPC `{"type":"compact"}` 实测两会话均低于阈值无需压缩（Git Bash 直传 `/compact` 会被 MSYS 转路径，须走 RPC）。
- 22:03 双通道同时停摆：logfare **日配额 500 req/天**耗尽（约次日 08:00 恢复）；CH-G 上游 Cloudflare **502 Bad gateway**（retryable），v2/v3 把非 429 的 rc=1 当终态退出。修复：`retry_resume_v4.sh` 把 502/5xx/retryable 与"rc≠0 空日志"均视为可重试，退避 120s、上限 120 轮（约 6 小时，覆盖到 logfare 恢复）。b44/b45 均已挂 v4 重启（b45 错峰 45s）。两会话 jsonl 完好（b44 2.78MB / b45 1.86MB），`-c` 续跑不丢进度。
- 22:45 **用户指令停跑 b44/b45**：CH-G 持续 5xx 无一次成功（v4 挂 14 轮全失败），已 kill v4 守护进程树并清锁。会话完好（b44 2.95MB / b45 2.02MB，含 22:42 前进度），检查点在各 `tmp_b4x/PROGRESS.md`。恢复条件：logfare 日配额约次日 08:00 重置，届时可用 v4（或 logfare 优先变体）`-c` 续跑；CH-G 恢复与否不定。b41（luna）不受影响继续跑。
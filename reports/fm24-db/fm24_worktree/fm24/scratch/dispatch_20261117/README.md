# 本轮六路 pi 调度

授权来源：2026-11-17 用户要求继续 FM24 研究；Terra 仅 CUA；CH-G ×3 / hiyo ×1 / logfare ×1。

**13:41 六路已实际发起。Terra CUA 连通并生成新的官方保存样本；hiyo@CH-G 有间歇服务错误，已在原模型原会话做有限续跑。13:57 时 b59 因连续 503/无检查点进展安全暂停，b60 调低推理强度后作有界诊断恢复，其余任务运行中。实际进程状态以 `coordination_status.json`、`launch_manifest.json` 和各通道 `supervisor.json` / `state.json` 为准。**

本轮监督截止：**2026-11-18 04:00 +08:00**（届时不再发起新轮；不强杀正在保存/验证的操作），每路至多 18 轮，并有连续错误/无进展停止门槛。

| 通道 | 路由 | 任务 | 工作树 |
|---|---|---|---|
| b56 | GPT-6.1 Terra | 唯一 CUA 执行者，Editor 导入/验证/保存/重开/导出和观测窗口协调 | `<work-root>\fm24_worktree\b56` |
| b57 | deepseek-v4.1-flash-free@CH-G | 人员、属性块、人员变体及相关语义 | `<work-root>\fm24_worktree\b57` |
| b58 | deepseek-v4.1-flash-free@CH-G | 非人员数据库全表、赛事/俱乐部/summary/history 字段 | `<work-root>\fm24_worktree\b58` |
| b59 | deepseek-v4.1-flash-free@CH-G | schema/规则/XML-wire 全范围语义与独立映射对照 | `<work-root>\fm24_worktree\b59` |
| b60 | hiyo/deepseek-v4.1-flash-1017 | 官方验证器 hook、错误结果结构化与重复调用桥 | `<work-root>\fm24_worktree\b60` |
| b61 | logfare/deepseek-v4.1-flash-1017 | 官方 FMF 保存链 hook、官方样本对照与桥 | `<work-root>\fm24_worktree\b61` |

## 路径与协作

- `bNN/task.txt`：完整自主长任务。
- `bNN/inbox.txt`：协调者追加指导。
- `bNN/state.json`：任务自行维护的真实进度。
- `bNN/supervisor.json`：监督器维护的 PID/轮次/退出码/日志/停止原因。
- `bNN/logs/`、`sessions/`：各路独立日志和 pi 上下文。
- `bNN/requests/`：各路写给其他通道的请求；接收者只读。
- `bNN/responses/`：本通道对收到请求的回复。
- `b56/grants/`：Terra 给予某一 hook 的 PID/输入/阶段授权；b60/b61 不得同时附加 Editor。
- 各路结果在自身工作树 `reports/bNN_<scope>/HANDOFF.md`，临时实验在对应 scratch。

## 有界续跑与停止

不恢复旧 keeper，不自动切模型，不建立无限重启。监督器在固定截止前按同一模型/同一会话有界续跑；完成、明确阻塞、连续无实质检查点进展或错误上限就停止。截止只禁止新轮，不粗暴打断保存/验证中的当前操作。

向本目录新建 `STOP_ALL`（内容可为空）只阻止后续轮次；向 `bNN/STOP` 新建文件只阻止对应通道后续轮次。不强杀当前 GUI 操作。需要立即停机应先让 Terra/附加器安全结束并确认日志，再处理进程。

## 边界

主树输入和现有修改只读，已记录 `prelaunch_snapshot.json`；新 worktree 无 junction，不提交、不推送、不重置用户文件。只由 Terra 操作桌面。观测 hook 不改参数/返回值、不强制验证通过、不改官方 exe、不绕 DRM。研究 FMF 不等于可靠交付，字段结构/语义/官方行为和 L1–L4 证据分开记录。

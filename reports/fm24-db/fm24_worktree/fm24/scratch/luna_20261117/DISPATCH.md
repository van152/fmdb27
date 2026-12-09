# luna 三路调度（2026-11-17 18:10）

用户授权：可派发 CLI 子代理 pi agent 的 `gpt-6-luna@CH-B`，最多 3 个并发。

## 实际启动

| 通道 | 模型 | PID | 工作树 | 任务 |
|---|---|---:|---|---|
| b62 | gpt-6-luna@CH-B | 37192 | `<work-root>\fm24_worktree\b62` | 变长表行语法解析（23 张） |
| b63 | gpt-6-luna@CH-B | 26048 | `<work-root>\fm24_worktree\b63` | 固定表业务区字段切分 |
| b64 | gpt-6-luna@CH-B | 39712 | `<work-root>\fm24_worktree\b64` | schema→DAT 对齐引擎修复 |

- 启动命令：`pi --model gpt-6-luna@CH-B --thinking high -p "<prompt>"`
- cwd 各自工作树，`-p` 非交互单轮，无 `--session-dir`（走 pi 默认会话位置）。
- 日志：`<work-root>\fm24\scratch\luna_20261117\<task>\logs\run_01.log`
- 任务书：同目录 `prompt.md`（= `common.md` + `<task>/task.md`）

## 分工边界（互不重叠）

- **b62**：只做变长表，不碰固定 stride 表、不碰 people_db
- **b63**：只做固定表业务区字段，不碰变长表，不按 schema 顺序硬填
- **b64**：只修 b59 的 schema 对齐引擎（读 b59 的实现但写自己树）

## 送达的关键基线

三路任务书共同包含：
- `INDEX.md` 与 6 份结构基线文档路径
- 通用行模板（`rdui@stride-13`、业务区 = stride-13）
- 表族结构（extra 是扩展区）
- 15 张表实体绑定
- t23 完整布局
- 修正值：t21 rdui@25 duni@29、t2 rdui@30 duni@34（早期误报 162/24 已纠正）

## 纪律

- 只写自己 worktree；主树/Documents/游戏目录只读
- 不提交、不推送、不改共享 codec_tables/master.json/README
- 不启动模型/子代理/GUI/Frida，不 attach
- 证据分级、未证保留 unknown、不用分布相关性命名

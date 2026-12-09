# 仓库布局与文件职责

## 稳定目录

| 路径 | 内容与处理规则 |
|---|---|
| `README.md` | 人类入口；不重复维护详尽状态 |
| `AGENTS.md` | 操作约束和接手规则 |
| `PROJECT_MAP.md` | 旧入口跳转，状态以 `docs/STATUS.md` 为准 |
| `docs/` | 当前状态、主题索引、路线、维护记录与历史入口快照 |
| `scripts/` | 正式工具、研究脚本和公共模块；暂保留同目录导入结构，以自动目录分组导航 |
| `reports/` | 领域报告、机读证据与工具运行数据；见该目录 README |
| `reports/reverse_engineering/decompiled/` | 原 `reports/function_*.c` 的静态伪代码；按原内容搬迁 |
| `reports/editor_schema/master.json` | Schema 机读真源，不因它位于 reports 而忽略 |
| `reports/editor_gen/replicate/codec_tables.json` | XML/wire 映射表，属于运行时数据，不应移走或一概忽略 |
| `scratch/<任务>/` | 新的一次性探针、查询 dump、比较批次与不可靠历史候选；不入 Git |
| `logs/` / `prompts/` | 历史与运行日志、任务书；固定路径保留，避免破坏外部调度引用 |
| `opensource/` | 发布规划与独立骨架，不等于整个研究仓库 |
| `archive/` | 只留盘的历史/备份数据；本次整理前快照也在这里 |

## 本次实际搬迁

- `reports/tmp_*` 与两个预设 ID provider → `scratch/invitation_20261117/diagnostics/`。
- `reports/editor_fmf/tmp_*` → `scratch/invitation_20261117/fmf_diagnostics/`。
- 旧国际邀请生成目录 → `scratch/invitation_20261117/legacy_fix/`，**仅历史研究，不作为可靠 FMF 交付**。
- `reports/function_*.c` → `reports/reverse_engineering/decompiled/`。
- `reports/ida_focus_results.json` → `reports/reverse_engineering/ida_focus_results.json`。
- 根目录 b47 交接 → `docs/history/HANDOFF_B47.md`。

逐项旧路径、新路径、大小和 SHA-256 见 [搬迁清单](maintenance/cleanup_20261117.moves.json)。原始 JSON 中记录的历史路径不批量改写；用清单找到当前文件，避免伪造原始证据。

## 为什么还保留一些 tmp 目录

`tmp_b36/` 含已跟踪的研究脚本与缓存，并被仓库外 worktree 引用；`tmp_b38/` 是现有 IDA 构建脚本的默认输出。其他 `tmp_b*/PROGRESS.md` 是各任务检查点。它们并非已确认可删除的垃圾，本次不强行挪动。

以后不再新增这种顶层临时目录。迁移旧目录必须单独核对脚本、历史命令和共享链接，不通过新建一批 junction 来掩盖路径问题。

## 受保护的原件与外部路径

- `input/`、`ida/`、`reports/editor_fmf/decrypted/`：本轮不清理、不改写。
- `resources_modding/`、`extracted/`：被工具直接读取，保留路径，不以目录名为由归档。
- `tools/`：工具及其子目录可能涉及共享链接，不递归清理。
- `<work-root>\fm24_worktree\`：共享工作树，本次不移除、不修改链接。
- 游戏安装目录、用户 Documents、`<work-root>\fm27\`：不在本次整理写入范围。

## Git 边界

跟踪代码、当前文档、静态伪代码、必要运行时索引及小型结论。临时输出、缓存、原始大数据和生成的 XML/DBC/FMF 默认只留盘。忽略日志并不移除已经跟踪的历史日志，也不删除磁盘文件。

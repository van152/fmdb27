# 2026-11-17 仓库整理记录

分支：`work/b55-repository-cleanup`。范围仅 `<work-root>\fm24`；不启动游戏/编辑器，不操作用户 Mod、其他仓库或共享 worktree。

## 整理原则

保留数据、保留原有未提交修改、先检查路径依赖、不穿透链接、不以忽略所有文件或删除历史来制造“干净”。

## 已做

1. 根 `README.md` 缩为入口；`AGENTS.md` 收拢操作约束；`PROJECT_MAP.md` 只作跳转。
2. 增加 `docs/STATUS.md` 单一状态来源、主题索引、布局说明和后续路线。纠正“字段已全解 / 只剩真机测试 / 回环就代表游戏可用”的过度说法。
3. 原入口完整快照放在 `docs/history/pre_cleanup_20261117/`；原 Git 状态、diff 和修改文件备份在 `archive/repository_cleanup_20261117/preexisting/`。
4. **126 组路径、164 个文件、268,615,105 字节**执行同盘重命名，搬迁前后逐文件 SHA-256 核对。没有删除或重编码研究数据。
5. 临时 parse/query/diff/validate 与 FMF 探针收进 `scratch/invitation_20261117/`；旧不可靠生成候选同样归档。
6. 86 份根目录反编译 `.c` 收进 `reports/reverse_engineering/decompiled/`；索引移到同主题目录。更新 `ida_focus.py` 输出路径、引用它们的报告生成器及当前专题说明；不执行 IDA。
7. 增加 `repository_inventory.py`：AST 读取脚本说明和本地 import，生成 `scripts/README.md`，可用 `--check` 检查过期。当前 114 个顶层 Python 文件，含模块和探针，不冒称 114 个可用命令。
8. `.gitignore` 收口新 scratch、动态日志和生成候选，保留 schema / codec 等运行时真源和研究结论。已经跟踪的历史日志不删除。
9. 修正回归重跑提示中的过期 `D:\tmp\fm24` 硬编码，改用实际工作区和 Python 3.12 命令。
10. 纳入用户“比赛已出现”的最新反馈；具体使用版本待确认，不把反馈扩张成所有字段、赛程或生成器已经验收。

## 刻意未动

- `input/`、`ida/`、`reports/editor_fmf/decrypted/` 原件。
- `resources_modding/`、`extracted/` 和已有机器索引的稳定读取路径。
- `tmp_b36/`、`tmp_b38/` 等有脚本、共享 worktree 或历史检查点依赖的旧目录；以后新临时任务改走 scratch。
- `logs/`、`prompts/` 的原始文件名，避免破坏外部调度路径。
- `.git` 历史、其他任务分支与共享链接；不强制合并、重置或清理他人工作。
- 历史 JSON/日志内的原始路径：不伪造重写，用搬迁清单解析旧→新位置。

## 核验

- 搬迁清单：[cleanup_20261117.moves.json](cleanup_20261117.moves.json)。164 个文件前后内容哈希一致。
- `repository_inventory.py --check`：目录与源码一致。
- 全部顶层 Python 文件 AST 解析通过，`fmedit.py --help` 可运行。
- 新入口 Markdown 本地链接核对通过；具体数量见 [路径核验](cleanup_20261117.checks.json)。核验范围不含保持原貌的历史快照和原始 JSON 路径。
- 完整离线回归：**12 PASS / 0 FAIL / 0 SKIP，183.3 秒**。见 [本轮回归结果](cleanup_20261117.regression.json)。
- 回归前保存了 2173 个当时存在的 tracked 文件；回归改写的 3 个运行报告已恢复为回归前工作树字节，不是恢复到 Git HEAD。见 [原有修改保全记录](cleanup_20261117.regression-preservation.json)。

完整离线回归重建了部分工作区缓存和内部格式测试产物，**不作为用户交付 FMF 的证明，也没有运行游戏**。本轮结果已另存，用户原有 tracked 运行报告与未提交修改得以保留。

## 如何找回或撤销搬迁

1. 查清单中每组 `from` / `to` 与文件哈希。
2. 确保没有程序正在写目标，确认 `from` 尚未被重新创建。
3. 核对 `to` 的内容与清单一致后，同盘重命名回 `from`；不要覆盖新文件。
4. 同步恢复 producer/consumer 的路径改动。不要用 `git clean` 或批量递归删除替代回迁。

根文档重写前全文有历史快照；整理前的未提交修改另有本地二进制 patch。备份只用于恢复相应文件，不得因此覆盖整理后新增的用户工作。

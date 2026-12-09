# 工作区重启恢复记录（2026-11-16）

## 事件

- **06:32:02** 系统重启，b36/b38/b39 相关进程全部中断。
- 最后文件写入 **06:24:57**（b36 位置/属性块探针）；最后提交 **06:09:32**（`eae3d8a`）。
- 重启前工作区已从 `D:\tmp\fm24` 迁移到 `<work-root>\fm24`，导致 worktree 链接与脚本绝对路径失效。

## 恢复动作

1. **worktree 修复**：`git worktree repair` 修复 `fm24-wtb36`、`fm24-wtmain` 的 gitdir；
   删除无独有提交、无大数据的冗余 `fm24-wtmain`。
2. **b36 未提交 WIP 归位**：9 个 IDA 日志、`scripts/ida_people_decompile.py`、
   `scripts/modding_people_fields.py`、`people_field_verify.json` 移入 b36 worktree；
   连同 60 个 `tmp_b36/` 探针提交为 `80c528b`。`tmp_b36/PROGRESS.md` 追加 P19
   （位置/属性块初探，**未定级**）。
3. **路径去绝对化**：26 处脚本硬编码 `D:\tmp\fm24` 改为
   `Path(__file__).resolve().parents[1]`；同步 README/AGENTS/TOOLS_INVENTORY/
   manifest_editor.json/regress.ps1。提交 `7629417`。
4. **回归复跑**：迁移后曾为 7/12 FAIL（zstandard 路径失效）；
   修复后 **12/12 PASS（149.9s）**，基线 workspace 已更新为 `<work-root>\fm24`。

## 当前状态

| 项 | 值 |
|---|---|
| main | `7629417`（已含 b37 合并 + 路径修复） |
| work/b36-people-fields | `80c528b`（P1–P19，未合并） |
| 工作树 | 主树干净；`fm24-wtb36` 干净 |
| 回归基线 | 12 PASS / 0 FAIL / 0 SKIP |
| L4 真机加载 | 仍为 0 项 |

## 已知遗留

- `reports/` 下的历史报告与 `prompts/` 仍保留旧的 `D:\tmp\fm24` 命令文本（快照性质，未批量改写）；
  重跑时请以 README 的新路径为准。
- b36 的 P19 只有观察记录，位置/属性语义尚未验证；`modding_people_fields.py`
  仍是 04:36 版本（称身高体重非明文），与 P12/P13 结论不一致，待收尾时重写。
- b38/b39 任务书已就绪但零产物，尚未启动。

# FM24 Modding 研究工作区

研究 FM24 编辑器数据、数据库字段和赛事规则，长期目标是代码化辅助编辑。**目前不是已经完整替代官方编辑器的成品。**

## 从哪里开始

| 你想做什么 | 入口 |
|---|---|
| 看实际能力、缺口与最新实测反馈 | **[当前状态](docs/STATUS.md)** |
| 找各主题报告和证据 | [文档索引](docs/INDEX.md) |
| 找脚本、用途与本地模块依赖 | [脚本目录](scripts/README.md) |
| 了解目录、临时数据和受保护路径 | [仓库布局](docs/REPOSITORY_LAYOUT.md) |
| 决定下一步研究重点 | [后续路线](docs/ROADMAP.md) |
| 由 AI 接手工作 | [AGENTS.md](AGENTS.md) |

状态只维护在 `docs/STATUS.md`，不再在多个入口复制“全解析 / 全验收 / 仅剩真机测试”等结论。

## 现在应怎样理解这个项目

- XML 读取、字段字典、格式研究和部分查询已有工具；**字段名称不等于完整行为语义**。
- schema、语义 diff、编码/解码回环是不同检查，不能替代游戏实际加载和跨赛季测试。
- **用户已反馈 FMF 生成器不可靠**。暂以 XML 为修改交付、以官方编辑器保存的产物为独立参照；不要把生成的 FMF 当可靠交付。
- 用户最新报告赛事在游戏里出现；具体使用版本仍待确认。详见[状态页](docs/STATUS.md#国际邀请赛事反馈)。

## 常用命令

PowerShell，固定使用 Python 3.12（本机 `zstandard` 扩展依赖 cp312）：

```powershell
cd <work-root>\fm24
py -V:3.12 -I scripts/fmedit.py --help
py -V:3.12 -I scripts/fmedit.py parse "<编辑器 XML>"
py -V:3.12 -I scripts/fmedit.py validate "<编辑器 XML>"
py -V:3.12 -I scripts/fmedit.py diff "<原 XML>" "<修改 XML>"
py -V:3.12 -I scripts/repository_inventory.py --check
py -V:3.12 -I scripts/run_regression.py
```

`run_regression.py` 是离线研究回归，会重建工作区内的部分缓存和测试产物，**不是游戏验收**。`encode` / `pack` / `replicate` 仍为研究能力，不作为当前推荐交付路径。

## 安全边界

- 默认只读游戏、用户 Documents、`input/` 和 `reports/editor_fmf/decrypted/`；未经明确授权，不启动游戏/编辑器或写入用户数据。
- 临时实验写入 `scratch/<任务>/`；结论文档、证据索引与运行时数据分别管理。
- 不穿透 junction/reparse point 做递归删除；不自动清理共享 worktree。
- 整理前已保存原有未提交修改；此次搬迁不删除研究数据，并保留 SHA-256 清单。

## 历史与整理记录

- [2026-11-17 整理说明](docs/maintenance/REPOSITORY_CLEANUP_20261117.md)
- [文件搬迁清单](docs/maintenance/cleanup_20261117.moves.json)
- [旧入口快照与交接](docs/history/README.md)
- [原调度停机记录](reports/qa/SHUTDOWN_RESUME_20261117.md)

`opensource/repo/` 是独立的开源发布骨架，不等于本研究工作区已经完成发布。FM27 研究位于仓库外 `<work-root>\fm27\`，本次不整理、不修改。

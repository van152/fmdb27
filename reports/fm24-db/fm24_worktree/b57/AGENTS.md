# AGENTS.md — AI 接手入口

## 必须先读

1. [README.md](README.md)：人类入口与命令。
2. [docs/STATUS.md](docs/STATUS.md)：**唯一当前状态来源**，先看能力边界和用户反馈。
3. [docs/REPOSITORY_LAYOUT.md](docs/REPOSITORY_LAYOUT.md)：受保护目录与搬迁规则。
4. 按任务查[文档索引](docs/INDEX.md)和[脚本目录](scripts/README.md)。

目标是代码化辅助 FM24 编辑与规则研究。不要把“全部资源字段已提取”“自家回环通过”写成“已完全替代编辑器”。

## 硬约束

1. **默认只读游戏和用户数据**：不启动游戏/编辑器，不写游戏安装目录、用户 Documents 或现有 Mod。只有用户对具体任务/目标路径的明确授权可放宽；不能外推到后续任务。
2. **保护原始输入**：`input/`、`reports/editor_fmf/decrypted/`、游戏安装资源、共享 IDA 原件只读。新输出默认只在本工作区。
3. **junction/reparse 安全**：不得跟随链接递归清理。确需移除含 junction 的 worktree，先核对目标并逐个只移除链接，再用 `git worktree remove`；禁止 `rm -rf` 或直接 `--force`。旧事故见 `reports/qa/RECOVERY_20261116.md`。
4. **已有修改归用户所有**：开始前检查 Git；不要 reset/clean/checkout 覆盖他人的未提交工作。整理前快照在 `archive/repository_cleanup_20261117/preexisting/`，不是恢复到 HEAD 的理由。
5. **当前不把 FMF 生成器当可靠交付**：保留代码与研究自检，但用户修改优先交付 XML，经官方编辑器保存；修复生成器需独立外部参照和运行验收。
6. **不得自动恢复代理/keeper/CUA 任务**：旧任务书、模型路由和停机信息只是历史上下文，不代表当前授权。不要因旧报告“待恢复”而启动进程。

## 证据与措辞

| 等级 | 含义 |
|---|---|
| L1 | 自家编码/解码/回环或构造数据自检 |
| L2 | 与独立 XML、官方产物或其他独立参照逐值对照 |
| L3 | exe 静态代码证据，须注明目标二进制、VA 和来源 |
| L4 | 编辑器/游戏实际测试；必须注明具体文件、版本、步骤与观察范围 |

- L1/L2 不证明赛事在游戏里生效；静态 0 ERROR 只覆盖已实现的检查。
- 用户实测反馈与助手亲自执行的测试分别记录；赛事可见、产生赛程、跨赛季正常不是同一验收项。
- 不再笼统复读“全工作区 L4=0”：最新反馈与范围见 `docs/STATUS.md`。
- 旧文档的“全解析 / 全验收 / 唯一剩余环节”是历史说法，不得当当前事实。

## 开发与验证

- 使用 Python **3.12**：`py -V:3.12 -I ...`。本机 `zstandard` 的 .pyd 是 cp312。
- 新脚本须有 `--help`，可用隔离模式运行；退出码 0 成功 / 1 检查未过 / 2 用法或致命错误。
- 临时实验统一写 `scratch/<任务>/`；不要再在根目录或 `reports/` 新建散落的 `tmp_*`。
- `scripts/` 暂不拆包：现有同目录导入与 `Path(__file__).parents[1]` 有依赖。新增/删除脚本后更新目录：

```powershell
py -V:3.12 -I scripts/repository_inventory.py
py -V:3.12 -I scripts/repository_inventory.py --check
py -V:3.12 -I scripts/run_regression.py
```

完整回归结果在 `reports/qa/REGRESSION_BASELINE.json`。有 FAIL 先调查；缺输入导致的 SKIP 必须说明，不得凑成全通过。回归会产生工作区测试产物，不得作为用户可用 FMF 的证明。

## Git 与搬迁

- 每任务建立 `work/b编号-短名` 分支；本轮整理为 `work/b55-repository-cleanup`。
- 不代提交其他研究任务和运行产物。提交只包含本任务确认的改动；脏工作树不强行合并。
- 提交信息 `feat/fix/docs/chore(范围): 摘要`。大数据不入 Git；字段真源和小型结论索引不能为“状态干净”而整体忽略。
- 物理搬迁前检查 producer/consumer 与链接依赖，保留旧→新路径和内容校验值。历史 JSON 的原始路径不伪造重写，按搬迁清单定位。

## 历史任务线索

- 停机/恢复：`reports/qa/SHUTDOWN_RESUME_20261117.md`。
- 原代理任务策略和入口全文：`docs/history/pre_cleanup_20261117/AGENTS.md`。
- b52 勘误仍适用：`vtable+640` 是 **byte offset 0x280 / slot 80**，不是 640 个谓词；任务书 `prompts/b52_resume.txt`。
- FM27 在 `<work-root>\fm27\`，不在本仓整理范围；无新增操作授权。

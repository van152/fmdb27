# AGENTS.md — AI 操作入口

本文件是任何 AI agent 进入本工作区的第一站。先读完本页再动手；人类入口是 [README.md](README.md)。

## 项目一句话

FM24 Modding 研究工作区，北极星 = **代码版 FM Editor**：用 `scripts/fmedit.py` 等 CLI 完全替代赛前编辑器的 GUI 操作。当前总装已通过 replicate 验收（两份真实档案语义 diff=0），数据库业务字段层 b41/b46/b47/b50/b51 已于 11-17 全部验收合并。唯一未验证环节是产物加载编辑器实测（**L4=0**，FM24 b49 + FM27 F5 两份 CUA 任务书齐备，等用户授权 6.1terra）。另有 FM27 双线在 `<work-root>\fm27\`（fm27main F0–F5 / fm27game_main G0–G6 均已收官，L4=0）。停机与恢复见 `reports/qa/SHUTDOWN_RESUME_20261117.md`（11-17 11:10 用户关机，keeper/3 通道已停、worktree 全干净）。

## 硬约束（违反即事故）

1. **只读游戏与用户数据**：不启动游戏/编辑器、不写游戏安装目录、不写用户 Documents、不改现有 Mod。所有写入只允许发生在本工作区内。
2. **不改受约束模块**：`input/`、游戏目录、`reports/editor_fmf/decrypted/`（replicate 的成员模板）一律只读。
3. **证据等级措辞**（README「证据等级口径」）：L1 自家回环 / L2 独立参照 / L3 exe 静态 / L4 真机加载。**报告里禁止把 L1 复读说成"验证通过"**；L4 目前全工作区 0 项，不得虚报。
4. **junction 安全**：清理含 junction 的 worktree 必须先逐个 `rmdir <junction>`（只删链接不删目标）再 `git worktree remove`；**严禁对含 junction 的 worktree 直接 `--force` 删除或 `rm -rf`**（2026-11-16 事故：主树共享数据被穿透删除，恢复记录见 `reports/qa/RECOVERY_20261116.md`）。

## 怎么验证改动（每次改完必跑）

```powershell
py -V:3.12 -I <work-root>\fm24\scripts\run_regression.py   # 全部自检 PASS/FAIL/SKIP 摘表（基线 12/12 PASS）
```

- **必须 Python 3.12**（`py -V:3.12`）：zstandard 的 .pyd 是 cp312，默认 3.13/3.14 会 ModuleNotFoundError。

- 基线快照：`reports/qa/REGRESSION_BASELINE.json`。有 FAIL 先修再提交；SKIP 要说明原因。
- 单项重跑：`python -I scripts/run_regression.py --only <id>`（基线 JSON 里有每项的 rerun 命令）。

## 常用命令（全部 `python -I` 可重跑，退出码 0 成功 / 1 数据未过 / 2 用法或致命错误）

```powershell
python -I scripts/fmedit.py --help                 # 9 个子命令总览
python -I scripts/fmedit.py parse <xml...>          # XML 全字段 dump
python -I scripts/fmedit.py validate <xml...>       # schema 校验（0 ERROR 标准）
python -I scripts/fmedit.py diff A B                # 语义 diff
python -I scripts/fmedit.py replicate <xml>         # 全链验收 XML→dbc→fmf→解码→diff
python -I scripts/fmedit.py query --list-tables     # .dat 只读探针
python -I scripts/fmedit.py presets --search 欧冠   # 预设库浏览（1,219 成员）
```

新脚本一律：`python -I` 可重跑、输出只写工作区、退出码遵循上述约定、`--help` 完整。

## 目录地图（git 跟踪范围见 .gitignore 头注）

| 路径 | 性质 | 说明 |
|---|---|---|
| `scripts/` | git 跟踪 | 全部工具链（105 个）；修改需过回归 |
| `reports/` 的 .md + 小 JSON | git 跟踪 | 结论与机读索引；大数据留盘 |
| `prompts/` `logs/` | git 跟踪 | pi 分支任务书（b1–b53）与运行日志；keeper 日志 `logs/keeper_20261117.log` |
| `opensource/` | git 跟踪 | 干净开源包骨架 + 脚本取舍清单（SCRIPTS_INVENTORY.md） |
| `reports/strongai_save/` 等大数据 | **只在盘上** | 解码产物，可按各报告重跑命令重建 |
| `ida/` `input/` | **只在盘上** | IDA 库与游戏副本；7 个 IDA 脚本默认依赖 `ida/editor.i64` |
| `archive/` | **只在盘上** | 退役轮/早期探针/已归档 tmp_* 产物（含 people bins） |
| `<work-root>\tools`（仓库内 `tools/` 为 junction） | **只在盘上** | 通用逆向工具，位置登记在 `tools/TOOLS_INVENTORY.md` |

## Git 约定

- 单仓 `main` + 任务分支：**每个任务开 `work/b编号-短名` 分支**（如 `work/b35-presetmap`），回归 PASS 后合回 `main`。
- 提交信息：`类型(范围): 摘要`，类型用 feat/fix/docs/chore/meta；正文写关键数字与边界。
- 大文件永远不进 git（.gitignore 兜底）；新出现的大产物先补 .gitignore 再提交。
- 基线 tag：`baseline-20261115`（整理时点，回归 12/12 PASS）。

## 任务派发（2026-11-16 晚起，用户指定；11-17 更新）

- pi `gpt-6-luna`（CH-B，xhigh，并发上限 3）+ pi deepseek/logfare·CH-G（互切后备，上限 2）+ 内置 GLM 子代理（FM27 双线）；`gpt-6.1terra` 专用于 CUA/L4，等用户授权才启动。openai provider 的 key 已失效，勿用。
- worktree 统一在 `<work-root>\fm24_worktree\b编号`；任务书 `prompts/b编号_名称.txt`，日志 `logs/pi_b编号*.log`。keeper v2 守护自动换轨（`fm24_worktree/.keeper/` 持久化），deadline 写死脚本内。
- 续聊用 `pi -c`；会话管理 `pi --session-dir`。11-17 11:10 用户关机已全停，恢复顺序与优先级见 `reports/qa/SHUTDOWN_RESUME_20261117.md`。
- 超长自主任务：任务书自带验收线与检查点要求，执行体不问用户、歧义走保守路线并记录。
- **b52 勘误**：`vtable+640` = byte offset 0x280 = vtable slot 80（一个虚方法槽），不是 640 个谓词；原"≥300/640"验收线作废，改为"3,711 张 vftable slot-80 全量结论"。先读 `prompts/b52_resume.txt`。

## 已确认关键事实速查

- afe. 容器：每成员 40 字节明文信封 + AES-128-CTR，**密钥在文件里**（`reports/editor_fmf/AFE_FORMAT.md`）。
- property = 字段四字符码大端（`reports/editor_gen/PROPERTY_MAP.md`）；lsop 0–5 语义已解（`reports/editor_gen/LSOP_SEMANTICS.md`）。
- 加看台 = 对空槽位（indx=4..7）做 `lsop=1` 字段更新，不是插入新条目。
- 游戏数据库 .dat 无加密层；`lookup(DBID)` 支持 table_21/25（`reports/DBDAT_FORMAT.md`）。
- 人员库业务字段：b36（已合入 main）解出身高/体重（22/22 验证）、DOB、合同到期 Pcex（249,701 人）、Pcti 预言机；文档 `reports/dbdat_decode/PEOPLE_FIELDS.md` + 机读 `people_field_map.json`。未解残余：位置/属性块、CA/PA 名称等 6 项，见 PEOPLE_FIELDS.md §未解清单。b41（11-17 合并）进一步给出位置向量部分解码 + PDxx 属性块**明确负结果**，并撤回 full-pop Pcti/Pcjd 计数。
- 数据库业务字段层（11-17 b46/b47/b50/b51 全部合并）：client_db 16 小表边界闭合 + name_table 三表行配对；大表 `table_2`=City（56,293×43B，rdui@+30）、`table_21`=Stadium、`table_25`=Competition、Club 新增 6 L2 字段、`table_extra_3` 用 ordinal+Cyfn 恢复 84,259 行边界；server_db 77 项普查（table_2=city 钉死）；summary.dat 逐槽穷尽负结果 + L3 writer 链、non_pl_hist_index 结构闭合。多为诚实负结果，详见 `reports/dbdat_decode/HANDOFF_B*`。
- FM27（`<work-root>\fm27\`，两条独立 git 仓）：`fm27main` 兼容层 F0–F5 全验收（tag `f0`~`f5-20261117`）——DBC v5/v6 同码异型、payload roundtrip 2/2 byte-exact、`game_db.dat` 是存在性哨兵非数据库、raw magic 契约 `.dat`=`tad.`/`.dbc`=`cbd.`/`.cfg`=`gfc.`/`.cmt`=`tmc.`、4 个 AFE v8 测试容器 + 官方 repack 2/2 byte-exact。`fm27game_main` 为 Unity IL2CPP（GameAssembly.dll + global-metadata.dat），G0–G6 收官。两线 L4=0，均只读 Z:、不启动游戏。

# 项目地图（导航页 · 常改）

> 这是一张**地图**，不是计划、不是决议。只回答"现在有什么、在哪、怎么用、眼下卡在哪"。所有状态都是**某日快照**，看到新证据就直接改这一页；别把它当定论，别在别处另写一份互相打架的"状态报告"。
> 最近更新：2026-11-17 11:10（停机快照）。

## 1. 这是什么

FM24 Modding 研究工作区。主线（北极星）：**用代码替代赛前编辑器 GUI 操作**。
红线：**只读游戏与用户数据**——不启动游戏/编辑器、不写安装目录、不写用户 Documents、不改现有 Mod；所有写入只在工作区内。AI agent 先读 `AGENTS.md`。

## 2. 一眼看现状

| 面 | 现状 | 去哪看 |
|---|---|---|
| 功能层 | 查询/生成/编码/打包/预设/批量/总装 8 层打通；回归基线 12/12 PASS（11-17 多轮复跑 154–156s） | `README.md`、`reports/qa/REGRESSION_BASELINE.json` |
| 数据库业务字段层 | 11-17 基本扫完并全部验收合并：b41 people 属性块（负结果）/b46 client_db 16 小表/b47 大表 table_2/3/21/25+extra_3/b50 server_db 77 项/b51 summary+history。多为诚实负结果 | `reports/dbdat_decode/HANDOFF_B4{1,6,7}.md`、`HANDOFF_B5{0,1}.md` |
| 静态逆向 | 主体完成；**b52 `vtable+640` 已勘误 = byte offset 0x280 = vtable slot 80（一个虚方法槽），不是 640 个谓词**，原"≥300/640"验收线作废、改为"3,711 张 vftable slot-80 全量结论"；b52 round 11 已提交 `5b55c4c`、剩 4 轮待续；crrp 枚举（Denuvo 虚拟化）、lsop 2/4/5 语料仍缺 | `reports/editor_gen/HANDOFF_B4{2,3}.md`、`prompts/b52_resume.txt`、`reports/qa/DISPATCH_20261117_AM.md` |
| 校验 | editor_preflight 9 条可跑；59↔9 映射已做（b42）；**只是构建期自检，不是验证**。b44 发现世界0.3.6 内联能跑（10,997/1 违规）但 CLI 链拒绝编码（`pitch_condition→dnoc`、`Tldi→idlT` 不在 `codec_tables.json`），按纪律记为已知能力差异 | `reports/editor_gen/VALIDATOR_PARITY_V2.md`、`reports/qa/DISPATCH_20261117_AM.md` |
| FM27 双线 | `fm27main` F0–F5 全验收（tag `f0`~`f5-20261117`，HEAD `9d7e932`；F5：`game_db.dat`=存在性哨兵非数据库、`gfc.` 契约、4 个 AFE v8 测试容器、官方 repack 2/2 byte-exact）。`fm27game_main` G0–G6 全收官（HEAD `839a71d`，IL2CPP 游戏逻辑；243 枚举参数候选 0 达三锚点、五规则 diff 两硬锚点）。G 线后续 A/B/C 三档待用户定 | `<work-root>\fm27\fm27main`、`fm27game_main`；`reports/qa/DISPATCH_20261117_AM.md` |
| 真机验证（L4） | **全工作区 0 项，唯一没闭合的环节**。FM24 b49（0.3.6 editor hook 口径）与 FM27 F5 CUA（load-acceptance scope）两份任务书齐备、READY-PENDING-AUTHORIZATION，只等用户授权 6.1terra；主会话不主动启动编辑器 | `reports/qa/PLAN_L4_REALMACHINE_20261116.md`、`L4_CHECKLIST_20261117.md`、`SHUTDOWN_RESUME_20261117.md` |
| 验证对象 | 用户 `<home>\Documents\Sports Interactive\Football Manager 2024\editor data\` 里的 `世界0.3.6.fmf`（11-16 13:36）/ `世界0.3.6.xml`（11-16 16:14）。旧 0.26.2/0.3.2 自制产物不再当验证对象 | 该目录（只读）；`reports/qa/SCHED_CUP_20261116.md`（0.3.6 赛程改动） |

> 证据等级口径（详情见 README §证据等级口径）：L1 自家回环 / L2 独立参照 / L3 exe 静态 / L4 真机加载。"通过/回环/0 ERROR"默认是 L1/L2，**不得说成 L4 验证通过**。

## 3. 目录地图

| 路径 | 跟踪 | 装什么 / 什么时候来 |
|---|---|---|
| `scripts/`（~105 py） | ✅ | 全部工具链。**总入口 `fmedit.py`**（9 子命令：parse/validate/diff/query/presets/gen/encode/pack/replicate）。新增脚本须 `python -I` 可重跑、退出码 0/1/2、`--help` 完整 |
| `reports/*.md` + 小 JSON | ✅ | 结论报告与机读索引（master.json / presets 索引为运行时必需） |
| `reports/editor_schema/` | ✅ | schema、枚举、编辑器校验规则静态总表（`EDITOR_VALIDATION_FULL.md`、`EXE_ENUMS.md`、`DB_TESTS.md`） |
| `reports/editor_gen/` | ✅ | 生成/编码/校验/语义分析的全部产出与 handoff（`VALIDATION_V4.md`、`XML2DBC.md`、`PROPERTY_MAP.md`、`LSOP_SEMANTICS.md`、`HANDOFF_B*`） |
| `reports/editor_fmf/` | ✅文档 + 留盘数据 | 容器格式（AFE/AOM/DBC）。`decrypted/`（replicate 成员模板、**勿动**）、`generated/`、`repacked/` 只留盘 |
| `reports/editor_presets/`、`dbdat_decode/`、`save_decode/` | ✅ / 留盘 | 预设语义、游戏 .dat 业务字段、存档写回 |
| `reports/strongai_rules/`、`strongai_save/` | ✅ / 留盘 | 引擎规则（Hex-Rays 伪代码）、强 AI 存档前沿（2.8G 解压件） |
| `reports/qa/` | ✅ | 回归基线、证据台账、事故恢复、当日进度/派工/规划、L4 相关清单；11-17 见 `DISPATCH_20261117_AM.md`、`SHUTDOWN_RESUME_20261117.md` |
| `prompts/` `logs/` | ✅ | pi 分支任务书（b1–b53）、运行日志；keeper 日志 `logs/keeper_20261117.log` |
| `input/` `ida/` | 留盘 | 游戏副本、IDA 库（7 个 IDA 脚本默认依赖 `ida/editor.i64`，坏库谁都不碰；`editor_merge_v2.i64` 归 b52） |
| `extracted/` `resources_modding/` | 留盘 | 游戏资源解包，可由 `modding_extract_*.py` 重建 |
| `archive/` | 留盘 | 退役轮、早期探针、已归档 tmp_* |
| `tmp_b36/b38/b4{1..7}/b5{0..3}/` `tmp_fm27_probe/` | 留盘 | 各分支/探针的临时产物，git 不跟踪 |
| `<work-root>\tools`（仓库 `tools/` 为 junction） | 留盘 | 通用逆向工具（IDA/Frida/Unicorn/Ghidra/capstone…），清单见 `tools/TOOLS_INVENTORY.md` |

## 4. 常用命令（PowerShell，先切 Python 3.12）

> **必须 `py -V:3.12`**：zstandard 的 .pyd 是 cp312，用默认 3.13/3.14 会 ModuleNotFoundError。

```powershell
py -V:3.12 -I <work-root>\fm24\scripts\run_regression.py          # 全部自检（基线 12/12 PASS）
python -I scripts\fmedit.py --help                              # 9 子命令总览
python -I scripts\fmedit.py parse <xml...>                      # XML 全字段 dump
python -I scripts\fmedit.py validate <xml...>                   # schema 校验
python -I scripts\fmedit.py diff A B                            # 语义 diff
python -I scripts\fmedit.py replicate <xml>                     # XML→dbc→fmf→解码→diff
python -I scripts\fmedit.py query --list-tables                 # .dat 只读探针
```

## 5. 几条硬约束（踩了是事故）

1. 只读游戏与用户数据；写入只在工作区。
2. `input/`、`reports/editor_fmf/decrypted/` 只读。
3. 证据等级措辞：L1 复读不得说成"验证通过"；L4 目前 0 项，不得虚报。
4. **junction 安全**：清理含 junction 的 worktree 先逐个 `rmdir <junction>`（只删链接不删目标）再 `git worktree remove`；严禁对含 junction 的 worktree 直接 `--force` 删或 `rm -rf`（11-16 穿透事故，见 `reports/qa/RECOVERY_20261116.md`）。
5. Git：单仓 `main` + 每任务 `work/b编号-短名` 分支，回归 PASS 后合回；大文件不进 git；基线 tag `baseline-20261115`。

## 6. 眼下活跃 / 未跟踪（2026-11-17 11:10 停机快照，随时变）

- **11:10 用户关机**：keeper 已 TERM、3 个 pi 会话已停、无残留进程、全部 worktree 干净。重启步骤与优先级见 `reports/qa/SHUTDOWN_RESUME_20261117.md`——注意 keeper deadline 写死 22:00（过期须先改）、b52 只剩 4 轮、恢复后 b52 第一件事按新口径（slot 80）收口。
- **在跑通道**（均已停机、无 HANDOFF）：b52 vtable slot-80 收口（round 11，`5b55c4c`）/ b44 preflight XML（round 16，`e31c3fd`）/ b45 lsop 语料（round 21，`upstream_saturated` 无成果；发现 `scripts/` 实际 105 个，原清单只覆盖 61）；b53 工程化收官阵地已就绪、未启动过。
- **FM27 双线**：F 线 F0–F5 全验收、F5 CUA 草案 READY-PENDING-AUTHORIZATION；G 线 G0–G6 全收官，后续 A/B/C 三档待用户定。
- **主树在途未提交**：0.3.6 国际邀请赛/超级杯修复（`reports/qa/INTL_INVITATIONAL_BUG_20261117.md`、`reports/editor_gen/fix_international_invitation/`、`comp_*.id_provider.py`、`tmp_*`）+ 5 个运行时回归产物；非 keeper 通道产出，调度侧不代提交、执行体不碰。
- `reports/qa/L4_*`、`PLAN_L4_REALMACHINE_20261116.md`：L4/editor hook 的规划与清单，尚未全部入库。

> 维护约定：状态变了改本页对应行 + 顶部日期；新增长期资产加一行目录；不要把"完成/作废/决议"写进本页之外的多处状态文档。

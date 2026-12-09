# 三路夜班派工登记（2026-11-17 凌晨，keeper 自动化）

调度侧：主会话（GLM 内置，主树 `e3c33cc`）。用户指令（00:19）：

- **CUA/L4 调试专用 pi `gpt-6.1terra`**（性能最好、贵，仅真机 CUA 用）；其余任务 = pi `gpt-6-luna` ×2-3 + 内置 GLM 子代理 ×1。
- 优先级：**数据库业务字段层全部解析完**（慢慢做，做到明天）→ 之后推进 FM27（`<work-root>\fm27\fm27main` + `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0`）。
- 没活自己找活。

## 现状核实（00:19–00:25）

- **b41 luna 会话已死**：无 pi 进程、`logs/pi_b41.log` 0 字节（假完成/中断形态）；worktree 完好（`5f42439` + 未提交 `scripts/modding_people_attrs.py`），PROGRESS 记到"下一步"。
- b44/b45 按 22:45 指令停跑中；恢复条件 = logfare 日配额 08:00 重置（现仍在配额枯竭窗口）。
- 前主会话 scratch 的 `retry_resume_v4.sh` 已随 scratch 清空消失，本轮重写守护。

## 本轮派工（00:30 起跑）

| 通道 | 执行体 | worktree | 分支 | 任务书 | 任务 |
|---|---|---|---|---|---|
| b41 | luna xhigh **续聊** | `fm24_worktree/b41` | `work/b41-attrblock` | `prompts/b41_attrblock.txt` + `b41_resume.txt` | people_db 属性块/位置向量续攻（P19 起点） |
| b46 | luna xhigh 全新 | `fm24_worktree/b46`（新建） | `work/b46-dbtables-small` | `prompts/b46_dbtables_small.txt` | client_db 16 张小表 + simple_vars + name_table 业务字段普查 |
| b47 | luna xhigh 全新 | `fm24_worktree/b47`（新建） | `work/b47-dbtables-big` | `prompts/b47_dbtables_big.txt` | 大表深攻 table_2/3/21/25 + table_extra_3 |
| F0 | 内置 GLM 子代理 | `<work-root>\fm27\fm27main`（新 git 仓） | — | Agent 派单 | FM27 兼容层 `fm27_compat.py` + 三件套冒烟（dat/dbc/schema） |
| b49 | pi `gpt-6.1terra` **未启动** | — | — | `prompts/b49_cua_l4_terra.txt` | CUA/L4 真机调试（0.3.6 口径；阶段 0 静态准备可先行，动态步骤待用户授权） |

luna 并发 = 3（上限 3）；b44/b45 由 keeper 于 08:00 自动续聊（45s 错峰）。

## keeper 守护（`keeper_v1.sh`，主会话 scratch）

- 5 通道统一管理：完成判据 = worktree `reports/dbdat_decode/HANDOFF_BXX.md` 存在；轮次上限 luna 15 / deepseek 30；deepseek logfare↔CH-G 互为后备（rc≠0 或日志 <200B 判失败切换）；全局 deadline 2026-11-17 22:00（此后不新起、等在跑进程自然结束）。
- 日志 `logs/keeper_20261117.log`；轮次日志 `logs/pi_b41*.log`（b41 覆盖旧 0 字节文件）、`pi_b46*.log`、`pi_b47*.log`、`pi_b4{4,5}_r*.log`。
- 状态持久化 `fm24_worktree/.keeper/`（round/pid/model/done），keeper 重启安全：fresh 只对 round=0 生效。
- 启动核实：00:30 三路 LAUNCH；00:32 三路 session jsonl 均在增长（b41 3.12MB 续聊成功，b46 336KB / b47 322KB 新会话）。

## 隔离规则（沿袭 2026-11-16 晚）

1. **表级分工**：b46 与 b47 表号不相交（b46=小表 0/5/6/7/8/9/10/18/19/22/23/27/35/41/47/56 + 辅助条目；b47=2/3/21/25/extra_3）；b41 只碰 people_db。
2. 主树 `<work-root>\fm24` 对执行体只读；worktree junction：archive/ extracted/ ida/ input/ resources_modding/ tools/（tools 内含 ghidra/jdk21/pip-cache/procmon/python/x64dbg 六个 junction）。
3. IDA 坏库 `editor.i64` 与 `editor_merge_v2.i64` 谁都不碰；exe 证据一律 `ida_focus.py --pe` 直读。
4. 不合并：各通道只在自己分支提交；合并由调度侧验收后执行。
5. FM27 F0 验收：三件套冒烟数字与考察报告对齐（或如实注明差异），全部 L1；FM24 工作区对 GLM 子代理只读（vendor 复制除外，目标在 fm27main 内）。

## 合并准入

- [x] b41：**已验收合并**（03:2x，main `5ba7684`）——位置向量部分解码（v2/v3 限定到可独立复核锚点）+ PDxx 属性块**明确负结果**（按任务书"穷尽负结果"路径交付）；附带 b36 数据源修正：basic ordinal→PID 修正 + **撤回 full-pop Pcti/Pcjd 计数**（旧数不可沿用，PEOPLE_FIELDS.md 已同步）。HANDOFF_B41 如实声明"未满足完整属性验收线"。
- [x] b46：**已验收合并**（03:2x，main `311cc47`）——16/16 表边界模型到 footer 闭合（10,716 行）、table_9/10 identity 251/251、name_table_{0,1,2} = 245,981/542,060/85,668 行且 main↔extra string_id 全匹配、simple_vars 34B 清点；selftest 13/13、16 表扫描 16/16 exit 0；**合并后 main 权威回归 12/12 PASS（155.0s）**。纪律抽查通过：未解压任何禁表、回归 junction 用后即删、无时间戳抖动提交。
- [x] b50：**已验收合并**（04:3x）——server_db 77 项普查（58 数值表：37 stride L1 候选/18 边界未解诚实分层/2 空表/1 全量消费）；entity 映射三档（confirmed: 2 city/3 club/24 team/25 competition；candidate: 7/8/10/41）；**table_2=city 钉死**（43B 行，row+1/+5 f32 全 56,293 行落在合理纬经度，DUNI 5=Ghent 交叉）；table_extra_3 模板锚定 L1 候选（84,259 ordinal 全配对）；table_extra_24 的 3 变动字节穷尽未命名（诚实负结果）。合并后 main 权威回归 12/12 PASS（154.4s）。
- [x] b47：**已验收合并**（05:1x，main `d7a84bf`）——**table_extra_3 行边界突破**（client ordinal + Cyfn@+4 年域恢复 84,259 行，拒绝 15 贪婪误命中、改正 13 位置；server 由 53,572/53,592 同序年值交叉）；Club 新增 6 L2 字段（Csnm/Cnti/Cbni/Cccn/Ccty/Cyfn）；table_2=City 完整布局（56,293×43B，rdui@+30/duni@+34/坐标@+1/+5）；9 行缺口根因=extra_3 终端 aux ordinals；table_25 仅 3 命名字段按"诚实负结果"分支交付；Csti 单样本候选不称 serializer。worktree 回归 4P/8S 是缺 ignored 输入，未绕过（纪律正确）；合并后 main 权威回归 12/12 PASS（155.9s）。
- [ ] F0：fm27main 三件套冒烟 + FM27_F0.md + AGENTS.md 骨架 + git 历史（交付物已在盘：FM27_F0.md / fm27_f0_smoke.json / fm27_schema_index.json，完成通知待到）
- [ ] b51/b52/b53：后继通道，未交付（b52 round 7 / b47 round 7 在跑）
- [x] 合并后 main 权威回归 12/12；证据措辞抽查：b41/b46/b50 均无 L1 冒充验证、无 L4 虚报

## 待办与风险

- ~~`VERIFICATION_ROUTE_20261116.md` 缺失~~ → **已解决**（01:10）：从被误 reset 的提交 `35bb01e` 恢复入库（`3ab05d5`）。
- ~~L4_CHECKLIST / L4_CUA_TASKBOOK 旧口径~~ → **已解决**（01:35）：新清单 [L4_CHECKLIST_20261117.md](L4_CHECKLIST_20261117.md)（0.3.6 hook 口径）入库；旧两份加"历史存档"头。
- PLAN 阶段 A 的 hook 骨架/`error_va_map.json` 已并入 b49 阶段 0（6.1terra 静态准备部分），主会话不再单列。
- luna 空响应（0 字节日志）风险：keeper 对 luna 仅记录 SUSPECT 并续聊重试，无 provider 后备（luna 无备选）；deepseek 有互切。
- 深夜/白天验收窗口：调度侧轮询 keeper 日志与 worktree PROGRESS，达标即验收合并；全失败通道按负结果验收。
- **并行工作流警示**：主树另有 0.3.6 国际邀请赛/超级杯修复的在途工作（`reports/qa/INTL_INVITATIONAL_BUG_20261117.md`、`reports/editor_gen/fix_international_invitation/`、`comp_*.id_provider.py`、`tmp_dbc_*`，01:35 时点未提交）——非本轮通道产出，调度侧不代提交、执行体不碰。

## 任务流水线（01:29 keeper 升级 v2，用户追问"还有什么超长任务"后扩编）

前驱交付即自动顶上，luna 并发≤3 天然不超载；deepseek 链 08:00 启动：

```
luna:  b41 属性块 ──→ b52 vtable+640 谓词映射 + 剩余2条引擎规则钉死（继承 editor_merge_v2.i64）
       b46 小表普查 ─→ b50 server_db.dat 77 项普查（排除 table_21/people/hist/lang/summary）
       b47 大表深攻 ─→ b51 summary.dat 字段语义 + non_pl_hist_index + 稀见 row_type
deepseek:  b44 preflight XML ─┐
           b45 lsop 语料 ─────┴→ b53 工程化收官（SCRIPTS_INVENTORY/opensource 包/fmedit 版本声明层）
```

| 后继 | worktree | 分支 | 任务书 | 验收要点 |
|---|---|---|---|---|
| b50 | `fm24_worktree/b50` | `work/b50-serverdb-census` | `prompts/b50_serverdb_census.txt` | 排除清单外每表行边界+字段；table_extra_24 的 3 变动字节钉死 |
| b51 | `fm24_worktree/b51` | `work/b51-summary-hist` | `prompts/b51_summary_hist.txt` | summary 字段表 ≥5 L2 或穷尽负结果；non_pl_index 结构 |
| b52 | `fm24_worktree/b52` | `work/b52-vtable-predicates` | `prompts/b52_vtable_predicates.txt` | 3,711 张 vftable slot-80 全量台账（原"640 谓词"验收线作废，见 10:45 勘误）；2 条引擎规则 L3 |
| b53 | `fm24_worktree/b53` | `work/b53-engineering` | `prompts/b53_engineering.txt` | ~100 脚本台账；opensource 自包含包；fmedit --version-info |

- keeper 状态机：`fm24_worktree/.keeper/`（round/pid/model/done 持久化，v1→v2 无缝接管，01:29 无重复拉起）。
- GLM 内置子代理链：FM27 F0（在跑）→ 完成通知后视结果派 FM27 F1（schema 索引 + 与 FM24 70 条目 diff）。
- 6.1terra 链：b49（待用户发起）→ L4 一致性达标后验证转纯脚本。

## 第三条线：FM27 游戏本体逻辑解析（01:40 用户指令新开）

- 用户指定：glm53 子代理；工作区 `<work-root>\fm27\fm27game_main`（已建）；对象 `<game-root>\Football Manager 27 v27.0.1`（只读）。
- 阵地性质：Unity **IL2CPP**——`GameAssembly.dll` 59.5 MB（native）+ `fm_Data\il2cpp_data\Metadata\global-metadata.dat` 15.7 MB（C# 全量元数据）。FM24 原生 C++ 逆向路径在此作废，换 Il2CppDumper 系工具链。
- 阶段：G0 元数据头解析与体量普查（自研 Python）→ G1 全量符号导出（Il2CppDumper 下载或自研兜底）→ G2 游戏逻辑命名空间地图（比赛引擎/转会 AI/赛程生成，与 FM24 ENGINE_RULES.md 概念对照，产出带 VA 机读地图 + 下阶段 20 方法优先清单）。
- 工具底牌：dotnet 8.0.404 + ilspycmd、Ghidra 12.2、IDA 9.4（ida_focus.py --pe）。红线：Z: 只读、不启动 fm.exe、下载工具进 vendor/ 独立目录验哈希、全部写入 fm27game_main。
- 登记：GLM 链更新为 F0（fm27main）∥ G0-G2（fm27game_main）双线，完成通知后各自评估 F1/G3。

## 03:30 战况（keeper + 两条 GLM 线）

- **b41/b46 交付并合并**（见合并准入）；b47 在跑（5.3MB 会话活跃）。
- keeper 流水线正常换轨：b46 完 → b50 自动顶上（03:0x 起 round 9）；b41 完 → b52 自动顶上（round 6）。两者都遭遇 luna 上游空响应（SUSPECT rc=1 size=107），keeper 续聊重试中，轮次上限内。
- glm53 线：G0-G2 验收（metadata v39 自研解析器 + fork dump 100% 覆盖 + game_plugin.dll=真引擎战略判定）→ G3 验收（interop ABI 11/11 闭合、game_plugin 无壳、90 锚点、12 规则函数五环证据链、`calculate_min_and_max_league_games` FM24 串逐字复现）→ **G4 进行中**（message 库扩容 lea 反查 + 规则函数全集批量反编译）。
- F0（fm27main）：交付物在盘（FM27_F0.md / smoke / schema_index），完成通知未到，暂不动。

## 05:3x FM27 双线里程碑

- **游戏逻辑线（fm27game_main，glm53）G0-G6 全部收官**：11 提交后 G6 再加 3 笔（341385a/9a34b9e/839a71d），self-loop 6/6。终局交付：243 枚举参数候选（11 域，如实 0 个达三锚点——需数据侧 label 反哺）、FM24 五规则逐项 diff（**同位硬锚点 ×2**：expected_games_range +7/+8、stage_array +448/+456）、F1 接口契约（editor_enum_matches 30 对 + field_name_matches 37 对）。未解 8 项移交（HANDOFF_G6 §5），三档建议：C 转 F1 为主 / B 归档 / A 仅全覆盖目标时立项（六槽虚谓词）。**后续节奏待用户定。**
- **F0（fm27main）验收通过**：三件套冒烟全 true（dat 31/31、dbc v5 zlib+AES 信封、schema 106 XML）；**实测更正考察报告两处**（AES 信封 41B、editor.fmf 为逐成员 direct Zstd）；tag `f0-20261117`；完成通知未送达但 PROGRESS 明确收工。
- **F1 已派**（同代理续跑）：字段级全量 diff + 15 硬枚举状态表 + 82 规则组 diff + 67 对接口验证。

## 06:1x b51/F1 验收

- [x] b51：**已验收合并**——summary.dat 结构完成（1,648,018 B 精确记账/54,087 delimiter），语义走"逐槽穷尽负结果 + L3 writer 链"分支（sub_140FF3840→sub_140035F10@0x140036b0b）；**non_pl_hist_index 结构闭合**（754,688 项、有效 ordinal=0..746542 完整置换、746,543 个 24B gap 范围、non_pl_hist_dt 2,465,900 工作行全检通过）；稀见 row_type 0/14 定级（诚实）；worktree 全量回归 12/12（临时 junction 用后即删、主树零写入——纪律范例）。
- [x] F1（fm27main）：**验收通过**，tag `f1-20261117`，gate 12/12——字段账平（2,951 同码同型+2 异型+354 新增+56 删除）；**nation.xml 414→63+377 拆分发现**（national team container.xml 新文件）；15 硬枚举修正为 **6 空占位+9 缺失**（考察报告 5+10 应更正）；G6 接口验证 field 37/37 成立、**editor_enum 0/30**（G6 词交集候选降级）；26/97 G6 候选可 label 定级。
- [x] F2 已派：germany.dbc(v6)→create a club.dbc(v5) 语义 roundtrip，FM24 replicate 金标准移植。

## 06:3x F2 验收 + F3 派发

- [x] F2（fm27main）：**验收通过**，tag `f2-20261117`——**payload roundtrip 2/2 byte-exact**（germany 5,493B / create a club 39,886B，SHA-256 与原文一致）；germany 79/79×7 字段树、create a club 439/439×6 字段树；关键发现：**v5/v6 同码异型**（duni uint64↔byte 常量、nwvl boolean↔utf8_string），v5 record 文法与 v6 同族但字段语义不可直接互套；root/envelope code 不在 F1 索引按缺口保留不猜。F3 建议采纳：暂不写 CUA 任务书（无容器级产物，早跑必假阴性）。
- [x] F3 已派（F3a+F3b 打包）：editor.exe 静态预检（FM24 锚点对照 + 产物形态判定）+ v6/v5 容器写入器（官方对照件 byte-exact repack / 最小修改件）+ Pre-CUA readiness checklist 一页。F3c/CUA 待 F3 完成且用户授权。

## 07:0x F3 验收 + F4 派发

- [x] F3（fm27main）：**验收通过**，tag `f3-20261117`——F3a：**91/91 锚点**、FM24 四门槛串全数在 FM27 定位（save-first/no-db/no-leagues/testing，VA 全变）、**统一错误输出 = `sub_1405F0670`**（47 调用点，FM24 `sub_140809040` 对应物）、UI/CLI/impl 三条标准测试链闭合；**产物形态关键差异**：tests folder 注册 .dbc/.dbs/.dat/.bak，`.fmf` 只在 add-on manager——**无 L3 证据表明 FM24 式 .fmf 被数据加载路径接受**；F3b：容器写入器 **2/2 byte-exact**（germany 1,244B / create a club 39,957B 对照件）+ 最小修改件 germany-rdui-plus1（1 处差异，fully consumed）；FM27 editor i64 建库 94,076 函数。
- [x] F4 已派：.dbc 进入路径静态闭合（目录协议/文件发现）+ FM27 CUA 任务书草案（DRAFT 待用户授权+终审，不执行）。

## 07:4x F4 验收 + F5 派发

- [x] F4（fm27main）：**验收通过**，tag `f4-20261117`——**Load Test 路径静态闭合**：AFE/FMF v7/v8 容器 + 必需成员 `game_db.dat` + `.cmt`（`sub_1401449F0`→容器头检查 `02 01`+magic+版本+byte8=0）；**comps_folder 更正**（`sub_1401DC330` 枚举的是 comps.dbc 竞争规则成员，非用户 editor-data DBC）；用户 `.dbc` 直入路径未闭合（诚实 L4 边界清单）；FM24↔FM27 目录协议对照表；CUA 草案 DRAFT/BLOCKED（Phase 0 打包前执行必假阴性）。
- [x] F5 已派（F 线收官阶段）：`game_db.dat`/`.cmt` 格式解析（对照 FM24 save_decode 资产）+ AFE/FMF v7/v8 测试容器构建器 + CUA 草案升级 READY-PENDING-AUTHORIZATION。

## 10:4x F5 验收（F 线收官，L4 前置条件全就位）

- [x] F5（fm27main）：**验收通过**，tag `f5-20261117`，HEAD `9d7e932`——**格式结论 L3 / 容器构建 L1 / 容器结构 L2 / L4=0**。
  - **`game_db.dat` 不是数据库**（更正 F4）：`sub_1401449F0` 只拼 `"game_db"+".dat"` 走容器虚拟方法 192 查成员、结果当布尔；`sub_140145380` 打开的是 `editor_initial_data.cfg`，不打开 game_db.dat。真正数据库引用 = `editor_initial_data.cfg`。
  - **`.cfg` raw magic `gfc.`**：由 `sub_140C7D490` 4CC 反序规则（`c0<<24|c1<<16|c2<<8|c3` 小端写）推出——`.dat`→`tad.`、`.dbc`→`cbd.`、`.cfg`→`gfc.`、`.cmt`→`tmc.`。假体：`02 01 "gfc." <u16 ver> 00 + u32 len + "27.0.0" + u8 type + flag(ver>=8) + flag2(ver>=9)`；`sub_1401CE640` 把 2/3/其他映射为 fmm/fmc/fm；`sub_1407955C0` 按版本匹配已安装库描述符。
  - **`.cmt` = FM24 `tmc.` 家族**（`03 01 "tmc."` + u16 version@6 + u32 count@8，记录从 12 起，变更列表 v3569，字段 `dtty|duni|prty|nwvl|vers|UpAC`）；FM27 无可观测样本，**4000 是推断值**（由 client_db v4000），3569 是 FM24 对照。
  - **4 个 AFE v8 测试容器**（A 控制件 366B / B +F3b dbc 1,670B / C +cmt4000 1,751B / D +cmt3569 1,755B）全部 `check` 通过：外层头 AFE v8 byte8=0、data_base=26、toc 合法、末尾 FMF v8、目录 direct-Zstd 无残余、成员 AES 全解密、`gfc.`+`27.0.0`+type4/flag1、成员顺序 game_db→initial_data→cmt→dbc。
  - **官方 AFE v8 重打包 2/2 byte-exact**（`世界0.26.2.fmf` 110,229B / `中国入欧洲.fmf` 24,614B），**独立 FM24 AFE 读取器交叉解析 4/4**（L2 格式参照），目录帧压缩字节复用。
  - **CUA 草案升 READY-PENDING-AUTHORIZATION（load-acceptance scope）**，并写明边界：Load Test 消费 `.cmt` 而非 `.dbc`，**不能证明 F3b `rdui+1` 语义**；用户 `.dbc` 直入路径仍未闭合。
  - 自检链：`fm27_test_container.py selftest` + A/B/C/D check 全 exit 0；F0-F5 各阶段 gate 全绿。
  - **L4 仍为 0**；editor/game 均未启动、未 attach。下一步只待用户授权 6.1terra。

## 10:4x 并行通道实况（keeper v2 自动运转）

### 10:45 调度侧勘误：b52 任务书"640 谓词"是笔误，已改正

- **错在任务书作者（主会话），不在执行体。** b52 任务书初版把 `vtable+640` 写成"640 个谓词函数没有逐项映射"，并据此设"≥300/640"量化验收线。实际 `+640` = byte offset `0x280` = **vtable slot 80**，指**一个**虚方法槽位。原始证据全是单数措辞（`VALIDATOR_PARITY_V2.md §6`、`EDITOR_VALIDATION_FULL.md:179` 均为"+640 谓词"，`sub_140981550` 反编译是 `(*(vtbl+640))(existing_stage)` 单次虚调用）。
- **后果**：b52 从 round 5 起持续搜索一张不存在的"640 项表"，8 轮耗在 `.debug` 96/762 与 `.reloc` 1,605/1,650 长数组的法证上。执行体从未把 byte offset 640 与 640 个函数混为一谈（`VTABLE_PREDICATES.md §1` 明确写了这一点，并拒绝冒充），纪律正确、方向被任务书带偏。
- **处置**：任务书改写为三层有界目标（3,711 张 vftable slot-80 全量普查 / #14 stage 类型门控 / 110 张非 stage 表的排除理由）；`b52_resume.txt` 加勘误前置段并要求把已做的负结果全部保留入 HANDOFF。派工登记验收栏同步改口径。
- **b52 已实际达成的部分（全部有效、无需重做）**：3,711 COL/vftable 重建、122 张含 slot-80 表的逐条记录、12 个 `*_STAGE` 类 slot-80 = 3 恒真（`VIRTUAL_CUP/LEAGUE/GROUP_STAGE` → `0x1400015e0` `mov al,1;ret`）/ 9 恒假（→ `0x1400015b0` `xor eax,eax;ret`）、**#14 定性为条件性类型门控而非无条件唯一性**（已闭环）、resolver 8 selector offset / 78 条 stage-family 指针、`STAGE-NAME-MISS`#49 与 `STAGE-ACH-NO-STAGE`#48 直接 XREF、两条 ranking 规则 L3 字段映射（1,236 注册项 + `ntms/cts1..6/levl/comp/mnsn/sbsn/strq`）+ 11 个次级 key compare site。

- **b52** round 11 在跑（luna）。r9/r10 推进的负面调查已归入上述勘误节（`.debug` run B = `_initterm` CRT 初始化数组 762/589/497；run A 96 项 triage → 21 项 floor-like helper、2 个 `cvttss2si` narrow-store、index80=`memcpy16`；`.reloc` 两段 end-exclusive 仅 1 LEA + 1 ADD）。这些**全部作为负结果保留**，不冒充任何谓词表。回归 12/12。
- **b44** round 13 在跑。r12 补上了任务书 route (a) 一直没做的那条验证——**内联 vs 显式 CLI 三步骤链逐条比对**：世界0.3.2 10,309/0 相等、世界0.26.1 10,053/0 相等、中国入欧洲 217/4 相等、**世界0.3.6 内联 10,997/1 违规 vs CLI 拒绝编码（不可比）**。拒绝原因是 `pitch_condition→dnoc`、`Tldi→idlT` 两个 code 不在 `codec_tables.json`，内联允许但 `xml2dbc.py` 回读校验拒绝——**这是「内联 vs 往返」永远发现不了的差异**，按纪律记为已知能力差异、未改 `xml2dbc.py`。回归 preflight_xml 项 +36s（总 203s），反向验证（人为少算违规→退出码 1）已做。
- **b45** round 16 在跑（r14/r15 遇 CH-G upstream_saturated + logfare rc=1 空响应，keeper 已互切重试）。已推进到子目标 B 脚本清单核对：`scripts/` 实际 **105** 个（原清单只覆盖 61，漏 44），进包脚本 `--help` 21/21 exit 0，4 个脚本仍写旧路径 `D:\tmp\fm24`，5 处清单缺陷已修（`modding_db_names` 缺 `lang_update_layer`+`modding_ltf` 依赖等）。
- **b53** 尚未建 worktree（keeper 按 `CH_PRED[b53]=b45` 门控，等 b45 HANDOFF）。
- 三通道均无 HANDOFF；主树对执行体只读纪律抽查无违规（b44 把写 `reports/editor_fmf/` 的路径改为进程内调用写 `tmp_b44/`，b52 junction 用后即删）。

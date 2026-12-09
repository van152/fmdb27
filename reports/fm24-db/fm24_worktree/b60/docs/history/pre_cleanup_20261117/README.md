# FM24 Modding 研究工作区

只读研究工作区：不启动游戏、不写游戏安装目录、不修改现有 Mod。所有结论以"本机安装 + 静态证据"为限。

**AI agent 请先读 [AGENTS.md](AGENTS.md)**（硬约束/验证方法/命令配方/分支约定）。

## 当前主线（北极星：代码版 FM Editor）

**目标：可完全替代赛前编辑器界面操作的代码工具链。**

```
浏览/查询层   ← ✅ ⑦⑦b .dat 读取器（table_21/25/41 + lookup）｜b12 名称索引（114 真名）
             ✅ b14 俱乐部↔球场关联（Team.Tsti→table_21 rdui，14+ 俱乐部交叉验证）｜b15 多档案叠加（53 组重复键确定性候选算法+回测；合并视图未证实）
规则设计层   ← ✅ ④规则模板库 + ②枚举表 + schema（3009 字段/304 枚举）
校验层       ← ✅ ⑤校验器 v3（Ssds 插入拦截，property 码 108/108）
生成层       ← ✅ ⑤生成器 + ⑥b 编码器（12/12 字节级）｜b11 发号规则（vers=库版本 3569）
             ✅ b16 预设大容器增量映射（occurrence 口径高置信 69.4%，6 容器达标，验收阈值≥5/≥60%）
打包层       ← ✅ ⑥ afe. 写入器（3/3 逐字节复刻）+ ⑥b DBC 编码
官方模板层   ← ✅ ⑨预设语义（1,219 成员）→ 转换层（欧冠/英超/足总杯 0 ERROR）
批量产品层   ← ✅ b10 原型（大庆）→ 32 球场批量实测包（384 条 0 ERROR）
总装 ⑩      ← ✅ fmedit.py 统一 CLI；replicate 世界0.3.2/中国入欧洲 语义 diff 全 0（北极星验收）
数据字段层   ← ✅ b41/b46/b47/b50/b51（11-17 全验收合并）：people 属性块、client_db 16 小表、大表 2/3/21/25+extra_3、server_db 77 项、summary+history；大量诚实负结果
实测环       ← ⚠️ 唯一未验证环节：L4 全工作区 0 项。FM24 b49 + FM27 F5 两份 CUA 任务书齐备，等用户授权 6.1terra
```

**目标：脚本化解析 FM24 赛前编辑器，拿出全部字段。**

**Editor 彻底解析战役（2026-11-16 启动，已收口并合入 main）**：b38 editor.exe 可执行体全解析（PE 基线/.rdata-.reloc 装码之谜/子系统地图/crrp 终攻）｜b39 行为链收口（special folders.xml 资源全景编目、lsop 2-5 执行器细读、多档案合并视图终攻、校验器等值表）｜b36 people_db 业务字段（PEOPLE_FIELDS.md + 机读映射，22/22 验证）｜b37 存档写回链。四路均已 `--no-ff` 合入 `main`（b37 先行，随后 b38 `8785ba0`、b39 `6ca4899`、b36 `209d7ff`），合并后权威回归 12/12 PASS；准入与合并记录见 `reports/qa/DISPATCH_20261116.md`。任务书：`prompts/b3{6,7,8,9}_*.txt`。仍留盘的缺口：crrp 枚举（Denuvo 虚拟化未解）、lsop 2/4/5 无语料、多档合并视图未证实、L4 真机加载 0 项。

**数据库业务字段层战役（2026-11-17 全部验收合并）**：b41（people 位置向量部分解码 + PDxx 属性块明确负结果，附 b36 撤回 full-pop Pcti/Pcjd 计数）｜b46（client_db 16 小表边界模型 16/16 + name_table 三表 245,981/542,060/85,668 行 + simple_vars 34B）｜b47（table_extra_3 行边界突破：client ordinal+Cyfn 恢复 84,259 行；Club 6 新 L2 字段；table_2=City 完整布局 56,293×43B）｜b50（server_db 77 项普查，table_2=city 钉死）｜b51（summary.dat 逐槽穷尽负结果 + L3 writer 链；non_pl_hist_index 结构闭合 754,688 项；稀见 row_type 0/14 诚实负结果）。交付多为"结构闭合 / 诚实负结果"，不是字段语义已验证；详见 `reports/dbdat_decode/HANDOFF_B*`，派工与验收见 `reports/qa/DISPATCH_20261117_AM.md`。

**FM27 双线（2026-11-17，`<work-root>\fm27\`）**：`fm27main` F0–F5 全验收（tag `f0`~`f5-20261117`，HEAD `9d7e932`）——容器/BCF/schema 兼容层、字段级 diff、payload roundtrip 2/2 byte-exact、91/91 锚点、v6/v5 容器写入器 byte-exact、`game_db.dat` 存在性哨兵 + `gfc.` 契约 + 4 个 AFE v8 测试容器 + 官方 repack 2/2 byte-exact；L4=0，CUA 草案 READY-PENDING-AUTHORIZATION。`fm27game_main` G0–G6 全收官（HEAD `839a71d`，Unity IL2CPP 游戏逻辑线）——243 枚举参数候选（0 达三锚点）、FM24 五规则 diff 两硬锚点、F1 接口契约；后续 A/B/C 三档待用户定。两仓均只读 Z:、未启动游戏/编辑器。

1. 先读 [Mod 可行性报告](reports/MODDING_FEASIBILITY.md)（能力边界总览）。
2. 再读 [编辑器字段 Schema 报告](reports/EDITOR_SCHEMA.md)。
3. 详细数据见 `reports/editor_schema/master.json`（3009 个字段代码、304 张枚举表、32 个实体定义、79 个规则组文件）。

## 目录结构

git 只跟踪代码与文档（约 33MB）；大数据只在盘上、可按各报告重跑命令重建（规则见 `.gitignore` 头注）。

| 路径 | 跟踪 | 内容 |
|---|---|---|
| `AGENTS.md` | ✅ | AI agent 操作入口（硬约束/验证/命令/分支约定） |
| `reports/*.md` + 机读索引 | ✅ | 主报告与小型 JSON（master.json/presets 索引为运行时必需，白名单跟踪） |
| `scripts/`（105 个） | ✅ | 工具链：fmedit 统一 CLI、格式读写、校验生成、IDA 静态分析；11-17 b45 清点发现实际 105 个（原清单只覆盖 61） |
| `prompts/`、`logs/` | ✅ | pi CLI 分支任务的提示词与运行日志（b1–b53；3 路夜班 + keeper v2 自动换轨） |
| `opensource/` | ✅ | 干净开源包骨架（repo/）+ 脚本进包取舍清单（SCRIPTS_INVENTORY.md） |
| `tools/*.md` | ✅ | 逆向工具柜清单（TOOLS_INVENTORY.md：IDA/Unicorn/Frida/x64dbg/Procmon/Ghidra+JDK21） |
| `reports/strongai_save/`、`save_decode/` 等 | 留盘 | 强 AI 存档前沿工作区（2.8G 解压件）、save 解码样本 |
| `reports/editor_fmf/decrypted/` | 留盘 | afe. 解密原件（replicate 的成员模板，**勿动**） |
| `reports/editor_data/`、`editor_presets/`、`editor_gen/` 大产物 | 留盘 | tree/fields dump、1,219 预设解码件、parse/validation 批产物 |
| `ida/`、`input/` | 留盘 | IDA 数据库（fm.i64 2.4G + editor 4 库）与游戏副本；7 个 IDA 脚本默认依赖 `ida/editor.i64` |
| `extracted/`、`resources_modding/` | 留盘 | 游戏资源解包（modding_extract_*.py 可重建） |
| `archive/` | 留盘 | 退役静态分析、早期探针、2026-11-15 整理归档的 tmp_hist/tmp_ltf/tmp_summary/people_bins |
| `<work-root>\tools`（仓库内 `tools/` 为 junction） | 留盘 | 通用逆向工具与 zstandard 0.25.0 |

## 常用重跑命令（PowerShell，只写工作区）

```powershell
python <work-root>\fm24\scripts\modding_extract_editor.py      # 提取编辑器资源包
python <work-root>\fm24\scripts\modding_editor_schema.py       # 重建 schema 主索引
python <work-root>\fm24\scripts\modding_editor_xml.py          # 解析 editor data 全部 XML
python <work-root>\fm24\scripts\modding_editor_fmf.py --extract # 解 afe. 容器
python <work-root>\fm24\scripts\modding_extract_xml_packs.py   # 大包中只抽文本资源
python <work-root>\fm24\scripts\run_regression.py              # 一键回归：全部自检 PASS/FAIL/SKIP 摘表（基线 reports/qa/REGRESSION_BASELINE.json）
```

## 任务派发策略（用户指定，2026-11-17 更新）

- 并行结构：**pi `gpt-6-luna`**（CH-B，并发上限 3）+ **pi deepseek/logfare·CH-G**（互切后备，上限 2）+ 内置 GLM 子代理（FM27 双线）；`gpt-6.1terra` 专用于 CUA/L4 真机调试，**等用户授权才启动**。
- keeper v2 守护自动换轨：前驱交付即顶上；轮次上限 luna 15 / deepseek 30；deadline 写死在脚本里（11-17 停机时为 22:00）。状态持久化 `fm24_worktree/.keeper/`，重启安全。11-17 11:10 用户关机已全停，恢复步骤见 `reports/qa/SHUTDOWN_RESUME_20261117.md`。
- 有任务结束时补位：优先 pi；GLM 子代理适合需要过程监控/随时纠偏的任务。
- 已在跑的会话延续任务用 pi `-c` 续上下文，不迁移执行器。
- **b52 勘误（10:45）**：`vtable+640` 是 byte offset `0x280` = vtable slot 80（一个虚方法槽），**不是 640 个谓词**；原"≥300/640"验收线作废，改为"3,711 张 vftable slot-80 全量结论"。见 `prompts/b52_resume.txt`。

pi CLI 并行长任务（gpt-6-luna@CH-B，注意 openai provider 的 key 已失效）：

```powershell
cd <work-root>\fm24
pi --model gpt-6-luna@CH-B --thinking max --name "分支名" -p "$(cat prompts\任务书.txt)" > logs\输出.log 2>&1
pi --session-dir 查看会话；续聊用 pi -c "追加指令"
```

## Git 约定（2026-11-15 起生效）

- 单仓 `main` + 任务分支：每个任务开 `work/b编号-短名`（如 `work/b35-presetmap`），回归 PASS 后合回 `main`
- 提交信息 `类型(范围): 摘要`（feat/fix/docs/chore/meta）；大文件永不进 git，新大产物先补 `.gitignore`
- 基线 tag：`baseline-20261115`（整理完成时点，回归 12/12 PASS）
- 本仓仅本地，未配远程

IDA（退役轮验证过的调用方式，供逆向分支复用）：

```powershell
$env:IDADIR = '<ida-root> Professional 9.4'
$env:PYTHONPATH = '<ida-root> Professional 9.4\idalib\python'
python -u scripts\ida_focus.py <十六进制VA>
```

## 用户实测清单（编辑器加载测试，唯一未验证环节）

| # | 产物 | 预期 |
|---|---|---|
| 1 | `reports/editor_fmf/repacked/世界0.26.2-repacked.fmf` | 与原件逐字节相同，必过 |
| 2 | `reports/editor_fmf/generated/世界0.26.2-records-roundtrip.fmf` | 端到端回环件 |
| 3 | `reports/editor_gen/replicate/世界0.3.2-replicated.fmf` | 语义 0 差异复刻件 |
| 4 | `reports/editor_fmf/generated/大庆-边角看台-proto.fmf` | 单球场 20 条看台更新 |
| 5 | `reports/editor_gen/batch_corner_stands/批量-世界0.3.2-边角看台.fmf` | **32 球场 384 条**（indx=1/3/5/7, capc 500-1300, exis/seat=true），加载步骤见同目录 `实测说明.md` |

测试时建议把原 `世界0.3.2.fmf` 移开避免叠加干扰（多档案叠加语义 b15 在解）。若被拒，按 `实测说明.md` 的 6 项清单采集信息。

> 2026-11-17 状态：以上 L4 实测仍未执行，**全工作区 L4=0**。已备好两条待授权路径——FM24 b49（`prompts/b49_cua_l4_terra.txt`，世界0.3.6 / editor hook 口径）与 FM27 F5 CUA（`<work-root>\fm27\fm27main`，load-acceptance scope），均只等用户授权 `gpt-6.1terra`；主会话不主动启动编辑器。清单见 `reports/qa/L4_CHECKLIST_20261117.md`、`PLAN_L4_REALMACHINE_20261116.md`。

## 证据等级口径（2026-11-15 QA 整改统一）

reports/ 下所有报告的"验证/确证/实锤/通过"措辞按以下四级归类；报告内标注等级或写明口径时以此为准，未标注的默认按其上下文归入最低适用级（通常 L1），不升级表述：

| 等级 | 含义 | 典型例子 |
|---|---|---|
| **L1** | 构造字节 / 自家解码器复读：用本工作区自己的 encoder/decoder 对字节做往返或复读，没有独立参照 | encoder 12/12 回环、AFE 重打包 3/3 成员复读、`table_21` 全表 rdui/duni 校验、自检 selftest |
| **L2** | 与独立参照等值：与 XML、官方档案（如 `Stadium improvements.fmf`）、或外部真实事实（日历/城市坐标）逐值对上 | `.3.2` DBC vs 同 stem XML 10,309/10,309、官方 frame 参数复现 1/1、大庆坐标交叉验证 |
| **L3** | exe 静态证据（VA）：从 `input/fm.exe`/`input/editor.exe`（或其 IDA 库）反汇编/字符串/指针表得到的证据；来源与重放登记见 [reports/qa/IDA_PROVENANCE.md](reports/qa/IDA_PROVENANCE.md) | `sub_1449A06C0` Ssds 访问 helper、`.rdata` 枚举表、规则字符串引用 |
| **L4** | 游戏或编辑器实际加载验收：产物被 FM24/Pre-Game Editor 真实接受 | **全工作区目前为 0 项**——见"用户实测清单"，是唯一未验证环节 |

注意：L1 的"byte-exact/回环通过"只证明自家工具链自洽；L2 才是对外部参照的等值；L3 只是"游戏代码里存在这样的处理逻辑"，不是运行时行为；跨级混称（例如把 L1 复读说成"验证通过"而不注明口径）视为措辞缺陷，发现即收紧。

## 已确认的关键事实

- 编辑器数据 XML：嵌套 `record/list` + 类型化元素（integer/string/boolean/unsigned/large/...），用户「世界」系列单文件可达 7 万+ 字段。
- 编辑器数据 .fmf：魔数 `02 01 "afe." 08 00 00`；每成员 40 字节明文信封（key 长度+IV 长度+AES-128 key+CTR IV），body 为 AES-128-CTR，**密钥就在文件里，无全局密钥**；exe 侧例程已定位（`sub_144067A80` 解析信封、`sub_144068C00` 建流），见 [AFE_FORMAT.md](reports/editor_fmf/AFE_FORMAT.md)。
- **官方也用同一套加密**：游戏 `data/Stadium improvements.fmf` 是 SI 官方 afe. 档案，已解密（见 `official_index.json`）：16,024 条 db_changes 全部消费，其中 **15,319 条 Ssds 看台记录覆盖 1,227 座真实球场**（olvl 含 indx/exis/capc/iuse/seat/roof 等 12 字段快照）——官方记录形状的基准语料。
- DBC 全家：编辑器 v6 mode0（zstd）、永久 v6 mode1（AES 信封+4 字节前缀）、v5（zlib）、comps 外壳 v4 mode2（内嵌 FMF）、**预设成员 v4 字段流**（flags+root+字段，1,178/1,178 全字节耗尽，见 [PRESET_SEMANTICS.md](reports/editor_presets/PRESET_SEMANTICS.md)）；编码器 12/12 字节级回环（`modding_encode_dbc.py`）。
- **property = 字段四字符码大端打包**（1400071283=0x53736473="Ssds"），108 个观察码 0 未解，见 [PROPERTY_MAP.md](reports/editor_gen/PROPERTY_MAP.md)；校验器 v3 据此拦截 Ssds 插入违规（`db_change_add_to_no_add_list`）。
- 游戏数据库 .dat：`tad.` v3569 + 内嵌 FMF + zstd，**无加密层**；`lookup(DBID)` 支持 table_21 球场（大庆 23318212→row 18795，坐标交叉验证）与 table_25 比赛，见 [DBDAT_FORMAT.md](reports/DBDAT_FORMAT.md)。
- 加边角看台的正确形状 = **对既有空槽位（indx=4..7）做 lsop=1 字段更新**（官方档案同款），不是插入新条目（allow_add=false 拒绝）。
- 编辑器资源链：`comp editor.fmf`（主 schema）+ `database/resources.fmf` + `sitoolkit.fmf`；15 个资源中缺失的枚举表已从 editor.exe 逆向恢复 14 个（1 个 crrp 被 Denuvo 虚拟化未解），见 [EXE_ENUMS.md](reports/editor_schema/EXE_ENUMS.md)。
- 枚举显示名称需语言包（本机未安装，仅 example.ltf 模板），值为 null 的仅有显示名，枚举键与数值完整。

## 历史轮次

- 退役修改器静态分析：已停止，产物在 `archive/retirement_static/`（说明见其中 STATIC_ANALYSIS.md）。
- 资源/数据可行性调查：结论与材料见 [MODDING_FEASIBILITY.md](reports/MODDING_FEASIBILITY.md)。

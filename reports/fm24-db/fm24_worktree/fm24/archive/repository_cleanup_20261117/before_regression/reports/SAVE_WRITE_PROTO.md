# FM24 存档写回链现状与原型（b37）

> 证据等级口径见 README「证据等级口径」。本文出现的每个环节都显式标注 **L1 / L2 / L3 / 未知**；**L4 = 0**——没有任何产物被 FM24 真实加载过，本工作区也不允许启动游戏/编辑器。凡"可重建 / 可行 / 原型"字样都不含"游戏接受"含义。
>
> 上游文档：`reports/save_decode/SAVE_FORMAT.md`（读取格式）、`reports/SAVE_WRITE_REQUIREMENTS.md`（写侧要求）、`reports/save_decode/IDA_LOAD_CHAIN.md`（L3 调用链）、`reports/dbdat_decode/EXTRA_TABLES.md`（extra 表结案）、`reports/save_decode/GAME_INFO_FIELDS.md`（`game_info` 25–257 普查）、`reports/save_decode/cmt_replay_matrix.json`（CMT 风险机读件）。

## 0. 一句话结论

**容器层写回闭环已经打通并自证**：`scripts/save_write.py` 能在四份真实存档上做"空编辑回环"——除目标成员外**逐成员压缩帧字节完全相同**，全部成员**解压内容 SHA-256 一致**，目录重解析通过，所有帧满足"单帧 + XXH64 派生 checksum + window 1 MiB + dict 0 + 未声明 content size"的导出契约。**高层加载链在本轮从"未定位"推进到"L3 连上 magic→头→派发→容器解析，但成员级 dispatch 与运行时记录对象仍是断点"**。L4 仍为 0。

## 1. 写回链现状图（逐环节标注）

| # | 环节 | 状态 | 证据 | 备注 |
|---|---|---|---|---|
| 1 | 源存档只读复制到 `samples/` | **L1 完成** | `modding_read_save.ensure_save_copy`；四份样本 SHA-256 登记 | 源存档与用户 Documents 从未被写 |
| 2 | `.fm` 外层头（9B magic / `u64@9` / `u64@17` / `byte@25`） | **L1 + L3** | 四样本全量解析（L1）；`sub_1418BDB40` 逐字段读取与 `sub_1418C0110` 头构造（L3，见 IDA_LOAD_CHAIN §2） | `@25` 语义只到"容器标志字节，被存进对象 +90" |
| 3 | 目录 Zstd frame 解析（递归节点 + 5×u64 固定区） | **L1 完成** | 四样本 1,092/1,126/1,122/1,120 条全量消费；`walk_directory()` 记录每个条目的 40 字节记录位置 | 无 per-entry hash/type 字段 |
| 4 | 成员 Zstd 帧解压 + checksum 校验 | **L1 + L3** | 4,460/4,460 帧解压通过（L1）；fm.exe 的 XXH64 派生 32 位 checksum 比较路径（L3，`sub_1452A6080`） | 重压必须重新生成 checksum |
| 5 | 成员压缩帧重建 | **L1 完成（可复现）** | `save_write.py` 用 `level-2` 族参数 + `window descriptor 0x50` 归一化；**764/1,092** 成员的原始帧可被逐字节复现（其余仅分块/编码不同、解压内容逐字节一致），复跑 `python -I scripts\save_write.py --audit-recompress` | 目录帧：level 2 压缩块与原件逐字节相同（仅 WD 字节被 zstd 下调，归一化后即完全一致） |
| 6 | 目录重建（改 offset/packed/unpacked，重压目录帧） | **L1 完成** | 空编辑 + `--patch` 两种模式都通过逐成员校验 | `time1/time2` 原样保留 |
| 7 | TOC 重解析 + 全成员校验 | **L1 完成** | `python -I scripts/save_write.py --selftest` 8/8 检查项 PASS（四样本） | 逐成员解压 SHA-256 全等 |
| 8 | `game_db.dat` 语义（表/记录布局） | **部分未知** | 表 21 类 181 B 行区（21,064 行）与 82 B stride 记录区（136 段）可扫到（本轮独立复现）；完整表目录/记录族未恢复 | 见 EXTRA_TABLES.md §6 |
| 9 | `memory_pools.dat` 是否覆盖写入 | **L1 阴性 + 未知** | 四样本严格按 pool/type 计数结构解析，非对象堆快照；是否在加载期回写字段未知 | 首轮原样保留 |
| 10 | `game_info.dat` 25–257 指纹 | **L1 阴性** | 六项探针（长度/SHA-256/前 16 字节/压缩长度/存档长度）在 `game_info` 内 0 命中 | 见 GAME_INFO_FIELDS.md §4 |
| 11 | `person_db_changes.cmt` 加载期重放 | **L3 结构性证据 + 语义未知** | 加载函数 `0x1431E3F50`（`load_game_oldest_version` 的第一个直接调用）引用 `.cmt` 并遍历返回条目调用 vtable 方法（L3）；10,646 条记录 100% 消费到 EOF（L1）；5,261 个 duni **100% 命中安装库 people_db**，仅 82 个命中本存档 game_db | 见 §5 风险矩阵 |
| 12 | `.fm` → 成员名 `game_db.dat` 的**名字匹配** | **断（原因已定位）** | fm.exe 内无 `game_db.dat`/`game_db`/`memory_pools`/`person_db_changes`/`tad.`/`tmc.` 的 ASCII 或 UTF-16 字面量；派发走 `sub_14196CF40` 把短名打包成 **4CC**（≤4 字符补空格 `0x20`，更长则 `strtoll`，**不是散列**），再与成员开口 `[ver][flag][tag@+2][subtype@+6]` 比对（L3）。tag 键是**扩展名**：`pack4(".dat")` 小端落盘即 `tad.`——所以 `tad.`/`tmc.` 不是 magic，是 `.dat`/`.cmt` 的反序字节（L1：**4,460/4,460** 成员验证） | IDA_LOAD_CHAIN §7.1；"字面量 0 命中"是结构性必然；4CC 只到扩展名粒度（1,082 个 `.dat` 同 tag），成员级选择另有键 |
| 13 | 运行时 `GAME_DB_RECORD` / `GAME_DATABASE_RECORD` 使用点 | **断** | RTTI 名未被 IDA 解析成 vftable 符号；未找到构造/加载调用链 | 下一跳：手工 RTTI 链（IDA_LOAD_CHAIN §4 第 4 项） |
| 14 | 加载期是否存在档案级校验 | **未知** | 外层 TOC 无成员 hash；静态搜索未命中不等于不存在 | 残余风险 |
| 15 | 游戏实际接受修改版存档 | **未知（L4 = 0）** | 本任务不启动游戏 | 需用户按 §4 执行 |

## 2. 写回原型 `scripts/save_write.py`

### 2.1 做什么

```text
复制源存档 → samples/                        (只读源)
解析外层头 + 解压目录（记录每个条目的 40B 记录位置）
目标成员：解压 → （可选）等长原位改字节 → 重新压缩成单个 Zstd frame
        （checksum 重新生成、window descriptor 归一化为 1 MiB、dict 0、不声明 content size）
重建成员区：未改动成员沿用**原始压缩帧**；按物理顺序重算各条目 offset
原位改写目录：每个条目的 offset/packed_size/unpacked_size（time1/time2 保留）
重新压缩目录帧 → 组装 header(26B) + 成员区 + 嵌套 fmf. magic + 目录帧
自校验：重解析 TOC、逐成员解压、逐成员 SHA-256 对比、帧参数契约断言
```

产物：`reports/save_decode/writeback/<stem>-edited.fm` + 同名 `.selftest.json` / `.patch.json`（逐成员机读证据；**不进 git**，`reports/save_decode/` 已被 .gitignore 覆盖）。

### 2.2 怎么用

```powershell
# 空编辑回环（验收项）：目标成员替换为其自身，逐成员校验
python -I scripts\save_write.py --selftest

# 列出成员
python -I scripts\save_write.py --members

# 等长原位字段修改（示例：大连存档 stadium DBID 23,226,089 的看台槽 0 capc 12474 -> 12500）
python -I scripts\save_write.py --patch "1 1-大连人/game_db.dat" 0x1C53E62 d430

# 其他样本
python -I scripts\save_write.py --selftest --save "reports/save_decode/samples/1 1- 失业中.fm"
```

`--patch <member> <hex-offset> <hex-bytes>` 的语义是"在**解压后**成员的给定偏移处覆写同样长度的字节"，因此**天然等长**（不改变成员解压长度、不增删记录）。偏移可重复给出同一成员的多处修改。

上面示例的偏移来源（可复算）：`game_db.dat` 内 181 B 行区起始 `27,837,785`（见 `reports/save_decode/game_db_alignment.json`），DBID `23,226,089` 行位于 `+` 第 10,309 行，Ssds 槽 0 的 `capc` 在行内 `+64` → 绝对偏移 `27,837,785 + 10,309×181 + 64 = 29,703,778 = 0x1C53E62`，原值 `12474 = 0x30BA`，改为 `12500 = 0x30D4`。

> 更正（2026-11-16 复核）：本节早先写的 `0x1C52362` 是十进制换算笔误，该地址落在行内 `+30`（实测 `u16 = 65535`，不是 `capc`）。正确地址 `0x1C53E62` 实测 `u16 = 12474`，且该行 `rdui@+168 = 10309`、`duni@+172` 为重复 8 字节形式，与行区模型一致。用错地址不会让 `--selftest`/`--patch` 报错（它们只校验容器层），只会静默改到一个非目标字段——这类"偏移来源必须自查"正是写回原型当前的边界。

### 2.3 `--selftest` 的自证结果（四份样本，全部 PASS）

| 样本 | 成员数 | 解压内容一致 | 未改动成员帧字节一致 | 目标帧（前→后 B） | 语义 |
|---|---:|---:|---:|---|---|
| `1 1-大连人.fm` | 1,092 | 1,092/1,092 | 1,091/1,091 | 20,710,640 → 20,684,715 | PASS |
| `1 1- 失业中.fm` | 1,126 | 1,126/1,126 | 1,125/1,125 | 31,174,435 → 31,162,262 | PASS |
| `1 1- 失业中 (v02).fm` | 1,122 | 1,122/1,122 | 1,121/1,121 | 30,747,544 → 30,728,113 | PASS |
| `1 1- 失业中 (v03).fm` | 1,120 | 1,120/1,120 | 1,119/1,119 | 29,767,988 → 29,751,649 | PASS |

检查项（全部为 `--selftest` 输出）：`member_names_identical`、`all_non_target_members_byte_identical`、`all_member_contents_identical`、`frame_contract_ok`、`directory_frame_contract_ok`、`toc_reparses`、`all_frames_checksum_verified`，加上 patch 模式的 `target_content_changed` / `target_delta_confined_to_patch_ranges`。

**这只证明容器层自洽（L1）。它不证明 fm.exe 会接受产物。**

### 2.4 原型的明确边界

- 不声称游戏接受（L4 = 0）；不声称"语义正确"（`capc` 改动是否被游戏视为合法看台容量，无证据）。
- 只处理**紧密连续**成员区（无空洞/无重叠）——四份样本都满足；否则脚本以退出码 2 拒绝。
- 不做增删成员、不改变成员解压长度、不改 `memory_pools`/`game_info`/`summary`/`cmt`。
- `@25` 字节原样保留（写侧来源未定位）。
- 不修改 `modding_read_save.py` 等既有脚本（只 import）。

## 3. 复跑与回归

```powershell
python -I scripts\save_write.py --selftest
python -I scripts\extra_tables_verdict.py --save-game-db "reports\save_decode\extracted\1 1-大连人\1 1-大连人\game_db.dat"
python -I scripts\game_info_census.py
python -I scripts\cmt_replay_probe.py
python -I scripts\pe_xref_scan.py --targets 0x1418BDB40,0x1418C0110 --callees 0x1431FCE00
python -I scripts\pe_call_graph.py --from 0x1431FCE00 --to 0x1418BDB40 --depth 8
python -I scripts\ida_load_chain.py --focus 0x1418BDB40 0x1418C0110
python -I scripts\member_prefix_census.py --all-samples
python -I scripts\run_regression.py            # 工作区回归（基线 12/12 PASS）
```

所有新脚本：`python -I` 可重跑、`--help` 完整、退出码 0（通过）/1（数据未过）/2（用法或致命）、只写工作区。

## 4. 用户未来 L4 实测：操作步骤与采集清单

> 前置：本节所有动作由**用户**在真机执行；AI 与脚本不启动游戏、不写用户 Documents。建议在**副本**上做，原始存档先备份。

### 4.1 最小步骤（建议顺序，逐级加码）

1. **加载原件**：先只用原件进入游戏并读档成功 → 记录游戏版本（应为 `24.3.0+0`）、存档名、读档耗时。
2. **容器等价件**：用 `python -I scripts\save_write.py --selftest --save "<你的存档>"` 生成 `<stem>-edited.fm`（空编辑）。把它放进存档目录（**原名或改名均可，但建议改名以便区分**）后读档：
   - 期望：**与原件表现一致**（这是"容器层可重建"的 L4 检验）。
   - 若失败：说明外层容器/压缩/目录之外还有我们未识别的耦合 → 立即按 4.2 采集。
3. **单字段等长修改件**：用 `--patch` 改一个**可肉眼验证**的字段（例：某球场看台容量），读档后进游戏查该值：
   - 期望：值变了 = 该字段的写入路径成立；值没变 = 可能被 `cmt`/pool/其它成员覆盖（正是 §5 的风险）。
4. **CMT 冲突探测**：用 `python -I scripts\cmt_replay_probe.py` 得到"哪些 person 的哪些字段在 cmt 里"，**避开**这些 (duni, prty) 做第 3 步；再专门挑一条命中的 (duni, prty) 试一次，看名字/字段是否被 cmt 覆盖。

### 4.2 采集清单（失败时按此取证）

| # | 采集项 | 用途 |
|---|---|---|
| 1 | 存档目录下 `*.fm` 列表与时间戳、原文件名与新文件名 | 排除同名/重复档干扰 |
| 2 | 游戏版本（标题界面）、`游戏设置 → 数据库` 版本号 | 版本族核对 |
| 3 | 报错弹窗原文（截图 + 抄录）或"读档卡死/闪退"的具体时刻 | 区分"拒绝"与"崩溃" |
| 4 | 失败存档的文件大小 + SHA-256（`certutil -hashfile <file> SHA256`） | 与我们生成的产物对账 |
| 5 | 是否生成 crash dump / 游戏日志（`Documents\Sports Interactive\Football Manager 2024\...`） | 定位解析失败点 |
| 6 | 失败后**原件**是否仍可读 | 区分"存档被拒"与"游戏状态污染" |
| 7 | `memory_pools.dat` / `game_info.dat` 是否被游戏改写（保存一次后重新解压对比） | 检验"加载期回写"假设 |
| 8 | 第 3 步字段在游戏中显示的实际值 | 判断"接受但忽略"还是"生效" |

### 4.3 判定口径（避免措辞升级）

- 读档成功 = 该产物获得 **L4**；此后才可写"FM24 接受"。
- 读档成功但字段值未变 = **L4 通过容器、L1 字段写入未被采纳**（不是"字段偏移错误"的唯一可能）。
- 只在**同一份产物**上做一次测试，不做"大概能行"的推广。

## 5. `person_db_changes.cmt` 重放风险矩阵（任务 5）

### 5.1 静态事实（L1 + L3）

| 事实 | 证据 |
|---|---|
| 存档里有 **10 个 `.cmt` 成员**，全部 `tmc.` magic；其中 `person_db_changes.cmt` 与 `starting_club_debt_db.cmt` 是 **v3569**（与 `game_db.dat`/DBC 同族），其余 8 个是 v1/v2/v3/v6 的历史表 | `cmt_replay_matrix.json#members` |
| `person_db_changes.cmt` **10,646 条记录全部消费到 EOF**（10,646/10,646），每条固定 6 字段 `dtty/duni/prty/nwvl/vers/UpAC` | L1，复现 `SAVE_FORMAT.md` 的结论 |
| `dtty` 恒为 1（person 类型）；`duni` 全部是"低 32 位重复两次"的 8 字节形式 → **5,261 个不同 person** | 同上 |
| 只涉及 **8 个属性码**：`Pfna`×5,255（名）、`Psna`×5,255（姓）、`Pcna`×91、`Pfln`×38、`DELE`×4（删除标记）、`Pace`/`Prid`/`Pird` 各 1 | L1，4CC 反读 |
| `nwvl`（新值）以 UTF-8 字符串为主（10,639/10,646）→ 几乎全是**姓名改写** | 同上 |
| **同一 (duni, prty) 无重复记录**（0 条重复） | 同上 |
| **5,261/5,261（100%）** 的 cmt `duni` 以精确 8 字节模式出现在**安装库 `people_db.dat`**（工作区已解压流，400,443,970 B） | L1/L2 交叉：变更对象是**安装库人物行** |
| 但只有 **82/5,261（1.6%）** 的 cmt `duni` 以精确 8 字节模式出现在**本存档 `game_db.dat`** | L1 |
| 加载函数（`load_game_oldest_version` → `0x1431E3F50`）**引用 `.cmt`** 并把返回的条目逐个走 vtable 方法（+144） | L3，`IDA_LOAD_CHAIN.md` §3 |

**读法**：cmt 是**以 DUNI 为键、面向安装库人物行**的"延迟变更表"，且加载期确实会被处理。它**是否**覆盖 `game_db.dat` 里同名实体的字段，静态证据不足（vtable +144 的实现未展开）——因此下表用"命中策略"而不是"必然覆盖"。

### 5.2 冲突风险矩阵

| 情形 | 风险 | 依据 | 建议策略 |
|---|---|---|---|
| 编辑字段的 4CC ∈ {`Pfna`,`Psna`,`Pcna`,`Pfln`} 且该 person 的 `duni` ∈ cmt 的 5,261 个 | **HIGH** | 同类字段在 cmt 里有同 (duni,prty) 记录，加载期被处理（L3 结构 + L1 数据） | 首轮**不要**改这些字段；必须改时：①先在实测中确认 cmt 是否覆盖（§4.1 步骤 4）；②或同步改写 cmt 记录（**需要 .cmt 写支持，本轮未做**）；③保留原存档回滚点 |
| 编辑字段 4CC ∉ {上述 8 个}（例：`Phes` 身高、`Pwes` 体重、CA/PA、合同类） | **LOW** | 本样本 cmt 的 prty 集合只有 8 个码，非姓名类字段不在其中 | 按 game_db 单点写回执行；仍需"等长、不增删记录"约束 |
| 编辑对象 `duni` ∈ cmt（任意字段） | **MEDIUM** | 同一实体的 cmt 记录会在加载期被处理，无法排除"重建实体"类实现 | 小批量试写 + 用户 L4 实测后再放开 |
| 编辑对象 `duni` ∉ cmt 的 5,261 个 | **LOW** | 该存档 cmt 未覆盖该实体 | 按既有流程 |
| 编辑**非 person**记录族（俱乐部/球场/赛事） | **LOW（但非零）** | 本轮 10 个 `.cmt` 中只有 person 变更表；无对应俱乐部的变更成员 | 仍受 §5.3 残余风险约束 |
| **删除/新增** person | **HIGH** | cmt 里有 4 条 `DELE`；增删会牵动 `memory_pools` 计数与 `duni` 分配 | 本轮原型**不支持**增删；不要在 L4 首轮尝试 |

### 5.3 机读件与复跑

```powershell
python -I scripts\cmt_replay_probe.py
# -> reports/save_decode/cmt_replay_matrix.json
#    members / change_lists / collision_probe / installation_people_db_probe / risk_matrix
```

`installation_people_db_probe` 依赖 `archive/people_bins/people_db_streamed_b22.bin`（可按 `PEOPLE_DB.md` 重跑命令重建）；文件不在时该探针返回 `error` 而不失败。

## 6. 残余风险（交付时仍未关掉）

| # | 风险 | 现状 | 关闭条件 |
|---|---|---|---|
| R1 | 加载期存在未定位的档案级校验（签名/派生 hash） | TOC 无 hash 字段；静态搜索未命中（≠不存在） | 用户 L4 空编辑件读档成功即可大幅降低（不是数学证明） |
| R2 | `memory_pools.dat` 在加载期回写计数/字段 | 非对象堆快照（L1）；回写行为未知 | 用户保存一次后对比 pool 文件；或找到 pool 应用点（IDA） |
| R3 | `game_info.dat` 与 `game_db` 的隐藏联动 | 六项字节级探针全阴（L1） | 更多样本 + L4 失败样本回溯 |
| R4 | cmt 重放覆盖 game_db 同名字段 | 结构性证据 + 数据事实（§5）；覆盖语义未证 | vtable +144 实现反编译；或 L4 对照实验（改名后读档看谁生效） |
| R5 | `game_db` 记录族/表目录未恢复 → 无法保证"改动只影响目标字段" | 181 B/82 B 记录区可扫到，完整目录未解 | 恢复表目录（或运行时类型映射），见 `EXTRA_TABLES.md` §6 |
| R6 | 成员名 → 运行时分发不可见 | 无字面量（L3 负面结论） | 手工 RTTI 链或跟踪 `sub_1418C6990` 入参对象 |
| R7 | 压缩参数只做到"解压内容等价 + 764/1,092 帧逐字节复现" | 其余成员压缩块不同（内容一致） | 若 L4 对压缩字节敏感（不太可能），再逐参数暴力对齐 |
| R8 | 存档跨版本（patch 更新后）行为 | 四样本同一版本族（24.3.0+0 / 2430K2） | 新版本样本重跑全链 |

## 7. 与 FMRTE 洁室审计优先级的对应

- **第一项（extra 表偏移/长度表）**：结案，见 `EXTRA_TABLES.md`（全部证伪，转记录头模型）。
- **第二项（people_db 边界与身份）**：b22/b34 + 本轮 `cmt_replay_probe` 的 5,261 person `duni` 100% 命中安装库（补充证据）。
- **第三项（写回采用副本、独立解析/哈希校验、游戏加载验收）**：副本 ✔、独立解析与逐成员 SHA-256 ✔、**游戏加载验收仍缺（L4 = 0）**——本轮把该验收"之前的全部 L1–L3 缺口"按 §1 逐项标注关闭或明确断点，并给出 §4 的实测清单。

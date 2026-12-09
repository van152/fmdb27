# T21 — `game_plugin.dll` 内部解剖：黑盒属性 ID 空间与训练课程 ID 空间

> 目标：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（406,938,072 B）
> 方式：**纯离线静态读取**（不加载、不执行、不调试、不做任何脱壳/DRM 绕过）
> 脚本：`scripts/t21_plugin_internals.py`（`--build` / `--selftest`）
> 产物：`tracks/t21_plugin_blackbox/out/`
> 验收：`py -V:3.12 -B scripts\t21_plugin_internals.py --selftest` → **32 项断言 ALL PASS**

---

## 0. 一句话结论

当前 `game_plugin.dll` 样本为 388.1 MiB，**可静态读取大量游戏逻辑**；这不等于整个 DLL 或保护逻辑可读。PE 异常目录提供 **144,876 个代码区间**，扫描得到 **1,086,003 个不同的可打印字节串候选**及 **195 条构建路径**。
本轮已经把「黑盒属性」和「训练课程」两个 ID 空间从代码里整表挖出，
并建立了可复用的 函数↔字符串 交叉引用底座。

---

## 1. 更正前序结论（重要）

本轨样本与 T16 历史样本的大小及 PE 布局不同，不能互相套用节名、RVA 或保护判断。当前样本的证据如下：

| 判据 | 实测 | 含义 |
|---|---|---|
| 13 个节区熵 | `6.31 / 6.62 / 6.69 / 6.66 / 5.48 …`，最大 `7.2334`（`.xcode`） | 熵是描述统计，不能据此判定加密与否 |
| `.xcode` 高熵来源 | 该节正是 **异常目录**（1,738,512 B = 144,876 × 12 B 的 `RUNTIME_FUNCTION` 数组） | 该目录可解析为三元组，不是仅凭熵推断 |
| x64 字节模式 | 可执行节内 `48 83 EC` / `48 89 5C 24` 合计 > 10,000 处 | 模式统计，不等于函数计数 |
| 反汇编可行性 | 144,876 个函数区间内 iced-x86 线性解码得到 **18.8 M 条指令**、913,376 条 RIP 相对引用、1,037,850 条 call | 仅覆盖索引中的区间，不代表每条解码都可执行或整库可读 |
| 字符串 | 1,086,003 条（含 `.cpp` 绝对路径、RTTI、日志标签、属性名） | 语义锚点充足 |

有语义的字符串引用和分支可作为局部证据；完整符号恢复和全文件保护状态均不在本轮结论内。

---

## 2. 文件画像

| 项 | 值 |
|---|---|
| 文件大小 | 406,938,072 B（388.1 MiB） |
| `e_lfanew` / Machine | `0x80` / `0x8664`（PE32+ x86-64） |
| 时间戳 | 1795119010 → 2026-11-19 UTC |
| `SizeOfImage` / `EntryPoint` | `0x1849A000` / `0xFA8EF00` |
| 节数 | 13 |

| 节 | VA | 虚拟大小 | 原始大小 | 熵 | 作用判读 |
|---|---:|---:|---:|---:|---|
| `.xtext` | `0x00001000` | 79,908,864 | 79,908,864 | 6.618 | 主代码体之一 |
| `.text` | `0x04C36000` | 12,263,424 | 12,263,424 | 6.314 | **字符串池 / 常量池**（属性名、训练名、日志文案都在这里） |
| `.xdata` | `0x057E8000` | 1,024,000 | 536,064 | 4.710 | `UNWIND_INFO` |
| `.sdata` | `0x058E2000` | 1,740,800 | 1,740,800 | **0.0006** | 近全零，无 PDB 线索 |
| `.rsrc` | `0x05A8B000` | 53,248 | 512 | – | 资源目录（近乎空壳） |
| `.sxdata` | `0x05A99000` | 335,872 | 335,872 | 5.482 | 安全 cookie 表 |
| `.tls$` | `0x05AEB000` | 308,759,664 | 308,760,064 | 6.691 | 大型 RWX 节；本轮不判断其整体内容及用途 |
| `.text1` | `0x18160000` | 64,187 | 64,512 | 1.528 | 尾部小代码 |
| `.shared` | `0x18171000` | 19,256 | 19,456 | 5.073 | 共享数据 |
| `.xcode` | `0x18176000` | 1,738,512 | 1,738,752 | 7.233 | **异常目录本体**（144,876 × `{begin,end,unwind}`） |
| `.idata` | `0x1831F000` | 1,548,600 | 1,548,800 | 6.663 | 导入表 |

> 异常目录覆盖约 75 MiB 的代码区间，主要在 `.xtext`；`.tls$` 的 RWX 标志不解释运行期用途。

---

## 3. 方法论：三步把"无符号 DLL"变成可检索知识库

1. **函数切分**：PE 数据目录 #3（异常表）指向 `.xcode`，按 `RUNTIME_FUNCTION{begin,end,unwind}` 12 字节结构切出
   **144,876 个代码区间**（全部满足 `0 < begin < end ≤ SizeOfImage`，覆盖约 75 MiB）。异常目录区间不保证与源级函数一一对应。
2. **字符串索引**：正则扫全量文件得 **1,086,003 条 ≥4 字节可打印串**，并映射 `RVA ↔ 文件偏移`。
3. **RIP 相对交叉引用**：对每个函数区间做 iced-x86 线性解码，收集所有 `mod=00, rm=101` 的 RIP 相对内存操作数，
   得到 **913,376 条引用**，其中 **78,611 条命中 ≥4 字节的可打印串起点**，分布在 **15,197 个区间**；其余没有命中该索引。
   再配合 call 目标（1,037,850 条）即可做调用图扩散。

有了这三层，任何"某个功能在哪个函数里"的问题都变成一次字符串 grep + 一跳 xref。

---

## 4. 黑盒属性：统一 ID 空间（本轮最大收获）

### 4.1 解析器函数

`0x035E12C0`（`0x035E12C0–0x035E2A5B`，6,043 B）是**名称 → ID 的解析链**：

```asm
035E1307  lea rdx,[...]        ; "Acceleration"
035E130E  mov r8d,0FFFFFFFFh   ; 未命中哨兵
035E1314  call 0x02EF4700      ; 大小写不敏感比较
035E1319  test eax,eax
035E131B  je  short +0F        ; 命中
...
035E132A  mov bpl,31h          ; ← 返回值 = 0x31
```

同一套 ID 空间里**位置、属性、特殊标记混排**（这是 FM 数据层的历史设计）：

| 段 | 范围 | 数量 | 含义 |
|---|---|---|---|
| 位置/角色 | `0x00–0x0E` | 6/15 已实证 | `D RL=0x02`、`DM C=0x05`、`M RL=0x06`、`AM RL=0x09`、`AM C=0x0A`、`WB RL=0x0D` |
| **属性** | `0x0F–0x44` | **51/54** | 技术、门将、精神和身体，含若干非标准可见属性 |

> 位置族走的是另一条出口：`mov dl,<id>` + `call 0x035E2A60`（一个名称可展开成多个角色 ID，
> 例如 `WB RL → dl=0x0D, dl=0x0E`；`OUTFIELD → dl=3`）。因此位置 ID 数量多于名称数量。

### 4.2 属性 ID 全表（实测，可复现）

| ID | 名称 | ID | 名称 | ID | 名称 |
|---|---|---|---|---|---|
| 0x0F | Crossing | 0x24 | Reflexes | 0x35 | **Pace** |
| 0x10 | Dribbling | 0x25 | First Touch | 0x36 | Jumping Reach |
| 0x11 | Finishing | 0x26 | Technique | 0x37 | Leadership |
| 0x12 | Heading | 0x29 | Flair | 0x38 | **Dirtiness** |
| 0x13 | Long Shots | 0x2A | Corners | 0x39 | Balance |
| 0x14 | Marking | 0x2B | Team Work | 0x3A | Bravery |
| 0x15 | **Movement**（原 Off The Ball） | 0x2C | Work Rate | 0x3B | **Consistency** |
| 0x16 | Passing | 0x2D | Long Throws | 0x3C | Aggression |
| 0x17 | Penalty Taking | 0x2E | GK Eccentricity | 0x3D | Agility |
| 0x18 | Tackling | 0x2F | Rushing Out | 0x3E | **Important Matches** |
| 0x19 | Vision | 0x30 | Tendency To Punch | 0x3F | **Injury Proneness** |
| 0x1A | Handling | 0x31 | Acceleration | 0x40 | **Versatility** |
| 0x1B | Aerial Reach | 0x32 | Free Kicks | 0x41 | Natural Fitness |
| 0x1C | Command Of Area | 0x33 | Strength | 0x43 | Composure |
| 0x1D | Communication | 0x34 | Stamina | 0x44 | Concentration |
| 0x1E | Kicking | | | | |
| 0x1F | Throwing | 0x20 | Anticipation | 0x21 | Decisions |
| 0x22 | One On Ones | 0x23 | Positioning | | |

该表确认下列字段名与 ID 的对应；不据此推断 UI 显示策略或隐藏属性全集：
`Dirtiness=0x38`、`Consistency=0x3B`、`Important Matches=0x3E`、
`Injury Proneness=0x3F`、`Versatility=0x40`、`Natural Fitness=0x41`，
再加上门将侧的 `Eccentricity=0x2E`、`Rushing Out=0x2F`、`Tendency To Punch=0x30`。

本解析链未提取 `0x27`、`0x28`、`0x42` 的名称映射，不据此判断是否保留或由其他路径使用。

### 4.3 人格/社交属性（另一套命名族）

`0x0318CBA0`（4,696 B）是以 **4 字节 tag** 为键的属性读取器（`city` = `0x63697479` 等），
配套在 `.text` 字符串池里有一族 snake_case 名称：
`adaptability`、`ambition`、`controversy`、`loyalty`、`pressure`、`professionalism`、
`sportsmanship`、`temperament`。它们与 `0x0F–0x44` 属性表**不同族**（走 4CC tag + DB 属性对象），
这就是"隐藏人格属性"在原生侧的入口。

配套的属性掩码（隐藏属性未解锁）开关：

| 字符串 | 引用函数 |
|---|---|
| `allow_player_attribute_masking` | `0x00C27D50` |
| `disable_attribute_masking` | `0x005F34B0` |
| `last_enable_attribute_masking` | `0x00E98050` |

---

## 5. 训练：课程 ID 全表 + 模块地图

### 5.1 训练课程 ID（`0x016F25A0` 解析链，62 条实测）

| ID 段 | 用途 | 实例 |
|---|---|---|
| `1–10` | 战术理解族 | `1:Build Up`、`2:Chance Creation`、`8:Tactical Understanding IP`、`9:Tactical Understanding OOP`、`10:Tactical Understanding` |
| `100–109` | 战术单元 | `100:Press Avoidance`、`101:Ball Progression`、`102:Final Third`、`103:Defensive Block`、`104:Defensive Positioning`、`105:Defensive Engagement`、`106:Corners`、`107:Free Kicks`、`108:Penalties`、`109:Match Preparation` |
| `200–203` | 个人/球感 | `200:Individual Development`、`201:Attacking Ball Work`、`202:Defensive Ball Work`、`203:Possession Ball Work` |
| `220–244` | 团队训练单元（战术/技术/转换/门将/定位球） | `220:Attacking - Balanced` … `237:Transition - Progress`、`238:GK - Balanced` … `242:GK - Distribution`、`243:Set Pieces - Delivery`、`244:Set Pieces - Penalties` |
| `300–304` | 恢复/体能 | `300:Rest`、`301:Recovery`、`302:Light Conditioning`、`303:Conditioning`、`304:Heavy Conditioning` |
| `320–322` | 赛程内恢复（IM = in-match/international match 期） | `320:Rest (IM)`、`321:Recovery (IM)`、`322:Light Conditioning (IM)` |
| `400–402` | 团队活动 | `400:Team Bonding`、`401:Community Outreach`、`402:Travel` |
| `500 / 600` | 比赛 / 不可用 | `500:Match`、`600:Not Available` |

> 与 `training_sessions.jsb` 的实际匹配和未匹配项见 [训练成长报告](../../t21c_training_growth/out/REPORT.md)；名称匹配不等同于找到了成长公式。

### 5.2 训练模块地图（`0x016D0000–0x017A0000` 窗口，78 个含字符串候选的代码区间）

| 函数 | 字符串数 | 角色判读 |
|---|---:|---|
| `0x016EF880` | 72 | **训练日程模板读取器**（`Club Pro Senior - Development Focus - Balanced` … `FMC Club Semi-Pro Senior - Pre-Season`） |
| `0x016F25A0` | 63 | **训练课程名称 → ID**（第 5.1 节） |
| `0x016F3770` | 8 | 训练大类（`Footballing Development`、`Physical & Recovery`、`Extra-Curricular`、`Match Preparation`、`Match`） |
| `0x016F39E0` | 45 | 属性/位置 名称 → ID（第二实例，`sil` 返回） |
| `0x01768CA0` | 37 | 属性 名称 → ID（第三实例，12 个调用者，最常用入口） |
| `0x0172F5E0` | 4 | 训练记录存取：`player_id` + `club_training_intensity` + `national_training_intensity` + `individual_focus` |
| `0x0174A5A0` | 39 | **存档训练补丁派发表**：8 条 `TRAINING_MANAGER_*_patch_fm25/fm26/fm27` + 4 个 `.fmf` 成员路径（`training/training_sessions` 等） |
| `0x016ECDE0` / `0x01708F20` | 5 / 1 | `TRAINING_SESSION` 类型处理（后者 11 个调用者） |
| `0x0170FE50` | 1 | `INDIVIDUAL_OOP_TRAINING`（个人无球阶段训练） |
| `0x0176E0E0` | 4 | `sort_attributes_using_english`（属性展示排序） |

8 条存档补丁函数名（旧档迁移逻辑的真实函数名，原样保留）：

```
TRAINING_MANAGER_all_training_reset_patch_fm27
TRAINING_MANAGER_clear_orphaned_position_training_ratings_patch_fm27
TRAINING_MANAGER_initialise_new_match_preparation_news_flow_patch_fm27
TRAINING_MANAGER_patch_replace_deprecated_training_happiness_fm25
TRAINING_MANAGER_reset_national_training_schedules_patch_fm26
TRAINING_MANAGER_seed_existing_human_training_contributions_patch_fm27
TRAINING_MANAGER_tactical_effectiveness_reset_patch_fm27
TRAINING_MANAGER_tactical_understanding_coach_storage_patch_fm27
```

### 5.3 训练相关事件/字段锚点

- 事件 ID：`/GAME/TRAINING/GENERATING_PLAYER_PROGRESSION_NEWS`、
  `/GAME/TRAINING/WEEKLY_TRAINING_REVIEW`、`/GAME/TRAINING/MONTHLY_TRAINING_REVIEW`、
  `/GAME/TRAINING/WEEKLY_START_OF_TRAINING_UPDATE`
- DB 字段：`individual_focus`、`club_training_intensity`、`national_training_intensity`、
  `ip_position`、`ip_role`、`trainingdayindex`、`trainingschedulecategory`、
  `trainingscheduleindex`、`trainingsessioncategory`、`trainingsessiondayindex`、`trainingsessiontype`
- 强度/焦点关键字：`balanced / attack / defence / possession / physical / physical intense / individual / match preparation / match day / recovery / unavailable`

---

## 6. 其他硬收获

1. **195 条完整绝对构建路径**（`out/build_paths.txt`），例如：
   ```
   C:\TeamCity\work\fm27-native\apps\game\libraries\game_simulation\generic\managers\regeneration_manager.cpp
   C:\TeamCity\work\fm27-native\shared\libraries\fm\database\code\player.cpp
   C:\TeamCity\work\fm27-native\shared\libraries\si\match\simatch\generic\engine\match_player.cpp
   C:\TeamCity\work\fm27-native\shared\libraries\fm\editor_shared\generic\editor.cpp
   ```
   模块树清晰可数：`apps/game/{libraries/game_simulation, plugin/generic/ui_handler}`、
   `shared/libraries/{fm/database, fm/editor_shared, si/core/{sicore,sidistribution,simultiplayer}, si/match/simatch, si/sicomps}`。
   （T16 旧结论"只能拿到文件名、拿不到目录结构"由此更正。）
2. **能力值相关锚点**：`0x04C2C810` 同时引用
   `ability_window` / `attribute_window` / `attribute_score` / `current_ability` /
   `qme_stat_relevant_attribute_data` / `relevant_attributes` —— 这是候选锚点；只凭字符串无法判断它是否计算 CA。
3. **球员属性快照类型**：`PLAYER_ATTRIBUTE_SNAPSHOT` 由 `0x030F06E0 / 0x030F0D90 / 0x030F1660` 三个函数共同操作。
4. **随机人属性修复**：`REGENERATION_MANAGER_fix_future_regen_wrong_attributes_fm27`（`0x03187800`），
   即"随机人属性分布"的真实代码入口。
5. **调试/审计开关**：`audit_feature_custom_training_schedule`、`audit_feature_fmt_training_units`、
   `audit_feature_training_intensity` 等 8 个 feature 审计名（`0x00A46530`）。

---

### 6.1 训练相关 RTTI 复核

`work/rtti.py` 修正了 x64 MSVC `CompleteObjectLocator` 的定位：TypeDescriptor RVA 位于 COL `+0x0C`，`pSelf` 必须等于 COL RVA；虚表前一项保存 COL 的首选 VA。`logs/t21_rtti_final.txt` 记录 63 个目标模式命中的类型描述符及 65 处候选虚表起点（部分类型有多表）。相邻代码指针串仅为候选，不据此断言方法数或方法语义。

| 类型 | COL RVA / 子对象偏移 | 虚表起点 RVA | 首个代码指针 RVA |
|---|---|---|---|
| `TRAINING_MANAGER` | `0x04E8DB20 / 0` | `0x04E8C678` | `0x0173D190` |
| `TRAINING_MANAGER` | `0x04E8DBC0 / 8` | `0x04E8C688` | `0x0173D1C0` |
| `COACHING_COURSE_ACTION` | `0x04E2BB30 / 0` | `0x04E2BAD8` | `0x010CAF10` |

## 7. 归档边界

**已确定不做**：Denuvo 相关绕过、运行期注入、动态调试（仓库红线）。

**本轮留白（明确列出，不臆测）**：

| 项 | 状态 | 证据边界 |
|---|---|---|
| 属性 ID `0x27 / 0x28 / 0x42` | 三个槽位在名称解析链中不存在 | 用 `0x01768CA0`／DB 字段路径另寻，或从 `PLAYER_ATTRIBUTE_SNAPSHOT` 的数组长度反推 |
| 人格属性（`professionalism` 等） | 已复核 8 个 4CC tag 及其输出结构偏移 | 并非主属性 ID；见 [属性报告](../../t21b_attr_space/out/REPORT.md) |
| 训练成长的数值公式 | 未定位 | 已证实字段序列化和模板 ID 消费，不构成属性增长写回链 |
| CA/PA 公式 | `0x04C2C810` 是名称及对象登记路径，未证实是评分计算 | 见 [CA/PA 报告](../../t21d_ca_pa/out/REPORT.md) |
| 训练课程 → 属性的权重矩阵 | 未定位 | 模板槽写入的是 16 位课程 ID，不是权重；见 [训练成长报告](../../t21c_training_growth/out/REPORT.md) |

---

## 8. 复现与验收

```powershell
cd <fm27game>
py -V:3.12 -B scripts\t21_plugin_internals.py --build     # 约 33 s，重建 out/ 全部产物
py -V:3.12 -B scripts\t21_plugin_internals.py --selftest  # 32 项断言，RC=0
```

产物清单：

| 文件 | 内容 |
|---|---|
| `pe_profile.json` | 节表（含每节熵）、数据目录、异常表规模、函数总数 |
| `attr_name_to_id.json` | 位置/属性/特殊 ID 空间 + 3 个留白槽位 |
| `training_session_ids.json` | 62 条训练课程 ID |
| `training_module_map.json` | 训练窗口 78 个代码区间 → 字符串候选 |
| `string_xref.json` | 15,197 个区间的字符串交叉引用（3.7 MB，后续轨道可直接复用） |
| `build_paths.txt` | 195 条绝对构建路径 |

交互式浏览（开发期脚手架，非验收件）：`work/q.py`
```powershell
py -V:3.12 -B work\q.py grep "training|coach"      # 字符串 → 所属函数
py -V:3.12 -B work\q.py strings 0x016F25A0         # 函数 → 字符串
py -V:3.12 -B work\q.py dump 0x04C2C810            # 带字符串注释的反汇编
py -V:3.12 -B work\q.py callers 0x0172F5E0         # 调用者
```
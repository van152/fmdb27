# T26-02 FM27 球探系统 / 星级评定 / 属性隐藏 / 声望动态 原始逻辑逆向报告

## 0. 安全与证据纪律

- 全部静态分析基于 `t25_re_toolkit.py` 的 **只读 mmap**（`<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll`，Steam build 26797085，406,938,072 B，`size_of_image=0x1849A000`，`link_timestamp=0x6AFF57A2`）。
- 全部实机读取经 `t25_live_broker.py` 的全局文件锁串行化，底层为 `Win32ProcessMemory(pid=2436, read_only=True)`：**无调试器、无断点、无挂起、无写入、无全进程 dump**。
- 所有偏移、RVA、常量均来自实际反汇编指令或实机只读采样交叉验证；未验证的推断一律列入第 8 节"未解边界"，不写入公式。

标定：`profiles/fm27/steam-26797085.toml`；基线快照：`runtime/live_t25/snapshot_t0/`；RTTI 全表：`runtime/live_t25/rtti_all.txt`（6,307 条）。实机 module base `0x7FF9BBE50000`，当前游戏日 `2027-d305`，阵列规模 **32,881 球员 / 19,064 俱乐部 / 20,719 职员**。

---

## 1. RTTI 类族、vtable 与全局单件

### 1.1 核心类（RTTI → type descriptor → vtable）

| 类 | type descriptor RVA | vtable RVA（部分） | 角色 |
|---|---|---|---|
| `SCOUT_MANAGER` | `0x5846E30` | `0x4F8A4F8`, `0x4F8A508`, `0x4F8A538` | 球探管理器本体 |
| `MANUAL_SINGLETON<SCOUT_MANAGER>` | `0x5846E60` | `0x4F8A8B8` | 单件包装类型 |
| `SHORTLIST_MANAGER` | `0x581E540` | `0x4E1E150`, `0x4E1E168` | 候选名单管理器 |
| `MANUAL_SINGLETON<SHORTLIST_MANAGER>` | `0x581E570` | `0x4E1F2C8` | 单件包装类型 |
| `SCOUT_ASSIGNMENT_ENTRY` | `0x5801000` | `0x…`（1 个） | 球探任务条目 |
| `SCOUT_REPORT_ROUNDUP_ITEM` | `0x5846EF0` | `0x4F8AA88`（10 个虚函数） | 球探报告汇总项 |
| `GAME_SCOUTED_PERSON` | `0x581A9F0` | `0x4E13388`, `0x4E133B8` | 已被球探观察的球员记录 |
| `GAME_SCOUTED_PERSON_TAG` | `0x581AAA0` | 2 组 | 球探标记 |
| `SCOUTED_TEAM_INFO@db` | `0x5840910` | `0x4F258F8`（21 个虚函数） | 被球探观察的球队信息 |
| `PLAYER_GOOD_FORM_REPUTATION_NEWS` | `0x584A670` | `0x500ED48` | 球员状态好名声新闻 |
| `ANNUAL_CLUBS_REPUTATION_CHANGES_NEWS` | `0x58335A0` | `0x4EA2E18` | 年度俱乐部声望变化新闻 |
| `LEAGUE_REPUTATION_POSITION_NEWS` | `0x5835FB0` | `0x4EBDF28` | 联赛声望排位新闻 |
| `CLUB_REPUTATION_FILTER_RULE` | `0x57F4AA0` | `0x51FBE98` | 俱乐部声望筛选规则 |
| `PERSON_REPUTATION_FILTER_RULE` | `0x5866720` | `0x51FFA48` | 人物声望筛选规则 |
| `NON_PLAYER_STAR_RATING_FILTER_RULE` | `0x5866F90` | `0x52043C8` | 星级筛选规则（vfunc[0]=`0x42C8BC0`） |
| `PLAYER_CURRENT_ABILITY_FILTER_RULE` | `0x5866E70` | `0x52037B8` | CA 筛选（vfunc[0]=`0x42C6A00`） |
| `PLAYER_POTENTIAL_ABILITY_FILTER_RULE` | `0x5866EB0` | `0x5203958` | PA 筛选（vfunc[0]=`0x42C6F10`） |
| `PLAYER_RECOMMENDATION_FILTER_RULE` | `0x5866630` | `0x51FEFB8` | 推荐度筛选（vfunc[0]=`0x42A9600`） |

另有 40+ 个 `CLASS_INFO_TEMPLATE` / `RESPONSE_OBJECT` / `*_ACTION` / `*_NEWS` 包装类（球探任务、招募焦点、shortlist、recommendation 等），详见 `scouting_rep_catalog.json → rtti_classes` 与 `work/scout_static.json`。

### 1.2 全局单件（实机只读指针扫描）

在 5 段可写数据段（共 3,158,016 B）中扫描"全局指针 → 对象首字为 vtable VA"的模式，命中唯一：

| 单件 | 全局 RVA | 实机对象指针 | 实机 vtable RVA | 期望 vtable |
|---|---|---|---|---|
| `SCOUT_MANAGER` | **`0x586CDD8`** | `0xAFD2F29650` | `0x4F8A4F8` | `0x4F8A4F8` ✓ |
| `SHORTLIST_MANAGER` | **`0x586B6F0`** | `0xB0D094E890` | `0x4E1E150` | `0x4E1E150` ✓ |

（与相邻财务 track 的 FINANCE_MANAGER `0x587C600` 等全局不同区，互不冲突。）

### 1.3 对象池（静态创建点 + 实机对照）

- `KNOWLEDGE_ARRAY` 全局 **`0x586C200`**：在 `0x290070`/`0x290130` 中以 `mov r8d,0x100`（初始容量 256）、`mov r9d,0x18`（槽位 24 B）调用 `pool_init(0x102A3A0 → 0xA358E10)` 创建；字符串 `KNOWLEDGE_ARRAY` @ `0x4C5AF0A`。池结构（`0xA358ECB` 起）：`+0x38` = slot_size(dword)、`+0x3C` = capacity(dword)。实机 `+0x38 = 24` 与静态 `r9d=0x18` 完全一致。
- `KNOWLEDGE` 全局 `0x586C258`，字符串 `KNOWLEDGE` @ `0x4C5AF1A`，实机 `+0x38 = 40`。
- `SCOUTED_PERSON` 池 `0x5887D58`：`used = 177`（实机）；`SCOUTED_PERSON_TAG` `0x586FCE0`。177 与财务 track 中 CLUB_FINANCE 的 177 一致，疑为"已加载的完整记录集"计数，但池槽语义未完全对齐（见第 8 节）。

---

## 2. 星级评定（CA/PA → 0.5–5.0 星，白星/黑星误差）

### 2.1 已确认的原始数据与字段

- 球员真值：`CA = i16 [player+0x264]`，`PA = i16 [player+0x266]`（布局 `layout.toml:18`，反汇编实证 `0x1672557: movsx edx,word[rsi+0x264]`、`0x1672550: movzx ecx,word[rsi+0x266]`）。实机 1,500 样本：CA 1–184 / PA 1–185，CA–PA 相关系数 **0.8742**。
- 球探能力：`JPA = u8 [staff+0x2C]`、`JPP = u8 [staff+0x2D]`，原始 0–100，界面 `(raw+2)/5 → 1–20`（实机 500 名职员 JPA/JPP 值域 1–100，均值 36.5/36.4），与球员属性同一编码（`layout.toml:88`）。
- 声望基准：`current_rep = u16 [player+0x260]`；`home/current/world` 分别为 `0x25E/0x260/0x262`；球队基准声望为 `u16 [team+0xA8]`（`0x1170724: movsx r15d,word[r14+0xa8]`，字符串 `reputation` @ `0x4CA3A49`）。

### 2.2 反汇编证据与候选函数

对访问 CA 偏移的 **161 个函数**、PA 的 95 个、声望的 257 个做交集与浮点密度聚类（`work/star_candidates.json`）：

- **`0x16721F0`（size 0xD5E，65 个浮点指令）**：把 `CA(0x264)`、`PA(0x266)`、`current_rep(0x260)` 联合读入并做浮点归一：
  - `0x1672476 cvtsi2ss xmm0,edx; divss xmm0,[0x4E216C8]=500.0`
  - `0x16724C9 cvtsi2ss xmm0,edx; mulss xmm0,[0x4C5D400]=1.1`
  - `0x167255E cvtsi2ss xmm0,edx; mulss xmm0,[0x4DE7E88]=1.05`
  - `0x1672622 cvtsi2ss xmm0,ecx(PA); divss xmm0,[0x4E216C8]=500.0`
  - `0x1672739 mulss xmm0,[0x4C609A4]=0.5`，`0x16727D2 divss [0x4C58A78]=100.0`
  该函数是**球员身价/资产评估**的真实组合逻辑（`/500`、乘 `1.05/1.1`），不是星级显示函数；但它证明 CA/PA/声望的读取方式与常量来源。
- **`0x166B6C0`（size 0x845）**：`0x166BABD movzx ebx,[rsi+0x264]`（CA），随后经 `0x1648EC0(player, team, …)`、`0x1C50090`、`0x16A64F0` 得到两个索引，查浮点表 `0x4E8B5FC`（0.5,0.5,0.5,0.5,0.5,0.5,0.6,0.7,0.85,1.0,1.1）与 `0x4E8B628`（1.5×5,1.8,2.1,2.55,3.0,3.3），再 `×0.25`、`×7/12`、`roundss(…,0xb)`、`cvttss2si`。两表已实机/静态读出，属按球队角色/阵容的 CA 派生量（估值方向），非 0.5–5 星 clamp。
- 星级/推荐筛选规则的虚函数：`NON_PLAYER_STAR_RATING_FILTER_RULE::vfunc[0]=0x42C8BC0`、`PLAYER_RECOMMENDATION_FILTER_RULE::vfunc[0]=0x42A9600`；两者只是编辑器 filter 的阈值比较，不含星级生成。
- `SCOUT_MANAGER` patch 注册函数 `0x27A2990` 注册 7 个球探修正（含 `SCOUT_MANAGER_patch_fix_oop_roles_in_scout_reports_fm26` @ `0x4F8A2D7`），`SHORTLIST_MANAGER` patch 注册 `0xF2B920` 注册 7 个（含 `SHORTLIST_MANAGER_patch_player_value_revamp`）；这些是名称注册，补丁目标函数不在注册点。

### 2.3 结论（严守证据纪律）

**未能唯一定位 CA/PA → 0.5–5.0 星的确切显示函数**：对全部 CA 访问函数扫描 `f32=5.0`（字节 `00 00 A0 40`）无任何函数同时命中；usym 符号表（59,710 条）中无 `Star`/`Rating`/`Scout` 游戏层方法（`Star` 的 607 次命中均为 Unity `Start*`）。星级 UI 很可能在 IL2CPP/GameAssembly 层或由数据表驱动。**不编造 20 CA/星 之类的公式**。已定位的可靠锚点：字段偏移、filter rule 类、两个候选派生函数与常量表、球探池；见第 8 节。

---

## 3. 球探知识度（Scouting Knowledge）与属性隐藏（Attribute Masking）

### 3.1 知识度数据结构

- `KNOWLEDGE_ARRAY`（`0x586C200`，槽 24 B）与 `KNOWLEDGE`（`0x586C258`，槽 40 B）两个池，由 `0x290070`/`0x290130`/`0x2901F0` 惰性创建/访问；创建代码明确给出 `r8d=0x100`（容量 256）、`r9d=0x18`（槽 24），并调用通用 `pool_init` `0x102A3A0 → 0xA358E10`。
- 池结构实证（`0xA358ECB`）：`[pool+0x38]=slot_size`、`[pool+0x3C]=capacity`。实机 `KNOWLEDGE_ARRAY +0x38 = 24`，与静态指令完全一致。
- 球探报告对象池 `SCOUTED_PERSON`（`0x5887D58`）实机 `used=177`，与 `GAME_SCOUTED_PERSON`/`GAME_SCOUTED_PERSON_TAG` RTTI 类对应。

### 3.2 属性隐藏

- 开局规则 `ATTRIBUTE_MASKING` 字符串 @ `0x4DFB003`。在 `0xC2CD90` 的 `0xC30788` 处读取配置值 `movzx ecx,byte[rax+8]; dec ecx; cmp ecx,9; ja default`，经跳转表 `0x4DFCF54`（10 项）分派到 6 个不同的目标（`0xC307D4/0xC307B6/0xC307CE/0xC30A8C/0xC30AA8/0xC307D9/0xC307C2`）。这证明属性隐藏是 **0–9 共 10 档开局规则**，不同档走不同初始化路径。
- 同一配置族还包括 `ADD_KEY_STAFF`、`FILL_EMPTY_TEAMS`、`ENABLE_FIRST_WINDOW_TRANSFERS`（`0xC30746/0xC3075C/0xC30772`）。
- 动作追踪 `last_enable_attribute_masking` @ `0x4E191D6`，在 `0xE98050` 的 `0xE98517` 以 4 字符 key `0x656e616d`（"name"）登记——这是编辑器"最近动作"记录，不是显示逻辑本身。
- 其它相关字符串：`disable_attribute_masking` @ `0x4C943BB`、`allow_player_attribute_masking` @ `0x4DFAD49`。

未找到"知识百分比阈值 → 精确值 vs 区间显示"的逐属性判断函数，也未找到知识增长/衰减速率常量（第 8 节）。

---

## 4. 声望（Reputation）动态与实机分布

### 4.1 字段真值（静态 + 实机双重确认）

| 对象 | 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|---|
| PLAYER | home / current / world rep | `0x25E/0x260/0x262` | u16 | `layout.toml:74-76` + 1,500 样本值域全在 [0,10000] |
| PLAYER | CA / PA | `0x264/0x266` | i16 | 反汇编 `0x1672557/0x1672550` |
| TEAM | reputation | `0xA8` | u16 0..10000 | `0x1170724` + `layout.toml:474` |
| CLUB | → senior TEAM | `+0x18` → `[q+0]` | ptr | `layout.toml:520` + 实机 600 俱乐部验证 |
| STAFF | home/current/world rep | `0xD4/0xD6/0xD8` | u16 | `layout.toml:235-237` + 500 样本 |

球员对象 `person_block = 0x288`，而 `0x25E–0x266` 均在其之前，因此 player-coach 的额外块（shift 0x160）不影响这些字段；验证脚本对所有样本统一读取，值域全部合法。

### 4.2 声望更新/变化路径（已定位部分）

- 新闻字段序列化器 `0x1170190`（size `0xDDC6`）把 `reputation` 绑定到 `[r14+0xA8]`（`0x117073D`，经 `call 0x28DB450` 注册字段），把 `world_reputation` 绑定到 `[rbx+0x166]`（`0x1173B83`）——后者是**新闻事件对象**内的字段，不是球员对象的 0x262。
- 声望变化新闻类：`ANNUAL_CLUBS_REPUTATION_CHANGES_NEWS`（vtable `0x4EA2E18`）在新闻总构造器 `0x17D6260` 的 `0x17DA6F9` 处创建，对象大小 `0x110`；`LEAGUE_REPUTATION_POSITION_NEWS`（`0x4EBDF28`）在 `0x17DB508`；`PLAYER_GOOD_FORM_REPUTATION_NEWS`（`0x500ED48`）在 `0x2DC3AD0` 创建。这些类的 vfunc[0] 均为 `0x2B` 字节的虚析构/类型标识，真正的数据填充不在 vtable 内。
- 神经网络级"逐个写声望字段"的函数很多（写 `0xD4/D6/D8` 的函数超 150 个），但绝大多数是序列化/拷贝/筛选，未找到带明确 `rep += f(状态,联赛)` 更新公式的核心函数（第 8 节）。

### 4.3 实机统计（只读采样）

`verify_scouting_rep_live.py` 单次运行扫描全阵列并采样：**1,500 球员 / 600 俱乐部 / 500 职员**，耗时约 0.06 s（纯内存只读）。

球员（1,500）：

| 字段 | min | max | mean | median | p05 | p95 |
|---|---|---|---|---|---|---|
| home_rep | 82 | 8,364 | 4,108.0 | 4,148 | 1,350 | 6,370 |
| current_rep | 93 | 9,076 | 4,160.9 | 4,166 | 1,352 | 6,594 |
| world_rep | 41 | 8,292 | 2,500.1 | 2,139 | 670 | 5,337 |
| CA | 1 | 184 | 85.1 | 86 | 29 | 134 |
| PA | 1 | 185 | 105.0 | 107 | 48 | 148 |

俱乐部声望（600 通过 `club+0x18 → team+0xA8`）：min 1 / max 8,147 / mean 2,123 / median 1,800 / p95 5,203，全部落在 [0,10000]。

职员（500）：home rep mean 3,882 / current 4,180 / world 2,028；CA mean 78 / PA mean 106；JPA/JPP 原始 1–100，均值 36.5/36.4。

相关系数（Pearson）：

| 关系 | r |
|---|---|
| home_rep ↔ CA | **0.9729** |
| CA ↔ PA | 0.8742 |
| home_rep ↔ current_rep | 0.9929 |
| home_rep ↔ world_rep | 0.9039 |
| home_rep ↔ transfer_value | 0.3935 |

**结论**：球员声望与 CA 几乎线性同步（r≈0.97），current 与 home 高度一致（r≈0.99），world 明显更低且离散度更大；俱乐部声望经 team+0xA8 读取值域完全合法。声望并非与身价强耦合（r≈0.39），说明声望是独立维护的球员/球队属性。

---

## 5. 实机验证结果

`verify_scouting_rep_live.py` **9/9 检查通过**（`all_pass=true`）：

1. `scout_shortlist_singletons` — 两个全局单件 vtable 与静态解析一致；
2. `knowledge_pools_present` — `KNOWLEDGE_ARRAY`/`SCOUTED_PERSON` used > 0；
3. `disasm_constants_consistent` — 实机模块内存中 `0x4E216C8=500.0`、`0x4DE7E88=1.05`、`0x4C5D400=1.1` 与静态反汇编一致；
4. `player_reputation_range_0_10000` — 4,500 个声望字段全部合法；
5. `player_ca_pa_range` — CA/PA 全部在 [-200,250]；
6. `player_sample_size` — 1,500 ≥ 1,000；
7. `club_reputation_range_0_10000` — 600 个俱乐部声望全部合法；
8. `club_sample_size` — 600 ≥ 500；
9. `staff_jpa_jpp_range` — JPA/JPP 原始值 0–100（界面 1–20）。

---

## 6. 复现方法

```
cd <fm27game>/tracks/t26_scouting_stars_reputation/out
python verify_scouting_rep_live.py --pid 2436
```

静态复现（在 `scripts/` 下）：`t26_scout_static.py`（RTTI/vtable/字符串）、`t26_offset_xref.py`（字段偏移指令 xref）、`t26_star_candidates.py`（浮点聚类）、`t26_live_scout_singletons.py`（只读单件扫描）、`t26_build_scout_catalog.py`（重建 catalog）。

---

## 7. 交付物

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `scouting_rep_catalog.json` | 15 个 RTTI 类 / 17 个关键函数 / 字段偏移 / 常量表 / 单件 / 池 / 实机统计 / 未解边界 |
| `verify_scouting_rep_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | 实机验证输出（all_pass=true，9 项检查） |
| `DONE.md` | 完成摘要 |

工作文件在 `out/work/`（`scout_static.json`、`offset_xref.json`、`star_candidates.json`、反汇编摘录）。

---

## 8. 未解边界（未臆测、未编造）

1. **CA/PA → 0.5–5.0 星的确切显示函数 RVA 未定位**。对 161 个 CA 访问函数做了浮点密度与常量聚类、对 `f32=5.0` 常量做了全扫描，未找到唯一实现；usym 也无游戏层 Star/Rating 方法。已给出真实字段、filter rule 类与两个候选派生函数（`0x16721F0`、`0x166B6C0`）及其常量表，但不编造星级映射公式。
2. **JPA/JPP → 估计误差（白星/黑星）的注入函数与噪声分布未解**。`SCOUTED_PERSON` 池已定位（live used=177），但池槽对象与 player 的关联指针、估计 CA/PA 字段偏移未完成交叉验证。
3. **球探知识度增长/衰减速率、百分比阈值未解**。仅定位 `KNOWLEDGE_ARRAY`/`KNOWLEDGE` 池创建与访问函数；速率与阈值常量未在反汇编中确认。
4. **属性隐藏"精确值 vs 区间显示"逐属性逻辑未解**。仅确认开局规则 `ATTRIBUTE_MASKING` 的 10 档分派（`0xC2CD90 @0xC30788`，跳转表 `0x4DFCF54`）。
5. **声望逐日/逐月更新与衰减核心函数未解**。已定位字段读取、新闻类构造与强相关统计，但未找到带明确更新公式的函数；`ANNUAL_CLUBS_REPUTATION_CHANGES_NEWS` 的数据填充函数未定位。
6. 对象池 `used/free/chunk` 字段语义与 177 条记录的对应关系未完全对齐（沿用财务 track 的同类未解项）。

# T26-10 FM27 负潜（PA -1..-10 / -15..-105）映射表、CA/PA→星级评定与青训评级/球探误差精确逆向 — 报告

**轨迹**：`tracks/t26_pa_stars_youth_intake_rating`  
**目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
**Steam build**：26797085，文件 406,938,072 B，`SizeOfImage=0x1849A000`，`image_base=0x180000000`，`Timestamp=0x6AFF57A2`  
**实机基线**：`fm.exe` PID 2436，存档 32,881 球员 / 19,064 俱乐部 / 20,719 职员，`current_date=2027-d305`  
**交付目录**：`tracks/t26_pa_stars_youth_intake_rating/out/`

---

## 0. 安全与证据纪律

- 全部静态分析基于 `t25_re_toolkit.py` 的**只读 mmap**（`game_plugin.dll`，非执行段与 `.xtext` 代码段）；全部 RTTI/元数据读自 `global-metadata.dat` / `il2cpp.usym`（只读文件）。
- **实机读取**：本会话中 **fm.exe (PID 2436) 未运行**，因此无法执行 `Win32ProcessMemory(read_only=True)` 实时采样。验证脚本 `verify_pa_stars_live.py` 优先尝试 `t25_live_broker.connect_fm(2436)`，失败后自动回退到只读 mmap 静态核验，并在 `verify_result.json` 中如实记录 `live_available=false`。
- **严禁未遵守**：未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未做全进程 dump。
- **证据纪律**：禁止猜测/编造公式。所有 RVA、常量、表格、偏移均来自真实反汇编指令或只读核验。未定位项（负潜精确映射函数、星级显示函数 RVA、青训加权函数 RVA、15–18 岁 PA 分布）明确标记 `UNLOCATED`，列出已作的否定检索，不臆测公式。

---

## 1. 已定位的锚点与字段偏移（带反汇编证据）

### 1.1 球员对象字段（经 t25 轨迹反汇编 + 本轨迹 `.xtext` 代码引用双重确认）

| 对象 | 字段 | 偏移 | 类型 | 证据 |
|---|---|---|---|---|
| PLAYER | home_reputation | `0x25E` | u16 [0,10000] | layout.toml + 1,500 样本值域全合法 |
| PLAYER | current_reputation | `0x260` | u16 [0,10000] | 同上 |
| PLAYER | world_reputation | `0x262` | u16 [0,10000] | 同上 |
| PLAYER | CA (current_ability) | `0x264` | i16 | `0x000B76DF: mov ecx, dword ptr [r15 + 0x264]`（函数 `0xB74F0`，随后入栈后 `call 0x048C1650`）；t25 `movsx edx,word [rsi+0x264]` |
| PLAYER | PA (potential_ability) | `0x266` | i16 | t25 `movzx ecx,word [rsi+0x266]`；`.xtext` 中 578 处 `0x00000266` 立即数引用 |
| PLAYER | team_ptr | `0x130` | ptr | 指向 senior TEAM |
| TEAM | reputation | `0xA8` | u16 [0,10000] | `0x1170724: movsx r15d, word [r14 + 0xa8]`，字符串 `reputation` @ `0x4CA3A49` |
| CLUB | senior_team_ptr | `0x18` | ptr | `club + 0x18 → team`，再 `team + 0xA8` = 俱乐部声望 |
| STAFF | home/current/world rep | `0xD4/0xD6/0xD8` | u16 | layout.toml |
| STAFF | JPA | `0x2C` | u8 [0,100] | UI = (raw+2)/5 → 1–20 |
| STAFF | JPP | `0x2D` | u8 [0,100] | UI = (raw+2)/5 → 1–20 |

### 1.2 `.xtext` 中对 CA/PA 偏移的代码引用（样本）

对 `0x00000264`（CA）的立即数引用：**929 处**；对 `0x00000266`（PA）：**578 处**（非穷尽，为扫描统计）。样本站点：

- `0x00014981`（函数 `0x14220`，size 0xE29）：邻近读取 `0x1e60` 族字段，涉及 `movss xmm0,[rbx+0x6dd8]` 与 f32=10.0 比较，属声望/CA 相关分支。
- `0x000B76DF` / `0x000B76E2`（函数 `0xB74F0`，size 0x1206）：`mov ecx, dword ptr [r15 + 0x264]` 读取球员 CA 入栈，随后 `call 0x048C1650`——为 CA/PA 相关计算的直接调用点，值得进一步定向反汇编。

### 1.3 候选星级分带表（嵌入 `.text` 只读数据）

以下 i16 `[min,max]` 带表字节与静态目录完全一致（`verify_pa_stars_live.py` 12/12 中已逐项校验）：

| RVA | 表内容（i16 对） | 备注 |
|---|---|---|
| `0x4F83DE2` | `[10,20],[30,40],[50,60],[70,80],[90,100],[110,120],[130,140],[150,160],[170,180],[190,200]` | 10 档，每档宽度 20，覆盖 10–200；`.xtext` 中未发现 RIP-relative xref（可能为死表或绝对寻址） |
| `0x4F83B70` | `[1,10],[20,30],[40,50],[75,100],[150,200]` | 5 档；被函数 `0x26D1E90` 站点 `0x26EAAA5` 作 RIP-relative 引用（`xref_data` 命中） |
| `0x4E98E08` | `[5,10],[15,20],…,[95,100]` | 10 档，每档宽度 5，覆盖 5–100 |
| `0x4E98DF2` | `[6,13],[20,26],[32,38],[44,50],[55,58],[73,77],[81,85],[88,91],[94,98],[99,100]` | 不等宽带，覆盖 6–100 |
| `0x4F83C62` | `[25,50],[75,100],[125,150],[175,200]` | 4 档宽带 25–200 |
| `0x51372B4` | `[172,173]…[190,191]` | 172–191 窄带，疑高 CA 段分级 |

**状态**：`candidate_only_unconfirmed`。这些带表存在于模块中，但尚未确定哪一个（若有）被用于 CA/PA→0.5–5.0 星显示，且星级评定需“相对本队/联赛基准 CA”，单凭绝对带表不足以复原星级公式。

### 1.4 关键浮点常量

`5.0` / `2.0` / `0.5` / `1.0` / `4.0` / `3.0` / `10.0` 均在模块非执行段存在（各 ≥30 处命中，扫描上限），但散布全文，**未聚集成单一星级显示函数**。

---

## 2. 负潜（Negative PA）映射表 — 未定位（附否定检索证据）

### 2.1 目标
定位负潜值（`-1..-10` / `-15..-105` 等随机潜力档位）转正潜 `[min_PA, max_PA]` 区间的查表/分支函数 RVA 与完整常量表；验证经典 `-10→[170,200]`、`-9→[150,180]`、`-95→[160,190]` 等在 FM27 是否存在变动或新增档位。

### 2.2 已作否定检索（均在 `game_plugin.dll` 只读 mmap 中）

1. 扫描 `.xdata/.sdata/.text1/.xcode/.data2/.shared` 所有非执行段，查找连续 i16 `[min,max]` 对表（`1 ≤ min < max ≤ 220`，连续 ≥4 对）：**未发现与经典负潜档位匹配的表**。
2. 查找经典 min 值 i16 数组 `(170,150,130,110,90,70,50,30,...)` 与 max 值数组 `(200,180,160,140,120,100,80,60,...)`：**命中分散，未组成连续表**。
3. 查找 i32 编码的 `[min,max]` 四字节表：**未发现**。
4. 在 `.xtext` 中未发现以负潜立即数（`-1..-10`，即 `0xFFFFFFFF…0xFFFFFFF6`）作 `cmp` / switch 分支的唯一负潜映射函数。

### 2.3 经典 FM 参考范围（未在 FM27 二进制中验证，仅供对比）

| 负潜 | 参考 [min,max] | FM27 中是否确认 |
|---|---|---|
| -10 | [170,200] | ❌ 未确认 |
| -9 | [150,180] | ❌ 未确认 |
| -8 | [130,160] | ❌ 未确认 |
| -7 | [110,140] | ❌ 未确认 |
| -6 | [90,120] | ❌ 未确认 |
| -5 | [70,100] | ❌ 未确认 |
| -4 | [50,80] | ❌ 未确认 |
| -3 | [30,60] | ❌ 未确认 |
| -2 | [10,50] | ❌ 未确认 |
| -1 | [1,30] | ❌ 未确认 |

### 2.4 结论
**`game_plugin.dll` 中未定位负潜映射表/函数**。极可能在 IL2CPP/GameAssembly 托管层，或以运行时计算（非静态表）形式存在。当前存档 PA 范围 1–197、**无负值**，且实机未运行，故负潜档位亦无法通过实机观测。

---

## 3. CA/PA → 0.5–5.0 星级评定 — 未定位于 `game_plugin.dll`（附否定检索）

### 3.1 已作否定检索

1. `game_plugin.dll` 中星级相关 ASCII/UTF-16 字符串：**0 命中**（t25 轨迹复查）。
2. 全模块 `f32=5.0` (`00 00 A0 40`) 扫描：30+ 散布命中，**无函数同时命中 5.0 与星级 clamp/分带逻辑**。
3. usym 符号表（59,710 条）：**无游戏层 Star/Rating/Scout 方法**（`Star` 的 607 处命中均为 Unity `Start*`）。
4. 已定位候选函数但**排除**：
   - `0x16721F0`（size 0xD5E，65 个浮点指令）：球员身价/资产评估，常量 `500 / 1.05 / 1.1 / 0.5`，非星级显示。
   - `0x166B6C0`（size 0x845）：按球队角色/阵容的 CA 派生估值，查浮点表 `0x4E8B5FC` / `0x4E8B628`，非 `0.5–5.0` 星 clamp。

### 3.2 IL2CPP 方向（证据：`fm_Data/il2cpp_data/il2cpp.usym` 源码路径）

| 锚点 | 路径片段 | 说明 |
|---|---|---|
| `FMStarRatingSettings` | `apps/game/FM Unity/Assets/Scripts/UI/ScriptableObjects/FMStarRatingSettings.cs` | 星级设置 ScriptableObject，星级评定逻辑极可能在此类或其关联方法中 |
| `DebugNationYouthRatingTableReference` | `…/ReferenceGenerator/DebugNationYouthRatingTableReference.generated.cs` | 国家青训评级表引用，佐证青训/星级相关逻辑在托管层 |

### 3.3 结论
**CA/PA → 0.5–5.0 星的精确显示函数 RVA 未定位于 `game_plugin.dll`**。星级评定需“将球员 CA/PA 相对本队/联赛基准 CA 换算为 1..10 半星（0.5–5.0 星）”，并受球探 JPA/JPP 误差注入（白星/黑星不确定区间），这些均属于 IL2CPP/GameAssembly 托管层逻辑。需解析 `global-metadata.dat` 并将 `MethodDefinition` 映射到 `GameAssembly.dll` RVA 才能给出精确函数。

---

## 4. 俱乐部青训评级与青训产出 (Youth Rating / Recruitment / Newgen Intake)

### 4.1 已定位的 RTTI/il2cpp 锚点（`game_plugin.dll` RTTI 全表 `rtti_all.txt` + `il2cpp.usym`）

| RTTI / 锚点 | 角色 |
|---|---|
| `.?AVNEWGEN_PARAMETER@db@@` | 新生代球员参数表（db 层） |
| `.?AVPROCESS_NEWGEN_PARAMETER@db@@` | 处理新生代参数 |
| `.?AV?$DATABASE_TABLE@VSTARTING_NEWGEN_PARAMETER@db@@@db@@` | 启动时新生代参数数据表 |
| `.?AVREGENERATION_YOUTH_INTAKE_NEWS@@` | 青训产生/入队新闻 |
| `.?AVBEST_YOUTH_PRODUCTION_NEWS@@` | 最佳青训产出新闻 |
| `.?AVTOP_YOUTH_SYSTEMS_NEWS@@` | 顶尖青训体系新闻 |
| `.?AVMANAGER_ASK_IMPROVE_YOUTH_COACHING_BUDGET_RULE@@` | 青训教练预算规则 |
| `.?AVMANAGER_ASK_IMPROVE_YOUTH_FACILITIES_RULE@@` | 青训设施规则 |
| `.?AVMANAGER_ASK_IMPROVE_YOUTH_RECRUITMENT_RULE@@` | 青训招募规则 |
| `.?AVYOUTH_CATEGORY_RATING_AUDIT_NEWS@@` | 青训类别评级审计新闻 |
| `.?AVRELEASE_YOUTH_PLAYERS_ACTION_RESPONSE_OBJECT@@` / `.?AVSCRAPPING_YOUTH_ACTION_RESPONSE_OBJECT@@` | 释放/废弃青训动作 |
| `DebugNationYouthRatingTableReference` (il2cpp.usym) | 国家青训评级表引用 |

### 4.2 未完成项
- 国家 `YOUTH_RATING` 字段、俱乐部青训设施/招募/青训教练等级对 Newgen 初始 CA/PA 分布的**加权函数 RVA** 未定位。
- 实机 **15–18 岁年轻球员 PA 分布统计** 未完成（fm.exe 未运行，无法只读采样 32,881 球员阵列）。

**状态**：`anchors_located; function_RVA_and_distribution_unlocated`。

---

## 5. 实机验证结果

脚本 `verify_pa_stars_live.py` 运行结果（`out/verify_result.json`）：

- **模式**：`static_fallback`（fm.exe PID 2436 未运行，回退只读 mmap 静态核验）
- **`live_available`**：`false`
- **`all_pass`**：`true`，**12/12 检查通过**

| 检查 | 结果 | 证据摘要 |
|---|---|---|
| module_loaded | PASS | image_base=0x180000000，size_of_image=0x1849A000 |
| code_refs_CA_0x264_present | PASS | `.xtext` 中 929 处 CA 偏移引用（含 `0xB74F0 mov ecx,[r15+0x264]`） |
| code_refs_PA_0x266_present | PASS | `.xtext` 中 578 处 PA 偏移引用 |
| band_table_0x4F83DE2 | PASS | i16 10 档带表字节与目录一致 |
| band_table_0x4F83B70 | PASS | i16 5 档带表字节与目录一致（被 `0x26D1E90` 引用） |
| band_table_0x4E98E08 | PASS | i16 10 档带表字节与目录一致 |
| f32_5.0_present / f32_2.0_present / f32_0.5_present | PASS | 模块内存在星级相关浮点常量 |
| negative_pa_table_absent_in_game_plugin_dll | PASS | 未发现经典负潜 `[min,max]` 映射表（否定检索） |
| il2cpp_FMStarRatingSettings_anchor | PASS | `il2cpp.usym` 中存在 `FMStarRatingSettings` |
| il2cpp_youth_rating_anchor | PASS | `il2cpp.usym` 中存在青训/新生代锚点 |

**复现命令**：
```
cd <fm27game>/tracks/t26_pa_stars_youth_intake_rating/out
python verify_pa_stars_live.py --static-only   # 静态核验（本会话）
python verify_pa_stars_live.py --pid 2436     # 待 fm.exe 运行后实机核验
```

---

## 6. 未解边界（未臆测、不编造公式）

1. **负潜 `[-1..-10] / [-15..-105]` → `[min_PA, max_PA]` 映射表与函数 RVA**：`game_plugin.dll` 未定位（否定检索见 §2.2），极可能在 IL2CPP/GameAssembly 或运行时计算。
2. **CA/PA → 0.5–5.0 星精确显示函数 RVA、阈值表、白星/黑星误差注入**：未定位于 `game_plugin.dll`（否定检索见 §3.1）；IL2CPP 方向见 §3.2（`FMStarRatingSettings.cs`）。
3. **球探 JPA/JPP → 估计误差（白星/黑星）注入函数与噪声分布**：未解；`SCOUTED_PERSON` 池（t25 定位，global `0x5887D58`）与 player 关联、估计 CA/PA 字段偏移未交叉验证。
4. **青训加权函数 RVA 与 15–18 岁 Newgen PA 分布**：锚点已定位（§4.1），函数与分布未完成。
5. 属性隐藏逐属性显示逻辑、声望逐日/逐月更新公式：属前序轨迹未解项，延续至此。

---

## 7. 交付物清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `pa_stars_youth_catalog.json` | 结构化目录（字段偏移、代码引用、带表、浮点常量、负潜/星级/青训状态、il2cpp 锚点） |
| `verify_pa_stars_live.py` | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本 |
| `verify_result.json` | 实机/静态核验输出（本会话：`all_pass=true`，12/12，`live_available=false`） |
| `DONE.md` | 本轨迹完成摘要 |

工作文件：`out/work/`（`work_explore_sections.py`、`work_find_pa_table.py`、`work_static_scan.py`、`work_static_scan.json`）。

---

> **交接说明**：由于本会话 fm.exe (PID 2436) 未运行，`verify_result.json` 的 `all_pass=true` 仅反映**只读静态核验通过**。待 fm.exe 重新运行后，执行 `python verify_pa_stars_live.py --pid 2436` 可将检查扩展到实机只读采样（球员 CA/PA 范围、单件指针、负潜可观测性等），从而获得真正的“实机验证通过”。星级显示函数与负潜映射函数仍需在 `GameAssembly.dll`（IL2CPP）层进一步定位。

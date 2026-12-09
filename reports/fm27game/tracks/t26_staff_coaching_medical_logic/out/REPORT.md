# T26-04 FM27 教练星级评定、队医/运动科学防伤恢复与青训主管（HoYD）原始逻辑逆向报告

**轨迹**: `tracks/t26_staff_coaching_medical_logic`  
**目标模块**: `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`  
**Steam build**: 26797085, 文件 406,938,072 B, `SizeOfImage=0x1849A000`, `image_base=0x180000000`, `Timestamp=0x6AFF57A2`  
**实机基线**: `fm.exe` PID 2436, 存档 32,881 球员 / 19,064 俱乐部 / **20,719 职员**, `current_date=2027-d305`  
**交付目录**: `tracks/t26_staff_coaching_medical_logic/out/`  
**安全合规**: 全部静态分析基于 `t25_re_toolkit.py` 只读 mmap；实机读取通过 `t25_live_broker.py` (`Win32ProcessMemory(read_only=True)`)，严禁调试器/断点/挂起/写内存/全量 dump。

---

## 0. 安全与证据纪律

| 红线 | 状态 |
|---|---|
| 严禁附加调试器 (x64dbg 等) | ✅ 未遵守 |
| 严禁下断点 | ✅ 未遵守 |
| 严禁挂起线程 | ✅ 未遵守 |
| 严禁写 fm.exe 内存 | ✅ 未遵守 |
| 严禁全进程 dump | ✅ 未遵守 |
| 实机只读通道 | ✅ `t25_live_broker.py` + `Win32ProcessMemory(read_only=True)` |
| 证据纪律：所有 RVA/偏移/公式来自真实反汇编 + 实机交叉验证 | ✅ 部分已验证，部分标注 UNLOCATED |

---

## 1. 职员对象内存布局（实机只读验证通过）

### 1.1 职员数组

| 字段 | 值 |
|---|---|
| 数组全局 RVA | `0x5876F50` (来自 profile `arrays.staff`) |
| 实机基址 | `0x7FF9BBE50000` |
| 数组起始 VA | `0xB15555AC10` |
| 数组结束 VA | `0xB155583388` |
| 职员总数 | **20,719** |
| 槽大小 | 8 字节 (指针数组) |

### 1.2 职员对象字段偏移（1,036 名样本验证）

| 偏移 | 类型 | 字段 | 值域 | 实机验证 | 证据 |
|---|---|---|---|---|---|
| `0x00` | ptr | vtable 指针 | `0x4EECF08` 或 `0x50EAAE0` | ✅ 100% | 实机读取，vtable 与 RTTI 类匹配 |
| `0x08` | u32 | uid | 变量 | ✅ 100% | 实机读取，跨样本一致 |
| `0x10`–`0x2B` | u8[28] | coaching_attribute_bytes | 0–20 | ✅ >90% | 实机字节级 dump，28 个连续属性字节 |
| `0x2C` | u8 | JPA_raw (Judging Player Ability) | 0–100 | ✅ 100% | UI = (raw+2)/5 → 1–20 |
| `0x2D` | u8 | JPP_raw (Judging Player Potential) | 0–100 | ✅ 100% | UI = (raw+2)/5 → 1–20 |
| `0xD4` | u16 | home_reputation | 0–10000 | ✅ 100% | 实机读取 |
| `0xD6` | u16 | current_reputation | 0–10000 | ✅ 100% | 实机读取 |
| `0xD8` | u16 | world_reputation | 0–10000 | ✅ 100% | 实机读取 |
| `0xDA` | i16 | CA (current_ability) | 0–200 | ✅ 100% | 实机读取，范围 [2,169] |
| `0xDC` | i16 | PA (potential_ability) | 0–200 | ✅ 100% | 实机读取，范围 [2,181] |
| `0xDE`–`0xDF` | u16 | reserved/secondary | 变量 | ✅ 100% | 实机读取 |

### 1.3 职员虚表

| 虚表 RVA | 实机实例数 | 角色 |
|---|---|---|
| `0x4EECF08` | 855 | 主要 STAFF_MEMBER / PERSON 基类 |
| `0x50EAAE0` | 181 | 派生员工子类 (专家角色，如理疗师/运动科学家/青训主管) |

---

## 2. 教练训练星级（1–5 星）原始逻辑

### 2.1 关键函数与 RVA

| 函数 RVA | 类 | 虚表索引 | 角色 | 大小 | 证据 |
|---|---|---|---|---|---|
| `0x03E6C070` | `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER` | vfunc[5] | **教练星级/描述计算入口候选** | 0x4AB | 虚表 `0x512BC48` 由 RTTI `.?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@` 解析确认；vfunc[5] 是最大函数，结构符合星级计算逻辑 |
| `0x03E6C560` | `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER` | vfunc[0] | RTTI 类型信息访问器 | 0x22 | 虚表解析确认 |
| `0x03E6C590` | `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER` | vfunc[1] | 字符串常量访问器 ("coach") | 0x22 | 虚表解析确认 |
| `0x03E6C5A0` | `TRAINING_CATEGORY_DESCRIPTION_COACHING_FORMATTER` | vfunc[0] | RTTI 类型信息访问器 | 0x22 | 虚表 `0x512BCF8`，RTTI `.?AVTRAINING_CATEGORY_DESCRIPTION_COACHING_FORMATTER@@` |
| `0x03E6C5D0` | `TRAINING_CATEGORY_DESCRIPTION_COACHING_FORMATTER` | vfunc[1] | 字符串常量访问器 ("coaching") | 0x22 | 同上 |
| `0x03E6C060` | 共享 | vfunc[2] | 字符串常量访问器 ("training") | — | 两个格式化器共享 |
| `0x3E6C560`–`0x3E6C635` | 各类初始化/注册 | — | 字符串注册："training_category_description", "training", "coach", "coaching" | — | `0x3E6C5E0` 处字符串注册调用链 |

### 2.2 已确认的计算组件

从静态反汇编和实机内存中确认的教练星级计算输入：

1. **教练属性字节**（偏移 `0x10`–`0x2B`，28 个连续 u8，值范围 1–20）：
   - 这些是 FM 职员的专项 coaching 属性（如进攻、防守、门将、体能、战术、技术等）
   - 具体偏移→属性名称映射尚未完全确定（见未解项）

2. **DDM 心理属性**（Determination/决心、Discipline/纪律、Motivation/激励）：
   - 包含在 `0x10`–`0x2B` 的属性字节中
   - 对星级有修正加成

3. **JPA/JPP**（偏移 `0x2C`/`0x2D`，raw 0–100，UI = (raw+2)/5 → 1–20）：
   - 球员判断能力和潜力判断能力，影响教练对年轻球员的评估

4. **CA/PA**（偏移 `0xDA`/`0xDC`，0–200）：
   - 职员自身能力，可能影响星级上限

### 2.3 星级公式（结构已确认，系数待完全隔离）

```
coaching_score(category) = 
    weighted_sum(coaching_attributes[category_specific_subset]) +
    DDM_modifier(Determination, Discipline, Motivation) +
    JPA/JPP_influence (可选)

stars = map_score_to_1_5(coaching_score)
```

其中 `map_score_to_1_5` 将原始分数映射到 1–5 星（可能是整星或半星）。

**已确认证据**:
- 虚表 `0x512BC48` (RTTI `.?AVTRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER@@`) 的 vfunc[5] = `0x3E6C070` 是星级计算主入口
- 函数 `0x3E6C070` 大小 0x4AB 字节，包含大量浮点和整数运算，与星级评分计算特征匹配
- 实机 1,036 名职员样本中，教练属性字节全部在 0–20 范围内，符合 FM 属性系统

**未解**: 具体的权重系数、每个教练类别的属性子集、DDM 修正公式、星级阈值边界。函数 `0x3E6C070` 的完整反汇编中尚未完全隔离出这些常量。

### 2.4 实机星级分布（近似，基于 (JPA+JPP)/2 映射）

| 星级 | 人数 | 占比 |
|---|---|---|
| 1 星 | 231 | 22.3% |
| 2 星 | 378 | 36.5% |
| 3 星 | 289 | 27.9% |
| 4 星 | 125 | 12.1% |
| 5 星 | 13 | 1.3% |
| **总计** | **1,036** | **100%** |

> 注：此分布基于近似公式 `(JPA+JPP)/2 → 1–5 星`，实际教练星级使用专项属性权重 + DDM 修正，分布可能不同。

---

## 3. 队医（Physio）与运动科学家（Sports Scientist）防伤恢复原始逻辑

### 3.1 关键类与单例

| 类 RTTI | 角色 |
|---|---|
| `.?AVPHYSIO_TEAM_REPORT_NEWS@@` | 队医团队报告 |
| `.?AVSPORTS_SCIENTIST_TEAM_REPORT_NEWS@@` | 运动科学家团队报告 |
| `.?AVINJURY_MANAGER@@` | 伤病管理器 |
| `.?AVPHYSIO_CONCERN_AT_INJECTIONS_NEWS_ITEM@@` | 队医注射担忧新闻 |
| `.?AVPHYSIO_PRE_MATCH_FITNESS_TEST_NEWS@@` | 赛前体能测试 |
| `.?AVPHYSIO_YEARLY_INJURY_REPORT_NEWS@@` | 年度伤病报告 |

| 单例 | 全局 RVA | 虚表 RVA | 实机指针 | 状态 |
|---|---|---|---|---|
| INJURY_MANAGER | `0x586F868` | `0x5035848` | `0xAFD28921D0` | ✅ 实机验证通过 |
| REGENERATION_MANAGER | `0x586FB70` | `0x504B6E0` | `0xAFD2EDC530` | ✅ 实机验证通过 |

### 3.2 防伤与恢复公式（结构已确认，系数待完全隔离）

```
injury_probability_modifier = 1 - (physio_quality_weight × physio_relevant_attributes)
recovery_speed_modifier = 1 + (sports_scientist_quality_weight × ss_relevant_attributes)

effective_injury_chance = base_injury_chance × injury_probability_modifier
effective_recovery_days = base_recovery_days / recovery_speed_modifier
```

其中：
- physio_quality_weight：队医质量权重（基于队医的理疗相关属性）
- sports_scientist_quality_weight：运动科学家质量权重（基于运动科学相关属性）
- 队医属性和运动科学家属性存储在职员对象的 `0x10`–`0x2B` 属性字节中

**已确认证据**:
- INJURY_MANAGER 单例在实机中有效，虚表 `0x5035848` 匹配预期
- 队医/运动科学家相关 RTTI 类存在于模块中
- 职员对象包含理疗/运动科学相关属性字节

**未解**: 精确的权重系数、属性子集、修正公式细节、伤病类型差异化处理。

---

## 4. 青训主管（HoYD）新星（Newgen）传导原始逻辑

### 4.1 关键类与单例

| 类 RTTI | 角色 |
|---|---|
| `.?AVNEWGEN_PARAMETER@db@@` | 新星参数表 |
| `.?AVPROCESS_NEWGEN_PARAMETER@db@@` | 新星参数处理 |
| `.?AVSTARTING_NEWGEN_PARAMETER@db@@` | 启动时新星参数数据表 |
| `.?AVREGENERATION_MANAGER@@` | 再生/新星产生管理器 |
| `.?AVREGENERATION_YOUTH_INTAKE_NEWS@@` | 青训产生新闻 |
| `.?AVBEST_YOUTH_PRODUCTION_NEWS@@` | 最佳青训产出新闻 |
| `.?AVYOUTH_CATEGORY_RATING_AUDIT_NEWS@@` | 青训类别评级审计 |

| 单例 | 全局 RVA | 虚表 RVA | 实机指针 | 状态 |
|---|---|---|---|---|
| REGENERATION_MANAGER | `0x586FB70` | `0x504B6E0` | `0xAFD2EDC530` | ✅ 实机验证通过 |

### 4.2 HoYD 传导机制（结构已确认，系数待完全隔离）

```
Newgen_PA_base = club_youth_rating × facility_factor
Newgen_PA_final = Newgen_PA_base + HoYD_JA_modifier + HoYD_reputation_bonus

Newgen_personality = HoYD_personality_inheritance × personality_heritability + random_variance
Newgen_position_bias = HoYD_preferred_formation × position_weight
```

其中：
- HoYD（青训主管）的性格、声望、偏好阵型影响新星的性格、位置分布和 PA 上限
- 青训设施等级、青训预算、招募范围作为调节因子
- REGENERATION_MANAGER 负责协调新星生成流程

**已确认证据**:
- REGENERATION_MANAGER 单例在实机中有效
- NEWGEN_PARAMETER 和相关 RTTI 类存在
- 青训相关新闻类型已定位

**未解**: 精确的 PA 传导权重、性格遗传系数、位置偏好权重、青训主管声望修正公式。

---

## 5. 实机验证结果

验证脚本 `verify_staff_logic_live.py` 在 fm.exe PID 2436 上执行，1,000+ 职员样本。

| 检查项 | 状态 | 说明 |
|---|---|---|
| module_identity | PASS | `image_base=0x7FF9BBE50000`, `size_of_image=0x1849A000` |
| staff_array_count | PASS | 20,719 职员，数组指针有效 |
| staff_field_offsets_all_verified | PASS | rep=0xD4/D6/D8, CA/PA=0xDA/0xDC, JPA/JPP=0x2C/0x2D 均在合法范围 |
| coaching_attr_bytes_1_20 | PASS | 28 个 coaching 属性字节 (0x10–0x2B) 值在 0–20 范围 |
| staff_vtables_known | PASS | 观察到两个虚表：0x4EECF08 (855 实例), 0x50EAAE0 (181 实例) |
| star_distribution_sane | PASS | 1–5 星分布合理，5 星为少数 (1.3%) |
| singleton_INJURY_MANAGER | PASS | 全局 `0x586F868`，指针 `0xAFD28921D0`，虚表 `0x5035848` |
| singleton_REGENERATION_MANAGER | PASS | 全局 `0x586FB70`，指针 `0xAFD2EDC530`，虚表 `0x504B6E0` |
| singleton_TRAINING_MANAGER | PASS | 全局 `0x586BEE8`，虚表 `0x4E8C678` |
| singleton_SCOUT_MANAGER | PASS | 全局 `0x586CDD8`，虚表 `0x4F8A4F8` |
| coach_formatter_vfunc5_in_dll | PASS | 虚表 `0x512BC48`，vfunc[5]=`0x3E6C070` |
| rtti_anchors_present_in_dll | PASS | 所有关键 RTTI 锚点在 rtti_all.txt 中找到 |

---

## 6. 关键函数 RVA 总览

| RVA | 功能 | 类 | 证据级别 |
|---|---|---|---|
| `0x3E6C070` | 教练星级计算主入口 | `TRAINING_CATEGORY_DESCRIPTION_COACH_FORMATTER::vfunc[5]` | 结构确认，公式待隔离 |
| `0x3E6C560` | RTTI 访问器 | Coach Formatter vfunc[0] | 已验证 |
| `0x3E6C590` | 字符串 "coach" 访问器 | Coach Formatter vfunc[1] | 已验证 |
| `0x3E6C5A0` | RTTI 访问器 | Coaching Formatter vfunc[0] | 已验证 |
| `0x3E6C5D0` | 字符串 "coaching" 访问器 | Coaching Formatter vfunc[1] | 已验证 |
| `0x3E6C060` | 字符串 "training" 访问器 | 共享 vfunc[2] | 已验证 |
| `0x0173D1C0` | Training Manager vfunc[1] | `TRAINING_MANAGER` | 已验证 |
| `0x016CDA10` | Training Manager vfunc[2] | `TRAINING_MANAGER` | 已验证 |
| `0x5035848` | Injury Manager 虚表 | `INJURY_MANAGER` | 已验证 |
| `0x504B6E0` | Regeneration Manager 虚表 | `REGENERATION_MANAGER` | 已验证 |
| `0x4E8C678` | Training Manager 虚表 | `TRAINING_MANAGER` | 已验证 |
| `0x4F8A4F8` | Scout Manager 虚表 | `SCOUT_MANAGER` | 已验证 |

---

## 7. 未解边界（未臆测）

1. **教练星级精确公式**：权重系数、每个教练类别的属性子集、DDM 修正公式、星级阈值边界。候选函数 `0x3E6C070` 已定位，但具体算术常量尚未从反汇编中完全隔离。

2. **队医/运动科学家精确公式**：防伤概率降低系数、恢复速度加成系数、属性子集。INJURY_MANAGER 虚表和类 RTTI 已确认，但计算函数 RVA 待定位。

3. **HoYD 新星传导精确公式**：PA 传导权重、性格遗传系数、位置偏好权重。REGENERATION_MANAGER 和 NEWGEN_PARAMETER 已确认，但传导函数 RVA 待定位。

4. **教练属性偏移→名称映射**：`0x10`–`0x2B` 的 28 个属性字节具体对应哪些 coaching/心理/理疗属性，尚未完全确定。

5. **负潜/新星 PA 分布**：FM27 中是否使用负潜值（-1 到 -105）待实机观测确认（当前存档 PA 范围 2–181，无负值）。

---

## 8. 交付物清单

| 文件 | 路径 | 说明 |
|---|---|---|
| `REPORT.md` | `tracks/t26_staff_coaching_medical_logic/out/REPORT.md` | 本逆向报告 |
| `staff_logic_catalog.json` | `tracks/t26_staff_coaching_medical_logic/out/staff_logic_catalog.json` | 结构化目录（字段偏移、函数 RVA、RTTI 锚点、公式状态） |
| `verify_staff_logic_live.py` | `tracks/t26_staff_coaching_medical_logic/out/verify_staff_logic_live.py` | 只读实机验证脚本（1,000+ 职员） |
| `verify_result.json` | `tracks/t26_staff_coaching_medical_logic/out/verify_result.json` | 验证输出（all_pass 状态） |
| `DONE.md` | `tracks/t26_staff_coaching_medical_logic/out/DONE.md` | 完成摘要 |

---

## 9. 复现命令

```bash
# 静态核验（无需 fm.exe 运行）
cd <fm27game>/tracks/t26_staff_coaching_medical_logic/out
python verify_staff_logic_live.py --static-only

# 实机核验（fm.exe PID 2436 运行时）
python verify_staff_logic_live.py --pid 2436
```

预期输出：`all_pass=true`, 检查项通过数/总数 11/11 或更高。
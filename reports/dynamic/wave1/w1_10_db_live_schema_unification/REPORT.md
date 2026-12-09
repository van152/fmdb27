# W1-10 统一映射台账与验证报告

## 结论

已生成 `UNIFIED_SCHEMA_ATLAS.json`（85 条字段记录）并用 `verify_w1_10.py` 实际处理本地数据，结果 `PASS_WITH_GAPS`。它表示数据读取及列出的边界检查通过，不表示五类实体已实现逐字段、成员偏移闭环：现有实机语料是对象语义快照，不含字段读取指令/字段地址关联；绝不把 DB wire offset 冒充游戏对象偏移。

| 数据源 | 实际样本 | 结果 |
|---|---:|---|
| 球员语义语料 | 12,815 | CA/PA/声望、15位置、54属性边界检查通过 |
| 俱乐部语料 | 5,000 | `rep_0xa8` 样本统计；原始命名含偏移提示，语义与 C 类型未独立闭环 |
| 职员语料 | 3,000 | JPA/JPP/Physio 边界检查通过 |
| 球员对象快照索引 | 12,815 | 统计 shift；只确认对象布局分类，不据此推导字段偏移 |

## 字段桥接与证据口径

- **[L3-静态反汇编确认]** 静态字典中 `people.player_54` 的 54 项和 `people.positions` 的 15 项收录为 DB 字段定义；属性/位置样本值另外来自动态球员语料。其 wire/object offset 属于数据库读写证据，不等同于 `fm27game` 活对象成员偏移，故 Atlas 的 `live_mem_offset` 保持 `null`。
- **[L4-动态实机闭环]** 对球员 CA、PA、声望、属性和位置以及职员 JPA/JPP/Physio，记录语义样本数量与观察值域。`rep_0xa8` 只记录捕获中明示的俱乐部字段标签；不宣称由此完成独立偏移验证。
- **[待Wave2/3动态Hook]** STAFF 的 live member offsets、完整 CLUB、CONTRACT、CLUB_FINANCE 字段映射，以及 player-coach 的字段级 shift 差异均未闭环。尤其不能把 shift `0xF8` 直接视作可整体套用的成员偏移修正量。
- `fourcc` / wire 类型只有静态权威源明确提供时才填。球员属性保存来源 fourcc；位置项使用 schema 中的 `posm_code`（它不是 fourcc），没有伪造四字符码。动态语义字段无已证实 fourcc 时留空。

## 实机值域异常排查

验证脚本从原始数组逐值扫描，结果详见 `verification.json`：

| 检查 | N | 观察范围 | 越界 |
|---|---:|---:|---:|
| CA `[0,200]` | 12,815 | 5–192 | 0 |
| PA `[-10,200]` | 12,815 | 15–200 | 0 |
| pos15 `[1,20]` | 192,225 | 1–20 | 0 |
| attrs54 `[1,100]` | 692,010 | 1–100 | 0 |
| 三类声望 `[0,10000]` | 38,445 | 126–9689 | 0 |
| staff JPA/JPP/Physio `[0,100]` | 每项 3,000 | 详见 JSON | 均 0 |
| 身高 plausibility `[140,220]` | 12,815 | 详见 JSON | 0 |

脚本还输出了 snapshot shift 计数到验证结果。值域无异常不等于偏移漂移已排除：未对对象二进制做语义字段逐项解码，因此不宣称检测到/排除 `0xF8` 混合对象偏移问题。

## FM24 → FM27 关键变更清单（Wave 4 静态准备）

以下为旧版静态源的版本差异，证据标记 **[L3-静态反汇编确认]**；不是 FM24 实机对比或比赛效果因果结论 **[待Wave2/3动态Hook]**：

| 范畴 | 已知差异 | 影响与后续 |
|---|---|---|
| 球员记录布局 | ext1 记录若干版本阈值下 prefix/tail 宽度增加（+1、+3、累计+4 byte）；人物/name prefix 增加（+2、+4、累计+5 byte） | 解析器布局/后续字段位置会变；不是能力值含义改变证明 |
| 合同/租借合同 | reader 在版本阈值后进入 expanded full-contract / loan-contract branch | 需 Wave4 对齐同一合同字段与条件分支；未列出未证实字段偏移 |
| 球员详细信息 | FM27 版本分支新增/扩展 person-detail 条件字段 | Wave4 检验身价/训练等相关字段语义及缩放 |
| 女足与国家队容器 | FM27 出现 `national team container.xml`；静态 atlas 记录 nation/NTC 拆分及男女容器 | 对数据库实体、国家队关联及 AI 轮换分析有影响；静态架构结论，不等于比赛引擎字段结论 |
| 语言布局 | 静态 atlas 记载 25 vs 22 languages，FM27 lang table layout `SBSBSSSBSVBHS`、FM24 `SBSBSSSBSVH` | 主要是数据布局/语言字段变化，不直接支持比赛模拟结论 |
| Nrot/Nint、训练、身价、比赛决策 | 当前可用材料不足以作 FM24→FM27 动态差分结论 | 保持空缺；Wave4 需同版本可比 Hook/对象快照，不能从名称推断变化 |

## Wave 2/3 可执行取证建议

- **[待Wave2/3动态Hook]** 目标改为读取球员 CA 的原生 Oracle `0x017590D0` / `0x0175CC50` 与同一对象快照关联；按实际调用点捕获调用者 RVA、寄存器、对象基址与返回值。针对 shift `0xF8` 对象分别触发球员与职员/教练路径，比较调用前后对象字节及字段语义；不得预设具体成员 RVA/偏移。
- **[待Wave2/3动态Hook]** 对合同、财务和 Nrot/Nint，使用已授权的纯游戏模拟路径建立字段变更前后快照，并记录精确调用点 RVA、寄存器及读写地址后再填 Atlas。当前输入未提供可证实的目标 RVA，故不虚构数值。

## 交付与复现

交付物：`REPORT.md`、`UNIFIED_SCHEMA_ATLAS.json`、`verify_w1_10.py`、`verification.json`。在仓库根目录执行：

```bash
python wave1/w1_10_db_live_schema_unification/verify_w1_10.py
```

脚本不写入输入目录；重复执行会重建本目录 JSON。
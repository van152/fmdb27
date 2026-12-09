# 本轮总结果（2026-11-17）

结构/字段名/语义/运行行为分别统计。未证一律 candidate/unknown。
主树 `<work-root>\fm24` 未改动（HEAD 仍 `bca88d3`，工作树改动与初始快照一致）。

---

## 一、已完成且有独立证据

### 1. Terra CUA（官方 Editor 实际执行，L4 编辑器内）

| 项 | 结果 | 证据 |
|---|---|---|
| 国际邀请 v2 导入 | Database Changes **10,997**、14 项高级规则 | b56 L4_RESULTS |
| 官方规则测试 | **3/3 Division Levels Verified** | GUI 显示 + 截图 |
| 官方保存 FMF | `b56-invitation-v2-verified-1356.fmf` | sha256 `31f0b612…` |
| 重载数据库后重开 | 10,997 更改与 3/3 标记保持 | GUI 核对 |
| 重开导出 XML | 与保存前**逐字节一致** | `a0f78794…` 双份相同，cmp rc0 |
| 单变量 oracle | Agreement EU Short Name `EU`→`B56EU`，1 条更改 | 保存 + 重开核对 |

**边界**：仅证明 Editor 内验证通过。游戏内赛事可见性、赛程、跨赛季**未测**。

### 2. 数据库结构（L1/L2 结构级，全表逐行验证）

**通用行模板**——52 张固定 stride 表 100% 通过（client 13 + server 39）：

```text
+0 .. S-14      业务字段区（长度 = stride - 13）
+S-13 .. S-10   u32 rdui  == 0-based 行号
+S-9  .. S-6    u32 duni  唯一身份
+S-5  .. S-2    u32 duni 副本
+S-1            u8  flag = 0
```

遍历全部行，`rdui`/`duni`/`flag` 无一例外。**这不是抽样。**

**表族结构**：`table_extra_N` 行数与 `table_N` 完全相同，是扩展列区：

| 实体 | 主表 stride | extra stride | 合计 |
|---|---:|---:|---|
| club (84,259 行) | 196.96B | 415.50B | ~612B |
| team (84,507 行) | 104.36B | 82.00B | ~186B |
| nation (251 行) | 1225.27B | 419.15B | ~1644B |

### 3. 实体绑定 15 张

| 表 | 实体 | 主要证据 |
|---:|---|---|
| 0 | award | 官方 XML `AWci` + 语言层 `World Golden Ball` |
| 1 | **person** | 官方 XML 9,943 条人员字段 |
| 2 | city | XML + 语言层 `Ghent` + 坐标 |
| 3 | club | XML + 语言层 + 84,259 行 |
| 5 | continent | 语言层 `Africa` |
| 6 | injury | 语言层 `cold`/`flu` |
| 7 | media_source | 语言层 `Daily Mirror` |
| 9 | nation | 语言层 `Algeria` |
| 10 | nation | 官方 XML `Nntp`/`Ntxr` |
| 18 | city 次级 | 语言层 `Merseyside` |
| 21 | stadium | XML + 语言层 + slot 映射 |
| 23 | stage_name | 语言层 `Replay`/`First Leg` |
| 25 | competition | XML + 语言层 + slot 映射 |
| 47 | local_region | 语言层 `London` + 等间距验证 |
| 56 | agreement | XML + DAT 身份字节 + 22 语言层 |

`t55` 非实体（全局 ADDR 配置）。

---

## 二、各通道交付（21 个脚本，29 个报告文件）

### b57 人员字段 — 已交付，可复跑

- `scripts/b57_people_fields.py`（`--help/--scan/--tests/--hist-check/--person/--selftest`）
- 全表 **658,011 行**普查，输入 sha256 校验
- 覆盖索引：**proven 21 / candidate 11 / unknown 7**
- 测试 13/13、自检 17/17，实测 rc=0
- 已证字段含：`duni`、`ordinal`、`variant`、`person_class`、`nation_id`、`current_club_duni`、`birth_year`、`age_at_freeze`、`Pdob`（日期锚）、`height_weight`（R1/R2 两规则）、`Pcex`（合同到期）、`ability_tuple_5xu16`
- 位置码：精确 L2 四个（`Pdmc/Pmce/Pamr/Pace`），weak 两个
- **未证**：PDxx 40 个核心属性 **0/40** byte index；54B 候选窗未拆；v1 的 flag≠0 子布局

### b58 表边界 — 已交付，可复跑

- `scripts/b58_server_tables.py` 等 5 个脚本
- `SERVER_TABLE_BOUNDARIES.json`：**59 表，19 confirmed / 1 candidate / 39 unknown**
- 自测 **15/15 通过**，实测 rc=0
- 含假阳性防线：密集 1..N 集合不作 FK 目标、单类证据不能 confirmed
- `lang_entity_join_audit.json`：15 张语言层表身份连接

### b59 schema/规则 — 部分完成

- 6 个脚本，`--help` 全部 rc=0
- `b59_xml_typed_diff.py`：官方验证+保存改了什么——**320 事件中 317 个只是补写合成类型标签，业务值零改动**
- 合成标签编码规则：record 类型名的 **4 字节 BigEndian**，短名 1,475 处全部精确匹配
- 枚举覆盖：fully_resolved 10 / no_enum_ref 9 / no_value_matched 1
- **`b59_schema_layout.py` 自测仍 rc=1（未完成）**，原因已定位：检测器优先级写错，弱检测器抢占 anchor
  （t21 client 得 20/5，应为 16/9）；未向其他表推广，`SCHEMA_LAYOUT_MODEL.json` 未生成

### b60 验证器 hook — 阻塞

- 4 个脚本，观测器离线 26 项自测通过
- **首次真实 attach 即 Frida 原生 abort**：`Unable to locate the ntdll loader TLS routines`（exit 127）
- 未产生 ready/events，**零真实命中**
- 已加 backend guard 防重复 attach，转非 Frida 文件式 oracle 桥

### b61 保存 hook — 阻塞，但有实质离线发现

- 7 个脚本，51 项自测 + 9 组 JS mock
- **官方 FMF 容器 18/18 可逐字节复现**，参数已确定
- **定位自家生成器 4 处结构性不兼容**：
  1. 目录帧缺 XXH64 checksum（官方 18/18 都有）
  2. 目录帧 window_log 10 vs 官方 20
  3. 目录项顺序错（官方恒为 dbc/jpg/aom）
  4. `.dbc` 成员帧 window_log 20 vs 官方 22
- 并发现自家 `xml2dbc` 产物**缺 `data update.jpg` 成员**
- 这解释了"生成器不可靠"的字节级原因

---

## 三、明确的未完成与边界

| 项 | 状态 |
|---|---|
| 62 张表无实体绑定 | 多为关系表/元数据表，不必都有实体 |
| 23 张变长表未解析 | t3/t9/t10/t24/t45/t12/t59 等 |
| 字段级切分 | 仅 t23 完整解出（278/278 行） |
| 两个 hook | Frida 在 Win10.0.28000 原生 abort，零真实命中 |
| 游戏内验证 | **未做**；赛事可见性/赛程/跨赛季均未测 |
| `b59_schema_layout.py` | 自测 rc=1，未完成 |

---

## 四、纪律执行情况

- 主树未改动，未提交、未推送、未合并
- 所有产出在独立工作树 + `scratch/dispatch_20261117/`
- 未改共享 `codec_tables.json` / `master.json` / `scripts/README.md`
- 未绕过 DRM、未改官方 exe、未写用户 Documents
- 越界写入保护实测有效（rc=2 拒绝）
- 修正了三处自身错误：t21/t2 身份偏移误报、52 vs 48 表统计口径、b60 输出路径边界

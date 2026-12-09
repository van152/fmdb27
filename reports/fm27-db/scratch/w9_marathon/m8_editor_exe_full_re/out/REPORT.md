# M8 第4轮总报告：editor.exe 类架构、CA/RCA 与 summary/extra 静态逆向

## 1. 结论摘要

本轮汇总前三轮对 FM27 Pre-Game Editor 的**纯静态、只读**分析，并新增高速查询 CLI `scripts/query_editor.py`。

- 已建立覆盖整个 `editor.exe` PE Exception Directory 的 SQLite 静态索引，可定位 runtime-function 区间、线性指令、RIP-relative 引用、直接调用、候选 ASCII 字符串、MSVC RTTI/COL、继承描述符、vtable 与虚槽。
- 已定位属性 getter/setter FourCC dispatcher，及一组位置码 dispatcher/descriptor 访问候选；**没有证明 CA/RCA 计算公式、位置数值权重、左右脚权重或独立属性校验器**。
- 已定位 `DATABASE_SUMMARY` RTTI 类、摘要元数据注册函数及 `DB_SUMMARY_EXPECTED_POSITION` 消费函数；但没有建立 `summary.dat` 各 body/opaque 字节到专用原生 reader/writer 的闭合调用链。`server_extra_db.dat`/`client_extra_db.dat` 的确切 native reader 链同样 held。
- 已定位 `comps.dbc` 文件夹检查、规则文件加载/版本不匹配处理及旧规则导入路径；尚未证明规则载荷每个字段的专用序列化语义。

**总评：** L3 静态定位和反汇编证据齐全；L1 数据档案字节闭合依赖 W2/W7 既有结果；没有进行动态验证（L4=0）。不得将通用 reader/writer RTTI 的存在描述成某特定 archive 的已证实解析链。

## 2. 范围、样本与产物

静态目标：

- `<game-root>\\FootballManager27Pre-GameEditor_0.9.58.0\\editor.exe`
- 大小 `52,636,672` bytes；SHA-256 `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`
- ImageBase `0x140000000`，PE x64，SizeOfImage `0x32df000`

M8 工作目录：`scratch/w9_marathon/m8_editor_exe_full_re/out/`

| 产物 | 内容 |
|---|---|
| `editor_atlas.sqlite` | 全 PE 静态索引，约 331 MB；只读查询 |
| `atlas_summary.json` | 第1轮统计与证据限制 |
| `rca_attribute_trace.json` / `RCA_ATTRIBUTE_TRACE.md` | 第2轮属性 dispatcher、位置码函数与 CA/RCA 证据 |
| `archive_rules_trace.json` / `ARCHIVE_RULES_TRACE.md` | 第3轮 summary/comps.dbc/通用 I/O 追踪 |
| `m8_round2_summary.json`、`m8_round3_summary.json` | 机器可读轮次摘要 |
| `DONE.md` | 轮次状态及尚未解决项 |

新增高速查询 CLI：`scripts/query_editor.py`。它默认只读打开上述 atlas，不会启动或附加 `editor.exe`。

## 3. Atlas 覆盖面与类架构

### 3.1 全映像静态索引统计

| 项 | 数量 |
|---|---:|
| Exception Directory 项 / 有效 runtime-function 区间 | 69,401 / 69,401 |
| 解码函数区间 / 指令 | 69,401 / 6,826,038 |
| RIP-relative 引用行 / direct-call 行 | 306,434 / 401,749 |
| 可打印 ASCII 候选串 | 678,228 |
| RTTI TypeDescriptor / 有效 Complete Object Locator | 2,603 / 3,023 |
| 有效类层级 / BaseDescriptor 行 | 3,023 / 13,781 |
| vftable / virtual slot | 2,733 / 5,339 |

SQLite 主要表：`metadata`、`sections`、`exception_entries`、`functions`、`instructions`、`refs`、`calls`、`strings`、`types`、`locators`、`hierarchies`、`bases`、`vftables`、`virtual_slots`。

### 3.2 ABI/RTTI 架构图

```mermaid
flowchart LR
  TD[MSVC TypeDescriptor / mangled class name]
  COL[Complete Object Locator\nobject offset + hierarchy reference]
  CHD[Class Hierarchy Descriptor]
  BD[Base Class Array / BaseDescriptor\nordinal, mdisp, pdisp, vdisp, attributes]
  VT[vftable address point]
  SLOT[virtual slot sequence]
  RF[Exception Directory function start]
  TD --> COL --> CHD --> BD
  COL --> VT --> SLOT --> RF
```

atlas 以精确 MSVC x64 COL 关系关联 RTTI/vftable；slot 记录仅在目标 VA 恰好等于有效 Exception Directory 函数起点时连续扩展。BaseDescriptor 中的 `mdisp/pdisp/vdisp` 与虚基关系有助于区分多继承/虚继承布局。上述结构是二进制 ABI 图，不等同于源级 C++ 类定义。

两个可复核的业务类例子：

```mermaid
classDiagram
  class ACTUAL_PLAYER
  class ACTUAL_PERSON
  class ACTUAL_PERSON_BASE
  class PERSON
  class DATABASE_RECORD
  class PROPERTIED
  class PLAYER
  ACTUAL_PLAYER ..> ACTUAL_PERSON : RTTI base descriptor
  ACTUAL_PLAYER ..> ACTUAL_PERSON_BASE : RTTI base descriptor
  ACTUAL_PLAYER ..> PERSON : RTTI base descriptor
  ACTUAL_PLAYER ..> DATABASE_RECORD : RTTI base descriptor
  ACTUAL_PLAYER ..> PROPERTIED : RTTI base descriptor
  ACTUAL_PLAYER ..> PLAYER : RTTI base descriptor
  class DATABASE_SUMMARY
  class AUTOMATIC_SINGLETON
  class MANUAL_SINGLETON
  DATABASE_SUMMARY ..> AUTOMATIC_SINGLETON : RTTI base
  DATABASE_SUMMARY ..> MANUAL_SINGLETON : RTTI base
```

注：图将 `ACTUAL_PLAYER` COL 中出现的基类描述符压缩成概览，不表达唯一的直接继承语法；数据库中含重复/虚基描述符。`DATABASE_SUMMARY` 的 RTTI 层级显示其关联 singleton 基类。详细字段与偏移可由 `query_editor.py hierarchy` 查询。

### 3.3 代表性虚表

- `.?AVACTUAL_PLAYER@db@@`：address point `0x141d2dff8`，COL `0x141d2e8b0`，记录 slot target `0x140d8d3f0`（87 条指令）。不同 COL/子对象可能对应不同虚表；查询不要只按类名假设唯一 vftable。
- `.?AVDATABASE_SUMMARY@db@@`：vtable `0x141d25918`，COL `0x141d25920`，记录 1 槽，目标 `0x140c86880`，表现为析构/标量删除路径。
- singleton RTTI vtable `0x141b36590`：`MANUAL_SINGLETON< DATABASE_SUMMARY >`，1 槽，目标 `0x1400921d0`。

## 4. CA/RCA 与属性静态追踪

### 4.1 属性 get/set dispatcher

- Get：`0x140FD9B90`–`0x140FD9FC5`，1,077 bytes，289 条指令。
- Set：`0x140FD78E0`–`0x140FD8E05`，5,413 bytes，1,372 条指令。
- 解码中可见 FourCC 大端立即数比较/分派（如 `PDjl`、`PDdb`）。各自扫描到 37 个 `PD..` 字面量，其中 24 个命中此前关注的 54 属性码。
- 这个字面量统计**不是完整 case 表**：优化 switch 可能使用跳转表或算术编码；出现某字段码也只说明分派/访问证据，不自动证明字段验证或评分公式。

### 4.2 位置码候选

`WeGK..WeST` 立即数精确命中共 42 处，集中在：

| VA 区间起点 | 长度 | 指令数 | 直接调用数 | 解释边界 |
|---|---:|---:|---:|---|
| `0x1415CEEF0` | 2,367 B | 581 | 44 | 位置码分派/descriptor 访问候选 |
| `0x1415D0290` | 9,610 B | 2,430 | 101 | 位置码处理候选，无 atlas direct caller |
| `0x1415D2820` | 960 B | 245 | 42 | 位置码分派/descriptor 访问候选 |

三函数没有观察到标量浮点算术指令；因此不应称其为数值加权实现。`PDlf`/`PDri` 的属性可寻址命中不构成左右脚系数证据。

### 4.3 CA/RCA 结论

既有 O6 对 701,095 行进行了统计反演，type=2 为 517,459 行，过滤后 349,033 行参与 NNLS。`weight_matrix.json` 是统计回归系数，拟合表现弱，**不能当作游戏原生算法/权重**。M8 静态追踪未找到可以确证该权重矩阵或公式的原生函数/表。

因此截至本轮：

- CA/RCA 算法公式：`unknown / held`；
- 位置数值权重表、左右脚权重：未证实；
- 独立属性校验器：未证实；
- 当前不应以推测系数计算/声称官方 RCA。

## 5. summary / extra / comps.dbc

### 5.1 Summary 类与字节结构

`DATABASE_SUMMARY` RTTI 类对应 vtable 仅记录析构槽，未见专用 reader/writer 虚接口。关键静态函数：

- `0x140c8fbf0`（252 B）：引用 `.dbc`、`.dbs`、`.dat`、`fm_db_summary`、`fmt_db_summary`，为摘要类型/扩展名/格式元数据注册候选。
- `0x140c80d70`（184 B）：引用 `DATABASE_SUMMARY` vtable 的构造/初始化路径。
- `0x140c86880`（43 B）：vtable 析构路径。
- `0x140c86f80`（319 B）：引用 `DB_SUMMARY_EXPECTED_POSITION`，扫描/访问相应元素并通过偏移 `+0x50` 的函数指针进行处理；可确认是该设置/描述数据的消费者候选，不足以映射 summary.dat body 字节布局。

W2 已对 `summary.dat` 32 bodies 重组，SHA-256 相同、diff=0（L1）。body family 统计为 table 12、chain 14、named_multi 4、named_single 2；总 opaque 字节 **5,204,977**。body offsets/lengths 和头部详见 `ARCHIVE_RULES_TRACE.md` / JSON。L1 闭合证明重建字节一致，不表示语义已知。

### 5.2 Extra members 与通用 I/O RTTI

W7/W2 记录的 server/client extra 成员包括 `simple_vars`、`table_extra_3`、`table_extra_9`；最大两项为 server `table_extra_3` 43,356,551 B、client `table_extra_3` 17,205,714 B。哈希与解析状态见 `ARCHIVE_RULES_TRACE.md`。W2 parser 保留未命名 opaque values。

识别到的通用 I/O RTTI/vtable 包括：

- `bx::MemoryReader`（两表，共 3 槽）；
- `bx::StaticMemoryBlockWriter`（两表，共 3 槽）；
- `sicore::STREAMED_STRING_READER_IMPLEMENTATION<D>` 与 `<_S>`（各 5 槽）；
- `sicore::STREAMED_STRING_WRITER_IMPLEMENTATION<D>` 与 `<_S>`（各 4 槽）；
- `bx::FileWriterImpl`（4 个 vtable，共 8 槽）。

其各槽目标均为有效异常目录函数起点，VA 与指令数见 `ARCHIVE_RULES_TRACE.md`。但没有直接调用/对象流证据将这些通用虚表绑定到 `summary.dat` 或 extra 成员；目标 archive 的专属 reader/writer 及字段语义仍 held。atlas 对 `summary_db.dat`、`server_extra_db.dat`、`client_extra_db.dat` 等文件名字面量扫描无命中，阴性结果不能排除间接名称/通用容器。

### 5.3 comps.dbc 规则加载

- `0x1400442a0`（351 B）：引用 “Select a 'sicomps' folder containing comps.dbc” 和 “Create Comps DBC”，定位为文件夹选择/创建入口。
- `0x1401123b0`（2,008 B）：引用 stored-version mismatch 警告及 “Error loading xml file”，为规则/XML 文件载入与版本比较路径。
- `0x1401112b0`（2,392 B）：引用 “Load Rules”、“Imported old format rules into Advanced Settings” 和 `merged_data`，为规则载入/旧格式导入主逻辑候选。

这些 xref 将验证/UI/加载边界定位到具体函数，但不代表已恢复全部 comps.dbc 内部字段序列化器。W6 已有 comps.dbc 1,340 成员重建 diff=0、内部码注册链等独立成果（详见相关 W6 报告），本轮不将那些结果扩张为 editor.exe 专用字段语义。

## 6. 高速查询 CLI：`scripts/query_editor.py`

只读查询现有 atlas，默认数据库路径由 `fm27_config as cfg` 的 `cfg.ROOT` 拼接，不硬编码仓库绝对路径。

```text
py -V:3.12 -B scripts/query_editor.py --help
py -V:3.12 -B scripts/query_editor.py --selftest
py -V:3.12 -B scripts/query_editor.py stats
py -V:3.12 -B scripts/query_editor.py types ACTUAL_PLAYER
py -V:3.12 -B scripts/query_editor.py strings fm_db_summary
py -V:3.12 -B scripts/query_editor.py function 0x140fd9b90 --instructions --instruction-limit 100
py -V:3.12 -B scripts/query_editor.py vtable DATABASE_SUMMARY
py -V:3.12 -B scripts/query_editor.py hierarchy ACTUAL_PLAYER
py -V:3.12 -B scripts/query_editor.py refs 0x141d258f0 --direction incoming
py -V:3.12 -B scripts/query_editor.py calls 0x1401123b0 --direction incoming
```

支持 `stats`、`types`、`strings`、`function`、`vtable`、`hierarchy`、`refs`、`calls` 子命令；默认 JSON 输出。地址接受 PE VA 或 RVA；结果上限默认 50、最大 2,000；指令明细须显式指定 `--instructions`。连接采用 SQLite `mode=ro` 和 `query_only=ON`，`--atlas` 可覆盖索引路径。非法参数/致命错误返回 2；自检成功返回 0。

## 7. 可复现验证与证据边界

执行：

```text
py -V:3.12 -B scripts/query_editor.py --selftest
```

自检覆盖函数、vftable、virtual-slot 行数，属性 dispatcher runtime-function 入口、ACTUAL_PLAYER RTTI 命中及 summary 字符串查询。构建 atlas 的原始自检亦已验证 69,401 个函数区间无缺失。

证据说明：

1. **L1**：仅引用 W2 对 `summary.dat` 的字节级重组闭合结果；本轮未重新重建 archive。
2. **L2**：已有 W2/W7 archive inventory、W6 comps.dbc/FM24 等交叉对照为既有工作，不代表本轮新增动态证据。
3. **L3**：本轮主要证据；来自指定 `editor.exe` SHA-256 的静态 RTTI、Exception Directory、指令、xref 和调用分析，VA 均按 ImageBase `0x140000000`。
4. **L4**：0；未运行/附加 `editor.exe`，未写入外部目录，未进行真机加载。
5. Exception Directory 项是 unwind 区间，不必然等于源级函数；Capstone 线性解码不保证 CFG 可达；候选 ASCII 串不必然具备源级语义；vtable 扫描策略可能漏掉非标准 ABI 形式。
6. 对阴性结果只作有限解释：未找到直接字面量/静态链接不等于证明不存在间接路径、哈希名、数据驱动表或运行时行为。

## 8. 最终状态与后续建议

- Atlas 架构索引及 query CLI：完成；`--selftest` 通过。
- CA/RCA 原生公式与权重：未证实，保持 held。
- `summary.dat` opaque bodies、server/client extra 的专属原生 reader/writer 映射：未闭合，保持 held。
- comps.dbc loader/version-check 路径：静态定位完成；字段级 parser 语义仍部分未知。

建议后续若获授权，沿 archive 对象创建/注册点与虚调用处恢复对象来源和成员参数，或用受控运行时只读观测验证具体 archive 调用链；在没有链路证据之前不要给 opaque bytes 添加字段名称，也不要将统计 CA/RCA 拟合当作原生公式。

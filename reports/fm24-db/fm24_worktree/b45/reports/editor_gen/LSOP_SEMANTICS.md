# LSOP 操作码全集与 db_change 执行器语义（丙16）

## 结论

- 三个非属性 `prty` 操作码全集：`ADDR`、`COPY`、`DELE`。全语料里没有它们与 DBC `lsop` 混用的记录；它们是记录级分发标签，分别有自己的 `nwvl` 形状。
- IDA 在 `sub_141430CE0` 找到 **lsop 0–5 的六个独立执行分支**。语料只见 **0、1、3**；**2、4、5 均为“语料未见”**，但有静态代码分支。大于 5 的值落默认失败路径。
  > **b45 更新（2026-11-16）**：`lsop=2` 与 `lsop=4` 已找到**真实语料**（2 合计 2,503 条、4 合计 32 条），
  > 形状与下方静态分支要求逐条吻合（详见 [`LSOP_CORPUS_CENSUS.md`](LSOP_CORPUS_CENSUS.md) 与本文件 §7）。
  > `lsop=5` 仍为 **0 条**（六范围穷尽负结果）。
- `lsop=1` 执行器确实读取 `olvl` 快照、按快照匹配既有列表项，再按 `id` 字段选择器写入 `valu`；`lsop=2` 分支使用快照移除一个列表项。`lsop=3` 分支反向遍历并清空当前列表。
- 真实样本的普通标量/整记录 `nwvl` 很多不带 `lsop`；这不是漏字段。形状预检只对确有嵌套 `nwvl.lsop` 的列表操作套分支规则。
- 预检形状回归：12/12 用户档案（89,464 DBC 行）、官方 Stadium improvements（16,024 行）、CMT（10,646 行）**形状误报 0**。三个注入坏形状全部拦截。

## 1. 全语料频率

语料：用户 Documents 解码的 12 份档案、官方 `Stadium improvements`、存档 `person_db_changes.cmt`。DBC 行数 105,488；CMT 行数 10,646；合计 116,134。每个 DBC 文件的逐值计数见 `LSOP_CENSUS.json`。

### 1.1 按来源的 opcode / lsop 分布

| 来源 | 记录数 | ADDR | COPY | DELE | lsop=0 | lsop=1 | lsop=2 | lsop=3 | lsop=4 | lsop=5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 用户 世界0.25 | 9,375 | 589 | 0 | 0 | 32 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.25a | 9,348 | 589 | 0 | 0 | 32 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.26 | 9,352 | 589 | 0 | 0 | 32 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.26.1 | 10,058 | 589 | 0 | 0 | 160 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.26.2 | 10,157 | 589 | 42 | 1 | 160 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.26.2-test | 10,157 | 589 | 42 | 1 | 160 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.3 | 10,157 | 589 | 42 | 1 | 160 | 34 | 0 | 4 | 0 | 0 |
| 用户 世界0.3.1 | 10,296 | 589 | 42 | 1 | 164 | 35 | 0 | 4 | 0 | 0 |
| 用户 世界0.3.2 | 10,309 | 589 | 42 | 1 | 164 | 37 | 0 | 6 | 0 | 0 |
| 用户 中国入欧洲 | 217 | 0 | 0 | 0 | 3 | 29 | 0 | 2 | 0 | 0 |
| 用户 工农杯 | 27 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 用户 英格兰入欧洲 无劳工证 12-5 | 11 | 0 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 |
| 官方 Stadium improvements | 16,024 | 0 | 2 | 3 | 3 | 15,356 | 0 | 0 | 0 | 0 |
| 存档 person_db_changes.cmt | 10,646 | 0 | 0 | 4 | — | — | — | — | — | — |
| **12 用户合计** | **89,464** | **5,302** | **210** | **5** | **1,078** | **339** | **0** | **40** | **0** | **0** |
| **所有 DBC 合计** | **105,488** | **5,302** | **212** | **8** | **1,081** | **15,695** | **0** | **40** | **0** | **0** |

CMT 的 tmc. 记录格式不包含 `lsop`。其 `prty` 频率为 `Pfna=5,255`、`Psna=5,255`、`Pcna=91`、`Pfln=38`、`Pace=1`、`Prid=1`、`Pird=1`、`DELE=4`；10,646 行全是 `dtty=1`（person）。`DELE` 四行均为 `duni` 键 + `nwvl=true`，CMT `vers` 行值为 3561×2、3567×2、3568×2,697、3569×7,945（与 tmc. header version 并非必须相同）。

### 1.2 Opcode × 实体类型

| opcode | DBC dtty | 实体/解释 | 12 用户 | 官方 | CMT |
|---|---:|---|---:|---:|---:|
| ADDR | 55 | dtty=55（现有 entity map 未归名） | 5,302 | 0 | 0 |
| COPY | 0 | award | 210 | 0 | 0 |
| COPY | 21 | stadium | 0 | 2 | 0 |
| DELE | 0 | award | 5 | 0 | 0 |
| DELE | 21 | stadium | 0 | 3 | 0 |
| DELE | 1 | person（CMT tmc.） | 0 | 0 | 4 |

这三者正好对应 `property_map.json` 标注的 3 个 editor operation codes；它们不是常规 schema property。DBC opcode 总数为 5,522 条（`ADDR=5,302`、`COPY=212`、`DELE=8`），跨含 CMT 的 DELE 总数为 12。全部 DBC 操作码记录的 `nwvl` 均未带 `lsop`。

### 1.3 LSOP × 实体类型

| lsop | dtty | 实体 | 频率（用户 + 官方 DBC） |
|---:|---:|---|---:|
| 0 | 21 | stadium | 768 |
| 0 | 25 | comp | 9 |
| 0 | 3 | club | 291 |
| 0 | 56 | agreement | 10 |
| 0 | 9 | nation | 3 |
| 1 | 10 | nation | 306 |
| 1 | 21 | stadium | 15,319 |
| 1 | 25 | comp | 4 |
| 1 | 3 | club | 37 |
| 1 | 9 | nation | 29 |
| 3 | 25 | comp | 36 |
| 3 | 3 | club | 2 |
| 3 | 9 | nation | 2 |

`lsop` 总频率为 `0=1,081`、`1=15,695`、`2=0`、`3=40`、`4=0`、`5=0`。另有 83,150 条普通 DBC 记录没有嵌套 `nwvl.lsop`，它们是直接 `nwvl` 标量或整记录值，而非形状错误。

## 2. 执行器语义与 VA 证据

### 2.1 LSOP switch

完整 Hex-Rays/指令摘录及地址说明见 [`lsop_evidence/EXECUTOR_EVIDENCE.md`](lsop_evidence/EXECUTOR_EVIDENCE.md)。`sub_144331700` 在 `0x1443318B4` 调用通用列表执行函数 `sub_141430CE0`；后者返回 `eax` 状态给调用方。

| lsop | 分支 VA（`sub_141430CE0`） | 执行/键语义 | 合法形状与失败 |
|---:|---:|---|---|
| 0 | `0x141430FD8` | 修改既有 property/目标；该 helper 检查当前目标存在并把 bool 返回，整值应用由外层处理。 | `olvl` 非必需；实测 `nwvl` 可含 `id,lsop,valu`，也有 `lsop,valu` / 单独 `lsop` 形状。缺目标返回 0。 |
| 1 | `0x141430FEC` | 对既有列表项单字段更新：按 `olvl` 快照定位 item，用 `id` 作为要改的字段 FourCC，将 `valu` 写入该字段。定位调用 `0x141431145`；typed write 在 `0x14143138A` / `0x1414313A1`。 | 必需 `id + 非空 record olvl + valu`；缺快照/快照未匹配/目标为空走 false（`0x14143114A`、`0x141431161`）。真实 15,695 条全部具备此形状。 |
| 2 | `0x14143101C` | 按旧 item snapshot 找到列表项并删除单项；匹配 helper `0x1414311BB`，vector erase `0x141431228–0x141431234`。 | 必需 `olvl` record；没有匹配项返回 0。**语料已见 2,503 条（L1/L2）**，全部 `nwvl={lsop,olvl}` 或 `{id,lsop,olvl}` 且**无 `valu`**。 |
| 3 | `0x141431048` | 清空当前列表：反向遍历当前列表项并逐项 erase；空列表为成功 no-op。 | 外层 `(dtty,duni,prty)` 定位列表；实测 `nwvl` 可只有 `lsop`，也可带 `id`，均无 `olvl`。**语料见 40 条。** |
| 4 | `0x1414310D0` | 从 `olvl` 获取字段并合并到当前已定位 item；按字段类型写入 16-/32-bit property。 | 必需 `olvl` record；目标为空失败（`0x141431248` / `0x1414312F5`）。**语料已见 32 条（L1/L2）**，全部 `nwvl={lsop,olvl}` 且**无 `valu`**。 |
| 5 | `0x1414310F8` | 委托 `sub_1414313E0(a1,0)` → `sub_14434BD60` 做 list prune；helper 的 0 模式移除匹配的目标项。 | 只要求操作上下文/外层键；helper 返回后当前分支成功。**语料未见。** |
| >5 / 非整数 | `0x141430FC2`、默认 return `0x141431213` | switch 无分支，返回失败 0。 | 预检拦截，不把未见值猜成合法。 |

**键解析：**列表操作的表/属性身份是外层 `(dtty,duni,prty)`。item-field 操作 `lsop=1` 用 `olvl` 完整旧行快照匹配既有 item，`id` 选子字段，`valu` 是新值；`lsop=2` 同样用 `olvl` 匹配后 erase。静态 helper `sub_14434C270` 的未找到返回值为 -1。

### 2.2 记录级 opcode handler

| opcode | VA 与执行语义 | 键与 payload | 失败路径/证据边界 |
|---|---|---|---|
| ADDR | `sub_140E47030` 在 `0x140E47052` 比较 `ADDR`，解析成功且关系策略允许时 `0x140E47514` 调用 `sub_140F4AAF0` 建立内部 relation-add 操作。 | 外层 `(dtty,duni)` 为拥有该关系的记录；`nwvl` 内 `(dtty,dcty,duni)` 为关联目标。5301/5302 条另带 `id=nwvl`，工农杯一条无 marker 变体。 | resolver / policy 不通过则不走 add helper；状态通过 bool 返回。Helper 做内部操作登记；下游写入/事务错误并未在这条函数中完整恢复。 |
| COPY | `sub_140FE2700` 在 `0x140FE27A2` 比较 `COPY`；经 `sub_140E475B0`（调用点 `0x140FE2A98`）解析复制源，再于 `0x140FE2ABE` 调 `sub_1407EB170` → `sub_1436846E0`。复制 helper 遍历源字段，对目标存在的字段逐一写入。 | 外层 `(dtty,duni)` 是被写入的目标；payload `(dtty,dcty,duni)` 解析复制源。 | 目标不接受或 source resolve 失败返回 false；字段目标不存在就跳过该字段，完成后返回 true。 |
| DELE | `sub_140FE3F20` 在 `0x140FE403A` 分派 DELE，分支 `0x140FE43B5` 建立删除状态；`0x140FE48EC–0x140FE4907` 查询并反转 DELE boolean，再装入输出变更状态。 | 外层 `(dtty,duni)` 是待删/标记的对象；DBC 与 CMT 观测 payload 均为 `nwvl=true`。 | handler 输出 tombstone/delete 状态并返回其 handler status；在已取得的分支里**没有直接观察到最终物理 row erase**，下游提交语义仍未完全恢复。CMT 使用 tmc. 独立外层格式，不能宣称复用 DBC 执行路径。 |

### 2.3 0x1414EB608 的定位

`0x1414EB608` 是 IDA 所属函数 `sub_1414E90B0`（起始 `0x1414E90B0`）的内部指令地址，不是独立函数，也不是 lsop switch。附近可见：

- `0x1414EB627` 对版本/类型字检查，`0x1414EB637` 掩码后比较 1；非法日期分支在 `0x1414EB643` 构造错误。
- `0x1414EB6C0` 引用 “Old stadium doesn't match with current entry”；快照不匹配路径从约 `0x1414EB6A4` 进入。
- `0x1414EB798` 引用 “Invalid change type”。

所以这个 VA 证明 editor 有具体 change-type 校验和 old-snapshot 守卫；它不能替代 `0x141430FD6` 的 LSOP switch。该校验函数的相关反编译输出为 `reports/function_1414e90b0.c`，其 VA 快照在 [`lsop_evidence/ida_opcode_trace.json`](lsop_evidence/ida_opcode_trace.json)。

## 3. 形状规则已落 preflight

修改：`scripts/editor_preflight.py`。错误以 `ERROR` 记录；CLI 有任何 violation 时退出码非零，供产档前阻断。

- DBC 外层必需键：`dtty,duni,prty,nwvl,vers,rdui`；`ISCF/ISLF/odvl` 等可选字段保留。
- ADDR：外层 `(dtty,duni)`；nested record `nwvl` 必须含目标 `(dtty,dcty,duni)`；`id=nwvl` 若存在必须匹配。
- COPY：外层 `(dtty,duni)`；nested record `nwvl` 必须含复制源 `(dtty,dcty,duni)`。
- DELE：外层 `(dtty,duni)` 必需；观察到的 `nwvl` 删除标记为 boolean true；opcode 不得再嵌套 `lsop`。
- lsop：只认静态 switch `0..5`；1 必须 `id/valu/olvl` 且 `olvl` 是非空 record；2/4 必须有 record `olvl`；0/3/5 不臆造 `olvl` 需求。普通 scalar/whole-record 写入没有 nested `lsop` 是合法形状。
- `allow_add=false`：保留并扩展 stadium `Ssds` 检查。拒绝带 `new_value`/`nwvl` 完整新项 wrapper 且没有旧快照的 fixture 插入；不会把 corpus 里合法的 `lsop=0` whole-value `Ssds` 更新误判成新增。

对应规则 ID：`PREFLIGHT-DB-CHANGE-SHAPE`、`PREFLIGHT-DB-CHANGE-LSOP-SHAPE`、`PREFLIGHT-DB-CHANGE-OPCODE-SHAPE`、既有 `PREFLIGHT-SSDS-ADD-FORBIDDEN`。VA 证据随 issue 输出。

## 4. 双向回归

机读结果：`LSOP_PREFLIGHT_REGRESSION.json`；独立 CLI 自测：`LSOP_SHAPE_SELFTEST.json`。

- 好档：12/12 用户 DBC + 官方 16,024 + CMT 10,646，合计 116,134 条；本任务新增的 shape 规则 **0 violation / 0 误报**。CMT 逐条解析到 EOF，检查六个外层字段及 `DELE` 标记。
- 坏档注入：
  1. `Ssds` fixture 形完整项插入、缺旧快照 → `PREFLIGHT-SSDS-ADD-FORBIDDEN` + `PREFLIGHT-DB-CHANGE-LSOP-SHAPE`；
  2. 普通 `lsop=1` 缺 `olvl` → `PREFLIGHT-DB-CHANGE-LSOP-SHAPE`；
  3. `DELE` 缺外层 `duni` → `PREFLIGHT-DB-CHANGE-OPCODE-SHAPE` + 外层键错误。
- 新增的三个负例 3/3 拦截；自测共 7/7 通过。

## 5. 重放

```powershell
python -I scripts/editor_lsop_census.py
python -I scripts/editor_lsop_regression.py
python -I scripts/editor_preflight.py --self-test --output reports/editor_gen/LSOP_SHAPE_SELFTEST.json
```

输入只读：12 用户档案的既有 DBC 解码 JSON、官方 DBC JSON、工作区已提取的 CMT 成员和 `input/editor.exe`；未改动 DBC/CMT、游戏目录或用户 Documents，未启动游戏。`modding_decode_dbc.py` 仅以现有 `PayloadReader` 读取 CMT，未修改任何受约束模块。

## 6. 未证实边界

1. 静态分支存在不等于在游戏运行时观察到提交结果；本任务禁止运行游戏。
2. `lsop=2/4/5` 的分支动作可从 IDA 控制流描述。**b45 已补上 2/4 的语料印证**（形状与静态要求 4/4 吻合，见 §7）；`lsop=5` 仍**语料未见**，其真实输入形状仍只按直接访问的 snapshot/list 字段作最小校验。
3. DELE 的可见 handler 设置删除状态；最后存储层是否物理删除、以及 CMT 的 replay 是否复用该 DBC handler，未恢复。报告不把这两点写成实锤。

## 7. b45 语料印证（2026-11-16）

本节复核 §2.1 对 `lsop=2/4/5` 的静态判定。完整普查（六范围、逐范围扫描量与直方图）见
[`LSOP_CORPUS_CENSUS.md`](LSOP_CORPUS_CENSUS.md)，机读摘要 `lsop_corpus_census_summary.json`；
重跑：

```powershell
py -V:3.12 -I scripts/lsop_corpus_census.py      # 六范围普查，exit 0 = 六范围全绿
py -V:3.12 -I scripts/lsop_xml_crosscheck.py      # 二进制 ↔ 编辑器 XML 直方图 L2 对照
```

证据等级：本节结论为 **L1**（自家解码器逐行读出的真实二进制语料）**+ L2**（编辑器自身 XML
序列化的逐值独立对照：36 个档案中有同目录 `.xml` 的 **9 个逐值完全相同**，
其余 27 个只有二进制侧数据、未做 XML 对照），**不是 L4**——未做真机加载。

### 7.1 语料规模（推翻"2/4 语料未见"）

| lsop | 静态分支 | 语料条数 | 覆盖范围 |
|---:|---|---:|---|
| 2 | `0x14143101C` | **2,549** | 用户 36 档案 2,503 + 游戏 `data/` 官方 DBC 46 |
| 4 | `0x1414310D0` | **32** | 全部来自用户 `backup/` 历史档案 |
| 5 | `0x1414310F8` | **0** | 六范围穷尽（§7.4） |

原"语料未见"的结论**成立范围仅限当时抽样的 12 档案 + 官方 Stadium improvements**。
2/4 的实际载体是此前从未解码的档案：`backup/Piramide V3.fmf`（lsop=2 1,733 条）、
`backup/China(D6) V24.4.fmf`（lsop=2 117 + lsop=4 13）、
`backup/The FMUpdate - August 2024.fmf`（lsop=2 649 + lsop=4 19）、
`世界0.3.5/0.3.6.fmf`（各 2 条）、以及游戏 `data/sicomps` 之外的官方 db 更新包 46 条。

### 7.2 形状与静态要求逐条对照（4/4 印证）

| # | 静态判定（§2.1） | 语料实测 | 结论 |
|---|---|---|---|
| A | `lsop=2` 必需 `olvl` record | 2,549/2,549 条 `olvl` 均非空 record | **印证** |
| B | `lsop=4` 必需 `olvl` record | 32/32 条 `olvl` 均非空 record | **印证** |
| C | 2/4 只需 `olvl`，无 `valu` | 2,535 条用户档案目标记录**全部** `valu_present=false`（游戏侧 46 条同为空） | **印证** |
| D | `nwvl` 承载 `lsop` + `olvl` | `{lsop,olvl}` 或 `{id,lsop,olvl}` 两种，无第三种 | **印证** |

关于 `{id,lsop,olvl}`（约 31 条）：`lsop=1` 里 `id` 是执行器的**字段选择器**；
在 2/4 里它是**记录自带的类型标签**（如值 1869379180 = `stgn` 类 tag），
删除/合并定位完全靠 `olvl` 快照，不依赖 `id`。这与 §2.1 不冲突。

### 7.3 `olvl` 规模差异支持两支语义不同（L1 结构性证据）

| lsop | `prty` | `olvl` 字段数 | 解释 |
|---:|---|---:|---|
| 2 | `ctms`（1,730 条） | **1**（仅 `Ttea`） | 单项列表按唯一键定位后删除——只需匹配键 |
| 2 | `chst`/`Clhs` 等 | 7–29 | 复合列表项，删除需整行快照才能唯一定位 |
| 4 | `chst`（7 条） | **21** | 逐字段合并到已定位 item——快照即合并源 |
| 4 | `Clhs`（6 条） | **12** | 同上 |

这与 §2.1 的分工一致：**2 用快照定位并删除，4 用快照作为合并源**。
若两者语义相同，`olvl` 规模分布不会有这种系统性差异。

### 7.4 `lsop=5` 负结果（穷尽性证明）

六个范围、全部可达容器与成员，`lsop=5` 计数 **0**：

| 范围 | 扫描内容 | 扫描量 | lsop=5 |
|---|---|---:|---:|
| 1 | `reports/editor_fmf/dbc_decoded/` 全部解码 JSON | 14 容器 / 105,501 行 | 0 |
| 2 | 用户 Documents 全部 `.fmf`（afe./fmf./block-zstd）+ `.xml` | 36 容器 / 277,184 行 | 0 |
| 3 | 游戏 `data/` 全部 `.dbc` + `.fmf`/`.afe` 成员 | 35 dbc（35/35 明文已扫）+ 36 档案 / 69,719 成员 | 0 |
| 4 | 存档 `.cmt` 成员（`tmc.` 信封） | 8 存档 / 107 成员全解压字节扫描 | 0（该格式无 `lsop` 字段） |
| 5 | `presets_semantics/` 预设成员 | 1,220 文件 + 5 txt / 675,345 节点 | 0（赛事定义，无 `db_changes`） |
| 6 | `reports/strongai_save/` 既有产物 | 67 文件 | 0（无 `posl` 字节命中） |

**范围 3 已无盲区**（b45 续跑补强）：

- `.dbc` 侧：原先 20 个官方 `.dbc` 记录流不可解、只算“推断不含”，现已把容器展开与记录解码拆开，
  **35/35 个文件的明文 payload 全部拿到并字节扫描，`posl` 命中 0**。其中
  `sicomps/comps.dbc`（`cbd. v4 mode2`）解出 1,220 个 zstd 帧、5,727,668 字节，`posl` 命中 0；
  帧数恰好等于预设库条目数，从结构上就不是 `db_changes` 表。
- `.fmf` 侧：36 个归档中 34 个 TOC 可遍历（69,719 成员），2 个未压缩大档
  （`shared.fmf` 238 MB / `simatchviewer_uncompressed.fmf` 185 MB）因 v8 头布局扫不出目录项，
  原先记为纯失败（成员 0、无字节计数）。现改为 `raw-only` 并保留原始字节扫描——
  这俩**本身就是未压缩明文**，所以字节扫描等效明文扫描，结果均为
  **`posl` = 0、`cbd.`/`chcd` marker = 0**。

**范围 4 已无盲区**：原先 12/107 可解析，现 **107/107 全部解压并各自记了 `posl` 字节数**
（其中一个成员一条记录，各自带 `posl_byte_hits` 与 `member_size`，不再只汇总成一个总数）。
95 个 `tmc.` 变体成员的结构解析失败已如实入账，但字节覆盖不依赖解析成功。

> 两个易误报的巧合字节：`game/graphics.fmf`（JPEG 像素数据）与 `simatchviewer.fmf`
> （动画二进制）各有 1 个 `b"posl"` 命中，已定位并人工确认**不是 lsop 字段**。

**静态推断（L3，明确标注为推断，不是证据）**：`lsop=5` 走
`sub_1414313E0(a1, 0) → sub_14434BD60` list prune，helper 的 0 模式"移除匹配的目标项"，
不需要 `olvl` 快照。语料中 `lsop=2` 已覆盖"按快照删单项"、`lsop=3` 已覆盖"清空整表"，
因此 5 很可能只在编辑器 UI 的某项"列表重排/裁剪"操作时产生（例如批量移除不满足条件的项）。
36 个历史档案里从未发生这类操作。
**要证实需要一次能触发该 UI 操作的真机产物（L4），本任务禁止运行编辑器。**

### 7.5 本轮顺带确认的三个真实格式变体

普查过程中遇到三处此前未记录的格式细节，都写进 `scripts/lsop_corpus_census.py` 并注释：

1. **wire type `0x05` = float64（8 字节 IEEE-754）**。
   `reports/editor_fmf/DBC_FIELD_ROOTCAUSE.md` §A/B 曾记为"`0x05` 并非观察到的 wire type"。
   本轮在 `backup/China(D6) V24.4.fmf`（1 处）与 `backup/The FMUpdate - August 2024.fmf`（94 处）
   找到真实 `01 05` + 8 字节值，实测值 **8575.0 / 10000.0 / 1.0 / 0.0**（工资/金额类）。
   缺此类型时字段切分会失步、整包解析失败——这正是这两个档案此前无法解码的原因。
   修法：普查脚本内**局部**补 `0x05`，不修改 `modding_decode_dbc.py`（该模块为共享模块）；
   并已核验 12 份回归用户 payload 在该补丁下**逐字节不受影响**（0 差异）。
2. **`cbd.` v6 mode0 + block-framed zstd**（`backup/Piramide V3.fmf`）：
   offset 9 处的 u32 是**首个 block 长度**，不是 payload 总长；需用 block reader 逐块解。
3. **AFE block-zstd 变体成员已解密即明文**（同上档案）：按 declared size 判定，
   解出长度等于 declared size 即明文，否则再走 block reader（`game/ads.fmf` 属后者）。

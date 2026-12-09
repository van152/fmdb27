# LSOP 操作码全集与 db_change 执行器语义（丙16）

## 结论

- 三个非属性 `prty` 操作码全集：`ADDR`、`COPY`、`DELE`。全语料里没有它们与 DBC `lsop` 混用的记录；它们是记录级分发标签，分别有自己的 `nwvl` 形状。
- IDA 在 `sub_141430CE0` 找到 **lsop 0–5 的六个独立执行分支**。语料只见 **0、1、3**；**2、4、5 均为“语料未见”**，但有静态代码分支。大于 5 的值落默认失败路径。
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
| 2 | `0x14143101C` | 按旧 item snapshot 找到列表项并删除单项；匹配 helper `0x1414311BB`，vector erase `0x141431228–0x141431234`。 | 必需 `olvl` record；没有匹配项返回 0。**语料未见。** |
| 3 | `0x141431048` | 清空当前列表：反向遍历当前列表项并逐项 erase；空列表为成功 no-op。 | 外层 `(dtty,duni,prty)` 定位列表；实测 `nwvl` 可只有 `lsop`，也可带 `id`，均无 `olvl`。**语料见 40 条。** |
| 4 | `0x1414310D0` | 从 `olvl` 获取字段并合并到当前已定位 item；按字段类型写入 16-/32-bit property。 | 必需 `olvl` record；目标为空失败（`0x141431248` / `0x1414312F5`）。**语料未见。** |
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

所以这个 VA 证明 editor 有具体 change-type 校验和 old-snapshot 守卫；它不能替代 `0x141430FD6` 的 LSOP switch。该校验函数的相关反编译输出为 `reports/reverse_engineering/decompiled/function_1414e90b0.c`，其 VA 快照在 [`lsop_evidence/ida_opcode_trace.json`](lsop_evidence/ida_opcode_trace.json)。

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
2. `lsop=2/4/5` 的分支动作可从 IDA 控制流描述，但语料未见，真实输入形状只按直接访问的 snapshot/list 字段作最小校验。
3. DELE 的可见 handler 设置删除状态；最后存储层是否物理删除、以及 CMT 的 replay 是否复用该 DBC handler，未恢复。报告不把这两点写成实锤。

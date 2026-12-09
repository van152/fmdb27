# FM24 editor-data 多档案叠加语义（二期）

## 结论先行

1. **0.3.2 的 53 个重复外层键不是 53 个“整组重复值”。**逐组拆解后，53 组全部命中可复现的结构类别：子记录/槽位身份、按子记录顺序更新，或标量记录顺序写入。没有把任何组静默整组 LWW。
2. 最有力的数据证据是 `(dtty=55,duni=4294967297,prty=ADDR)`：世界档案的 589 行内部关系目标全部唯一；`工农杯` 的 1 行内部目标与这 589 个均不相同。因此候选结果是 **590 个关系项**，而不是工农杯整组替换世界档案的 589 项。
3. **本段“editor data 虚拟路径 → `.dbc` 请求 → Win32 目录枚举循环”已有 exe 静态证据（L3，按 README 证据等级口径；不再称“实锤”）**。目录枚举函数使用 `FindFirstFileExW` / `FindNextFileW` 并按枚举回调逐项处理；该函数内未见 `qsort` 或时间戳比较。但 Win32 API 不承诺枚举顺序；随后另有按 16 字节键迭代的有序树，键到档案文件名的映射经过 VM thunk，未能完全恢复。因此能给出本机当前目录的实际候选顺序，**不能把它夸大为所有机器/运行的固定文件名排序保证**。证据来源与重放命令登记见 `reports/qa/IDA_PROVENANCE.md`（`ida/editor.i64` rc=4 不可用，本轮证据出自由 `input/editor.exe` 新建的 `ida/editor_merge_v2.i64`）。
4. Editor.exe 的 `.fmf`/`afe.` 与 Database Changes UI 证据仍不能证明多档案合并视图。结论仍为**未证实**，没有单档/多档 UI 语义的 L3 静态证据。

## 1. 重复键解剖：0.3.2 的 53 组全部有分类

身份键继续使用 `(dtty,duni,prty)`；`prty` 的 FourCC 仅作展示。下表中的“内层身份”是由 DBC 实际 `new_value` 结构抽出的候选子记录身份，而不是根据外层键整组折叠。

| 类别 | 组数 | 每组记录数 | 版本轨迹 | 组内结构与候选仲裁粒度 |
|---|---:|---:|---|---|
| `Ssds` (`dtty=21`) | 32 | 4 | 首见 `.26.1`，一直保留到 `.3.2` | `nwvl.valu` 是嵌套看台槽位记录；`indx=1,3,5,7` 在每组唯一，字段形状为 `indx/exis/capc/seat`。候选按 `indx` 合并/更新子槽位，不整组替换。各后续世界档案的四槽序列相同。 |
| `COPY` (`dtty=0`) | 14 | 3 | 首见 `.26.2-test`，一直保留到 `.3.2` | `nwvl` 各自带不同 `(dtty,dcty,duni)` 目标，3 个目标均唯一。保留 3 个 copy 操作；不能用最后一条吞掉另外两个目标。 |
| `Nntp` (`dtty=10`) | 1 | 24 | `.25` 至 `.3.2` 均有，完整序列稳定 | 按 `(nwvl.id,olvl.nati.Nnat)` 得到 23 个内层身份；其中 1 个身份在记录 index 12/13 连续出现，`sckn` 的 new value 为 `0 → 6`，第二条 old value 等于前一条 new value。候选是对该内层项按记录序更新，组内其余项保留。 |
| `Ntxr` (`dtty=10`) | 1 | 10 | `.25` 至 `.3.2` 均有，完整序列稳定 | 区间字段构成 9 个内层身份；其中同一区间在 index 24/28 再次出现，`perc` 为 `90 → 99`，第二条 old `perc=90` 与前一条 new `90` 相接。候选是区间子项内的顺序更新，不是 10 行中只留最后一行。 |
| `ADDR` (`dtty=55`) | 1 | 589 | `.25` 至 `.3.2` 每版均为同一 589 项 | 每行 `nwvl` 内有关系目标 `(dtty,dcty,duni)`，589 个身份全部唯一；按目标保留关系项。`工农杯` 同外层键另有一行，目标 `(25,0,4238556244051936335)` 不在世界档案 589 项中；候选跨档案并集为 590 项。 |
| `ctms` (`dtty=25`) | 1 | 4 | 首见 `.3.1`，`.3.2` 保留 | 4 个 `valu.nwvl.Ttea + valu.odvl.Ttea` old/new ID 对均唯一；保留四条有序变更。 |
| `dbty` (`dtty=25`) | 1 | 2 | `.25` 至 `.3.2` 均有 | `new_value` 是标量：先字符串 `"0"`，后整数 `4`。候选标量记录顺序 LWW，最终候选为第二条；wire type 不同，不能把二者误认成相同值。 |
| `Cnam`、`Csnm` (`dtty=3`) | 2 | 各 2 | `.3.2` 新增 | 两组均是标量字符串，顺序为 `新疆人 → 西北人`。候选按记录顺序 LWW，最终候选为 `西北人`。 |

总计 803 条源记录；相对每组只计一条多出的 750 行。**所有 53 组均有规则命中**，机读逐组轨迹、字段值差异、record index、内层身份和版本序列哈希在 `reports/merge_state_results.json` 的 `duplicate_group_analysis.groups` 中。没有未说明的例外组。

### 版本演变

| 档案 | 重复键组 | 多出的记录行 | 变化 |
|---|---:|---:|---|
| `.25` / `.25a` / `.26` | 4 | 621 | 基线：Nntp、Ntxr、ADDR、dbty |
| `.26.1` | 36 | 717 | 新增 32 组 Ssds（每组 4 行） |
| `.26.2-test` / `.26.2` / `.3` | 50 | 745 | 再新增 14 组 COPY（每组 3 行） |
| `.3.1` | 51 | 748 | 新增 1 组 ctms（4 行） |
| `.3.2` | 53 | 750 | 新增 Cnam、Csnm 两个双标量序列 |

基于数据的仲裁假设：外层键可包含“子项集合/操作流”，不是天然的单值槽位；有稳定内层身份时按子项身份更新，无内层身份但为标量时按源记录序列取最后写入，其余保留原始有序操作流。`lsop` 仍作为每条操作的数据保留，不单独推断其所有枚举语义。以上是可回测的数据规则，不等同于已从引擎代码恢复每种 DBC 操作的完整执行器。

## 2. IDA：目录枚举、`.dbc` 调用和排序边界

### 可确认的调用链

- `sub_142D02A80`（VA `0x142D02A80`，`reports/reverse_engineering/decompiled/function_142d02a80.c`）构造虚拟路径 `editor data`，调用 provider 的虚表 `+208`，再通过虚表 `+216` 请求 `.dbc`。函数内还有同样的 `.dbc` 请求分支。
- 一张与该 6 参数 `+216` 调用形状相符的具体文件系统 provider 虚表位于 `0x145D2E8F8`；偏移 `+0xD8`（十进制 216、slot 27）地址 `0x145D2E9D0` 存放函数指针 `0x1452EB520`。
- `sub_1452EB520`（VA `0x1452EB520`，`reports/reverse_engineering/decompiled/function_1452eb520.c`）调用 `FindFirstFileExW`（调用点 `0x1452EBC24`），成功后循环调用 `FindNextFileW`（调用点 `0x1452EBCBF`），按枚举到的文件/目录项执行过滤和 provider 插入；列表追加路径可见 `sub_1418CA3A0`。该函数没有显式 `qsort`，也没有按 `CompareFileTime` 排序的代码。
- 因此静态证据支持：**`.dbc` 请求落入文件提供层；具体文件系统枚举路径使用 FindFirst/FindNext，按 API 返回次序逐项处理。**`FindFirstFileExW` 本身不承诺排序，所以不能仅凭这一层宣称“游戏保证文件名字典序”。

### 另一个有序树及其限制

- DBC 请求路径上还有有序树遍历：`sub_140FF3650`（VA `0x140FF3650`）按树后继遍历并将 128 字节条目放入输出序列；`sub_140FF5510`（VA `0x140FF5510`）插入时调用比较器 `0x1419841B0`。
- `0x1419841B0` 比较 16 字节键（两个 64 位块先 `bswap` 再比较），不是时间戳比较。邻近 `sub_141983CD0` 能把 36 字符 GUID 解析成 16 字节；但字符串提取入口 `0x141983F80` 是跳往 `0x151469FD0` 的 VM thunk，无法在现有静态材料中把树键可靠映射回 Documents 下的某个 `.fmf` 文件名。
- 结论：VA 证据拿到了“枚举 API”和“有序树键比较”的边界；**最终档案请求顺序究竟直接继承文件系统枚举，还是由后续 16 字节键重排，以及该键如何对应档案，仍未完全证明**。mtime 不是这段代码已见的排序依据。

### 12 份真实档案验证

对用户 Documents 下实际 12 个 `.fmf` 使用 `FindFirstFileExW("*.fmf", FindExInfoBasic, FindExSearchNameMatch, flags=2)` 只读枚举，当前 Windows/文件系统返回顺序为：

```text
世界0.25
世界0.25a
世界0.26.1
世界0.26.2-test
世界0.26.2
世界0.26
世界0.3.1
世界0.3.2
世界0.3
中国入欧洲
工农杯
英格兰入欧 无劳工证 12-5
```

本机本目录的这 12 项与按 basename 排序的候选完全一致；它与 mtime 顺序不同。用 `scripts/merge_state.py --sort filename` 按该实测候选顺序处理全部 12 个对应 DBC，再与既有“世界版本链 + 独立档案”顺序比较，**9,787 个外层键的 materialized candidate state 差异为 0**。因此这 12 份样本对这两种候选顺序不敏感；这不是游戏运行时观测，也不把 Win32 API 的未定义顺序变成跨机器保证。

## 3. 确定性候选算法与回测

新增 `scripts/merge_state.py`：

```powershell
python -I scripts/merge_state.py --sort filename
# 或按调用方顺序：
python -I scripts/merge_state.py --sort explicit --files <a.json> <b.json> ...
# 可选把每个 new_value 都嵌入输出（结果会显著变大）：
python -I scripts/merge_state.py --sort filename --embed-values
```

算法：

1. 外层键固定为 `(dtty,duni,prty)`；输入顺序显式保留，缺席视为 no-op，不推断删除。
2. 单例键输出最后来源候选；重复标量序列按档案顺序、DBC 内 record index 逐条回放，最后写入候选胜出。
3. 有完整内层身份的组按内层身份合并，每个身份只由后续记录更新；不同子项保留。Nntp/Ntxr 的相同身份在一份 DBC 中重复时也保留顺序证据，并将最后一条作为该子项候选值。
4. 未识别身份的复杂重复组保留原始有序 operations，不作整组折叠。
5. 默认输出使用源 JSON 的 archive + record_index + `new_value` SHA-256 引用；原值可由输入文件精确重建。`--embed-values` 输出完整 payload。

12 档案回测结果（见 `reports/merge_state_results.json`）：89,464 条 DBC 行、0 条缺身份键、9,787 个外层键、1,706 个跨档案不同序列冲突键；0.3.2 的 53 组全部有规则分类。对 30 个审计项做了来源核对：20 个跨档案单例冲突值 + 10 个 Ssds 重复组（共 40 个 `indx` 槽位）。独立重读源 JSON 核验了 60 个源行/hash/槽位值，60/60 通过（**口径：L1**——对自家解码产物 JSON 的第二遍独立复读，未引入新的独立参照）。原冲突矩阵复跑文件 `reports/merge_semantics_v2_matrix.json` 中，0.25→0.3.2 单例抽样为 **50/50**，12 档案跨文件不同序列为 **1,706**。

> “materialized candidate state”表示本工具按假设把 DBC 操作建模后的状态，不是通过启动游戏读取到的内存数据库。实际引擎覆盖仍需运行时实验，而本任务明确禁止启动游戏。

## 4. Editor 是否是多档案合并视图

本轮没有获得正面证明。`input/editor.exe` 中 `.fmf` 字符串位于 raw offset `0x19077DD` / VA `0x1419081DD`，IDA 有三处代码引用：`0x14022D919`（`sub_14022CC10`）、`0x1402344DD` 与 `0x140234977`（`sub_140234290`）。新建静态 IDB 后，这两个函数的 Hex-Rays 结果仍为 `JUMPOUT`，未恢复它们是否遍历多个档案。`.fmf`/`afe.` 格式标记以及 `database changes`（VA `0x1418ED725`）、`editor data`（VA `0x1419238B6`）等文本证明 Editor 认识相关格式/UI 概念，但不证明 Documents 中所有档案会自动合并显示；`reports/editor_fmf/editor_merge_v2_functions.json` 保存了本轮函数结果。原 `ida/editor.i64` 本轮无法作为有效库打开，故另从 `input/editor.exe` 建立 `ida/editor_merge_v2.i64`。

**结论：Editor 的多档案合并视图未证实；不能据此声称单档，也不能声称合并视图。**

## 5. 产物与边界

- `scripts/merge_state.py`：确定性候选合并与冲突报告，可用 `python -I` 重跑。
- `reports/merge_state_results.json`：12 档案候选状态、冲突、53 组逐组历史/字段差异、30 条最终值抽样。
- `reports/merge_semantics_v2_matrix.json`：复跑 `scripts/modding_merge_semantics.py` 的 pairwise 矩阵及 50/50 单例验证。
- `scripts/focus_disasm.py`：`ida_focus.py` 所需 PE 函数边界 helper；不修改输入二进制。
- IDA 关键反编译输出：`reports/reverse_engineering/decompiled/function_1452eb520.c`、`reports/reverse_engineering/decompiled/function_140ff3650.c`、`reports/reverse_engineering/decompiled/function_140ff5510.c`、`reports/reverse_engineering/decompiled/function_142d02a80.c`。

未修改 `fmedit.py`、`editor_id_provider.py`、`modding_varlen_rows.py`、`editor_dep_checks.py`；未启动游戏；输入仅为安装副本、工作区解码 JSON 与用户 Documents 档案，生成内容仅写工作区。

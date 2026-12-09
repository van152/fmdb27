# b39 交接（HANDOFF）— 编辑器行为静态复原

工作树：`<work-root>\fm24-wtb39`，分支 `work/b39-editorbehavior`，起点提交 `c67a60c`。
本文件遵守 README 证据等级口径：**L1** 自家回环 / **L2** 独立参照 / **L3** exe 静态 / **L4** 真机加载。
**本任务 L4 = 0 项**，逐条结论都只到 L3 或 L1。

---

## 1. 已完成（每条带实测数字）

### 1.1 交付物（5 份，全部落盘非空）

| 文件 | 内容 | 关键数字 |
|---|---|---|
| `reports/editor_gen/EDITOR_RESOURCES_FULL.md` + `.json` | `special folders.xml` 18 条资源根的存在性 / 大小 / 文件数 / magic / 容器提供者 / exe 注册证据 | 18 条声明；磁盘真实目录 **3** 条（220 文件 1,224,958,684 B + 2 文件 1,456,815 B + 1 文件 210 B）；容器提供 **15** 条；无法解析 **0** 条；exe 有注册槽位 **7** 条 |
| `reports/editor_gen/LSOP_EXECUTOR_V2.md` | `sub_141430CE0` lsop 0–5 六分支逐条解剖 + 字段写宽度 + 记录级 opcode | 函数 1,780 B / 503 指令；跳表 6 项 @ `0x1414313bc`；语料 `lsop` 0=1,081 / 1=15,695 / 2=0 / 3=40 / 4=0 / 5=0 |
| `reports/editor_gen/MULTI_FILE_V3.md` | 枚举 → 容器判定 → 合并三层锚点 | `sub_1415FF460` 52 个 call、E8 调用者 **0**（只走函数指针表 `0x1418c8b88+0x78`）；`sub_1407C5A20` 14 个调用者、`sub_1407C7270` 3 个；12 档案 9,787 外层键差异 **0** |
| `reports/editor_gen/VALIDATOR_PARITY.md` + `validator_parity/RULE_PARITY.json` | 9 条预检规则 ↔ exe 校验路径逐条对照，四档分类 | 规则 **9** 条（非 79）；阶段分布 load 1 / load-conditional 1 / apply 6 / schema 1；实测命中 65 + 4 条 WARNING、12 用户档 0 违规、self-test 7/7 |
| 本文件 | 交接 | — |

### 1.2 逆向基础设施（新增脚本 4 个，全部 `python -I` 可重跑、只读）

- `scripts/editor_pe_disasm.py`：**IDB-free** PE 反汇编/指针检查（capstone + PE unwind 表），
  子命令 `func/thunk/ptr/str/refs/iat`。修正 `input/editor.exe` 的 image base `0x140000000`、
  74,807,296 B、18 section、**50,141** 条 unwind record。
- `scripts/editor_b39_dump.py`：批量线性反汇编转储 → `reports/editor_gen/b39_evidence/disasm_<VA>.txt`。
  本轮共 **26** 份转储、合计 **13,237** 条指令，索引在 `b39_evidence/DUMP_INDEX.json`。
- `scripts/editor_resource_roots.py`：`special folders.xml` 18 条只读普查（大小/文件数/magic/浅层树）。
- `scripts/editor_root_archive_map.py`：每条声明根 → 磁盘目录 or `.fmf` 提供者映射。

### 1.3 关键静态事实（本轮新增，均可重放）

- **特殊文件夹注册器**：`sub_14080D0E0`（reg2，119 B / 37 指令）、`sub_14080D1A0`（reg4，多 `cmp 0x4e554c4c` = "NULL" 哨兵）。
  总初始化 `sub_1407DF1D0`（1,417 B / 268 指令）建 8 个模板槽位 + 12 个文件夹槽位；
  `sub_143661AF0` 注册 14 个 `*_root`；`sub_1436612F0` 注册 `*`/`file`/`container`/`unchanged` + 9 个扩展名；
  `0x1436A5910` 注册 `resource_root`/`clear_cache`；`sub_14412AAD0` 注册 16 个资源扫描 config 键（`dont_scan`=`RMds` 等）。
- **路径展开链**：`sub_14365DD30`（646 B）→ `sub_1407DB480`（10,382 B / 2,584 指令）→ `sub_1407D9EE0`（1,220 B）；
  `resource_root` 列表 `0x141b59c40` 全 PE **10** 个引用，写点唯一（`0x1416065f0`）。
- **目录枚举**：`sub_1415FF460` 内 `0x1415ffb64` → IAT `0x141947438` = `FindFirstFileExW`，
  `0x1415ffbff` → `0x141947448` = `FindNextFileW`；**无 qsort、无 CompareFileTime**。
- **容器判定**：`sub_1407C5A20` 比较 `0x2e666d66`（".fmf"）/ `0x2e656661`（".afe"），
  `0x1407c5ece` 处 `sete byte [rax+0x5b]` 得 `is_afe` 标志。
- **容器普查**：36 条 `.fmf` = 34 条 `fmf.` + 2 条 `afe.`；带目录的 34 条共 **70,139** 条目、总 **2,979,756,077** B。
- **config 键验证**：`game/updates/config.xml`（210 B）含 `dont_scan`/`dont_recurse`，与 `sub_14412AAD0` 注册表逐字同名；
  且 `disasm_1407DB480.txt` 中无 `0x141b626*` 引用 → 证明 config 键系统与路径展开是两套。

### 1.4 更正（写进交付物，避免下游沿错）

- `0x141947438` 是 `FindFirstFileExW`，**不是** `FindFirstFileW`。
- `sub_1452EB520` **不在** `input/editor.exe`（在 `input/fm.exe` `.sdata`）；`sub_142D02A80` 位于 `.reloc` 段、无 unwind，
  都不是 editor.exe 代码函数。旧 v2 文档把前者当 editor.exe 枚举函数，`MULTI_FILE_V3.md` 已改用 `sub_1415FF460`。
- `0x1407d5560` / `0x1407d46a0` / `0x1407d5f40` / `0x140137f30` / `0x1401376b0` / `0x1407f0770` 均为跳板 thunk，不是函数入口。
- `_raw_preflight.json` 的 `category` 字段是**合法 UTF-8**（`唯一性（精确重复变更身份）`），
  旧摘要"乱码需修复"是误判，**未修改该文件**。

---

## 2. 已提交

| commit | 说明 |
|---|---|
| `d10cace` | `chore(b39): 收尾——提交 5 份交付物、4 个只读脚本与 26 份反汇编证据`（5 份交付物 + 4 个只读脚本 + 26 份反汇编 + DUMP_INDEX） |

基线起点 `c67a60c`；本轮未跑 `scripts/run_regression.py`，未合并 main，未 push。

---

## 3. 未完成 / 中断点（精确）

1. **`VALIDATOR_PARITY.md` 的"79 条"目标未达成。** 只覆盖 `editor_preflight.py` 的 **9** 条规则。
   VALIDATION_V4 §2 的 59 条种子规则与这 9 条**没有做交集/差集映射**，这是一整块缺口。
2. **`EDITOR_RESOURCES_FULL.md` §6 的 5 条缺口未闭合**，最大一条是：15 条容器提供的根在 editor 运行期
   是否真走 `.fmf` 虚拟路径，本轮**没有拿到任何调用链证据**（只到"根 → 容器"静态可解释映射）。
3. **`sub_1407C5A20` / `sub_1407C7270` 的 17 个调用者未逐个定性**（只统计到数量 14 + 3），
   `0x1408185D0`（`shared_data_folder` 消费者）与 `sub_1407EF8F0` / `sub_143697F30` 的消费链未闭合。
4. **lsop=2/4/5 无任何真实语料**（0 条），`LSOP_EXECUTOR_V2.md` 的这三支只有静态分支描述。
5. **DELE 物理 row erase 未观察到**：`sub_140FE3F20` 只建删除状态并反转布尔打包，下游提交层未追。
6. 本轮**未跑** `scripts/run_regression.py`（按指令由调度侧统一跑），因此 12/12 PASS 基线**未在本轮复核**。

---

## 4. 未验证的推测（严格隔离）

以下全部 **【推测·未验证】**，不得与上面 §1 的 L3 事实混用：

1. 【推测·未验证】15 条容器根在运行期走 `.fmf` 虚拟文件系统而非磁盘目录。
2. 【推测·未验证】11 条未找到注册槽位的根（5 个 graphics 子类 + `shared_data_folder` + `database_resources_folder` +
   `simatchshared_folder` + `fmgameextras_folder` + 2 条 `sigraphics-{$CLASS}/{$PLATFORM}`）名字由 movabs 拼接或数据驱动，
   而非硬编码注册。
3. 【推测·未验证】Documents 里 12 个 `.fmf` 在游戏内的实际加载顺序 = 本机 `FindFirstFileExW` 返回的 basename 序。
   Win32 不承诺顺序，有序树的 16 字节键 → 文件名映射经 VM thunk（`0x141983F80` → `jmp 0x151469FD0`）未恢复。
4. 【推测·未验证】editor 的 `database changes` 是单档视图还是多档合并视图——**两个方向都无证据**。
5. 【推测·未验证】`PREFLIGHT-*` 9 条规则里 A 档（加载就报）那 2 条与 exe 实际加载校验是同一逻辑；
   目前只有字符串 + 1 个 rip xref，未复现调用链。
6. 【推测·未验证】`sub_14412AAD0` 注册的 `RMst`/`RMct`/`RMlr` 等键服务于资源扫描器而非 editor UI。

---

## 5. 给下一棒的最短路径

1. 先读 `EDITOR_RESOURCES_FULL.md` §3 的注册表 + §6 缺口清单，再决定要不要啃 `sub_1407DB480`（2,584 指令，最贵）。
2. 校验器方向的性价比点是 VALIDATION_V4 59 条种子 ↔ `editor_preflight.py` 9 条的**映射表**，不是继续挖 VA。
3. 若要推进 L4，唯一不可替代的动作是真机加载产物——本任务被禁止，须换任务授权。

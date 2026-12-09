# L4 真机验收 + 验证器借用 规划（2026-11-16）

> **验证路线已由用户 2026-11-16 22:38 拍板，见 [VERIFICATION_ROUTE_20261116.md](VERIFICATION_ROUTE_20261116.md)**：后续验证**只走 editor hook**，不再自建校验链/自制验证产物。本规划 §0 的"方向修正"与该决议一致；下文凡涉及"5 份自制产物真机加载"处，验证对象一律替换为 **editor data 当前档案 `世界0.3.6.fmf` / `世界0.3.6.xml`**（旧 0.26.2/0.3.2 产物清单仅存档、作废）。CUA 只触发 UI，抓取与判定由 hook 脚本完成。

## 0. 方向修正（本规划的前提）

此前 b42 的"59↔9 校验规则映射"被误当成"校验器能力进度"，画成百分比进度条。经 2026-11-16 晚复盘，**这是框架错误**：

- editor 的 standard tests **不是规则表**，没有集中 rule-function pointer table，`Validating database` 精确字符串不存在。它是在已加载的完整数据库上跑一个真实场景（生成赛程、算实际场次、比排名队数、查杯赛日期、模拟晋降级）。
- 59 条静态断言中 30+ 条标 `runtime_context_required`，只是"引擎里存在这个检查逻辑"（L3），不能脱离场景运行。
- `editor_db_tests.py` / `editor_validate.py` 是资源 XML 的**静态镜像**（5 exe_only + 6 runtime_only），不是执行断言的程序。

**新目标**：不在代码里复刻验证器，而是①真机加载产物闭合 L4，②Frida hook editor 自己的验证链、抓取错误文本，把 CUA 人肉操作脚本化。

## 1. 探索结论（已核实事实）

### 1.1 验证对象（2026-11-16 方向决议后）

> 旧"五份自制验证产物"（下表）已作废：基于旧档案 0.26.2/0.3.2，且是自家复读（L1），不再作为验证对象。**新验证对象 = editor data 当前档案：**

| 对象 | 路径 | 说明 |
|---|---|---|
| P0 | `<home>\Documents\Sports Interactive\Football Manager 2024\editor data\世界0.3.6.fmf`（11-16 13:36） | 用户当前在用档案，hook 加载/standard tests 的真实输入 |
| P1 | 同目录 `世界0.3.6.xml`（11-16 16:14） | 赛程刚调整版（0 error/124 warning），对照 |

<details><summary>历史存档：旧五份自制产物（作废，勿用于验证）</summary>

| # | 旧产物 | 大小 | 原优先级 |
|---|---|---|---|
| 1 | `reports/editor_fmf/repacked/世界0.26.2-repacked.fmf` | 110,222 B | P2（逐字节复刻）|
| 2 | `reports/editor_fmf/generated/世界0.26.2-records-roundtrip.fmf` | 110,227 B | P2（端到端回环）|
| 3 | `reports/editor_gen/replicate/世界0.3.2-replicated.fmf` | 113,338 B | P2（语义 0 差异）|
| 4 | `reports/editor_fmf/generated/大庆-边角看台-proto.fmf` | 720 B | P1（单球场 20 条）|
| 5 | `reports/editor_gen/batch_corner_stands/批量-世界0.3.2-边角看台.fmf` | 18,431 B | P0（32 球场 384 条）|

</details>

### 1.2 加载环境（已确认）

- editor data 目录：`<home>\Documents\Sports Interactive\Football Manager 2024\editor data\`，内含 `世界0.3.2.fmf` 原档（实测时须先移出避免叠加）。
- 加载步骤与 32 球场逐 DBID 预期值：`reports/editor_gen/batch_corner_stands/实测说明.md`。
- 失败信息采集清单（6 项，按载入阶段排序）：`reports/editor_gen/batch_corner_stands/预判清单_v2.md`。
- `input/editor.exe` 74.8 MB、`input/fm.exe` 491 MB 在盘。

### 1.3 工具链（已确认）

- Frida 17.26.3 + frida-tools 14.13.1 已装、import 通过（`py -V:3.12 -c "import frida"` → 17.26.3）。
- x64dbg / Procmon / Ghidra / Unicorn 均已装。**全部"已装未用，挂真机待授权"**。
- `unified CLI fmedit.py` 9 子命令可用（parse/query/presets/gen/validate/diff/encode/pack/replicate）。

### 1.4 验证器 hook 支点（本规划的关键技术发现）

- 标准测试入口链：`sub_1400128A0`（UI 分派）→ `sub_14009CF00`（数据库加载门槛）→ `sub_1400464A0`（no-leagues / "Testing league requirements"）→ `sub_1400415A0`（通用执行器）。
- **`sub_140809040` 是统一错误字符串输出函数**：几乎所有校验/断言错误都调用它，签名形如 `sub_140809040(&err_obj, error_string_VA, 0xFFFFFFFF)`。在 engine rules / lsop / GUI 函数里反复出现（b42 反汇编证据 10+ 处）。
- 反汇编证据已落盘：`reports/reverse_engineering/decompiled/function_1400{128a0,415a0,464a0,9cf00}.c`、`reports/editor_gen/b42_evidence/standard_test_disassembly.txt`。
- 结论：**抓取点选 `sub_140809040` 比直接调用 `sub_1400415A0` 更可行**——前者只需 hook 后读第 2 参数（错误字符串 VA），后者需要构造复杂对象参数 `a1` 且执行器内部走虚调用、未闭合。
- 门槛字符串（hook 可判定处于哪个阶段）：save-first `0x1418e3743`、no-leagues `0x1418dce30`、no-db `0x14190bfad`、`Testing league requirements` `0x14193ac05`。

### 1.5 边界约束（硬）

AGENTS.md 硬约束 1：**不启动游戏/编辑器、不写游戏安装目录、不写用户 Documents、不改现有 Mod**。
→ 本规划全部动态步骤（加载产物、hook editor、写 editor data 目录）**必须由用户明确授权并参与**，在此之前 AI 只做静态准备，不碰红线。

## 2. 分阶段路线

### 阶段 A：静态准备（不需授权，现在即可做）

1. 把本规划与操作清单交付用户过目。
2. 整理"5 份产物真机加载操作清单"：复制到 editor data、移出原档、逐份的观察点、采集模板。目标 = 用户照着点即可，不占思考。
3. 准备 Frida hook 脚本骨架（只写工作区，不 attach）：hook `sub_140809040`，把错误字符串 VA 转成文本、按时间顺序输出；hook 标准测试链 4 个函数打点。用 `frida-tools` 的 spawn/attach 两种模式，参数化 PID/进程名。
4. 准备 VA→文本解析表：从已落盘反汇编与字符串清单建立 `error_va_map.json`（错误字符串 VA → 可读文本），供 hook 运行时还原。
5. 验收：脚本 `--help` 完整、`py -V:3.12 -I` 可跑、语法与离线自测通过；不启动任何进程。

### 阶段 B：真机加载（需授权，用户主导）

1. 用户授权启动 Pre-Game Editor，按清单逐步加载。
2. **先 P0 产物（32 球场包）**：移出原 `世界0.3.2.fmf` → 复制包 → 打开编辑器选该文件 → 核对变更条数 384 → 任选 ≥2 球场核对 indx 1/3/5/7 的 capc/exis/seat。
3. 按预判清单 v2 的 6 项采集（文件名/SHA256/版本、发生阶段与原文截图、change 细节、对象定位、时间值域、载入结果复核）。
4. 若被拒：当场按清单采集，不在现场分析、不临时改产物。
5. 结果回填：`reports/qa/L4_RESULT_20261116.md`，逐产物 通过/失败+证据；失败项注明属于预判清单哪一条。
6. 验收：至少 1 份产物被编辑器接受且表现符合预期 → **L4: 0 → ≥1**；全部失败则得到一份高价值负结果清单。

### 阶段 C：Frida 验证器借用（需授权，B 跑通后）

1. attach 到已由用户启动的 editor 进程（或经用户同意 spawn），加载阶段 A 的脚本。
2. hook `sub_140809040` 抓取所有校验错误；hook `sub_1400415A0` 打点执行器进入/退出；hook 门槛字符串判定阶段。
3. 触发 standard tests（仍由用户操作 UI，脚本只负责抓取与打点），导出结构化错误报告 `standard_test_errors.json`。
4. 价值验证：同一产物，人肉 CUA 观察到的错误 vs Frida 抓到的错误，逐条比对是否一致。一致 → 后续验证可只跑脚本。
5. 边界：若 `sub_140809040` 的 VA 来自 ASLR 需要重定位，用 pefile 算 image base + RVA；若 hook 导致崩溃立即停止、不动存档。
6. 验收：3 份产物上 Frida 抓取与人肉观察一致 → 验证环节 CUA 可脚本化。

### 阶段 D：能力产品化（B/C 有结果后）

1. 把 Frida 抓取固化成 `scripts/editor_l4_probe.py`（只读、参数化、输出工作区）。
2. 建立 L4 证据台账，替换 README/PROGRESS 中的 "L4=0"。
3. 更新证据措辞：真机通过的产物从 L1/L2 升为 L4。
4. 清理 5 路 worktree（先 `rmdir` junction 再 `git worktree remove`，遵守 AGENTS.md 硬约束 4）。

## 3. 依赖关系与优先级

```
阶段 A（静态，无授权）──┐
                        ├─→ 阶段 B（真机，需授权）──→ 阶段 D（产品化）
阶段 B 结果 ────────────┘        │
                                 └─→ 阶段 C（Frida，需授权）──┘
```

- A 不依赖任何授权，可立即做。
- B 是全局瓶颈：B 不做，A/C/D 全是无根之木。
- C 依赖 B 跑通（至少 editor 能加载产物），否则 hook 无从谈起。
- C 的核心价值是省 CUA，不是代替 B。

## 4. 风险与对策

| 风险 | 对策 |
|---|---|
| 产物被编辑器拒绝 | 预先按预判清单 v2 排序观察点；现场只采集不分析；失败即高价值负结果 |
| 多档叠加干扰 | 实测前移出原 `世界0.3.2.fmf`；本包内部复用 details.aom，显示名仍「世界0.3.2」，以文件名为准 |
| Frida hook 导致 editor 崩溃 | 先只 hook 读参数、不改执行流；崩溃立即停；存档/产物先备份 |
| ASLR 使 VA 失效 | pefile 取 image base，运行时算 base+RVA；脚本参数化 |
| 误触硬约束 | 所有动态步骤列成清单交用户逐条确认；AI 不主动启动进程、不写 Documents |
| 证据等级混淆 | Frida 抓取属 L4 佐证但需人肉观察交叉确认；不把 L3 静态当 L4 |

## 5. 立即可执行的第一步

产出《5 份产物真机加载操作清单》（阶段 A 第 2 项）交用户过目。用户据此决定是否授权、何时执行阶段 B。

---

状态：**规划完成，待用户授权进入阶段 B**。全部动态步骤未执行，L4 仍为 0。

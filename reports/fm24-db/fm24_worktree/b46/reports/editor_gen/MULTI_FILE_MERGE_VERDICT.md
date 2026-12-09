# 多档案合并视图：静态证据仍不可判定（b43）

## Verdict

现有证据不能判断赛前编辑器是否把多个用户 `.fmf` 档案中的 `db_changes` 合成一个视图，也不能在覆盖、叠加、拒绝三种冲突策略中择一。本报告的“静态未判定”限定于当前已追到的链路，不声称整个 exe 在理论上不可静态分析。**L4=0。**

可证事实是文件枚举、容器/资源识别和 `Database Changes` UI 对象均有静态锚点；未闭合“用户档案枚举 → DBC 行应用 → UI 汇总/冲突裁决”链。`merge_state.py` 的离线候选模型不能当作编辑器实测行为。

## 静态证据链（L3）

| 环节 | VA / 证据 | 可以支持 | 不能支持 |
|---|---|---|---|
| 目录枚举 | `sub_1415FF460`；`0x1415ffb64` 调 `FindFirstFileExW`，`0x1415ffbff` 调 `FindNextFileW`；表项 `0x1418c8b88+0x78` | 逐项枚举；该函数未见 `qsort` / `CompareFileTime`；直接 E8 callers 为 0，表驱动调用 | 不证明最终载入集合、最终顺序或后续不会排序 |
| 容器识别 | `sub_1407C5A20`：`0x1407c5b26` 比较 `.fmf`，`0x1407c5b2d` 比较 `.afe`，`0x1407c5ece` 写 `is_afe` | 可分辨容器类型；有 14 个直接 callers | 未确定 14 个 caller 中哪个属于打开用户档案的流程 |
| `.fmf` 处理候选 | `sub_14229E940`、`sub_14229E4A0` | 有全局状态/版本或魔数门控，随后检查 `.fmf` 并调用资源处理逻辑 | 未证明它们读取多个用户档案，或处理 `db_changes` 冲突 |
| `.fmf` 扩展名注册 | `sub_143637E90` 调 `0x14080D0E0` 注册 `.fmf` 到全局槽 | 扩展名注册存在 | 不证明数据库载入或 merge |
| 资源消费者 | `sub_140234290`、`sub_14022CC10` | 前者配置 editor-data 资源属性；后者按 Skin/Face Pack 分类资源；二者含 `.fmf` 检查 | 不足以认定为多个用户编辑档案的 DB loader |
| Database Changes 对象 | `sub_141D793C0` 使用字符串 `0x1418ed725`（“Database Changes”），构造带 `file` 属性的对象；直接 E8 caller 为 0 | 有一个 Database Changes 标签/对象构造点 | 没有从此对象到档案枚举或 DBC 合并的调用链 |
| `db_changes` 元数据 | 字符串 `0x1418ed705` 唯一引用于 `sub_140F968A0` 的 `0x140f968cb`；相邻代码注册 `database_table_type`，并把 FourCC `dbch` 传给 `0x14080d1a0`；其唯一直接 caller 为初始化大函数 `sub_1400F9920` | 代码形状是数据库表/字段元数据注册，不是面向某个用户档案的数据消费 | 不应把它称作已证实的档案加载入口或 DBC merge 消费者 |

`.fmf` 的 6 个 RIP 引用为 `0x14022d91c`、`0x1402344e0`、`0x14023497a`、`0x14229e9ec`、`0x143637e9e`、`0x14229e5c7`。b43 已把相应函数分别定性为资源分类、条件式资源处理和扩展名注册；没有一处因此闭合到“多用户档案 DBC merge”。`editor data` 的消费者还包括 `sub_141CBF8D0`、`sub_141CC8880`、`sub_141CFEC30`、`sub_141CFEEC0`、`sub_144040100`、`sub_141D65A80`、`sub_141CCCDD0`；其引用证明资源/状态观察点存在，不单独证明档案加载策略。

**可执行文件边界更正：** `0x1419841B0` 比较器和 `0x141983F80 → 0x151469FD0` thunk 属于 `fm.exe`，不是本报告的 `editor.exe` 证据（见 `reports/qa/IDA_PROVENANCE.md` §2.3）。不能把该有序树当成 Editor 已按档案名排序的证明。Editor 侧已定位的 Win32 枚举自身不提供顺序保证。

## 独立语料对照（L2；不是 merge policy 证据）

`scripts/b43_official_user_merge_probe.py` 对 SI 官方 `Stadium improvements` DBC（16,024 行、1,768 个外层键）和 12 份用户档案按 `(dtty,duni,prty)` 比较有序 `nwvl` 语义序列：

- 用户 `世界0.25`、`世界0.25a`、`世界0.26` 与官方无共同外层键。
- `世界0.26.1`、`世界0.26.2-test`、`世界0.26.2`、`世界0.3`、`世界0.3.1`、`世界0.3.2` 各有 2 个共同键；均为 `dtty=21, prty=Ssds`。两个键在官方/用户两侧都是重复组，值序列均不同；singleton/singleton 冲突为 0。
- `中国入欧洲`、`英格兰入欧+无劳工证+12-5`、`工农杯` 与官方无共同外层键。

官方文件位于游戏 `data/Stadium improvements.fmf`，是官方 game-data 档案，不是用户编辑器档案。这个离线碰撞比较证明语料身份及负载不同，不证明编辑器同时读取两类档案，更不区分覆盖、叠加或拒绝。`merge_state.py` 对用户档案的排序回测仍属于既有候选模型（L1），不是本报告的 exe policy 证据。

## 为什么当前仍不可判定

1. 枚举函数是函数表间接调用，E8 调用者为 0；当前未从该表追到文件身份、打开动作以及被选择的用户档案集合。
2. 容器判定有 14 个直接 callers，但未证明哪个 caller 是多档案打开链，也未证明后续状态如何写入或折叠。
3. “Database Changes” 标签对象与 `db_changes` 表/字段描述符初始化都没有连接到用户档案聚合器。名称相同不能替代数据流/调用流证据。
4. 对常见冲突类别，当前静态链没有观测到“旧值替换”“子项集合 append/identity merge”或“重复键拒绝”的执行点；离线模型和源码语料不足以选择其中一个策略。
5. 若继续纯静态推进，必须解析函数表/虚表目标并把 DBC `db_changes` reader、状态变换和 UI 数据源连起来；其中部分入口是间接分发，当前证据仍断在该边界。动态路线本轮受约束禁止，因此结论保持未判定，而不是虚报 L4。

## VA → 重放命令

```powershell
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x1415ff460 0x1407c5a20 0x141d793c0
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x14229e940 0x14229e4a0 0x143637e90
py -V:3.12 -I scripts/editor_pe_disasm.py func 0x140f968a0
py -V:3.12 -I scripts/editor_pe_disasm.py refs 0x1419081dd 0x1418ed725 0x1418ed705 0x1419238b6
py -V:3.12 -I scripts/b43_pe_callers.py 0x1407c5a20 0x1407c7270 0x141d793c0 0x140f968a0
py -V:3.12 -I scripts/b43_official_user_merge_probe.py
```

输入 `input/editor.exe` 与已解码官方/用户 DBC 均只读；probe JSON 输出在 `reports/editor_gen/b43_official_user_merge_probe.json`。直接 caller census 不包含间接/vtable 调用；重放方式为 PE unwind 范围内 Capstone 反汇编/直接 CALL 扫描，无 IDA 数据库依赖。
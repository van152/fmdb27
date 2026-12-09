# `.fm` 存档加载链 IDA 静态攻坚（b37）

> 证据等级口径见 README「证据等级口径」。本文结论全部为 **L3**（`input/fm.exe` 静态证据：Hex-Rays 反编译 + 与 IDB 无关的字节级 xref/调用图扫描）叠加 **L1**（四份样本字节事实）。**L4 = 0**：没有启动游戏/编辑器，没有做加载实测；"链已连接"仅指代码层面的调用/校验关系，不代表运行时行为被观察过。
>
> 边界：`ida/` 目录只读——新增脚本 `scripts/ida_load_chain.py` 打开数据库时**不保存**，不产生 `.id0/.id1`；所有输出写在 `reports/save_decode/ida/load_chain/`。

## 0. 结论先行

1. **`.fm` / `fmf.` magic 比较点已定位并反编译实锤**（L3）：`sub_1418BDB40`（VA `0x1418BDB40`）里两条 `cmp eax, 2E666D66h`（`'fmf.'`）/`cmp eax, 2E656661h`（`'afe.'`），随后校验 `byte+0 == 2`、`version ∈ {7,8}`，再读两个 u64 并跳到 TOC marker——与 `SAVE_FORMAT.md` 由样本推出的 26 字节外层头完全一致。
2. **写侧头构造同样实锤**（L3）：`sub_1418C0110`（VA `0x1418C0110`）用 `strcpy(v15, "fmf.\b")` + 按序写 `02`、标志字节、`'fmf.'`、`u16 8`、`00` 生成 9 字节头，与四份样本的 `02 01 66 6d 66 2e 08 00 00` 逐字节对应。
3. **高层加载链已经串上一条直接调用路径**（L3）：`load_game_oldest_version`(`0x1431FCE00`) → `0x1431E3F50` → `0x1423D4390` → `0x1423BE0E0` → `0x1423E1160` → `0x1418BDB40`（容器头校验）；其中 `0x1431E3F50` 正是**成员名/扩展名派发**函数：它引用 `.dat`、`.cmt` 两个字面量，并以内联成员名 `save_game_summary` 构造对象后调用成员打开助手 `sub_1418C6990`。
4. **"成员名匹配 `game_db.dat`"仍不可见**（负面结论，可复现）：`fm.exe` 中不存在 `game_db.dat`/`game_db`/`memory_pools.dat`/`person_db_changes`/`tad.`/`tmc.` 的 ASCII 或 UTF-16 字面量；成员选择必然是**扩展名 + 运行时注册表**（或对象堆）方式，而不是与本二进制里的名字字面量逐一比较。这是断点，不是"大概能行"。
5. **Zstd 解码族与保存函数之间没有直接调用边**（负面结论）：`0x1452A5DD0 / 0x1452A6080 / 0x1452AE890` 在深度 8 内不可由保存/加载入口直达，因为流对象（`ZSTD_INPUT_STREAM` RTTI `0x14634C6B0`）经 vtable 调用。
6. **IDA 库的 xref 状态不可信**：`0x1418BDB40` 在 `.i64` 里只有 1 个 caller，字节级扫描找到 24 个直接 `call`。因此本轮新增了两个与 IDB 无关的扫描器（见 §5），IDA 只用于反编译。

## 1. 方法与可复跑命令

IDA 库的存储 xref 不完整，且 Hex-Rays 对"有函数记录但指令未解码"的区域会返回单个 `JUMPOUT`。因此：

- **反编译**：`scripts/ida_load_chain.py`（新脚本，只读打开）先把 PE unwind 表给出的函数区间整段 `create_insn` + `plan_and_wait`，再 `decompile`（与 `ida_focus.py` 同款做法），因此 `ida/fm.i64` 的陈旧状态不影响结果。
- **引用/调用关系**：`scripts/pe_xref_scan.py`（直接扫 PE 字节：`E8/E9 rel32`、任意 RIP 相对位移解析到目标 VA、数据段 8 字节绝对指针）与 `scripts/pe_call_graph.py`（用 unwind 表建直接调用图做可达性）。两者**不依赖 IDA 分析状态**，可独立复跑。

```powershell
python -I scripts/ida_load_chain.py --focus 0x1418BDB40 0x1418C0110 0x1431E3F50 0x1431FCE00 --names GAME_DB save_system
python -I scripts/pe_xref_scan.py --targets 0x1418BDB40,0x1418BF390,0x1418C0110 --callees 0x1431FCE00,0x1431EDB10
python -I scripts/pe_call_graph.py --from 0x1431FCE00,0x1431EDB10 --to 0x1418BDB40,0x1418C0110 --depth 8
# 第二轮补充（§7）：
python -I scripts/ida_save_chain.py decompile 0x14196CF40 0x1418C67A0 0x1418C6990
python -I scripts/member_prefix_census.py --all-samples
```

产物：`reports/save_decode/ida/load_chain/function_*.c`、`load_chain.json`、`reports/save_decode/ida/xref_scan/fm-xref-scan.json`、`fm-call-graph.json`、VA 清单 `reports/save_decode/IDA_LOAD_CHAIN_VA.json`。

## 2. 外层容器层：头校验与头构造（L3 实锤）

### 2.1 读取侧 `sub_1418BDB40`

反编译片段（`function_1418bdb40.c`，读取顺序即调用顺序）：

```c
v9 (v5, &v83, 1);      // 1 byte  -> 必须是 2
v11(v10, &v79, 1);     // 1 byte  -> 容器标志 (写入对象 +12 的 bit0)
v13(v12, &v81, 4);     // u32     -> 'fmf.' 或 'afe.'
v15(v14, &v82, 2);     // u16     -> 版本 7 / 8
v17(v16, &v78, 1);     // 1 byte  -> @25 标志 (写入对象 +90)
if ( (v81 == 778464614 || v81 == 778397281) && v83 == 2 && (unsigned __int16)(v82 - 7) <= 1u )
```

- `778464614 = 0x2E666D66 = 'fmf.'`，`778397281 = 0x2E656661 = 'afe.'`（同一函数同时服务存档与编辑器档案）。
- 通过后：`v19 = *(+16)`（tell）取起点 `v20`；读 u64（TOC 相对偏移）、u64（data base 相对偏移）；`if (v82 < 8)` 走 `sub_144305310`，否则读 1 字节标志并调 `sub_144303E30` 解析目录；`*((_QWORD*)obj + 9) = v20 + v78;` 即 **data base = 起点 + u64@17**。
- `@25` 那个字节**不是被忽略**：它被存进容器对象 `+90`（`*((_BYTE *)v53 + 90) = v89;`），语义（哪种容器标志）仍未命名——写回原型因此逐字节保留它。

这与 `SAVE_FORMAT.md` 由样本推出的结构（9 字节 magic、`u64@9`、`u64@17`、`byte@25`、TOC marker 后接目录 Zstd frame）**逐项对上**，把"外层格式"从 L1 样本事实提升为 L1+L3 双证据。

### 2.2 写入侧 `sub_1418C0110`（头构造）

```c
strcpy(v15, "fmf.\b");                  // 'f','m','f','.','\b'
v15[6] = 2;
LOBYTE(v17) = (v5[12] & 1) == 0;        // 偏移 1 的字节 = 容器标志取反
LOBYTE(v16) = 0;
write(&v15[6], 1);   // 02
write(&v17,    1);   // 01（本机四份样本均如此）
write(v15,     4);   // "fmf."
write(&v15[4], 2);   // 08 00
write(&v16,    1);   // 00
```

写出的 9 字节正是 `02 01 66 6d 66 2e 08 00 00`。函数随后 `*(state+72) = base + 17`（即 data base 相对量 17 → 绝对 26），把数据区写完后 seek 回头写两个 u64（TOC 相对、data base 相对）。这解释了四份样本 `u64@17 == 17` 的来源：**该字段是"数据区相对 9 字节头的偏移"**，样本恒为 17。旁证：`sub_1418BF390` 是另一个 flavour（在 `'afe.'`/`'fmf.'` 之间选择）的同款头构造器。

## 3. 高层加载链：已连上的部分

`0x1431FCE00` 的函数体引用 `save_system.cpp` 字符串 `0x145ACB522`(`load_game_oldest_version`)、`0x145ACB53B`(`load_game_move_to_path_on_success`)、`0x145ACB55D`(`auto_load_game`)——即**加载系统实现**（此前报告"字符串无有效 xref"已推翻：xref 存在，只是 IDA 未记录）。它的第一个直接调用 `sub_1431E3F50` 是**成员派发**：

```c
sub_141933340(&PerformanceCount, ".dat");
v11 = sub_144335520(264, 17);
*(_QWORD *)v11 = 0x1100000000LL;
strcpy((char *)(v11 + 8), "save_game_summary");     // 内联成员名对象
sub_1418C6990(&v188, &v193, &v228, &v209, &PerformanceCount, ...);   // 按名打开成员
...
sub_1431DE010(v179, &PerformanceCount, v13);        // 消费打开的成员
...
sub_141933340(&PerformanceCount, ".cmt");
(*(...)(*(_QWORD *)v19 + 216LL))(v19, &v209, &unk_146426768, &PerformanceCount, &v198, 4);
...
for ( i = 0; v198 != nullptr && i < (v198[2]-v198[1]) >> 3; ++i )   // 遍历返回的对象向量
    (*(...)(*(_QWORD *)v32 + 144LL))(v32, &PerformanceCount, &v215, &v209, &v205, 2);
```

要点（均为 L3，措辞限定在代码事实）：

- 成员**不是**用字面量 `game_db.dat` 选中的（二进制里没有该字面量）；这里看到的是**扩展名 `.dat` / `.cmt`**与**成员基名 `save_game_summary`** 参与构造查找对象。
- `sub_1418C6990` 与同一家族的 `sub_1418BD730 / sub_1418BCD80 / sub_1418B8A60 / sub_1418BA400` 都是容器 API（`0x1418Bxxxx`–`0x1418Cxxxx` 区块），但成员打开走的是**对象 vtable 槽（+56、+216）**，所以纯直接调用图看不到它们内部对容器读取器的调用。
- 直接调用路径把加载入口与容器头校验函数连起来（深度 5），把 `.cmt` 成员在加载期被打开、其条目被逐个走一遍 vtable 方法（+144）也连起来了。这条对 b37 任务 5（CMT 重放风险）很关键：**加载期确实消费 `.cmt`**，风险是结构性的。

```
0x1431FCE00 load_game_oldest_version
  └─0x1431E3F50 成员派发（'.dat' / '.cmt' / 'save_game_summary'）
      ├─0x1418C6990  按名打开成员（vtable 内部）
      └─0x1423D4390 ─ 0x1423BE0E0 ─ 0x1423E1160 ─ 0x1418BDB40 (fmf. 头校验 + 目录解析)
```

## 4. 断点清单（不允许"大概能行"）

| # | 目标环节 | 状态 | 已排除的路径 / 证据 | 下一跳建议 |
|---|---|---|---|---|
| 1 | `.fm magic → 头/偏移` | **已连（L3）** | `sub_1418BDB40` 的 magics + 两个 u64 + `@25` 读取 | — |
| 2 | `目录 Zstd frame 解析` | **半连（L3 部分 + L1 交叉）** | 头校验后调 `sub_144305310`(版本<8) / `sub_144303E30` 解析目录；`sub_1418BE3B0`（递归目录遍历）的 leaf 分支读 3 个量 + 2 个 8 字节时间，时间按 `1000 * v + 62135596800000` 换算（`if (status == 0)` 保护，哨兵值不换算），并执行 `a1[5] += *(a1[2] + 72)` 证明条目 offset 相对 data base | L1 交叉：四份样本 34 个不同 time 值按该公式换算落在 2026-04-29…2026-11-13，与样本落盘时间吻合；哨兵 `0xFFFFFFFF00000000` 不换算 | 反编译 `0x144303E30 / 0x144305310`，与 `walk_directory()`（`scripts/save_write.py`）逐字段对拍 |
| 3 | `成员名匹配 "game_db.dat"` | **断（原因已定位：4CC 键只到扩展名粒度，非成员唯一键）** | 二进制定长扫描：`game_db.dat`/`game_db`/`memory_pools.dat`/`person_db_changes` 的 ASCII 与 UTF-16 均为 0 命中；`tad.`/`tmc.` 亦 0 命中——因为它们是 `.dat`/`.cmt` 大端打包后的小端字节，代码里只有扩展名字面量。`sub_1418C6990` 先用 `sub_14196CF40` 把短名打包成 4CC（≤4 字符补空格 `0x20`，更长则 `strtoll`，**不是散列**），再传给 `sub_1418C67A0`，后者读成员开口 `[ver][flag][tag@+2][subtype@+6]` 并按 `tag == 4CC or 4CC == 'NULL'` 匹配 | L1 交叉：**4,460/4,460** 成员的 `dword@+2` 精确等于 `pack4(目录 extension)`（§7.1）；但 `(tag,subtype)` 非唯一（subtype 498 有 1,000 个 `rgman/comp_*`，3569 有 3 个根成员） | 下一跳：4CC 只区分扩展名，成员级选择另有键——追 `sub_14196CF40` 的调用方与 `sub_1418C6990` 的第 3/4 参数（`a4`/`a5` 含 subtype 过滤），而不是继续找文件名比较 |
| 4 | `逐成员 dispatch → GAME_DB_RECORD` | **断（无调用链证据）** | `GAME_DB_RECORD` RTTI 名 `0x1463313A0` 的 TypeDescriptor 未被 IDA 解析成 vftable 符号（`--names GAME_DB`/`GAME_DATABASE`/`SAVE_SYSTEM` 全 0 命中），构造/加载函数无法由 IDA 名字入口定位 | 手工 RTTI 链：`TD = 0x1463313A0-16` → 扫 u32 RVA 得 CompleteObjectLocator → 扫 locator RVA 得 vftable → 扫 8 字节绝对指针 + `lea` 引用得构造/使用点（`pe_xref_scan.py` 已具备逐段绝对指针扫描能力，只需加 RVA 模式） |
| 5 | `成员解压 → Zstd` | **断（间接）** | `0x1452AE890` 等解码函数在深度 8 内不可由保存/加载入口直达 | 从 `ZSTD_INPUT_STREAM` RTTI `0x14634C6B0` 反查 vftable，找"解压流的创建点"，再看谁调用它 |
| 6 | 保存（写）侧容器构造 | **断（间接）** | `0x1431EDB10`（`save_game_internal`）/`0x1431ED300`（`save_game`）深度 8 内到不了 `0x1418C0110`/`0x1418BF390`；保存路径大量使用 `*(vtable+40/+16/+24)` 接口调用 | 从 `sub_1418C0110` 的调用者 `0x1418C2BA0`、`0x1418BFC40` 向上追一层，找它们被谁（可能是"写档案"对象）调用；同时按 §5 的 RTTI 方法找 SAVE_SYSTEM vftable |

**措辞限定**：第 3–6 项是"在本轮的直接调用图与字面量扫描范围内不可见"，不是"不存在"。上表的"下一跳建议"均为可在本工作区复跑的静态手段。

## 5. 与旧报告的差异（更正记录）

| 旧结论 | 本轮结果 | 依据 |
|---|---|---|
| "IDA 字符/常量扫描没有发现 `fmf.` magic、`game_db.dat` 的直接引用；高层 TOC 解析函数未定位" | **部分推翻**：`fmf.`/`afe.` 是**立即数比较**（`cmp eax, 2E666D66h`），不是字符串引用，因此早先的字符串扫描天然看不到；读取/写入头函数已定位并反编译 | 4 处 `'fmf.'` 立即数命中（`pe_xref_scan.py --targets`/IDA `--imm`），全部落在 `0x1418BDB40` / `0x1418BF390` / `0x1418C0110` |
| "`save_system.cpp` 等字符串无有效 xrefs，只能证明符号存在" | **推翻**：字节级 RIP 相对位移扫描给出 `load_game_oldest_version` → `0x1431FCE00`（1 处）、`save_game` → `0x1431ED300`、`save_game_internal` → `0x1431EDB10`（33 处）、`auto_load_game`/`load_game_move_to_path_on_success` → `0x1431FCE00` | `reports/save_decode/ida/xref_scan/fm-xref-scan.json` |
| "`game_db.dat` 成员名没有直接引用" | **维持**：ASCII/UTF-16 双向扫描仍为 0 命中，成员派发改用 `.dat`/`.cmt` 扩展名 + 内联成员名对象 | 同上 + `function_1431e3f50.c` |

## 6. 与写回原型的关系

- `scripts/save_write.py` 的 26 字节外层头重建（保留 `@17`/`@25`、按新 TOC 重算 `@9`）与本报告的读取/写入函数**互相印证**：读侧语义（`data base = start + u64@17`、`@25` = 容器标志字节）与写侧构造顺序一致。
- 原型仍**不声称游戏接受**：L4 = 0。上面的链只能说明"容器层格式与 fm.exe 的读写代码一致"，不能说明"修改后的存档能被完整加载"——成员级一致性（`memory_pools`/`summary`/`cmt`/未定位的内部校验）仍在未知区。

## 7. b37 独立复核补充（第二轮，2026-11-16）

本节由第二条并行会话用独立路径（自建 `scripts/ida_save_chain.py`，只读打开 `ida/fm.i64`，从不保存；并行会话占用该库时曾用工作区内 2.3 GB 临时副本 `tmp_ida/fm_b37.i64`，该副本已删除且 `tmp_ida/` 已加入 `.gitignore`）复核后新增，用于**收紧 §4 断点 #2/#3**。两条都是 L3 静态证据 + L1 样本字节交叉；**L4 仍为 0**。

### 7.1 成员不是按文件名派发，而是按 `4CC tag + u16 subtype`

`sub_1418C6990`（按名打开成员的容器 API）在调用 typed-header 读取器之前，用 `sub_14196CF40` 把名字对象转换成 4CC：

```c
v12 = 1314212940;                       // 'NULL' 通配
if ( a8 == 0 )
  v12 = (unsigned int)sub_14196CF40(*a5, 0, v10, 1314212940);
sub_1418C67A0(a1, a2, v16, v12, a6);    // 成员 typed-header 读取
```

`sub_14196CF40` 的反编译否定了"名字哈希"猜测：它按长度分支，把字符**打包**成 4 字节——

- 长度 1：`(c0 << 24) | 0x202020`
- 长度 2：`(c0 << 24) | (c1 << 16) | 0x2020`
- 长度 3：`(c0 << 24) | (c1 << 16) | (c2 << 8) | 0x20`
- 长度 ≥ 4：取前 4 字节；若形如 `0x...` 则按十六进制解析，否则 `strtoll`

也就是说它是**短名→4CC 的规整化**（空格 `0x20` 补齐），不是散列。因此"二进制里找不到 `game_db.dat` 字面量"是**结构性必然**——成员选择不走全名字符串比较。

对应的读取器 `sub_1418C67A0` 只消费成员开头的 typed header（`v11 > 2` 时恰为 8 字节；`v11 <= 2` 再多读 1 字节名长并 `++a1[7]`）：

```c
read(1) -> v11; if (v11 <= 1) fail;      // 版本字节必须 > 1
read(1) -> a1+6;  obj[12] = obj[12] & ~1 | (byte6 == 0);
read(4) -> a1;                           // 4CC tag
read(2) -> a1+4;                         // u16 subtype
if (v11 <= 2) { read(1); ++a1[7]; }       // 版本 ≤2 才多读 1 字节
if (obj[16] == 0 && (a5 == 0 || subtype == a5)
    && (4CC == 1314212940 || tag == 4CC)) // 1314212940 = 0x4E554C4C = 'NULL' 通配
  payload = sub_144305670(a2, a3, a1[7], tell - a1[7]);
```

**线上字节序**是 `[v11][flag][tag 4B][subtype 2B]`，所以 **tag 落在 +2..+5**，与内存结构（`+0` tag、`+4` subtype、`+6` flag）不同序——这一点容易读错，本轮先用 `+0` 测过一次（0/1,092 命中），改到 `+2` 才与代码一致。

**L1 交叉（本工作区可复跑）**：四份样本 **4,460/4,460** 个成员解压后 `dword@+2` **精确等于 `pack4(目录里的 extension)`**：

```python
def pack4(s):                      # 与 sub_14196CF40 的分支逐一对应
    b = s.encode(); n = len(b)
    if n == 1: return (b[0] << 24) | 0x202020
    if n == 2: return (b[0] << 24) | (b[1] << 16) | 0x2020
    if n == 3: return (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | 0x20
    return int.from_bytes(b[:4], "big")
# pack4(".dat") = 0x2E646174 -> 小端落盘 = 74 61 64 2E = "tad."
# pack4(".cmt") = 0x2E636D74 -> 小端落盘 = 74 6D 63 2E = "tmc."
```

| 样本 | `dword@+2 == pack4(ext)` | tag 分布 |
|---|---|---|
| `1 1-大连人.fm` | 1,092 / 1,092 | `.dat` 1,082 / `.cmt` 10 |
| `1 1- 失业中.fm` | 1,126 / 1,126 | 同上比例 |
| `1 1- 失业中 (v02).fm` | 1,122 / 1,122 | 同上 |
| `1 1- 失业中 (v03).fm` | 1,120 / 1,120 | 同上 |

**由此对既有术语的更正**：工作区此前把成员开头的 `tad.` / `tmc.` 称作"magic"。按本轮证据，它们是**扩展名 `.dat` / `.cmt` 的 4CC（大端打包）以小端写出后的字节**，即 `"tad."` 是 `".dat"` 的反序——这也解释了为什么在 fm.exe 里对 `tad.`/`tmc.` 的 ASCII 扫描 0 命中：代码里没有这两个字面量，只有扩展名字符串 `.dat`/`.cmt`（`sub_141933340(&PerformanceCount, ".dat")` 直接可见）。

各成员 subtype 与内层格式版本一致（同一批字节的 `+6..+7`）：

| 成员 | `+0..+7` | tag | subtype | 既有报告里的同名字段 |
|---|---|---|---|---|
| `game_db.dat` | `03 01 74 61 64 2e f1 0d` | `.dat` | **3569** | "`tad.` v3569" |
| `person_db_changes.cmt` | `03 01 74 6d 63 2e f1 0d` | `.cmt` | **3569** | "`tmc.` v3569" |
| `game_info.dat` | `03 01 74 61 64 2e 2a 00` | `.dat` | 42 | "`tad.` v42" |
| `memory_pools.dat` | `03 01 74 61 64 2e 00 00` | `.dat` | 0 | "`tad.` v0" |

`v11`（首字节）在四份样本 4,460/4,460 成员上恒为 `3`，`flag`（第二字节）恒为 `1`。

**证据等级**：L3（`sub_14196CF40` / `sub_1418C67A0` / `sub_1418C6990` 反编译）+ L1（4,460 成员前缀普查，四个样本全中；可复跑 `python -I scripts/member_prefix_census.py --all-samples`）。

**明确边界（不夸大）**：`(tag, subtype)` **不是成员级唯一键**，所以它不能单独解释"选中 `game_db.dat`"：

| subtype | 成员数（大连人样本） | 例子 |
|---:|---:|---|
| 498 | 1,000 | `rgman/comp_100104.dat`、`comp_1301385.dat` … 全是 `rgman/comp_*` |
| 3569 | 3 | `game_db.dat`、`person_db_changes.cmt`、`starting_club_debt_db.cmt` |
| 42 | 1 | `game_info.dat` |
| 0 | 1 | `memory_pools.dat` |

`3569` 只是**内层格式版本**（`.dat` 与 `.cmt` 同版），不是身份。因此成员级选择必然还依赖目录路径/文件夹（`rgman/` 与根目录不同）或 `sub_1418C6990` 的其它参数。**下一跳**：追 `sub_14196CF40` 的调用方，以及 `sub_1418C6990` 的第 3/4 参数（`a4`/`a5` 含 subtype 过滤），而不是继续找文件名比较。

### 7.2 目录条目的两个 8 字节时间：Unix 秒的 .NET ticks 形式

`sub_1418BE3B0` 的 leaf 分支读三个量后读两个 8 字节，并做：

```c
if ( *(_DWORD *)(v33 + 16) == 0 )
  a1[8] = 1000 * v93 + 62135596800000LL;
```

`62,135,596,800,000 ms` 正是 0001-01-01 到 1970-01-01 的偏移，因此 `1000*v + 该常数` 就是 **Unix 秒 → .NET ticks 毫秒**。L1 交叉：四份样本 8,920 个时间值中只有 34 个不同值，按此公式换算落在 `2026-04-29 13:21:42` … `2026-11-13 13:59:57`，与样本落盘时间吻合；`0xFFFFFFFF00000000` 一类哨兵值因 `status != 0` 不换算。

同函数 `a1[5] += *(_QWORD *)(a1[2] + 72LL)` 证明**条目 offset 相对 data base**（容器对象 `+72` 处即 data base），与 `SAVE_FORMAT.md` 的"offset 相对 data base"一致。

**证据等级**：L3（反编译）+ L1（34 个值换算与落盘时间吻合）。**未证**：两个时间的语义差异（可能 modified/created），本轮无对照实验。

### 7.3 本轮证伪/保留

| 项 | 结果 |
|---|---|
| 我的假设"`sub_14196CF40` 是名字哈希" | **自我证伪**：反编译显示是 4CC 规整化（补空格 / `strtoll`），非散列 |
| 我的假设"4CC tag 值就是 `tad.`/`tmc.` 的 ASCII" | **自我证伪**：`pack4("tad.")=0x7461642E` ≠ 观测值 `0x2E646174`，反向才对上——4CC 键是**扩展名** `.dat`/`.cmt`，4,460/4,460 成员验证通过 |
| 我的第一版探针"dword@+0 == pack4(ext)" | **0/1,092 命中**，据此定位线上字段顺序是 `[ver][flag][tag@+2]`，修正后 4,460/4,460 命中 |
| save 侧 `game_db.dat` 内联国籍昵称表是否比安装库更规整 | **否**：row 0 = `(ordinal 0, len 11, "Les Fennecs")` 正常，row 1 立即不连续 → 独立复现 `EXTRA_TABLES.md` §5 的"槽位内字符串记录、行边界未解" |


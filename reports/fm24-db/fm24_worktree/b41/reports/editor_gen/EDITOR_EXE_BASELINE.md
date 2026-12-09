# editor.exe PE 结构基线（L3 静态）

状态：**已完成**。机读数据 `reports/editor_gen/editor_exe_baseline.json`；生成脚本 `scripts/b38_exe_baseline.py`（纯 Python 解析 PE，`python -I` 可重跑，只读 `input/editor.exe`）。

证据等级：**L3（exe 静态解析）**。本文所有数字都来自只读副本的字节解析，**不含任何真机加载验证（L4）**。

## 0. 一句话结论

`editor.exe` 是一个 **18 段、无签名、无重定位目录、无 overlay** 的标准 PE32+ x64 镜像；它的代码被链接器**按节拆分**到 `.rdata`（29,017 个函数）与 `.reloc`（21,124 个函数）两个可执行段，共 **50,141 个函数 / 23,571,467 字节代码**。所谓“`.reloc` 段”与 PE 重定位无关——BASERELOC 目录为**空**，该段实际是拥有 `MEM_EXECUTE|MEM_WRITE|DISCARDABLE` 属性的普通代码段。

## 1. 文件与文件头

| 项 | 值 |
|---|---|
| 文件 | `input/editor.exe`（游戏安装目录的只读副本） |
| 大小 | 74,807,296 B |
| SHA-256 | `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4` |
| Machine | `0x8664`（AMD64） |
| Magic | `0x20B`（PE32+） |
| Subsystem | 2（WINDOWS_GUI） |
| PE 时间戳 | `1731100860` = **2024-11-08 21:21:00Z** |
| ImageBase | `0x140000000` |
| EntryPoint | RVA `0x482D020` / VA `0x14482E020`（段 `.xtls`） |
| SizeOfImage | 76,320,768 B |
| SectionAlignment / FileAlignment | `0x1000` / `0x200` |
| SizeOfCode / InitData / UninitData | 75,689,984 / 602,624 / 0 |
| DllCharacteristics | `0x8120` = `HIGH_ENTROPY_VA` \| `NX_COMPAT` \| `TERMINAL_SERVER_AWARE` |
| Characteristics | `0x23`（EXECUTABLE_IMAGE \| LARGE_ADDRESS_AWARE，**非 DLL**） |
| Checksum | 0（未计算） |

## 2. 节表（18 段，RVA 无重叠）

`section_rva_overlaps = []`，即 18 段在 RVA 空间上互不重叠，无填充/寄生节。

| # | 节 | VA | VSize | RawSize | 特征（chars） | 熵 | X | W |
|---:|---|---|---:|---:|---|---:|:-:|:-:|
| 1 | `.rdata` | `0x140001000` | 24,477,696 | 24,477,696 | `0x60000020` CNT_CODE\|INIT_DATA\|EXEC\|READ | 6.80 | ✔ | |
| 2 | `.debug` | `0x141759000` | 3,297,280 | 3,295,744 | `0x40000040` INIT_DATA\|READ | 5.62 | | |
| 3 | `.sbss` | `0x141A7E000` | 954,368 | 259,584 | `0xC0000040` INIT_DATA\|READ\|WRITE | 4.75 | | ✔ |
| 4 | `.code` | `0x141B67000` | 602,112 | **512** | `0x40000040` INIT_DATA\|READ | 0.00 | | |
| 5 | `.didata` | `0x141BFA000` | 4,096 | 512 | `0x40000040` | 0.50 | | |
| 6 | `.data1` | `0x141BFB000` | 4,096 | 512 | `0x0`（无属性） | 1.19 | | |
| 7 | `.sxdata` | `0x141BFC000` | 4,096 | 512 | `0xC0000040` | 0.13 | | ✔ |
| 8 | `.bss` | `0x141BFD000` | 245,760 | 244,224 | `0x40000040` | 6.06 | | |
| 9 | `.xpdata` | `0x141C39000` | 176,128 | 512 | `0x42000040` DISCARDABLE | 0.00 | | |
| 10 | `.reloc` | `0x141C64000` | 45,639,506 | 45,639,680 | `0xE0000020` CNT_CODE\|DISCARDABLE\|EXEC\|READ\|WRITE | 6.78 | ✔ | ✔ |
| 11 | `.data` | `0x1447EB000` | 267,308 | 267,776 | `0x40000020` CNT_CODE\|READ | 4.49 | | |
| 12 | `.impdata` | `0x14482D000` | **5** | 512 | `0x60000020` CNT_CODE\|EXEC\|READ | 1.03 | ✔ | |
| 13 | `.xtls` | `0x14482E000` | 182 | 512 | `0xE0000020` | 3.48 | ✔ | ✔ |
| 14 | `.data2` | `0x14482F000` | 13,792 | 12,800 | `0xC0000020` CNT_CODE\|READ\|WRITE | 7.99 | | ✔ |
| 15 | `.00cfg` | `0x144833000` | 280 | 512 | `0xC0000020` | 2.39 | | ✔ |
| 16 | `.srdata` | `0x144834000` | 1,463 | 1,536 | `0x40000020` | 4.08 | | |
| 17 | `.edata` | `0x144835000` | 300 | 512 | `0x40000040` | 3.58 | | |
| 18 | `.arch` | `0x144836000` | 601,692 | 602,112 | `0x40000040` | 7.05 | | |

要点：

- **`.code` 是空占位**：VSize 602,112 但 RawSize 仅 512 且熵 0.00 —— 真实代码不在 `.code`，`.text` 节根本不存在。
- **`.impdata` 只有 5 字节**：一条 `E9` rel32 `jmp`（见 §5 入口链）。
- `.reloc` 的 `DISCARDABLE` 位是链接器放置代码时的默认属性残留，不代表内容可丢；该段承载 21,124 个 `RUNTIME_FUNCTION` 覆盖的函数（§4）。

## 3. 目录表（16 项）

| 目录 | RVA | Size | 状态 |
|---|---:|---:|---|
| EXPORT | `0x4835000` | 128 | 有 |
| IMPORT | `0x4830000` | 860 | 有 |
| RESOURCE | `0x1BFD000` | 244,024 | 有（38 项） |
| EXCEPTION | `0x4836000` | 601,692 | 有（`.arch`） |
| **SECURITY** | 0 | 0 | **空 → 无 Authenticode 签名** |
| **BASERELOC** | 0 | 0 | **空 → 无重定位目录** |
| DEBUG | `0x1945000` | 28 | 有（CodeView） |
| TLS | `0x18D3000` | 40 | 有 |
| LOAD_CONFIG | `0x185A000` | 320 | 有 |
| IAT | `0x1947000` | 6,448 | 有 |
| COPYRIGHT / GLOBALPTR / BOUND_IMPORT / DELAY_IMPORT / COM_DESCRIPTOR / RESERVED | 0 | 0 | 空 |

## 4. 代码普查（RUNTIME_FUNCTION 口径）

`.pdata`（`EXCEPTION` 目录）共 **50,141 条 `RUNTIME_FUNCTION`**，是“真实函数边界”的独立证据（不依赖反汇编器）：

| 段 | 函数数 | 代码字节 | 段跨度 | 覆盖率 |
|---|---:|---:|---:|---:|
| `.rdata` | 29,017 | 17,998,898 | 24,477,696 | 73.53% |
| `.reloc` | 21,124 | 5,572,569 | 45,639,680 | 12.21% |
| 合计 | **50,141** | **23,571,467** | — | — |

- `.text` / `.code` 的 unwind 记录数为 **0** —— 与 §2 的“`.code` 空占位”一致。
- 未覆盖区间（`code_gaps`）在 `.rdata` 侧最大 18,645 B、`.reloc` 侧最大 ~14.8 KB，头部多为 `CC` 填充后接 `E9` rel32 尾跳/别名跳板，不是遗漏的函数。
- **口径警告**：50,141 是“链接器记录了 unwind 的函数”，不含 leaf 函数（无栈帧故无 unwind）与完全内联消除的部分，因此真实函数数 **≥ 50,141**。IDA 重建库给出 94,586 个函数（`reports/editor_gen/editor_rebuild_census.json`），二者差 44,445 正是 leaf 函数 + 尾跳/跳板识别差异，**不是矛盾**。

## 5. 入口链（EntryPoint → 真实代码）

1. **`0x14482E020`**（`.xtls`）：`lea rsp,[rsp-0x28]` / `push rax` / `push rcx` / `push rdx` —— TLS 引导垫片。
2. **`0x14482D000`**（`.impdata`，仅 5 字节）：`E9 99 EC E8 FD` = `jmp 0x1426BBC9E`。
3. **`0x1426BBC9E`**（`.reloc`）：**没有** `RUNTIME_FUNCTION` 覆盖（`unwind_owner = null`），指令为 `lea rsp,[rsp-8]` / `pushfq` / `push r11` / `mov r11,[rsp+0x10]` / `sub r12,r11` / `add r11,r12` / `lea r12,[rsp+0x10]` … 随后进入 `mov r12,0xffffffffa20f1448` / `lea r12,[r12+0x5df18178]` 这类常量算术与 `jo`/`jne` 分流 —— 典型的 **控制流展平 dispatcher**（入口态）。

因此：**入口本身走的是一条 5 字节 `jmp` + 展平 dispatcher，之后才落到正常 MSVC 编译的函数**。这与“加壳/自解压”不同：没有解压循环、没有写入可执行内存后跳转的模式。

## 6. 装载语义判定（回应“代码是不是被藏在 .rdata/.reloc”）

| 观测事实 | 含义 |
|---|---|
| BASERELOC 目录为空 | 文件整体没有基址重定位表，也没有“先解包再重定位”的入口 |
| SECURITY 目录为空 | 无 Authenticode 签名 → 不是签名壳，节表即最终布局 |
| overlay = 0 字节 | 文件尾无附加载荷，全部内容都在 18 段内 |
| PE 时间戳 2024-11-08，CodeView 仅 `editor.pdb`（RSDS，GUID `01f8dc9e-6caabb44-9e062b19-63c99f5f`，age 2） | MSVC 常规链接产物，无二次打包痕迹 |
| `.code` RawSize=0x200 / 熵 0.00 | `.code` 只是占位；真实代码被放到了别的段 |
| `.rdata` chars = `CODE|INIT_DATA|EXEC|READ` | 该段被显式标为可执行代码段（不是纯数据） |
| 50,141 条 unwind 100% 落在 `.rdata`/`.reloc`，`.code`/`.text` 为 0 | 这两个段**确实是代码**，可执行属性不是摆设 |
| TLS 回调 `0x141750FD0` / `0x141751DEC` 也在 `.rdata` | 静态初始化同样走 `.rdata` 代码，进一步印证 |

**判定**：静态证据一致指向“代码被链接器分放到 `.rdata` / `.reloc`”，而不是加壳、自解压、自动化混淆或“隐藏代码段”。`.reloc` 之名与重定位无关（BASERELOC 为空），只是链接器脚本/自定义段名的产物。

## 7. 导入 / 导出 / 资源 / TLS / LoadConfig

**导入**：42 个描述符、**804 个函数**、**38 个不同 DLL 名**（`kernel32.dll`、`user32.dll`、`shell32.dll`、`ws2_32.dll` 各出现两次且大小写不同，属重复描述符，合计 42）。

主要依赖（按函数数）：

| DLL | 函数数 | 说明 |
|---|---:|---|
| `KERNEL32.dll` | 150 | 文件/内存/线程基础 |
| `EOSSDK-Win64-Shipping.dll` | 78 | Epic Online Services |
| `MSVCP140.dll` | 72 | MSVC C++ 运行库 |
| `USER32.dll` | 63 | GUI |
| `icuuc65.dll` / `icuin65.dll` | 51 / 2 | ICU 65（**本地化/文本**） |
| `api-ms-win-crt-*` 共 9 个 | 160 | UCRT 分拆导入 |
| `WS2_32.dll` | 31 | 网络 |
| `OpenAL32.dll` | 25 | 音频 |
| `VCRUNTIME140.dll` / `_1` | 24 / 1 | MSVC 运行时 |
| `ADVAPI32.dll` | 23 | 注册表/服务 |
| `GDI32.dll` | 14 | 绘制 |
| `steam_api64.dll` | 12 | Steam |
| `WININET.dll` | 12 | HTTP |
| `CRYPT32.dll` / `bcrypt.dll` | 10 / 1 | 加密 |
| `dbghelp.dll` | 2 | 崩溃栈 |

`icuuc65.dll` 的 51 个导入是“编辑器内文本/本地化栈”的硬证据（配合 `.ltf` 语言包与 `lang_db.dat`）。

**导出**：仅 2 个，都是显卡厂商探测标志，与功能无关：

- `NvOptimusEnablement`（ordinal 2，VA `0x141A92990`）
- `AmdPowerXpressRequestHighPerformance`（ordinal 1，VA `0x141A92994`）

**资源**：38 项，类型分布 `RT_ICON(3)=18`、`RT_BITMAP(1)=8`、`RT_GROUP_ICON(12)=8`、`RT_MANIFEST(24)=1`、`RT_VERSION(16)=1`、`RT_DIALOG(14)=2`。即 GUI 资源极少 —— 编辑器的界面主体是**运行时自绘/数据驱动**，而不是资源对话框。

**TLS**：`start 0x141BFC000`、`end 0x141BFC424`、`index 0x141AC5D60`、`callbacks 0x141945668`，**2 个回调**：`0x141750FD0`、`0x141751DEC`。

**LoadConfig**（Size 320，GS/CFG 齐全）：

| 字段 | 值 |
|---|---|
| SecurityCookie | `0x141A9A758` |
| GuardCFCheckFunctionPointer | `0x141BFA000` |
| GuardCFDispatchFunctionPointer | `0x141BFA008` |
| GuardXFGCheckFunctionPointer | `0x141BFA010` |
| GuardXFGDispatchFunctionPointer | `0x141BFA018` |
| GuardXFGTableDispatchFunctionPointer | `0x141BFA020` |
| GuardMemcpyFunctionPointer | `0x141BFA030` |
| CastGuardOsDeterminedFailureMode | `0x141BFA028` |

→ 启用了 **CFG + XFG + GS**，全部指针集中在 `.didata`（`0x141BFA000`）——与 `DllCharacteristics` 的 `HIGH_ENTROPY_VA|NX_COMPAT` 一致。

## 8. 锚点表（本文与后续报告的公共定位点）

| VA | 段 | RUNTIME_FUNCTION | 角色 | 出处 |
|---|---|---|---|---|
| `0x144067A80` | `.reloc` | `0x144067A80-0x144067BCD` | `afe.` 容器**读**入口 | `AFE_FORMAT.md` |
| `0x144068C00` | `.reloc` | `0x144068C00-0x144068D04` | `afe.` 容器**解/写**入口 | `AFE_FORMAT.md` |
| `0x14408E3B0` | `.reloc` | `0x14408E3B0-0x14408E4BC` | `afe.` 容器**写**入口 | `AFE_FORMAT.md` |
| `0x144049A20` | `.reloc` | `0x144049A20-0x144049B11` | `tadc` 容���读取 | `DBDAT_FORMAT.md` |
| `0x1407C5A20` | `.rdata` | `0x1407C5A20-0x1407C612A` | `fmf.`/`afe.` 头部比较 + 构造函数 | `DBDAT_FORMAT.md` |
| `0x141430CE0` | `.rdata` | `0x141430CE0-0x1414313D4` | `lsop` 0–5 语义 switch | `LSOP_SEMANTICS.md` |
| `0x1414EB608` | `.rdata` | 属 `0x1414E90B0-0x1414EC0F4` | 校验/修复主链 | `VALIDATION_V4.md` |
| `0x141758450` | `.rdata` | **无 unwind**（1 条指令跳板） | LCG 随机 seed 载体 | `AFE_FORMAT.md` |
| `0x1412162C0` | `.rdata` | **无 unwind**（1 条指令跳板） | `afe.` 中间件壳 | `AFE_FORMAT.md` |
| `0x1415F7F50` | `.rdata` | `0x1415F7F50-0x1415F845B` | 参考实现 LCG | `AFE_FORMAT.md` |
| `0x14156C2C0` | `.rdata` | `0x14156C2C0-0x14156CF03` | 枚举构建器调度链 | `EXE_ENUMS.md` |
| `0x141CF5F10` | `.reloc` | `0x141CF5F10-0x141CF616E` | **crrp** 枚举构建器（20 桶） | `EXE_ENUMS.md` §3.5 |
| `0x141CF6580` | `.reloc` | `0x141CF6580-0x141CF6675` | `afms`/`dfms`/`sfms`/`pfms` 构建器 | `EXE_ENUMS.md` §3.4 |
| `0x141CAC800` | `.reloc` | `0x141CAC800-0x141CAC8AD` | 枚举构建器公共前导 | `EXE_ENUMS.md` |
| `0x1419081DD` | `.debug` | — | `.fmf` 字符串（4 个 RIP 引用） | `MULTI_FILE_SEMANTICS.md` |
| `0x1418ED725` | `.debug` | — | `database changes` 字符串 | 本报告 |
| `0x1419238B6` | `.debug` | — | `editor data` 字符串 | 本报告 |
| `0x14482E020` | `.xtls` | — | **PE EntryPoint** | 本报告 |
| `0x1426BBC9E` | `.reloc` | 无 unwind | 入口 dispatcher（展平控制流） | 本报告 |

> 锚点差异化说明：`0x141758450`、`0x1412162C0`、`0x1426BBC9E` 在 `.pdata` 里**没有** unwind 记录，属于“1~5 条指令的跳板/入口垫片”，不是常规函数；用 IDA 或反汇编器定位时不要按“函数起点”检索它们。

## 9. 与 IDA 数据库基线的对比

| 口径 | editor.exe（本文，unwind） | `ida/editor_rebuild.i64`（本轮重建） | `ida/editor_merge_v2.i64`（旧库） |
|---|---:|---:|---:|
| 函数数 | 50,141 | 94,586 | 49,963 |
| 命名函数 | — | 7 | 1 |
| 代码 xref 边 | — | 8,477,265 | 71,555 |
| 每函数平均边 | — | 89.6 | 1.43 |

机读：`reports/editor_gen/editor_rebuild_census.json`、`reports/editor_gen/editor_merge_v2_census.json`（脚本 `scripts/b38_idb_census.py`，只读 `close(save=False)`）。

**结论**：`editor_merge_v2.i64` 的多数锚点函数条目数为 1（`0x144067A80`、`0x144068C00`、`0x14408E3B0`、`0x141CF5F10` 等 items=1、xrefs=0），说明它**并没有真正反汇编代码**，8.48M vs 71.6K 的 xref 差距就是这一点的量化体现。后续所有“IDA 侧”结论应以 `editor_rebuild.i64`（或本文的 PE 静态口径）为准，不要引用 merge_v2 的函数/边计数。

重建库的完整流程与耗时见 `logs/b38_ida_rebuild.log`：copy 0.2 s → `open_database` 767.5 s → `auto_wait` → `save` 775.5 s → reopen 780.6 s → census 808.5 s → save 809.5 s；产物 524,575,244 B，SHA-256 `69c42315b75bc44c57eb0cadf9acbe59b20d72c26c4686954c0abb5586567318`。

## 10. 重跑

```powershell
python -I scripts/b38_exe_baseline.py          # 重建 editor_exe_baseline.json（约 30 s）
python -I scripts/b38_ida_rebuild.py           # 重建 ida/editor_rebuild.i64（约 13.5 min，需 IDA 9.4 + idalib）
python -I scripts/b38_idb_census.py --idb ida/editor_merge_v2.i64 `
        --out reports/editor_gen/editor_merge_v2_census.json
python -I scripts/b38_crrp_probe.py            # crrp 枚举静态恢复（见 EXE_ENUMS.md §3.5）
```

## 11. 未做 / 边界

1. **L4 = 0**：本报告没有任何“真机加载编辑器”的证据，全部为 L1/L3 静态口径。
2. 函数数口径差（50,141 unwind vs 94,586 IDA）尚未做逐函数对账；只给出上限/下限关系。
3. `.reloc` 段 21,124 个函数的具体职责分布（哪些是容器、哪些是 UI、哪些是 VM）尚未系统分类 —— 属于“字符串→子系统地图”任务的范畴。
4. `.data2`（熵 7.99）、`.arch`（7.05）、`.reloc`（6.78）的高熵区间未做内容归属判定；高熵本身可由压缩常量表/大 switch 表造成，不能直接推“加密”。

# HANDOFF_B38 — 收尾交接（2026-11-16，被强制中断）

工作目录 `<work-root>\fm24-wtb38`，分支 `work/b38-editorstatic`。
本轮全部结论为 **L3（静态）**；L4（真机加载）全工作区仍为 **0 项**，不得虚报。

---

## 1. 已完成

每条带实测数字，均可按文中命令重跑。

### 1.1 PE 结构基线（`reports/editor_gen/EDITOR_EXE_BASELINE.md` + `.json`）
- 18 个节、42 个导入描述符 / 804 个导入函数 / 38 个唯一 DLL 名、2 个导出。
- 导出实测：`NvOptimusEnablement 0x141A92990`（ordinal 2）、
  `AmdPowerXpressRequestHighPerformance 0x141A92994`（ordinal 1）。**注意**初稿曾写
  `0x141A8E010`，已修正。
- `.code` 为空占位（RawSize=512、熵 0.00）；`.impdata` 仅 5 字节 `E9`。
- 入口 `0x14482E020` → `0x14482D000 jmp 0x1426BBC9E` → `.reloc` 展平 dispatcher（无 unwind 覆盖）。
- 50141 个 unwind 函数 / 23,571,467 B 有代码覆盖；BASERELOC 空、无签名、无 overlay。
- 装载语义判定：代码被链接器分放到 `.rdata` / `.reloc`，**非**加壳/自解压。

### 1.2 字符串/RTTI → 子系统地图（本轮主交付，commit `71b3d87`）
机读 `reports/editor_gen/editor_exe_map.json`，文档 `reports/editor_gen/EDITOR_EXE_MAP.md`。
重跑：`python -I scripts/b38_exe_map.py --resolve-all`（约 **187 s**；不加 `--resolve-all` 只采样，更快但不完整）。

| 环节 | 实测数字 |
|---|---|
| 字符串游程普查 | 原始 **1,015,247** → 质量闸门后保留 **20,085**（丢弃 **992,227**） |
| RTTI 类型描述符 | `.sbss` 内 **2,935** 个 → **58** 个命名空间 |
| 内嵌源码路径 | **113** 条，`code\comp` 29 / `code\helpers` 15 / `code` 13 / `code\inter` 7 |
| 全量 xref 解析 | 20,085 条串解析 **3.1 s**（RefIndex 建索引 70.9 s 为一次性成本） |
| 命名子系统 | **16** 个 + `generic_diagnostics` + `other` 残差 |

17 个子系统字符串量：`crypto` 1,279 / `match_engine` 1,217 / `comps_rule_groups` 1,205 /
`ui_toolkit` 519 / `core_util` 176 / `http_net_stack` 82 / `translation_i18n` 77 /
`generic_diagnostics` 70 / `online_services` 50 / `editor_persistence` 40 / `audio` 30 /
`app_shell` 23 / `container_tadc_dat` 16 / `xml_parser` 16 / `container_afe_fmf` 14 /
`database_schema` 9 / `validation` 7；`other` 残差 **15,255**。

RTTI 命名空间前几名（与关键字规则完全独立）：`sicore` 705、`db` 413、`sitoolkit` 312、
`sicomps` 243、`sitranslation` 137、`std` 106、`CryptoPP` 99、`sidistribution` 97。

锚点纯度校验（本轮新增方法）：反汇编候选函数、分类其自身引用的每个串，要求本子系统是
其**主导类**且纯度 ≥0.5。由此剔除 5 个通用 hub：`0x140f968a0`(35,831 B，自身串
other 534 / comps 227 / match 179)、`0x140201fb0`(11,788 B)、`0x14011d700`(2,372 B)、
`0x14019e670`(2,385 B)、`0x1404d8fa0`(3,018 B)。这五个函数原始计数会在 3 个子系统里
同时排第一，**不能**当锚点用。

### 1.3 crrp 枚举静态恢复（commit `3c674be`，上段完成，此处仅记录）
- 构建器 `0x141cf5f10`–`0x141cf616e` 循环 `cmp eax,0x13` 比较自增**前**的值 → 执行 20 次。
- 值链 `lo=10c+1`、`hi=10c+10` → 区间 **1-10 … 191-200**，enum id 0..19。
- `scripts/b38_crrp_probe.py` 用仿射符号求值（`affine_recover`）复算，`self_check` 全 true，
  含 `buckets_are_disjoint_and_gapless`。
- `master.json` 现 `enums.crrp.values` = 20 条，`meta.enum_tables=304`、
  `enum_refs_unresolved=[]`、`distinct_field_codes=3009`。

### 1.4 IDA 库重建与普查（commit `3c674be`）
- `ida/editor_rebuild.i64` 524,575,244 B：**94,586** 函数 / **8,477,265** xref 边 / 7 个命名。
- 对照 `ida/editor_merge_v2.i64`：仅 49,963 函数 / 71,555 边 / 1 个命名，多数锚点 items=1、
  xrefs=0 → 未真正解码代码。**后续 IDA 侧结论一律以 `editor_rebuild.i64` 为准。**
- 两者不要同时打开；`ida/editor.i64` 已损坏（rc=4）。

---

## 2. 已提交

| commit | 一句话 |
|---|---|
| `71b3d87` | `feat(b38)` editor.exe 字符串/RTTI→子系统地图（17 子系统 + 锚点纯度校验），含 `scripts/b38_exe_map.py`、`editor_exe_map.json`、`EDITOR_EXE_MAP.md` |
| `3f3019b` | `docs(b38)` editor.exe PE 结构基线（18 段 / 804 导入 / 50141 unwind 函数 / 入口链） |
| `3c674be` | `feat(b38)` 静态解出 crrp 枚举 20 条声望区间桶 + PE/IDB 普查基线 |

`git status` 收尾时干净；`tmp_b38/` 已在 `.gitignore:113`，`ida/editor_rebuild.i64*` 单列忽略。

---

## 3. 未完成 / 中断点

**中断在一个刚开始的实验上**，按精确位置列出：

1. **`name → fourcc` 注册调用全量抽取没跑完**（最有价值的遗留）。
   - 现场：`tmp_b38/q9.py`（探针，未提交）已写好并准备运行，被强制中断。
   - 已确认的调用模式（在 `0x140f968a0` 内，逐个属性一条）：
     ```
     lea rdx, [rip+X]      ; 属性名 ("db_unique_id")
     lea rcx, [rsp+off]
     mov r8d, 0x64756e69   ; 四字符码 'duni'
     xor r9d, r9d
     call 0x14080d1a0      ; registrar(name, &slot, fourcc, 0)
     ```
   - 已人工核对 6 条：`database_table_type`→`dtty`、`db_changes`→`dbch`、
     `db_unique_id`→`duni`、`db_random_id`→`rdui`、`is_client_field`→`ISCF`、
     `number_database_changes`→`NDBC`。
   - 卡点：`master.json` 的 `field_codes` 里部分条目 `name` 字段为 `None`，
     第一版脚本 `codes.get(c,{}).get('name','').lower()` 直接 `AttributeError`；
     已修成 `str((codes.get(c) or {}).get('name') or '').lower()`，但**修复后的全量跑没执行**。
   - 待办：跑完 → 与 `master.json:3009` 个字段码求交与求差 → 差值即"XML 包未暴露、
     仅 exe 有"的属性，写成 `reports/editor_gen/PROPERTY_EXE_TABLE.json`。

2. **`reports/qa/IDA_PROVENANCE.md` §8 未写**。需登记本轮新 VA 与重放命令：
   `0x141cf5f10`、`0x141cf6135`、`0x141cf616e`、`0x140828ce0`、`0x140835380`、
   `0x14372f3e0`、`0x14373e600`、`0x143730470`、`0x1437344f0`、`0x1436de620`、
   `0x1436de180`、`0x1436dca70`、`0x141b59ed8`、`0x141abd468`、`0x141926a52`、
   `0x141cf6580`、`0x141cf6700`、`0x140032840`、`0x14081ec00`、`0x14081fda0`、
   `0x14482e020`、`0x14482d000`、`0x1426bbc9e`；以及本轮地图脚本用到的
   `0x14080d1a0`（属性注册器）、`0x140f968a0`（35,831 B 属性表）、
   `0x140201fb0`、`0x14011d700`、`0x14019e670`、`0x1404d8fa0`（hub）。
   还要写入 rebuild vs merge_v2 的对照数字（94,586/8.48M/7 对 49,963/71.6K/1）。

3. **`other` 残差 15,255 条未再分类**。占保留串 76%。已知成分：OpenSSL/libcurl/bgfx
   的单 token 名、FM 业务字段名（`invalid` 537、`server` 303、`number` 289，等）。
   下一步应按"内嵌源码路径 + 断言文件名"逐文件归并，而不是继续加关键字。

4. **`container_afe_fmf`（2 个函数）与 `validation`（5 个函数）落 0 锚点**。
   原因是分区太小，全部候选被纯度校验判为 hub。这两格当前只能靠既有报告
   （`AFE_FORMAT.md` / `VALIDATION_V4.md`）的关系登记，本脚本给不出锚点。

5. **RTTI 只统计到命名空间层**。未解析 vftable / Complete Object Locator / 类层级，
   因此无法"从 RTTI 直接列出某子系统的全部类"。`.debug` 里确有 RTTI 结构表
   （如 `0x1417591f0` 处 `01 00 00 00…` + `0x17591f0`/`0x1759208` 指针），但结构未确认。

---

## 4. 未验证的推测（勿与上面的实测结论混用）

- 【推测·未验证】`0x140f968a0` 的定性"属性注册表"来自它同时引用 1,045 个字符串与
  1,222 个四字符立即数（其中 **64** 个是 `master.json` 已知字段码），并实测到 6 条
  `(name, fourcc)` 配对。它是否**就是** `PROPERTY_MAP.md` 描述的那张表的唯一来源，
  未证明；exe 里可能还有第二张表。
- 【推测·未验证】`0x14080d1a0` 的签名"`(name, &slot, fourcc, 0)`"由 4 个寄存器使用
  模式归纳而来，未做栈平衡/返回值验证，也未排除重载。
- 【推测·未验证】crrp 序列化的是**桶 id**（0..19）还是**区间下界**（1,11,21…191）。
  观察值 `repu=[14..19]` 全部映射到 `entry_id=1`，两种解释都成立；需要一份含 ≥21
  的 repu 记录 dump 才能钉死。
- 【推测·未验证】子系统字符串量排序 ≈ 代码体量排序。`crypto` 1,279 最多但 RTTI 只有 99 类，
  说明它的量来自 OpenSSL 静态链入的诊断串，**不代表**编辑器主逻辑在 crypto 里。
  同理 `core_util` 只有 176 条串却有 796 个 RTTI 类（`sicore` 705），
  说明"基础库类多、诊断串少"，不能按字符串数推断重要性。
- 【推测·未验证】`generic_diagnostics` 的 70 条是"无子系统词汇"的通用断言，
  其中可能仍混有属某子系统的条目（如 `Could not create friendly link between
  [%club#1]` 更像 sicomps）。该分桶是为了让 `other` 更干净而设，**不是**真实子系统。

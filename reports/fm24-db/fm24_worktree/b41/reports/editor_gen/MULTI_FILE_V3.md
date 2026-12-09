# FM24 多档案合并 v3：枚举 → 决策 → 合并（b39）

前两期：`reports/MULTI_FILE_SEMANTICS.md`、`reports/MULTI_FILE_SEMANTICS_V2.md`（结论保留，本文件只补 exe 侧锚点）。
等级：**L3（静态）**。**无 L4**。本文件的每个 VA 都可用 `scripts/editor_b39_dump.py` 重放。

## 0. 一句话

`.dbc` 请求确实落入一个用 `FindFirstFileExW`/`FindNextFileW` 逐项处理的文件提供层；
"多档案是否合并成一张视图"在 exe 静态材料里**仍未证实**，本轮只把枚举与容器判定两侧的锚点补全。

## 1. 枚举链（editor.exe，全部为本仓新证）

| 角色 | VA | 尺寸 | 证据 |
|---|---|---|---|
| 目录枚举实现 | `sub_1415FF460` | 797 行 / 52 个 `call` | `0x1415ffb64` → IAT `0x141947438`（`FindFirstFileExW`）；`0x1415ffbff` → IAT `0x141947448`（`FindNextFileW`）；另 `InterlockedPopEntrySList` @ `0x14160002a`、`FindClose` @ `0x14160015f`、`GetLastError` @ `0x141600169` |
| 同上：门控与清理 | 同上 | — | `0x1415ffa1d` 设 `0x141abd470 = 0x141b59a68`；`0x1415ffac0` 依次 `0x141750e08` / `0x1407e3e70` / `0x141751048` |
| 同上：表登记 | 同上 | — | `0x1415ff946`、`0x1416000b8` 两处 `lea rax -> 0x1418c8b88`（函数指针表） |
| 表项 | `0x1418c8c60` | 数据 | 位于 `0x1418c8b88 + 0x78`，存放 `0x1415ff460`；表被 `sub_1415fd060`、`sub_1415ff460`、`0x14465d7d0`、`0x1446630d0`、`0x144663570` 引用 |
| 无直接 E8 调用者 | — | — | 全 PE E8 扫描 `0x1415ff460` 命中 **0** 处，说明它只经函数指针表被调用 |

**边界**：`FindFirstFileExW` 不承诺顺序；该函数内**未见** `qsort` / `CompareFileTime`。
另有按 16 字节键迭代的有序树（v2 的 `sub_140FF3650` / `sub_140FF5510` / 比较器 `0x1419841B0`），
但键 → 档案文件名的映射经过 VM thunk（`0x141983F80` → `jmp 0x151469FD0`），**未恢复**。

## 2. 容器类型判定（`.fmf` vs `.afe`）

| VA | 尺寸 | 判定点 |
|---|---|---|
| `sub_1407C5A20` | 1,802 B / 459 指令 | `0x1407c5b26` `cmp eax,0x2e666d66`（".fmf"）、`0x1407c5b2d` `cmp eax,0x2e656661`（".afe"）；命中且 `byte [rbp-0xa]==2` 且 `[rbp-0xc]-7 ∈ {0,1}` 才继续；`0x1407c5ece` `cmp dword [rbp-0x10],0x2e656661` → `sete byte [rax+0x5b]`（即 `is_afe` 标志，结构体字段 `+0x5b`）；`+0x58` 存 16-bit，`+0x40`/`+0x48`/`+0x50` 存偏移三元组 |
| `sub_1407C7270` | 1,069 B / 281 指令 | `0x1407c72cd` `mov eax,0x2e656661`、`0x1407c72d2` `mov edx,0x2e666d66`（同为立即数形式，无 rip 相对引用） |

调用者（E8 扫描）：`sub_1407C5A20` **14 处**（`0x14000ff38`、`0x140095b73`、`0x1407c58f3`、`0x1407c7850`、`0x1407c7a7f`、
`0x14088f281`、`0x14088fa0b`、`0x1408914ae`、…）；`sub_1407C7270` **3 处**（`0x14009793b`、`0x1407c712a`、`0x142b073c9`）。
`sub_140234290`（`.fmf` 容器相关，2,176 B / 528 指令）E8 调用者 **0** 处。

> 与磁盘事实对齐：36 条 `.fmf` 里 34 条是 `fmf.` 容器、2 条（`game/ads.fmf`、`Stadium improvements.fmf`）是 `afe.` 容器
> （见 `reports/editor_gen/EDITOR_RESOURCES_FULL.md` §2）。上面的判定函数解释了 exe 为何要区分两种后缀签名，
> 但**未追到**哪条资源加载路径调用它们。

## 3. `editor data` 虚拟路径

`0x1419238B6`（"editor data"）在 `sub_1401336B0`（6,403 B / 1,314 指令）的 `0x1401343c3` 处以 `lea rdx` 引用；
该函数同时持有 21 个资源类型字符串（`skins`/`graphics`/`challenges`/`editor data`/`views`/`filters`/`tactics`/
`player instructions`/`schedules`/`shortlists`/`match plans`/`exported teams`/`db setups`/`custom pools`/`set pieces`/
`languages`/`quick starts`/`game_setup`/`versus comp rules`/`tactical_styles`/`custom_players`）与对应槽位，
逐条调 `0x140809850` / `0x140310db0` / `0x14080b890`。这说明 "editor data" 是**资源类型枚举中的一项**，
不是多档案合并开关。

## 4. 决策与合并（数据侧结论不变）

- 0.3.2 的 53 组重复外层键全部有结构分类（`Ssds` 32 / `COPY` 14 / `Nntp` 1 / `Ntxr` 1 / `ADDR` 1 / `ctms` 1 / `dbty` 1 / `Cnam`+`Csnm` 2）。
- `merge_state.py --sort filename` 对 12 档案回测：**9,787** 个外层键的候选状态差异 **0**；冲突键 **1,706**；DBC 行 **89,464**。
- `ADDR`（`dtty=55,duni=4294967297`）：世界档案 589 个关系目标全唯一 + `工农杯` 1 个不同目标 → 候选 **590** 项。

## 5. 未证（明确列出）

1. **【推测·未验证】** 多档案合并视图成立与否。exe 侧只到"枚举 API + 容器判定 + 有序树键比较"三层边界，
   没有 `database changes` UI 读取全部档案的调用链证据。
2. **【推测·未验证】** 12 档案在本机的枚举顺序（basename 序）是否等于游戏内实际加载序。
   Win32 不承诺顺序，有序树的 16 字节键到文件名映射未恢复。
3. **【推测·未验证】** `sub_1407C5A20` / `sub_1407C7270` 的 17 个调用者中哪一个属于"打开档案"路径。
4. `sub_1452EB520` 在 `input/editor.exe` 中**不存在**（它在 `input/fm.exe` `.sdata` 段）；
   v2 文档里把它当 editor.exe 的枚举函数是错的，本文件已改用 `sub_1415FF460`。
   `sub_142D02A80` 同样位于 `.reloc` 段，无 unwind record，不是 editor.exe 代码函数。

## 6. 重放

```powershell
python -I scripts/editor_b39_dump.py 0x1415FF460 0x1407C5A20 0x1407C7270 0x1401336B0
python -I scripts/merge_state.py --sort filename       # 12 档案候选状态
```

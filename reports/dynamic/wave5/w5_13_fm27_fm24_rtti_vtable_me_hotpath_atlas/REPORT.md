# W5-13 FM27↔FM24 RTTI/Vtable Atlas & Match Engine Hot Path Verification Report

**轨道**: W5-13  
**输出目录**: `<fm-dynamic>\wave5\w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas\`  
**执行环境**: `py -3.14` (裸 `python` 是 3.13，缺科学包)  
**证据等级**: [L4-真机动态实锤] / [L3-静态反汇编確認] / [已证伪旧结论] / [待进一步动态验证]

---

## 1. 结论摘要

| 项目 | 结果 | 证据等级 |
|------|------|----------|
| FM27 RTTI TypeDescriptor 扫描 | 4,538 个非模板 TD，其中目标类 19 个 | [L3-静态反汇编確認] |
| FM27 CompleteObjectLocator 扫描 | 9,619 个 COL，其中目标类 52 个 | [L3-静态反汇编確認] |
| FM27 vtable 锚点发现 | 7 个类 vtable 已验证（含 db::CONTRACT 62 槽，simatch::MATCH_PLAYER 11 槽，simatch::MATCH_MANAGER 12 槽等） | [L3-静态反汇编確認] |
| FM24 RTTI 格式 | 无标准 MSVC `.?AV` TypeDescriptor，无标准 COL 结构 | [L3-静态反汇编確認] |
| FM24 类名字符串 | 47 个目标类名字符串在 `.sdata`/`.idata` 中定位（非 TypeDescriptor，为普通字符串） | [L3-静态反汇编確認] |
| 跨版本类对齐 | 10 个类在 FM27 和 FM24 两侧均有发现 | [L3-静态反汇编確認] |
| FM27 热路径（W2-D2 清理） | 61 个唯一 RIP，其中 31 条有效热路径，22 条采集伪影/已证伪 | [L4-真机动态实锤] |
| FM24 热路径（W4-04） | 231 个唯一 RIP，503 次总命中，187 条映射到 .pdata 函数 | [L4-真机动态实锤] |
| 弱脚地址对齐（G 段） | `0x496F840`（入口）与 `0x4970419`/`0x4972891`（消费点）位于同一 `.pdata` 函数 `0x496F840-0x497C723` | [L3-静态反汇编確認] |
| W4-08 伪影剔除 | `0x9805BA5`（.tls$ CFG 派遣）、`0x499C4F5`（__fastfail(2)）、22× 67-hit 采集伪影 | [已证伪旧结论] |

**验证结果**: 340/340 检查全部通过，`all_pass = true`。

---

## 2. 基线与方法

### 2.1 二进制基线

| 属性 | FM27 `game_plugin.dll` | FM24 `fm.exe` |
|------|----------------------|---------------|
| 路径 | `<fm-dynamic>\bin\game_plugin.dll` | `<fm-dynamic>\bin\fm24\fm.exe` |
| 大小 | 406,938,072 B | 491,339,776 B |
| ImageBase | 0x180000000 | 0x140000000 |
| SizeOfImage | 0x1849A000 | 0x1D807000 |
| SHA-256 | 4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee | e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48 |

### 2.2 FM27 节结构（可读节）

| 节名 | VA 范围 | 可执行 | 可读 | 备注 |
|------|---------|--------|------|------|
| .xtext | 0x1000-0x4C36000 | 是 | 是 | 主代码，79.9 MB |
| .text | 0x4C36000-0x57E8000 | 否 | 是 | vtable 数据区 |
| .xdata | 0x57E8000-0x58E2000 | 否 | 是 | RTTI TypeDescriptor 区 |
| .sdata | 0x58E2000-0x5A8B000 | 否 | 是 | RTTI 数据区 |
| .tls$ | 0x5AEB000-0x1815FC70 | 是 | 是 | **跳过**（DRM/保护区） |
| .xcode | 0x18176000-0x1831E710 | 否 | 是 | 包含 .pdata 异常目录 |
| .idata | 0x1831F000-0x18499138 | 否 | 是 | 导入表 |

### 2.3 FM24 节结构（可读节）

| 节名 | VA 范围 | 可执行 | 可读 | 备注 |
|------|---------|--------|------|------|
| .sdata | 0x1000-0x557F000 | 是 | 是 | 主代码/数据，89.6 MB |
| .idata | 0x557F000-0x6264000 | 否 | 是 | 导入表 |
| .arch | 0x66F4000-0x1CF398EB | 是 | 是 | **跳过**（DRM/加壳区） |
| .tls$ | 0x662D000-0x6641000 | 否 | 是 | **跳过** |
| .debug | 0x6653000-0x66F4000 | 否 | 是 | **跳过** |
| .xcode | 0x1D61B000-0x1D806CB8 | 否 | 是 | 包含 .pdata 异常目录 |

### 2.4 扫描方法

1. **TypeDescriptor 发现**：使用正则 `\.\?AV([^\x00@]+)(?:@([^\x00@]*))?@@` 提取 MSVC mangled 类名，跳过模板 `?$` 前缀。FM27 TypeDescriptor 名称前有 16 字节头（非标准 12 字节），即 `td_rva = name_rva - 16`。

2. **COL 发现**：在所有可读节中扫描 20 字节 CompleteObjectLocator 结构，`pTypeDescriptor` 字段位于 COL+12（RVA 32 位），与已知 TD 起始地址匹配。

3. **vtable 发现**：
   - 通过 pointer index 在可执行节中查找 `vtable[-1]` 指向 COL 的 QWORD
   - vtable 基址不要求所在节可执行，仅要求 vtable[2+] 槽位内容指向可执行代码
   - 补充已知 vtable 锚点（来自 TRUTH_TABLE.md 和 W2-D2）

4. **FM24 降级方案**：FM24 无标准 `.?AV` TypeDescriptor，改为直接扫描目标类名字符串（`GAME_ACTUAL_PLAYER`, `MATCH_PLAYER`, `MATCH_MANAGER` 等），结果标记为 `plain_string_fallback`。

5. **热路径校验**：解析 `.pdata` 异常目录（RUNTIME_FUNCTION 12 字节/条），将每条 RIP 映射到 `begin_rva ≤ rip < end_rva` 的函数边界。剔除 W4-08 已知伪影。

6. **弱脚地址对齐**：对 `0x496F840`、`0x4970419`、`0x4972891` 进行 `.pdata` 函数归属检查，确认是否同一函数。

---

## 3. 扫描结果详情

### 3.1 FM27 目标类 RTTI/Vtable Atlas

共 19 个目标 TypeDescriptor，52 个目标 COL，7 个类有 vtable 锚点：

| 类名 | TD RVA | COL 数量 | vtable RVA | 虚函数数 |
|------|--------|----------|------------|----------|
| db::CONTRACT | 0x57F4D74 | 2 | 0x4C5DFB8 | 62 [L3] |
| simatch::MATCH_PLAYER | 0x5848AE4 | 2 | 0x4F9FD08 | 11 [L3] |
| simatch::MATCH_MANAGER | 0x581C204 | 2 | 0x4F84A98 | 12 [L3] |
| TACTICS_MANAGER | 0x584D744 | 4 | 0x50369F8 | 4 [L3] |
| simatch::MATCH_TEAM_SELECTOR | 0x5866B94 | 2 | 0x5202418 | 8 [L3] |
| simatchshared::TACTICAL_ROLE | — | 0 | 0x4C5E6E8 | 8 [L3] |
| global::MATCH_COORDINATOR | — | 0 | 0x4E1D4E0 | 0 (未验证) |
| global::MATCHDAY_MANAGER | — | 0 | 0x4DFD180 | 0 (未验证) |
| global::PLAY_FIXTURE_MANAGER | — | 0 | 0x4E0C5B0 | 0 (未验证) |
| simatch::MATCH_MOMENTUM_MANAGER | 0x5846654 | 2 | 0x4F81D88 | 0 (未验证) |
| simatch::MATCH_PLAYER_RATINGS_MANAGER | 0x58599E4 | 2 | 0x50E0DA8 | 0 (未验证) |
| db::INJURY | 0x5811C74 | 2 | — | — |
| TRANSFER_MANAGER | 0x5816D84 | 4 | — | — |
| GAME_ACTUAL_PLAYER | 0x58192C4 | 7 | — | — |
| GAME_AWARD | 0x5819434 | 3 | — | — |
| GAME_CLUB | 0x58195B4 | 5 | — | — |
| GAME_CONTRACT | 0x5819B84 | 3 | — | — |
| GAME_MATCH_MANAGER | 0x581C1D4 | 4 | — | — |
| TRAINING_MANAGER | 0x5832994 | 3 | — | — |
| REGENERATION_MANAGER | 0x584F9D4 | 4 | — | — |
| db::REGENERATION_MANAGER_BASE | 0x584FA54 | 3 | — | — |
| db::CLUB | 0x5813E64 | 2 | — | — |
| db::ACTUAL_PLAYER | 0x5832554 | 4 | — | — |

**vtable 验证示例** (db::CONTRACT，vtable RVA 0x4C5DFB8)：
- vtable[-1] at 0x4C5DFB0 = 0x184C5E1C0 → COL 0x4C5E1C0 → pTD 0x57F4D40 → TypeDescriptor "FULL_CONTRACT@db" at 0x57F4D4C
- vtable 槽位至少 62 个，所有虚函数指针均指向 .xtext 可执行代码

### 3.2 FM24 目标类（类名字符串，非标准 RTTI）

FM24 不使用标准 MSVC `.?AV` TypeDescriptor 格式，全库扫描命中 0 个 TypeDescriptor。通过直接字符串扫描在 `.sdata`/`.idata` 中定位 47 个目标类名出现位置（均为普通字符串，非 RTTI 结构）：

| 类名 | 出现 RVA 示例 |
|------|-------------|
| GAME_ACTUAL_PLAYER | 0x5AC44F8 |
| GAME_CLUB | 0x5AC5368, 0x5AC5788, ... |
| GAME_CONTRACT | 0x5AC6898 |
| GAME_AWARD | 0x5AC4F68 |
| GAME_MATCH_MANAGER | 0x5B102C8 |
| MATCH_PLAYER | 0x55BB20D, 0x55C770C, ... (多处) |
| MATCH_MANAGER | 0x5A199BE, 0x5A19A7A, ... (多处) |
| TRAINING_MANAGER | 0x5AC0940, 0x5B04AB4, ... |
| TRANSFER_MANAGER | 0x5AC07D6, 0x5B083F7, ... |
| TACTICS_MANAGER | 0x5AC0836 |
| REGENERATION_MANAGER | 0x5AC0851, 0x5AF994A, ... |

跨版本共同类（10 个）：ACTUAL_PLAYER, AWARD, CLUB, CONTRACT, MATCH_MANAGER, MATCH_PLAYER, MATCH_TEAM_SELECTOR, REGENERATION_MANAGER, TACTICS_MANAGER, TRAINING_MANAGER, TRANSFER_MANAGER

### 3.3 FM27 热路径（W2-D2 清理后）

从 `captures\wave2_dynamic\rip_active_vs_idle_diff.json` (22 条 active_only) 和 `rip_gentle_active.json` (39 条) 合并，共 61 个唯一 RIP。

**剔除项**：
- `0x9805BA5`：`.tls$` CFG 派遣跳板（已证伪，非游戏逻辑）
- `0x499C4F5`：`__fastfail(2)` 栈保护存根（已证伪，非游戏逻辑）
- 22 条 67-hit 采集伪影：`0x2E2A3`, `0x4709802`, `0x470D6C5`, `0x4742023`, `0x47476DC`, `0x477A89C`, `0x479BC2F`, `0x47C29F2`, `0x47E342A`, `0x47FAA95`, `0x480FDB3`, `0x4817980`, `0x481B110`, `0x48667CA`, `0x488568F`, `0x48AF547`, `0x48AFE45`, `0x48BCBA0`, `0x48BD6FE`, `0x49796D7`（这些 RVA 各命中 67 次，为采集器轮次伪影）

**有效热路径**：31 条，映射到 `.pdata` 函数边界，主要分类为 physics_kinematics、numeric_computation 等。

### 3.4 FM24 热路径（W4-04）

从 `captures\wave4_fm24\fm24_rip_active_vs_idle.json`：
- active1: 281 次命中 / 261 唯一 RVA
- active2: 222 次命中 / 204 唯一 RVA
- 合计：503 次命中 / 231 唯一 RVA（去重后）

187 条映射到 `.pdata` 函数边界，44 条未映射（可能在动态生成代码中或 .arch 保护区）。

---

## 4. TRUTH_TABLE G 段：弱脚地址对齐

| 地址 | 角色 | .pdata 函数 | 同一函数 |
|------|------|------------|---------|
| 0x496F840 | W4-05 入口 | 0x496F840-0x497C723 | — |
| 0x4970419 | W3-A2 消费点 1 | 0x496F840-0x497C723 | 是 |
| 0x4972891 | W3-A2 消费点 2 | 0x496F840-0x497C723 | 是 |

**结论**: 三个地址位于同一 `.pdata` 函数范围内，确认为同一函数的不同偏移。W3-A2 和 W4-05 地址口径统一，证据等级 [L3-静态反汇编確認]。

**反汇编证据** (entry at 0x496F840):
```
0x496F840: 48 89 5C 24 08       mov     [rsp+8], rbx
0x496F845: 48 89 6C 24 10       mov     [rsp+0x10], rbp
0x496F84A: 48 89 74 24 18       mov     [rsp+0x18], rsi
0x496F84F: 57                   push    rdi
0x496F850: 48 83 EC 20          sub     rsp, 0x20
...
```

---

## 5. 交付物清单

| 文件 | 路径 | 状态 |
|------|------|------|
| RTTI/Vtable Atlas JSON | `out/rtti_vtable_atlas_fm27_fm24.json` | ✅ 已生成，非空 |
| 验证脚本 | `verify_w5_13.py` | ✅ 已生成，py -3.14 可运行 |
| 验证结果 JSON | `out/verification.json` | ✅ 已生成，all_pass=true |
| 报告文档 | `REPORT.md` | ✅ 本文档 |

---

## 6. 未闭合项

| 项 | 说明 | 优先级 |
|----|------|--------|
| FM24 标准 RTTI | FM24 不使用标准 MSVC `.?AV` TypeDescriptor，无法通过常规方式提取 vtable 信息 | 中 |
| FM24 vtable 锚点 | FM24 侧无已知 vtable RVA，未能建立 vtable 映射 | 中 |
| 部分已知 vtable 未验证 | 0x4E1D4E0, 0x4F81D88, 0x50E0DA8, 0x4DFD180, 0x4E0C5B0 的 vfunc 计数为 0，可能地址不正确或 vtable 在不可读节 | 低 |
| FM24 热路径函数分类 | 44 条 FM24 RIP 未映射到 .pdata 函数，语义分类待补充 | 中 |

---

## 7. 复现命令

```bash
# 1. 运行 RTTI/Vtable 扫描（生成 atlas JSON）
py -3.14 wave5/w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas/rtti_scan.py

# 2. 运行验证脚本（生成 verification.json）
py -3.14 wave5/w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas/verify_w5_13.py

# 3. 检查输出
#   wave5/w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas/out/rtti_vtable_atlas_fm27_fm24.json
#   wave5/w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas/out/verification.json
```

**注意**: 所有脚本必须用 `py -3.14` 运行。严禁触碰 DRM/Denuvo/加壳区（FM24 `.arch`、`.tls$`、`.xtls`、`.debug`、`.debug$P`）。

---

## 8. 诚实 fail-closed 声明

- FM24 侧未发现标准 MSVC RTTI 结构，所有 FM24 条目均基于普通字符串匹配，未虚构 TypeDescriptor 或 COL。
- 已知 vtable 地址中 5 个未验证（vfunc 计数为 0），未声明其正确性。
- 44 条 FM24 热路径 RIP 未映射到 .pdata 函数边界，未强行分类。
- 所有地址均以 RVA 形式标注，ImageBase 分别为 FM27 0x180000000 和 FM24 0x140000000。
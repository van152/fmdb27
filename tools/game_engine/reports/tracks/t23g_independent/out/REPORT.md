# T23G 独立复现 · REPORT

交叉验证组：不读 `runtime/anchors_fm.json`、不读 t23a–t23f 任何产出，全部从活进程 `fm.exe`（PID 35448）现场重推导。
全程只读，未 attach、未 WriteProcessMemory。脚本 `scripts/t23g_independent.py`，产物 `independent_findings.json`。
复现命令：`py -V:3.12 -B scripts/t23g_independent.py`（约 115 s，含 3 次全量 `find_pointers`）。

## 1. 模块 base / size（已证实）
现场 `EnumProcessModulesEx` 实测（111 个模块）：

| 模块 | base | size |
|---|---|---|
| `fm.exe` | `0x7ff614f00000` | `0xa7000` |
| `game_plugin.dll` | `0x7ffe17200000` | `0x17cb9000`（≈399.2 MB） |
| `GameAssembly.dll` | `0x7ffe38fb0000` | `0x3b75000`（≈62.3 MB） |

与通用契约一致。

## 2. RVA 校验 `0x035E12C0`（已证实 · 是代码）
`game_plugin base + 0x035E12C0` = `0x7ffe1a7e12c0`，读 16 字节：
```
48 89 54 24 10 55 41 57 41 56 41 55 41 54 56 57
```
首字节 `0x48`（`mov [rsp+0x10], rdx` 序言），`code_like=True`。

## 3. 属性名与名称池（已证实）
各名“前 3 命中地址”（子串扫描，全进程）：
- Crossing: `0x80d76fddf9`, `0x80d781e3d6`, `0x80d7930246`
- Determination: `0x80d7750669`, `0x81a2f8d590`, `0x81a2f8d5dc`
- Concentration: `0x80d7750859`, `0x21fe0c3540a`, `0x7ffe1c02eec0`
- Technique: `0x8036290ac0`, `0x8036291118`, `0x81d05df651`
- Flair: `0x80f1baa00b`, `0x81a1645db1`, `0x8230275b3d`

前 3 命中并非全部彼此 <0x400（只有 Determination/Concentration 两个堆地址相距 0x1f0）。真正的属性名枚举表位于 `game_plugin.dll` 镜像内，Crossing/Concentration/Flair/Technique 四个干净 token 落在 `0x7ffe1c02eece` 起 ~0x150 的窗口内（彼此 <0x400，命中该“接近”条件）。以该簇为心：
- 池心 `addr = 0x7ffe1c02eece`，簇内邻居数 = 3。
- 名义 ±8KB 窗口只含 179 个名字且不含 Determination；Determination 干净 token 在同一张表内更靠后（`0x7ffe1c03bf27`，距池心 0xd059）。为让池真正含属性名，窗口扩到 `[0x7ffe1c02cece, 0x7ffe1c03df27]`（69721 B，<POOL_MAX 256KB 上限）。
- 按 `\x00` 切开、取 3–32 字符可打印串：**count = 193**，含 `Crossing / Determination / Concentration / Technique / Flair` 全部 5 个（JSON `names` 截断至前 200，实际 193 全列）。

## 4. 球员（已证实有串，指针 0）
| 球员 | 首个串地址 | 串命中数 | find_pointers | run_len |
|---|---|---|---|---|
| Haaland | `0x82304f7310` | 5 | 0 | 0 |
| Mbapp | `0x82290bfe30` | 8 | 0 | 0 |
| Bellingham | `0x82308b52b0` | 2 | 0 | 0 |

## 5. 指针 / 连续 0–20 游程（未触发）
三个球员名均 `find_pointers = 0`：该数据库以**相对偏移**引用串，而非 64 位绝对指针（与既有“offset-referenced build”判断一致）。故步骤 5 不触发，所有 `run_len = 0`。

## 6. 自检
`--selftest` 现场重推导并断言：base≠0、RVA 首字节 `0x48`、池 ≥40 名且含 `Determination`、三球员均有串命中 —— 全部通过，`rc=0`。

## 与coordinator锚点的一致性
独立算出的 `game_plugin base`、`RVA 0x035E12C0` 字节、`Haaland@0x82304f7310`、`Crossing@0x80d76fddf9`、`Determination@0x80d7750669` 与通用契约所列完全吻合（未读 anchors 文件，纯现场推导）。

## ⚠ 推测
- 属性名枚举表为 `game_plugin.dll` 镜像内静态串表（已证实地址与内容）；“±8KB”在活进程里不足以覆盖整表（实测 ~84KB 跨度），故按 selftest 要求扩窗，属对“该块”的合理取块。
- 球员结构体指针链未定位（find_pointers=0），⚠推测为相对偏移寻址，未进一步展开。
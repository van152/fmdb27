# T22G 独立复现报告（交叉验证用）

> 独立产生：未读 `runtime/anchors.json`，未读 t22b/c/d 任何产出，未参考他人结论。
> 全部结论由 `scripts/t22g_independent.py` 从活进程 `editor.exe`（PID 21340）现场重新推导。
> 复现：`py -V:3.12 -B scripts/t22g_independent.py`（写 JSON）／`... --selftest`（现场重算并断言）。

## 1. 模块基址（已证实）
- `editor.exe`：base = `0x140000000`，size = `0x32df000`（≈52.2 MB）。
  路径 `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`。

## 2. 属性名池（已证实）
- 四个锚串命中（`scan_ascii`）：
  - `Crossing`：`0x141d412f5`（另有 `0x85e00410`、`0x7fff3f73…` 等系统/其它区命中）
  - `Dribbling`：`0x141d412fe`
  - `Finishing`：`0x141d41308`（另有 `0x20776c60`）
  - `Concentration`：`0x141d413e8`
- 四者两两相差 < 0x200（Crossing→Concentration 仅 +0xF3），判定为**同一连续字符串池**，中心 `0x141d412f5`。
- 读中心前后各 4096 字节（窗口 `0x141d402f5`–`0x141d422f5`），按 `\x00` 切分、保留长度 3–32 可打印 ASCII：
  - **共 160 条**（`attr_pool.count = 160`），前 60 条见 `independent_findings.json:attr_pool.names_first60`。
  - 真正的属性名连续子块位于 `0x141d41269`（`Agility`）至 `0x141d415a3`（`D RL`/`OUTFIELD` 等位置码），
    含 `Pace / Stamina / Strength / Corners / Crossing / Dribbling / Finishing / First Touch / Free Kicks /
    Heading / Long Shots / Long Throws / Marking / Passing / Penalty Taking / Tackling / Technique /
    Versatility / Aggression / Anticipation / Bravery / Composure / Concentration / Consistency / Decisions /
    Dirtiness / Flair / Important Matches / Leadership / Movement / Positioning / Team Work / Vision / Work Rate /
    Aerial Reach / Command Of Area / Communication / GK Eccentricity / Handling / Kicking / One On Ones /
    Reflexes / Rushing Out / Tendency To Punch / Throwing` 等（同时存在 `Xxx Yyy` 与 `Xxx_Yyy` 两种写法）。
  - 窗口前段（`0x141d4043d` 起）是赛事/球场/职员等配置键（`use_seedings`、`stadium_capacity`、`Coach`…），并非球员属性。

## 3. 三个球员（已证实：名字命中；已证实：无 64 位指针）
- 名字命中（`scan_ascii`，取首个即文档锚点）：
  - `Haaland`：`0x283088d0`，共 52 处命中
  - `Mbapp`：`0x27f02c50`，共 80 处命中
  - `Bellingham`：`0x2868fd50`，共 31 处命中
- `find_pointers(addr)` 对三人锚串**均返回 0**（另对 `Haaland` 全部 52 个命中做单次多目标全内存扫描，45s，命中指针数 = 0；
  对已知国家池 `0x300238c` 扫描指针同样为 0）。
  - **结论（已证实）**：本 build 不通过 64 位对齐指针引用这些字符串，而是以「偏移 / 内联」方式引用。
    任何「指针指向球员名 → 邻近属性数组」的推断在此 build 上**不成立**，需重新审视。
- 因无指针，退化为读取每个球员名自身 512 字节窗口做 run 扫描（`ptr=null`，`context_base=字符串地址`）。
  各球员 run 数：Haaland 17、Mbapp 20、Bellingham 17，均 ≥10。

## 4. 属性数组候选（⚠ 证据不足，倾向否定）
- 对 54 个 run 各读 64 字节做「1–20 为主、偶尔 0」判定：**plausible = 0 / 54**。
- 实测 run 字节几乎全是 `0` 与少量 `1/15/16` 的长度/标志字段，呈固定 0x20 间隔的规则填充，
  例如 `0x283088d7`：`00×9 0F 00…`、`0x27f02c71`：`00×7 04 00 00 00 11`。
- **结论（⚠推测）**：这些 run 是「姓名库记录」的结构化填充（内联姓 + 长度前缀的名），
  **不是**球员 1–20 属性数组。所有可见的 `Haaland/Mbapp/Bellingham` ASCII 命中都落在
  「姓 + 名」组合的名字生成库里（如 `Haaland-Nilsen`、`Mbappé da Sope` 等），
  球员本体记录以 ID/偏移引用姓名，未以明文或 64 位指针暴露。

## 5. 交叉验证要点（给主调度）
- 模块基址 `0x140000000`、属性池 `0x141d412f5`（160 串）可直接用于核对其它组。
- **警示**：若其它组声称「用 `find_pointers` 找到指向球员名的指针并读取邻近属性数组」，
  本独立复现无法重现（指针数 = 0），请核对其指针地址是否落在 8 字节对齐、是否真为绝对 64 位指针。
- 属性名池是 image 内 `.rdata` 常量，稳定可复现；球员属性数组未在本轮定位到（留白，下一步应改从
  球员记录 ID / CA-PA 结构入手，而非字符串指针）。

## 6. 产物
- `independent_findings.json`：`modules / attr_pool / players / attr_runs`（含 `bytes64` 证据）。
- 验收：`py -V:3.12 -B scripts/t22g_independent.py --selftest` → `[DONE] task=T22G selftest rc=0`。
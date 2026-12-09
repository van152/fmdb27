#!/usr/bin/env python3
"""Generate Wave 2 Real Live Dynamic Debugging Analysis Prompts."""
from pathlib import Path
import os

PDIR = Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "prompts" + "/" + "wave2")
PDIR.mkdir(parents=True, exist_ok=True)

HEADER = r"""# 任务总则（FM27 真机动态调试闭环 · Wave 2）

## 本地工作区与本波新鲜真机动态数据包（全部已在本地 SSD，禁止自行 SSH 操作远程 fm.exe）
- **主工作区**：`<fm-dynamic>\`
- **本波真机动态调试产物**（`<fm-dynamic>\captures\wave2_dynamic\`，2026-12-09 实机直采，FM27 Steam build `26797085`，实机运行纯净无崩档 `test_unemployed.fm`，跨越 `2026-d210 → d218 (8天) → d238+ (约30天)`）：
  - `native_14x54_ca_matrix.json`（Win32 x64 跳板直调原生 `0x017590D0` **1,540 次**：14 有效位置 × 54 属性 × base=50/70 精确偏导真值）
  - `clean_7day_players_diff.json`（13,316 名实机球员 8 天逐字节/逐字段差分：12,372 人发生真实变化，含 Top-120 变化偏移直方图、300+ CA/属性/身价变化、137 例位置重训/衰减、45 例身高+1cm增长、200+ 声望变化）
  - `clean_30day_players_diff.json`（同批 13,316 名球员约 30 天长程动态差分）
  - `perturbations_clean_results.json` & `perturbations_t30_results.json`（实机直接改写 8 名对照球员内存 `CA+35/声望+2000`、`PA=200/适应性=100`、`双足=100`、`稳定性/大赛=100` 后 8 天/30 天因果响应）
  - `rip_active_vs_idle_diff.json`（实机模拟捕获的 **22 条 `0x4700000–0x4980000` 比赛引擎热路径 RIP** + 1,512 次采样命中）
  - `rip_gentle_active.json`（50ms 温和采样推进期间热路径）
  - `live_breakpoints_passb.json`（实机 `INT3` 软件断点捕获的 `0x1605D50` / `0x2F1F1A0` / `0x2550CE0` / `0x348B00` / `0x1450290` / `0x1762EE0` / `0xF38470` 实时寄存器、调用者 RVA 与对象头）
  - `clean_snap_t0/`、`clean_snap_t1/`、`clean_snap_t30/`（完整原始二进制快照 `players_sample.bin` + `players_sample.json` + `clubs_sample.bin`）
- **本地二进制与工具**：`<fm-dynamic>\bin\game_plugin.dll`（406 MB，ImageBase `0x180000000`）；本地 `python` 预装 `capstone`, `pefile`, `numpy`, `scipy`, `pandas`。
- **Wave 1 已有成果参考**：`<fm-dynamic>\wave1\` 与 `<fm-dynamic>\legacy_mirror\fm27game\`。

## 铁律
1. **严格只写专属输出目录**（见下方），不改动其他目录。
2. **证据分级与零幻觉（fail-closed）**：明确标明 `[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[证伪旧结论]` / `[待后续定向断点]`。
3. **必须编写并亲自运行 `verify_<id>.py` 输出 `verification.json`**，所有量化指标必须由脚本真实算出。
4. **中文精炼高质量交付**，表格式呈现核心公式、偏移、RVA、实测误差。
"""

TASKS = {
    "w2_d1_multiday_diff_growth_retraining": (
        "W2-D1：8 日 & 30 日全库动态差分 + 位置重训/身高发育/真实变动偏移地图闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave2\w2_d1_multiday_diff_growth_retraining\`

## 核心任务（用真实 8 天 & 30 天动态内存差分彻底撕开旧 T33/T36/T37 瓶颈！）
1. **逐偏移解码 `ACTUAL_PLAYER` 真实每日/每周动态变化地图（Top-50 变化偏移）**：
   - 基于 `clean_7day_players_diff.json`（13,316 球员中 12,372 人真实变化！）和 `clean_snap_t0/t1/t30` 原始二进制，逐一解码 Top 变化偏移（特别重点核查：`+0x118..+0x11C`、**`+0x1F4`（刚才实测 8 天增量为 `0x06060006`/`0x05050005`——彻底核查旧报告把它当成 int32 身价是不是重大误判，它究竟是 4 个字节还是什么字段！）**、`+0x1C8`、`+0x1FB..+0x204`、`+0x234/+0x235`、`+0x258..+0x25A`）！
2. **攻克青少年身高增长（45+ 例真实 +1cm）与位置重训/衰减（137+ 例真实 pos15 变化）**：
   - 分析 8 天与 30 天内全部发生身高增长（`+0x22E`）的实机球员：结合 `clean_snap_t0/t30` 中的出生日/年龄、CA/PA、初始身高分布，量化触发年龄区间、30 天增长率与单次步长！
   - 分析 8 天与 30 天内全部发生 `pos15` 变化的实机球员（+1 习得 vs -1 遗忘衰减）：量化其与 `Versatility (+0x190)`、年龄、CA/PA、已有 20 熟练位置数的统计规律！
3. **分析 8 名实机内存改写对照球员（`perturbations_clean_results.json` & `perturbations_t30_results.json`）的因果响应**：
   - 核实改写 `CA+35 / PA=200 / 双足=100 / 稳定性=100` 后游戏引擎在 8 天和 30 天内是否自动重算了相关派生字段、触发了哪些连锁变化！
4. **交付**：`REPORT.md`、`multiday_dynamic_anatomy.json`、`verify_w2_d1.py`、`verification.json`。
"""
    ),
    "w2_d2_match_engine_hotpaths_rip_bp": (
        "W2-D2：比赛引擎实时热路径（22 条 `0x4700000–0x4980000` 实机 RIP）+ 实机断点逆向",
        r"""## 专属输出目录
`<fm-dynamic>\wave2\w2_d2_match_engine_hotpaths_rip_bp\`

## 核心任务（基于实机抓到的 22 条赛中热路径 RIP 与断点数据，拆穿比赛引擎黑箱！）
1. **全量定位与反汇编实机捕获的 22+ 条比赛引擎热路径函数**：
   - 从 `rip_active_vs_idle_diff.json`（含 `0x48bcba0`, `0x479bc2f`, `0x480fdb3`, `0x47476dc`, `0x48af547`, `0x4709802`, `0x477a89c`, `0x48afe45`, `0x488568f`, `0x470d6c5`, `0x49796d7`, `0x481b110`, `0x47faa95` 等 22 条实机活跃 RIP）和 `rip_gentle_active.json` 出发，用 `pefile` 解析 `game_plugin.dll` 的 `.pdata` 精确找到每条 RIP 所属的**完整函数起始/结束 RVA**！
   - 用 `capstone` 定点反汇编每个热函数的核心逻辑、浮点常量（`.rdata`）、调用关系与对象字段读取，识别哪些属于 **物理运动学/球轨迹、球员决策评分（传射盘抢）、站位/盯人/阵型偏移、体能消耗、裁判/越位/事件生成、PRNG/动量**！
2. **结合 `live_breakpoints_passb.json` 分析 `0x348B00` 等实机命中轨迹**：
   - 汇总各断点实机命中次数、真实调用者 RVA、`rcx` 对象 vtable 归属（对照 `legacy_mirror\fm27game\runtime\live_t25\rtti_all.txt`）。
3. **对照旧 T32 / T35 / T37 比赛对抗与 VAR 报告**：
   - 把本次实机热路径与旧静态猜测逐一交叉核验，标出真实热执行函数清单，并输出下一步定点抓包的最优 Top-10 比赛函数 Hook 清单（含精确 RVA 与预期参数寄存器）。
4. **交付**：`REPORT.md`、`match_engine_hotpaths_decoded.json`、`verify_w2_d2.py`、`verification.json`。
"""
    ),
    "w2_d3_valuation_truth_and_bp_closure": (
        "W2-D3：破解旧 `+0x1F4` 误判案 + `0x1605D50` 身价真实内存落点与断点寄存器闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave2\w2_d3_valuation_truth_and_bp_closure\`

## 核心任务（重大动态发现深挖：彻底查清 FM27 真实身价存在哪、怎么算！）
1. **彻底查明 `+0x1F4` 真相并找到真实市场身价（Transfer Value）的内存存储位置**：
   - 本波 8 天动态差分惊人发现：`player+0x1F4` 在 8 天内增量呈 `0x06060006` / `0x05050005` 的逐字节对称跳变（根本不是连续英镑 int32，而是打包字节或受 `shift` 影响的另一结构！）。
   - 请立即对照 `game_plugin.dll` 中 `0x1605D50` 与 `0x1407F89–0x1407FBB` 的真实反汇编（特别是 `rcx`/`rdi`/`rsi` 到底是 `ACTUAL_PLAYER` 还是 `PLAYER_STATUS` / `PLAYER_VALUATION` 子对象！注意 `players_sample.json` 里每个球员都有 `status_ptr`、`contract_ptr`、`fam_ptr`！），并结合 `live_breakpoints_passb.json` 中 `0x1605D50` 的实时断点 `rcx` vtable 与 64 字节对象头，**一锤定音查明 `0x1605D50` 真正操作的对象类型与真实身价落盘偏移**！
2. **结合 `clean_snap_t0/t1/t30` 和 `wave1/w1_03_valuation_0x1605d50_closure/` 成果**：
   - 验证在 `ACTUAL_PLAYER`（`players_sample.bin`）与 `status_ptr` / 合同对象中所有疑似身价的 32-bit 字段；
   - 基于真实断点调用者 + 反汇编拆解 `0x1605D50` 的真实输入参数签名，给出下一轮用我们 Win32 x64 跳板**直接批量调用 `0x1605D50` 造 5,000 真值 Oracle** 的完整可执行参数规范！
3. **交付**：`REPORT.md`、`valuation_object_and_abi.json`、`verify_w2_d3.py`、`verification.json`。
"""
    ),
    "w2_d4_native_14x54_ca_matrix_closure": (
        "W2-D4：1,540 次原生直调 `0x017590D0` 14×54 全位置权重矩阵精确反演与零误差闭合",
        r"""## 专属输出目录
`<fm-dynamic>\wave2\w2_d4_native_14x54_ca_matrix_closure\`

## 核心任务（用 1,540 次实机原生引擎真值，打造 FM27 100% 精确的 CA/RCA 位置属性权重权威库）
1. **全量解析 `native_14x54_ca_matrix.json`（14 位置 × 54 属性 × base=50/70 共 1,540 次原生引擎真值）**：
   - 核验每个位置（`GK, DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR`）全部 54 项属性（结合 `fm27db` 官方英文/中文属性名）从 50→90 和 70→90 的真实原生 RCA 增量，找出所有 **0 权重（免费属性）**、**高权重（核心吃 CA 属性）**、**左右脚（index 24/25）非线性阈值** 及 **GK vs 外场权重断层**！
2. **与 `game_plugin.dll` 静态权重表 & 旧 T25 复现模型做 0 误差交叉闭环**：
   - 对照 `legacy_mirror\fm27game\tracks\t25_ca_rca_engine\out\` 中的旧 `15×54` 权重表与 `0x017590D0` / `0x017581E0` 静态反汇编，逐位置、逐属性核对 **1,540 / 1,540** 原生直调真值 + `captures/wave1/live_players_native_ca_oracle_2000.json` 的 **2,000 名实机球员原生真值**！
   - 产出干净、零外部依赖、单文件可直接 import 的权威 **`fm27_exact_ca_engine.py`**，要求在 1,540 合成真值 + 2,000 实机原生真值上达到近零误差（实测 MAE、Exact-Match 率、任何残差精确归因）。
3. **交付**：`REPORT.md`、`fm27_14x54_attr_weights_verified.json`、`fm27_exact_ca_engine.py`、`verify_w2_d4.py`、`verification.json`。
"""
    ),
}

for wid, (title, body) in TASKS.items():
    p = PDIR / f"{wid}.md"
    p.write_text(f"# {title}\n\n{HEADER}\n---\n\n{body.strip()}\n", encoding="utf-8")
    print(f"Wrote {p.name} ({p.stat().st_size} B)")

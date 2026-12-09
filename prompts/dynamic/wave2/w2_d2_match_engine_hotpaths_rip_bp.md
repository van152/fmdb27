# W2-D2：比赛引擎实时热路径（22 条 `0x4700000–0x4980000` 实机 RIP）+ 实机断点逆向

# 任务总则（FM27 真机动态调试闭环 · Wave 2）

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

---

## 专属输出目录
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

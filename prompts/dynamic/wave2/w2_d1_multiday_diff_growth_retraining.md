# W2-D1：8 日 & 30 日全库动态差分 + 位置重训/身高发育/真实变动偏移地图闭环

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

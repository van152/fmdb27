# W2-D4：1,540 次原生直调 `0x017590D0` 14×54 全位置权重矩阵精确反演与零误差闭合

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
`<fm-dynamic>\wave2\w2_d4_native_14x54_ca_matrix_closure\`

## 核心任务（用 1,540 次实机原生引擎真值，打造 FM27 100% 精确的 CA/RCA 位置属性权重权威库）
1. **全量解析 `native_14x54_ca_matrix.json`（14 位置 × 54 属性 × base=50/70 共 1,540 次原生引擎真值）**：
   - 核验每个位置（`GK, DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR`）全部 54 项属性（结合 `fm27db` 官方英文/中文属性名）从 50→90 和 70→90 的真实原生 RCA 增量，找出所有 **0 权重（免费属性）**、**高权重（核心吃 CA 属性）**、**左右脚（index 24/25）非线性阈值** 及 **GK vs 外场权重断层**！
2. **与 `game_plugin.dll` 静态权重表 & 旧 T25 复现模型做 0 误差交叉闭环**：
   - 对照 `legacy_mirror\fm27game\tracks\t25_ca_rca_engine\out\` 中的旧 `15×54` 权重表与 `0x017590D0` / `0x017581E0` 静态反汇编，逐位置、逐属性核对 **1,540 / 1,540** 原生直调真值 + `captures/wave1/live_players_native_ca_oracle_2000.json` 的 **2,000 名实机球员原生真值**！
   - 产出干净、零外部依赖、单文件可直接 import 的权威 **`fm27_exact_ca_engine.py`**，要求在 1,540 合成真值 + 2,000 实机原生真值上达到近零误差（实测 MAE、Exact-Match 率、任何残差精确归因）。
3. **交付**：`REPORT.md`、`fm27_14x54_attr_weights_verified.json`、`fm27_exact_ca_engine.py`、`verify_w2_d4.py`、`verification.json`。

# W2-D3：破解旧 `+0x1F4` 误判案 + `0x1605D50` 身价真实内存落点与断点寄存器闭环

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
`<fm-dynamic>\wave2\w2_d3_valuation_truth_and_bp_closure\`

## 核心任务（重大动态发现深挖：彻底查清 FM27 真实身价存在哪、怎么算！）
1. **彻底查明 `+0x1F4` 真相并找到真实市场身价（Transfer Value）的内存存储位置**：
   - 本波 8 天动态差分惊人发现：`player+0x1F4` 在 8 天内增量呈 `0x06060006` / `0x05050005` 的逐字节对称跳变（根本不是连续英镑 int32，而是打包字节或受 `shift` 影响的另一结构！）。
   - 请立即对照 `game_plugin.dll` 中 `0x1605D50` 与 `0x1407F89–0x1407FBB` 的真实反汇编（特别是 `rcx`/`rdi`/`rsi` 到底是 `ACTUAL_PLAYER` 还是 `PLAYER_STATUS` / `PLAYER_VALUATION` 子对象！注意 `players_sample.json` 里每个球员都有 `status_ptr`、`contract_ptr`、`fam_ptr`！），并结合 `live_breakpoints_passb.json` 中 `0x1605D50` 的实时断点 `rcx` vtable 与 64 字节对象头，**一锤定音查明 `0x1605D50` 真正操作的对象类型与真实身价落盘偏移**！
2. **结合 `clean_snap_t0/t1/t30` 和 `wave1/w1_03_valuation_0x1605d50_closure/` 成果**：
   - 验证在 `ACTUAL_PLAYER`（`players_sample.bin`）与 `status_ptr` / 合同对象中所有疑似身价的 32-bit 字段；
   - 基于真实断点调用者 + 反汇编拆解 `0x1605D50` 的真实输入参数签名，给出下一轮用我们 Win32 x64 跳板**直接批量调用 `0x1605D50` 造 5,000 真值 Oracle** 的完整可执行参数规范！
3. **交付**：`REPORT.md`、`valuation_object_and_abi.json`、`verify_w2_d3.py`、`verification.json`。

# EXT-4 任务书（外部编辑器 通道）：FM27 `editor.exe` 真机 L4 动态加载与透明重定向回读闭环

> **定位**：彻底打破 FM24 `L4 = 0` 的天花板！此前 `W3-02` 已在离线侧造好带哨兵补丁的 `server_db.dat` / `client_db.dat` 并验证 L1 通过，但因 `CH-B` 服务端风控拦截 Frida 提示词而未执行真机阶段。现将 **真机动态调试与 L4 闭环** 正式交由外部编辑器 通道接力完成！
>
> **权限与安全红线**：
> 1. 用户已明确授权本任务启动/挂载 `editor.exe` 执行单点动态调试（见 `AGENTS.md` §1）。
> 2. **`<game-root>\Football Manager 27 v27.0.1` 与 `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0` 严格只读（绝对禁止向 `<game-root>\` 写入或原地替换任何字节！）**。
> 3. 所有修改版 `.dat` 与日志只允许写入 `scratch/w3_02_frida_l4/`（或 `scratch/ext4_l4/`）。
> 4. 脚本必须在 `try...finally` 中确保超时或异常退出时干净终止由本任务启动的 `editor.exe` 进程，严禁遗留僵尸进程或窗口。
> 5. 严禁修改其他并行任务的文件；仅写入 `scripts/ext4_*.py`（或接管更新 `scripts/w3_02_*.py`）与 `scratch/w3_02_frida_l4/`。

---

## 0. 环境与已有前置资产（直接复用，免重复造轮子）

- 工作区：`<fm27-db>`
- Python 解释器：`py -V:3.12 -B`（已预装 `frida`、`frida_tools`、`psutil`、`pefile`、`zstandard`）
- 必读前置文件：
  - `AGENTS.md`、`scripts/fm27_config.py`
  - 只读动态锚点报告：`<work-root>\fm27\fm27main\reports\F3a_EDITOR_RECON.md`（含 `0x1405F0670` 错误输出、`0x1401DCA30` CLI 解析、`0x1401DB990` `load_default_database`、`0x1401DBC80` `load_database`、`0x1406E5374` `slot[17]` 归档读表调用点等精确静态 VA）
  - 已造好的离线改写样本（`W3-02` 第一轮已验证 L1 通过）：
    - `scripts/w3_02_runtime.py`、`scripts/w3_02_frida_probe.py`、`scripts/w3_02_l4_roundtrip.py`
    - `scratch/w3_02_frida_l4/mutated_db/server_db.dat`（68.8 MB，已写入 `table_3` 哨兵 `"FM27_L4_VERIFIED_CLUB"`）
    - `scratch/w3_02_frida_l4/mutated_db/client_db.dat`（16.1 MB，同步写入 `table_3` 哨兵）
  - 静态 L3 主图谱（用于 L3→L4 对照）：`reports/ext2_master_l3_schema.json`、`reports/ext3_master_l3_schema_v2.json`

---

## 1. 三大核心目标

### 目标 1：真机启动与 Frida 动态观测（`scripts/w3_02_frida_probe.py`）
1. 实测启动 `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（检查是否依赖 Steam/MSIX、是否支持命令行参数自动触发 `load_default_database` `0x1401DB990` / `load_database` `0x1401DBC80`，或通过 `frida.spawn` / `subprocess.Popen` + `frida.attach` 挂载）。
2. 自动计算 ASLR 偏移 `delta = module_base - 0x140000000`。
3. 挂钩关键函数并实时采集：
   - `kernel32!CreateFileW` / `kernelbase!CreateFileW`：记录真机加载 FM27 `2700_fm` 时实际打开的全部 `.dat` 路径；
   - `0x1405F0670`（统一错误/日志输出）：记录加载过程中全部告警/错误字符串，确认 0 致命错误；
   - `0x1401DBC80`（`load_database`）与 `0x1406E5374`（`slot[17]` 读表循环）：记录编号表加载顺序、工厂返回值与真实内存对象指针。
4. 若因环境/GUI弹窗/DRM/MSIX 需要特定启动参数或 AppUserModelID 才能进入加载，请先定位原因并尝试合法启动方式；若确实无法在当前环境完成真机加载，**必须如实记录精确 Win32/ExitCode/最后命中函数，严禁伪造 L4！**

### 目标 2：真机 L4 透明文件重定向 + 改写库无错加载回读（`scripts/w3_02_l4_roundtrip.py`）
1. 通过 Frida Hook `CreateFileW`（必要时同时覆盖 `NtCreateFile`），将 `editor.exe` 对原盘 `2700_fm\server_db.dat`、`client_db.dat`（以及可选的 `lang_db.dat` / `summary.dat`）的只读打开请求，**在进程内透明重定向到 `scratch/w3_02_frida_l4/mutated_db/`**（原盘 `<game-root>\` 零修改！）。
2. 采集 L4 真机闭环**三项铁证**：
   - **铁证 A（命中重定向）**：日志记录 `CreateFileW` 确实将原盘路径改写为 `mutated_db\server_db.dat` / `client_db.dat` 且返回有效句柄；
   - **铁证 B（零解析报错）**：`0x1405F0670` 在加载改写库全过程中 **0 解析/校验致命错误**，`load_database` 正常返回；
   - **铁证 C（进程内真机回读）**：在真机完成 `table_3` 加载后，通过 Frida 读取该目标 `CLUB` 对象内存（或调用其虚表 `slot[2]` `get_property`），**实测回读出我们写入的哨兵值 `"FM27_L4_VERIFIED_CLUB"`**！

### 目标 3：运行时 `slot[2]` 动态属性抽样校验（L3 → L4 交叉验证）
- 真机加载成功后，对内存中已加载的 `CLUB`（如曼联 680、阿森纳 602）、`NATION`（英格兰 765）、`NATIONAL_TEAM_CONTAINER`、`COMP`（英超 11）各抽 3~5 个样本，调用真实 `slot[2]` 或直读对象内存，与 `reports/ext3_master_l3_schema_v2.json` 对照验证 L3→L4 一致性（顺手可核实 `CLUB` 成立年 `Cyfn` 的真机返回值！）。

---

## 2. 交付与验收

- 产出脚本：`scripts/w3_02_frida_probe.py`、`scripts/w3_02_l4_roundtrip.py`（支持 `--help`、`--run`、`--selftest`）。
- 产出报告：`scratch/w3_02_frida_l4/out/`：
  - `frida_dynamic_capture.json`（真实 PID、ASLR 基址、打开的 `.dat` 列表、Hook 命中计数、错误流）
  - `l4_roundtrip_proof.json`（三项铁证 + 哨兵回读原值 + 抽样 `slot[2]` L4 值）
  - `REPORT.md`（中文完整动态验证报告）
  - `DONE.md`（明确写明 `L4=PASS` 或诚实写明 `L4=BLOCKED` 与精确阻断原因）
- 验收命令：
  ```powershell
  py -V:3.12 -B scripts/w3_02_frida_probe.py --selftest
  py -V:3.12 -B scripts/w3_02_l4_roundtrip.py --selftest
  ```

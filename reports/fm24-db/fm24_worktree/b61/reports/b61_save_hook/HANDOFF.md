# b61 HANDOFF — 官方 Editor FMF 保存链 hook 与可复用桥

更新时间：2026-11-17。范围 `save_hook`。全部输出仅在本工作树
`<work-root>\fm24_worktree\b61\` 的 `scripts/b61_*`、`reports/b61_save_hook/`、`scratch/b61_save_hook/`。
未提交、未推送；未改主树共享文件、`codec_tables.json`、`scripts/README.md`、`docs/STATUS.md`。

## 0. 一句话现状

**离线交付已完成并自测通过；真实 hook 运行被本机 Frida 原生故障阻塞。**
没有任何 L4：没有 hook 成功运行过，没有官方 Editor 重新打开过自家产物，没有游戏加载测试。

## 1. 目标 binidentity 与 hook 目标（L3 静态）

| 项 | 值 |
|---|---|
| 文件 | `<work-root>\fm24\input\editor.exe`（游戏安装目录只读副本） |
| SHA-256 | `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4` |
| 大小 / 架构 | 74,807,296 B / PE32+ x64（machine `0x8664`） |
| ImageBase | `0x140000000` |

7 个 hook 目标，每个都带首字节签名，attach 时逐个校验（换版本就跳过并记入 `guard`，不盲挂）：

| 名称 | VA | 签名 | 角色 |
|---|---|---|---|
| `afe_member_writer` | `0x14408E3B0` | `5541565657534883ec70…` | 每成员 40B AES 信封写入（16B key + 16B IV） |
| `afe_member_reader` | `0x144067A80` | `5541565657534881ecd0…` | 信封读取（u32 key/iv 长度 + 16B + 16B） |
| `afe_cipher_setup` | `0x144068C00` | `554883ec30488d6c2430…` | AES-128-CTR 流建立 |
| `envelope_random` | `0x1415F7F50` | `5556574883ec30488d6c…` | 48B 信封随机材料 |
| `afe_fmf_head_parse` | `0x1407C5A20` | `55415741564154565753…` | `afe.`/`fmf.` 头接受 + 容器构造 |
| `settings_use_fmf_format` | `0x14011D700` | `4883ec28488d0dd5249a…` | 配置键 `use_fmf_format`/`save_backup_file`/`last_save_folder` |
| `container_dir_enum` | `0x1415FF460` | `55415741564155415456…` | 容器目录枚举 |

已知静态事实：`afe_member_writer` 的 E8 直接 caller = 0，真实调用者只能动态定位 —— 所以设计上
writer / reader / setup / random 全装，用真实命中数排序，而不是预先断言某一条是“保存入口”。

**链区分**：本 hook 只观测 **Editor data FMF 保存链**
（`afe.` 头 + 40B AES-128-CTR 信封 + `fmf.` 目录帧 + `cbd.`/`chcd` payload）。
游戏存档 `.fm` 链（`reports/SAVE_WRITE_PROTO.md`）是另一族格式，未纳入、也不应混用结论。

## 2. 交付物

### 2.1 `scripts/b61_save_hook.js` — 观测 agent

- **只观测**：不写参数、不写返回值、不写内存、不改控制流、不强制成功、不碰 DRM。
- Frida 17 导出解析阶梯（每个失败都记 `errors`，策略回传 host，空解析不可能被伪装成 ready）：
  `Process.getModuleByName(dll).getExportByName(name)` → `Module.findGlobalExportByName` → 老静态 API（兜底）。
- **活体模块校验**：`Process.getModuleByName('editor.exe').path` 必须等于 `--editor-exe`（规范化后），
  且 `Process.arch === 'x64'`；不匹配直接 `ok:false` 且**一个 hook 都不装**。
  （host 只能对自己选的文件做哈希，不能证明 attach 到的就是那个模块。）
- 路径白名单：前缀强制以 `\` 结尾，`io2` 不匹配 `io`；非白名单文件操作**只计数不记录**，不取任何字节。
- 宽字符串读取：分块 + 遇 NUL 截断 + 读失败自动缩窗，路径贴近未映射页也不会异常或越读。
- 记录上限 `recordCap`、每次采样上限 `maxBytes`（默认 64 B）。
- ready 门控：`mode=all` 必须 fileHooks 与 funcHooks **都非空**才 `ok:true`。

### 2.2 `scripts/b61_save_hook.py` — CLI

```
py -V:3.12 -I scripts/b61_save_hook.py --help
py -V:3.12 -I scripts/b61_save_hook.py --check        # 身份/签名/grant/lock，写 check.json
py -V:3.12 -I scripts/b61_save_hook.py --selftest     # 57 项离线检查
py -V:3.12 -I scripts/b61_save_hook.py --dry-run --mode all
py -V:3.12 -I scripts/b61_save_hook.py --attach --pid N --mode all --allow-prefix DIR --timeout 300
py -V:3.12 -I scripts/b61_save_hook.py --summary-log <hook.jsonl>
```

attach 前四道门：`editor.exe` sha256 pin → b56 grant（`granted_to`+pid+时间新鲜+`module_sha256`）→
共享 `editor_hook.lock`（原子 mkdir；`owner.json {hook,pid,observer_pid,token,acquired_at}`；
持有者 observer 进程还活着就不抢）→ agent `agent_ready` 的 hook 列表非空。

- `ready.json` 只在 hook 真的装上后才写（`overwrite=False`）。
- `attach_result.json` 默认拒绝覆盖。
- 每条退出路径（含异常）都会 unload → detach → 释放锁 → 写 `attach_result.json` + 总线 `release.json`。
- detach/unload 状态来自**真实调用结果**：`summary.detached` 只有 `session.detach()` 成功才为 true，
  另有 `summary.detach={attempted,ok,error}`；detach 失败会记成失败并加 error，不谎称成功。

### 2.3 `scripts/b61_js_mock_test.js` — 真实 agent 的 mock 运行时测试

用 `vm` + stub Frida 跑**真正的** `b61_save_hook.js`（不 attach 任何进程）：10 个用例 / 42 条断言，
覆盖导出阶梯、无 API 时全空报错、global fallback、签名不匹配跳过、路径前缀兄弟目录、
陌生 handle 不记录、NUL 边界、短映射、记录上限、ready 门控、模块身份三项、无写入不变量。

### 2.4 `scripts/b61_official_sample_probe.py` — 官方样本结构指纹/比对

`probe` / `compare` / `selftest`。稳定指纹 = 容器几何 + 成员路径集 + 明文 SHA-256 + `chcd` 字段码/线型直方图。
**不把归档字节相等当判据**（每成员 AES key/IV 与 Zstd 分块本来就不同）。
对没有 `self` 文件列表的小 payload 降级为 lenient 字段流扫描并记录 `scan_mode`。

### 2.5 `scripts/b61_frame_profile.py` — 官方 Zstd profile 与符合性校验（本轮最有价值）

`profile` / `verify` / `selftest`。

```
py -V:3.12 -I scripts/b61_frame_profile.py profile --input-dir "<editor data>" --glob "*.fmf"
py -V:3.12 -I scripts/b61_frame_profile.py verify --input <任意候选.fmf>
```

官方 profile（18/18 用户档案一致）：

| 帧 | window descriptor | window_log | checksum | content_size | 逐字节复现 |
|---|---|---:|---|---|---:|
| `fmf.` 尾部目录帧 | `0x50` | 20 | **on** | off | **18/18** |
| `.dbc` 成员帧 | `0x60` | 22 | **on** | off | 10/18 |
| `.jpg` | — | — | — | — | 不压缩，明文 JPEG |
| `.aom` | — | — | — | — | 不压缩 |

复现方式：解密解压得明文 → `from_level(level, window_log=…, write_content_size=0, write_checksum=1,
write_dict_id=0)` → chunked stream（16384）。

### 2.6 `scripts/b61_oracle_bridge.py` — 可复用“官方导入/保存 oracle”桥

`plan` / `observe` / `selftest`。**不是 headless 生成器**：GUI 保存必须由 b56/Terra 执行；
本工具给的是契约与核对：

- `plan`：拒绝已存在的目标、拒绝允许根之外的目标；记录源 XML 的 size/SHA-256、输出新路径、
  必需命中集、超时、`honest_limitation`。
- `observe`：把 hook JSONL 与 job 对齐。**只有**同时满足“产物存在且是新文件 + 记录 SHA-256 +
  必需 hook 有真实命中 + agent_ready 报告了非空 hook 家族”才 `status=success`；
  attach 本身、对话框关闭、缺命中、缺产物、日志缺失全部 `failed` 并给出原因。

## 3. 官方 vs 自家产物的具体不兼容点（L2）

详见 `reports/b61_save_hook/FMF_CONTAINER_INCOMPATIBILITY.md`。摘要：官方 18/18 符合 profile，
自家 7/7 个产物**全部不符合**：

| 偏差项 | 次数 | 来源 |
|---|---:|---|
| `directory_frame_header` (FHD 0x00 vs 0x04) | 7 | `modding_editor_fmf_write.py:296` 未开 checksum |
| `directory_checksum` (off vs on) | 7 | 同上 |
| `directory_window_log` (10 vs 20) | 7 | 同上，未设 window_log |
| `dbc_window_log` (20 vs 22) | 6 | `modding_encode_dbc.py:224` 未设 window_log |
| `missing_data_update_jpg` | 3 | xml2dbc/手工生成路径缺该成员 |

**关键校正（负证据）**：`世界0.3.1`–`0.3.6fixed` 这 8 个官方 `.dbc` 帧**任何参数都复现不出**；
逐块对比显示前 5 个 block 与 level-10 输出**逐字节相同**，第 6 块起分叉 → 官方写入端的**分块边界随内容变化**。
因此“归档字节不等”**不是** bug 证据；可比较的稳定契约只有帧头字段（checksum/content_size/window）与容器/目录结构。

### 3.1 修复原型实证（`scripts/b61_container_repair.py`）

把上述 3 项 writer 参数修正实现成原型后实测：

| 输入 | repair 后 conforms | 结果 |
|---|---|---|
| `世界0.26.2-records-roundtrip.fmf` | ✅ | `.dbc` 明文 95270 B → **95265 B，与官方 `世界0.26.2.fmf` 的 `.dbc` 明文逐字节相同**（SHA `5ace410d…`） |
| `批量-世界0.3.2-边角看台.fmf` | ✅ | `chcd` payload `517451c3…`(70057 B) **前后不变**，只改帧参数与目录顺序 |

即：**该 roundtrip 样本的 DBC 语义本来就是对的**，不兼容完全来自帧参数；
重编码后整个 `.dbc` 明文与官方一致。这是“具体不兼容点”而非“字节不一致”的直接证据。
仍未测的是官方 Editor/游戏是否接受 —— conforms=true **不**等于可交付。

## 4. 测试清单（真实命令与真实结果）

```
py -V:3.12 -I scripts/b61_save_hook.py --check
  → offline_ok=true, 7/7 RVA 签名; blockers: 无 b61 grant
py -V:3.12 -I scripts/b61_save_hook.py --selftest
  → ok=true, 57 checks
node scripts/b61_js_mock_test.js --json reports/b61_save_hook/js_mock_test.json
  → ok=true, 10 cases / 42 assertions
py -V:3.12 -I scripts/b61_official_sample_probe.py selftest            → ok=true
py -V:3.12 -I scripts/b61_frame_profile.py selftest                    → ok=true
py -V:3.12 -I scripts/b61_oracle_bridge.py selftest                    → ok=true, 12 checks
py -V:3.12 -I scripts/b61_frame_profile.py verify --input <官方 18 个>  → 18/18 conforms=true
py -V:3.12 -I scripts/b61_frame_profile.py verify --input <自家 7 个>   → 0/7 conforms
```

selftest 里的 attach 路径全部用 mock frida，**没有真实 attach**：
ready 成功 / 空 hook 拒绝 / 身份不匹配拒绝 / init 抛异常 / detach 失败 / 拒绝覆盖 attach_result，
六种情况都断言了 detach + 锁释放 + 结果落盘。

## 5. 真实阻塞（不是“待恢复”的委婉说法）

1. **Frida 17.26.3 在本机原生层 abort**：`Unable to locate the ntdll loader TLS routines`
   （Windows 10.0.28000 x64）。协调者用 b60 的同后端实际跑出 exit 127，`ready.json` 未生成、
   `events.jsonl` 0 字节、无任何真实命中，并明确**禁止重复 attach**（旧 grant/READY/release 都不豁免）。
   因此 `b61_save_hook.py --attach` 在本机**当前不可用**，状态记 blocked，不是 ready。
2. 无 b61 grant，且 b60 的 grant/release 序列因同一原因暂停。
3. 未安装/未下载任何新依赖（遵守授权）。

## 6. 剩下的工作与建议顺序

1. **最省事的一步（不需要 hook）**：把 §3 的两处 writer 参数（目录帧 checksum+window_log 20、
   DBC 帧 window_log 22）按 `FMF_CONTAINER_INCOMPATIBILITY.md` 的候选 patch 改在**独立工作树**，
   生成产物后用 `b61_frame_profile.py verify` 复核 conformance，再交 b56/Terra 在官方 Editor 里
   **打开并另存** —— 这是唯一能把“偏差”变成“被接受/被拒绝”的路径。
2. 若将来有可用观测后端（不同 Frida 版本或协调者批准的其他方案）：跑一次 Save As，
   用 `b61_oracle_bridge.py observe` 对齐，得到真实命中集与产物哈希。
3. 目录项顺序（官方 18/18 恒为 `*.dbc` → `data update.jpg` → `_data/details.aom`）目前只是观测规律，
   **没有证据**表明读取器依赖它；要证实需要 hook 或编辑器实测。

## 7. 边界声明

- 本目录下所有“符合官方 profile / 逐字节复现帧”都是 **L1/L2**：证明的是编码参数与官方一致，
  **不证明**编辑器或游戏接受该文件。
- 没有 L4，也没有游戏加载测试；不能从“保存成功”“conforms=true”推导赛事行为。
- 用户既有反馈（赛事曾出现）仍属用户反馈，本轮未亲测。

## 8. 给协调者合并时的注意项

1. **`scripts/repository_inventory.py --check` 会报 STALE**（本任务新增 5 个 `b61_*` 脚本）。
   按写入边界，b61 **不能**改共享 `scripts/README.md`，所以留待合并时由协调者统一重跑：

   ```powershell
   py -V:3.12 -I scripts/repository_inventory.py
   py -V:3.12 -I scripts/repository_inventory.py --check
   py -V:3.12 -I scripts/run_regression.py
   ```

2. 新增脚本对共享模块的依赖都是**只读导入**（`modding_editor_fmf_crypto`、`modding_decode_dbc`、
   `modding_read_fmf`、`zstandard`、`cryptography`），未修改任何共享模块。
3. `b61_frame_profile.py` / `b61_official_sample_probe.py` 需要可信本地 `zstandard`：
   脚本内硬编码 `<work-root>\tools\python` 到 `sys.path`，与总线 `DEPENDENCIES.md` 一致，不联网安装。
4. 本任务产生的 `scratch/b61_save_hook/` 与 `reports/b61_save_hook/` 里是研究产物与机读证据，
   不是可交付 FMF；`reports/b61_save_hook/frames/*.json` 含官方/自家样本的 SHA-256，适合入库。

## 9. 语料符合性矩阵（一条命令可复跑）

```powershell
py -V:3.12 -I scripts/b61_frame_profile.py corpus `
  --group "official-user=<home>\Documents\Sports Interactive\Football Manager 2024\editor data" `
  --group "official-b56=<work-root>\fm24_worktree\b56\scratch\b56_cua" `
  --group "selfgen=<work-root>\fm24\reports\editor_fmf::generated/**/*.fmf" `
  --group "repaired=scratch\b61_save_hook\repair::**/*.fmf"
```

实测（2026-11-17）：

| 组 | 符合 profile | 偏差 |
|---|---:|---|
| 官方 用户 Documents 18 个档案 | **18/18** | 无 |
| 官方 b56 GUI 产出 5 个样本 | **5/5** | 无 |
| 自家 `generated/**/*.fmf` 6 个 | **0/6** | `directory_frame_header` 6、`directory_checksum` 6、`directory_window_log` 6、`dbc_window_log` 6、`missing_data_update_jpg` 3 |
| b61 修复产物 4 个 | **4/4** | 无 |

机读：`reports/b61_save_hook/frames/corpus_verify.json`。
`corpus` 在任一组存在不符合项时退出 1 —— 对“故意的负向语料”这是预期行为。

## 10. 文件清单

| 类型 | 路径 |
|---|---|
| CLI / agent | `scripts/b61_save_hook.py`、`scripts/b61_save_hook.js` |
| JS mock 测试 | `scripts/b61_js_mock_test.js` |
| 官方样本结构比对 | `scripts/b61_official_sample_probe.py` |
| 官方帧 profile + 校验 | `scripts/b61_frame_profile.py`（`profile`/`verify`/`corpus`/`selftest`） |
| 容器修复原型 | `scripts/b61_container_repair.py`（`repair`/`selftest`） |
| oracle 桥 | `scripts/b61_oracle_bridge.py`（`plan`/`observe`/`selftest`） |
| 报告 | `reports/b61_save_hook/FMF_CONTAINER_INCOMPATIBILITY.md`、`HANDOFF.md` |
| 机读证据 | `reports/b61_save_hook/{check,selftest,js_mock_test,container_diag}.json`、`frames/`、`samples/`、`oracle/`、`repair/` |
| 进度 | `scratch/b61_save_hook/PROGRESS.md` |
| 修复产物（scratch，不交付） | `scratch/b61_save_hook/repair/**/*.fmf` |

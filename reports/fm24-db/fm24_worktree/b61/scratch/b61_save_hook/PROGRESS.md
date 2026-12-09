# b61 进度（官方 Editor FMF 保存链 hook 与可复用桥）

作用域 `save_hook`。只写本工作树 `scripts/b61_*.py` / `b61_*.js`、`reports/b61_save_hook/`、`scratch/b61_save_hook/`。
官方 Editor 只读；不改 exe、不绕 DRM、不强制成功、不截取凭据、不做 GUI 操作（GUI 只归 b56/Terra）。

## 当前子任务

W3 — 运行期缺陷已修（Frida 17 API / grant schema / 共享锁 / ready 门控 / finally 释放），
等待 b56 给 b61 的 grant；期间继续做离线官方样本对照与桥接口。

## 已完成工作包

### W1 静态证据与目标身份（L3）

- `input/editor.exe`：74,807,296 B，SHA-256 `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`，
  PE32+ x64，ImageBase `0x140000000`，18 段，代码在 `.rdata`/`.reloc`。
- 固定 7 个目标的 RVA + 首字节签名，attach 前逐个校验（换版本就拒绝，不盲挂）：

| 目标 | VA | 角色 | kind |
|---|---|---|---|
| `afe_member_writer` | `0x14408E3B0` | 每成员 40B AES 信封写入（16B key+16B IV） | detail（记录参数指针） |
| `afe_member_reader` | `0x144067A80` | 信封读取：u32 key_len/iv_len + 16B key + 16B IV | detail |
| `afe_cipher_setup` | `0x144068C00` | AES-128-CTR 流建立 | count |
| `envelope_random` | `0x1415F7F50` | 48B 信封状态随机材料（LCG/PCG） | count |
| `afe_fmf_head_parse` | `0x1407C5A20` | `afe.`/`fmf.` 9 字节头接受 + 容器构造 | count |
| `settings_use_fmf_format` | `0x14011D700` | 配置键 `use_fmf_format`/`save_backup_file`/`last_save_folder` | count |
| `container_dir_enum` | `0x1415FF460` | 容器目录枚举（成员名/偏移） | count |

- 静态已知：`afe_member_writer` 的 E8 直接 caller = 0（协调者也已确认），所以真实调用者必须动态栈定位，
  不能仅凭静态猜吗；本 hook 因此把 writer/reader/setup/random 都装上，用真实命中数排序。
- **链区分**：Editor data FMF 保存链 = `afe.` 头 + 40B AES-128-CTR envelope + `fmf.` 目录帧 + `cbd.`/`chcd` payload；
  游戏存档 `.fm` 链（`reports/SAVE_WRITE_PROTO.md`）是另一族格式，本 hook 完全不碰。

### W2 最小观测器（离线可测）

- `scripts/b61_save_hook.js`：观测 agent。0 修改参数/返回值/内存/控制流；路径白名单；按 NUL 截断的窄/宽串读取；
  记录上限 + 采样上限；`rpc.exports.init/summarize/stop`。
  - Frida 17 导出解析阶梯：`Process.getModuleByName(dll).getExportByName(name)` →
    `Module.findGlobalExportByName` → 老静态 API（仅兜底）。每个失败都记进 `errors`，并把命中策略回传，
    所以"解析全空"不可能被伪装成 ready。
  - ready 门控：`mode=all` 要求 fileHooks 与 funcHooks 都非空才 `ok:true`。
- `scripts/b61_save_hook.py`：CLI `--help/--check/--dry-run/--selftest/--attach/--summary-log`，
  `--pid/--module/--mode/--allow-prefix/--max-bytes/--record-cap/--timeout/--lock-wait/--out/--bus/--grant-dir/--lock-dir/--source-root/--editor-exe`。
  - attach 前四道门：exe sha256 pin → b56 grant（`granted_to`+pid+时间新鲜+module_sha256）→ 共享
    `editor_hook.lock`（原子 mkdir，`owner.json{hook,pid,observer_pid,token,acquired_at}`，token 校验释放）→ agent `agent_ready` 非空 hook。
  - `ready.json` 只在 hook 真的装上后才写；`attach_result.json` 默认拒绝覆盖（`--allow-overwrite-result` 可放开一次）。
  - 所有退出路径（含异常）都会 unload/detach/释放锁/写 `attach_result.json` + 总线 `release.json`。
- `scripts/b61_js_mock_test.js`：用 mock Frida 在 `vm` 里跑**真实 agent**，9 个用例 / 37 断言，
  覆盖导出阶梯、路径前缀（`io2` 不得匹配 `io`）、NUL 截断、短映射读取、记录上限、ready 门控、无写入不变量。

### 测试（真实退出码）

```
py -V:3.12 -I scripts/b61_save_hook.py --check      # offline_ok=true, 7/7 签名, 唯一 blocker: 无 grant
py -V:3.12 -I scripts/b61_save_hook.py --selftest   # ok=true, 51 项检查（含 mock-frida attach 路径）
node scripts/b61_js_mock_test.js --json reports/b61_save_hook/js_mock_test.json   # ok=true, 9 用例 37 断言
py -V:3.12 -I scripts/b61_save_hook.py --dry-run --mode all                        # attaches=false, spawns=false
```

selftest 的 attach 路径全部用 mock frida（不接真进程）：ready 成功/空 hook 拒绝/init 抛异常/
拒绝覆盖 attach_result，四种情况都断言了 detach + 锁释放 + 结果落盘。

### W3 官方样本结构对照（离线，L1/L2）

`scripts/b61_official_sample_probe.py`：只读解析官方 `afe.` 归档，产出稳定指纹（容器几何、成员路径集、
明文 SHA-256、`chcd` 字段码/线型直方图），并做结构比对——**不拿归档字节相等当判据**（每成员 AES key/IV
与 Zstd 帧本来就不同）。

已知实测：`b56-oracle-eu-shortname-1407.fmf` 3 成员（.dbc 215B / jpg 14542B / details.aom 124B），
dbc 明文 `03016362642e060000…` = `cbd.` v6 mode0 + Zstd，payload 239B；
其 `chcd` payload **没有** `self` 文件列表，严格解析报 `files/self list not found`，
故仪器降级到 lenient 字段流扫描（22 字段 / 3 个索引字），并在结果里记录 `scan_mode`，
比对时能看到两边口径不同。


### W4 官方 Zstd frame profile（本轮最有价值的离线成果）

`scripts/b61_frame_profile.py` + `reports/b61_save_hook/FMF_CONTAINER_INCOMPATIBILITY.md`。

- 官方 profile（18/18 档案一致）：目录帧 `window_log=20`/wd `0x50`/checksum on/content_size off；
  `.dbc` 成员帧 `window_log=22`/wd `0x60`/checksum on/content_size off；`.jpg`/`.aom` 不压缩。
- **逐字节复现**：目录帧 18/18，`.dbc` 帧 10/18（`from_level(level, window_log=…, write_checksum=1,
  write_content_size=0, write_dict_id=0)` + 16384 chunk stream）。
- `verify` 子命令：官方 18/18 `conforms=true`；自家 7/7 产物**全部不符合**，偏差按名字列出
  （`directory_frame_header` 7、`directory_checksum` 7、`directory_window_log` 7、
  `dbc_window_log` 6、`missing_data_update_jpg` 3）。
- 定位到具体来源：`modding_editor_fmf_write.py:296` 未开 checksum/未设 window_log；
  `modding_encode_dbc.py:224` 未设 window_log；xml2dbc 缺 `data update.jpg` 成员。
- **负证据**：8 个官方 `.dbc` 帧任何参数都复现不出；逐块对比前 5 块与 level-10 逐字节相同、
  第 6 块起分叉 → 官方写入端分块边界随内容变化。所以“归档字节不同”不是 bug 证据。


### W6 修复原型（实证“具体不兼容点”）

`scripts/b61_container_repair.py`（`repair`/`selftest`，selftest ok）只改 writer 参数，不动共享模块：

| 输入 | repair 后 conforms | 结果 |
|---|---|---|
| `世界0.26.2-records-roundtrip.fmf` | ✅ | `.dbc` 明文 95270→**95265 B，与官方 `世界0.26.2.fmf` 的 `.dbc` 明文逐字节相同**（`5ace410d…`） |
| `批量-世界0.3.2-边角看台.fmf` | ✅ | `chcd` payload `517451c3…`(70057 B) **前后不变** |

即该 roundtrip 样本的 DBC 语义本来就正确，不兼容纯属帧参数；重编码后整块明文与官方一致。
`selftest` 覆盖：自家压缩器产出的帧头等于官方 profile、emitted headers 通过官方校验、
目录排序、真实官方样本往返（payload 不变）、拒绝覆盖。

### W5 可复用 oracle 桥

`scripts/b61_oracle_bridge.py`（`plan`/`observe`/`selftest`，12 项检查）：
job 只在“产物存在且是新文件 + 有 SHA-256 + 必需 hook 有真实命中 + agent_ready 非空”时才算 success；
attach、对话框关闭、缺命中、缺产物、日志缺失一律 failed 并给原因。明确写死“不是 headless”。

## 当前状态（2026-11-17 15:15）

**blocked**（真实 attach 被本机 Frida 17.26.3 原生 abort 阻塞，协调者禁止重复 attach）。
离线交付完成，5 套自测全绿：
`b61_save_hook.py --selftest` 57 项、`b61_js_mock_test.js` 10 用例/42 断言、
`b61_official_sample_probe.py selftest`、`b61_frame_profile.py selftest`、
`b61_container_repair.py selftest`、`b61_oracle_bridge.py selftest` 12 项。

## 下一项

1. 需要 hook 才能推进的部分（真实命中集、官方读取器是否校验目录帧 checksum）**阻塞**，
   等协调者给出可用观测后端或明确改用 GUI-only 验证。
2. 可行且不需要 hook：把 §2 的两处 writer 参数候选改动做成独立 patch 描述，
   交给协调者决定在哪个工作树落地，再用 `verify` 复核 conformance。
3. 等 b56/Terra 有时间时，请其用官方 Editor 打开/另存候选产物 —— 这是把“偏差”变成“被接受/被拒绝”的唯一途径。

## 真实阻塞

- **Frida 17.26.3 本机原生 abort**（`Unable to locate the ntdll loader TLS routines`，
  Windows 10.0.28000 x64）。协调者以 b60 同后端实测得到 exit 127、ready.json 未生成、
  events.jsonl 0 字节，并禁止重复 attach（旧 grant/READY/release 均不豁免）。
  因此 `--attach` 当前不可用，状态记 blocked 而不是 ready。
- 无 b61 grant；b60 的 grant/release 序列同样暂停。
- 未安装/未下载任何依赖。

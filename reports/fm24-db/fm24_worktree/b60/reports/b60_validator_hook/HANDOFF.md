# HANDOFF — b60 官方 Editor 验证器观测 CLI（最小可用版）

更新：2026-11-17 14:45 +08:00
工作树：`<work-root>\fm24_worktree\b60`
总线：`<work-root>\fm24\scratch\dispatch_20261117\b60\`

> **当前状态：blocked（Frida 原生后端不可用）。**
> 首次真实 attach 在 `frida.get_local_device().attach(pid)` 阶段原生 abort，
> exit 127，stdout：`(process:16924): Frida-ERROR **: Unable to locate the ntdll loader TLS routines`。
> 会话未建立、`ready.json`/`summary.json` 未产生、`events.jsonl` 0 字节、Editor 7652 仍存活。
> 记录：`b60/native_abort_20261117_1430.json`；`b60/release.json`（`released:true, detached:null, hook_was_ready:false, native_abort:true`）。
> CLI 已加入 backend guard：该记录存在时 `--pid/--grant` 路径直接 rc=1 拒绝再次 attach。**未再做任何 Frida 尝试。**

## 1. 交付物

| 文件 | 作用 |
|---|---|
| `scripts/b60_validator_hook.py` | CLI：`--help/--check/--selftest/--pid/--module/--out/--timeout/--grant`；默认离线，不 attach；含 native-abort backend guard |
| `scripts/b60_validator_hook.js` | Frida agent：只观测，attach 前逐目标核对 64 字节签名，指针读取限长，事件限额 |
| `scripts/b60_static_evidence.py`（既有，未改） | L3 静态证据生成器（身份/RVA/签名/反汇编/消息串） |
| `reports/b60_validator_hook/static_evidence.json`（既有） | JS/Python 双方共同引用的签名真源 |
| `scripts/b60_editor_oracle.py` | **非 Frida** 文件式 oracle 桥：`submit/poll/verify/--check/--selftest`，走总线请求 + 官方 UI 结果 + 导出 XML 核对 |

无新增第三方依赖；只用 `frida`（已装 17.26.3）+ 标准库。Python 固定 `py -V:3.12 -I`。


## 2. 安全约束（实现层）

- 不 spawn 进程，只 attach 已存在的 PID。
- 不写进程内存，不 `Interceptor.replace/revert`，不改参数/返回值，不落盘 patch，不绕 DRM。
- `--check`/`--selftest` 不接触任何真实进程；真 attach 必须同时具备 `--grant` 与 `editor_hook.lock`。
- 所有指针读取 `Memory.readByteArray` 限长（≤512 字节），`Process.findRangeByAddress` 预检，`try/catch` 兜底；失败写 `msg_reason`（`null`/`unmapped`/`read_failed`/`not_printable`…）而不是抛错。
- 事件限额：agent 内全局 500 / 单目标 200；磁盘 JSONL 最多 3000 行；溢出只计数。
- 反汇编/退栈只在单目标前 25 次事件内取（`Thread.backtrace` FUZZY，best-effort），热函数不会无界打日志。

## 3. 目标集（最小 5 个，全部来自 `static_evidence.json`）

| id | RVA | required | 角色 |
|---|---|---|---|
| `error_helper` | `0x809040` | 是 | 通用错误/消息发射器，arg2 窄字符串候选 |
| `standard_test_ui_entry` | `0x128a0` | 是 | 标准测试 UI 命令分发（验证运行边界） |
| `test_db_gate` | `0x9cf00` | 否 | 数据库前置门槛 |
| `test_leagues_gate` | `0x464a0` | 否 | 联赛前置门槛 |
| `test_executor` | `0x415a0` | 否 | 通用测试执行器（低置信） |

任一 required 目标在运行时签名不符 → 整次拒绝安装（`verdict=hook_install_failed`），不会盲 hook。

## 4. 互斥锁协议（b60/b61 共用）

- 路径：`<work-root>\fm24\scratch\dispatch_20261117\editor_hook.lock`
- 形式：**目录**（`mkdir` 原子独占创建，Windows 上比文件锁可靠）
- owner：`editor_hook.lock\owner.json` = `{hook, pid, observer_pid, token, acquired_at}`
- 释放：仅当 `owner.json.token == 自己 token` 才删 owner.json 再 rmdir；非 owner 绝不删除
- 争用：默认非阻塞，冲突即 `rc=1` 并报 holder `hook/pid/observer_pid/age`
- 陈旧回收：仅当 `observer_pid` 进程已不存在且目录 mtime > 900s，才 `os.replace` 到 `editor_hook.lock.stale-<ts>` 后重试

## 5. 产物结构

运行目录（`--out`，必须不存在，拒绝覆盖）：

- `ready.json` — **仅在** attach 成功 + `init` RPC 返回 `ok:true` + 至少一个 required hook 装上后写；含 `agent_ready:true`、`attached:true`、`hooks[]`。不是 attach 成功就写。
- `events.jsonl` — 一行一个事件：`{seq, ts, pid, tid, arch, target, kind, caller_rva, msg, msg_va, msg_id, msg_bytes, msg_truncated, msg_reason, frames?, retval?}`
- `summary.json` — `verdict` / `signature_check[]` / `hooks[]` / `counts` / `messages` / `agent_stats` / `jsonl_events` / `jsonl_overflow` / `lock`
- `observer.log` — 人类可读时间线，含 `B60_READY` 与 `B60_DETACHED`

总线释放：`<work-root>\fm24\scratch\dispatch_20261117\b60\release.json`（`safe_to_grant_next:true`，供 b56 放行下一通道）

`summary.verdict` 语义：`observed_events`（有事件）/ `attached_no_events`（hook 装好但没触发）/ `hook_install_failed`（运行期签名漂移）/ `attach_failed`（Frida 会话错误）。

## 6. 真实测试结果（本机实际 rc）

| 命令 | rc | 结果 |
|---|---|---|
| `--help` | 0 | 参数与安全说明完整 |
| `--check` | 0 | js 安全 lint PASS；evidence 5 项 PASS；5 目标签名齐全；editor.exe sha256 匹配基线；`node --check` PASS |
| `--selftest` | 0 | 26 项 PASS（mock Frida 消息解析、JSONL 逐行、grant 接受/错PID/过期/错sha/错granted_to 拒绝、锁互斥/非 owner 不可抢/释放后可再抢、summary/release 结构、超长消息不抛异常） |
| 真实 attach（run_001） | 127 | **失败**：Frida 原生 abort `Unable to locate the ntdll loader TLS routines`；无 ready/summary，events 0 字节 |
| backend guard（有 abort 记录时 attach） | 1 | 拒绝并打印已知错误与记录路径，未创建 run 目录 |

附加拒绝路径实测（未 attach、无产物）：`--out` 越出 b60 树 rc=2；`--out` 已存在 rc=2；过期 grant rc=1；`granted_to=b61` rc=1；`--pid 4` rc=1。

修正记录：
- `js_safety_lint` 原先会命中注释里的 `Memory.write`/`Interceptor.replace` 字样 → 改为先剥离 `//`、`/* */` 与字符串字面量再匹配。
- 本机 `frida 17.26.3` **没有** `Script.exports_sync`（`dir(frida.core.Script)` 实测只有 `exports` / `list_exports_sync`）→ 统一走同步 `script.exports` facade（`rpc()` 辅助函数）。

## 6b. Frida 原生 abort 诊断（只读，无重试）

- 主机：Windows 10.0.28000（`platform.win32_ver` 报 11/10.0.28000），ntdll.dll 10.0.28000.3501。
- 失败点在 Frida 原生库加载 TLS helper：`_frida.pyd` 内字符串 `Unable to locate the ntdll loader TLS routines`
  与 `LdrLockLoaderLock`/`LdrUnlockLoaderLock`/`Too many static-TLS modules mapped into the target` 同簇，
  属于 gum 的 Windows module-resolver / TLS 注入路径，在本版 ntdll 布局上找不到预期例程。
- 结论：**不是** 目标 RVA/签名/ABI/权限问题（那会走 `--check` 或脚本内签名拒绝），而是本机 Frida 与
  Windows build 10.0.28000.3501 的兼容性失败；同一 PID 只用 `OpenProcess` + `QueryFullProcessImageNameW`
  的只读核验是成功的（editor.exe / x64 / 非 WOW64 / sha256 匹配）。
- 未采取：下载其他 Frida 版本、frida-gadget、注入式替代、多次重试。均需协调者明确授权。
- 可选后续（需授权，未执行）：换用与 28000 兼容的 Frida 版本或 frida-gadget（需安装），
  或改用非注入路线（ETW/Procmon 只读跟踪、官方 UI + 导出 XML 结果桥，即 `b60_editor_oracle.py`）。

## 6c. b60_editor_oracle.py（非 Frida 桥，离线已验证）

文件式协议，不 hook、不驱动 GUI：

| 命令 | 作用 |
|---|---|
| `submit --input-fmf <path>` | 往 `b60/requests/` 写 `b60-oracle-<ts>.json`，含 input sha256、UI 步骤、响应 schema、安全声明 |
| `poll --request <json> [--timeout]` | 等 `b60/responses/<id>.json`；结果态 `verified_pass/verified_fail/cancelled/timeout/unknown` |
| `verify --response <json>` | 校验 export 存在性+sha256+XML 根/子标签计数，并要求 `status=completed` 且 zone 全绿 |
| `--check` / `--selftest` | 离线；selftest 30 项 PASS |

selftest 覆盖：zone 文本解析（3/3、2/3、None、大小写/空格）、真实 b56 XML 解析（verified 与 reopened
字节一致，即真实 L4 证据）、submit→假 operator response→poll→verify 闭环、篡改哈希拒绝、
`status=failed` 拒绝、`status=cancelled` 拒绝、poll 超时明确标记。

已发出请求：`b60/requests/b60-oracle-20261117T144354.json`（输入 `b56-invitation-v2-verified-1356.fmf`，
sha256 `31f0b612…dad9`）。**live 闭环 pending：b56/STOP 已下，Terra 停止，未执行。**


## 7. 未做 / 限制

- **未完成 hook 实机命中（L4 hook = 未完成）**：Frida 后端原生 abort，`ready.json` 从未产生。
  现有最高证据为 L3 静态 + L1 离线工具 + b56 自身已完成的一次官方 3/3 验证与 FMF 重开 XML 字节一致。
- `error_helper` 第二参数按窄字符串（latin-1）尝试读取；非字符串时返回 `msg_reason=not_printable` 并附 `msg_hex_prefix` 前 32 字节，不做语义猜测。
- `test_executor` 置信度低，仅作上下文，required=false。
- `b60_editor_oracle.py` 不是 hook、不是 headless 验证器：结果依赖操作员如实记录 UI 文本与导出文件。
- 真实 3/3 + reopened XML 由 b56/Terra 采集（users' CUA），b60 未亲测；b60 只离线复用这些文件做结构与哈希核对。

## 8. 下一步（按优先级）

1. **Frida 后端**（blocked）：需协调者授权换后端（兼容 28000 的 frida / frida-gadget）或改用 ETW/Procmon 只读方案。
   未获授权前不重试，`native_abort_20261117_1430.json` 保持存在即持续拦截。
2. **oracle 桥**：等 CUA 恢复后由操作员响应 `b60-oracle-20261117T144354.json`，跑 `poll` + `verify` 完成一次真实闭环。
3. 无效规则第二跑（已知失败结果集），验证 `verified_fail` 分支。
4. 视命中情况再加 `league_requirements_test`(0x5f0747) / `stage_duplicate_check`(0x981550) / `change_apply`(0x14eb608)
   —— 仅在 Frida 恢复后有意义。


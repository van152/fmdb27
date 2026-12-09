# b60 PROGRESS — 官方 Editor 验证器 hook（scope=validator_hook）

工作树：`<work-root>\fm24_worktree\b60`
总线：`<work-root>\fm24\scratch\dispatch_20261117\b60\`
主树只读源：`<work-root>\fm24\`

## 当前子任务

W3 = **blocked（Frida 原生后端不可用）** + 非 Frida oracle 桥已交付（离线验证，live 闭环 pending）。

首次真实 attach 在 Frida 原生层 abort：exit 127，`Unable to locate the ntdll loader TLS routines`；
会话未建立，无 ready/summary，events 0 字节；Editor 7652 存活；锁已按 owner token 清理。
记录 `b60/native_abort_20261117_1430.json`，`b60/release.json` 标 `native_abort:true`。
CLI 已加 backend guard：该记录存在时拒绝再次 attach（rc=1）。
Terra 已由 b56/STOP 停止；旧 READY 请求已 `status=REVOKED`。

## 已确认输入事实

- Editor：`<steam-lib>\steamapps\common\Football Manager 2024 Editor\editor.exe`
  sha256 `b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`；PID7652 只读核验 x64/非 WOW64。
- 主机 Windows 10.0.28000；ntdll 10.0.28000.3501。
- Python 3.12.10 + frida 17.26.3 + node v24.14.0。**frida 17.26.3 无 `Script.exports_sync`**，用 `script.exports`。
- 静态锚点：error helper `0x809040`；标准测试链 `0x128a0 → 0x9cf00 → 0x464a0 → 0x415a0`。

## 交付

| 文件 | 状态 |
|---|---|
| `scripts/b60_validator_hook.py` | 完成（离线可用；backend guard 生效） |
| `scripts/b60_validator_hook.js` | 完成（签名核对/限长读取/事件限额） |
| `scripts/b60_editor_oracle.py` | 完成（submit/poll/verify，非 Frida） |
| `reports/b60_validator_hook/static_evidence.json` | 既有，未改 |
| `reports/b60_validator_hook/HANDOFF.md` | 已更新到 W3 |

## 真实测试结果

| 命令 | rc |
|---|---|
| `b60_validator_hook.py --help / --check` | 0 / 0 |
| `b60_validator_hook.py --selftest` | 0（26 PASS） |
| `b60_validator_hook.py` attach 配合 abort 记录 | 1（拒绝，未建 run） |
| 拒绝路径：越界 out / 已存在 out / 过期 grant / 错 granted_to / 错 pid | 2 / 2 / 1 / 1 / 1 |
| `b60_editor_oracle.py --help / --check` | 0 / 0 |
| `b60_editor_oracle.py --selftest` | 0（30 PASS） |
| 真实 attach run_001 | **127 原生 abort** |

## 下一项

1. 需协调者授权才尝试替代后端（兼容 28000 的 frida/gadget、ETW/Procmon）；未授权不重试。
2. CUA 恢复后：操作员答复 `b60/requests/b60-oracle-20261117T144354.json` → `poll` → `verify`。
3. 无效规则第二跑，覆盖 `verified_fail`。

## 真实阻塞

- Frida 在本机不可用（原生 TLS 解析失败），非目标 RVA/签名/权限问题。
- b56/STOP：Terra 停止，live 闭环未执行。

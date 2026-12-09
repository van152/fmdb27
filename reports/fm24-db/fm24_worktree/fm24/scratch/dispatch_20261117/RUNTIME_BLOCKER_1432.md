# 首次真实 hook 运行阻塞 — 2026-11-17 14:32 +08:00

## 实际执行

协调者依据 Terra 已签发的 `b56/grants/b56-grant-b60-1426.json`，执行：

```text
py -V:3.12 -I <work-root>/fm24_worktree/b60/scripts/b60_validator_hook.py --pid 7652 --grant <work-root>/fm24/scratch/dispatch_20261117/b56/grants/b56-grant-b60-1426.json --out <work-root>/fm24_worktree/b60/scratch/b60_validator_hook/runs/run_001 --timeout 180
```

原生进程在Frida附加阶段崩溃，退出127：

```text
[2026-11-17T14:30:37+08:00] attaching pid=7652 module=<steam-lib>\steamapps\common\Football Manager 2024 Editor\editor.exe
(process:16924): Frida-ERROR **: Unable to locate the ntdll loader TLS routines
```

- 本机 Frida17.26.3，Windows10.0.28000 x64，Python3.12 -I。
- **ready.json未生成，events.jsonl为0字节，summary.json未生成；没有任何真实函数命中。**
- Editor PID7652在运行，未由协调者关闭/重启；Terra未收到ready前不应点击测试。
- 失败在底层Frida原生初始化，不是Python异常，finally未运行，留下自有锁。

## 恢复动作

核对observer16924已死、Editor7652仍活；把锁owner完整保存在 `b60/native_abort_20261117_1430.json` 后，仅删除该token对应owner.json和空锁目录，未递归删除。`b60/release.json`明确标记native_abort、hook_was_ready=false，不冒称正常detach成功。

已通知Terra/b61暂停同一Frida后端重复附加；不自动下载/安装新版工具，不绕过系统/进程保护，不修改Editor二进制。b60实现代理只读诊断替代可用路径。

## 与既有成果区分

- b60离线26项自测与b61修订版51项自测/JS37断言是工具L1检查，不证明此机能附加。
- Terra先前官方3/3验证、另存和重开XML byte-equal仍是真实独立结果，不因hook失败撤销。
- 两个官方hook/纯命令调用桥 **当前均未运行验收**。
- XML字段差分、table56官方单变量oracle、人员解析可继续离线推进。

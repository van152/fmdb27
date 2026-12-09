# W4-15 — XML → FMF → 回验 全 CLI 流程

## 做了什么

把原来分散的三段（离线解析、`w4_06` 无头验证、产物检查）串成一条命令：

```
py -V:3.12 -B scripts/w4_15_pipeline.py <check|build|verify|install|report|selftest> …
```

| 子命令 | 作用 | 是否启动 editor.exe |
|---|---|---|
| `check` | 离线体检 XML/FMF：改动分布、删除记录、重复标量、悬空 UID、大洲不一致、`crgt` 名单长度 | 否 |
| `build` | 体检 → 导入 → 准备规则 → 模拟 3 赛季 → 存 `.fmf`/`.xml` → 离线回验 → 可选二次真机回验 | 是 |
| `verify` | 离线回验 `.fmf`：容器类型、成员、变更条数、与源 XML 比对、SHA-256 | 否 |
| `install` | 复制到 editor data，同名先备份，需 `--yes` | 否 |
| `report` | 打印最近一次 build 报告 | 否 |
| `selftest` | 依赖、样例 XML/FMF、报告模板自检 | 否 |

`build` 在 `--out-dir` 下产出 `<名字>.fmf`、`<名字>.已验证.xml`、`build_report.json`、`build_report.md`。

## 顺手修掉的三个真问题

1. **卡死没有诊断**：`w4_06` 原来只有 `ready` 一个事件，之后静默等到超时。现在每 10 秒发心跳（阶段、进程是否存活、可见窗口标题），超时结果里带 `timed_out` / `last_stage` / `windows`。
2. **编辑器单实例导致假死**：已有一个 `editor.exe` 时，第二个进程会停在启动阶段，永远等不到 `load_database`。现在启动前检测并直接报错退出（退出码 2），不再白等 3 分钟；两次连续运行之间会等上一次进程真正退出，避免 `--reverify` 误判。
3. **PASS 证据会被下一次失败覆盖**：`last_verify_result.json` 每次运行都重写，11-29 那次成功的结果已经被 12:52 的超时记录覆盖，仓库里现在找不到任何 `import_ok: true` 的结果文件。现在每次运行额外写一份 `scratch/w4_06_headless_tester/results/verify_<时间戳>.json`，历史不再丢。

## 验证证据（离线）

- `w4_15_pipeline.py selftest` → 8/8 PASS
- `w4_06_headless_rule_tester.py --selftest` → 7/7 PASS
- 对 `世界v1.2(原版).xml`：10,963 条改动，14 个 files，无阻塞项
- 对 `世界_FM27_已验证可开档.fmf` + 源 XML：`afe8`、10,667 条，与源 XML 一致
- 用假引擎跑通 `build` 的报告生成链路：PASS，产物与 `build_report.md` 正常落盘

## 还没做的

真机全流程这次没有跑：当前有一个 `editor.exe`（PID 27880，12:31 启动）正在使用中，按安全约束不关闭用户的编辑器。关掉之后执行：

```
py -V:3.12 -B scripts/w4_15_pipeline.py build "Y:\oak_\Documents\Sports Interactive\Football Manager 27\editor data\世界v1.2(原版).xml" --out-dir scratch/w4_15_pipeline/out/v12
```

预期 1 分钟左右真机 + 1 分钟回验，产出 `.fmf` 与报告。

## 边界

- 真机结论只覆盖「官方编辑器能导入、规则能准备、3 赛季能模拟、错误向量为空」，不等于游戏内玩法全部正确。
- 原生函数地址绑定当前 `editor.exe`（0.9.58.0）；换版本后需重新核对，脚本会以导入失败或超时如实报错。

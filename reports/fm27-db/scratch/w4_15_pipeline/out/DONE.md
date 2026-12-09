task=w4_15 (XML -> FMF -> 回验 全 CLI 流程) status=code_complete, live_run_blocked

- [x] scripts/w4_15_pipeline.py：check / build / verify / install / report / selftest
- [x] scripts/w4_06_headless_rule_tester.py：心跳与超时诊断、单实例检测、--selftest、--report
- [x] w4_06 每次运行额外保留 results/verify_<时间戳>.json，避免 PASS 证据被后续失败覆盖
- [x] docs/FM27_FMF_LEAGUE_GUIDE.md：新增第 4 节「全 CLI：XML → 官方验证 → .fmf → 回验」
- [x] 离线自检 8/8 PASS；w4_06 自检 7/7 PASS
- [x] 对 世界v1.2(原版).xml 体检：10,963 条改动，无阻塞项
- [x] 对 世界_FM27_已验证可开档.fmf：10,667 条，与源 XML 一致
- [ ] 真机 build：等待关闭正在运行的 editor.exe（PID 27880）后执行

备注：本次未启动 editor.exe，未向 <game-root>\ 或用户真实文档目录写入任何字节。

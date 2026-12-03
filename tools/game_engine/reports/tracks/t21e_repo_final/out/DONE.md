# T21E 完成记录

- 整理主报告中的插件加密误判，追加 T21 证据摘要与轨道入口。
- 更新 `scripts/run_all_selftests.py`，最终固定纳入 T21 与 T21A/B/C 及仓库审计。
- 新建 `tracks/README.md`、根 `README.md`、`reports/INDEX.md` 和 `reports/HOUSEKEEPING.md`。
- 新建 `work/README.md`，说明 `sidx.pkl` / `xref.pkl` 是可再生缓存；未删除缓存或分析产物。
- 清理发现的仓库根 `NUL` 杂项；未发现 `__pycache__`。
- 未写入 T21B/C/D 姊妹目录或脚本，未改共享 `lib/`。
- 审计：`py -V:3.12 -B scripts/t21d_repo_audit.py --selftest`。
- 回归：`py -V:3.12 -B scripts/run_all_selftests.py`；实际结果记于 `logs/run_all_final.txt`。
- 最终回归不跳过缺失脚本；研究覆盖范围另见各轨道报告。

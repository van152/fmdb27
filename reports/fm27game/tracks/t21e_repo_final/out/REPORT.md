# T21E：全仓库收尾整理与一致性验收

## 目标与边界

本轨只做目录索引、文档一致性、回归入口和缓存说明；不重做分析、不改任何姊妹轨道文件。工作范围仅限 `<fm27game>`。外部游戏安装目录保持只读；未启动游戏、未调试、未作 DRM 绕过。没有修改 `tracks/t21b_attr_space/`、`tracks/t21c_training_growth/`、`tracks/t21d_ca_pa/`，也没有修改共享 `lib/`。

## 完成项

1. `reports/FM27_GAME_MASTER_REPORT.md`：移除“插件含加密节区、只能读导出表”的错误判断，补入基于 T21 证据的 DLL 画像、函数/字符串/RIP 引用统计、属性与训练 ID 空间、模块窗口和构建路径信息；总览链接指向真实回归日志和轨道索引。
2. `scripts/run_all_selftests.py`：加入 `t21_plugin_internals.py` 和本轨审计脚本；并行写入期间曾动态发现 T21A/B/C；最终交付使用固定清单，缺项即报错。
3. `tracks/README.md`：根据已有 `out/DONE.md` 建立轨道清单；逐条给出目录、主题、验收入口、报告链接和完成状态。目录/报告链接由 `scripts/t21d_repo_audit.py --selftest` 检查。
4. 根 `README.md`、`reports/INDEX.md`、`work/README.md`：补齐项目定位与红线、导航索引和缓存重建说明。
5. `reports/HOUSEKEEPING.md`：记录 `work/` 及各 `tracks/*/out/` 的体积快照，列出超过 20 MB 的文件、再生方式及保留建议。所有现有分析产物均保留；`sidx.pkl` 与 `xref.pkl` 只标记为可再生缓存。
6. 检查临时文件：未发现 `__pycache__`；发现一个 69 B 的仓库根 `NUL` 杂项文件并清除。没有删除分析产物。

## 验收

- 单轨：`py -V:3.12 -B scripts/t21d_repo_audit.py --selftest`
- 全量：`py -V:3.12 -B scripts/run_all_selftests.py`
- 全量输出：`logs/run_all_final.txt`；实际通过数、总数和退出码以日志末尾 `SUMMARY` / 最终进程结果为准。

审计自检从主报告、轨道索引、回归入口和根 README 读取现场文件，并检查轨道目录及链接目标存在；不以预制 JSON 代替一致性验证。
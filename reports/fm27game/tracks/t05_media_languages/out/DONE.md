# T05 DONE

Track 05（媒体/语言深度挖掘）已完成。

- 源码：`scripts/t05_verify.py`（支持 `--build` / `--selftest`）
- 产物：`tracks/t05_media_languages/out/` 下 `media_logic_catalog.json`、`hidden_events_and_settings.json`、`languages_fmf_spec.json`、`REPORT.md`、本文件
- 关键结果：`media.fmf` 651 成员（515 XML）全部解析且字节级往返；52 成就、443 筛选字段、7 平台设置差异、4 套 versus 模板；`languages.fmf` 26 成员 / 21 语言 / 4,173,576 词条，`.ltc` 多帧 zstd + 索引格式已逆向并验证
- 验证：`py -V:3.12 -B scripts/t05_verify.py --selftest` → `T05 selftest OK: 6/6 archives verified, 3/3 JSON products consistent, RC=0`
- 源目录 `<steam-lib>\steamapps\common\Football Manager 27` 全程只读，未运行游戏、未触碰反作弊。

# W4-03 交接（partial / L4=0）

| 实测命令 | 退出码 | 通过范围 |
|---|---:|---|
| `py -V:3.12 -B scripts/w4_03_user_fmf_xml.py --selftest` | 0 | 22 档诊断 XML 的 CBD 明文完全一致；容器识别；浮点碰撞反例 |
| `py -V:3.12 -B scripts/w4_02_dbc_fmf_codec.py --selftest` | 0 | 22 档 v5/v6 明文与 1,340 个 v4 成员闭合 |
| `py -V:3.12 -B scripts/w4_01_league_builder.py --selftest` | 0 | SQLite/基础规则候选、资源预览回读、非法输入阻断 |
| `py -V:3.12 -B scripts/w4_01_fm24_migrator.py --selftest` | 0 | XML 预览回读、CBD v5/v6 删除与变型 4CC 检出和阻断 |

四项通过不等同于完整 L3 验收。用户 FMF、标准 XML 语料级无损、`02 01 xml.`、高级/洲际规则及二进制迁移写入依然 held。VA、实样和证据界限见同目录 `REPORT.md` 与三个 JSON。

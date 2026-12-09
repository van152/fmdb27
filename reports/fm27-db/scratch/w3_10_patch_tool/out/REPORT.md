# W3-10 — FM27 声明式安全补丁器 CLI 实测报告

## 1. 工具概述

- 脚本：`scripts/w3_10_patch_tool.py`
- 示例补丁：`docs/examples/sample_patch.json`
- 输出根目录：`scratch/w3_10_patch_tool/out/<run_name>/`
- 受理目标（4 大位级无损回写引擎复用）：
  1. `lang_db` / `lang_db_general` — 变长中/英文译名修改 + 整档重打包（`w1_05_lang_db.py`）
  2. `summary.dat` — 字段级摘要修改 + 无损重编码（`w3_03_summary_l3.py`）
  3. 79 张编号表（`server_db.dat` / `client_db.dat`）成员级字段修改（`w3_01_table_roundtrip.py` + `w2_01_fm27_reader.py`）
  4. `pl_hist_*` / `non_pl_hist_*` 历史履历记录字节手术 + Seekable Zstd 重打包（`w1_04_history_db.py`）

## 2. 安全边界（严格遵守）

| 红线 | 实现 | 实测结果 |
|---|---|---|
| 严禁修改 `<game-root>\` 原盘 | `--out` 必须不在 `<game-root>\` 下，否则拒绝并退出码 `2` | `--out "<game-root>\forbidden"` 被拦截，rc=2 |
| 输出默认隔离沙箱 | 默认写入 `scratch/w3_10_patch_tool/out/<run_name>/` | 实测写入 `scratch/w3_10_patch_tool/out/selftest_patched/` |
| 禁止启动 editor.exe / fm.exe | L4=0，不启动任何游戏/编辑器进程 | 未启动 |
| 禁止触碰其他并行任务 | 仅写 `scripts/w3_10_patch_tool.py` 与 `scratch/w3_10_patch_tool/` | 未碰 w2_*/w3_08*/w3_09*/ext1_* |
| 输入 `.dat` 只读 | 仅读取 `cfg.DB_DIR` 下的原档案，不写回 | 只读 |

## 3. 4 大目标实测修改前后对照表

使用示例补丁 `docs/examples/sample_patch.json`，写入 `scratch/w3_10_patch_tool/out/selftest_patched/`，全部经独立回读 + 未改区域逐字节一致校验。

| # | 目标 | 定位 | 修改前 | 修改后 | 回读校验 | 未改区域 |
|---|---|---|---|---|---|---|
| 0 | `lang_db` | `lang_db.dat` 语种 1000002 / 表 3 / dbid 680 / 槽 0 | 曼联足球俱乐部 | 曼彻斯特联足球俱乐部（补丁演示） | ✅ 命中新值 | 其余 399 成员压缩帧与原文件逐字节相同；全部 diff == 0 |
| 1 | `summary` | `summary.dat` section `nations` / uid 5 / `field_at_148` | 501 | 999 | ✅ 命中新值 | 编码幂等（encode(decode(new)) == new）；深度对比仅目标字段 1 处差异 |
| 2 | `table` | `server_db.dat` 表 3 / uid 680 / 路径 `6` | Manchester United | Manchester United (Patched) | ✅ 命中新值 | 目标表重打包后其他成员压缩帧与原文件逐字节相同；回读重编码等于成员字节 |
| 3 | `history` | `pl_hist_dt.dat` person_uid 28049320（Harry Kane） / row 0 / `goals` | 0 | 99 | ✅ 命中新值 | 解压后数据仅 1 字节变动（0x78944586，行基址 0x78944580 + 字段偏移 6），其余行与原文件逐字节相同；长度不变 |

哈希对比（完整 SHA-256 见 `patch_manifest.json`）：

| 文件 | 原 SHA-256 | 新 SHA-256 | 字节差 |
|---|---|---|---|
| lang_db.dat | `16433fc61fb192d3c05d73cdeec70fe79af026e2825815835fc6ff88ed3a53ea` | `5e9b621c1cbc0112c16ede62dcb82b2bcdad2d9083aacd05812849e7f9d2c113` | -6 |
| summary.dat | `b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841` | `3ac34d4001312fdd028dcf58fb2827865500f84f1663d40dbd47dfa90511acef` | +0 |
| server_db.dat | `6704314a35f5fa578080d55302cffc3ee8e656c390430984a89e30aa97b736a0` | `081929f2fb24d2754e14038aef2c3b031c434251c68a886a8619c465d937c09f` | +125 |
| pl_hist_dt.dat | `003ae4278075bd38cd416a38c02ad729025b5cf6bdcead9cabee94373bd0e945` | `fc58ea88520dd1e78f40fa40077c4b4788affb335400dccd9d6ba19ee4cef724` | +10947969 |

说明：`pl_hist_dt.dat` 的字节差增大是因为 Seekable Zstd 流被整体重压缩（各 4096B 分帧重算），这是与 `w1_04_history_db.py` 手术逻辑一致的行为；**解压后逻辑内容仅 1 字节变动**，已通过回读逐字节核证。

## 4. CLI 用法

```powershell
py -V:3.12 -B scripts/w3_10_patch_tool.py --help
py -V:3.12 -B scripts/w3_10_patch_tool.py validate docs/examples/sample_patch.json
py -V:3.12 -B scripts/w3_10_patch_tool.py apply docs/examples/sample_patch.json --out scratch/w3_10_patch_tool/out/myrun
py -V:3.12 -B scripts/w3_10_patch_tool.py inspect-patch scratch/w3_10_patch_tool/out/myrun
py -V:3.12 -B scripts/w3_10_patch_tool.py --selftest
```

退出码：`0=成功 / 1=校验失败 / 2=参数或致命错误（含安全红线拦截）`。

## 5. 验收标准

- `--help` 清晰中文帮助，退出码 0：✅
- `validate` 校验语法、目标存在性、输出路径安全，输出修改前→后预览表，不写文件：✅
- `apply` 强制校验 `--out` 不在 `<game-root>\` 下；按 target 调用对应已验收引擎；独立回读验收（目标命中新值、diff == 0、未改区域逐字节一致）；生成 `patch_manifest.json`（原/新 SHA-256、字节差、每条 patch before/after 与校验结果）：✅
- `inspect-patch` 读取 manifest 并以人类可读表格展示：✅
- `--selftest` 对 4 大目标全流程 validate→apply→回读→inspect-patch 全部通过，退出码 0：✅
- `--selftest` 额外测试 `--out "<game-root>\forbidden"` 被拦截并返回非 0：✅（rc=2）

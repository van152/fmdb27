# W3-10 — FM27 声明式安全补丁器 CLI（`scripts/w3_10_patch_tool.py`）

> **目标**：基于本仓库已验收提交的四大位级无损回写引擎（`w1_05_lang_db.py`、`w3_01_table_roundtrip.py`、`w1_04_history_db.py`、`w3_03_summary_l3.py`），打造一款面向真实玩家与 MOD 制作者的 **FM27 声明式 JSON 补丁器 CLI**——用户写一个简洁的 JSON 补丁清单（改俱乐部/联赛/国家中文或英文译名、改编号表字段、改球员历史履历、改 `summary.dat` 摘要字段），一键输出隔离沙箱内的修改版 `.dat` 档案，并自动完成独立回读 + 未改区域逐字节一致校验 + 变更差异报告！

## 0. 严格边界与安全红线

1. **严禁修改 `<game root>/...` 原盘任何文件**！全部输出默认写入 `scratch/w3_10_patch_tool/out/<run_name>/`（或用户显式指定且校验绝不在 `<game root>/` 下的输出目录；如果用户 `--out` 指向 `<game root>/`，必须直接报错退出码 `2` 拒绝执行！）。
2. **禁止启动 `editor.exe` / `fm.exe`**（L4=0）。
3. **禁止触碰其他并行任务的脚本/目录**（不要改 `w2_02*` / `w2_03*` / `w3_08*` / `w3_09*` / `ext1_*`）。
4. **复用已验收提交的模块**：
   - `scripts/fm27_config.py`
   - `scripts/w1_05_lang_db.py`（语言库 800 成员，含变长中/英/日/韩译名修改与整档重打包）
   - `scripts/w3_01_table_roundtrip.py` & `scripts/w2_01_fm27_reader.py`（79 张编号表成员级修改与无损重编码）
   - `scripts/w1_04_history_db.py`（`pl_hist_*` / `non_pl_hist_*` 历史履历记录修改与 Seekable Zstd 整档重打包）
   - `scripts/w3_03_summary_l3.py`（`summary.dat` 字段级无损修改与重编码）

---

## 1. JSON 补丁清单格式（Schema）

设计清晰直观的 JSON 补丁格式（并提供示例文件 `docs/examples/sample_patch.json`）：

```json
{
  "name": "my_fm27_demo_patch",
  "description": "FM27 声明式安全补丁演示",
  "patches": [
    {
      "target": "lang_db",
      "archive": "lang_db.dat",
      "lang_id": 1000002,
      "table_id": 3,
      "dbid": 680,
      "slot": 0,
      "new_value": "曼彻斯特联俱乐部（补丁演示）"
    },
    {
      "target": "summary",
      "section": "clubs",
      "uid": 680,
      "field": "name",
      "new_value": "Manchester United (Patched)"
    },
    {
      "target": "table",
      "side": "server",
      "table_id": 3,
      "uid": 680,
      "path": "0/1",
      "new_value": "Man Utd Demo"
    },
    {
      "target": "history",
      "family": "pl_hist",
      "person_uid": 28049320,
      "row_index": 0,
      "field": "goals",
      "new_value": 99
    }
  ]
}
```
> 注意：请先核对 `w1_05_lang_db.py`、`w3_03_summary_l3.py`、`w3_01_table_roundtrip.py`、`w1_04_history_db.py` 的真实字段名与函数签名，让 JSON schema 与真实模块 100% 对齐，不要硬编不存在的字段名！

---

## 2. CLI 子命令设计（`scripts/w3_10_patch_tool.py`）

1. `--help`：清晰中文帮助信息，退出码 `0`。
2. `validate <patch.json>`：校验补丁清单语法、目标存在性、输出路径安全检查，打印将要修改的“修改前 → 修改后”预览表（不写文件）。
3. `apply <patch.json> --out <dir>`：
   - 强制校验 `--out` 绝对不在 `<game root>/` 下；
   - 按 `target` 调用对应已验收引擎执行修改并写出补丁后产物（如 `lang_db.dat`、`summary.dat`、`pl_hist_dt.dat`、或补丁后的 `server_table_3.bin` / 重打包成员）；
   - 自动执行**独立回读验收**（验证：修改目标精确命中新值、`diff == 0`、未改成员/未改行与原文件逐字节一致）；
   - 在 `--out` 下生成 `patch_manifest.json`（含原/新 SHA-256、字节差、每条 patch 的 before/after 与校验结果）。
4. `inspect-patch <out_dir>`：读取 `patch_manifest.json` 并以人类可读表格展示全部已应用补丁与哈希对比。
5. `--selftest`：
   - 自动使用内置/示例补丁清单对 **4 大目标**（`lang_db` 变长中文名、`summary` 字段、`table` 编号表字段、`history` 球员历史记录）执行全流程 `validate` → `apply`（写入 `scratch/w3_10_patch_tool/out/selftest_patched/`）→ 独立回读核验 → `inspect-patch`，全部通过退出码 `0`；
   - 额外测试安全红线：尝试 `--out "<game root>/forbidden"` 必须被拦截并返回非 0 退出码！

---

## 3. 交付物与验收标准

1. `scripts/w3_10_patch_tool.py`
2. `docs/examples/sample_patch.json`（可直接运行的示例补丁文件）
3. `scratch/w3_10_patch_tool/out/REPORT.md`（中文工具说明、4 大目标实测修改前后对照表与安全边界说明）
4. `scratch/w3_10_patch_tool/out/DONE.md`（机器可读总结：`DONE type=w3_10_patch_tool`、`selftest=passed`、各目标实测结果）
5. 验证命令：
   ```powershell
   py -V:3.12 -B scripts/w3_10_patch_tool.py --help
   py -V:3.12 -B scripts/w3_10_patch_tool.py --selftest
   ```

# T21 DONE

- 轨道：`t21_plugin_blackbox` — `game_plugin.dll` 原生内部静态解剖
- 脚本：`scripts/t21_plugin_internals.py`（`--build` / `--selftest`）
- 验收：`py -V:3.12 -B scripts/t21_plugin_internals.py --selftest` → **32 checks, ALL PASS（RC=0）**
- 产物：`out/pe_profile.json`、`out/attr_name_to_id.json`、`out/training_session_ids.json`、
  `out/training_module_map.json`、`out/string_xref.json`、`out/build_paths.txt`、`out/selftest.json`
- 报告：`out/REPORT.md`

## 核心结论
1. 当前样本中可直接静态读取大量游戏逻辑；`.xcode` 的异常目录包含 144,876 条 `RUNTIME_FUNCTION`，不据此推断整体保护状态。
2. 建立 **144,876 个异常目录区间 + 1,086,003 个可打印串候选 + 913,376 RIP 引用** 的可检索底座。
3. 挖出统一 ID 空间：位置 `0x00–0x0E`、**属性 `0x0F–0x44`（本解析链提取 51/54）**。
4. 挖出 **62 条训练课程 ID**（`1–10 / 100–109 / 200–203 / 220–244 / 300–304 / 320–322 / 400–402 / 500 / 600`）。
5. 定位训练模块（`0x016D0000–0x017A0000`，78 个含字符串候选的区间）与 8 条 `TRAINING_MANAGER_*` 存档补丁函数。
6. 取得 **195 条绝对构建路径**，还原原生模块树。

## 明确留白
- 属性 ID `0x27/0x28/0x42` 无名称映射；
- 人格属性（professionalism 等）只有名称族与 4CC 读取器，未取到数值 ID；
- 训练成长/CA-PA 的数值公式尚未定位到常数级。

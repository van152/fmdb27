# W3-09 — FM27 vs FM24 全景结构与数据差异图谱（`scripts/w3_09_fm27_vs_fm24_atlas.py` + `docs/FM27_VS_FM24_ATLAS.md`）

> **目标**：综合本仓库已验收落盘的全部 FM27 逆向成果，对照只读参考仓 `<fm24 worktree>` 与 `<fm27 worktree>/fm27main\data\`，产出一份可复算、有硬数据支撑的 **FM27 (`2700_fm`, DB `0x0FA0`=4000) vs FM24 全景差异图谱**（脚本 + JSON 数据报告 + 中文深度文档），重点涵盖容器升级、79 表布局变化、女足架构拆分（NTC/男足女足俱乐部与联赛）、4CC 字段增删改（412 项）、语言库扩充（22→25 语种）、历史库 Seekable Zstd 升级、人物库扩容（658k→701k）与 `summary.dat` 对比。

## 0. 严格边界

1. **所有外部目录严格只读**：`<game root>/...`、`<fm24 worktree>`、`<fm27 worktree>/fm27main`。
2. **禁止启动 `editor.exe` / `fm.exe`**（L4=0）。
3. **禁止触碰其他并行任务的脚本/目录**（不要改 `w2_02*` / `w2_03*` / `w3_07*` / `w3_08*` / `ext1_*`）。
4. **仅复用已验收稳定产物**：
   - `scripts/fm27_config.py`
   - `scratch/w1_06_census/out/`（13 `.dat` 清单与 79 表 FM27 vs FM24 行数/步长对比）
   - `scratch/w1_05_lang/out/`（25 语种与 `table 3` 布局变化 + 女足俱乐部标志 `B10` 统计）
   - `scratch/w1_04_history/out/`（6 历史档 Seekable Zstd 升级与 924.5 万行统计）
   - `scratch/w3_03_summary_named/out/`（`summary.dat` 497 个性别子记录与 52,719 人物摘要）
   - `reports/ext2_fm27_new_fields.json`、`reports/ext2_l3_report.md`、`reports/ext3_deep_closure_report.md`、`reports/ext3_hard_enums_l3.json`、`reports/ext3_master_l3_schema_v2.json`
   - `scratch/ext1_people/basic/out/`（701,095 行 `basic_people_db` 统计）
   - 只读参考：`<fm24 worktree>`（可读取其中的报告/JSON 数据做硬指标对照，若某些 FM24 指标不存在必须诚实标 `N/A`，严禁编造数字！）

---

## 1. 核心分析维度（全量可复算）

1. **容器与压缩格式演进**：
   - `tad.` 头部 8B → 12B（`0x0FA0=4000`, `0x0EA9/9` 外层版本对）
   - `pl_hist_id.dat` / `non_pl_hist_id.dat` 由未压缩 `tad.` 升级为 `tadc` + Seekable Zstd 4096B 帧 + `0x184D2A5E` seek table
   - `lang_db` Zstd 成员 `level=16` 流式帧 + `0x0EA9` 成员版本
   - 13/13 `.dat` 体积对比（FM27 389.26 MB vs FM24 实测值）
2. **编辑器引擎架构演进（`editor.exe`）**：
   - 工厂 `0x1406FCAB0`（74 cases / 63 对象），61/61 `DATABASE_TABLE` RTTI 与 `game_plugin.dll` 完全一致
   - 虚表槽位整体偏移 `-2`（读取器 `slot[19] → slot[17]`，`0x1406E5374`）；`slot[2]` 合并 get+set 属性处理器
3. **79 张编号表结构与规模变化**：
   - 4 张步长变化的定长表（`client/19`, `server/6`, `server/19`, `server/29`）详情
   - 63 张行数变化表的 Top 15 增长榜与 Top 10 缩减榜
   - `table_9` 251 → 502（男足 251 + 女足 251 容器拆分）详解
4. **FM27 女足（Women's Football）数据结构专题**：
   - `nation.xml` 拆分为 `nation.xml` (63) + `national team container.xml` (377)
   - `server/9` 502 行（251 男足 + 251 女足 `dbid >= 2,000,000,000`）
   - `lang_db` `table 3` 新增 `B10`（8,212 支女足相关俱乐部，含英超女足/巴萨女足等代表样本，标 L2/held）
   - `summary.dat` 497 个性别子记录实测统计
5. **4CC 字段与枚举演进（源自 EXT-2 / EXT-3）**：
   - 412 项 FM27 相对 FM24 差异字段分类统计（354 新增 + 2 类型变更 `Nfrp`/`lpnd` + 56 移除），列出各表新增字段 Top 榜与典型字段含义
   - 15 个硬枚举 L3 解析结果（含 `foms=0, pfms=0, sfms=1, afms=2, dfms=3`）
   - Wire Join 12,930/12,930（100% resolved）与大三主表 279/279 soft 终局裁决汇总
6. **语言库、历史库、人物库与 `summary.dat` 规模对比**：
   - 语言库：22 → 25 语种（新增泰语/印尼语/简繁拆分+美式英语）、6,411,068 行、12,577,229 字符串
   - 历史库：9,245,944 行（球员 571.8 万 + 非球员 352.7 万）
   - 人物库：658,011 → 701,095 行（+43,084，+6.55%）
   - `summary.dat`：从 FM24 的 0% 解析跃升至 FM27 的 100% 字段级解析（5,717,172 B，SHA-256 `diff==0`）

---

## 2. 交付物与验收标准

1. **脚本**：`scripts/w3_09_fm27_vs_fm24_atlas.py`
   - 支持 `--help`、`--build`、`--selftest`（全部路径经 `fm27_config` 或仓库相对路径派生，不硬编码）。
   - `--build` 生成：
     - `reports/fm27_vs_fm24_atlas.json`
     - `docs/FM27_VS_FM24_ATLAS.md`（结构清晰、表格翔实、全中文深度图谱文档）
     - `scratch/w3_09_atlas/out/DONE.md`
   - `--selftest` 复核所有统计数字与上游 JSON 一致、断言 Markdown 文档非空且核心表格与数值无漂移，退出码 `0`。
2. **验证命令**：
   ```powershell
   py -V:3.12 -B scripts/w3_09_fm27_vs_fm24_atlas.py --build
   py -V:3.12 -B scripts/w3_09_fm27_vs_fm24_atlas.py --selftest
   ```

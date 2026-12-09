# b46 进度

## P0 — 入口与边界确认
- 已读主树 `AGENTS.md`、`README.md`、`reports/DBDAT_FORMAT.md` v4，以及 `EXTRA_TABLES.md`、`LANG_LAYER.md`、`PEOPLE_DB.md`、`PEOPLE_FIELDS.md`、`VARLEN_ROWS.md`；工作树分支为 `work/b46-dbtables-small`，起点 `e3c33cc`。
- 遵守只读约束：仅通过 `scripts/modding_read_dbdat.py` 的只读接口/只读解析访问安装库；不读取或改动 table_2/3/21/25、table_extra_3、IDA 库、游戏/用户数据；所有新产物仅在本 worktree。
- 初步清点显示目标 16 表行数与任务书一致；已有 table_41/56 结构报告可复用，但本任务会从原始 payload 独立重算统计。
- 决策：任务书提及的其它模组/存档数据不作实体身份锚点；只有本机原始内容、Schema、语言层双源及公开可核对常量支持时才命名。无独立参照的表明确报告“无 L2 命名字段”。
- 下一步：固定/变长行全量字节分析与辅助名称池闭环。

## P1 — 16 表边界、身份槽与辅助池闭环
- 新工具：`scripts/b46_tables_small.py`；全量机读：`reports/dbdat_decode/db_tables_small.json`。工具使用 scoped FMF 读取，只解压 manifest 中显式点名的 16 表、name pools、simple_vars、old-save 辅助条目及 10 个 language-update 目标文件。
- 16/16 边界 walk 结构闭合；固定步长表含 table_47 的 11 B 扩展头；变长 table_7/8/9/10/18/27 与 table_41 均有逐表模型。table_9 ↔ table_10 251/251 identity sequence 相同；table_8 126/126 语言 ordinal；table_18 英文更新名 25/25 对上 slot0；table_7 英文更新名 3/3 对上 slot0；table_0 38/38、table_6 1/1 更新 identity 命中。
- 映射档位：确认 award/injury/media-source/language/nation-key companion/nation/city-secondary-name/currency；候选 continent/weather profile；unknown 19/22/23/35/47/56。没有 L2 的表均在 JSON 与报告明确列负结论。
- `name_table_*` 三组主表 `u32@+2` 与 extra 同序 string_id 100% 对上；三组 client/server 两侧 payload 都字节相同；ordinal 为 pool-local 0..count-1，不命名为 DBID。`simple_vars` 34 B 全部 itemize 但字段语义未定；old-save23 与 table23 相同；old-save25 为 123 B stride，未读取主 table25。
- 安全审计：JSON `prohibited_table_payloads_decompressed=[]`；没有解压 table_2/3/21/25 或 table_extra_3。L4=0。
- 定向自检 `--selftest` 全部 13 项 true；16 个 `--table N` 子调用均退出 0。阶段 P1 已提交：`a458bb474f43f25284630dd7ffdbd253bc9c05dd`。

## P2 — 交接与最终验收
- 首次在纯稀疏 worktree 直接跑全回归时，因 `.gitignore` 留盘输入未在 worktree（DBC decoded、decrypted members、save samples），得到 4 PASS / 2 FAIL / 6 SKIP；两项 FAIL 都是缺 `1 1-大连人.fm` / `Stadium improvements.json` 的 FileNotFoundError，不是自检断言失败。
- 为规定的最终回归临时在本 worktree 创建 3 个临时 junction（回归仅作只读访问），分别指向主树 `dbc_decoded/`、`decrypted/`、`save_decode/samples/`；没有复制/写入主树文件。最终回归 12/12 PASS、0 FAIL、0 SKIP（176.3s）。回归结束后按 `rmdir <junction>` 删除 3 个链接，并恢复了回归工具改写的基线/自检/编码索引时间戳文件；主树输入保持原处。
- `reports/qa/REGRESSION_BASELINE.json` 的回归运行产物按任务纪律未提交；本工作树回到无非 b46 改动状态。
- 收尾交接已写 `reports/dbdat_decode/HANDOFF_B46.md`，含交付清单、逐档证据口径、未解项、回归结果。P2 提交：`9bd3c9df9cb6e53d007618b143fcc23edf659613`。最终状态：12/12 PASS；工作树临时 junction 已按链接级 `rmdir` 清除；回归写入的 tracked baseline/自检抖动已恢复。

## P3 — 提交哈希登记
- HANDOFF 已登记 P1 `a458bb474f43f25284630dd7ffdbd253bc9c05dd` 与 P2 `9bd3c9df9cb6e53d007618b143fcc23edf659613`。本阶段仅回填 P2 哈希并完成最终状态检查；提交后在最终回复给出当前 HEAD。

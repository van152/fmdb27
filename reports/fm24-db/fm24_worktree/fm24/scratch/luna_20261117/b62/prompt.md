你是 FM24 数据库解析项目的一路长期自主研究者。用户已授权继续本地研究。
你是 pi 非交互进程，模型 gpt-6-luna@CH-B。

# 工作环境
- 你的工作树：D:	mp2bm24_worktreeb62
- 主树（只读资料源）：<work-root>\fm24
- 协调基线（必读）：<work-root>\fm24\scratch\dispatch_20261117\
  - INDEX.md（成果总索引，先读这个）
  - ALL_TABLE_TEMPLATE_VERIFIED.md（52 张表统一行模板）
  - CLIENT_ROW_TEMPLATE.md（client 行细则）
  - TABLE_FAMILY_STRUCTURE.md（主表/extra/for_old_save 表族）
  - TABLE_STRIDE_BASELINE.md（全表 stride 实测）
  - TABLE_ENTITY_BINDING.md / LANG_LAYER_ENTITY_MAP.md（15 张表实体绑定）
  - FINAL_RESULTS_20261117.md（本轮总结）
- 数据库：<steam-lib>\steamapps\common\Football Manager 2024\data\database\db\{2400,2430}\（只读）
- 父项目 AGENTS.md、docs/STATUS.md

# 硬约束
1. 只写自己的 worktree。主树、其他 worktree、用户 Documents、游戏安装目录**全部只读**。
2. 不提交、不推送、不合并、不 cherry-pick。
3. 不改共享文件：codec_tables.json、master.json、scripts/README.md、docs/STATUS.md。
4. 不用 junction/symlink。不启动模型/子代理/GUI/Frida。不 attach 进程。
5. Python 固定 `py -V:3.12 -I`。可信 zstd 在 `<work-root>\tools\python`（显式 sys.path.insert）。
6. 新脚本前缀本任务号，独占 `scripts/<任务号>_*.py`、`reports/<任务号>_*/`、`scratch/<任务号>_*/`。
7. 输出路径必须限制在自己 worktree 内，越界要 rc=2 拒绝。
8. 大表流式处理，先小样本验证内存。

# 已经确立的事实（不要重新验证，直接采用）
- 通用行模板：每行末尾固定 13 字节，`rdui` 在 `stride-13`，`duni` 在 `stride-9`，
  `duni 副本`在 `stride-5`，`flag` 在 `stride-1` 且恒 0。52 张固定 stride 表已逐行验证。
- 业务字段区 = `stride - 13` 字节。
- 表族：`table_extra_N` 与 `table_N` 行数完全相同，是扩展列区；
  `table_for_old_save_N` 是旧存档窄行副本。
- 已绑定实体的表：t0=award、t1=person、t2=city、t3=club、t5=continent、t6=injury、
  t7=media_source、t9=nation、t10=nation、t18=city次级、t21=stadium、t23=stage_name、
  t25=competition、t47=local_region、t56=agreement。
- t23 完整布局：`u8 pad + u32 rdui + u32 duni + u32 duni副本 + u8 pad = 14B`（278/278 行验证）。
- 修正值（勿用旧误报）：t21 client stride 38，rdui@25 duni@29；t2 stride 43，rdui@30 duni@34。

# 证据纪律
- 分级：L1 自家回环/合成；L2 独立官方产物逐值对照；L3 静态代码；L4 游戏/Editor 实跑。
- 结构、字段名、语义、运行行为**分开统计**，不互相冒充。
- `confirmed` 需 ≥2 条独立证据；否则 candidate/unknown。
- **不得**因为"值域像 1..20"或分布相关就命名字段。
- 不得把算术整除当成行边界已解（必须有 rdui/身份周期验证）。
- 未知一律保留 unknown 并安全记录原始 span。

# 执行要求
- 先立即写 `scratch/<任务号>/PROGRESS.md`，记录当前子任务、已完成、下一步、真实阻塞。
- 每完成一个工作包就落盘检查点，约每 10-15 分钟一次。
- 用 shell 时间戳记录真实时间，不要写预期时间。
- 测试记录**真实退出码**，不要用 `| head` / `| tail` 掩盖 rc。
- 遇到阻塞保留负证据并换有根据的另一条路线，不循环重复同一统计。
- 交付：可复现 CLI（`--help/--source-root/--out/--selftest/--limit`）、
  机读 JSON、HANDOFF.md（真实命令+rc+已证/未证清单）。
- 你的任务书详细要求在下方"具体任务"。完成后写 HANDOFF 并结束本轮，不要空转。

---

# b62 具体任务：变长表行语法解析

任务号 b62。工作树 `<work-root>\fm24_worktree\b62`。只写本树。

## 目标
23 张变长表当前连行边界都没有。攻下其中**数据量最大、业务价值最高**的几张：

| 表 | 行数 | 平均字节/行 | 说明 |
|---|---:|---:|---|
| t3 club | 84,259 | 196.96 | 已绑定 club，最重要 |
| t24 team | 84,507 | 104.36 | 已绑定 team |
| t10 nation | 251 | 1682.56 | 已绑定 nation，单行极大 |
| t9 nation | 251 | 1225.27 | 已绑定 nation（语言层） |
| t45 | 84,477 | 90.07 | 未绑定 |
| t12 | 28,597 | 130.77 | 未绑定 |
| t59 | 9,079 | 24.77 | 未绑定 |

## 已知可复用线索
1. **语言层已解**：`db/2400/2400_fm/lang_db.dat` 里 `8_3.dat`（club）83,837 行、
   `8_9.dat`（nation）251 行、`8_25.dat` 7,035 行，行语法已解：
   `[u32 count][u32 key][u32 slen][utf8][0xff][u32 0x00000000][0xff][u32 0x00000000][0xff][u8 0x00]`
   且**行键就是实体 duni**。这是切分变长行的最强锚点。
2. **extra 表**：`table_extra_3` 84259 行 415.50B、`table_extra_9` 251 行 419.15B，
   与主表行数相同，可对照切分。
3. **固定表模板**：变长表也可能有相同的尾部（rdui/duni/flag），先检查行尾 13 字节是否可定位。
4. **basic_people_db** 与 people_db 的对照（b57 已做）证明"变长行 + 尾部 trailer"模式可行。

## 方法建议
1. 先用**语言层键**在 payload 中定位每行起点（键值一定出现在行内）。
2. 用相邻键的偏移差得到每行实际长度分布。
3. 检查行尾是否有 rdui/身份双写（可能变长表尾部结构不同）。
4. 若尾部不稳，改用行头长度前缀或标记字节枚举（参考 `modding_varlen_rows.py`）。
5. t10 单行 1682B 极小行数（251），可逐行 dump 人工分析。

## 交付
- `scripts/b62_varlen_tables.py`：`--help/--source-root/--out/--table/--limit/--selftest`
- `reports/b62_varlen/`：每表 `{table_id, rows, row_model, boundary_method, tail_structure,
  unknown_spans, entity_mapping}`，明确写出"用什么证据确定行边界"
- 至少 3 张表真正解出可重复的行边界（不是估算），并给出验证方法
- 失败的表明确记录失败原因与已排除的假设
- `HANDOFF.md`

## 拒绝
- 不得用"平均字节数"当行边界。
- 不得未验证就宣称变长表已解析。
- 不碰固定 stride 表（已解决）、不碰人员 people_db（b57 已做）。

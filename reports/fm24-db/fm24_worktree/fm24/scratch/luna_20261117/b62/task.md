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

# 全表 stride 实测基线（协调者，2026-11-17）

来源：`db/2430/2430_fm/{client_db,server_db}.dat`，只读。
方法：`body = len(raw) - 14(header) - 8(footer)`，`count` 取自 raw[8:12]，
若 `body % count == 0` 则判 `fixed_stride = body/count`。

**这纠正了 b50 census 把 39 张 server 表标成 `row_model=None` 的漏判。**

## server_db（77 项，41 张精确固定 stride）

| table | stride B | table | stride B | table | stride B |
|---|---:|---|---:|---|---:|
| 0 | 77 | 26 | 69 | 46 | 25 |
| 2 | 43 | 29 | 75 | 49 | 36 |
| 5 | 48 | 30 | 34 | 50 | 26 |
| 6 | 40 | 31 | 21 | 51 | 23 |
| 19 | 46 | 33 | 79 | 58 | 45 |
| 21 | 181 | 34 | 44 | 60 | 23 |
| 22 | 79 | 37 | 40 | 61 | 20 |
| 23 | 14 | 38 | 39 | 62 | 42 |
| 35 | 15 | 39 | 42 | 63 | 20 |
| 56 | 13 | 42 | 26 | 64 | 21 |
| | | 43 | 46 | 65 | 31 |
| | | | | 66 | 24 |
| | | | | 67 | 31 |
| | | | | 68 | 31 |
| | | | | 69 | 31 |
| | | | | 70 | 40 |
| | | | | 73 | 23 |

`table_52` / `table_57` = 0 行。

## client_db（31 项，13 张固定 stride）

t0=77, t2=43, t5=34, t6=16, t19=45, t21=38, t22=13, t23=14, t25=127, t35=15, t56=13,
table_for_old_save_23=14, table_for_old_save_25=123。

## 真变长（23 张 server / 11 张 client）

server: t3, t7, t8, t9, t10, t12, t18, t24, t25, t27, t32, t36, t41, t45, t47, t48, t59, t71, t72,
`table_extra_3`, `table_extra_9`, `table_extra_24`, `table_for_old_save_25`

client: t3, t7, t8, t9, t10, t18, t27, t41, t47, `table_extra_3`, `table_extra_9`

## 值得注意的结构事实

1. **t2 city 的 client 与 server 都是 43 B** —— 字段少、无长变长区，是干净的对照样本。
2. **t21 stadium client 38 B vs server 181 B** —— 差异 143 B，对应大量 server-only 字段。
3. **t56 agreement 两层都 13 B**，与 schema 里 AGna/AGsn 是 language 字段（不进 client 行）一致。
4. **t0 award 两层都 77 B**，但 schema 列 65 字段 → 大部分为变长（string/list）。
5. **t25 competition client 127 B / server 217.67（变长）** —— server 侧含变长区。
6. 大量 `t65..t69` 都是 31 B，`t60..t73` 都在 20–23 B，像族系小表（可能同一实体的辅助列表）。

## 对全解析的意义

- 41 张固定 stride 表不再需要"猜边界"，可直接进入**身份键提取 + 实体绑定 + 字段切分**。
- 变长表（尤其 t3 club 196.96 B、t10 nation、t24 team 104.36、t9 1225.27）需按行语法解析，不能套固定 stride。
- `t49` 792,149 行 × 36 B 是最大表，需流式处理。

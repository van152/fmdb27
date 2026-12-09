# t23 stage_name 完整字段布局（协调者实测，2026-11-17）

**本表是第一个完全解出的实体行布局**，可作为其余固定 stride 表的模板。

## 结论（L2：语言层键 + 全表结构验证）

表：`client_db.dat / table_23.dat`，278 行，stride **14 B**，实体 **stage_name**
（语言层英文首行 = `Replay`、`Replay 2`、`First Leg`…）。

```text
offset   size  type     field   验证
+0       1     u8       ?       278/278 恒 0x00
+1..+4   4     u32 LE   rdui    278/278 等于 0-based 行号 i
+5..+8   4     u32 LE   duni    278/278 唯一，与语言层键一一对应
+9..+12  4     u32 LE   duni副本 278/278 等于 +5 的值
+13      1     u8       ?       278/278 恒 0x00
```

## 证据链

1. **实体绑定**：语言层 `lang_db_2400 / 8_23.dat` 有 278 行，首行为 `Replay`，
   与 client `table_23` 行数 278 相同；名称语义明确是比赛阶段名。
2. **键对齐**：用语言层键序列与 client 载荷逐行匹配，`offset 5` 与 `offset 9`
   各命中 40/40 采样行。
3. **全表验证**（不是采样）：
   - `+1..+4 == i` → 278/278
   - `+9..+12 == +5..+8` → 278/278
   - `+0 == 0x00` → 278/278
   - `+13 == 0x00` → 278/278

## 与 schema 对照

`master.json#entities['stage name.xml']` 声明 8 个字段：
`duni / rdui / NDBC / FDBC / dbnm / SNna / SNsn / SNpn`
（其中 SNna/SNsn/SNpn 为 language 字段，不进行内）。

行内实测只有 2 个 u32 身份字段 + 2 个恒 0 字节。
说明：**NDBC/FDBC/dbnm 等管理字段不写入 client 行**，只有
`rdui` + `duni`（+1 个副本）进入 client 布局，其余在 server 或语言层。

这与 t56 agreement 的结论一致：`AGna/AGsn` 是 language 字段，
行内仅 `duni/rdui/NDBC/FDBC/dbnm` 之类的管理字段（13 B 里也装不下全部）。

## 可推广的模板

对任何"已绑定实体 + 已知 stride + 已知语言层键"的小表：

1. 用语言层键匹配出身份 u32 的相对偏移；
2. 全表验证 `rdui == 行号`（若成立，说明行内保留 0-based index）；
3. 验证身份字段是否被复制一份（t23 是，t56 也是 `+4..+11` 的 u64 双写）；
4. 剩余字节按 schema 字段类型宽度填充，解不出的标 unknown。

## 已知同类结论

| 表 | stride | 身份偏移 | 结构 |
|---:|---:|---|---|
| 23 stage_name | 14 | +5 (u32, 复制于 +9) | `u8 pad, u32 rdui, u32 duni, u32 duni, u8 pad` |
| 56 agreement | 13 | +4 (u64) | `u32 rdui, u64 duni(双写 u32), u8 unknown` |
| 47 local_region | 44~46 | +37 | 语言层键验证通过，其余待切分 |
| 2 city | 43 | +34 | 已确认，Clat/Clon 在 +1/+5 |

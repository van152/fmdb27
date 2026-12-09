# t140 — FM24 `.dat` 双向回写 / FMF 重打包 / 双路回读验收

脚本：`scripts/t140_fm24_roundtrip.py`（`--roundtrip-all` / `--build-patched` / `--selftest`）
产物目录：`scratch/t158/out/l4_staging/dat_build/`　构建耗时 `43.8s`

## Stage 1 — 结构化解码 → 值模型 → 重编码（载荷 SHA-256 位级相同）

_（先运行 `--roundtrip-all` 生成 `roundtrip_79_report.json`）_

编码规则（与 `t133_fm24_reader_v2.py` 的 op 语法逐条对应，不存在原始行字节搬运）：

- 13B 表头：`03 01 tad.` + `u16 ver=0x0df1` + `u32 row_count` + `1B reserved(0)` 逐字段重写；
- 每行：`[1B selector]` + 行体。行体按值重编码——u8/16/32/64 与 9/10/16 字节整数走 `int.from_bytes` ↔ `to_bytes`，字符串走 `u32 len + utf-8`（长度前缀按重新编码后的字节数重算），向量计数由实际发射的元素个数回填，identity 为 3×u32；
- 9B footer：`0x00` 终止符 + 8B trailer（以 u64 读入后重新写出；其语义未解，按原值保真）。

## Stage 2 — FMF/zstd 重打包 + 语义改写

| # | archive/table | class | 字段 | L3 4CC | wire off | 原值 → 新值 | 载荷 Δ |
|---|---|---|---|---|---:|---|---:|
| M6 | `client/0` | `AWARD` | AWwh (u8 award scalar) | `AWwh` | 39 | 200 → 251 | +0 B |
| M2 | `client/3` | `CLUB` | club long name (first UTF-8 string of CLUB_HEAD) | `TCln` | 26 | `Klubi i Futbollit Albpetrol Patos` → `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | +15 B |
| M8 | `client/10` | `NATION` | NcpR (u32, client-side NATION tail block) | `NcpR` | 9 | 1187 → 1587 | +0 B |
| M10 | `client/25` | `COMP` | cmnl (min pitch length, u16) | `cmnl` | 76 | 1050 → 1150 | +0 B |
| M5 | `server/0` | `AWARD` | AWwh (u8 award scalar) | `AWwh` | 39 | 200 → 251 | +0 B |
| M1 | `server/3` | `CLUB` | club long name (first UTF-8 string of CLUB_HEAD) | `TCln` | 26 | `Klubi i Futbollit Albpetrol Patos` → `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | +15 B |
| M7 | `server/10` | `NATION` | Npop (population, u32) | `Npop` | 604 | 43851044 → 45000000 | +0 B |
| M4 | `server/21` | `STADIUM` | Scas (stadium capacity-class u32) | `Scas` | 12 | 11464 → 22464 | +0 B |
| M9 | `server/25` | `COMP` | cmnl (min pitch length, u16) | `cmnl` | 848 | 1050 → 1150 | +0 B |
| M3 | `server/45` | `STARTING_RECORD` | record name (u32 namelen + UTF-8) | `stnm` | 37 | `Markelian Xhai` → `M. Xhai` | -7 B |

| archive | 成员数 | 重压缩 | 逐字节复制 | 载荷总字节 | 目录原始字节 | 目录重序列化 | 打包后大小 |
|---|---:|---:|---:|---:|---:|---|---:|
| `server` | 77 | 6 | 71 | 57,725,295 | 4,784 | 字节相同 | 57,726,522 |
| `client` | 31 | 4 | 27 | 13,232,679 | 1,954 | 字节相同 | 13,233,246 |

字符串改写使后续每一行偏移、成员 `size`/`packed_size` 与整包偏移全部重算；未改写的成员以**原始 zstd 帧字节**整体复制，因此 t106 的 13 个特殊成员解码结果不变。

## Stage 3a — 未改动的 t133 纯 Python 回读（重打包归档）

**79/79** 张表 `footer_closed == True`（`diff == 0`，共 **2,846,936** 行），失败 `0`。

| # | 表 | 字段 | wire off | 回读值 | 目标 | 结果 |
|---|---|---|---:|---|---|---|
| M1 | `server/3` | CLUB | 26 | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | Klubi i Futbollit Albpetrol Patos [T140-PATCHED] | PASS |
| M2 | `client/3` | CLUB | 26 | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | Klubi i Futbollit Albpetrol Patos [T140-PATCHED] | PASS |
| M3 | `server/45` | STARTING_RECORD | 37 | `M. Xhai` | M. Xhai | PASS |
| M4 | `server/21` | STADIUM | 12 | 22464 | 22464 | PASS |
| M5 | `server/0` | AWARD | 39 | 251 | 251 | PASS |
| M6 | `client/0` | AWARD | 39 | 251 | 251 | PASS |
| M7 | `server/10` | NATION | 604 | 45000000 | 45000000 | PASS |
| M8 | `client/10` | NATION | 9 | 1587 | 1587 | PASS |
| M9 | `server/25` | COMP | 848 | 1150 | 1150 | PASS |
| M10 | `client/25` | COMP | 76 | 1150 | 1150 | PASS |

## Stage 3b — 真机 `editor.exe` x86_64（Unicorn）回读

| archive/table | class | slot19 | 原行 B | 新行 B | CPU 消费 B | 框架尾 B | 状态 |
|---|---|---|---:|---:|---:|---:|---|
| `client/3` | `CLUB` | `0x140e5b1a0` | 94 | 109 | 79 → **94** | 15 | PASS |
| `server/3` | `CLUB` | `0x140e5b1a0` | 197 | 212 | 154 → **169** | 43 | PASS |
| `server/45` | `STARTING_RECORD` | `0x141544130` | 93 | 86 | 93 → **86** | 0 | PASS |
| `server/21` | `STADIUM` | `0x141184930` | 180 | 180 | 180 → **180** | 0 | PASS |
| `server/0` | `AWARD` | `0x140e48db0` | 76 | 76 | 76 → **76** | 0 | PASS |
| `client/0` | `AWARD` | `0x140e48db0` | 76 | 76 | 76 → **76** | 0 | PASS |
| `server/10` | `NATION` | `0x1410404c0` | 631 | 631 | 631 → **631** | 0 | PASS |
| `client/10` | `NATION` | `0x1410404c0` | 64 | 64 | 64 → **64** | 0 | PASS |
| `server/25` | `COMP` | `0x140ed1440` | 898 | 898 | 898 → **898** | 0 | PASS |
| `client/25` | `COMP` | `0x140ed1440` | 126 | 126 | 126 → **126** | 0 | PASS |

说明：`CLUB` 的 `slot19` 在框架尾部（`u8 + u16 + 12B identity`，server 43 B / client 15 B）之前返回——该尾部由外层行循环读取，不属于 `slot19` 的职责。上表同时给出尾部字节数，因此 `CPU 消费 + 框架尾 == 新行长度` 对 10/10 张表逐张成立；且尾部字节在改写前后逐字节相同（见 JSON 的 `framework_trailer_hex_original/_mutated`）。

C++ 对象内存回读（`emu.mu.mem_read`，数值为 CPU 真正写入的值）：

| 表 | 字段 | 目的地址 | obj 偏移 | CPU 写入 | 目标 | 结果 |
|---|---|---|---:|---:|---|---|
| `client/3` | club long name (first UTF-8 string | `0x300002174` | 0xc0 | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | PASS |
| `server/3` | club long name (first UTF-8 string | `0x300002174` | 0xc0 | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | `Klubi i Futbollit Albpetrol Patos [T140-PATCHED]` | PASS |
| `server/45` | record name (u32 namelen + UTF-8) | `0x300002064` | 0x38 | `M. Xhai` | `M. Xhai` | PASS |
| `server/21` | Scas (stadium capacity-class u32) | `0x300000078` | 0x78 | 22464 | 22464 | PASS |
| `server/0` | AWwh (u8 award scalar) | `0x300000091` | 0x91 | 251 | 251 | PASS |
| `client/0` | AWwh (u8 award scalar) | `0x300000091` | 0x91 | 251 | 251 | PASS |
| `server/10` | Npop (population, u32) | `0x3000001c4` | 0x1c4 | 45000000 | 45000000 | PASS |
| `client/10` | NcpR (u32, client-side NATION tail | `0x3000000e8` | 0xe8 | 1587 | 1587 | PASS |
| `server/25` | cmnl (min pitch length, u16) | `0x300000154` | 0x154 | 1150 | 1150 | PASS |
| `client/25` | cmnl (min pitch length, u16) | `0x300000154` | 0x154 | 1150 | 1150 | PASS |

### Harry Kane（`people_db.dat` `PLAYER::slot19`）

- 记录：`ordinal=166119` `ptype=2`，body `1148` B（framing 5B 头 + body，改写后长度不变），只改了 `4` 个字节；
- `PLAYER::slot19=0x140e08730`：CPU 消费 **1148** B / 1148 B，`ok=True`，`rip==STOP`，对象基址 `0x300000278`；

| 4CC | 字段 | obj 偏移 | 原值 | 目标 | CPU RAM | 结果 |
|---|---|---|---:|---:|---:|---|
| `PCAB` | CA | `obj - 0x78` | 184 | 190 | **190** | PASS |
| `PPAB` | PA | `obj - 0x76` | 185 | 195 | **195** | PASS |
| `PDfn` | Finishing | `obj - 0x70 + 17` | 19 | 20 | **20** | PASS |
| `PDpc` | Pace | `obj - 0x70 + 53` | 14 | 17 | **17** | PASS |

## 结论

- Stage 1：见 `roundtrip_79_report.json`。
- Stage 2：10 处语义改写（6 个表类，其中 3 处为字符串：2 处 +15 B、1 处 −7 B），`patched_server_db.dat` / `patched_client_db.dat` 可被 t133 完整解析。
- Stage 3：t133 `79/79` 闭合 + editor.exe `10/10` 目标与 Kane 全部通过。
- 断言 `69/69` 通过。


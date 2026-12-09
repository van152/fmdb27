# t146 — club 线 49 个缺口深挖收口（Big-3 v5）

- status: **complete**
- 输入: `scratch/t136/out/remaining_gaps_v4.json` (sha256 `5b34c13d8a7c64b3…`)，club 行 49
- 二进制: `editor.exe` (sha256 `b82ebe8e032f2017…`)
- 守恒: 输入 49 = 裁决 49 (closed_l3 5 + excluded 4 + retained 40) → **OK**

## 1. 前后对比

| 指标 | 前 (t136) | 后 (t146) |
|---|---|---|
| club L3 | 222 | 227 (+5) |
| club 确证排除 | 162 | 166 (+4) |
| club 剩余缺口 | 49 | 40 |
| club 净覆盖 | 222/271 = 81.9% | **227/271 = 83.8%** |

## 2. 新闭合 L3（5 条）

全部落在 `CLUB+0x100` 的 0x130 字节子对象上，`0x140e5dc10` 是它的线上读取器（span 三元组 `{dest,count,end}` → `0x1412e70a0`）。关键结构事实：

- `0x140e5dd24` dest=`EXTRA+0x120` count=`3` end=`EXTRA+0x123`
- `0x140e5ddd2` dest=`EXTRA+0xcc` count=`4` end=`EXTRA+0xd0`
- `0x140e5e30d` dest=`EXTRA+0x123` count=`1` end=`EXTRA+0x124`
- `0x140e5e34f` dest=`EXTRA+0xc0` count=`4` end=`EXTRA+0xc4`
- `0x140e5e396` dest=`EXTRA+0x88` count=`24` end=`EXTRA+0xa0`
- `0x140e5e496` dest=`EXTRA+0xa0` count=`4` end=`EXTRA+0xa4`
- `0x140e5e4e3` dest=`EXTRA+0xde` count=`2` end=`EXTRA+0xe0`
- `0x140e5e56b` dest=`EXTRA+0x125` count=`1` end=`EXTRA+0x126`
- `0x140e5e5a6` dest=`EXTRA+0x84` count=`4` end=`EXTRA+0x88`
- `0x140e5e601` dest=`EXTRA+0x80` count=`4` end=`EXTRA+0x84`
- `0x140e5e6f4` dest=`EXTRA+0x126` count=`5` end=`EXTRA+0x12b`
- `0x140e5e940` dest=`EXTRA+0xbc` count=`4` end=`EXTRA+0xc0`
- `0x140e5e97b` dest=`EXTRA+0xc4` count=`8` end=`EXTRA+0xcc`
- `0x140e5e9d6` dest=`EXTRA+0x12b` count=`3` end=`EXTRA+0x12e`
- `0x140e5ea14` dest=`EXTRA+0x12f` count=`1` end=`EXTRA+0x130`
- `0x140e5ea5b` dest=`EXTRA+0xd0` count=`8` end=`EXTRA+0xd8`

### `CScP` — club.xml#club/034

- sink: `CLUB+0x100 (0x130-byte sub-object) + 0x127, u8`
- 证据级别: **L3**
  - CLUB get_prop 0x140e8a400 -> cmp ebx,0x43536350 @0x140e8b7f3
  - setter cmp r8d,0x43536350 @0x140e58b06 -> mov byte ptr [rbx+0x127],al @0x140e58b18
  - reader 0x140e5dc10 span read dest=EXTRA+0x126 count=5 end=EXTRA+0x12b @0x140e5e6f4 (0x1412e70a0) => covers 0x127
- 判据: setter store offset and reader span coverage intersect at +0x127; both sides are pure machine code in editor.exe.

### `Cown` — club.xml#club/047

- sink: `CLUB+0x100 + 0x129, u8`
- 证据级别: **L3**
  - getter cmp ebx,0x436f776e @0x140e8c1f0
  - setter cmp r8d,0x436f776e @0x140e84d09 -> mov byte ptr [rcx+0x129],al @0x140e85f8b
  - 5-byte span read EXTRA+0x126..+0x12a @0x140e5e6f4 covers 0x129
- 判据: same 5-byte block as CScP; store site and read span coincide.

### `Cepr` — club.xml#club/049

- sink: `CLUB+0x100 + 0x78 sub-object + 0x10, i16 bitmask`
- 证据级别: **L3**
  - CLUB get_prop cmp ebx,0x43657072 @0x140e8cff1
  - setter cmp r8d,0x43657072 @0x143c56db9; rsi=[rdi+0x100]+0x78 @0x143c56ddc -> mov word ptr [rsi+0x10],ax
  - reader 0x140e5dc10 allocates/serialises the 0x78 sub-object: mov qword ptr [r14+0x78],rdi @0x140e5e673 after 0x140e5f8c0, then feeds it to 0x141521ba0
- 判据: store offset inside the 0x78 sub-object is proven, and that sub-object is created and serialised by the CLUB+0x100 reader.

### `Chti` — club.xml#club/055

- sink: `CLUB+0x100 + 0x12a, u8`
- 证据级别: **L3**
  - getter cmp ebx,0x43687469 @0x140e8448c (setter-side cmp)
  - setter -> mov byte ptr [rcx+0x12a],al @0x140e85ea1
  - 5-byte span read EXTRA+0x126..+0x12a @0x140e5e6f4 covers 0x12a
- 判据: last byte of the 5-byte block; store site and read span coincide.

### `Csth` — club.xml#club/115

- sink: `CLUB+0x100 + 0xc0, i32`
- 证据级别: **L3**
  - getter 0x140e8d8f0 reads [[r12+0x100]+0xc0] with no clamp
  - setter cmp r8d,0x43737468 @0x140e58bb7 -> mov dword ptr [rbx+0xc0],eax @0x140e58e7a
  - reader 0x140e5dc10 span read dest=EXTRA+0xc0 count=4 end=EXTRA+0xc4 @0x140e5e34f (0x1412e70a0)
- 判据: 4-byte wire read at +0xc0 matches the 32-bit setter store exactly.

## 3. 新确证排除（4 条）

### `Csxn` — club.xml#club/008

- sink: `none (runtime string cache)`
- 证据级别: **L3**
  - setter 0x140e58bc4 (inside CLUB+0x100 get_prop 0x140e587e0) copies via lea rsi,[rsp+0x38] -> 0x140809100 / 0x1412ec9a0
  - t82 negative_not_extra3: CLUB+0x100 -> +0x00/+0x08/+0x10 are runtime strings, ctor-zeroed
  - 0x140e5dc10 has no span read into that region
- 判据: no wire read destination exists for the string-cache region and the constructor zeroes it; the field is a runtime/localised cache.

### `Cl3n` — club.xml#club/009

- sink: `none (runtime string cache)`
- 证据级别: **L3**
  - setter cmp @0x140e5889f, arm lea rsi,[rsp+0x38] -> 0x140e58ea9 (string copy helper)
  - t82 negative_not_extra3, ctor zeroes the slot
  - no span read in 0x140e5dc10 targets it
- 判据: same string-cache pattern as Csxn; not part of table_extra_3 wire.

### `Ca3n` — club.xml#club/010

- sink: `none (runtime string cache)`
- 证据级别: **L3**
  - setter cmp @0x140e58ab6, arm lea rsi,[rsp+0x38] -> 0x140e58ea9
  - t82 negative_not_extra3, ctor zeroes the slot
  - no span read in 0x140e5dc10 targets it
- 判据: same string-cache pattern as Csxn/Cl3n.

### `TCnn` — club.xml#club/011

- sink: `CLUB+0xb0 -> TEAM_CONTAINER+0x90 (conditional)`
- 证据级别: **L3**
  - CLUB get_prop cmp esi,0x54436e6e @0x141066a67 -> mov rbx,[rdi+0xb0]; mov rax,[rbx+0x90]; test rax,rax; cmp dword ptr [rax],0
  - TEAM_CONTAINER reader 0x1411d3c00 reads +0x90 (4 bytes)
  - t82: gate CLUB+0xba != 0 false for all 84,259 rows => 0 wire observations
- 判据: the value is read from the TEAM_CONTAINER sub-object but the row gate is 0 for the entire corpus, so nothing is persisted for this column.

## 4. 仍保留的缺口（40 条）与精确阻断点

| id | code | t136 状态 | 阻断点 |
|---|---|---|---|
| `club/001` | `rdui` | await_receiver_to_sink | need the runtime component vector contents (L4) or an exe write-site that stores 0x72647569 into a CLUB-owned offset |
| `club/005` | `dAPw` | await_receiver_to_sink | the 4CC is matched by a foreign dispatcher; an owner-forwarding path from CLUB get_prop to that dispatcher must be exhibited |
| `club/024` | `ttcl` | held_domain_or_projection | duplicate occurrence in club.xml must be resolved before one occurrence can be attributed to +0xa0 |
| `club/025` | `tbcl` | held_domain_or_projection | same duplicate-occurrence problem as ttcl |
| `club/028` | `Cmag` | await_receiver_to_sink | runtime component vector / helper-internal clamp target |
| `club/035` | `lpRP` | await_receiver_to_sink | exhibit which of the two dispatchers is on the CLUB forwarding path |
| `club/036` | `ipRP` | await_receiver_to_sink | same as lpRP |
| `club/037` | `hpRP` | await_receiver_to_sink | same as lpRP |
| `club/038` | `apRP` | await_receiver_to_sink | same as lpRP |
| `club/039` | `tpRP` | await_receiver_to_sink | same as lpRP |
| `club/040` | `lpRS` | await_receiver_to_sink | an owner-side arm for 0x6c705253 must be found |
| `club/041` | `ipRS` | await_receiver_to_sink | same as lpRS |
| `club/042` | `hpRS` | await_receiver_to_sink | same as lpRP |
| `club/043` | `apRS` | await_receiver_to_sink | same as lpRS |
| `club/069` | `CcfE` | await_receiver_to_sink | an exe site that stores this integer into CLUB+0x100, or proof that it is computed from another stored field |
| `club/076` | `ttcl` | held_domain_or_projection | duplicate occurrence disambiguation |
| `club/077` | `tbcl` | held_domain_or_projection | duplicate occurrence disambiguation |
| `club/092` | `Ctbu` | await_receiver_to_sink | prove 0x140e65f60(index 0) returns the CLUB wire-reader receiver, i.e. that a1+0x2c is inside a structure the slot19 reader fills |
| `club/093` | `CMWE` | await_receiver_to_sink | same as Ctbu: receiver identity of 0x1415360f0 |
| `club/101` | `Chsd` | await_receiver_to_sink | an exe store site for 0x43687364 into a CLUB-owned offset |
| `club/106` | `Csry` | await_receiver_to_sink | same as Ctbu: receiver identity of 0x1415360f0 |
| `club/108` | `Casp` | await_receiver_to_sink | an exe store site or a join to the cash table |
| `club/109` | `CssT` | held_domain_or_projection | a corpus row that materialises tag 35, or proof the tag is emitted only by a code path not exercised by these archives |
| `club/110` | `CssP` | held_domain_or_projection | same as CssT |
| `club/111` | `CssS` | held_domain_or_projection | same as CssT |
| `club/112` | `CssE` | held_domain_or_projection | same as CssT |
| `club/121` | `Camc` | held_domain_or_projection | domain floor: prove apfr=0 is a legitimate stored value |
| `club/127` | `Clps` | await_receiver_to_sink | helper-internal result object must be mapped to a stored slot |
| `club/131` | `Cnod` | await_receiver_to_sink | join to the record-id table |
| `club/132` | `Clpo` | await_receiver_to_sink | helper result mapping |
| `club/145` | `Cpfr` | held_domain_or_projection | domain mismatch: the stored enum exceeds the frozen pfms value set; needs a widened enum or a proven clamp |
| `club/146` | `C2pf` | held_domain_or_projection | same domain mismatch as Cpfr |
| `club/147` | `Cdfo` | held_domain_or_projection | same domain mismatch as Cpfr |
| `club/148` | `Cafo` | held_domain_or_projection | same domain mismatch as Cpfr |
| `club/184` | `Ccri` | await_receiver_to_sink | join to the record-id table |
| `club/187` | `Cmni` | await_receiver_to_sink | join to the record-id table |
| `club/193` | `C1sq` | await_receiver_to_sink | squad vector / person-reference join |
| `club/202` | `Crvc` | await_receiver_to_sink | list-helper result must be tied to a stored vector |
| `club/207` | `Cdsp` | await_receiver_to_sink | list-helper result must be tied to a stored vector |
| `club/331` | `Tchl` | await_receiver_to_sink | index forwarder receiver, or the 0x14106516d cluster owner |

## 5. 方法论与可复现性

- 全部 4CC 立即数按 FM 的字符交换序（如 `Cown` → `0x436f776e`）在 `.text` 中检索 `cmp` 站点，再回溯 arm。
- `--selftest` 会重新读取 `editor.exe` 并核对：
  - 5 个 setter 存储指令的助记符/操作数逐字节一致；
  - `0x1411d3c00` 对 `r13+0x74/0x80/0x90/0x9e/0xa0/0xa4/0xa8/0xba` 的读取存在；
  - `0x140e5dc10` 序言引用 `[rsi+0x100]`，且 span 调用恰为 10 处。

## 6. 负结果保留

- `Csxn`/`Cl3n`/`Ca3n` 在 t82 已记为 `negative_not_extra3`；本任务未推翻该结论，仍按“非持久化”处理，原文保留。
- `0x140e5dc10` 的 span 读取中**不出现** `+0x127/+0x129/+0x12a` 作为独立 dest，它们是 `dest=EXTRA+0x126, count=5` 这一块的内部字节；这一点已在报告中显式写出，避免误读为“从未读取”。


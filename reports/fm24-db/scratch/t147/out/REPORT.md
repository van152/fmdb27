# t147 — Nation 26 缺口 v5 收口报告

- status: **partial**
- 输入: `scratch/t136/out/remaining_gaps_v4.json` (sha256 `5b34c13d8a7c64b3…`)
- 守恒: **26 = 5 L3 + 11 排除 + 10 保留** （`check=true`）
- 覆盖: 净 **191/212 = 90.1%**（基线 186/212 = 87.7%），本轮新闭合 5，确证排除 11，仍保留 10

## 证据分级

L1 本脚本自检（结构/守恒/引文逐行匹配）；L2 独立产物对照（t53/t98/t108/t121/t143）；L3 反编译 C/PE 机器码可证；L4 真机未做。全部裁决为 L2+L3 或 L3，无 L4 声明。

## 接收者边界

| 接收者 | 身份 | 偏移空间 |
|---|---|---|
| `table_9` | NTC（NATIONAL_TEAM_CONTAINER） | 自身行空间 |
| `table_10` | NATION | 自身行空间 |
| `table_extra_9` | NATION+176 侧车对象 | 侧车线格式（0x74..0x77、0x98 等） |
| `lang_db/9` | core table 10 的本地化行 | 6 固定槽 + variant |
| `table_45` | STARTING_RECORD | 18 物理列 |

本轮所有判定均标注了所属接收者；未把侧车线偏移当成 table_9/table_10 行内偏移。

## 新闭合 L3

- `Nnam` → **lang_db/9 (core table 10 NATION)**：Nnam is slot 0 of the per-record localization row. lang_db/9 holds exactly 251 rows and its key set equals the server table_10 uid set (251/251), so the receiver is the same identity. The getter resolves through the u32-keyed map (0x140ff4d40/0x140ff53c0 are binary searches over pointer arrays keyed at record+4), and the probe row 765 reads back 'England'.
- `Nsnm` → **lang_db/9 (core table 10 NATION)**：Nsnm is slot 2 of the per-record localization row. lang_db/9 holds exactly 251 rows and its key set equals the server table_10 uid set (251/251), so the receiver is the same identity. The getter resolves through the u32-keyed map (0x140ff4d40/0x140ff53c0 are binary searches over pointer arrays keyed at record+4), and the probe row 765 reads back 'England'.
- `N3ln` → **lang_db/9 (core table 10 NATION)**：N3ln is slot 4 of the per-record localization row. lang_db/9 holds exactly 251 rows and its key set equals the server table_10 uid set (251/251), so the receiver is the same identity. The getter resolves through the u32-keyed map (0x140ff4d40/0x140ff53c0 are binary searches over pointer arrays keyed at record+4), and the probe row 765 reads back 'ENG'.
- `Nnty` → **lang_db/9 (core table 10 NATION)**：Nnty is slot 5 of the per-record localization row. lang_db/9 holds exactly 251 rows and its key set equals the server table_10 uid set (251/251), so the receiver is the same identity. The getter resolves through the u32-keyed map (0x140ff4d40/0x140ff53c0 are binary searches over pointer arrays keyed at record+4), and the probe row 765 reads back 'English'.
- `CMCs` → **table_45 (STARTING_RECORD)**：CMCs routes through 140E8A400 LABEL_1194 with rec_type 34 and inner tag gams: the record manager is scanned for a record whose key at +76 equals NATION+12 and whose type byte at +94 equals 34, then 1415446A0 is called with tag 0x736d6167. table_45 really carries 14 nation-parented rows of that type.

## 确证排除

- `rdui`（blocker=`foreign_4cc_no_owner_path`）：t108 records rdui only on RGB_COLOUR(table_4) and STARTING_* objects with handler 0x140fe3f20; NATION/NTC never register the code, and the nation sub-dispatch 0x140fe2700 guards it as a foreign value, so no nation-owned offset 0x10 exists to persist.
- `TCht`（blocker=`no_live_value`）：TCht is the extra_9 hashtag lane at object+152 (0x98): the getter reads *(NATION+176)+152. Both archives carry 251 rows with exactly one distinct value, the empty string (raw 00000000), and lang_db/9 has no hashtag slot at all, so there is no live value to bind.
- `CMAp`（blocker=`no_live_keyed_record_type`）：CMAp is a keyed lookup into table_45 rec_type 1 (inner tag stid), scanned on key+76 == NATION+12 and type+94 == 1. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `CMAn`（blocker=`no_live_keyed_record_type`）：CMAn is a keyed lookup into table_45 rec_type 1 (inner tag stnm), scanned on key+76 == NATION+12 and type+94 == 1. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `CMAa`（blocker=`no_live_keyed_record_type`）：CMAa is a keyed lookup into table_45 rec_type 1 (inner tag apps), scanned on key+76 == NATION+12 and type+94 == 1. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `CMGn`（blocker=`no_live_keyed_record_type`）：CMGn is a keyed lookup into table_45 rec_type 2 (inner tag stnm), scanned on key+76 == NATION+12 and type+94 == 2. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `CMGg`（blocker=`no_live_keyed_record_type`）：CMGg is a keyed lookup into table_45 rec_type 2 (inner tag gols), scanned on key+76 == NATION+12 and type+94 == 2. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `CGLo`（blocker=`no_live_keyed_record_type`）：CGLo is a keyed lookup into table_45 rec_type 21 (inner tag otht), scanned on key+76 == NATION+12 and type+94 == 21. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `CHFs`（blocker=`no_live_keyed_record_type`）：CHFs is a keyed lookup into table_45 rec_type 5 (inner tag otht), scanned on key+76 == NATION+12 and type+94 == 5. The route is fully resolved in code, but not one of the 251 nations owns a record of that type: the same CM* tags are populated only for club and team parents, so the getter returns without a value for every nation row.
- `nhrl`（blocker=`derived_container_predicate`）：nhrl is a derived predicate, not a stored byte: the getter compares the two moving ends of the NATION+264 rules container (+1184 against +1192) and boxes the boolean result. Both members are the same vector bounds, so the value tracks container occupancy and has no independent persisted slot.
- `NCro`（blocker=`no_live_items`）：NCro reads the child vector reached through **(_QWORD**)(a1+1272) and would enumerate competition reputation overrides, but every one of the 251 server table_9 rows carries a zero presence flag, so the list is empty in the shipped database. An empty live set cannot be graded as a persisted leaf.

## 仍保留（精确阻断点）

- `dbnm`（blocker=`container_name_virtual_no_storage`）：dbnm resolves through the virtual container-name slots vtable+368/vtable+376 of the same object and then boxes the retained pointer; no getter or setter in the nation handlers stores at 0xb80, and the t121 server/10 row0 reads stop at 464, so the 0xb80 offset reported by t108 is an address-space artifact rather than a persisted NATION leaf.
- `Nprf`（blocker=`scoped_enum_conflict`）：Nprf reads one byte of the NATION+176 sidecar object, which is the table_extra_9 lane formation74 at wire offset 0x74. The receiver is proven, but 2 of 251 rows carry values outside the pfms domain, so the field cannot be graded L3 until those bytes are explained.
- `Nspf`（blocker=`scoped_enum_conflict`）：Nspf reads one byte of the NATION+176 sidecar object, which is the table_extra_9 lane formation75 at wire offset 0x75. The receiver is proven, but 3 of 251 rows carry values outside the sfms domain, so the field cannot be graded L3 until those bytes are explained.
- `Ndfm`（blocker=`scoped_enum_conflict`）：Ndfm reads one byte of the NATION+176 sidecar object, which is the table_extra_9 lane formation76 at wire offset 0x76. The receiver is proven, but 47 of 251 rows carry values outside the dfms domain, so the field cannot be graded L3 until those bytes are explained.
- `Nafm`（blocker=`scoped_enum_conflict`）：Nafm reads one byte of the NATION+176 sidecar object, which is the table_extra_9 lane formation77 at wire offset 0x77. The receiver is proven, but 3 of 251 rows carry values outside the afms domain, so the field cannot be graded L3 until those bytes are explained.
- `Nmni`（blocker=`person_ref_relay_unclosed`）：Nmni is gated on bit 1 of NATION+1150 plus 0x1400015e0 (which is a constant `return 1`), then relays to 0x1411f4bd0 with code 0x546d6e69. That helper picks the (a2)-th child of the NATION+24 vector while skipping entry kinds 22 and 44 and forwards to the child's slot 2, so the value is a projected person reference with no NATION-relative storage.
- `Nchi`（blocker=`person_ref_relay_unclosed`）：Nchi is gated on bit 1 of NATION+1150 plus 0x1400015e0 (which is a constant `return 1`), then relays to 0x1411f4bd0 with code 0x54636869. That helper picks the (a2)-th child of the NATION+24 vector while skipping entry kinds 22 and 44 and forwards to the child's slot 2, so the value is a projected person reference with no NATION-relative storage.
- `Nphi`（blocker=`person_ref_relay_unclosed`）：Nphi is gated on bit 1 of NATION+1150 plus 0x1400015e0 (which is a constant `return 1`), then relays to 0x1411f4bd0 with code 0x54706869. That helper picks the (a2)-th child of the NATION+24 vector while skipping entry kinds 22 and 44 and forwards to the child's slot 2, so the value is a projected person reference with no NATION-relative storage.
- `NGpe`（blocker=`helper_on_container_vector_leaf`）：NGpe walks the NATION+176 child vector backwards and takes the last entry whose kind byte at vtable slot 56 is 9 and whose slots 64/72 are -1, then boxes *(child+16) via 140FE72B0 with code 0x50657073. The child object is the same +176 sidecar family as the extra_9 lanes, but the selected leaf (+16) is not one of the verified table_extra_9 wire lanes, so no persisted NATION offset is proven.
- `Tchl`（blocker=`helper_chain_no_scalar_slot`）：Tchl is dispatched to 0x1411f4bd0 with code 0x5463686c and never reaches a NATION-relative store; the nine helpers it reaches (140DF3CB0/140FB2750/1411B5120/1411C12D0/1412D33C0/141570750/1415EA230/1415EA540/141758A00) build an assembled collection view. The item grammar (tchc/styr/edyr/mstn/sstn/dbrt/posi/cquf/tcop) therefore has no persisted scalar parent in this handler.

## 守恒与阻断点分布

| blocker | 条数 |
|---|---|
| `container_name_virtual_no_storage` | 1 |
| `helper_chain_no_scalar_slot` | 1 |
| `helper_on_container_vector_leaf` | 1 |
| `person_ref_relay_unclosed` | 3 |
| `scoped_enum_conflict` | 4 |

## 复现

```bash
py -V:3.12 -B scripts/t147_nation_gaps_v5.py            # 生成产物
py -V:3.12 -B scripts/t147_nation_gaps_v5.py --selftest # 自检
py -V:3.12 -B scripts/check_repo.py                     # 仓库卫生
```

## 明确未做

- 未启动游戏 / Editor / IDA，无 L4 证据。
- 未修改 `reports/`、`scratch/t01/LEDGER.json` 或既有脚本。
- 未对 `scoped_enum_conflict` 的越界值做猜测性重解释，仅记录精确计数。

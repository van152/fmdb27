# FM27 EXT-1 People L3 Report

## Acceptance

- `people_db.dat`: 701,095 rows + 28-byte footer, `diff == 0`.
- Unicorn Oracle: 5,000 rows, types [1, 2, 3, 4, 5], zero row-boundary mismatches.
- `basic_people_db.dat`: 701,095 rows, rebuild diff 0.
- Attributes: 54/54 core player GET/SET proofs; 37/38 internal non-player GET/SET proofs; 31 current public coach properties verified.
- Real cards: 20 stars (6 women) and 18 managers.
- All four required `--selftest` commands exit 0. Evidence is L3; no L4 claim is made.

## Factory and vtables

Factory `0x140C09F10`; walker `0x140712CE0`. The database reader is vtable index 17 (+136), not index 19.

| Type | Class | Vtable | slot 2 | slot 3 | slot 5 | slot 17 | slot 19 | slot 20 | slot 21 |
|---:|---|---|---|---|---|---|---|---|---|
| 1 | ??_7ACTUAL_NON_PLAYER@db@@6B@ | 0x141d292e8 | 0x140cb7890 | 0x140cb32c0 | 0x140cc5a90 | 0x140cb0e50 | 0x140cb1c20 | 0x1407a5730 | 0x14072ccb0 |
| 2 | ??_7ACTUAL_PLAYER@db@@6B@_0 | 0x141d2dff8 | 0x140d74f50 | 0x140d5dde0 | 0x140d8d580 | 0x140d527e0 | 0x140d53a50 | 0x1407a5730 | 0x14072ccb0 |
| 3 | ??_7ACTUAL_PLAYER_AND_NON_PLAYER@db@@6B@_0 | 0x141da2c98 | 0x141506bc0 | 0x1415067e0 | 0x141506ea0 | 0x1415064c0 | 0x1415069e0 | 0x1407a5730 | 0x14072ccb0 |
| 4 | ??_7OFFICIAL@db@@6B@ | 0x141d5e0c8 | 0x14109ff80 | 0x1410a1380 | 0x1407a56a0 | 0x14109eb30 | 0x14109f3a0 | 0x1407a5730 | 0x14072ccb0 |
| 5 | ??_7RETIRED_PERSON_NAME_STRINGS@db@@6B@ | 0x141d1f9a8 | 0x140cfa760 | 0x1407a5680 | 0x1407a56a0 | 0x140cfa3c0 | 0x140cfa520 | 0x1407a5730 | 0x14072ccb0 |
| 6 | ??_7JOURNALIST@db@@6B@ | 0x141da3528 | 0x14150a950 | 0x14150b800 | 0x1407a56a0 | 0x141509ec0 | 0x14150a2d0 | 0x1407a5730 | 0x14072ccb0 |
| 7 | ??_7VIRTUAL_PLAYER@db@@6B@ | 0x141d9db28 | 0x140bf7af0 | 0x1407a5680 | 0x1407a56a0 | 0x14149ff70 | 0x1414a0110 | 0x1407a5730 | 0x14072ccb0 |
| 8 | ??_7SUPPORT_STAFF@db@@6B@ | 0x141da4588 | 0x141511510 | 0x14150b800 | 0x1407a56a0 | 0x141510d70 | 0x141510ff0 | 0x1407a5730 | 0x14072ccb0 |
| 9 | ??_7HUMAN_NON_PLAYER@db@@6B@ | 0x141d2a6a8 | 0x140ce7ea0 | 0x140ced9e0 | 0x140ceda90 | 0x140cdfc20 | 0x140ce4080 | 0x1407a5730 | 0x14072ccb0 |
| 16 | off_141D201B8 | 0x141d201b8 | 0x140bf7af0 | 0x1407a5680 | 0x1407a56a0 | 0x140cfae80 | 0x140cfb1e0 | 0x1407a5730 | 0x14072ccb0 |
| 17 | ??_7BASIC_PERSON@db@@6B@ | 0x141d21a18 | 0x140c3c9e0 | 0x140c3a100 | 0x1407a56a0 | 0x140c38db0 | 0x140c39ba0 | 0x1407a5730 | 0x14072ccb0 |
| 18 | off_141DA3D48 | 0x141da3d48 | 0x14150de90 | 0x14150f5b0 | 0x1407a56a0 | 0x14150cb50 | 0x14150d4c0 | 0x1407a5730 | 0x14072ccb0 |
| 19 | ??_7RETIRED_PERSON_REMOVED_FROM_GAME@db@@6B@ | 0x141d20998 | 0x140bf7af0 | 0x1407a5680 | 0x1407a56a0 | 0x140cfbb10 | 0x140cfbce0 | 0x1407a5730 | 0x14072ccb0 |

Types 1–5 are observed in `people_db.dat`; types 6–9 and 16–19 are statically mapped factory cases. Type 9 construction remains a documented Unicorn limitation.

## Version deltas and women's football

FM27 `0x0FA0` takes the newest side of every mapped threshold. Relative to FM24 `0x0DF1`, the player prefix grows by one byte, the player tail by four bytes, and the person/name prefix by five bytes; later optional non-player, contract, loan, person-detail and date/name branches also activate.

The schema adds 74 `player.xml` fields, 22 `person.xml` fields and 18 non-player fields. Each is classified in the JSON as verified GET/SET, getter-only, setter-only, or schema-only with exact code-reference VAs where present.

Women's football schema additions are `Nftc` (Female National Team), `Wmnd` and `Wexd`. No female-only conditional branch exists in the mapped people reader chain; men's and women's rows use the same grammar. Six women players were validated from real rows without gender-based skipping.

## Attributes and validation

The 69-byte player block remains 15 position bytes plus 54 `PDxx` bytes; it is not expanded. Every core attribute has matching GET handler index + 8 and SET first-access object offset. The 74 added player fields are separate schema expansion, not 74 additional bytes in this block.

The attribute JSON preserves negative results: `NDec` has no SET branch; FM24 codes `Npgh`, `Npgd`, and `Nfla` have no current core twin; 35 expanded fields have no direct editor 4CC reference.

## Evidence limitations

- No game/editor process was launched and the source IDA database was never opened.
- The Oracle uses scoped allocator/table/name-pool stubs and a false-returning string-comparison stub; exact row closure plus the independent basic-person identity cross-check mitigates but does not hide this limitation.
- Bit-exact round-trip writing was not completed; decoding and rebuild verification are byte-exact.

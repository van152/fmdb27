# LSOP / DBC opcode corpus census

Read-only corpus counts from decoded DBC JSON and the extracted tmc. member.

## Corpus

| 来源 | 记录数 |
|---|---:|
| 用户 `世界0.25.json` | 9,375 |
| 用户 `世界0.25a.json` | 9,348 |
| 用户 `世界0.26.json` | 9,352 |
| 用户 `世界0.26.1.json` | 10,058 |
| 用户 `世界0.26.2.json` | 10,157 |
| 用户 `世界0.26.2-test.json` | 10,157 |
| 用户 `世界0.3.json` | 10,157 |
| 用户 `世界0.3.1.json` | 10,296 |
| 用户 `世界0.3.2.json` | 10,309 |
| 用户 `中国入欧洲.json` | 217 |
| 用户 `工农杯.json` | 27 |
| 用户 `英格兰入欧+无劳工证+12-5.json` | 11 |
| 官方 `Stadium improvements.json` | 16,024 |
| 存档 CMT `person_db_changes.cmt` | 10,646 |
| DBC 合计 | 105,488 |
| 三来源合计 | 116,134 |

## Opcode / lsop overview

`ADDR`/`COPY`/`DELE` are `prty` record opcodes, not schema property codes. DBC `lsop` is nested in `nwvl`; CMT's tmc. envelope has no nested `lsop`.

### Opcode frequencies

| opcode | 12 用户 DBC | 官方 DBC | CMT |
|---|---:|---:|---:|
| `ADDR` | 5,302 | 0 | 0 |
| `COPY` | 210 | 2 | 0 |
| `DELE` | 5 | 3 | 4 |

### lsop values

| lsop | 12 用户 + 官方 DBC | 执行器分支 | 观察 |
|---:|---:|---|---|
| 0 | 1,081 | `sub_141430CE0` case 0 | seen |
| 1 | 15,695 | `sub_141430CE0` case 1 | seen |
| 2 | 0 | `sub_141430CE0` case 2 | 语料未见 |
| 3 | 40 | `sub_141430CE0` case 3 | seen |
| 4 | 0 | `sub_141430CE0` case 4 | 语料未见 |
| 5 | 0 | `sub_141430CE0` case 5 | 语料未见 |

### Opcode × `dtty` entity

| opcode | dtty | entity | frequency (user+official DBC) |
|---|---:|---|---:|
| `ADDR` | 55 | dtty=55 | 5,302 |
| `COPY` | 0 | award | 210 |
| `COPY` | 21 | stadium | 2 |
| `DELE` | 0 | award | 5 |
| `DELE` | 21 | stadium | 3 |

### lsop × `dtty` entity

| lsop | dtty | entity | frequency (user+official DBC) |
|---:|---:|---|---:|
| 0 | 21 | stadium | 768 |
| 0 | 25 | comp | 9 |
| 0 | 3 | club | 291 |
| 0 | 56 | agreement | 10 |
| 0 | 9 | nation | 3 |
| 1 | 10 | nation | 306 |
| 1 | 21 | stadium | 15,319 |
| 1 | 25 | comp | 4 |
| 1 | 3 | club | 37 |
| 1 | 9 | nation | 29 |
| 3 | 25 | comp | 36 |
| 3 | 3 | club | 2 |
| 3 | 9 | nation | 2 |

## Interpretation

`ADDR`/`COPY`/`DELE` do not co-occur with the DBC `lsop` envelope in the observed DBC corpus; they carry operation-specific `nwvl` values. The CMT `DELE` rows are separate: `prty=DELE`, `nwvl=true`, with the outer `(dtty=1,duni)` person key; CMT has no `lsop` field.
The 83,150 regular DBC rows without nested `lsop` are not malformed: scalar and whole-record writes use direct `nwvl` values. `lsop` is present only on the list-operation envelope forms.

Raw per-source distributions and payload-shape histograms are in `LSOP_CENSUS.json`.

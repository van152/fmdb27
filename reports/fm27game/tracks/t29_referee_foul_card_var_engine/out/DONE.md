# T29-03 完成摘要 — FM27 裁判判罚尺度 / 红黄牌 / VAR / 累计停赛(Ban)

## 状态
**全部 5 个交付物已落盘；实机只读验证 5/5 项通过。**

### 交付物清单 (`tracks\t29_referee_foul_card_var_engine\out\`)

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 完整逆向报告：RTTI/vtable 表、结构体布局、函数 RVA 与反汇编摘要、配置变量、实机统计、未解边界 |
| `referee_discipline_catalog.json` | ✅ | 类/单件/池/字段/函数/常量的结构化目录 |
| `verify_referee_discipline_live.py` | ✅ | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | ✅ | 实机验证输出（`all_pass=true`，5/5 检查） |
| `DONE.md` | ✅ | 本文件 |

---

## 关键发现

1. **裁判对象池 (`db::OFFICIAL`)**：池 RVA `0x0587F4E0`，slot 344，chunk0 `0xB153AED640`，实机 **761/761** vtable 纯度 100%（vtable `0x508d958`），构造函数 `0x0369FC40`。
2. **Strictness 判罚尺度**：字段 `OFFICIAL+0x4E`（u8，值域 1–20，uniq=18），由 `0x03195A20` 反汇编指令 `movzx eax, byte ptr [rcx+0x4e]` 并与 `7/3/0x10` 比较确认。CA `+0x11C` / PA `+0x11E`（值域 1–200，informed inference）。
3. **红黄牌判罚核心函数**：`OFFICIAL::decide_card` @ **`0x03195A20`**（size 0x154，vfunc[3]），读 Strictness `+0x4E` 与 `+0x4C/+0x4D/+0x4F`，.pdata 边界 `[0x3195a20, 0x3195b74]`，唯一调用站点 `0x0187344c`（函数 `0x01873420`）。
4. **PLAYER_BAN 停赛记录池**：池 RVA `0x0588D8A8`，slot 32，chunk0 `0xB1397DC030`，337 有效记录（目录 317），无 vtable（POD）。`PLAYER_REMOVE_ALL_BANS` mutator `0x026A3F80`（`vfunc[7]=0x04CB960`）写入 `player+0x10`（u16），实机 200/200 球员为 0（无活跃禁赛）。
5. **配置变量**：`fair_play_yellow_card_factor` `0x4DEA04C`、`fair_play_red_card_factor` `0x4DEA069`、`yellow_card_info` `0x4DEDE3F`、`red_card_rule` `0x4DEDE50` 等；禁赛阈值表 `3_5_6_7_8` / `5_10_15` / `15_30_44_58_72`…（`0x4F54CE3` 起）。

---

## 实机验证结果 (PID 2436, 只读)

| 检查 | 结果 | 关键数据 |
|---|---|---|
| static_rtti_vtables_functions | PASS | vtable 首条 vfunc 可执行；decide_card pdata 边界；配置字符串存在 |
| live_singletons | PASS | GAME_OFFICIAL/OFFICIAL_MANAGER/OFFICIAL_STATS_MANAGER/GAME_RULE_GROUP_MANAGER 指针+vtable 匹配 |
| official_pool | PASS | 761/761 vtable 纯度；Strictness [1,20]；CA/PA [1,200] |
| player_ban_pool | PASS | 337 有效 PLAYER_BAN 记录 |
| player_ban_u16_field | PASS | 200/200 球员 `player+0x10 == 0` |

**`all_pass = true`**，耗时 0.06 秒。

---

## 未解边界（已如实标注，未臆测）

- VAR/点球判定核心函数 RVA 未定位（仅定位到配置字符串与 news 文本）。
- 犯规/红黄牌完整概率公式（Strictness × Dirtiness/Aggression/Tackling）未完全还原。
- Yellow Card / Red Card / Letting Game Flow 与 `+0x4C/+0x4D/+0x4F` 的精确映射未交叉验证。
- 禁赛阶梯与联赛的绑定函数未解。
- CA/PA/Reputation 偏移为 informed inference，未通过 mutator 反汇编完全绑定。

---

## 复现
```bash
cd <fm27game>\tracks\t29_referee_foul_card_var_engine\out
python verify_referee_discipline_live.py --pid 2436 --out verify_result.json
```

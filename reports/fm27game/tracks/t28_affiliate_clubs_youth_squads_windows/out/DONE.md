# T28-04 交付完成摘要

**状态：全部 5 个交付物已落盘；实机只读验证 9/9 项通过。**

## 交付物清单（`tracks\t28_affiliate_clubs_youth_squads_windows\out\`）

| 文件 | 说明 | 状态 |
|---|---|---|
| `REPORT.md` | 完整逆向报告：RTTI/vtable 表、对象池地图、单例表、结构体偏移、实机验证结果、未解边界 | ✅ |
| `affiliate_squads_catalog.json` | 类/vtable/池/单例/字段偏移/团队类型扫描/CLUB_LINK 种类分布的结构化目录 | ✅ |
| `verify_affiliate_squads_live.py` | 实机只读验证脚本（基于 t25_live_broker + t25_re_toolkit） | ✅ |
| `verify_result.json` | 实机验证输出，`all_pass=true`，9/9 检查通过 | ✅ |
| `DONE.md` | 本文件 | ✅ |

## 关键发现

1. **对象池（实机只读扫描）**
   - `CLUB`：`0x587A448`，used=23,042，slot=368，vt=0x4E3C1C8（db::CLUB）
   - `TEAM`：`0x587B5E8`，used=44,897，slot=184，vt=0x4E42F38（db::TEAM），vtable 纯度 100%（非零槽）
   - `CLUB_LINK`：`0x587A4A0`，used=8,891，slot=56，POD 无虚表
   - `TRANSFER_WINDOW`：`0x5882C38`，used=465，slot=120
   - `TRANSFER_DEADLINE_DAY`：`0x587C960`，used=644，slot=16

2. **RTTI 与 vtable（12 个类已解析，均经实机交叉验证）**
   - `CLUB_LINK_TYPE_TRANSLATABLE` vt=0x4c5e7a8（10 vfuncs）
   - `CLUB_LINK_TYPE_DEFAULT_FORMATTER` vt=0x4e3d5b8（6 vfuncs）
   - `AFFILIATE_HAS_HIGHER_REP_THAN_SENIOR_AFFILIATE` vt=0x4e6fc48（2 vfuncs）
   - `TRANSFER_WINDOW_UI_HANDLER` vt=0x4c67598（16 vfuncs）
   - `TRANSFER_WINDOW_UI_HANDLER_SERVER` vt=0x4c6edd8（6 vfuncs）
   - `CLUB_IS_IN_TRANSFER_WINDOW` vt=0x4e6f6c8（2 vfuncs）
   - `CLUB_HAS_YOUTH_TEAM_PLAYERS` vt=0x4e6fdc8（2 vfuncs）
   - `TEAM_IS_YOUTH_TEAM` vt=0x4e6fd48（2 vfuncs）
   - `PLAYER_IS_IN_CLUB_YOUTH_TEAM` vt=0x4e75ee8（2 vfuncs）
   - `STARTING_RESERVE_TEAM@db` vt=0x4df59a8（20 vfuncs）
   - `MOVE_PLAYER_TO_AFFILIATE_RESPONSE` vt=0x515a0c8（25 vfuncs）
   - `MOVE_PLAYERS_TO_AFFILIATES_ACTION` vt=0x4e2d3a8（14 vfuncs）

3. **全局单例（实机只读指针扫描）**
   - `FEEDER_CLUB_MANAGER`：全局 `0x587C700`，对象 `0xB0AEF9B0F0`，vt=0x4F1B170 ✅
   - `GAME_UI`：全局 `0x587C470`，vt=0x4C3ED08 ✅
   - `TRANSFER_MANAGER`：全局 `0x586CA40`，vt=0x4DFF338 ✅

4. **实机验证（PID 2436，耗时 0.64 秒）**
   - 9/9 检查全部通过：rtti_vtable、global_singletons、pool_headers、club_pool_vtable_purity、team_pool_vtable_purity、club_link_pool、transfer_window_pool、transfer_deadline_day_pool、save_date

## 未解边界（未臆测）

- CLUB_LINK 结构体字段偏移（kind/分成比例/外租规则/年费）
- 梯队 team_type 枚举真实字段偏移（team+0x18 读为指针而非枚举）
- 青训合同自动续约 / AI 提拔年轻球员触发函数 RVA
- 转会窗截止日倒计时、AI 压哨恐慌溢价/降价系数、租借窗开关检查函数 RVA
- 卫星俱乐部分成规则逐条阈值与年费计算逻辑

以上均仅报告已验证事实，未编造任何公式、偏移或 RVA。

## 复现命令

```bash
cd <fm27game>/tracks/t28_affiliate_clubs_youth_squads_windows/out
python verify_affiliate_squads_live.py --pid 2436 --out verify_result.json
```

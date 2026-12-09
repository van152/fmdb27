# FM27 v27.0.1 原生 C++ 引擎子系统架构总览

- Binary: `<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
- SHA-256: `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`
- TypeDescriptors: 6411；manager 命名类: 496
- 分类按装饰名关键词匹配，可重叠；不代表源码工程边界。

## 模块统计

| 模块 | TypeDescriptor | COL | vftable | slots | 构造函数候选站点 |
|---|---:|---:|---:|---:|---:|
| db | 924 | 666 | 438 | 816 | 2843 |
| finance | 104 | 99 | 65 | 105 | 118 |
| managers | 496 | 518 | 365 | 563 | 643 |
| other | 2894 | 2988 | 2004 | 3442 | 7240 |
| regen | 38 | 30 | 23 | 38 | 54 |
| scout | 182 | 160 | 134 | 292 | 263 |
| simatch | 408 | 347 | 260 | 481 | 809 |
| tactics | 187 | 152 | 130 | 334 | 488 |
| training | 288 | 271 | 218 | 401 | 387 |
| transfer | 667 | 580 | 385 | 789 | 842 |
| ui_bridge | 1292 | 1043 | 735 | 1410 | 1266 |

## Manager 类虚函数清单与构造函数候选

虚函数按 vftable RVA 与 slot 排列；函数以 Exception Directory BeginAddress RVA 表示。构造函数候选为含精确 vftable LEA 的函数。

### `.?AVGAME_VIEWABLE_MATCH_CLIENT_MANAGER@@` — TD 0x578d670
- 模块: simatch, managers, ui_bridge
- vftable: 0x4be6180, 0x4be6198
- 虚函数槽:
  - vtable `0x4be6180` slot 0: `0x1edab0` (exception hit=True)
  - vtable `0x4be6198` slot 0: `0x1edaf0` (exception hit=True)
  - vtable `0x4be6198` slot 1: `0xe253b0` (exception hit=True)
  - vtable `0x4be6198` slot 2: `0xf08740` (exception hit=True)
- 构造函数候选:
  - `0x1ea330` installs `0x4be6180` at LEA `0x1ebed0` (object offset 0)
  - `0x1ea330` installs `0x4be6198` at LEA `0x1ebeda` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VGAME_VIEWABLE_MATCH_CLIENT_MANAGER@@@sicore@@` — TD 0x578d6b0
- 模块: simatch, managers, ui_bridge
- vftable: 0x4be6330
- 虚函数槽:
  - vtable `0x4be6330` slot 0: `0x1edb30` (exception hit=True)
- 构造函数候选:
  - `0x1ea330` installs `0x4be6330` at LEA `0x1ebebd` (object offset 0)
  - `0x1edab0` installs `0x4be6330` at LEA `0x1edac4` (object offset 0)
  - `0x1edaf0` installs `0x4be6330` at LEA `0x1edb05` (object offset 0)
  - `0x1edb30` installs `0x4be6330` at LEA `0x1edb38` (object offset 0)

### `.?AVVIEWABLE_MATCH_CLIENT_MANAGER@simatch@@` — TD 0x578d710
- 模块: simatch, managers, ui_bridge
- vftable: 0x4dbbf88
- 虚函数槽:
  - vtable `0x4dbbf88` slot 0: `0xe25840` (exception hit=True)
  - vtable `0x4dbbf88` slot 1: `0xe253b0` (exception hit=True)
- 构造函数候选:
  - `0xe24ca0` installs `0x4dbbf88` at LEA `0xe24cae` (object offset 0)
  - `0x96a3d50` installs `0x4dbbf88` at LEA `0x96a3d73` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VTRANSLATABLE_MANAGER@simatch@@@sicore@@` — TD 0x578d860
- 模块: simatch, db, managers
- vftable: 0x4be6588
- 虚函数槽:
  - vtable `0x4be6588` slot 0: `0x1ee1b0` (exception hit=True)
- 构造函数候选:
  - `0x1ee1b0` installs `0x4be6588` at LEA `0x1ee1b8` (object offset 0)
  - `0xe01e70` installs `0x4be6588` at LEA `0xe01e8e` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VLEADERBOARDS_MANAGER@sidistribution@@@sicore@@` — TD 0x578d8b0
- 模块: managers
- vftable: 0x4be65e8
- 虚函数槽:
  - vtable `0x4be65e8` slot 0: `0x1ee440` (exception hit=True)
- 构造函数候选:
  - `0x1ee440` installs `0x4be65e8` at LEA `0x1ee448` (object offset 0)
  - `0x7bff40` installs `0x4be65e8` at LEA `0x7bffc6` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VACHIEVEMENTS_MANAGER@sidistribution@@@sicore@@` — TD 0x578d910
- 模块: managers
- vftable: 0x4be6648
- 虚函数槽:
  - vtable `0x4be6648` slot 0: `0x1ee6e0` (exception hit=True)
- 构造函数候选:
  - `0x1ee6e0` installs `0x4be6648` at LEA `0x1ee6e8` (object offset 0)
  - `0x7c18c0` installs `0x4be6648` at LEA `0x7c18dd` (object offset 0)
  - `0x7c4000` installs `0x4be6648` at LEA `0x7c4083` (object offset 0)

### `.?AVPLAYER_NOTIFY_UPCOMING_MATCH_FOR_INTERNATIONAL_MANAGER_ACTION_UI_HANDLER@action_ui_handler_helper@game_plugin@@` — TD 0x5792ba0
- 模块: simatch, managers, ui_bridge
- vftable: 0x4bf66c8
- 虚函数槽:
  - vtable `0x4bf66c8` slot 0: `0x204320` (exception hit=True)
- 构造函数候选:
  - `0x1fe730` installs `0x4bf66c8` at LEA `0x200bb4` (object offset 0)

### `.?AVHUMAN_EDIT_MANAGER_ACTION_UI_HANDLER@action_ui_handler_helper@game_plugin@@` — TD 0x5792ca0
- 模块: managers, ui_bridge
- vftable: 0x4bf69a8
- 虚函数槽:
  - vtable `0x4bf69a8` slot 0: `0x204380` (exception hit=True)
- 构造函数候选:
  - `0x1fe730` installs `0x4bf69a8` at LEA `0x200d40` (object offset 0)

### `.?AVPLAYER_NOTIFY_UPCOMING_MATCH_FOR_INTERNATIONAL_MANAGER_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@` — TD 0x5796ad0
- 模块: simatch, managers, ui_bridge
- vftable: 0x4bfd9c8
- 虚函数槽:
  - vtable `0x4bfd9c8` slot 0: `0x20abe0` (exception hit=True)
  - vtable `0x4bfd9c8` slot 1: `0x204620` (exception hit=True)
  - vtable `0x4bfd9c8` slot 2: `0x204720` (exception hit=True)
- 构造函数候选:
  - `0x2047f0` installs `0x4bfd9c8` at LEA `0x206973` (object offset 0)

### `.?AVHUMAN_EDIT_MANAGER_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@` — TD 0x5796b60
- 模块: managers, ui_bridge
- vftable: 0x4bfda88
- 虚函数槽:
  - vtable `0x4bfda88` slot 0: `0x20ac50` (exception hit=True)
  - vtable `0x4bfda88` slot 1: `0x204620` (exception hit=True)
  - vtable `0x4bfda88` slot 2: `0x204720` (exception hit=True)
- 构造函数候选:
  - `0x2047f0` installs `0x4bfda88` at LEA `0x206e92` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VSYMBOL_MANAGER@sicore@@@sicore@@` — TD 0x57974b0
- 模块: managers
- vftable: 0x4bfef18
- 虚函数槽:
  - vtable `0x4bfef18` slot 0: `0x226bf0` (exception hit=True)
- 构造函数候选:
  - `0x226b90` installs `0x4bfef18` at LEA `0x226baf` (object offset 0)
  - `0x226bf0` installs `0x4bfef18` at LEA `0x226bf8` (object offset 0)
  - `0x226c20` installs `0x4bfef18` at LEA `0x226c2b` (object offset 0)
  - `0x226c60` installs `0x4bfef18` at LEA `0x226c6b` (object offset 0)

### `.?AVSYMBOL_MANAGER@sicore@@` — TD 0x5797500
- 模块: managers
- vftable: 0x4bfef78, 0x4bfef88
- 虚函数槽:
  - vtable `0x4bfef78` slot 0: `0x226c20` (exception hit=True)
  - vtable `0x4bfef88` slot 0: `0x226c60` (exception hit=True)
- 构造函数候选:
  - `0x12be10` installs `0x4bfef78` at LEA `0x12be87` (object offset 0)
  - `0x12be10` installs `0x4bfef88` at LEA `0x12be91` (object offset 56)
  - `0x226b20` installs `0x4bfef78` at LEA `0x226b63` (object offset 0)
  - `0x226b20` installs `0x4bfef88` at LEA `0x226b6d` (object offset 56)

### `.?AVBASE_SYMBOL_MANAGER@sicore@@` — TD 0x5797530
- 模块: managers
- vftable: 0x4df6790
- 虚函数槽:
  - vtable `0x4df6790` slot 0: `0x143b270` (exception hit=True)
- 构造函数候选:
  - `0x143aaf0` installs `0x4df6790` at LEA `0x143ab0c` (object offset 0)
  - `0x143aec0` installs `0x4df6790` at LEA `0x143aed7` (object offset 0)
  - `0x143b270` installs `0x4df6790` at LEA `0x143b28a` (object offset 0)

### `.?AV?$AUTOMATIC_SINGLETON@VSYMBOL_MANAGER@sicore@@@sicore@@` — TD 0x5797570
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFANTASY_DRAFT_AI_MANAGER_UI_HANDLER@game_plugin@@` — TD 0x5799f60
- 模块: managers, ui_bridge
- vftable: 0x4c0b3b8
- 虚函数槽:
  - vtable `0x4c0b3b8` slot 0: `0x3a3470` (exception hit=True)
- 构造函数候选:
  - `0x399c40` installs `0x4c0b3b8` at LEA `0x399f0d` (object offset 0)

### `.?AVSTAFF_FOLLOWING_MANAGER_OUT_OF_CLUB_NEWS_ITEM_UI@@` — TD 0x57a08b0
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$NEWS_ITEM_UI_SPECIFIC@VSTAFF_FOLLOWING_MANAGER_OUT_OF_CLUB_NEWS@@@news_ui@@` — TD 0x57a0900
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_COMMENT_ON_MANAGER_EXPIRING_CONTRACT_NEWS_ITEM_UI@@` — TD 0x57a0a10
- 模块: managers, transfer, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$NEWS_ITEM_UI_SPECIFIC@VPLAYER_COMMENT_ON_MANAGER_EXPIRING_CONTRACT@@@news_ui@@` — TD 0x57a0a60
- 模块: managers, transfer, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_TO_MANAGER_INTERACTION_LOAN_PLAYER_INTERACTION_NEWS_ITEM_UI@@` — TD 0x57a2320
- 模块: managers, transfer, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$NEWS_ITEM_UI_SPECIFIC@VMANAGER_TO_MANAGER_INTERACTION_LOAN_PLAYER_INTERACTION_NEWS_ITEM@@@news_ui@@` — TD 0x57a2380
- 模块: managers, transfer, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_TO_MANAGER_PROMISE_OUTCOME_NEWS_ITEM_UI@@` — TD 0x57a2400
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$NEWS_ITEM_UI_SPECIFIC@VMANAGER_TO_MANAGER_PROMISE_OUTCOME_NEWS_ITEM@@@news_ui@@` — TD 0x57a2450
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTEAM_LEAK_MANAGER_JOB_APPLICATION_NEWS_ITEM_UI@@` — TD 0x57a25f0
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$NEWS_ITEM_UI_SPECIFIC@VTEAM_LEAK_MANAGER_JOB_APPLICATION@@@news_ui@@` — TD 0x57a2640
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFIXTURES_INTERNATIONAL_MANAGER_SHOULD_WATCH_NEWS_ITEM_UI@@` — TD 0x57a3550
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$NEWS_ITEM_UI_SPECIFIC@VFIXTURES_INTERNATIONAL_MANAGER_SHOULD_WATCH@@@news_ui@@` — TD 0x57a35a0
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVADD_ON_MANAGER@sidistribution@@` — TD 0x57a9ec0
- 模块: managers
- vftable: 0x4c45468
- 虚函数槽:
  - vtable `0x4c45468` slot 0: `0x76c810` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VADD_ON_MANAGER@sidistribution@@@sicore@@` — TD 0x57a9f00
- 模块: managers
- vftable: 0x4c45510
- 虚函数槽:
  - vtable `0x4c45510` slot 0: `0x76ce40` (exception hit=True)
- 构造函数候选:
  - `0x769e10` installs `0x4c45510` at LEA `0x769ec2` (object offset 0)
  - `0x76c810` installs `0x4c45510` at LEA `0x76c8c6` (object offset 0)
  - `0x76ce40` installs `0x4c45510` at LEA `0x76ce48` (object offset 0)

### `.?AVUI_HANDLER_MANAGER@siuihandler@@` — TD 0x57aab00
- 模块: managers, ui_bridge
- vftable: 0x4c48460, 0x4c48478
- 虚函数槽:
  - vtable `0x4c48460` slot 0: `0x79e730` (exception hit=True)
  - vtable `0x4c48478` slot 0: `0x79e790` (exception hit=True)
  - vtable `0x4c48478` slot 1: `0x79d620` (exception hit=True)
- 构造函数候选:
  - `0x79d480` installs `0x4c48460` at LEA `0x79d4a1` (object offset 0)
  - `0x79d480` installs `0x4c48478` at LEA `0x79d4ab` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VUI_HANDLER_MANAGER@siuihandler@@@sicore@@` — TD 0x57aab40
- 模块: managers, ui_bridge
- vftable: 0x4c48580
- 虚函数槽:
  - vtable `0x4c48580` slot 0: `0x7a0380` (exception hit=True)
- 构造函数候选:
  - `0x79d480` installs `0x4c48580` at LEA `0x79d488` (object offset 0)
  - `0x79d5d0` installs `0x4c48580` at LEA `0x79d600` (object offset 0)
  - `0x79e730` installs `0x4c48580` at LEA `0x79e763` (object offset 0)
  - `0x79e790` installs `0x4c48580` at LEA `0x79e7c6` (object offset 0)
  - `0x7a0380` installs `0x4c48580` at LEA `0x7a0388` (object offset 0)

### `.?AVUI_HANDLER_SERVER_MANAGER@siuihandler@@` — TD 0x57aaba0
- 模块: managers, ui_bridge
- vftable: 0x4c486e0, 0x4c486f8
- 虚函数槽:
  - vtable `0x4c486e0` slot 0: `0x7a8c40` (exception hit=True)
  - vtable `0x4c486f8` slot 0: `0x7a8ca0` (exception hit=True)
- 构造函数候选:
  - `0x7a75d0` installs `0x4c486e0` at LEA `0x7a75f1` (object offset 0)
  - `0x7a75d0` installs `0x4c486f8` at LEA `0x7a75fb` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VUI_HANDLER_SERVER_MANAGER@siuihandler@@@sicore@@` — TD 0x57aabe0
- 模块: managers, ui_bridge
- vftable: 0x4c487e0
- 虚函数槽:
  - vtable `0x4c487e0` slot 0: `0x7a8d00` (exception hit=True)
- 构造函数候选:
  - `0x7a75d0` installs `0x4c487e0` at LEA `0x7a75d8` (object offset 0)
  - `0x7a7620` installs `0x4c487e0` at LEA `0x7a764a` (object offset 0)
  - `0x7a8c40` installs `0x4c487e0` at LEA `0x7a8c6d` (object offset 0)
  - `0x7a8ca0` installs `0x4c487e0` at LEA `0x7a8cd1` (object offset 0)
  - `0x7a8d00` installs `0x4c487e0` at LEA `0x7a8d08` (object offset 0)

### `.?AVLOCAL_MESSAGE_MANAGER@sinetwork@@` — TD 0x57aacd0
- 模块: managers
- vftable: 0x4c48b10
- 虚函数槽:
  - vtable `0x4c48b10` slot 0: `0x7a9bb0` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VLOCAL_MESSAGE_MANAGER@sinetwork@@@sicore@@` — TD 0x57aad10
- 模块: managers
- vftable: 0x4c48d68
- 虚函数槽:
  - vtable `0x4c48d68` slot 0: `0x7a9ec0` (exception hit=True)
- 构造函数候选:
  - `0x7a9620` installs `0x4c48d68` at LEA `0x7a967a` (object offset 0)
  - `0x7a9bb0` installs `0x4c48d68` at LEA `0x7a9c0d` (object offset 0)
  - `0x7a9ec0` installs `0x4c48d68` at LEA `0x7a9ec8` (object offset 0)

### `.?AVANIMATION_MANAGER@sianim@@` — TD 0x57aae00
- 模块: managers
- vftable: 0x4c48dc8
- 虚函数槽:
  - vtable `0x4c48dc8` slot 0: `0x7aaf00` (exception hit=True)
- 构造函数候选:
  - `0x7aada0` installs `0x4c48dc8` at LEA `0x7aadae` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VANIMATION_MANAGER@sianim@@@sicore@@` — TD 0x57aae30
- 模块: managers
- vftable: 0x4c48eb0
- 虚函数槽:
  - vtable `0x4c48eb0` slot 0: `0x7aaf30` (exception hit=True)
- 构造函数候选:
  - `0x7aaf30` installs `0x4c48eb0` at LEA `0x7aaf38` (object offset 0)
  - `0x7aaf60` installs `0x4c48eb0` at LEA `0x7ab708` (object offset 0)

### `.?AVLEADERBOARDS_MANAGER@sidistribution@@` — TD 0x57ab260
- 模块: managers
- vftable: 0x4c4acc8
- 虚函数槽:
  - vtable `0x4c4acc8` slot 0: `0x7bff40` (exception hit=True)
- 构造函数候选:
  - `0x74d6900` installs `0x4c4acc8` at LEA `0x74d690e` (object offset 0)

### `.?AVACHIEVEMENTS_MANAGER@sidistribution@@` — TD 0x57ab360
- 模块: managers
- vftable: 0x4c4af20
- 虚函数槽:
  - vtable `0x4c4af20` slot 0: `0x7c4000` (exception hit=True)
- 构造函数候选:
  - `0x7c18c0` installs `0x4c4af20` at LEA `0x7c18fb` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@V<lambda_0>@?0??load_achievements@ACHIEVEMENTS_MANAGER@sidistribution@@AEAAXAEBVTYPED_LIST@sicore@@@Z@XV?$map@W4DISTRIBUTION_PLATFORM@sidistribution@@VSTRING@sicore@@U?$less@W4DISTRIBUTION_PLATFORM@sidistribution@@@std@@V?$allocator@U?$pair@$$CBW4DISTRIBUTION_PLATFORM@sidistribution@@VSTRING@sicore@@@std@@@6@@std@@III_N@std@@` — TD 0x57ab420
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_0>@?0??load_achievements@ACHIEVEMENTS_MANAGER@sidistribution@@AEAAXAEBVTYPED_LIST@sicore@@@Z@` — TD 0x57ab6b0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVDISTRIBUTION_MANAGER@sidistribution@@` — TD 0x57ab760
- 模块: managers
- vftable: 0x4c4b4d8, 0x4c4b4e8
- 虚函数槽:
  - vtable `0x4c4b4d8` slot 0: `0x7c7000` (exception hit=True)
  - vtable `0x4c4b4e8` slot 0: `0x7c70a0` (exception hit=True)
- 构造函数候选:
  - `0x75bb970` installs `0x4c4b4d8` at LEA `0x75bb978` (object offset 0)
  - `0x75bb970` installs `0x4c4b4e8` at LEA `0x75bb982` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VDISTRIBUTION_MANAGER@sidistribution@@@sicore@@` — TD 0x57ab7a0
- 模块: managers
- vftable: 0x4c4bf48
- 虚函数槽:
  - vtable `0x4c4bf48` slot 0: `0x7c7d20` (exception hit=True)
- 构造函数候选:
  - `0x7c6f70` installs `0x4c4bf48` at LEA `0x7c6fe3` (object offset 0)
  - `0x7c7000` installs `0x4c4bf48` at LEA `0x7c7076` (object offset 0)
  - `0x7c70a0` installs `0x4c4bf48` at LEA `0x7c711a` (object offset 0)
  - `0x7c7d20` installs `0x4c4bf48` at LEA `0x7c7d28` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@V<lambda_0>@?0??register_distribution_events_handler@DISTRIBUTION_MANAGER@sidistribution@@UEAAXPEAVDISTRIBUTION_EVENT_HANDLER@4@@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ab800
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_0>@?0??register_distribution_events_handler@DISTRIBUTION_MANAGER@sidistribution@@UEAAXPEAVDISTRIBUTION_EVENT_HANDLER@3@@Z@` — TD 0x57ab920
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_1>@?0??unregister_distribution_events_handler@DISTRIBUTION_MANAGER@sidistribution@@UEAAXPEAVDISTRIBUTION_EVENT_HANDLER@4@@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ab9c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_1>@?0??unregister_distribution_events_handler@DISTRIBUTION_MANAGER@sidistribution@@UEAAXPEAVDISTRIBUTION_EVENT_HANDLER@3@@Z@` — TD 0x57aba90
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_2>@?0??attempt_log_in@DISTRIBUTION_MANAGER@sidistribution@@QEAAXXZ@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57abb30
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_2>@?0??attempt_log_in@DISTRIBUTION_MANAGER@sidistribution@@QEAAXXZ@` — TD 0x57abbd0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_4>@?0??set_rich_presence@DISTRIBUTION_MANAGER@sidistribution@@UEAA_NAEBVSTRING@sicore@@@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57abc30
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_4>@?0??set_rich_presence@DISTRIBUTION_MANAGER@sidistribution@@UEAA_NAEBVSTRING@sicore@@@Z@` — TD 0x57abce0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_5>@?0??set_rich_presence_variable@DISTRIBUTION_MANAGER@sidistribution@@UEAA_NAEBVSTRING@sicore@@0@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57abd60
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_5>@?0??set_rich_presence_variable@DISTRIBUTION_MANAGER@sidistribution@@UEAA_NAEBVSTRING@sicore@@0@Z@` — TD 0x57abe20
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_6>@?0??owns_dlc@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NI@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57abeb0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_6>@?0??owns_dlc@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NI@Z@` — TD 0x57abf50
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_7>@?0??owns_any_dlc@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NXZ@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57abfb0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_7>@?0??owns_any_dlc@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NXZ@` — TD 0x57ac050
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_8>@?0??activate_game_workshop_overlay@DISTRIBUTION_MANAGER@sidistribution@@UEAAX_K@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac0b0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_8>@?0??activate_game_workshop_overlay@DISTRIBUTION_MANAGER@sidistribution@@UEAAX_K@Z@` — TD 0x57ac160
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_9>@?0??activate_game_workshop_overlay@DISTRIBUTION_MANAGER@sidistribution@@UEAAXAEBVSTRING@sicore@@@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac1e0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_9>@?0??activate_game_workshop_overlay@DISTRIBUTION_MANAGER@sidistribution@@UEAAXAEBVSTRING@sicore@@@Z@` — TD 0x57ac2a0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_10>@?0??activate_game_workshop_overlay_other_user_account@DISTRIBUTION_MANAGER@sidistribution@@UEAAX_KI@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac330
- 模块: managers, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_10>@?0??activate_game_workshop_overlay_other_user_account@DISTRIBUTION_MANAGER@sidistribution@@UEAAX_KI@Z@` — TD 0x57ac3f0
- 模块: managers, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_11>@?0??is_overlay_enabled@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NXZ@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac480
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_11>@?0??is_overlay_enabled@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NXZ@` — TD 0x57ac520
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_12>@?0??needs_restart@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NXZ@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac590
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_12>@?0??needs_restart@DISTRIBUTION_MANAGER@sidistribution@@UEBA_NXZ@` — TD 0x57ac630
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_13>@?0??clear_rich_presence@DISTRIBUTION_MANAGER@sidistribution@@UEAAXXZ@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac6a0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_13>@?0??clear_rich_presence@DISTRIBUTION_MANAGER@sidistribution@@UEAAXXZ@` — TD 0x57ac740
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_impl_no_alloc@V<lambda_15>@?0??set_game_status_is_enabled@DISTRIBUTION_MANAGER@sidistribution@@QEAAX_N@Z@XAEAVDISTRIBUTION_BASE@4@@std@@` — TD 0x57ac7b0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_15>@?0??set_game_status_is_enabled@DISTRIBUTION_MANAGER@sidistribution@@QEAAX_N@Z@` — TD 0x57ac860
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMULTIPLAYER_MANAGER@simultiplayer@@` — TD 0x57ad000
- 模块: managers
- vftable: 0x4c4d718, 0x4c4d728
- 虚函数槽:
  - vtable `0x4c4d718` slot 0: `0x7ddaa0` (exception hit=True)
  - vtable `0x4c4d728` slot 0: `0x7ddad0` (exception hit=True)
  - vtable `0x4c4d728` slot 1: `0x7dbbd0` (exception hit=True)
- 构造函数候选:
  - `0x7db2a0` installs `0x4c4d718` at LEA `0x7db2e0` (object offset 0)
  - `0x7db2a0` installs `0x4c4d728` at LEA `0x7db2ea` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VMULTIPLAYER_MANAGER@simultiplayer@@@sicore@@` — TD 0x57ad040
- 模块: managers
- vftable: 0x4c4dea0
- 虚函数槽:
  - vtable `0x4c4dea0` slot 0: `0x7ddc60` (exception hit=True)
- 构造函数候选:
  - `0x7db2a0` installs `0x4c4dea0` at LEA `0x7db2cd` (object offset 0)
  - `0x7db930` installs `0x4c4dea0` at LEA `0x7dba01` (object offset 0)
  - `0x7ddc60` installs `0x4c4dea0` at LEA `0x7ddc68` (object offset 0)

### `.?AUMULTIPLAYER_MANAGER_IMPL@?A0xB1BD82A5@simultiplayer@@` — TD 0x57ad0a0
- 模块: managers
- vftable: 0x4c4ded8
- 虚函数槽:
  - vtable `0x4c4ded8` slot 0: `0x7ddc90` (exception hit=True)
  - vtable `0x4c4ded8` slot 1: `0x7ddcc0` (exception hit=True)
- 构造函数候选:
  - `0x7db2a0` installs `0x4c4ded8` at LEA `0x7db32b` (object offset 0)

### `.?AVLOBBY_MANAGER_PLAYFAB@simultiplayer@@` — TD 0x57ae600
- 模块: managers
- vftable: 0x4c5a2d8, 0x4c5a398
- 虚函数槽:
  - vtable `0x4c5a2d8` slot 0: `0x85da20` (exception hit=True)
  - vtable `0x4c5a2d8` slot 1: `0x859770` (exception hit=True)
  - vtable `0x4c5a2d8` slot 2: `0x85bc10` (exception hit=True)
  - vtable `0x4c5a2d8` slot 3: `0x85c1d0` (exception hit=True)
  - vtable `0x4c5a2d8` slot 4: `0x859d50` (exception hit=True)
  - vtable `0x4c5a2d8` slot 5: `0x85c430` (exception hit=True)
  - vtable `0x4c5a2d8` slot 6: `0x85c3f0` (exception hit=True)
  - vtable `0x4c5a398` slot 0: `0x85daa0` (exception hit=True)
- 构造函数候选:
  - `0x859210` installs `0x4c5a2d8` at LEA `0x859255` (object offset 0)
  - `0x859210` installs `0x4c5a398` at LEA `0x85925f` (object offset 40)

### `.?AUPRIMARY_LOBBY_MANAGER_BASE@simultiplayer@@` — TD 0x57ae640
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVLOBBY_MANAGER_STEAMWORKS@simultiplayer@@` — TD 0x57ae900
- 模块: managers
- vftable: 0x4c5c1d8
- 虚函数槽:
  - vtable `0x4c5c1d8` slot 0: `0x862dc0` (exception hit=True)
  - vtable `0x4c5c1d8` slot 1: `0x862800` (exception hit=True)
  - vtable `0x4c5c1d8` slot 2: `0x8629f0` (exception hit=True)
  - vtable `0x4c5c1d8` slot 3: `0x862ab0` (exception hit=True)
  - vtable `0x4c5c1d8` slot 4: `0x862c50` (exception hit=True)
- 构造函数候选:
  - `0x8624a0` installs `0x4c5c1d8` at LEA `0x8624c1` (object offset 0)

### `.?AUSECONDARY_LOBBY_MANAGER_BASE@simultiplayer@@` — TD 0x57ae940
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$CCallback@ULOBBY_MANAGER_STEAMWORKS_IMPL@?A0x4D2BF546@simultiplayer@@$$CBUGameRichPresenceJoinRequested_t@@$0A@@@` — TD 0x57ae9c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVLOBBY_MANAGER_EPIC@simultiplayer@@` — TD 0x57aea50
- 模块: managers
- vftable: 0x4c5c628, 0x4c5c678
- 虚函数槽:
  - vtable `0x4c5c628` slot 0: `0x865700` (exception hit=True)
  - vtable `0x4c5c628` slot 1: `0x863460` (exception hit=True)
  - vtable `0x4c5c628` slot 2: `0x8640d0` (exception hit=True)
  - vtable `0x4c5c628` slot 3: `0x864680` (exception hit=True)
  - vtable `0x4c5c628` slot 4: `0x864e00` (exception hit=True)
  - vtable `0x4c5c678` slot 0: `0x865730` (exception hit=True)
- 构造函数候选:
  - `0x8630b0` installs `0x4c5c628` at LEA `0x8630f0` (object offset 0)
  - `0x8630b0` installs `0x4c5c678` at LEA `0x8630fa` (object offset 40)

### `.?AV?$_Func_impl_no_alloc@V<lambda_2>@?0??on_user_account_event_user_logged_out@LOBBY_MANAGER_EPIC@simultiplayer@@UEAAXXZ@X$$V@std@@` — TD 0x57aeca0
- 模块: managers, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_2>@?0??on_user_account_event_user_logged_out@LOBBY_MANAGER_EPIC@simultiplayer@@UEAAXXZ@` — TD 0x57aed40
- 模块: managers, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVEVENT_MANAGER@sicore@@` — TD 0x57b3e00
- 模块: managers
- vftable: 0x4d82cc0
- 虚函数槽:
  - vtable `0x4d82cc0` slot 0: `0x9fd150` (exception hit=True)
- 构造函数候选:
  - `0x9fa910` installs `0x4d82cc0` at LEA `0x9fa9e8` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VEVENT_MANAGER@sicore@@@sicore@@` — TD 0x57b3e30
- 模块: managers
- vftable: 0x4d82d70
- 虚函数槽:
  - vtable `0x4d82d70` slot 0: `0x9fdd00` (exception hit=True)
- 构造函数候选:
  - `0x9fd150` installs `0x4d82d70` at LEA `0x9fd180` (object offset 0)
  - `0x9fdd00` installs `0x4d82d70` at LEA `0x9fdd08` (object offset 0)

### `.?AVGAME_AUDIT_MANAGER@game_simulation_audit@@` — TD 0x57b3e80
- 模块: managers
- vftable: 0x4d83f60, 0x4d83f78, 0x4d83f98
- 虚函数槽:
  - vtable `0x4d83f60` slot 0: `0xa0bfc0` (exception hit=True)
  - vtable `0x4d83f78` slot 0: `0xa0c100` (exception hit=True)
  - vtable `0x4d83f78` slot 1: `0xa0aa80` (exception hit=True)
  - vtable `0x4d83f98` slot 0: `0xa0c240` (exception hit=True)
  - vtable `0x4d83f98` slot 1: `0xa09040` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VGAME_AUDIT_MANAGER@game_simulation_audit@@@sicore@@` — TD 0x57b3ec0
- 模块: managers
- vftable: 0x4d850e8
- 虚函数槽:
  - vtable `0x4d850e8` slot 0: `0xa0d0e0` (exception hit=True)
- 构造函数候选:
  - `0x9fe7a0` installs `0x4d850e8` at LEA `0x9fe8a6` (object offset 0)
  - `0xa0bfc0` installs `0x4d850e8` at LEA `0xa0c0cb` (object offset 0)
  - `0xa0c100` installs `0x4d850e8` at LEA `0xa0c20e` (object offset 0)
  - `0xa0c240` installs `0x4d850e8` at LEA `0xa0c355` (object offset 0)
  - `0xa0d0e0` installs `0x4d850e8` at LEA `0xa0d0e8` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@V<lambda_0>@?0??update@GAME_AUDIT_MANAGER@game_simulation_audit@@UEAAXXZ@X$$V@std@@` — TD 0x57b3fd0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_0>@?0??update@GAME_AUDIT_MANAGER@game_simulation_audit@@UEAAXXZ@` — TD 0x57b4050
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VTYPED_TRAITS_MANAGER@sicore@@@sicore@@` — TD 0x57b4190
- 模块: managers
- vftable: 0x4d854d0
- 虚函数槽:
  - vtable `0x4d854d0` slot 0: `0xa155c0` (exception hit=True)
- 构造函数候选:
  - `0xa155c0` installs `0x4d854d0` at LEA `0xa155c8` (object offset 0)
  - `0xa155f0` installs `0x4d854d0` at LEA `0xa155f8` (object offset 0)

### `.?AVTYPED_TRAITS_MANAGER@sicore@@` — TD 0x57b41e0
- 模块: managers
- vftable: 0x4d85538
- 虚函数槽:
  - vtable `0x4d85538` slot 0: `0xa155f0` (exception hit=True)
- 构造函数候选:
  - `0x4b60` installs `0x4d85538` at LEA `0x4bfd` (object offset 0)
  - `0xa15400` installs `0x4d85538` at LEA `0xa15477` (object offset 0)

### `.?AV?$AUTOMATIC_SINGLETON@VTYPED_TRAITS_MANAGER@sicore@@@sicore@@` — TD 0x57b4220
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVSETTINGS_MANAGER@siapplication@@` — TD 0x57b4720
- 模块: managers
- vftable: 0x4d86ec8
- 虚函数槽:
  - vtable `0x4d86ec8` slot 0: `0xa2aad0` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VSETTINGS_MANAGER@siapplication@@@sicore@@` — TD 0x57b4760
- 模块: managers
- vftable: 0x4d870e8
- 虚函数槽:
  - vtable `0x4d870e8` slot 0: `0xa2ad30` (exception hit=True)
- 构造函数候选:
  - `0xa26070` installs `0x4d870e8` at LEA `0xa260ab` (object offset 0)
  - `0xa262e0` installs `0x4d870e8` at LEA `0xa26497` (object offset 0)
  - `0xa2ad30` installs `0x4d870e8` at LEA `0xa2ad38` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@V<lambda_0>@SETTINGS_MANAGER@siapplication@@V?$unique_ptr@VRECORD_PARSER@sixml@@U?$default_delete@VRECORD_PARSER@sixml@@@std@@@std@@$$V@std@@` — TD 0x57b47c0
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_0>@SETTINGS_MANAGER@siapplication@@` — TD 0x57b4880
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVSETTINGS_MANAGER_BASE@siapplication@@` — TD 0x57b48c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VVARIABLE_MANAGER@sixml@@@sicore@@` — TD 0x57b4940
- 模块: managers
- vftable: 0x4d87550
- 虚函数槽:
  - vtable `0x4d87550` slot 0: `0xa30910` (exception hit=True)
- 构造函数候选:
  - `0xa30910` installs `0x4d87550` at LEA `0xa30918` (object offset 0)
  - `0xa30940` installs `0x4d87550` at LEA `0xa309ea` (object offset 0)

### `.?AVVARIABLE_MANAGER@sixml@@` — TD 0x57b4990
- 模块: managers
- vftable: 0x4d875b8
- 虚函数槽:
  - vtable `0x4d875b8` slot 0: `0xa30940` (exception hit=True)
- 构造函数候选:
  - `0x3b2d780` installs `0x4d875b8` at LEA `0x3b2d7ea` (object offset 0)
  - `0x3b2dbf0` installs `0x4d875b8` at LEA `0x3b2dc21` (object offset 0)
  - `0x4543730` installs `0x4d875b8` at LEA `0x4543787` (object offset 0)
  - `0x80bf0f0` installs `0x4d875b8` at LEA `0x80bf136` (object offset 0)
  - `0x80bf0f0` installs `0x4d875b8` at LEA `0x80bf18d` (object offset 0)

### `.?AV?$AUTOMATIC_SINGLETON@VVARIABLE_MANAGER@sixml@@@sicore@@` — TD 0x57b49c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVAGENT_MANAGER@@` — TD 0x57b6c50
- 模块: managers
- vftable: 0x4d8dc00
- 虚函数槽:
  - vtable `0x4d8dc00` slot 0: `0xa98c00` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4d8dc00` at LEA `0xa632f6` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VAGENT_MANAGER@@@sicore@@` — TD 0x57b6c80
- 模块: managers
- vftable: 0x4d8dcb0
- 虚函数槽:
  - vtable `0x4d8dcb0` slot 0: `0xa98c30` (exception hit=True)
- 构造函数候选:
  - `0xa98c30` installs `0x4d8dcb0` at LEA `0xa98c38` (object offset 0)
  - `0xa98c60` installs `0x4d8dcb0` at LEA `0xa98f87` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VFEEDER_CLUB_MANAGER@@@sicore@@` — TD 0x57b6cd0
- 模块: managers
- vftable: 0x4d8dcf0
- 虚函数槽:
  - vtable `0x4d8dcf0` slot 0: `0xa993d0` (exception hit=True)
- 构造函数候选:
  - `0xa98fd0` installs `0x4d8dcf0` at LEA `0xa9936a` (object offset 0)
  - `0xa993d0` installs `0x4d8dcf0` at LEA `0xa993d8` (object offset 0)
  - `0xea6b530` installs `0x4d8dcf0` at LEA `0xea6b550` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VJOB_CENTRE_MANAGER@@@sicore@@` — TD 0x57b6d20
- 模块: managers
- vftable: 0x4d8dd10
- 虚函数槽:
  - vtable `0x4d8dd10` slot 0: `0xa99430` (exception hit=True)
- 构造函数候选:
  - `0xa99430` installs `0x4d8dd10` at LEA `0xa99438` (object offset 0)
  - `0x18917c0` installs `0x4d8dd10` at LEA `0x18918be` (object offset 0)
  - `0x18918f0` installs `0x4d8dd10` at LEA `0x18919f1` (object offset 0)
  - `0xe06e390` installs `0x4d8dd10` at LEA `0xe06e3a6` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VMANAGER_MANAGER@@@sicore@@` — TD 0x57b6d70
- 模块: managers
- vftable: 0x4d8dd50
- 虚函数槽:
  - vtable `0x4d8dd50` slot 0: `0xa99660` (exception hit=True)
- 构造函数候选:
  - `0xa99660` installs `0x4d8dd50` at LEA `0xa99668` (object offset 0)
  - `0x1d08080` installs `0x4d8dd50` at LEA `0x1d08094` (object offset 0)
  - `0x1d080c0` installs `0x4d8dd50` at LEA `0x1d080d5` (object offset 0)
  - `0xedfdaa0` installs `0x4d8dd50` at LEA `0xedfdabf` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VMORALE_MANAGER@@@sicore@@` — TD 0x57b6dc0
- 模块: managers
- vftable: 0x4d8dd40
- 虚函数槽:
  - vtable `0x4d8dd40` slot 0: `0xa99630` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4d8dd40` at LEA `0xa62be0` (object offset 0)
  - `0xa99630` installs `0x4d8dd40` at LEA `0xa99638` (object offset 0)
  - `0x2522080` installs `0x4d8dd40` at LEA `0x2522094` (object offset 0)
  - `0x25220c0` installs `0x4d8dd40` at LEA `0x25220d5` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VPERSON_PROGRESSION_MANAGER@@@sicore@@` — TD 0x57b6e10
- 模块: managers
- vftable: 0x4d8dce0
- 虚函数槽:
  - vtable `0x4d8dce0` slot 0: `0xa98fa0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4d8dce0` at LEA `0xa6319c` (object offset 0)
  - `0xa98fa0` installs `0x4d8dce0` at LEA `0xa98fa8` (object offset 0)
  - `0x3699970` installs `0x4d8dce0` at LEA `0x3699984` (object offset 0)
  - `0x36999b0` installs `0x4d8dce0` at LEA `0x36999c5` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VPLAYER_BUYIN_MANAGER@@@sicore@@` — TD 0x57b6e60
- 模块: managers
- vftable: 0x4d8dd00
- 虚函数槽:
  - vtable `0x4d8dd00` slot 0: `0xa99400` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4d8dd00` at LEA `0xa63037` (object offset 0)
  - `0xa99400` installs `0x4d8dd00` at LEA `0xa99408` (object offset 0)
  - `0x341f9d0` installs `0x4d8dd00` at LEA `0x341f9e4` (object offset 0)
  - `0x341fa10` installs `0x4d8dd00` at LEA `0x341fa25` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VSTATS_OUTPUT_MANAGER@@@sicore@@` — TD 0x57b6eb0
- 模块: managers
- vftable: 0x4d8dd20
- 虚函数槽:
  - vtable `0x4d8dd20` slot 0: `0xa99460` (exception hit=True)
- 构造函数候选:
  - `0xa99460` installs `0x4d8dd20` at LEA `0xa99468` (object offset 0)
  - `0x36793e0` installs `0x4d8dd20` at LEA `0x36793e8` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VTRAINING_CAMP_MANAGER@@@sicore@@` — TD 0x57b6f00
- 模块: managers, training
- vftable: 0x4d8dd30
- 虚函数槽:
  - vtable `0x4d8dd30` slot 0: `0xa99600` (exception hit=True)
- 构造函数候选:
  - `0xa99600` installs `0x4d8dd30` at LEA `0xa99608` (object offset 0)
  - `0x32c5330` installs `0x4d8dd30` at LEA `0x32c5501` (object offset 0)
  - `0x12d0b960` installs `0x4d8dd30` at LEA `0x12d0b976` (object offset 0)

### `.?AVMATCHDAY_MANAGER@@` — TD 0x57b7100
- 模块: simatch, managers
- vftable: 0x4d8e6f0, 0x4d8e708
- 虚函数槽:
  - vtable `0x4d8e6f0` slot 0: `0xadd6e0` (exception hit=True)
  - vtable `0x4d8e708` slot 0: `0xadd710` (exception hit=True)
  - vtable `0x4d8e708` slot 1: `0xa9ca10` (exception hit=True)
- 构造函数候选:
  - `0x850e3c0` installs `0x4d8e6f0` at LEA `0x850e403` (object offset 0)
  - `0x850e3c0` installs `0x4d8e708` at LEA `0x850e40d` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VMATCHDAY_MANAGER@@@sicore@@` — TD 0x57b7130
- 模块: simatch, managers
- vftable: 0x4d8f7d8
- 虚函数槽:
  - vtable `0x4d8f7d8` slot 0: `0xae7c60` (exception hit=True)
- 构造函数候选:
  - `0xa9a830` installs `0x4d8f7d8` at LEA `0xa9b1d0` (object offset 0)
  - `0xae7c60` installs `0x4d8f7d8` at LEA `0xae7c68` (object offset 0)
  - `0x850e3c0` installs `0x4d8f7d8` at LEA `0x850e3e1` (object offset 0)

### `.?AVB_CLUB_MANAGER_INFORMED_MAIN_CLUB_PLAYERS_MADE_AVAILABLE_NEWS@@` — TD 0x57b71d0
- 模块: managers
- vftable: 0x4d8ebb8
- 虚函数槽:
  - vtable `0x4d8ebb8` slot 0: `0xae6040` (exception hit=True)
- 构造函数候选:
  - `0xaa0100` installs `0x4d8ebb8` at LEA `0xaa729a` (object offset 0)
  - `0xabc810` installs `0x4d8ebb8` at LEA `0xabeb78` (object offset 0)
  - `0x178e9a0` installs `0x4d8ebb8` at LEA `0x17a256d` (object offset 0)

### `.?AVB_CLUB_MANAGER_WARNING_PLAYERS_USED_BY_MAIN_CLUB_NEWS@@` — TD 0x57b7230
- 模块: managers
- vftable: 0x4d8e9b8
- 虚函数槽:
  - vtable `0x4d8e9b8` slot 0: `0xae5f40` (exception hit=True)
- 构造函数候选:
  - `0xaa0100` installs `0x4d8e9b8` at LEA `0xaa6fbe` (object offset 0)
  - `0xabc810` installs `0x4d8e9b8` at LEA `0xabe8de` (object offset 0)
  - `0x178e9a0` installs `0x4d8e9b8` at LEA `0x17a093f` (object offset 0)

### `.?AVMAIN_CLUB_MANAGER_TO_HAVE_FIRST_CHOICE_ON_OTHER_TEAM_PLAYERS_NEWS@@` — TD 0x57b7280
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTRANSFER_MANAGER@@` — TD 0x57b7aa0
- 模块: managers, transfer
- vftable: 0x4d90898, 0x4d908a8, 0x4d908d8
- 虚函数槽:
  - vtable `0x4d90898` slot 0: `0xc27e00` (exception hit=True)
  - vtable `0x4d908a8` slot 0: `0xc27e30` (exception hit=True)
  - vtable `0x4d908a8` slot 1: `0xc04d10` (exception hit=True)
  - vtable `0x4d908d8` slot 0: `0xc27e70` (exception hit=True)
  - vtable `0x4d908d8` slot 1: `0xbfe620` (exception hit=True)
  - vtable `0x4d908d8` slot 2: `0xbfe660` (exception hit=True)
  - vtable `0x4d908d8` slot 3: `0xbfe6a0` (exception hit=True)
  - vtable `0x4d908d8` slot 4: `0xc012c0` (exception hit=True)
  - vtable `0x4d908d8` slot 5: `0xaed6f0` (exception hit=True)
  - vtable `0x4d908d8` slot 6: `0xc27eb0` (exception hit=True)
  - vtable `0x4d908d8` slot 7: `0xbe58a0` (exception hit=True)
  - vtable `0x4d908d8` slot 8: `0xbe47c0` (exception hit=True)
- 构造函数候选:
  - `0xaeb810` installs `0x4d90898` at LEA `0xaeb8bc` (object offset 0)
  - `0xaeb810` installs `0x4d908a8` at LEA `0xaeb8c6` (object offset 8)
  - `0xaeb810` installs `0x4d908d8` at LEA `0xaeb8d1` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VTRANSFER_MANAGER@@@sicore@@` — TD 0x57b7ad0
- 模块: managers, transfer
- vftable: 0x4d9acc0
- 虚函数槽:
  - vtable `0x4d9acc0` slot 0: `0xc3b6b0` (exception hit=True)
- 构造函数候选:
  - `0xaeb810` installs `0x4d9acc0` at LEA `0xaeb838` (object offset 0)
  - `0xaec2a0` installs `0x4d9acc0` at LEA `0xaed6cf` (object offset 0)
  - `0xc3b6b0` installs `0x4d9acc0` at LEA `0xc3b6b8` (object offset 0)

### `.?AVBASE_TRANSFER_MANAGER@@` — TD 0x57b8bd0
- 模块: managers, transfer
- vftable: 0x4eb7788
- 虚函数槽:
  - vtable `0x4eb7788` slot 0: `0x1a9a4a0` (exception hit=True)
- 构造函数候选:
  - `0xaeb810` installs `0x4eb7788` at LEA `0xaeb850` (object offset 0)
  - `0x1a89cb0` installs `0x4eb7788` at LEA `0x1a89cbc` (object offset 0)

### `.?AVPLAY_FIXTURE_MANAGER@@` — TD 0x57b9950
- 模块: managers
- vftable: 0x4d9dde0
- 虚函数槽:
  - vtable `0x4d9dde0` slot 0: `0xc50440` (exception hit=True)
- 构造函数候选:
  - `0xc43280` installs `0x4d9dde0` at LEA `0xc432aa` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VPLAY_FIXTURE_MANAGER@@@sicore@@` — TD 0x57b9980
- 模块: managers
- vftable: 0x4d9e308
- 虚函数槽:
  - vtable `0x4d9e308` slot 0: `0xc516d0` (exception hit=True)
- 构造函数候选:
  - `0xc444a0` installs `0x4d9e308` at LEA `0xc449c1` (object offset 0)
  - `0xc516d0` installs `0x4d9e308` at LEA `0xc516d8` (object offset 0)

### `.?AVUNLOCKABLE_MANAGER@@` — TD 0x57b9a50
- 模块: managers
- vftable: 0x4d9e3d8, 0x4d9e3e8, 0x4d9e468
- 虚函数槽:
  - vtable `0x4d9e3d8` slot 0: `0xc542a0` (exception hit=True)
  - vtable `0x4d9e3e8` slot 0: `0xc523f0` (exception hit=True)
  - vtable `0x4d9e3e8` slot 1: `0xc525d0` (exception hit=True)
  - vtable `0x4d9e3e8` slot 2: `0xc52670` (exception hit=True)
  - vtable `0x4d9e468` slot 0: `0xc545a0` (exception hit=True)
- 构造函数候选:
  - `0x88bca20` installs `0x4d9e3d8` at LEA `0x88bca36` (object offset 0)
  - `0x88bca20` installs `0x4d9e3e8` at LEA `0x88bca40` (object offset 8)
  - `0x88bca20` installs `0x4d9e468` at LEA `0x88bca4b` (object offset 16)

### `.?AV?$MANUAL_SINGLETON@VUNLOCKABLE_MANAGER@@@sicore@@` — TD 0x57b9a80
- 模块: managers
- vftable: 0x4d9e828
- 虚函数槽:
  - vtable `0x4d9e828` slot 0: `0xc54720` (exception hit=True)
- 构造函数候选:
  - `0xc52180` installs `0x4d9e828` at LEA `0xc52273` (object offset 0)
  - `0xc542a0` installs `0x4d9e828` at LEA `0xc543a7` (object offset 0)
  - `0xc54460` installs `0x4d9e828` at LEA `0xc54567` (object offset 0)
  - `0xc545a0` installs `0x4d9e828` at LEA `0xc546a7` (object offset 0)
  - `0xc54720` installs `0x4d9e828` at LEA `0xc54728` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VMANAGER_FILTER_LIST@@@sicore@@` — TD 0x57b9cd0
- 模块: managers
- vftable: 0x4d9eea8
- 虚函数槽:
  - vtable `0x4d9eea8` slot 0: `0xc587b0` (exception hit=True)
  - vtable `0x4d9eea8` slot 1: `0xc587e0` (exception hit=True)
- 构造函数候选:
  - `0xc54be0` installs `0x4d9eea8` at LEA `0xc56167` (object offset 0)
  - `0xc58bd0` installs `0x4d9eea8` at LEA `0xc58c34` (object offset 0)

### `.?AVMANAGER_FILTER_LIST@@` — TD 0x57b9d20
- 模块: managers
- vftable: 0x4d9ef28
- 虚函数槽:
  - vtable `0x4d9ef28` slot 0: `0xc589a0` (exception hit=True)
  - vtable `0x4d9ef28` slot 1: `0xc58bd0` (exception hit=True)
  - vtable `0x4d9ef28` slot 2: `0x81cda0` (exception hit=True)
  - vtable `0x4d9ef28` slot 3: `0x81ce70` (exception hit=True)
- 构造函数候选:
  - `0xc587e0` installs `0x4d9ef28` at LEA `0xc58880` (object offset 0)
  - `0x1ce4910` installs `0x4d9ef28` at LEA `0x1ce4a38` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VMANAGER_FILTER@@@sicore@@` — TD 0x57bc590
- 模块: managers
- vftable: 0x4d9ee68
- 虚函数槽:
  - vtable `0x4d9ee68` slot 0: `0xc58710` (exception hit=True)
  - vtable `0x4d9ee68` slot 1: `0xc58740` (exception hit=True)
- 构造函数候选:
  - `0xc54be0` installs `0x4d9ee68` at LEA `0xc56111` (object offset 0)
  - `0x393d270` installs `0x4d9ee68` at LEA `0x393d2d4` (object offset 0)

### `.?AVFILE_MANAGER@sicore@@` — TD 0x57bc820
- 模块: managers
- vftable: 0x4da70f8
- 虚函数槽:
  - vtable `0x4da70f8` slot 0: `0xc6a320` (exception hit=True)
- 构造函数候选:
  - `0x9fa910` installs `0x4da70f8` at LEA `0x9fac22` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VFILE_MANAGER@sicore@@@sicore@@` — TD 0x57bc850
- 模块: managers
- vftable: 0x4da7318
- 虚函数槽:
  - vtable `0x4da7318` slot 0: `0xc6a3b0` (exception hit=True)
- 构造函数候选:
  - `0x9fae60` installs `0x4da7318` at LEA `0x9fae75` (object offset 0)
  - `0xc6a320` installs `0x4da7318` at LEA `0xc6a33e` (object offset 0)
  - `0xc6a3b0` installs `0x4da7318` at LEA `0xc6a3b8` (object offset 0)

### `.?AV?$INITIALISABLE_OBJECT@VFILE_MANAGER@sicore@@V?$DEFAULT_INITIALISABLE_OBJECT_TRAITS@VFILE_MANAGER@sicore@@@2@@sicore@@` — TD 0x57bc8a0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$BASE_INITIALISABLE_OBJECT@VFILE_MANAGER@sicore@@V?$DEFAULT_INITIALISABLE_OBJECT_TRAITS@VFILE_MANAGER@sicore@@@2@@sicore@@` — TD 0x57bc930
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFILE_MANAGER_WINDOWS@sicore@@` — TD 0x57bc9c0
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFILE_MANAGER_BASE@sicore@@` — TD 0x57bca00
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVRESOURCE_MANAGER@siapplication@@` — TD 0x57bcb70
- 模块: managers
- vftable: 0x4da7670
- 虚函数槽:
  - vtable `0x4da7670` slot 0: `0xc78f10` (exception hit=True)
- 构造函数候选:
  - `0xc70910` installs `0x4da7670` at LEA `0xc70936` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VRESOURCE_MANAGER@siapplication@@@sicore@@` — TD 0x57bcbb0
- 模块: managers
- vftable: 0x4da7888
- 虚函数槽:
  - vtable `0x4da7888` slot 0: `0xc79bb0` (exception hit=True)
- 构造函数候选:
  - `0xc70e20` installs `0x4da7888` at LEA `0xc70e65` (object offset 0)
  - `0xc71560` installs `0x4da7888` at LEA `0xc71d5a` (object offset 0)
  - `0xc79bb0` installs `0x4da7888` at LEA `0xc79bb8` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@V<lambda_0>@RESOURCE_MANAGER@siapplication@@V?$unique_ptr@VRECORD_PARSER@sixml@@U?$default_delete@VRECORD_PARSER@sixml@@@std@@@std@@$$V@std@@` — TD 0x57bcc50
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_0>@RESOURCE_MANAGER@siapplication@@` — TD 0x57bcd10
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VRESOURCE_ID_MANAGER@siapplication@@@sicore@@` — TD 0x57bcdf0
- 模块: managers
- vftable: 0x4da78b0
- 虚函数槽:
  - vtable `0x4da78b0` slot 0: `0xc7a330` (exception hit=True)
- 构造函数候选:
  - `0xc7a2d0` installs `0x4da78b0` at LEA `0xc7a2ef` (object offset 0)
  - `0xc7a330` installs `0x4da78b0` at LEA `0xc7a338` (object offset 0)
  - `0x39fa5b0` installs `0x4da78b0` at LEA `0x39fa5bb` (object offset 0)
  - `0x39fa5f0` installs `0x4da78b0` at LEA `0x39fa5fb` (object offset 0)

### `.?AVSI_LIVE_MANAGER@@` — TD 0x57bcf50
- 模块: managers
- vftable: 0x4da7da8, 0x4da7db8, 0x4da7dd8
- 虚函数槽:
  - vtable `0x4da7da8` slot 0: `0xc81b40` (exception hit=True)
  - vtable `0x4da7db8` slot 0: `0xc81b70` (exception hit=True)
  - vtable `0x4da7db8` slot 1: `0xc80710` (exception hit=True)
  - vtable `0x4da7dd8` slot 0: `0xc81bb0` (exception hit=True)
- 构造函数候选:
  - `0xc7eaa0` installs `0x4da7da8` at LEA `0xc7eb22` (object offset 0)
  - `0xc7eaa0` installs `0x4da7db8` at LEA `0xc7eb2c` (object offset 8)
  - `0xc7eaa0` installs `0x4da7dd8` at LEA `0xc7eb37` (object offset 16)

### `.?AV?$MANUAL_SINGLETON@VSI_LIVE_MANAGER@@@sicore@@` — TD 0x57bcf80
- 模块: managers
- vftable: 0x4da8040
- 虚函数槽:
  - vtable `0x4da8040` slot 0: `0xc81bf0` (exception hit=True)
- 构造函数候选:
  - `0xc7eaa0` installs `0x4da8040` at LEA `0xc7eaba` (object offset 0)
  - `0xc805a0` installs `0x4da8040` at LEA `0xc806ec` (object offset 0)
  - `0xc81bf0` installs `0x4da8040` at LEA `0xc81bf8` (object offset 0)

### `.?AVSI_LIVE_DBC_MANAGER@@` — TD 0x57bd000
- 模块: managers
- vftable: 0x4da8138, 0x4da8148, 0x4da8168
- 虚函数槽:
  - vtable `0x4da8138` slot 0: `0xc82c60` (exception hit=True)
  - vtable `0x4da8148` slot 0: `0xc82c90` (exception hit=True)
  - vtable `0x4da8148` slot 1: `0xc82b70` (exception hit=True)
  - vtable `0x4da8168` slot 0: `0xc82cd0` (exception hit=True)
  - vtable `0x4da8168` slot 1: `0xc821f0` (exception hit=True)
- 构造函数候选:
  - `0xc81e50` installs `0x4da8138` at LEA `0xc81edf` (object offset 0)
  - `0xc81e50` installs `0x4da8148` at LEA `0xc81ee9` (object offset 8)
  - `0xc81e50` installs `0x4da8168` at LEA `0xc81ef4` (object offset 16)

### `.?AV?$MANUAL_SINGLETON@VSI_LIVE_DBC_MANAGER@@@sicore@@` — TD 0x57bd030
- 模块: managers
- vftable: 0x4da83d8
- 虚函数槽:
  - vtable `0x4da83d8` slot 0: `0xc852e0` (exception hit=True)
- 构造函数候选:
  - `0xc81e50` installs `0x4da83d8` at LEA `0xc81e68` (object offset 0)
  - `0xc82010` installs `0x4da83d8` at LEA `0xc821d9` (object offset 0)
  - `0xc852e0` installs `0x4da83d8` at LEA `0xc852e8` (object offset 0)

### `.?AVSTARTING_MANAGER_HOF_RECORD@db@@` — TD 0x57bd330
- 模块: db, managers
- vftable: 0x4db4ef8
- 虚函数槽:
  - vtable `0x4db4ef8` slot 0: `0xdc4100` (exception hit=True)
  - vtable `0x4db4ef8` slot 1: `0xf19160` (exception hit=True)
  - vtable `0x4db4ef8` slot 2: `0xf17ba0` (exception hit=True)
- 构造函数候选:
  - `0xcd7500` installs `0x4db4ef8` at LEA `0xcd801d` (object offset 0)
  - `0xd69980` installs `0x4db4ef8` at LEA `0xd69b56` (object offset 0)
  - `0xd69980` installs `0x4db4ef8` at LEA `0xd69db9` (object offset 0)
  - `0xd69980` installs `0x4db4ef8` at LEA `0xd69e99` (object offset 0)
  - `0xd69980` installs `0x4db4ef8` at LEA `0xd69f6d` (object offset 0)
  - `0xd69980` installs `0x4db4ef8` at LEA `0xd6a149` (object offset 0)
  - `0xd69980` installs `0x4db4ef8` at LEA `0xd6a7c9` (object offset 0)

### `.?AV?$DATABASE_TABLE@VSTARTING_MANAGER_HOF_RECORD@db@@@db@@` — TD 0x57be060
- 模块: db, managers
- vftable: 0x4da9ef8
- 虚函数槽:
  - vtable `0x4da9ef8` slot 0: `0xdb7d20` (exception hit=True)
  - vtable `0x4da9ef8` slot 1: `0xd6a9e0` (exception hit=True)
- 构造函数候选:
  - `0xc94320` installs `0x4da9ef8` at LEA `0xc970d7` (object offset 0)

### `.?AVTRANSLATABLE_MANAGER@simatch@@` — TD 0x57be930
- 模块: simatch, db, managers
- vftable: 0x4db72c0
- 虚函数槽:
  - vtable `0x4db72c0` slot 0: `0xe01e70` (exception hit=True)
- 构造函数候选:
  - `0xcdb880` installs `0x4db72c0` at LEA `0xcdb970` (object offset 0)
  - `0xe15750` installs `0x4db72c0` at LEA `0xe15854` (object offset 0)

### `.?AVGAME_MATCH_MANAGER@@` — TD 0x57bfc30
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMATCH_MANAGER@simatch@@` — TD 0x57bfc60
- 模块: simatch, managers
- vftable: 0x4f28638
- 虚函数槽:
  - vtable `0x4f28638` slot 0: `0x151140` (exception hit=True)
- 构造函数候选:
  - `0x151230` installs `0x4f28638` at LEA `0x15123e` (object offset 0)
  - `0x18a900` installs `0x4f28638` at LEA `0x18ae04` (object offset 0)

### `.?AUMATCH_MANAGER_TACTICAL_INPUT@simatch@@` — TD 0x57bfd00
- 模块: simatch, managers, tactics
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AUMATCH_MANAGER_ADDITIONAL_TACTICAL_INPUT@simatch@@` — TD 0x57bfd40
- 模块: simatch, managers, tactics
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AUMATCH_MANAGER_INPUT@simatch@@` — TD 0x57bfd90
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVSTATS_MANAGER@simatchshared@@` — TD 0x57bfdd0
- 模块: simatch, managers
- vftable: 0x4dbbc98
- 虚函数槽:
  - vtable `0x4dbbc98` slot 0: `0x4bc1aa0` (exception hit=True)
- 构造函数候选:
  - `0x4ba15a0` installs `0x4dbbc98` at LEA `0x4ba15e2` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VSTATS_MANAGER@simatchshared@@@sicore@@` — TD 0x57bfe10
- 模块: simatch, managers
- vftable: 0x4dbbd40
- 虚函数槽:
  - vtable `0x4dbbd40` slot 0: `0xe249e0` (exception hit=True)
- 构造函数候选:
  - `0xe249e0` installs `0x4dbbd40` at LEA `0xe249e8` (object offset 0)
  - `0x4bc1aa0` installs `0x4dbbd40` at LEA `0x4bc1ac6` (object offset 0)

### `.?AVSTAT_DISTRIBUTION_MANAGER@simatchshared@@` — TD 0x57bfe60
- 模块: simatch, managers
- vftable: 0x4dbbd70
- 虚函数槽:
  - vtable `0x4dbbd70` slot 0: `0xe24a10` (exception hit=True)
- 构造函数候选:
  - `0x4ba1ed0` installs `0x4dbbd70` at LEA `0x4ba1ef6` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VSTAT_DISTRIBUTION_MANAGER@simatchshared@@@sicore@@` — TD 0x57bfea0
- 模块: simatch, managers
- vftable: 0x4dbbe20
- 虚函数槽:
  - vtable `0x4dbbe20` slot 0: `0xe24a40` (exception hit=True)
- 构造函数候选:
  - `0xe24a10` installs `0x4dbbe20` at LEA `0xe24a18` (object offset 0)
  - `0xe24a40` installs `0x4dbbe20` at LEA `0xe24a48` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VMATCH_PLAYER_RATINGS_MANAGER@simatch@@@sicore@@` — TD 0x57bff00
- 模块: simatch, managers
- vftable: 0x4dbbe50
- 虚函数槽:
  - vtable `0x4dbbe50` slot 0: `0xe24a70` (exception hit=True)
- 构造函数候选:
  - `0xe24a70` installs `0x4dbbe50` at LEA `0xe24a78` (object offset 0)
  - `0x4bd3950` installs `0x4dbbe50` at LEA `0x4bd3964` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VMATCH_MOMENTUM_MANAGER@simatch@@@sicore@@` — TD 0x57bff60
- 模块: simatch, managers
- vftable: 0x4dbbeb8
- 虚函数槽:
  - vtable `0x4dbbeb8` slot 0: `0xe24aa0` (exception hit=True)
- 构造函数候选:
  - `0xe24aa0` installs `0x4dbbeb8` at LEA `0xe24aa8` (object offset 0)
  - `0x4bcda80` installs `0x4dbbeb8` at LEA `0x4bcda94` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VQME_STAT_MANAGER@simatchshared@@@sicore@@` — TD 0x57bffc0
- 模块: simatch, managers
- vftable: 0x4dbbf18
- 虚函数槽:
  - vtable `0x4dbbf18` slot 0: `0xe24ad0` (exception hit=True)
- 构造函数候选:
  - `0xe24ad0` installs `0x4dbbf18` at LEA `0xe24ad8` (object offset 0)
  - `0x4bbdfe0` installs `0x4dbbf18` at LEA `0x4bbe9e4` (object offset 0)

### `.?AVTRANSLATION_MANAGER@sitranslation@@` — TD 0x57c0020
- 模块: managers
- vftable: 0x4dbc010
- 虚函数槽:
  - vtable `0x4dbc010` slot 0: `0xe29570` (exception hit=True)
- 构造函数候选:
  - `0xe25b60` installs `0x4dbc010` at LEA `0xe25b87` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VTRANSLATION_MANAGER@sitranslation@@@sicore@@` — TD 0x57c0060
- 模块: managers
- vftable: 0x4dbc128
- 虚函数槽:
  - vtable `0x4dbc128` slot 0: `0xe2a900` (exception hit=True)
- 构造函数候选:
  - `0xe261e0` installs `0x4dbc128` at LEA `0xe26201` (object offset 0)
  - `0xe29570` installs `0x4dbc128` at LEA `0xe295ad` (object offset 0)
  - `0xe2a900` installs `0x4dbc128` at LEA `0xe2a908` (object offset 0)

### `.?AVGAME_RULE_GROUP_MANAGER@@` — TD 0x57c0780
- 模块: managers
- vftable: 0x4dbc6e8, 0x4dbcf38, 0x4dbcf48
- 虚函数槽:
  - vtable `0x4dbc6e8` slot 0: `0xe5a360` (exception hit=True)
  - vtable `0x4dbcf38` slot 0: `0xe5aa20` (exception hit=True)
  - vtable `0x4dbcf48` slot 0: `0xe5aa60` (exception hit=True)
  - vtable `0x4dbcf48` slot 1: `0xe40e50` (exception hit=True)
- 构造函数候选:
  - `0xe2af30` installs `0x4dbc6e8` at LEA `0xe2af7c` (object offset 0)
  - `0xe2af30` installs `0x4dbcf38` at LEA `0xe2af86` (object offset 384)
  - `0xe2af30` installs `0x4dbcf48` at LEA `0xe2af94` (object offset 392)

### `.?AV?$MANUAL_SINGLETON@VGAME_RULE_GROUP_MANAGER@@@sicore@@` — TD 0x57c07b0
- 模块: managers
- vftable: 0x4dbea60
- 虚函数槽:
  - vtable `0x4dbea60` slot 0: `0xe5f7c0` (exception hit=True)
- 构造函数候选:
  - `0xe2af30` installs `0x4dbea60` at LEA `0xe2af5d` (object offset 0)
  - `0xe2c7a0` installs `0x4dbea60` at LEA `0xe2ce08` (object offset 0)
  - `0xe5f7c0` installs `0x4dbea60` at LEA `0xe5f7c8` (object offset 0)

### `.?AVRULE_GROUP_MANAGER@sicomps@@` — TD 0x57c0b80
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_DESCRIPTION@@` — TD 0x57c0bc0
- 模块: managers
- vftable: 0x4dbea08
- 虚函数槽:
  - vtable `0x4dbea08` slot 0: `0xe5e1a0` (exception hit=True)
- 构造函数候选:
  - `0xe5dc50` installs `0x4dbea08` at LEA `0xe5de6a` (object offset 0)
  - `0x17b6160` installs `0x4dbea08` at LEA `0x17b6297` (object offset 0)
  - `0x17c1880` installs `0x4dbea08` at LEA `0x17c19d1` (object offset 0)
  - `0x3843d30` installs `0x4dbea08` at LEA `0x3843edb` (object offset 0)
  - `0x3845710` installs `0x4dbea08` at LEA `0x384749b` (object offset 0)
  - `0x384af30` installs `0x4dbea08` at LEA `0x384c671` (object offset 0)
  - `0x4224630` installs `0x4dbea08` at LEA `0x422a4c6` (object offset 0)
  - `0x13e28200` installs `0x4dbea08` at LEA `0x13e282dc` (object offset 0)

### `.?AVCLUB_MANAGER_DETAILS@@` — TD 0x57c0e00
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_HUMAN_MANAGER_DETAILS@@` — TD 0x57c0e30
- 模块: managers
- vftable: 0x4ebf728
- 虚函数槽:
  - vtable `0x4ebf728` slot 0: `0x1c086d0` (exception hit=True)
- 构造函数候选:
  - `0xeb28030` installs `0x4ebf728` at LEA `0xeb28052` (object offset 0)

### `.?AVSHORTLIST_MANAGER@@` — TD 0x57c1fa0
- 模块: managers
- vftable: 0x4dc13d0, 0x4dc13e8
- 虚函数槽:
  - vtable `0x4dc13d0` slot 0: `0xeed280` (exception hit=True)
  - vtable `0x4dc13e8` slot 0: `0xeed2b0` (exception hit=True)
  - vtable `0x4dc13e8` slot 1: `0xee0340` (exception hit=True)
- 构造函数候选:
  - `0x9a4f930` installs `0x4dc13d0` at LEA `0x9a4f973` (object offset 0)
  - `0x9a4f930` installs `0x4dc13e8` at LEA `0x9a4f97d` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VSHORTLIST_MANAGER@@@sicore@@` — TD 0x57c1fd0
- 模块: managers
- vftable: 0x4dc2548
- 虚函数槽:
  - vtable `0x4dc2548` slot 0: `0xef32b0` (exception hit=True)
- 构造函数候选:
  - `0xe9b380` installs `0x4dc2548` at LEA `0xea3f6a` (object offset 0)
  - `0xef32b0` installs `0x4dc2548` at LEA `0xef32b8` (object offset 0)
  - `0x9a4f930` installs `0x4dc2548` at LEA `0x9a4f951` (object offset 0)

### `.?AVDECLARE_INTEREST_IN_MANAGER_JOB_REACTION_NEWS@@` — TD 0x57c2090
- 模块: managers
- vftable: 0x4dc1c08
- 虚函数槽:
  - vtable `0x4dc1c08` slot 0: `0xeefb50` (exception hit=True)
  - vtable `0x4dc1c08` slot 1: `0x3b1de20` (exception hit=True)
- 构造函数候选:
  - `0xec8690` installs `0x4dc1c08` at LEA `0xec9191` (object offset 0)
  - `0xec95d0` installs `0x4dc1c08` at LEA `0xec9d6b` (object offset 0)
  - `0x178e9a0` installs `0x4dc1c08` at LEA `0x17a87ad` (object offset 0)

### `.?AVSTAFF_FOLLOWING_MANAGER_OUT_OF_CLUB_NEWS@@` — TD 0x57c20e0
- 模块: managers
- vftable: 0x4dc1e68
- 虚函数槽:
  - vtable `0x4dc1e68` slot 0: `0xeefbd0` (exception hit=True)
- 构造函数候选:
  - `0xeccad0` installs `0x4dc1e68` at LEA `0xeccc6e` (object offset 0)
  - `0x178e9a0` installs `0x4dc1e68` at LEA `0x17a3d45` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@V<lambda_2>@?0???0SHORTLIST_MANAGER@@QEAA@XZ@_NVSYMBOL@sicore@@@std@@` — TD 0x57c2150
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV<lambda_2>@?0???0SHORTLIST_MANAGER@@QEAA@XZ@` — TD 0x57c21c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVACTIONS_MANAGER@@` — TD 0x57c34f0
- 模块: managers
- vftable: 0x4dc8d98
- 虚函数槽:
  - vtable `0x4dc8d98` slot 0: `0x1073630` (exception hit=True)
- 构造函数候选:
  - `0x106f480` installs `0x4dc8d98` at LEA `0x106f4a0` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VACTIONS_MANAGER@@@sicore@@` — TD 0x57c3520
- 模块: managers
- vftable: 0x4dd4708
- 虚函数槽:
  - vtable `0x4dd4708` slot 0: `0x107b9a0` (exception hit=True)
- 构造函数候选:
  - `0x1072120` installs `0x4dd4708` at LEA `0x1072406` (object offset 0)
  - `0x107b9a0` installs `0x4dd4708` at LEA `0x107b9a8` (object offset 0)

### `.?AVCLUB_REQUEST_MANAGER_NEW_CONTRACT_ACTION@@` — TD 0x57c3cb0
- 模块: managers, transfer
- vftable: 0x4dca3b8
- 虚函数槽:
  - vtable `0x4dca3b8` slot 0: `0x10778a0` (exception hit=True)
- 构造函数候选:
  - `0x106f480` installs `0x4dca3b8` at LEA `0x106fb86` (object offset 0)

### `.?AVHUMAN_EDIT_MANAGER_ACTION@@` — TD 0x57c5460
- 模块: managers
- vftable: 0x4dce8d8
- 虚函数槽:
  - vtable `0x4dce8d8` slot 0: `0x1078f70` (exception hit=True)
- 构造函数候选:
  - `0x106f480` installs `0x4dce8d8` at LEA `0x1070935` (object offset 0)

### `.?AVPLAYER_NOTIFY_UPCOMING_MATCH_FOR_INTERNATIONAL_MANAGER_ACTION@@` — TD 0x57c6800
- 模块: simatch, managers
- vftable: 0x4dd2958
- 虚函数槽:
  - vtable `0x4dd2958` slot 0: `0x107a480` (exception hit=True)
- 构造函数候选:
  - `0x106f480` installs `0x4dd2958` at LEA `0x10714c5` (object offset 0)

### `.?AVTALK_TO_OTHER_CLUB_MANAGER_ACTION@@` — TD 0x57c6b00
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVBACKROOM_ADVICE_MANAGER@@` — TD 0x57c7290
- 模块: managers
- vftable: 0x4dd4fa8, 0x4dd4fb8
- 虚函数槽:
  - vtable `0x4dd4fa8` slot 0: `0x10892e0` (exception hit=True)
  - vtable `0x4dd4fb8` slot 0: `0x1089310` (exception hit=True)
  - vtable `0x4dd4fb8` slot 1: `0x1081500` (exception hit=True)
- 构造函数候选:
  - `0xa57c110` installs `0x4dd4fa8` at LEA `0xa57c149` (object offset 0)
  - `0xa57c110` installs `0x4dd4fb8` at LEA `0xa57c153` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VBACKROOM_ADVICE_MANAGER@@@sicore@@` — TD 0x57c72c0
- 模块: managers
- vftable: 0x4dd5748
- 虚函数槽:
  - vtable `0x4dd5748` slot 0: `0x108b2b0` (exception hit=True)
- 构造函数候选:
  - `0x107f5e0` installs `0x4dd5748` at LEA `0x107f89b` (object offset 0)
  - `0x108b2b0` installs `0x4dd5748` at LEA `0x108b2b8` (object offset 0)
  - `0xa57c110` installs `0x4dd5748` at LEA `0xa57c12a` (object offset 0)

### `.?AVNEWS_MANAGER@@` — TD 0x57c7870
- 模块: managers
- vftable: 0x4ddbaf8, 0x4ddbb08
- 虚函数槽:
  - vtable `0x4ddbaf8` slot 0: `0x10c4b00` (exception hit=True)
  - vtable `0x4ddbb08` slot 0: `0x10c4b30` (exception hit=True)
  - vtable `0x4ddbb08` slot 1: `0x10c05f0` (exception hit=True)
- 构造函数候选:
  - `0x10a2670` installs `0x4ddbaf8` at LEA `0x10a26b8` (object offset 0)
  - `0x10a2670` installs `0x4ddbb08` at LEA `0x10a26c2` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VNEWS_MANAGER@@@sicore@@` — TD 0x57c78a0
- 模块: managers
- vftable: 0x4ddd4d8
- 虚函数槽:
  - vtable `0x4ddd4d8` slot 0: `0x10c74d0` (exception hit=True)
- 构造函数候选:
  - `0x10a2670` installs `0x4ddd4d8` at LEA `0x10a26a0` (object offset 0)
  - `0x10a3fe0` installs `0x4ddd4d8` at LEA `0x10a4c8a` (object offset 0)
  - `0x10c74d0` installs `0x4ddd4d8` at LEA `0x10c74d8` (object offset 0)

### `.?AVEDIT_SESSION_MANAGER@@` — TD 0x57c7fa0
- 模块: managers, training
- vftable: 0x4de4d30, 0x4de4d48
- 虚函数槽:
  - vtable `0x4de4d30` slot 0: `0x11f9340` (exception hit=True)
  - vtable `0x4de4d48` slot 0: `0x11f9470` (exception hit=True)
  - vtable `0x4de4d48` slot 1: `0x11f81c0` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VEDIT_SESSION_MANAGER@@@sicore@@` — TD 0x57c7fd0
- 模块: managers, training
- vftable: 0x4de4ea0
- 虚函数槽:
  - vtable `0x4de4ea0` slot 0: `0x11f95a0` (exception hit=True)
- 构造函数候选:
  - `0x11f7d10` installs `0x4de4ea0` at LEA `0x11f7e0c` (object offset 0)
  - `0x11f9340` installs `0x4de4ea0` at LEA `0x11f9440` (object offset 0)
  - `0x11f9470` installs `0x4de4ea0` at LEA `0x11f9573` (object offset 0)
  - `0x11f95a0` installs `0x4de4ea0` at LEA `0x11f95a8` (object offset 0)

### `.?AVMANAGER_VOTE_OF_CONFIDENCE_NEWS@@` — TD 0x57c8ad0
- 模块: managers
- vftable: 0x4df10a8
- 虚函数槽:
  - vtable `0x4df10a8` slot 0: `0x13eb050` (exception hit=True)
  - vtable `0x4df10a8` slot 1: `0x13dbbb0` (exception hit=True)
- 构造函数候选:
  - `0x13db640` installs `0x4df10a8` at LEA `0x13db65b` (object offset 0)

### `.?AVDECLARE_INTEREST_IN_MANAGER_JOB_RESPONSE@@` — TD 0x57c8d80
- 模块: managers
- vftable: 0x4df2fb8
- 虚函数槽:
  - vtable `0x4df2fb8` slot 0: `0x13ebf60` (exception hit=True)
  - vtable `0x4df2fb8` slot 1: `0x13ebf90` (exception hit=True)
  - vtable `0x4df2fb8` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x4df2fb8` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x13dbbb0` installs `0x4df2fb8` at LEA `0x13dbe01` (object offset 0)
  - `0x13ebf00` installs `0x4df2fb8` at LEA `0x13ebf28` (object offset 0)
  - `0x3824060` installs `0x4df2fb8` at LEA `0x382450c` (object offset 0)
  - `0x3b1de20` installs `0x4df2fb8` at LEA `0x3b1dfeb` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VDECLARE_INTEREST_IN_MANAGER_JOB_RESPONSE@@@sicore@@` — TD 0x57c8dc0
- 模块: managers
- vftable: 0x4df2f98
- 虚函数槽:
  - vtable `0x4df2f98` slot 0: `0x13ebed0` (exception hit=True)
  - vtable `0x4df2f98` slot 1: `0x13ebf00` (exception hit=True)
- 构造函数候选:
  - `0x13db7e0` installs `0x4df2f98` at LEA `0x13db88d` (object offset 0)
  - `0x13ebf90` installs `0x4df2f98` at LEA `0x13ec028` (object offset 0)

### `.?AVGAME_FRIENDLY_MANAGER@@` — TD 0x57c9cb0
- 模块: managers
- vftable: 0x4df86e8
- 虚函数槽:
  - vtable `0x4df86e8` slot 0: `0x14e2290` (exception hit=True)
- 构造函数候选:
  - `0xb6dc1e0` installs `0x4df86e8` at LEA `0xb6dc209` (object offset 0)

### `.?AVFRIENDLY_MANAGER@sicomps@@` — TD 0x57c9e30
- 模块: managers
- vftable: 0x5014b88
- 虚函数槽:
  - vtable `0x5014b88` slot 0: `0x35201b0` (exception hit=True)
  - vtable `0x5014b88` slot 1: `0x350c3b0` (exception hit=True)
- 构造函数候选:
  - `0x350a8a0` installs `0x5014b88` at LEA `0x350a8c4` (object offset 0)
  - `0x350b810` installs `0x5014b88` at LEA `0x350b81c` (object offset 0)

### `.?AVINTERACTION_MANAGER@@` — TD 0x57ca880
- 模块: managers
- vftable: 0x4e0f4a0, 0x4e0f4b8
- 虚函数槽:
  - vtable `0x4e0f4a0` slot 0: `0x15a5e10` (exception hit=True)
  - vtable `0x4e0f4b8` slot 0: `0x15a5e40` (exception hit=True)
  - vtable `0x4e0f4b8` slot 1: `0x15525f0` (exception hit=True)
- 构造函数候选:
  - `0x154ae30` installs `0x4e0f4a0` at LEA `0x154ae70` (object offset 0)
  - `0x154ae30` installs `0x4e0f4b8` at LEA `0x154ae7a` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VINTERACTION_MANAGER@@@sicore@@` — TD 0x57ca8b0
- 模块: managers
- vftable: 0x4e261e8
- 虚函数槽:
  - vtable `0x4e261e8` slot 0: `0x15b0ac0` (exception hit=True)
- 构造函数候选:
  - `0x154ae30` installs `0x4e261e8` at LEA `0x154ae58` (object offset 0)
  - `0x15521e0` installs `0x4e261e8` at LEA `0x1552374` (object offset 0)
  - `0x15b0ac0` installs `0x4e261e8` at LEA `0x15b0ac8` (object offset 0)

### `.?AVPLAYER_COMMENT_ON_MANAGER_EXPIRING_CONTRACT@@` — TD 0x57ca980
- 模块: managers, transfer
- vftable: 0x4e0fec8
- 虚函数槽:
  - vtable `0x4e0fec8` slot 0: `0x15a8bc0` (exception hit=True)
- 构造函数候选:
  - `0x1578f90` installs `0x4e0fec8` at LEA `0x157a1dc` (object offset 0)
  - `0x178e9a0` installs `0x4e0fec8` at LEA `0x17a0183` (object offset 0)

### `.?AVMANAGERS_CONTRACT_ENDING_SOON@@` — TD 0x57cac90
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_SIGNED_CONTRACT_MORE_THAN_6_MONTHS_AGO@@` — TD 0x57cae20
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_HAS_DECLARED_INTEREST_IN_CLUB_JOB@@` — TD 0x57cb4c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_HAS_APPLIED_FOR_CLUB_JOB@@` — TD 0x57cb500
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_IS_PERMANENT_AT_MANAGERS_CLUB@@` — TD 0x57cb540
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_HAS_GOOD_MANAGER_SUPPORT@@` — TD 0x57cc990
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_SUPPORT_LEVEL_RULE@@` — TD 0x57cc9d0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_HAS_POOR_MANAGER_SUPPORT@@` — TD 0x57cca10
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_CAN_RAISE_SEASON_EXPECTATION_RULE@@` — TD 0x57ccad0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_GO_ONE_EXPECTATION_HIGHER_RULE@@` — TD 0x57ccb10
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_GO_TWO_EXPECTATION_HIGHER_RULE@@` — TD 0x57ccb50
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_EXPAND_STADIUM_RULE@@` — TD 0x57cd110
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_NEW_STADIUM_RULE@@` — TD 0x57cd150
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_BUY_STADIUM_RULE@@` — TD 0x57cd190
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_IMPROVE_TRAINING_FACILITIES_RULE@@` — TD 0x57cd1d0
- 模块: managers, training
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_IMPROVE_YOUTH_FACILITIES_RULE@@` — TD 0x57cd220
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_IMPROVE_YOUTH_COACHING_BUDGET_RULE@@` — TD 0x57cd260
- 模块: managers, training, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_FEEDER_CLUB_RULE@@` — TD 0x57cd2b0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_PARENT_CLUB_RULE@@` — TD 0x57cd2f0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_IMPROVE_YOUTH_RECRUITMENT_RULE@@` — TD 0x57cd330
- 模块: managers, scout, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_INCREASE_ACADEMY_LEVEL_RULE@@` — TD 0x57cd380
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_TO_TAKE_NEXT_COACHING_BADGE@@` — TD 0x57cd3c0
- 模块: managers, training
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_TURN_CLUB_PROFESSIONAL@@` — TD 0x57cd400
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_TURN_CLUB_SEMI_PROFESSIONAL@@` — TD 0x57cd440
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_FOR_B_CLUB@@` — TD 0x57cd480
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_FOR_B_TEAM@@` — TD 0x57cd4b0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_INCREASE_TRANSFER_BUDGET_RULE@@` — TD 0x57cd4e0
- 模块: managers, transfer, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ASK_INCREASE_WAGE_BUDGET_RULE@@` — TD 0x57cd520
- 模块: managers, transfer, finance
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVJOB_INTERVIEW_MANAGER_CAN_CLAIM_MANAGED_CLUB_THIS_SMALL@@` — TD 0x57cd5b0
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVJOB_INTERVIEW_MANAGER_CAN_CLAIM_MANAGED_CLUB_THIS_LARGE@@` — TD 0x57cd600
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVJOB_INTERVIEW_MANAGER_APPLIED_FOR_JOB@@` — TD 0x57cd810
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYERS_CLUB_MANAGER_HAS_BEEN_IN_CHARGE_FOR_OVER_A_MONTH@@` — TD 0x57cd910
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_CRITICISED_PLAYER_TRAINING_PREVIOUSLY@@` — TD 0x57cda00
- 模块: managers, training
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_PRAISED_PLAYER_TRAINING_PREVIOUSLY@@` — TD 0x57cda50
- 模块: managers, training
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVOWN_PLAYER_PLAYED_UNDER_CURRENT_MANAGER@@` — TD 0x57ce100
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVINT_PLAYER_POOR_MANAGER_RELATIONSHIP@@` — TD 0x57ce620
- 模块: managers
- vftable: 0x4e18a18
- 虚函数槽:
  - vtable `0x4e18a18` slot 0: `0x15ab9d0` (exception hit=True)
  - vtable `0x4e18a18` slot 1: `0x3ded550` (exception hit=True)
- 构造函数候选:
  - `0x159f2f0` installs `0x4e18a18` at LEA `0x15a0611` (object offset 0)

### `.?AVINT_PLAYER_REJECT_CALL_UP_MANAGER_RELATIONSHIP@@` — TD 0x57ce6a0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_HAS_CLUB_MANAGER@@` — TD 0x57ce850
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVIS_PLAYER_AWAY_FROM_MANAGERS_CLUB@@` — TD 0x57ce9c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVOWN_PLAYER_LOAN_CAN_BE_RECALLED_BY_CLUB_MANAGER_NOW@@` — TD 0x57cec20
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVOWN_PLAYER_LOAN_CAN_BE_RECALLED_BY_CLUB_MANAGER_DURING_NEXT_TRANSFER_WINDOW@@` — TD 0x57cec70
- 模块: managers, transfer, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVWILL_PLAYER_STRUGGLE_AT_MANAGERS_CLUB_LEVEL@@` — TD 0x57cf4f0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVOWN_PLAYER_RULE_HAPPINESS_ADDED_BEFORE_MANAGER_ARRIVED@@` — TD 0x57cf6a0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVOWN_PLAYER_RULE_HAPPINESS_ADDED_AFTER_MANAGER_ARRIVED@@` — TD 0x57cf6f0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_MANAGER_KEPT_PLAY_PROMISE_DROPPED_SOON_AFTER@@` — TD 0x57cfc30
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_MANAGER_KEPT_PROMISE_SUB_APPEARANCES@@` — TD 0x57cfcc0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_MANAGER_KEPT_PROMISE_CUP_APPEARANCES@@` — TD 0x57cfd10
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVOWN_PLAYER_RULE_PLAYER_DOESNT_WANT_MANAGER_NON_PLAYING_JOB@@` — TD 0x57d0220
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVINT_PLAYER_NATION_HAS_SAME_MANAGER_AS_CLUB@@` — TD 0x57d07e0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVINT_PLAYER_CAN_PROMOTE_RELATIONSHIP_WITH_MANAGER@@` — TD 0x57d09e0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_HAS_MANAGER_AS_FAVOURED_PERSON_RULE@@` — TD 0x57d0d40
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_FEELS_TREATED_UNFAIRLY_BY_MANAGERS_COMMENTS_RULE@@` — TD 0x57d1310
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_HAD_NEGATIVE_INTERACTION_WITH_MANAGER_RULE@@` — TD 0x57d14e0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_AGENT_FAVOURS_MANAGER_RULE@@` — TD 0x57d2840
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_AGENT_DISLIKES_MANAGER_RULE@@` — TD 0x57d2880
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVPLAYER_HAS_ACTIVE_SPECIFIC_TARGET_MANAGER_CAN_PRAISE_RULE@@` — TD 0x57d2d10
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_WON_SILVERWARE@@` — TD 0x57d2df0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVINTERACTION_MANAGER_COMMENT_RULE@@` — TD 0x57d2e30
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_HIGH_FANS_CONFIDENCE@@` — TD 0x57d2e70
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_INCREASED_CLUBS_STATURE@@` — TD 0x57d2eb0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_BEEN_AT_CLUB_FOR_LONG_TIME@@` — TD 0x57d2ef0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_BEEN_SUCCESSFUL_RECENTLY@@` — TD 0x57d2f40
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_HIGH_NET_TRANSFER_SPEND@@` — TD 0x57d2f80
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_STAGE_OF_SEASON@@` — TD 0x57d2fc0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_NO_LATER_THAN_STAGE_OF_SEASON@@` — TD 0x57d3000
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_LATER_THAN_STAGE_OF_SEASON@@` — TD 0x57d3050
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_PROMISE_SET@@` — TD 0x57d3090
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_POOR_COMPETITION_CONFIDENCE@@` — TD 0x57d30d0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_POOR_OVERALL_CONFIDENCE@@` — TD 0x57d3120
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_POOR_TRANSFER_CONFIDENCE@@` — TD 0x57d3160
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_SPOKE_WITH_SUBJECT_MANAGER_ABOUT_LOAN_ISSUES@@` — TD 0x57d31a0
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_HAS_X_FIXTURES_REMAINING@@` — TD 0x57d3200
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_IS_TEAM_RIVAL@@` — TD 0x57d3240
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_BEEN_AT_THE_CLUB_FOR_SIX_MONTHS_OR_MORE@@` — TD 0x57d3280
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_HAS_MANAGED_INTERNATIONAL_TEAM@@` — TD 0x57d32d0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_IS_MANAGING_TEAM@@` — TD 0x57d3310
- 模块: managers
- vftable: 0x4e21258
- 虚函数槽:
  - vtable `0x4e21258` slot 0: `0x15aeaf0` (exception hit=True)
  - vtable `0x4e21258` slot 1: `0x3df0f90` (exception hit=True)
- 构造函数候选:
  - `0x154ae30` installs `0x4e21258` at LEA `0x154ba9e` (object offset 0)

### `.?AVMANAGER_HAS_MANAGED_CLUB_TEAM@@` — TD 0x57d3340
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_HAS_MANAGED_IN_MULTIPLE_NATIONS@@` — TD 0x57d3380
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_HAS_MANAGED_LESS_THAN_X_CLUB_TEAMS@@` — TD 0x57d33c0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_WAS_SACKED_BY_PREVIOUS_CLUB@@` — TD 0x57d3410
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_IS_EXPERIENCED@@` — TD 0x57d3450
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_IS_NOT_ASKING_FOR_NEW_CONTRACT@@` — TD 0x57d3480
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_CONTRACT_EXPIRES_THIS_SEASON@@` — TD 0x57d34c0
- 模块: managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_IS_UNEMPLOYED@@` — TD 0x57d3500
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_HAS_HUMAN_MANAGER_GOT_STYLE_FLAG_SET@@` — TD 0x57d3530
- 模块: managers
- vftable: 0x4e216d8
- 虚函数槽:
  - vtable `0x4e216d8` slot 0: `0x15aeca0` (exception hit=True)
  - vtable `0x4e216d8` slot 1: `0x3df27d0` (exception hit=True)
- 构造函数候选:
  - `0x154ae30` installs `0x4e216d8` at LEA `0x154be19` (object offset 0)

### `.?AVMANAGER_HAS_HUMAN_MANAGER_SET_ANY_MANAGER_STYLE@@` — TD 0x57d3580
- 模块: managers
- vftable: 0x4e21758
- 虚函数槽:
  - vtable `0x4e21758` slot 0: `0x15aecd0` (exception hit=True)
  - vtable `0x4e21758` slot 1: `0x3df2880` (exception hit=True)
- 构造函数候选:
  - `0x154ae30` installs `0x4e21758` at LEA `0x154be7c` (object offset 0)

### `.?AVTM_HAS_HIGH_PROFILE_MANAGER@@` — TD 0x57d3670
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_HAS_LOW_PROFILE_MANAGER@@` — TD 0x57d36b0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_HAS_NEW_MANAGER@@` — TD 0x57d36f0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_INTERNATIONAL_MANAGER_PICKS_PLAYERS_MEDIA_WOULD_DROP@@` — TD 0x57d3d90
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_INTERNATIONAL_MANAGER_PICKS_PLAYERS_MEDIA_WOULD_INCLUDE@@` — TD 0x57d3de0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_MANAGER_HAS_HELD_END_OF_SEASON_MEETING@@` — TD 0x57d4310
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_EXPECTATION_TYPE_VALID_EXPECTATION_FOR_CLUB_NEW_MANAGER_MEETING@@` — TD 0x57d43d0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_NEW_MANAGER_MEETING_COVERING_FOLLOWING_SEASON@@` — TD 0x57d5080
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVTM_MANAGER_HAS_COVERED_CONTENT_IN_EXPECTATION_AND_PROMISE_MEETING@@` — TD 0x57d5630
- 模块: managers
- vftable: 0x4e258e8
- 虚函数槽:
  - vtable `0x4e258e8` slot 0: `0x15b0370` (exception hit=True)
  - vtable `0x4e258e8` slot 1: `0x3dfd210` (exception hit=True)
- 构造函数候选:
  - `0x159c760` installs `0x4e258e8` at LEA `0x159f21e` (object offset 0)

### `.?AVTM_HAS_HUMAN_MANAGER_MENTIONED_MANAGER_STYLE_ALREADY@@` — TD 0x57d5690
- 模块: managers
- vftable: 0x4e25968
- 虚函数槽:
  - vtable `0x4e25968` slot 0: `0x15b03a0` (exception hit=True)
  - vtable `0x4e25968` slot 1: `0x3dfd360` (exception hit=True)
- 构造函数候选:
  - `0x159c760` installs `0x4e25968` at LEA `0x159f27b` (object offset 0)

### `.?AVMANAGER_POINTS_TARGET_PROGRESS_NEWS@@` — TD 0x57d5bc0
- 模块: managers
- vftable: 0x4e27c38
- 虚函数槽:
  - vtable `0x4e27c38` slot 0: `0x15f3ce0` (exception hit=True)
- 构造函数候选:
  - `0x15bc450` installs `0x4e27c38` at LEA `0x15bc57c` (object offset 0)
  - `0x178e9a0` installs `0x4e27c38` at LEA `0x17984de` (object offset 0)

### `.?AVTRAINING_MANAGER@@` — TD 0x57d6070
- 模块: managers, training
- vftable: 0x4e2e778, 0x4e2e788
- 虚函数槽:
  - vtable `0x4e2e778` slot 0: `0x16f4b70` (exception hit=True)
  - vtable `0x4e2e788` slot 0: `0x16f4ba0` (exception hit=True)
  - vtable `0x4e2e788` slot 1: `0x1684e20` (exception hit=True)
- 构造函数候选:
  - `0x167a3c0` installs `0x4e2e778` at LEA `0x167a400` (object offset 0)
  - `0x167a3c0` installs `0x4e2e788` at LEA `0x167a40a` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VTRAINING_MANAGER@@@sicore@@` — TD 0x57d60a0
- 模块: managers, training
- vftable: 0x4e32288
- 虚函数槽:
  - vtable `0x4e32288` slot 0: `0x1700500` (exception hit=True)
- 构造函数候选:
  - `0x167a3c0` installs `0x4e32288` at LEA `0x167a3e8` (object offset 0)
  - `0x167bc50` installs `0x4e32288` at LEA `0x167c252` (object offset 0)
  - `0x1700500` installs `0x4e32288` at LEA `0x1700508` (object offset 0)

### `.?AVCLUB_MANAGER_APPOINTED_NEWS@@` — TD 0x57d77a0
- 模块: managers
- vftable: 0x4e4c6f8
- 虚函数槽:
  - vtable `0x4e4c6f8` slot 0: `0x17b6430` (exception hit=True)
- 构造函数候选:
  - `0xd8d6da0` installs `0x4e4c6f8` at LEA `0xd8d6e79` (object offset 0)

### `.?AVMANAGER_APPOINTED_NEWS@@` — TD 0x57d77e0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVCLUB_MANAGER_DEPARTURE_NEWS@@` — TD 0x57d7810
- 模块: managers
- vftable: 0x4e4cbb8
- 虚函数槽:
  - vtable `0x4e4cbb8` slot 0: `0x17b69f0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e4cbb8` at LEA `0x17a8eae` (object offset 0)
  - `0x1ce5300` installs `0x4e4cbb8` at LEA `0x1ce7c2a` (object offset 0)
  - `0x1ce5300` installs `0x4e4cbb8` at LEA `0x1ce7d47` (object offset 0)

### `.?AVMANAGER_DEPARTURE_NEWS@@` — TD 0x57d7850
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFIXTURES_INTERNATIONAL_MANAGER_SHOULD_WATCH@@` — TD 0x57d8c50
- 模块: managers
- vftable: 0x4e5a618
- 虚函数槽:
  - vtable `0x4e5a618` slot 0: `0x17bdfe0` (exception hit=True)
  - vtable `0x4e5a618` slot 1: `0x3e5ab00` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e5a618` at LEA `0x17a040c` (object offset 0)
  - `0x22f6300` installs `0x4e5a618` at LEA `0x22f9f0e` (object offset 0)

### `.?AVFUTURE_MANAGER_DEPARTURE_NEWS@@` — TD 0x57d8d80
- 模块: managers
- vftable: 0x4e5b1f8
- 虚函数槽:
  - vtable `0x4e5b1f8` slot 0: `0x17be160` (exception hit=True)
  - vtable `0x4e5b1f8` slot 1: `0x38551f0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e5b1f8` at LEA `0x179b6a9` (object offset 0)
  - `0x1ceefa0` installs `0x4e5b1f8` at LEA `0x1ceefef` (object offset 0)

### `.?AVHUMAN_CHOOSE_TEMPORARY_TEAM_MANAGER_NEWS@@` — TD 0x57d8fe0
- 模块: managers
- vftable: 0x4e5c9b8
- 虚函数槽:
  - vtable `0x4e5c9b8` slot 0: `0x17bedd0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e5c9b8` at LEA `0x179c4f4` (object offset 0)
  - `0xf634590` installs `0x4e5c9b8` at LEA `0xf63465c` (object offset 0)

### `.?AVINTERNATIONAL_MANAGER_APPOINTED_NEWS@@` — TD 0x57d9450
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVINTERNATIONAL_MANAGER_ASSESSMENT_NEWS@@` — TD 0x57d9490
- 模块: managers
- vftable: 0x4e5fbd8
- 虚函数槽:
  - vtable `0x4e5fbd8` slot 0: `0x17bfb80` (exception hit=True)
  - vtable `0x4e5fbd8` slot 1: `0x13e9dc0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e5fbd8` at LEA `0x17994ce` (object offset 0)
  - `0x1cfc960` installs `0x4e5fbd8` at LEA `0x1cfc9b2` (object offset 0)

### `.?AVINTERNATIONAL_MANAGER_DEPARTURE_NEWS@@` — TD 0x57d94d0
- 模块: managers
- vftable: 0x4e5fe38
- 虚函数槽:
  - vtable `0x4e5fe38` slot 0: `0x17bfce0` (exception hit=True)
  - vtable `0x4e5fe38` slot 1: `0x3841cf0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e5fe38` at LEA `0x179260f` (object offset 0)
  - `0x1ce5300` installs `0x4e5fe38` at LEA `0x1ce6ae0` (object offset 0)

### `.?AVINTERNATIONAL_MANAGER_DEPARTURE_ROUNDUP_NEWS@@` — TD 0x57d9510
- 模块: managers
- vftable: 0x4e60098
- 虚函数槽:
  - vtable `0x4e60098` slot 0: `0x17bfe00` (exception hit=True)
  - vtable `0x4e60098` slot 1: `0x383f070` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e60098` at LEA `0x17a6582` (object offset 0)
  - `0x1d05f90` installs `0x4e60098` at LEA `0x1d06883` (object offset 0)

### `.?AVMANAGER_APPOINTED_COMPETITION_RULES_NEWS@@` — TD 0x57d9960
- 模块: managers
- vftable: 0x4e62b58
- 虚函数槽:
  - vtable `0x4e62b58` slot 0: `0x17c14d0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e62b58` at LEA `0x179e30b` (object offset 0)
  - `0x1cefb70` installs `0x4e62b58` at LEA `0x1cf6657` (object offset 0)

### `.?AVMANAGER_ATTENDING_JOB_INTERVIEW_LEAK_NEWS@@` — TD 0x57d99a0
- 模块: managers, ui_bridge
- vftable: 0x4e62db8
- 虚函数槽:
  - vtable `0x4e62db8` slot 0: `0x17c1510` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e62db8` at LEA `0x178f801` (object offset 0)
  - `0x1d010d0` installs `0x4e62db8` at LEA `0x1d0127d` (object offset 0)

### `.?AVMANAGER_BACKROOM_STAFF_CHANGES_INVITE_NEWS@@` — TD 0x57d99e0
- 模块: managers
- vftable: 0x4e63018
- 虚函数槽:
  - vtable `0x4e63018` slot 0: `0x17c1580` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e63018` at LEA `0x1793e80` (object offset 0)

### `.?AVMANAGER_JOB_APPLICATION_NEWS@@` — TD 0x57d9a30
- 模块: managers
- vftable: 0x4e63278
- 虚函数槽:
  - vtable `0x4e63278` slot 0: `0x17c15d0` (exception hit=True)
  - vtable `0x4e63278` slot 1: `0x3824060` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e63278` at LEA `0x17a532b` (object offset 0)
  - `0x3231280` installs `0x4e63278` at LEA `0x323179c` (object offset 0)
  - `0x36b7a10` installs `0x4e63278` at LEA `0x36b7b0d` (object offset 0)

### `.?AVMANAGER_JOB_INTERVIEW_INVITE_NEWS@@` — TD 0x57d9a70
- 模块: managers, ui_bridge
- vftable: 0x4e634d8
- 虚函数槽:
  - vtable `0x4e634d8` slot 0: `0x17c1620` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e634d8` at LEA `0x17a1e95` (object offset 0)
  - `0x3991c30` installs `0x4e634d8` at LEA `0x3991cb7` (object offset 0)

### `.?AVMANAGER_JOB_SPECULATION_ANSWER_NEWS@@` — TD 0x57d9ab0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_LEFT_BOARD_NOTIFICATION_NEWS_ITEM@@` — TD 0x57d9af0
- 模块: managers
- vftable: 0x4e63998
- 虚函数槽:
  - vtable `0x4e63998` slot 0: `0x17c16d0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e63998` at LEA `0x1794685` (object offset 0)
  - `0x1ce5300` installs `0x4e63998` at LEA `0x1ce6957` (object offset 0)
  - `0x1ce5300` installs `0x4e63998` at LEA `0x1ce8139` (object offset 0)

### `.?AVMANAGER_MEDIA_SPOTLIGHT_NEWS@@` — TD 0x57d9b30
- 模块: managers
- vftable: 0x4e63bf8
- 虚函数槽:
  - vtable `0x4e63bf8` slot 0: `0x17c1720` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e63bf8` at LEA `0x179d0f4` (object offset 0)
  - `0x1c8a9a0` installs `0x4e63bf8` at LEA `0x1c8cc87` (object offset 0)

### `.?AVMANAGER_SACK_RACE_NEWS@@` — TD 0x57d9b70
- 模块: managers
- vftable: 0x4e63e58
- 虚函数槽:
  - vtable `0x4e63e58` slot 0: `0x17c1af0` (exception hit=True)
- 构造函数候选:
  - `0x17c1880` installs `0x4e63e58` at LEA `0x17c189f` (object offset 0)

### `.?AVMANAGER_SKATING_ON_THIN_ICE_NEWS@@` — TD 0x57d9ba0
- 模块: managers
- vftable: 0x4e640b8
- 虚函数槽:
  - vtable `0x4e640b8` slot 0: `0x17c1d50` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e640b8` at LEA `0x17a0105` (object offset 0)
  - `0x35c5450` installs `0x4e640b8` at LEA `0x35c5c16` (object offset 0)

### `.?AVMANAGER_SPECULATION_AFTER_DEPARTURE_NEWS@@` — TD 0x57d9be0
- 模块: managers
- vftable: 0x4e64318
- 虚函数槽:
  - vtable `0x4e64318` slot 0: `0x17c1db0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e64318` at LEA `0x179ac60` (object offset 0)
  - `0x1ce5300` installs `0x4e64318` at LEA `0x1ce84fc` (object offset 0)

### `.?AVMANAGER_SPECULATION_NEWS@@` — TD 0x57d9c20
- 模块: managers
- vftable: 0x4e64578
- 虚函数槽:
  - vtable `0x4e64578` slot 0: `0x17c1f20` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e64578` at LEA `0x17a9283` (object offset 0)
  - `0x18ba900` installs `0x4e64578` at LEA `0x18bd4bc` (object offset 0)

### `.?AVMANAGER_TO_BOARD_PROMISE_COMPLETION_NEWS_ITEM@@` — TD 0x57d9c50
- 模块: managers
- vftable: 0x4e647d8
- 虚函数槽:
  - vtable `0x4e647d8` slot 0: `0x17c20a0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e647d8` at LEA `0x17aa1fc` (object offset 0)
  - `0x25a6300` installs `0x4e647d8` at LEA `0x25a654f` (object offset 0)

### `.?AVMANAGER_TO_MANAGER_INTERACTION_LOAN_PLAYER_INTERACTION_NEWS_ITEM@@` — TD 0x57d9ca0
- 模块: managers, transfer
- vftable: 0x4e64a38
- 虚函数槽:
  - vtable `0x4e64a38` slot 0: `0x17c20e0` (exception hit=True)
  - vtable `0x4e64a38` slot 1: `0x2df1260` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e64a38` at LEA `0x1793658` (object offset 0)
  - `0x2520e70` installs `0x4e64a38` at LEA `0x2520eb2` (object offset 0)

### `.?AVMANAGER_TO_MANAGER_PROMISE_OUTCOME_NEWS_ITEM@@` — TD 0x57d9d00
- 模块: managers
- vftable: 0x4e64c98
- 虚函数槽:
  - vtable `0x4e64c98` slot 0: `0x17c2120` (exception hit=True)
  - vtable `0x4e64c98` slot 1: `0x2dee410` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e64c98` at LEA `0x179b2f0` (object offset 0)
  - `0x3d9a450` installs `0x4e64c98` at LEA `0x3d9ab34` (object offset 0)

### `.?AVMEDIA_MANAGER_OBSERVING_MATCH_NEWS@@` — TD 0x57d9f80
- 模块: simatch, managers
- vftable: 0x4e666b8
- 虚函数槽:
  - vtable `0x4e666b8` slot 0: `0x17c4f70` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e666b8` at LEA `0x17a6f2a` (object offset 0)
  - `0x2140390` installs `0x4e666b8` at LEA `0x2141666` (object offset 0)

### `.?AVPRAISE_FOR_MANAGER_NEWS@@` — TD 0x57dc140
- 模块: managers
- vftable: 0x4e7aca8
- 虚函数槽:
  - vtable `0x4e7aca8` slot 0: `0x17ce790` (exception hit=True)
  - vtable `0x4e7aca8` slot 1: `0x3f91e20` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e7aca8` at LEA `0x179720b` (object offset 0)
  - `0x2119c50` installs `0x4e7aca8` at LEA `0x2119c92` (object offset 0)

### `.?AVTEAM_LEAK_MANAGER_JOB_APPLICATION@@` — TD 0x57dd4a0
- 模块: managers
- vftable: 0x4e871a8
- 虚函数槽:
  - vtable `0x4e871a8` slot 0: `0x17d62e0` (exception hit=True)
  - vtable `0x4e871a8` slot 1: `0x3b209b0` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e871a8` at LEA `0x17a2e6f` (object offset 0)
  - `0x3230e80` installs `0x4e871a8` at LEA `0x32310fe` (object offset 0)

### `.?AVTEMPORARY_MANAGER_NEWS@@` — TD 0x57dd5f0
- 模块: managers
- vftable: 0x4e87fe8
- 虚函数槽:
  - vtable `0x4e87fe8` slot 0: `0x17d6a20` (exception hit=True)
- 构造函数候选:
  - `0x178e9a0` installs `0x4e87fe8` at LEA `0x17a6396` (object offset 0)
  - `0x1e582b0` installs `0x4e87fe8` at LEA `0x1e5848e` (object offset 0)

### `.?AVJOB_CENTRE_MANAGER@@` — TD 0x57df500
- 模块: managers
- vftable: 0x4e981a8, 0x4e981b8
- 虚函数槽:
  - vtable `0x4e981a8` slot 0: `0x18917c0` (exception hit=True)
  - vtable `0x4e981b8` slot 0: `0x18918f0` (exception hit=True)
  - vtable `0x4e981b8` slot 1: `0x1889360` (exception hit=True)
- 构造函数候选:
  - `0xe06e390` installs `0x4e981a8` at LEA `0xe06e3be` (object offset 0)
  - `0xe06e390` installs `0x4e981b8` at LEA `0xe06e3c8` (object offset 8)

### `.?AVMANAGER_DETAILS@@` — TD 0x57df560
- 模块: managers
- vftable: 0x4ebf5a8
- 虚函数槽:
  - vtable `0x4ebf5a8` slot 0: `0x1c08240` (exception hit=True)
- 构造函数候选:
  - `0x1bf59d0` installs `0x4ebf5a8` at LEA `0x1bf59dc` (object offset 0)
  - `0x1bf5cf0` installs `0x4ebf5a8` at LEA `0x1bf5d0e` (object offset 0)
  - `0x1bf77b0` installs `0x4ebf5a8` at LEA `0x1bf77d7` (object offset 0)
  - `0x1bf83c0` installs `0x4ebf5a8` at LEA `0x1bf83de` (object offset 0)

### `.?AVCONTRACT_MANAGER@@` — TD 0x57df840
- 模块: managers, transfer
- vftable: 0x4e984b8, 0x4e984c8
- 虚函数槽:
  - vtable `0x4e984b8` slot 0: `0x18f59e0` (exception hit=True)
  - vtable `0x4e984c8` slot 0: `0x18f5a10` (exception hit=True)
  - vtable `0x4e984c8` slot 1: `0x18ac5d0` (exception hit=True)
- 构造函数候选:
  - `0x1896290` installs `0x4e984b8` at LEA `0x18962ce` (object offset 0)
  - `0x1896290` installs `0x4e984c8` at LEA `0x18962d8` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VCONTRACT_MANAGER@@@sicore@@` — TD 0x57df870
- 模块: managers, transfer
- vftable: 0x4e98808
- 虚函数槽:
  - vtable `0x4e98808` slot 0: `0x18ffbd0` (exception hit=True)
- 构造函数候选:
  - `0x1896290` installs `0x4e98808` at LEA `0x18962b6` (object offset 0)
  - `0x1896f10` installs `0x4e98808` at LEA `0x1897a70` (object offset 0)
  - `0x18ffbd0` installs `0x4e98808` at LEA `0x18ffbd8` (object offset 0)

### `.?AVFINANCE_MANAGER@@` — TD 0x57dfbe0
- 模块: managers, finance
- vftable: 0x4e99fb0, 0x4e99fc8
- 虚函数槽:
  - vtable `0x4e99fb0` slot 0: `0x193c740` (exception hit=True)
  - vtable `0x4e99fc8` slot 0: `0x193c770` (exception hit=True)
- 构造函数候选:
  - `0xe1343e0` installs `0x4e99fb0` at LEA `0xe134422` (object offset 0)
  - `0xe1343e0` installs `0x4e99fc8` at LEA `0xe13442c` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VFINANCE_MANAGER@@@sicore@@` — TD 0x57dfc10
- 模块: managers, finance
- vftable: 0x4e9a2d8
- 虚函数槽:
  - vtable `0x4e9a2d8` slot 0: `0x193e8c0` (exception hit=True)
- 构造函数候选:
  - `0x191f3c0` installs `0x4e9a2d8` at LEA `0x191f861` (object offset 0)
  - `0x193e8c0` installs `0x4e9a2d8` at LEA `0x193e8c8` (object offset 0)
  - `0xe1343e0` installs `0x4e9a2d8` at LEA `0xe1343f8` (object offset 0)

### `.?AVFEEDER_CLUB_MANAGER@@` — TD 0x57e2000
- 模块: managers
- vftable: 0x4ebed88, 0x4ebed98
- 虚函数槽:
  - vtable `0x4ebed88` slot 0: `0x1bbd280` (exception hit=True)
  - vtable `0x4ebed98` slot 0: `0x1bbd2b0` (exception hit=True)
  - vtable `0x4ebed98` slot 1: `0x1ba3930` (exception hit=True)
- 构造函数候选:
  - `0xea6b530` installs `0x4ebed88` at LEA `0xea6b568` (object offset 0)
  - `0xea6b530` installs `0x4ebed98` at LEA `0xea6b572` (object offset 8)

### `.?AVB_CLUB_MANAGER_DETAILS@@` — TD 0x57e2030
- 模块: managers
- vftable: 0x4ebf3b8
- 虚函数槽:
  - vtable `0x4ebf3b8` slot 0: `0x1bf5520` (exception hit=True)
- 构造函数候选:
  - `0x1bf8090` installs `0x4ebf3b8` at LEA `0x1bf8179` (object offset 0)
  - `0x1ce24c0` installs `0x4ebf3b8` at LEA `0x1ce2700` (object offset 0)
  - `0xeadd610` installs `0x4ebf3b8` at LEA `0xeadd62e` (object offset 0)

### `.?AVNATION_MANAGER_DETAILS@@` — TD 0x57e2060
- 模块: managers
- vftable: 0x4ebf628
- 虚函数槽:
  - vtable `0x4ebf628` slot 0: `0x1c08440` (exception hit=True)
- 构造函数候选:
  - `0x1bf77b0` installs `0x4ebf628` at LEA `0x1bf7856` (object offset 0)

### `.?AVTEAM_CONTAINER_RECORD_MANAGER@@` — TD 0x57e2180
- 模块: db, managers
- vftable: 0x4ec2d08, 0x4ec2d18
- 虚函数槽:
  - vtable `0x4ec2d08` slot 0: `0x1c9c2f0` (exception hit=True)
  - vtable `0x4ec2d18` slot 0: `0x1c9c3e0` (exception hit=True)
  - vtable `0x4ec2d18` slot 1: `0x1c409b0` (exception hit=True)
- 构造函数候选:
  - `0xebfeca0` installs `0x4ec2d08` at LEA `0xebfecd9` (object offset 0)
  - `0xebfeca0` installs `0x4ec2d18` at LEA `0xebfece3` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VTEAM_CONTAINER_RECORD_MANAGER@@@sicore@@` — TD 0x57e21c0
- 模块: db, managers
- vftable: 0x4ec45f8
- 虚函数槽:
  - vtable `0x4ec45f8` slot 0: `0x1ca3e30` (exception hit=True)
- 构造函数候选:
  - `0x1c3ef20` installs `0x4ec45f8` at LEA `0x1c3efd5` (object offset 0)
  - `0x1c9c2f0` installs `0x4ec45f8` at LEA `0x1c9c3aa` (object offset 0)
  - `0x1c9c3e0` installs `0x4ec45f8` at LEA `0x1c9c4a6` (object offset 0)
  - `0x1ca3e30` installs `0x4ec45f8` at LEA `0x1ca3e38` (object offset 0)
  - `0xebfeca0` installs `0x4ec45f8` at LEA `0xebfecb6` (object offset 0)

### `.?AVMANAGER_MANAGER@@` — TD 0x57e2e40
- 模块: managers
- vftable: 0x4ec7ce8, 0x4ec7cf8
- 虚函数槽:
  - vtable `0x4ec7ce8` slot 0: `0x1d08080` (exception hit=True)
  - vtable `0x4ec7cf8` slot 0: `0x1d080c0` (exception hit=True)
  - vtable `0x4ec7cf8` slot 1: `0x1ce3280` (exception hit=True)
- 构造函数候选:
  - `0xedfdaa0` installs `0x4ec7ce8` at LEA `0xedfdae2` (object offset 0)
  - `0xedfdaa0` installs `0x4ec7cf8` at LEA `0xedfdaec` (object offset 8)

### `.?AVGAME_COMP_MANAGER@@` — TD 0x57e5920
- 模块: managers
- vftable: 0x4ed9118
- 虚函数槽:
  - vtable `0x4ed9118` slot 0: `0x1f7ac30` (exception hit=True)
  - vtable `0x4ed9118` slot 1: `0x1f4d4f0` (exception hit=True)
- 构造函数候选:
  - `0xf48d7f0` installs `0x4ed9118` at LEA `0xf48d80b` (object offset 0)

### `.?AVGAME_STADIUM_MANAGER@@` — TD 0x57e5950
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFAN_DAY_MANAGER@@` — TD 0x57e5ac0
- 模块: managers
- vftable: 0x4ed9ed8
- 虚函数槽:
  - vtable `0x4ed9ed8` slot 0: `0x1f7f3b0` (exception hit=True)
- 构造函数候选:
  - `0x1f4d4f0` installs `0x4ed9ed8` at LEA `0x1f4d878` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VFAN_DAY_MANAGER@@@sicore@@` — TD 0x57e5af0
- 模块: managers
- vftable: 0x4ed9f80
- 虚函数槽:
  - vtable `0x4ed9f80` slot 0: `0x1f7f4e0` (exception hit=True)
- 构造函数候选:
  - `0x1f7f3b0` installs `0x4ed9f80` at LEA `0x1f7f4a7` (object offset 0)
  - `0x1f7f4e0` installs `0x4ed9f80` at LEA `0x1f7f4e8` (object offset 0)

### `.?AVCOMP_MANAGER@sicomps@@` — TD 0x57e5c90
- 模块: managers
- vftable: 0x4f35b98
- 虚函数槽:
  - vtable `0x4f35b98` slot 0: `0x284c5f0` (exception hit=True)
  - vtable `0x4f35b98` slot 1: `0x28370a0` (exception hit=True)
  - vtable `0x4f35b98` slot 2: `0x2838c10` (exception hit=True)
  - vtable `0x4f35b98` slot 3: `0x284af90` (exception hit=True)
  - vtable `0x4f35b98` slot 4: `0x2838970` (exception hit=True)
  - vtable `0x4f35b98` slot 5: `0x2838a60` (exception hit=True)
  - vtable `0x4f35b98` slot 6: `0x2838a80` (exception hit=True)
  - vtable `0x4f35b98` slot 7: `0x2838aa0` (exception hit=True)
  - vtable `0x4f35b98` slot 8: `0x2838ac0` (exception hit=True)
  - vtable `0x4f35b98` slot 9: `0x2838be0` (exception hit=True)
- 构造函数候选:
  - `0x2837cc0` installs `0x4f35b98` at LEA `0x2837ce0` (object offset 0)
  - `0x1123c980` installs `0x4f35b98` at LEA `0x1123c99d` (object offset 0)

### `.?AVSTADIUM_MANAGER@sicomps@@` — TD 0x57e5cf0
- 模块: managers
- vftable: 0x502ede8
- 虚函数槽:
  - vtable `0x502ede8` slot 0: `0x365e270` (exception hit=True)
- 构造函数候选:
  - `0x2838970` installs `0x502ede8` at LEA `0x2838990` (object offset 0)
  - `0x364d770` installs `0x502ede8` at LEA `0x364d77c` (object offset 0)
  - `0xf4a6330` installs `0x502ede8` at LEA `0xf4a635a` (object offset 0)

### `.?AVNARRATIVE_MANAGER@@` — TD 0x57e5e90
- 模块: managers
- vftable: 0x4eda3e8
- 虚函数槽:
  - vtable `0x4eda3e8` slot 0: `0x1f8d300` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$AUTOMATIC_SINGLETON@VNARRATIVE_MANAGER@@@sicore@@` — TD 0x57e5ec0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VNARRATIVE_MANAGER@@@sicore@@` — TD 0x57e5f10
- 模块: managers
- vftable: 0x4eda3f8
- 虚函数槽:
  - vtable `0x4eda3f8` slot 0: `0x1f8d330` (exception hit=True)
- 构造函数候选:
  - `0x1f8d330` installs `0x4eda3f8` at LEA `0x1f8d338` (object offset 0)
  - `0x362ab50` installs `0x4eda3f8` at LEA `0x362ad53` (object offset 0)

### `.?AVMEDIA_MANAGER@@` — TD 0x57e6b30
- 模块: managers
- vftable: 0x4ee2ba0, 0x4ee2bb8, 0x4ee2be8
- 虚函数槽:
  - vtable `0x4ee2ba0` slot 0: `0x2142920` (exception hit=True)
  - vtable `0x4ee2bb8` slot 0: `0x2142950` (exception hit=True)
  - vtable `0x4ee2bb8` slot 1: `0x20e5800` (exception hit=True)
  - vtable `0x4ee2be8` slot 0: `0x2142990` (exception hit=True)
- 构造函数候选:
  - `0xfbcdae0` installs `0x4ee2ba0` at LEA `0xfbcdb83` (object offset 0)
  - `0xfbcdae0` installs `0x4ee2bb8` at LEA `0xfbcdb8d` (object offset 8)
  - `0xfbcdae0` installs `0x4ee2be8` at LEA `0xfbcdb98` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VMEDIA_MANAGER@@@sicore@@` — TD 0x57e6b60
- 模块: managers
- vftable: 0x4ee3028
- 虚函数槽:
  - vtable `0x4ee3028` slot 0: `0x214f3f0` (exception hit=True)
- 构造函数候选:
  - `0x20e4d00` installs `0x4ee3028` at LEA `0x20e5792` (object offset 0)
  - `0x214f3f0` installs `0x4ee3028` at LEA `0x214f3f8` (object offset 0)
  - `0xfbcdae0` installs `0x4ee3028` at LEA `0xfbcdb00` (object offset 0)

### `.?AVMEDIA_MANAGER_BASE@db@@` — TD 0x57e6bf0
- 模块: db, managers
- vftable: 0x508be98
- 虚函数槽:
  - vtable `0x508be98` slot 0: `0x3ae44f0` (exception hit=True)
  - vtable `0x508be98` slot 1: `0x3ae3c50` (exception hit=True)
  - vtable `0x508be98` slot 2: `0x3ae3fe0` (exception hit=True)
  - vtable `0x508be98` slot 3: `0x3ae4040` (exception hit=True)
- 构造函数候选:
  - `0x20e4d00` installs `0x508be98` at LEA `0x20e5775` (object offset 0)
  - `0x3ae44f0` installs `0x508be98` at LEA `0x3ae44fb` (object offset 0)
  - `0xfbcdae0` installs `0x508be98` at LEA `0xfbcdb18` (object offset 0)

### `.?AVAWARD_MANAGER@@` — TD 0x57e6f90
- 模块: managers
- vftable: 0x4ef03f0, 0x4ef0408
- 虚函数槽:
  - vtable `0x4ef03f0` slot 0: `0x226bef0` (exception hit=True)
  - vtable `0x4ef0408` slot 0: `0x226bf20` (exception hit=True)
  - vtable `0x4ef0408` slot 1: `0x2254eb0` (exception hit=True)
- 构造函数候选:
  - `0x22533c0` installs `0x4ef03f0` at LEA `0x22533fa` (object offset 0)
  - `0x22533c0` installs `0x4ef0408` at LEA `0x2253404` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VAWARD_MANAGER@@@sicore@@` — TD 0x57e6fc0
- 模块: managers
- vftable: 0x4ef0858
- 虚函数槽:
  - vtable `0x4ef0858` slot 0: `0x226f2b0` (exception hit=True)
- 构造函数候选:
  - `0x22533c0` installs `0x4ef0858` at LEA `0x22533e2` (object offset 0)
  - `0x22540f0` installs `0x4ef0858` at LEA `0x225498a` (object offset 0)
  - `0x226f2b0` installs `0x4ef0858` at LEA `0x226f2b8` (object offset 0)

### `.?AVMORALE_MANAGER@@` — TD 0x57e8c80
- 模块: managers
- vftable: 0x4f10728, 0x4f10738
- 虚函数槽:
  - vtable `0x4f10728` slot 0: `0x2522080` (exception hit=True)
  - vtable `0x4f10738` slot 0: `0x25220c0` (exception hit=True)
  - vtable `0x4f10738` slot 1: `0x24c2590` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4f10728` at LEA `0xa62bf8` (object offset 0)
  - `0xa62680` installs `0x4f10738` at LEA `0xa62c02` (object offset 8)

### `.?AVINTERACTION_SUMMARY_MANAGER_SUPPORT_CHANGE_OBSERVATION@@` — TD 0x57e90c0
- 模块: managers
- vftable: 0x4f140c8
- 虚函数槽:
  - vtable `0x4f140c8` slot 0: `0x2560d60` (exception hit=True)
- 构造函数候选:
  - `0x255f030` installs `0x4f140c8` at LEA `0x255f094` (object offset 0)
  - `0x255f120` installs `0x4f140c8` at LEA `0x255f276` (object offset 0)

### `.?AVMANAGER_OFFICE_CONVERSATION_SUMMARY@@` — TD 0x57e9270
- 模块: managers
- vftable: 0x4f15a38
- 虚函数槽:
  - vtable `0x4f15a38` slot 0: `0x2562ed0` (exception hit=True)
  - vtable `0x4f15a38` slot 1: `0x4246eb0` (exception hit=True)
- 构造函数候选:
  - `0x2562b70` installs `0x4f15a38` at LEA `0x2562d9a` (object offset 0)
  - `0x2564550` installs `0x4f15a38` at LEA `0x25648b3` (object offset 0)

### `.?AVACHIEVEMENTS_MANAGER@@` — TD 0x57e99f0
- 模块: managers
- vftable: 0x4f216b0, 0x4f216c8, 0x4f216f8
- 虚函数槽:
  - vtable `0x4f216b0` slot 0: `0x25df150` (exception hit=True)
  - vtable `0x4f216c8` slot 0: `0x25df220` (exception hit=True)
  - vtable `0x4f216f8` slot 0: `0x25df300` (exception hit=True)
  - vtable `0x4f216f8` slot 1: `0x25de570` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4f216b0` at LEA `0xa6323f` (object offset 0)
  - `0xa62680` installs `0x4f216c8` at LEA `0xa63249` (object offset 8)
  - `0xa62680` installs `0x4f216f8` at LEA `0xa63254` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VACHIEVEMENTS_MANAGER@@@sicore@@` — TD 0x57e9a20
- 模块: managers
- vftable: 0x4f21900
- 虚函数槽:
  - vtable `0x4f21900` slot 0: `0x25df3d0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4f21900` at LEA `0xa63223` (object offset 0)
  - `0x25de420` installs `0x4f21900` at LEA `0x25de4c4` (object offset 0)
  - `0x25df150` installs `0x4f21900` at LEA `0x25df1f4` (object offset 0)
  - `0x25df220` installs `0x4f21900` at LEA `0x25df2c7` (object offset 0)
  - `0x25df300` installs `0x4f21900` at LEA `0x25df3a7` (object offset 0)
  - `0x25df3d0` installs `0x4f21900` at LEA `0x25df3d8` (object offset 0)

### `.?AVMATCH_MOMENTUM_MANAGER@simatch@@` — TD 0x57e9b80
- 模块: simatch, managers
- vftable: 0x4f25780
- 虚函数槽:
  - vtable `0x4f25780` slot 0: `0x4bcda80` (exception hit=True)
- 构造函数候选:
  - `0x4ba1730` installs `0x4f25780` at LEA `0x4ba1738` (object offset 0)

### `.?AVNETWORK_COMPETITION_MANAGER@@` — TD 0x57ea0b0
- 模块: managers
- vftable: 0x4f2d4b0, 0x4f2d4c8
- 虚函数槽:
  - vtable `0x4f2d4b0` slot 0: `0x2704e60` (exception hit=True)
  - vtable `0x4f2d4c8` slot 0: `0x2704e90` (exception hit=True)
  - vtable `0x4f2d4c8` slot 1: `0x2701c20` (exception hit=True)
- 构造函数候选:
  - `0x10d56e70` installs `0x4f2d4b0` at LEA `0x10d56ea9` (object offset 0)
  - `0x10d56e70` installs `0x4f2d4c8` at LEA `0x10d56eb3` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VNETWORK_COMPETITION_MANAGER@@@sicore@@` — TD 0x57ea0f0
- 模块: managers
- vftable: 0x4f2d6d0
- 虚函数槽:
  - vtable `0x4f2d6d0` slot 0: `0x2704f90` (exception hit=True)
- 构造函数候选:
  - `0x26f3e20` installs `0x4f2d6d0` at LEA `0x26f3f40` (object offset 0)
  - `0x2704f90` installs `0x4f2d6d0` at LEA `0x2704f98` (object offset 0)
  - `0x10d56e70` installs `0x4f2d6d0` at LEA `0x10d56e86` (object offset 0)

### `.?AVSCOUT_MANAGER@@` — TD 0x57ea460
- 模块: managers, scout
- vftable: 0x4f2e168, 0x4f2e178, 0x4f2e1a8
- 虚函数槽:
  - vtable `0x4f2e168` slot 0: `0x2749040` (exception hit=True)
  - vtable `0x4f2e178` slot 0: `0x2749070` (exception hit=True)
  - vtable `0x4f2e178` slot 1: `0x2740a20` (exception hit=True)
  - vtable `0x4f2e1a8` slot 0: `0x27490b0` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VSCOUT_MANAGER@@@sicore@@` — TD 0x57ea490
- 模块: managers, scout
- vftable: 0x4f2e528
- 虚函数槽:
  - vtable `0x4f2e528` slot 0: `0x274ea90` (exception hit=True)
- 构造函数候选:
  - `0x27088c0` installs `0x4f2e528` at LEA `0x2708e70` (object offset 0)
  - `0x274ea90` installs `0x4f2e528` at LEA `0x274ea98` (object offset 0)

### `.?AVVIRTUAL_MANAGER@db@@` — TD 0x57ea630
- 模块: db, managers
- vftable: 0x4f2f070
- 虚函数槽:
  - vtable `0x4f2f070` slot 0: `0x275c220` (exception hit=True)
- 构造函数候选:
  - `0x2751330` installs `0x4f2f070` at LEA `0x2751347` (object offset 0)

### `.?AV?$AUTOMATIC_SINGLETON@VVIRTUAL_MANAGER@db@@@sicore@@` — TD 0x57ea660
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VVIRTUAL_MANAGER@db@@@sicore@@` — TD 0x57ea6b0
- 模块: db, managers
- vftable: 0x4f2f220
- 虚函数槽:
  - vtable `0x4f2f220` slot 0: `0x275c250` (exception hit=True)
- 构造函数候选:
  - `0x2751ca0` installs `0x4f2f220` at LEA `0x2751fd0` (object offset 0)
  - `0x275c250` installs `0x4f2f220` at LEA `0x275c258` (object offset 0)

### `.?AVMATCH_STATS_MANAGER@@` — TD 0x57ead90
- 模块: simatch, managers
- vftable: 0x4f33430
- 虚函数槽:
  - vtable `0x4f33430` slot 0: `0x27c82d0` (exception hit=True)
- 构造函数候选:
  - `0x11126390` installs `0x4f33430` at LEA `0x111263a7` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VMATCH_STATS_MANAGER@@@sicore@@` — TD 0x57eadc0
- 模块: simatch, managers
- vftable: 0x4f33500
- 虚函数槽:
  - vtable `0x4f33500` slot 0: `0x27c8610` (exception hit=True)
- 构造函数候选:
  - `0x27c20d0` installs `0x4f33500` at LEA `0x27c2330` (object offset 0)
  - `0x27c8610` installs `0x4f33500` at LEA `0x27c8618` (object offset 0)

### `.?AVTV_MANAGER@sicomps@@` — TD 0x57eb2a0
- 模块: managers
- vftable: 0x4f367c0
- 虚函数槽:
  - vtable `0x4f367c0` slot 0: `0x284d2a0` (exception hit=True)
- 构造函数候选:
  - `0x28370a0` installs `0x4f367c0` at LEA `0x28371ed` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VTV_MANAGER@sicomps@@@sicore@@` — TD 0x57eb2d0
- 模块: managers
- vftable: 0x4f36870
- 虚函数槽:
  - vtable `0x4f36870` slot 0: `0x284d3c0` (exception hit=True)
- 构造函数候选:
  - `0x284d2a0` installs `0x4f36870` at LEA `0x284d395` (object offset 0)
  - `0x284d3c0` installs `0x4f36870` at LEA `0x284d3c8` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VCOMP_HOSTS_MANAGER@sicomps@@@sicore@@` — TD 0x57eb320
- 模块: managers
- vftable: 0x4f368a0
- 虚函数槽:
  - vtable `0x4f368a0` slot 0: `0x284db00` (exception hit=True)
- 构造函数候选:
  - `0x284db00` installs `0x4f368a0` at LEA `0x284db08` (object offset 0)
  - `0x3c4b2f0` installs `0x4f368a0` at LEA `0x3c4b316` (object offset 0)

### `.?AVWEATHER_MANAGER@db@@` — TD 0x57eb3b0
- 模块: db, managers
- vftable: 0x4f36bf8
- 虚函数槽:
  - vtable `0x4f36bf8` slot 0: `0x2862610` (exception hit=True)
- 构造函数候选:
  - `0x285f260` installs `0x4f36bf8` at LEA `0x285f276` (object offset 0)
  - `0x11283d90` installs `0x4f36bf8` at LEA `0x11283e5b` (object offset 0)

### `.?AV?$AUTOMATIC_SINGLETON@VWEATHER_MANAGER@db@@@sicore@@` — TD 0x57eb3e0
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VWEATHER_MANAGER@db@@@sicore@@` — TD 0x57eb430
- 模块: db, managers
- vftable: 0x4f36dc0
- 虚函数槽:
  - vtable `0x4f36dc0` slot 0: `0x28626f0` (exception hit=True)
- 构造函数候选:
  - `0x285f340` installs `0x4f36dc0` at LEA `0x285f3e9` (object offset 0)
  - `0x2862610` installs `0x4f36dc0` at LEA `0x28626be` (object offset 0)
  - `0x28626f0` installs `0x4f36dc0` at LEA `0x28626f8` (object offset 0)

### `.?AVHALL_OF_FAME_MANAGER@@` — TD 0x57eb910
- 模块: managers
- vftable: 0x4f39c90, 0x4f39ca8
- 虚函数槽:
  - vtable `0x4f39c90` slot 0: `0x28df0e0` (exception hit=True)
  - vtable `0x4f39ca8` slot 0: `0x28df110` (exception hit=True)
- 构造函数候选:
  - `0x114e2280` installs `0x4f39c90` at LEA `0x114e22b4` (object offset 0)
  - `0x114e2280` installs `0x4f39ca8` at LEA `0x114e22be` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VHALL_OF_FAME_MANAGER@@@sicore@@` — TD 0x57eb940
- 模块: managers
- vftable: 0x4f39da0
- 虚函数槽:
  - vtable `0x4f39da0` slot 0: `0x28e4480` (exception hit=True)
- 构造函数候选:
  - `0x28d7f00` installs `0x4f39da0` at LEA `0x28d80d0` (object offset 0)
  - `0x28e4480` installs `0x4f39da0` at LEA `0x28e4488` (object offset 0)
  - `0x114e2280` installs `0x4f39da0` at LEA `0x114e2296` (object offset 0)

### `.?AV?$_Func_impl_no_alloc@VIMPORT_STARTING_MANAGER_HOF_RECORD@@XPEAVSTARTING_MANAGER_HOF_RECORD@db@@AEA_N@std@@` — TD 0x57eb990
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Func_base@XPEAVSTARTING_MANAGER_HOF_RECORD@db@@AEA_N@std@@` — TD 0x57eba10
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVIMPORT_STARTING_MANAGER_HOF_RECORD@@` — TD 0x57eba70
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVHUMAN_NON_PLAYER_MANAGER@@` — TD 0x57ebb90
- 模块: managers
- vftable: 0x4f3a398, 0x4f3a3a8
- 虚函数槽:
  - vtable `0x4f3a398` slot 0: `0x28fd3b0` (exception hit=True)
  - vtable `0x4f3a3a8` slot 0: `0x28fd3e0` (exception hit=True)
  - vtable `0x4f3a3a8` slot 1: `0x28edb60` (exception hit=True)
- 构造函数候选:
  - `0x28e55a0` installs `0x4f3a398` at LEA `0x28e55e0` (object offset 0)
  - `0x28e55a0` installs `0x4f3a3a8` at LEA `0x28e55ea` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VHUMAN_NON_PLAYER_MANAGER@@@sicore@@` — TD 0x57ebbc0
- 模块: managers
- vftable: 0x4f3a5e8
- 虚函数槽:
  - vtable `0x4f3a5e8` slot 0: `0x28fe020` (exception hit=True)
- 构造函数候选:
  - `0x28e55a0` installs `0x4f3a5e8` at LEA `0x28e55c8` (object offset 0)
  - `0x28e7a60` installs `0x4f3a5e8` at LEA `0x28e7e0b` (object offset 0)
  - `0x28fe020` installs `0x4f3a5e8` at LEA `0x28fe028` (object offset 0)

### `.?AVPRESS_CONFERENCE_MANAGER@@` — TD 0x57ebd20
- 模块: managers
- vftable: 0x4f3b0b8, 0x4f3b0c8
- 虚函数槽:
  - vtable `0x4f3b0b8` slot 0: `0x2a0c980` (exception hit=True)
  - vtable `0x4f3b0c8` slot 0: `0x2a0c9b0` (exception hit=True)
  - vtable `0x4f3b0c8` slot 1: `0x2901a50` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VPRESS_CONFERENCE_MANAGER@@@sicore@@` — TD 0x57ebd50
- 模块: managers
- vftable: 0x4f3c0c8
- 虚函数槽:
  - vtable `0x4f3c0c8` slot 0: `0x2a13cb0` (exception hit=True)
- 构造函数候选:
  - `0x2901340` installs `0x4f3c0c8` at LEA `0x29019d0` (object offset 0)
  - `0x2a13cb0` installs `0x4f3c0c8` at LEA `0x2a13cb8` (object offset 0)

### `.?AVNETWORK_GAME_MANAGER@@` — TD 0x57ebe80
- 模块: managers
- vftable: 0x4f408f0, 0x4f40908, 0x4f40938
- 虚函数槽:
  - vtable `0x4f408f0` slot 0: `0x2a3d0d0` (exception hit=True)
  - vtable `0x4f40908` slot 0: `0x2a3d100` (exception hit=True)
  - vtable `0x4f40908` slot 1: `0x2a36fa0` (exception hit=True)
  - vtable `0x4f40938` slot 0: `0x2a3d140` (exception hit=True)
  - vtable `0x4f40938` slot 1: `0x2a35af0` (exception hit=True)
- 构造函数候选:
  - `0x2a35580` installs `0x4f408f0` at LEA `0x2a355a8` (object offset 0)
  - `0x2a35580` installs `0x4f40908` at LEA `0x2a355b2` (object offset 8)
  - `0x2a35580` installs `0x4f40938` at LEA `0x2a355bd` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VNETWORK_GAME_MANAGER@@@sicore@@` — TD 0x57ebeb0
- 模块: managers
- vftable: 0x4f40a40
- 虚函数槽:
  - vtable `0x4f40a40` slot 0: `0x2a3d180` (exception hit=True)
- 构造函数候选:
  - `0x2a35580` installs `0x4f40a40` at LEA `0x2a3558c` (object offset 0)
  - `0x2a356a0` installs `0x4f40a40` at LEA `0x2a35a04` (object offset 0)
  - `0x2a3d180` installs `0x4f40a40` at LEA `0x2a3d188` (object offset 0)

### `.?AVTEAM_TALK_MANAGER@@` — TD 0x57ec140
- 模块: managers
- vftable: 0x4f49868
- 虚函数槽:
  - vtable `0x4f49868` slot 0: `0x2b5fc90` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4f49868` at LEA `0xa6309e` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VTEAM_TALK_MANAGER@@@sicore@@` — TD 0x57ec170
- 模块: managers
- vftable: 0x4f49980
- 虚函数槽:
  - vtable `0x4f49980` slot 0: `0x2b63aa0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4f49980` at LEA `0xa63086` (object offset 0)
  - `0x2b5fc90` installs `0x4f49980` at LEA `0x2b5fce8` (object offset 0)
  - `0x2b63aa0` installs `0x4f49980` at LEA `0x2b63aa8` (object offset 0)

### `.?AVLOAN_MANAGER_INTERACTION_TRIGGER@@` — TD 0x57ee6f0
- 模块: managers, transfer
- vftable: 0x4fba758
- 虚函数槽:
  - vtable `0x4fba758` slot 0: `0x2e11460` (exception hit=True)
  - vtable `0x4fba758` slot 1: `0x2e11550` (exception hit=True)
  - vtable `0x4fba758` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x4fba758` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x2df0c10` installs `0x4fba758` at LEA `0x2df119d` (object offset 0)
  - `0x2e11b80` installs `0x4fba758` at LEA `0x2e11c23` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VLOAN_MANAGER_INTERACTION_TRIGGER@@@sicore@@` — TD 0x57ee880
- 模块: managers, transfer
- vftable: 0x4fbcbe8
- 虚函数槽:
  - vtable `0x4fbcbe8` slot 0: `0x2e11b50` (exception hit=True)
  - vtable `0x4fbcbe8` slot 1: `0x2e11b80` (exception hit=True)
- 构造函数候选:
  - `0x2df09a0` installs `0x4fbcbe8` at LEA `0x2df0b5f` (object offset 0)
  - `0x2e11550` installs `0x4fbcbe8` at LEA `0x2e115e8` (object offset 0)

### `.?AV?$SPECIFIC_NEWS_ITEM_RESPONSE_OBJECT@VMANAGER_TO_MANAGER_INTERACTION_LOAN_PLAYER_INTERACTION_NEWS_ITEM@@@db@@` — TD 0x57ee9a0
- 模块: db, managers, transfer
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVALL_STAR_MATCH_MANAGER_NEWS@@` — TD 0x57ef750
- 模块: simatch, managers
- vftable: 0x4fc8d28
- 虚函数槽:
  - vtable `0x4fc8d28` slot 0: `0x2e69340` (exception hit=True)
- 构造函数候选:
  - `0x2e66250` installs `0x4fc8d28` at LEA `0x2e6634c` (object offset 0)

### `.?AVFINE_MANAGER@@` — TD 0x57f02b0
- 模块: managers
- vftable: 0x4fce1c0, 0x4fce1d8
- 虚函数槽:
  - vtable `0x4fce1c0` slot 0: `0x2eb0ec0` (exception hit=True)
  - vtable `0x4fce1d8` slot 0: `0x2eb0f00` (exception hit=True)
  - vtable `0x4fce1d8` slot 1: `0x2eaa2b0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4fce1c0` at LEA `0xa62ddc` (object offset 0)
  - `0xa62680` installs `0x4fce1d8` at LEA `0xa62de6` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VFINE_MANAGER@@@sicore@@` — TD 0x57f02e0
- 模块: managers
- vftable: 0x4fce2f8
- 虚函数槽:
  - vtable `0x4fce2f8` slot 0: `0x2eb0f50` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x4fce2f8` at LEA `0xa62dc4` (object offset 0)
  - `0x2eb0ec0` installs `0x4fce2f8` at LEA `0x2eb0ed9` (object offset 0)
  - `0x2eb0f00` installs `0x4fce2f8` at LEA `0x2eb0f20` (object offset 0)
  - `0x2eb0f50` installs `0x4fce2f8` at LEA `0x2eb0f58` (object offset 0)

### `.?AVINJURY_MANAGER@@` — TD 0x57f0730
- 模块: managers
- vftable: 0x4fce8b8, 0x4fce8c8
- 虚函数槽:
  - vtable `0x4fce8b8` slot 0: `0x2eef5f0` (exception hit=True)
  - vtable `0x4fce8c8` slot 0: `0x2eef620` (exception hit=True)
- 构造函数候选:
  - `0x2eb29d0` installs `0x4fce8b8` at LEA `0x2eb2a0a` (object offset 0)
  - `0x2eb29d0` installs `0x4fce8c8` at LEA `0x2eb2a14` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VINJURY_MANAGER@@@sicore@@` — TD 0x57f0760
- 模块: managers
- vftable: 0x4fcec10
- 虚函数槽:
  - vtable `0x4fcec10` slot 0: `0x2ef2b10` (exception hit=True)
- 构造函数候选:
  - `0x2eb29d0` installs `0x4fcec10` at LEA `0x2eb29f2` (object offset 0)
  - `0x2eb36c0` installs `0x4fcec10` at LEA `0x2eb40a7` (object offset 0)
  - `0x2ef2b10` installs `0x4fcec10` at LEA `0x2ef2b18` (object offset 0)

### `.?AVRETIREMENT_MANAGER@@` — TD 0x57f0f70
- 模块: managers
- vftable: 0x4fcfa88, 0x4fcfa98
- 虚函数槽:
  - vtable `0x4fcfa88` slot 0: `0x2f25790` (exception hit=True)
  - vtable `0x4fcfa98` slot 0: `0x2f257c0` (exception hit=True)
  - vtable `0x4fcfa98` slot 1: `0x2f08480` (exception hit=True)
- 构造函数候选:
  - `0x11e02a00` installs `0x4fcfa88` at LEA `0x11e02a35` (object offset 0)
  - `0x11e02a00` installs `0x4fcfa98` at LEA `0x11e02a3f` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VRETIREMENT_MANAGER@@@sicore@@` — TD 0x57f0fa0
- 模块: managers
- vftable: 0x4fcfd78
- 虚函数槽:
  - vtable `0x4fcfd78` slot 0: `0x2f26d90` (exception hit=True)
- 构造函数候选:
  - `0x2f074c0` installs `0x4fcfd78` at LEA `0x2f07d07` (object offset 0)
  - `0x2f26d90` installs `0x4fcfd78` at LEA `0x2f26d98` (object offset 0)
  - `0x11e02a00` installs `0x4fcfd78` at LEA `0x11e02a1d` (object offset 0)

### `.?AVAWOL_MANAGER@@` — TD 0x57f1220
- 模块: managers
- vftable: 0x4fd02f0, 0x4fd0308
- 虚函数槽:
  - vtable `0x4fd02f0` slot 0: `0x2f31e60` (exception hit=True)
  - vtable `0x4fd0308` slot 0: `0x2f31e90` (exception hit=True)
  - vtable `0x4fd0308` slot 1: `0x2f2adb0` (exception hit=True)
- 构造函数候选:
  - `0x11ec3e10` installs `0x4fd02f0` at LEA `0x11ec3e48` (object offset 0)
  - `0x11ec3e10` installs `0x4fd0308` at LEA `0x11ec3e52` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VAWOL_MANAGER@@@sicore@@` — TD 0x57f1250
- 模块: managers
- vftable: 0x4fd0450
- 虚函数槽:
  - vtable `0x4fd0450` slot 0: `0x2f31ee0` (exception hit=True)
- 构造函数候选:
  - `0x2f29d20` installs `0x4fd0450` at LEA `0x2f29fd7` (object offset 0)
  - `0x2f31ee0` installs `0x4fd0450` at LEA `0x2f31ee8` (object offset 0)
  - `0x11ec3e10` installs `0x4fd0450` at LEA `0x11ec3e26` (object offset 0)

### `.?AVTACTICS_MANAGER@@` — TD 0x57f17a0
- 模块: managers, tactics
- vftable: 0x4fd34b8, 0x4fd34c8, 0x4fd34f8
- 虚函数槽:
  - vtable `0x4fd34b8` slot 0: `0x4bcfee0` (exception hit=True)
  - vtable `0x4fd34c8` slot 0: `0x4bcff10` (exception hit=True)
  - vtable `0x4fd34c8` slot 1: `0x2f4d480` (exception hit=True)
  - vtable `0x4fd34f8` slot 0: `0x4bcff50` (exception hit=True)
- 构造函数候选:
  - `0x11efffd0` installs `0x4fd34b8` at LEA `0x11f00005` (object offset 0)
  - `0x11efffd0` installs `0x4fd34c8` at LEA `0x11f0000f` (object offset 8)
  - `0x11efffd0` installs `0x4fd34f8` at LEA `0x11f0001a` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VTACTICS_MANAGER@@@sicore@@` — TD 0x57f17d0
- 模块: managers, tactics
- vftable: 0x4fd3628
- 虚函数槽:
  - vtable `0x4fd3628` slot 0: `0x2f5d900` (exception hit=True)
- 构造函数候选:
  - `0x2f5d900` installs `0x4fd3628` at LEA `0x2f5d908` (object offset 0)
  - `0x4bcfbd0` installs `0x4fd3628` at LEA `0x4bcfec0` (object offset 0)
  - `0x11efffd0` installs `0x4fd3628` at LEA `0x11efffe6` (object offset 0)

### `.?AVPLAYER_BUYIN_CHANGE_MANAGER_REP_TO_TEAM@chemistry@@` — TD 0x57f1e10
- 模块: managers
- vftable: 0x4fd9788
- 虚函数槽:
  - vtable `0x4fd9788` slot 0: `0x3012b70` (exception hit=True)
  - vtable `0x4fd9788` slot 1: `0x3012ba0` (exception hit=True)
  - vtable `0x4fd9788` slot 2: `0x30114d0` (exception hit=True)
  - vtable `0x4fd9788` slot 3: `0x3011580` (exception hit=True)
- 构造函数候选:
  - `0x300bfb0` installs `0x4fd9788` at LEA `0x300bfe7` (object offset 0)
  - `0x3012ba0` installs `0x4fd9788` at LEA `0x3012bbe` (object offset 0)
  - `0x3418ba0` installs `0x4fd9788` at LEA `0x3418cf7` (object offset 0)

### `.?AVPLAYER_BUYIN_CHANGE_MANAGER_REP_TO_PLAYER@chemistry@@` — TD 0x57f1e60
- 模块: managers
- vftable: 0x4fd9828
- 虚函数槽:
  - vtable `0x4fd9828` slot 0: `0x3012bf0` (exception hit=True)
  - vtable `0x4fd9828` slot 1: `0x3012c20` (exception hit=True)
  - vtable `0x4fd9828` slot 2: `0x300c3e0` (exception hit=True)
  - vtable `0x4fd9828` slot 3: `0x300c470` (exception hit=True)
- 构造函数候选:
  - `0x300bfb0` installs `0x4fd9828` at LEA `0x300c205` (object offset 0)
  - `0x3012c20` installs `0x4fd9828` at LEA `0x3012c3e` (object offset 0)
  - `0x3418ba0` installs `0x4fd9828` at LEA `0x3418e4f` (object offset 0)

### `.?AVPLAYER_BUYIN_CHANGE_MANAGER_PRINCIPLES_SELECTED@chemistry@@` — TD 0x57f22f0
- 模块: managers
- vftable: 0x4fda188
- 虚函数槽:
  - vtable `0x4fda188` slot 0: `0x3013380` (exception hit=True)
  - vtable `0x4fda188` slot 1: `0x30133b0` (exception hit=True)
  - vtable `0x4fda188` slot 2: `0x300c3e0` (exception hit=True)
  - vtable `0x4fda188` slot 3: `0x300c470` (exception hit=True)
- 构造函数候选:
  - `0x300bfb0` installs `0x4fda188` at LEA `0x300c354` (object offset 0)
  - `0x30133b0` installs `0x4fda188` at LEA `0x30133ce` (object offset 0)
  - `0x3418ba0` installs `0x4fda188` at LEA `0x3418eab` (object offset 0)
  - `0x341ac10` installs `0x4fda188` at LEA `0x341add9` (object offset 0)

### `.?AVPLAYER_BUYIN_CHANGE_MANAGER_PRINCIPLES_CHANGED@chemistry@@` — TD 0x57f2340
- 模块: managers
- vftable: 0x4fda228
- 虚函数槽:
  - vtable `0x4fda228` slot 0: `0x3013400` (exception hit=True)
  - vtable `0x4fda228` slot 1: `0x3013430` (exception hit=True)
  - vtable `0x4fda228` slot 2: `0x300c3e0` (exception hit=True)
  - vtable `0x4fda228` slot 3: `0x300c470` (exception hit=True)
- 构造函数候选:
  - `0x300bfb0` installs `0x4fda228` at LEA `0x300c339` (object offset 0)
  - `0x3013430` installs `0x4fda228` at LEA `0x301344e` (object offset 0)
  - `0x341afe0` installs `0x4fda228` at LEA `0x341b2c1` (object offset 0)

### `.?AVMANAGER_CAREER_TIMELINE_EVENT@@` — TD 0x57f2800
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVREGENERATION_MANAGER@@` — TD 0x57f2f10
- 模块: managers, regen
- vftable: 0x4fe3058, 0x4fe3068, 0x4fe3098
- 虚函数槽:
  - vtable `0x4fe3058` slot 0: `0x30c9820` (exception hit=True)
  - vtable `0x4fe3068` slot 0: `0x30c9850` (exception hit=True)
  - vtable `0x4fe3068` slot 1: `0x309c8c0` (exception hit=True)
  - vtable `0x4fe3098` slot 0: `0x30c9890` (exception hit=True)
- 构造函数候选:
  - `0x3098e20` installs `0x4fe3058` at LEA `0x3098e6c` (object offset 0)
  - `0x3098e20` installs `0x4fe3068` at LEA `0x3098e76` (object offset 8)
  - `0x3098e20` installs `0x4fe3098` at LEA `0x3098e81` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VREGENERATION_MANAGER@@@sicore@@` — TD 0x57f2f40
- 模块: managers, regen
- vftable: 0x4fe3418
- 虚函数槽:
  - vtable `0x4fe3418` slot 0: `0x30ce8f0` (exception hit=True)
- 构造函数候选:
  - `0x3098e20` installs `0x4fe3418` at LEA `0x3098e48` (object offset 0)
  - `0x309c2e0` installs `0x4fe3418` at LEA `0x309c8a4` (object offset 0)
  - `0x30ce8f0` installs `0x4fe3418` at LEA `0x30ce8f8` (object offset 0)

### `.?AVREGENERATION_MANAGER_BASE@db@@` — TD 0x57f2f90
- 模块: db, managers, regen
- vftable: 0x502b308
- 虚函数槽:
  - vtable `0x502b308` slot 0: `0x36280a0` (exception hit=True)
- 构造函数候选:
  - `0x360e480` installs `0x502b308` at LEA `0x360e48c` (object offset 0)
  - `0x13666db0` installs `0x502b308` at LEA `0x13666dd1` (object offset 0)

### `.?AVDYNAMICS_PIVOTAL_MOMENTS_MANAGER@@` — TD 0x57f3030
- 模块: managers
- vftable: 0x4fe5f88
- 虚函数槽:
  - vtable `0x4fe5f88` slot 0: `0x313b150` (exception hit=True)
- 构造函数候选:
  - `0x126c7b30` installs `0x4fe5f88` at LEA `0x126c7b6e` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VDYNAMICS_PIVOTAL_MOMENTS_MANAGER@@@sicore@@` — TD 0x57f3070
- 模块: managers
- vftable: 0x4fe60a8
- 虚函数槽:
  - vtable `0x4fe60a8` slot 0: `0x313b480` (exception hit=True)
- 构造函数候选:
  - `0x31386c0` installs `0x4fe60a8` at LEA `0x31387e0` (object offset 0)
  - `0x313b150` installs `0x4fe60a8` at LEA `0x313b273` (object offset 0)
  - `0x313b480` installs `0x4fe60a8` at LEA `0x313b488` (object offset 0)
  - `0x126c7b30` installs `0x4fe60a8` at LEA `0x126c7b4b` (object offset 0)

### `.?AVFOG_OF_WAR_MANAGER@@` — TD 0x57f31a0
- 模块: managers
- vftable: 0x4fe6518
- 虚函数槽:
  - vtable `0x4fe6518` slot 0: `0x315f4f0` (exception hit=True)
- 构造函数候选:
  - `0x12726f60` installs `0x4fe6518` at LEA `0x12726f9e` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VFOG_OF_WAR_MANAGER@@@sicore@@` — TD 0x57f31d0
- 模块: managers
- vftable: 0x4fe6610
- 虚函数槽:
  - vtable `0x4fe6610` slot 0: `0x315f640` (exception hit=True)
- 构造函数候选:
  - `0x315e220` installs `0x4fe6610` at LEA `0x315e327` (object offset 0)
  - `0x315f4f0` installs `0x4fe6610` at LEA `0x315f5fb` (object offset 0)
  - `0x315f640` installs `0x4fe6610` at LEA `0x315f648` (object offset 0)
  - `0x12726f60` installs `0x4fe6610` at LEA `0x12726f80` (object offset 0)

### `.?AVBASE_PLAYER_STATS_MANAGER@@` — TD 0x57f3670
- 模块: managers
- vftable: 0x4fe70a8
- 虚函数槽:
  - vtable `0x4fe70a8` slot 0: `0x317f320` (exception hit=True)
- 构造函数候选:
  - `0x3175340` installs `0x4fe70a8` at LEA `0x3175347` (object offset 0)
  - `0x317f320` installs `0x4fe70a8` at LEA `0x317f32e` (object offset 0)
  - `0x128754b0` installs `0x4fe70a8` at LEA `0x128754c7` (object offset 0)

### `.?AVCHALLENGE_MANAGER@@` — TD 0x57f3bb0
- 模块: managers
- vftable: 0x4fe8f08, 0x4fe8f18
- 虚函数槽:
  - vtable `0x4fe8f08` slot 0: `0x31aaf60` (exception hit=True)
  - vtable `0x4fe8f18` slot 0: `0x31aaf90` (exception hit=True)
  - vtable `0x4fe8f18` slot 1: `0x31a7470` (exception hit=True)
- 构造函数候选:
  - `0x31a6930` installs `0x4fe8f08` at LEA `0x31a696c` (object offset 0)
  - `0x31a6930` installs `0x4fe8f18` at LEA `0x31a6976` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VCHALLENGE_MANAGER@@@sicore@@` — TD 0x57f3be0
- 模块: managers
- vftable: 0x4fe9000
- 虚函数槽:
  - vtable `0x4fe9000` slot 0: `0x31ab160` (exception hit=True)
- 构造函数候选:
  - `0x31a6930` installs `0x4fe9000` at LEA `0x31a6954` (object offset 0)
  - `0x31a7040` installs `0x4fe9000` at LEA `0x31a745b` (object offset 0)
  - `0x31ab160` installs `0x4fe9000` at LEA `0x31ab168` (object offset 0)

### `.?AVSET_MANAGER_REPUTATIONS_RULE@@` — TD 0x57f3fa0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVGAME_SQUAD_MANAGER@@` — TD 0x57f4160
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVSQUAD_MANAGER@sicomps@@` — TD 0x57f4190
- 模块: managers
- vftable: 0x500e398
- 虚函数槽:
  - vtable `0x500e398` slot 0: `0x33e6980` (exception hit=True)
  - vtable `0x500e398` slot 1: `0x33dbb20` (exception hit=True)
- 构造函数候选:
  - `0x33db590` installs `0x500e398` at LEA `0x33db59c` (object offset 0)

### `.?AVTRAINING_CAMP_MANAGER@@` — TD 0x57f4270
- 模块: managers, training
- vftable: 0x4feb950
- 虚函数槽:
  - vtable `0x4feb950` slot 0: `0x32c5330` (exception hit=True)
- 构造函数候选:
  - `0x12d0b960` installs `0x4feb950` at LEA `0x12d0b98e` (object offset 0)

### `.?AVPLAYER_BUYIN_MANAGER@@` — TD 0x57f4a30
- 模块: managers
- vftable: 0x500f6a8, 0x500f6b8
- 虚函数槽:
  - vtable `0x500f6a8` slot 0: `0x341f9d0` (exception hit=True)
  - vtable `0x500f6b8` slot 0: `0x341fa10` (exception hit=True)
  - vtable `0x500f6b8` slot 1: `0x34178f0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x500f6a8` at LEA `0xa6304f` (object offset 0)
  - `0xa62680` installs `0x500f6b8` at LEA `0xa63059` (object offset 8)

### `.?AVSTRING_STREAM_NOTIFY_MANAGER@sicore@@` — TD 0x57f5980
- 模块: managers
- vftable: 0x501e790
- 虚函数槽:
  - vtable `0x501e790` slot 0: `0x3549a60` (exception hit=True)
- 构造函数候选:
  - `0xa2c8b0` installs `0x501e790` at LEA `0xa2c996` (object offset 0)
  - `0xa30a40` installs `0x501e790` at LEA `0xa30af3` (object offset 0)
  - `0x3549b60` installs `0x501e790` at LEA `0x3549c0f` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VSTRING_STREAM_NOTIFY_MANAGER@sicore@@@sicore@@` — TD 0x57f59c0
- 模块: managers
- vftable: 0x501e840
- 虚函数槽:
  - vtable `0x501e840` slot 0: `0x3549a90` (exception hit=True)
- 构造函数候选:
  - `0x3549a60` installs `0x501e840` at LEA `0x3549a68` (object offset 0)
  - `0x3549a90` installs `0x501e840` at LEA `0x3549a98` (object offset 0)

### `.?AVUPDATES_MANAGER@siapplication@@` — TD 0x57f5ba0
- 模块: managers
- vftable: 0x501ea60
- 虚函数槽:
  - vtable `0x501ea60` slot 0: `0x354aa80` (exception hit=True)
- 构造函数候选:
  - `0x3549d80` installs `0x501ea60` at LEA `0x3549db0` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VUPDATES_MANAGER@siapplication@@@sicore@@` — TD 0x57f5be0
- 模块: managers
- vftable: 0x501eb10
- 虚函数槽:
  - vtable `0x501eb10` slot 0: `0x354ac90` (exception hit=True)
- 构造函数候选:
  - `0x354a890` installs `0x501eb10` at LEA `0x354a8b1` (object offset 0)
  - `0x354a9b0` installs `0x501eb10` at LEA `0x354aa4e` (object offset 0)
  - `0x354aa80` installs `0x501eb10` at LEA `0x354ab21` (object offset 0)
  - `0x354ac90` installs `0x501eb10` at LEA `0x354ac98` (object offset 0)

### `.?AVPERSON_RECORD_MANAGER@@` — TD 0x57f7ff0
- 模块: db, managers
- vftable: 0x502a1b8, 0x502a1c8, 0x502a1f8
- 虚函数槽:
  - vtable `0x502a1b8` slot 0: `0x35ce150` (exception hit=True)
  - vtable `0x502a1c8` slot 0: `0x35ce180` (exception hit=True)
  - vtable `0x502a1f8` slot 0: `0x35ce1c0` (exception hit=True)
  - vtable `0x502a1f8` slot 1: `0x35b0700` (exception hit=True)
- 构造函数候选:
  - `0x1351ffa0` installs `0x502a1b8` at LEA `0x1351ffeb` (object offset 0)
  - `0x1351ffa0` installs `0x502a1c8` at LEA `0x1351fff5` (object offset 8)
  - `0x1351ffa0` installs `0x502a1f8` at LEA `0x13520000` (object offset 24)

### `.?AV?$MANUAL_SINGLETON@VPERSON_RECORD_MANAGER@@@sicore@@` — TD 0x57f8020
- 模块: db, managers
- vftable: 0x502a340
- 虚函数槽:
  - vtable `0x502a340` slot 0: `0x35cf3d0` (exception hit=True)
- 构造函数候选:
  - `0x35b0630` installs `0x502a340` at LEA `0x35b06e1` (object offset 0)
  - `0x35cf3d0` installs `0x502a340` at LEA `0x35cf3d8` (object offset 0)
  - `0x1351ffa0` installs `0x502a340` at LEA `0x1351ffbd` (object offset 0)

### `.?AVPERSON_RECORD_MANAGER_BASE@db@@` — TD 0x57f8070
- 模块: db, managers
- vftable: 0x50c6078
- 虚函数槽:
  - vtable `0x50c6078` slot 0: `0x3d8a3a0` (exception hit=True)
  - vtable `0x50c6078` slot 1: `0x3d83800` (exception hit=True)
- 构造函数候选:
  - `0x35b0630` installs `0x50c6078` at LEA `0x35b069e` (object offset 0)
  - `0x35b0630` installs `0x50c6078` at LEA `0x35b06c5` (object offset 0)
  - `0x3d8a3a0` installs `0x50c6078` at LEA `0x3d8a3ac` (object offset 0)

### `.?AVPITCH_CONDITION_MANAGER@@` — TD 0x57f80b0
- 模块: managers
- vftable: 0x502a6b0
- 虚函数槽:
  - vtable `0x502a6b0` slot 0: `0x35d5920` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x502a6b0` at LEA `0xa6300b` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VPITCH_CONDITION_MANAGER@@@sicore@@` — TD 0x57f80e0
- 模块: managers
- vftable: 0x502a760
- 虚函数槽:
  - vtable `0x502a760` slot 0: `0x35d5950` (exception hit=True)
- 构造函数候选:
  - `0x35d5920` installs `0x502a760` at LEA `0x35d5928` (object offset 0)
  - `0x35d5950` installs `0x502a760` at LEA `0x35d5958` (object offset 0)

### `.?AVSIMULATED_STATS_MANAGER@@` — TD 0x57f8210
- 模块: managers
- vftable: 0x502a790, 0x502a7a8
- 虚函数槽:
  - vtable `0x502a790` slot 0: `0x35d9560` (exception hit=True)
  - vtable `0x502a7a8` slot 0: `0x35d9590` (exception hit=True)
  - vtable `0x502a7a8` slot 1: `0x35d6990` (exception hit=True)
- 构造函数候选:
  - `0x135e1c50` installs `0x502a790` at LEA `0x135e1c7e` (object offset 0)
  - `0x135e1c50` installs `0x502a7a8` at LEA `0x135e1c88` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VSIMULATED_STATS_MANAGER@@@sicore@@` — TD 0x57f8240
- 模块: managers
- vftable: 0x502a920
- 虚函数槽:
  - vtable `0x502a920` slot 0: `0x35d95e0` (exception hit=True)
- 构造函数候选:
  - `0x35d5ae0` installs `0x502a920` at LEA `0x35d5dfc` (object offset 0)
  - `0x35d95e0` installs `0x502a920` at LEA `0x35d95e8` (object offset 0)
  - `0x135e1c50` installs `0x502a920` at LEA `0x135e1c66` (object offset 0)

### `.?AVOFFICIAL_MANAGER@@` — TD 0x57f83b0
- 模块: managers
- vftable: 0x502a968, 0x502a978
- 虚函数槽:
  - vtable `0x502a968` slot 0: `0x35e44a0` (exception hit=True)
  - vtable `0x502a978` slot 0: `0x35e44d0` (exception hit=True)
  - vtable `0x502a978` slot 1: `0x35df2d0` (exception hit=True)
- 构造函数候选:
  - `0x35d9a50` installs `0x502a968` at LEA `0x35d9a84` (object offset 0)
  - `0x35d9a50` installs `0x502a978` at LEA `0x35d9a8e` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VOFFICIAL_MANAGER@@@sicore@@` — TD 0x57f83e0
- 模块: managers
- vftable: 0x502ab18
- 虚函数槽:
  - vtable `0x502ab18` slot 0: `0x35e5ee0` (exception hit=True)
- 构造函数候选:
  - `0x35d9a50` installs `0x502ab18` at LEA `0x35d9a6c` (object offset 0)
  - `0x35da9c0` installs `0x502ab18` at LEA `0x35db56c` (object offset 0)
  - `0x35e5ee0` installs `0x502ab18` at LEA `0x35e5ee8` (object offset 0)

### `.?AVBOARD_TAKEOVER_MANAGER@@` — TD 0x57f8500
- 模块: managers
- vftable: 0x502abd8
- 虚函数槽:
  - vtable `0x502abd8` slot 0: `0x35fd880` (exception hit=True)
- 构造函数候选:
  - `0x1360e9f0` installs `0x502abd8` at LEA `0x1360ea28` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VBOARD_TAKEOVER_MANAGER@@@sicore@@` — TD 0x57f8530
- 模块: managers
- vftable: 0x502ad88
- 虚函数槽:
  - vtable `0x502ad88` slot 0: `0x35fdec0` (exception hit=True)
- 构造函数候选:
  - `0x35ef360` installs `0x502ad88` at LEA `0x35ef483` (object offset 0)
  - `0x35fd880` installs `0x502ad88` at LEA `0x35fd9a7` (object offset 0)
  - `0x35fdec0` installs `0x502ad88` at LEA `0x35fdec8` (object offset 0)
  - `0x1360e9f0` installs `0x502ad88` at LEA `0x1360ea06` (object offset 0)

### `.?AVFINANCIAL_FAIR_PLAY_MANAGER@@` — TD 0x57f8610
- 模块: managers, finance
- vftable: 0x502af40
- 虚函数槽:
  - vtable `0x502af40` slot 0: `0x360d580` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VFINANCIAL_FAIR_PLAY_MANAGER@@@sicore@@` — TD 0x57f8650
- 模块: managers, finance
- vftable: 0x502b130
- 虚函数槽:
  - vtable `0x502b130` slot 0: `0x360d6e0` (exception hit=True)
- 构造函数候选:
  - `0x35ff220` installs `0x502b130` at LEA `0x35ff325` (object offset 0)
  - `0x360d580` installs `0x502b130` at LEA `0x360d689` (object offset 0)
  - `0x360d6e0` installs `0x502b130` at LEA `0x360d6e8` (object offset 0)

### `.?AVPRE_MATCH_MANAGER_FEUD_NARRATIVE@@` — TD 0x57f88d0
- 模块: simatch, managers
- vftable: 0x502d708
- 虚函数槽:
  - vtable `0x502d708` slot 0: `0x3633e00` (exception hit=True)
  - vtable `0x502d708` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502d708` slot 2: `0x423cc40` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVSURPRISE_MANAGERIAL_APPOINTMENT_NARRATIVE@@` — TD 0x57f89f0
- 模块: managers
- vftable: 0x502d948
- 虚函数槽:
  - vtable `0x502d948` slot 0: `0x3633ee0` (exception hit=True)
  - vtable `0x502d948` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502d948` slot 2: `0x423cc40` (exception hit=True)
  - vtable `0x502d948` slot 3: `0x42a4d70` (exception hit=True)
  - vtable `0x502d948` slot 4: `0x42a4df0` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_UNDER_PRESSURE_NARRATIVE@@` — TD 0x57f8e10
- 模块: managers
- vftable: 0x502e288
- 虚函数槽:
  - vtable `0x502e288` slot 0: `0x36341f0` (exception hit=True)
  - vtable `0x502e288` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502e288` slot 2: `0x423cc40` (exception hit=True)
  - vtable `0x502e288` slot 3: `0x42a3b50` (exception hit=True)
  - vtable `0x502e288` slot 4: `0x42a3cd0` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_ACHIEVEMENT_NARRATIVE@@` — TD 0x57f8e80
- 模块: managers
- vftable: 0x502e3a8
- 虚函数槽:
  - vtable `0x502e3a8` slot 0: `0x3634250` (exception hit=True)
  - vtable `0x502e3a8` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502e3a8` slot 2: `0x423cc40` (exception hit=True)
  - vtable `0x502e3a8` slot 3: `0x42a38d0` (exception hit=True)
  - vtable `0x502e3a8` slot 4: `0x42a3a10` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVNATIONAL_MANAGER_USE_OF_PLAYERS_NARRATIVE@@` — TD 0x57f8ec0
- 模块: managers
- vftable: 0x502e438
- 虚函数槽:
  - vtable `0x502e438` slot 0: `0x3634280` (exception hit=True)
  - vtable `0x502e438` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502e438` slot 2: `0x423cc40` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVBOGEY_MANAGER_NARRATIVE@@` — TD 0x57f8f40
- 模块: managers
- vftable: 0x502e558
- 虚函数槽:
  - vtable `0x502e558` slot 0: `0x3634300` (exception hit=True)
  - vtable `0x502e558` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502e558` slot 2: `0x423cc40` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVNEWLY_APPOINTED_MANAGER_NARRATIVE@@` — TD 0x57f8f70
- 模块: managers
- vftable: 0x502e5e8
- 虚函数槽:
  - vtable `0x502e5e8` slot 0: `0x3634330` (exception hit=True)
  - vtable `0x502e5e8` slot 1: `0x423cd60` (exception hit=True)
  - vtable `0x502e5e8` slot 2: `0x423cc40` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVSHOCK_MANAGERIAL_SACKING_NARRATIVE@@` — TD 0x57f8ff0
- 模块: managers
- vftable: 0x502e708
- 虚函数槽:
  - vtable `0x502e708` slot 0: `0x3634390` (exception hit=True)
  - vtable `0x502e708` slot 1: `0x42a5fa0` (exception hit=True)
  - vtable `0x502e708` slot 2: `0x423cc40` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVDISPUTE_MANAGER@@` — TD 0x57f91e0
- 模块: managers
- vftable: 0x502f360, 0x502f378
- 虚函数槽:
  - vtable `0x502f360` slot 0: `0x366d8e0` (exception hit=True)
  - vtable `0x502f378` slot 0: `0x366da10` (exception hit=True)
  - vtable `0x502f378` slot 1: `0x366d410` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AV?$MANUAL_SINGLETON@VDISPUTE_MANAGER@@@sicore@@` — TD 0x57f9210
- 模块: managers
- vftable: 0x502f490
- 虚函数槽:
  - vtable `0x502f490` slot 0: `0x366db40` (exception hit=True)
- 构造函数候选:
  - `0x366c850` installs `0x502f490` at LEA `0x366c94c` (object offset 0)
  - `0x366d8e0` installs `0x502f490` at LEA `0x366d9e0` (object offset 0)
  - `0x366da10` installs `0x502f490` at LEA `0x366db13` (object offset 0)
  - `0x366db40` installs `0x502f490` at LEA `0x366db48` (object offset 0)

### `.?AVSTATS_OUTPUT_MANAGER@@` — TD 0x57f92e0
- 模块: managers
- vftable: 0x502f6c8
- 虚函数槽:
  - vtable `0x502f6c8` slot 0: `0x36793e0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x502f6c8` at LEA `0xa62f15` (object offset 0)

### `.?AVTEAM_BLEND_MANAGER@@` — TD 0x57f9360
- 模块: managers
- vftable: 0x502f738, 0x502f748
- 虚函数槽:
  - vtable `0x502f738` slot 0: `0x367b420` (exception hit=True)
  - vtable `0x502f748` slot 0: `0x367b460` (exception hit=True)
  - vtable `0x502f748` slot 1: `0x3679470` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x502f738` at LEA `0xa62fd7` (object offset 0)
  - `0xa62680` installs `0x502f748` at LEA `0xa62fe1` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VTEAM_BLEND_MANAGER@@@sicore@@` — TD 0x57f9390
- 模块: managers
- vftable: 0x502f860
- 虚函数槽:
  - vtable `0x502f860` slot 0: `0x367b4a0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x502f860` at LEA `0xa62fbf` (object offset 0)
  - `0x367b420` installs `0x502f860` at LEA `0x367b434` (object offset 0)
  - `0x367b460` installs `0x502f860` at LEA `0x367b475` (object offset 0)
  - `0x367b4a0` installs `0x502f860` at LEA `0x367b4a8` (object offset 0)

### `.?AVPERSON_PROGRESSION_MANAGER@@` — TD 0x57f9500
- 模块: managers
- vftable: 0x502f908, 0x502f918
- 虚函数槽:
  - vtable `0x502f908` slot 0: `0x3699970` (exception hit=True)
  - vtable `0x502f918` slot 0: `0x36999b0` (exception hit=True)
  - vtable `0x502f918` slot 1: `0x367b5b0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x502f908` at LEA `0xa631b4` (object offset 0)
  - `0xa62680` installs `0x502f918` at LEA `0xa631be` (object offset 8)

### `.?AVPLAYER_INSTRUCTIONS_MANAGER@simatchshared@@` — TD 0x57f9540
- 模块: simatch, managers, tactics
- vftable: 0x502ff40, 0x502ff58
- 虚函数槽:
  - vtable `0x502ff40` slot 0: `0x369c650` (exception hit=True)
  - vtable `0x502ff58` slot 0: `0x369c690` (exception hit=True)
  - vtable `0x502ff58` slot 1: `0x369ac80` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x502ff40` at LEA `0xa6355b` (object offset 0)
  - `0xa62680` installs `0x502ff58` at LEA `0xa63565` (object offset 8)

### `.?AV?$MANUAL_SINGLETON@VPLAYER_INSTRUCTIONS_MANAGER@simatchshared@@@sicore@@` — TD 0x57f9580
- 模块: simatch, managers, tactics
- vftable: 0x5030040
- 虚函数槽:
  - vtable `0x5030040` slot 0: `0x369c6d0` (exception hit=True)
- 构造函数候选:
  - `0xa62680` installs `0x5030040` at LEA `0xa63543` (object offset 0)
  - `0x369c650` installs `0x5030040` at LEA `0x369c664` (object offset 0)
  - `0x369c690` installs `0x5030040` at LEA `0x369c6a5` (object offset 0)
  - `0x369c6d0` installs `0x5030040` at LEA `0x369c6d8` (object offset 0)

### `.?AVPLAYER_STATS_MANAGER@@` — TD 0x57f97c0
- 模块: managers
- vftable: 0x5030e38, 0x5030e50
- 虚函数槽:
  - vtable `0x5030e38` slot 0: `0x36dd9c0` (exception hit=True)
  - vtable `0x5030e38` slot 1: `0x36dd940` (exception hit=True)
  - vtable `0x5030e50` slot 0: `0x36dda00` (exception hit=True)
- 构造函数候选:
  - `0x1f4d4f0` installs `0x5030e38` at LEA `0x1f4d841` (object offset 0)
  - `0x1f4d4f0` installs `0x5030e50` at LEA `0x1f4d84b` (object offset 40)

### `.?AV?$MANUAL_SINGLETON@VPLAYER_STATS_MANAGER@@@sicore@@` — TD 0x57f97f0
- 模块: managers
- vftable: 0x5030f90
- 虚函数槽:
  - vtable `0x5030f90` slot 0: `0x36dda40` (exception hit=True)
- 构造函数候选:
  - `0x1f7ac30` installs `0x5030f90` at LEA `0x1f7ac88` (object offset 0)
  - `0x36dd9c0` installs `0x5030f90` at LEA `0x36dd9cb` (object offset 0)
  - `0x36dda00` installs `0x5030f90` at LEA `0x36dda0b` (object offset 0)
  - `0x36dda40` installs `0x5030f90` at LEA `0x36dda48` (object offset 0)

### `.?AV?$SPECIFIC_NEWS_ITEM_RESPONSE_OBJECT@VMANAGER_JOB_INTERVIEW_INVITE_NEWS@@@db@@` — TD 0x57fa410
- 模块: db, managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_GAMES_IN_CHARGE_SUMMARY@@` — TD 0x57fa480
- 模块: managers
- vftable: 0x5063168
- 虚函数槽:
  - vtable `0x5063168` slot 0: `0x385f410` (exception hit=True)
- 构造函数候选:
  - `0x3843d30` installs `0x5063168` at LEA `0x3843d4c` (object offset 0)

### `.?AVMANAGER_LANDMARK_GAMES_SUMMARY@@` — TD 0x57fa4c0
- 模块: managers
- vftable: 0x5063368
- 虚函数槽:
  - vtable `0x5063368` slot 0: `0x385f480` (exception hit=True)
  - vtable `0x5063368` slot 1: `0x384a9f0` (exception hit=True)
- 构造函数候选:
  - `0x13e28200` installs `0x5063368` at LEA `0x13e2822b` (object offset 0)

### `.?AVOFFICIAL_REACTION_TO_MANAGER_COMPLAINING_ABOUT_REFEREE_NEWS@@` — TD 0x57fa500
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$CLASS_INFO_TEMPLATE@VVIEW_MANAGER_TIMELINE_RESPONSE@@@sicore@@` — TD 0x57fa560
- 模块: managers, ui_bridge
- vftable: 0x50650b8
- 虚函数槽:
  - vtable `0x50650b8` slot 0: `0x385f8d0` (exception hit=True)
  - vtable `0x50650b8` slot 1: `0x385f900` (exception hit=True)
- 构造函数候选:
  - `0x3814a90` installs `0x50650b8` at LEA `0x3814b3d` (object offset 0)
  - `0x385f990` installs `0x50650b8` at LEA `0x385fa28` (object offset 0)

### `.?AVVIEW_MANAGER_TIMELINE_RESPONSE@@` — TD 0x57fa5c0
- 模块: managers, ui_bridge
- vftable: 0x5065138
- 虚函数槽:
  - vtable `0x5065138` slot 0: `0x385f960` (exception hit=True)
  - vtable `0x5065138` slot 1: `0x385f990` (exception hit=True)
  - vtable `0x5065138` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x5065138` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x385f900` installs `0x5065138` at LEA `0x385f928` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VMANAGER_REQUEST_STAFF_CHANGES_RESPONSE_OBJECT@@@sicore@@` — TD 0x57fa660
- 模块: managers
- vftable: 0x5065348
- 虚函数槽:
  - vtable `0x5065348` slot 0: `0x3861200` (exception hit=True)
  - vtable `0x5065348` slot 1: `0x3861230` (exception hit=True)
- 构造函数候选:
  - `0x382f430` installs `0x5065348` at LEA `0x382f4dd` (object offset 0)
  - `0x38612c0` installs `0x5065348` at LEA `0x3861358` (object offset 0)

### `.?AVMANAGER_REQUEST_STAFF_CHANGES_RESPONSE_OBJECT@@` — TD 0x57fa6d0
- 模块: managers
- vftable: 0x50653c8
- 虚函数槽:
  - vtable `0x50653c8` slot 0: `0x3861290` (exception hit=True)
  - vtable `0x50653c8` slot 1: `0x38612c0` (exception hit=True)
  - vtable `0x50653c8` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x50653c8` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x3861230` installs `0x50653c8` at LEA `0x3861258` (object offset 0)

### `.?AV?$SPECIFIC_NEWS_ITEM_RESPONSE_OBJECT@VMANAGER_BACKROOM_STAFF_CHANGES_INVITE_NEWS@@@db@@` — TD 0x57fa720
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVHUMAN_MANAGER_CONTRACT_OFFER_RESPONSE_OBJECT@@` — TD 0x57faa20
- 模块: managers, transfer
- vftable: 0x506b5c8
- 虚函数槽:
  - vtable `0x506b5c8` slot 0: `0x3878740` (exception hit=True)
  - vtable `0x506b5c8` slot 1: `0x3878770` (exception hit=True)
  - vtable `0x506b5c8` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x506b5c8` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x3874c30` installs `0x506b5c8` at LEA `0x38750f6` (object offset 0)
  - `0x38789d0` installs `0x506b5c8` at LEA `0x38789f8` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VHUMAN_MANAGER_CONTRACT_OFFER_RESPONSE_OBJECT@@@sicore@@` — TD 0x57faae0
- 模块: managers, transfer
- vftable: 0x506b7d8
- 虚函数槽:
  - vtable `0x506b7d8` slot 0: `0x38789a0` (exception hit=True)
  - vtable `0x506b7d8` slot 1: `0x38789d0` (exception hit=True)
- 构造函数候选:
  - `0x3874b60` installs `0x506b7d8` at LEA `0x3874c0d` (object offset 0)
  - `0x3878770` installs `0x506b7d8` at LEA `0x3878808` (object offset 0)

### `.?AVMANAGER_FILTER@@` — TD 0x57fb1d0
- 模块: managers
- vftable: 0x5075668, 0x50756e8
- 虚函数槽:
  - vtable `0x5075668` slot 0: `0x393d200` (exception hit=True)
  - vtable `0x5075668` slot 1: `0x7e20c0` (exception hit=True)
  - vtable `0x50756e8` slot 0: `0x393d230` (exception hit=True)
  - vtable `0x50756e8` slot 1: `0x393d270` (exception hit=True)
- 构造函数候选:
  - `0xc58740` installs `0x5075668` at LEA `0xc5875f` (object offset 0)
  - `0xc58740` installs `0x50756e8` at LEA `0xc5876d` (object offset 8)

### `.?AVRESOURCE_ID_MANAGER@siapplication@@` — TD 0x57fb630
- 模块: managers
- vftable: 0x507a988, 0x507a998
- 虚函数槽:
  - vtable `0x507a988` slot 0: `0x39fa5b0` (exception hit=True)
  - vtable `0x507a998` slot 0: `0x39fa5f0` (exception hit=True)
- 构造函数候选:
  - `0xc75960` installs `0x507a988` at LEA `0xc759ca` (object offset 0)
  - `0xc75960` installs `0x507a998` at LEA `0xc759d8` (object offset 56)
  - `0xc7a210` installs `0x507a988` at LEA `0xc7a24f` (object offset 0)
  - `0xc7a210` installs `0x507a998` at LEA `0xc7a25d` (object offset 56)

### `.?AV?$AUTOMATIC_SINGLETON@VRESOURCE_ID_MANAGER@siapplication@@@sicore@@` — TD 0x57fb670
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMATCH_PLAYER_RATINGS_MANAGER@simatch@@` — TD 0x57fcf90
- 模块: simatch, managers
- vftable: 0x5086368
- 虚函数槽:
  - vtable `0x5086368` slot 0: `0x4bd3950` (exception hit=True)
- 构造函数候选:
  - 无识别候选

### `.?AVQME_STAT_MANAGER@simatchshared@@` — TD 0x57fcfd0
- 模块: simatch, managers
- vftable: 0x5086548
- 虚函数槽:
  - vtable `0x5086548` slot 0: `0x3a99d90` (exception hit=True)
- 构造函数候选:
  - `0x4ba3650` installs `0x5086548` at LEA `0x4ba3666` (object offset 0)

### `.?AVOFFICIAL_STATS_MANAGER@@` — TD 0x57fd490
- 模块: managers
- vftable: 0x50878b0
- 虚函数槽:
  - vtable `0x50878b0` slot 0: `0x3abaf40` (exception hit=True)
- 构造函数候选:
  - `0x1f4d4f0` installs `0x50878b0` at LEA `0x1f4d8f0` (object offset 0)

### `.?AV?$MANUAL_SINGLETON@VOFFICIAL_STATS_MANAGER@@@sicore@@` — TD 0x57fd4c0
- 模块: managers
- vftable: 0x5087998
- 虚函数槽:
  - vtable `0x5087998` slot 0: `0x3abb0b0` (exception hit=True)
- 构造函数候选:
  - `0x3ab9e10` installs `0x5087998` at LEA `0x3ab9f19` (object offset 0)
  - `0x3abaf40` installs `0x5087998` at LEA `0x3abb04d` (object offset 0)
  - `0x3abb0b0` installs `0x5087998` at LEA `0x3abb0b8` (object offset 0)

### `.?AVMANAGER_DESCRIPTION_DEFAULT_FORMATTER@@` — TD 0x57fdbb0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_DESCRIPTION_FEMALE_FORMATTER@@` — TD 0x57fdbf0
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMANAGER_DESCRIPTION_FEMALE_LOWER_FORMATTER@@` — TD 0x57fdc30
- 模块: managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVHUMAN_CHOOSE_TEMPORARY_TEAM_MANAGER_RESPONSE_OBJECT@@` — TD 0x57fe210
- 模块: managers
- vftable: 0x508dba8
- 虚函数槽:
  - vtable `0x508dba8` slot 0: `0x3b27110` (exception hit=True)
  - vtable `0x508dba8` slot 1: `0x3b27140` (exception hit=True)
  - vtable `0x508dba8` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x508dba8` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x3b229b0` installs `0x508dba8` at LEA `0x3b22a30` (object offset 0)
  - `0x3b278b0` installs `0x508dba8` at LEA `0x3b278d8` (object offset 0)

### `.?AV?$SPECIFIC_NEWS_ITEM_RESPONSE_OBJECT@VHUMAN_CHOOSE_TEMPORARY_TEAM_MANAGER_NEWS@@@db@@` — TD 0x57fe260
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$CLASS_INFO_TEMPLATE@VAPPLY_FOR_MANAGER_JOB_RESPONSE@@@sicore@@` — TD 0x57fe2d0
- 模块: managers
- vftable: 0x508dda8
- 虚函数槽:
  - vtable `0x508dda8` slot 0: `0x3b27380` (exception hit=True)
  - vtable `0x508dda8` slot 1: `0x3b273b0` (exception hit=True)
- 构造函数候选:
  - `0x3b17080` installs `0x508dda8` at LEA `0x3b1712d` (object offset 0)
  - `0x3b27440` installs `0x508dda8` at LEA `0x3b274d8` (object offset 0)

### `.?AVAPPLY_FOR_MANAGER_JOB_RESPONSE@@` — TD 0x57fe330
- 模块: managers
- vftable: 0x508de28
- 虚函数槽:
  - vtable `0x508de28` slot 0: `0x3b27410` (exception hit=True)
  - vtable `0x508de28` slot 1: `0x3b27440` (exception hit=True)
  - vtable `0x508de28` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x508de28` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x3b273b0` installs `0x508de28` at LEA `0x3b273d8` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VHUMAN_CHOOSE_TEMPORARY_TEAM_MANAGER_RESPONSE_OBJECT@@@sicore@@` — TD 0x57fe470
- 模块: managers
- vftable: 0x508e228
- 虚函数槽:
  - vtable `0x508e228` slot 0: `0x3b27880` (exception hit=True)
  - vtable `0x508e228` slot 1: `0x3b278b0` (exception hit=True)
- 构造函数候选:
  - `0x3b228e0` installs `0x508e228` at LEA `0x3b2298d` (object offset 0)
  - `0x3b27140` installs `0x508e228` at LEA `0x3b271d8` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VMANAGER_SUPPORT_LEVEL_ADVICE_SUGGESTIONS@backroom_advice_player_development_topics@@@sicore@@` — TD 0x57ff7a0
- 模块: managers
- vftable: 0x5096578
- 虚函数槽:
  - vtable `0x5096578` slot 0: `0x3bc14c0` (exception hit=True)
  - vtable `0x5096578` slot 1: `0x3bc14f0` (exception hit=True)
- 构造函数候选:
  - `0x3bb8fd0` installs `0x5096578` at LEA `0x3bb95ab` (object offset 0)
  - `0x3bc15a0` installs `0x5096578` at LEA `0x3bc1638` (object offset 0)

### `.?AVMANAGER_SUPPORT_LEVEL_ADVICE_SUGGESTIONS@backroom_advice_player_development_topics@@` — TD 0x57ff830
- 模块: managers
- vftable: 0x50965f8
- 虚函数槽:
  - vtable `0x50965f8` slot 0: `0x3bc1570` (exception hit=True)
  - vtable `0x50965f8` slot 1: `0x3bc15a0` (exception hit=True)
  - vtable `0x50965f8` slot 2: `0x10911e0` (exception hit=True)
  - vtable `0x50965f8` slot 3: `0x1091330` (exception hit=True)
- 构造函数候选:
  - `0x3bbe920` installs `0x50965f8` at LEA `0x3bbec0d` (object offset 0)
  - `0x3bc14f0` installs `0x50965f8` at LEA `0x3bc1527` (object offset 0)
  - `0x3bc1660` installs `0x50965f8` at LEA `0x3bc168d` (object offset 0)

### `.?AVCOMP_HOSTS_MANAGER@sicomps@@` — TD 0x5802fe0
- 模块: managers
- vftable: 0x50a1540
- 虚函数槽:
  - vtable `0x50a1540` slot 0: `0x3c4b2f0` (exception hit=True)
- 构造函数候选:
  - `0x28370a0` installs `0x50a1540` at LEA `0x28370d3` (object offset 0)

### `.?AVPLAYER_LOAN_UNHAPPINESS_RAISE_WITH_MANAGER_INTERACTION_TRIGGER@@` — TD 0x5804140
- 模块: managers, transfer
- vftable: 0x50d1ce8
- 虚函数槽:
  - vtable `0x50d1ce8` slot 0: `0x3e3a600` (exception hit=True)
  - vtable `0x50d1ce8` slot 1: `0x3e3a6f0` (exception hit=True)
  - vtable `0x50d1ce8` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x50d1ce8` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x3e39340` installs `0x50d1ce8` at LEA `0x3e3941b` (object offset 0)
  - `0x3e3aca0` installs `0x50d1ce8` at LEA `0x3e3ad43` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VPLAYER_LOAN_UNHAPPINESS_RAISE_WITH_MANAGER_INTERACTION_TRIGGER@@@sicore@@` — TD 0x58042a0
- 模块: managers, transfer
- vftable: 0x50d2228
- 虚函数槽:
  - vtable `0x50d2228` slot 0: `0x3e3ac70` (exception hit=True)
  - vtable `0x50d2228` slot 1: `0x3e3aca0` (exception hit=True)
- 构造函数候选:
  - `0x3e39270` installs `0x50d2228` at LEA `0x3e3931d` (object offset 0)
  - `0x3e3a6f0` installs `0x50d2228` at LEA `0x3e3a788` (object offset 0)

### `.?AV?$CLASS_INFO_TEMPLATE@VFIXTURES_INTERNATIONAL_MANAGER_SHOULD_WATCH_RESPONSE@@@sicore@@` — TD 0x5804aa0
- 模块: managers
- vftable: 0x50d9398
- 虚函数槽:
  - vtable `0x50d9398` slot 0: `0x3eb0400` (exception hit=True)
  - vtable `0x50d9398` slot 1: `0x3eb0430` (exception hit=True)
- 构造函数候选:
  - `0x3e5b010` installs `0x50d9398` at LEA `0x3e5b0bd` (object offset 0)
  - `0x3eb04c0` installs `0x50d9398` at LEA `0x3eb0558` (object offset 0)

### `.?AVFIXTURES_INTERNATIONAL_MANAGER_SHOULD_WATCH_RESPONSE@@` — TD 0x5804b10
- 模块: managers
- vftable: 0x50d9418
- 虚函数槽:
  - vtable `0x50d9418` slot 0: `0x3eb0490` (exception hit=True)
  - vtable `0x50d9418` slot 1: `0x3eb04c0` (exception hit=True)
  - vtable `0x50d9418` slot 2: `0x2aa0030` (exception hit=True)
  - vtable `0x50d9418` slot 3: `0x2aa0110` (exception hit=True)
- 构造函数候选:
  - `0x3eb0430` installs `0x50d9418` at LEA `0x3eb0458` (object offset 0)

### `.?AV?$SPECIFIC_NEWS_ITEM_RESPONSE_OBJECT@VFIXTURES_INTERNATIONAL_MANAGER_SHOULD_WATCH@@@db@@` — TD 0x5804b60
- 模块: db, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$RuntimeClass@U?$RuntimeClassFlags@$01@WRL@Microsoft@@UINetworkListManagerEvents@@@WRL@Microsoft@@` — TD 0x580aa00
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$RuntimeClassImpl@U?$RuntimeClassFlags@$01@WRL@Microsoft@@$00$0A@$00UINetworkListManagerEvents@@@Details@WRL@Microsoft@@` — TD 0x580aa80
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AU?$ImplementsHelper@U?$RuntimeClassFlags@$01@WRL@Microsoft@@$0A@UINetworkListManagerEvents@@@Details@WRL@Microsoft@@` — TD 0x580ab10
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AUINetworkListManagerEvents@@` — TD 0x580aba0
- 模块: managers, ui_bridge
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFOCAL_POINT_MANAGER@simatch@@` — TD 0x580d280
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVIFOCAL_POINT_MANAGER@simatch@@` — TD 0x580d2c0
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFOCAL_POINT_MANAGER_UPDATER@simatch@@` — TD 0x580d300
- 模块: simatch, managers
- vftable: 0x52669b8
- 虚函数槽:
  - vtable `0x52669b8` slot 0: `0x46b1680` (exception hit=True)
- 构造函数候选:
  - `0x168776a0` installs `0x52669b8` at LEA `0x16877722` (object offset 0)

### `.?AVIFOCAL_POINT_MANAGER_UPDATER@simatch@@` — TD 0x580d340
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Ref_count_obj2@VFOCAL_POINT_MANAGER_UPDATER@simatch@@@std@@` — TD 0x580d380
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AV?$_Ref_count_obj2@VFOCAL_POINT_MANAGER_DATA_RETRIEVER@simatch@@@std@@` — TD 0x580d3e0
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVFOCAL_POINT_MANAGER_DATA_RETRIEVER@simatch@@` — TD 0x580d440
- 模块: simatch, managers
- vftable: 0x5266c78
- 虚函数槽:
  - vtable `0x5266c78` slot 0: `0x46b1750` (exception hit=True)
- 构造函数候选:
  - `0x168776a0` installs `0x5266c78` at LEA `0x16877755` (object offset 0)

### `.?AVIFOCAL_POINT_MANAGER_DATA_RETRIEVER@simatch@@` — TD 0x580d490
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMATCH_PRESSING_MANAGER_DEFENDER@pressing@simatch@@` — TD 0x580d4e0
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVIMATCH_PRESSING_MANAGER_PLAYER@pressing@simatch@@` — TD 0x580d530
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMATCH_PRESSING_MANAGER_MIDFIELDER@pressing@simatch@@` — TD 0x580d580
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

### `.?AVMATCH_PRESSING_MANAGER_ATTACKER@pressing@simatch@@` — TD 0x580d5d0
- 模块: simatch, managers
- vftable: 无
- 虚函数槽:
  - 无识别槽位
- 构造函数候选:
  - 无识别候选

## 证据边界

- Virtual slot lists include only vftables and slots recognized in the M5 atlas and exact RUNTIME_FUNCTION starts; not guaranteed complete for every ABI table.
- Constructor RVA is a function containing an exact LEA to the class vftable; it can be a constructor or another vtable-installing routine and is not semantically proven as constructor.
- Subsystem labels are heuristic name matches and intentionally overlap.
- Allocation-size candidates remain low-confidence; no class sizes asserted.

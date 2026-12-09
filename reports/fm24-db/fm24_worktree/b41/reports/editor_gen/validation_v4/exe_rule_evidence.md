# editor.exe rule-seed evidence digest

| rule id | code refs | function(s) | compare consts (function) | field 4cc in function | sibling strings |
|---|---|---|---|---|---|
| STAD-REQ-MAX-CAP | 2 | 0x1405c291c, 0x140f98d00 | - | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-REQ-MIN-CAP | 2 | 0x140f98d00 | - | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-REQ-MIN-BTEAM-CAP | 1 | 0x140f98d00 | - | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-REQ-MIN-SEAT-CAP | 2 | 0x140f98d00, 0x1429fa462 | 0x16b5178ex1 | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-REQ-MIN-SEAT-PCT | 1 | 0x140f98d00 | - | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-REQ-MIN-USED-CAP | 2 | 0x14084aa47, 0x140f98d00 | 0x4x1 | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-REQ-RECOMM | 2 | 0x140f98d00, 0x1408380d7 | 0x7fx2, 0x7fffx2, 0xffffff80x1, 0xffff8000x1, 0x80000000x1, 0x7fffffffx1, 0x1bx1 | - | accumulative_method / add_duplicate_teams / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| STAD-HOST-POOL-CAP | 2 | 0x140bda2f5, 0x140f9f41a | 0xffffffffx8, 0xffx3, 0x40x2, 0x2x2, 0xc1x1 | - | backup_teams / first_year_backup_teams / host_nation_stadium_list / host_stadium_pool_capacity_requirements |
| STAD-MIN-CAP-GE-SEAT | 1 | 0x14095fe3a | 0xffffffffx5 | - | ACTUAL_COMP::import_host_stadium_pool - why is m |
| STAD-OLD-MISMATCH | 2 | 0x1414eb608, 0x142621532 | 0x76cx4, 0x65737473x2, 0x63617368x2, 0x65626e73x2, 0x79746663x2, 0x6c746474x2, 0x6c686d76x2, 0x74726663x1 | cash | ALTERNATIVE_STADIUM / Invalid change type / Old stadium doesn't match with current entry |
| STAD-ALT-TYPE | 3 | 0x1414e9b3e, 0x1424b4d34, 0x1425f2279 | 0x73746164x4, 0x73746474x4, 0x76cx4, 0x64617465x3, 0x79656172x2, 0x74797065x2, 0x73746167x2, 0x6e777374x2 | cash, comp, date, endt, stad, stag, stdt, type, year | ALTERNATIVE_STADIUM / CLASH / FINAL / Invalid alternative stadium type |
| STAD-RULE | 3 | 0x140b440e9, 0x140ce7618, 0x140e0e4c1 | 0x8x6, 0x2x5, 0x6x5, 0x7fx5, 0xffffffffx4, 0x16ex3, 0x16dx3, 0x18x3 | - | ..\..\code\comp\fixture_manager.cpp / Adding real life fixture to invalid date [%date# / FIXTURE / SHORT_FIXTURE |
| STAD-NEED-MORE | 1 | 0x140ce7958 | 0x1ax2, 0x2x1, 0x1d904x1, 0x3x1, 0x28x1, 0x27x1, 0x4x1 | - | ..\..\code\comp\stadium_manager.cpp / This competition has no host nation / get_stadium / need more stadiums |
| REQ-MAX-CA | 2 | 0x140f9b94d, 0x141c9cbb0 | - | - | accumulative_method / add_final_venue_to_history / add_history_record_if_not_enough_teams / against_same_or_lower_division_team |
| REQ-MIN-CA | 3 | 0x140f9b94d, 0x14152c6bc, 0x142a40c04 | 0xffffffffx1 | - | SQUAD_PLANNER_FILTER_PANEL / accumulative_method / add_final_venue_to_history / add_history_record_if_not_enough_teams |
| REQ-SQUAD-ELIG | 3 | 0x140f9ad85, 0x141038334 | - | - | Afrikaans / Amharic / Arabic / Armenian |
| LEAGUE-REQ-RUN | 5 | 0x1405f0747, 0x140046b18, 0x140da5de1, 0x1414f88fc | 0xffffffffx12, 0x2fx10, 0x80x8, 0x2x8, 0x4x3, 0x19x2, 0x7cx2, 0x3ax2 | city, club |  ( /  (Specified start date of [%date#1]) /  (Using backup teams) /  (Using sat-wed) |
| LEAGUE-REQ-CHECK | 3 | 0x14002a22b, 0x1408dac4c, 0x140d69bc9 | 0xffffffffx8, 0xex4, 0x1dx4, 0xffx2, 0x1ax1, 0x2x1, 0x9x1 | - | - |
| LEAGUE-DISABLED | 1 | 0x140099d1a | - | - | Rules disabled for [%nation#1] : [%string#1][COM |
| LEAGUE-REQ-BACKUP | 1 | 0x1408dde96 | 0xffffffffx2, 0x4x1 | - | ..\..\code\rule_group_rules.cpp / For divisions which change size, a backup number / operator() |
| REQ-STAGE-GAMES-RANGE | 6 | 0x14049bdbc, 0x140c689d8, 0x1416a1d59, 0x14284dcb0, 0x142a911a5 | 0x4x5, 0xffffffffx5, 0x2x4, 0x2000x3, 0xfx2, 0x1ex1, 0x1cx1 | - | ..\..\code\comp\league_stage.cpp / Actual max games [%number#1] from stage doesn't  / Actual min games [%number#1] from stage doesn't  / calculate_min_and_max_league_games |
| REQ-TEAMS-RANKING | 1 | 0x140934cfc | 0x6x3, 0x9x1, 0xffffffffx1, 0x52664d59x1, 0x80x1, 0x4x1 | - | ..\..\code\comp\actual_comp.cpp / Number of teams in competition ([%number#1]) doe / rank_teams |
| REQ-REALFIX-BEFORE | 1 | 0x1400a2e33 | 0xa3ex4, 0x4x4, 0x6x2, 0x2x1 | - | ..\..\code\game_rule_group_manager.cpp / ERROR: Real Life Fixture on [%date#1] is more th / ERROR: Real Life Fixture on [%date#1] is more th / ERROR: real life fixtures uses different weekend |
| REQ-REALFIX-AFTER | 2 | 0x1400a2e33, 0x140a24fd1 | 0xa3ex4, 0x4x4, 0x6x2, 0x2x1 | - | ..\..\code\game_rule_group_manager.cpp / ERROR: Real Life Fixture on [%date#1] is more th / ERROR: Real Life Fixture on [%date#1] is more th / ERROR: real life fixtures uses different weekend |
| STAGE-DUP-INDEX | 1 | 0x140981c2f | - | - | - |
| STAGE-RANK-ORDER | 2 | 0x141eebb73, 0x142a60cc4 | - | - | - |
| STAGE-RANK-LOW-MISSING | 1 | 0x140950c0c | 0x4x2, 0x6c726c32x1 | - | ..\..\code\comp\actual_comp.cpp / adjust_ranking_levels_for_team / should be a lowest ranking level set for this ra |
| STAGE-RANK-HIGH-MISSING | 1 | 0x14095094b | 0x4x2, 0x68726c32x1 | - | ..\..\code\comp\actual_comp.cpp / adjust_ranking_levels_for_team / should be a highest ranking level set for this r |
| STAGE-POS-ORDER | 1 | 0x140c083c5 | 0xffx4, 0x2x4, 0x8x3, 0x4x3, 0x20x2, 0x400000x2, 0xax1, 0x3x1 | - | ..\..\code\comp\league_stage.cpp / check_league_fates / highest position possible should be lower or equ |
| STAGE-MAXGAMES-SET | 2 | 0x1411da8c0, 0x1413687f2 | 0x8x1, 0x4x1 | - | ..\..\code\comp\reserve_child_comp.cpp / create_stage_settings / max games should be set |
| STAGE-ACH-NO-STAGE | 1 | 0x14093e245 | 0x636f6d70x1, 0xffffffffx1, 0x4x1 | comp | ..\..\code\comp\actual_comp.cpp / get_and_cache_comp_ranking_level_info / stage achievement type ranking level with no sta |
| SUBLEAG-POS-RANGE | 2 | 0x1409ddc50, 0x14095b739 | 0xffx10, 0x4x5, 0x2x1, 0x8x1 | - | ..\..\code\comp\actual_comp.cpp / calculate_group_sub_league / lowest position for sub league is greater than n / results against top b teams greater than number  |
| SUBLEAG-TOPB-RANGE | 4 | 0x14095b0b8, 0x14095b739, 0x1409ddc50, 0x1409deb57 | 0xffx12, 0x4x8, 0xffffffffx3, 0x8x1, 0x2x1, 0x64x1 | - | ..\..\code\comp\actual_comp.cpp / SUB_LEAGUE_STAGE / calculate_group_sub_league / lowest position for sub league is greater than n |
| STAGE-NAME-MISS | 2 | 0x140ab59f7, 0x1411020e1 | - | - | stage name should be set here |
| STAGE-FOUND-DUP | 1 | 0x140a6ebcc | 0xffffffffx12, 0x2x3, 0xffx2, 0x64x2, 0xex1 | - | stage names should match here |
| STAGE-VIRTUAL | 1 | 0x140936a1c | 0xffffffffx4, 0x74797065x1, 0x6x1, 0x4x1 | type | ..\..\code\comp\actual_comp.cpp / Cannot create virtual stage / add_virtual_stage / did not find dependency on virtual stage - need  |
| STAGE-SPLIT-POS | 30 | 0x141def977, 0x143836215, 0x1438e4e1c, 0x1438e3b38, 0x144229325, 0x1442345e8, 0x14422b8dc, 0x14423f101, 0x14444daac, 0x14423becc, 0x1442d3716, 0x1446b30cc, 0x1446ce215, 0x1446e93d5, 0x1446d12f2, 0x14469889c, 0x144698caa, 0x1446b2fc2, 0x1446d0521, 0x1446b2755, 0x1446b2c02, 0x1446bb7d4, 0x1446d1cd4, 0x1446ec334 | 0x600x13, 0x7e8x9, 0x5f0x7, 0xa3ex7, 0x5e2x6, 0x5c8x6, 0x5cdx6, 0x10x5 | - | ..\..\code\comp\actual_comp.cpp / ..\..\code\game_rule_group_manager.cpp / .dat / INTER_AFRICA_NATIONS_CHAMP::pre_setup() - no hos |
| MAXSTAGES | 1 | 0x1409bb320 | - | - | - |
| GROUP-TEAMS | 5 | 0x1410eb7f6, 0x14167a12b, 0x14167ba37, 0x141d1f940, 0x142a52fbb | 0xffffffffx6, 0x100x1, 0x30x1, 0x7e5x1 | - | invalid number of group teams |
| GROUP-ORDER | 1 | 0x1408eaacc | 0x79656172x4, 0x79676170x4, 0x3x3, 0xffffffffx3, 0x4x3, 0x43467475x3, 0x6d6e4371x3, 0x6d784371x3 | cnti, comp, enyr, styr, type, year | ..\..\code\comp\actual_comp.cpp / get_rules_for_year |
| GROUP-NOUPPER | 2 | 0x140a25a50, 0x143f6ba80 | 0xffffffffx18, 0x7fx1, 0x6x1, 0x2x1, 0x4x1, 0xex1 | - | Competition [%comp#1-long] has no upper division |
| PROMO-PLAYOFF-MATCH | 1 | 0x140910171 | 0xffffffffx3, 0x6x2, 0x7563636cx1, 0x4x1 | - | ..\..\code\comp\actual_comp.cpp / get_lower_division_playoff_teams_from_inactive_d / number of promotion places expected by upper div |
| INACTIVE-PLAYOFF | 1 | 0x14090f65a | 0x4x2 | - | ..\..\code\comp\actual_comp.cpp / check_for_lower_division_playoff_teams_fate_acti / playoff places in get_inactive_lower_division_te |
| INACTIVE-PROMO | 2 | 0x14090f505, 0x1411a107e | 0x4x2 | - | ..\..\code\comp\actual_comp.cpp / check_for_lower_division_playoff_teams_fate_acti / promoted places in get_inactive_lower_division_t |
| INACTIVE-LOWER | 2 | 0x14090f28d, 0x1425d69ef | 0xffffffffx2, 0x11x2, 0x4x1, 0xb044bd41x1 | - | ..\..\code\comp\actual_comp.cpp / check_for_lower_division_playoff_teams_fate_acti / lower division in get_inactive_lower_division_te |
| CUP-AWAYGOALS-1LEG | 2 | 0x140add34d, 0x142809674 | 0x4x3, 0x2x1, 0x4152x1, 0xcx1, 0x736c6373x1, 0x61736263x1, 0x62786869x1, 0x736c6374x1 | - | ..\..\code\comp\cup_stage.cpp / CUP_SETTINGS::validate_round - 1st leg match sho / CUP_SETTINGS::validate_round - cannot have away  / validate_round |
| CUP-DECIDER-1LEG | 2 | 0x140add34d, 0x1410e8ce1 | 0x4x2, 0x2x1, 0x4152x1 | - | ..\..\code\comp\cup_stage.cpp / CUP_SETTINGS::validate_round - 1st leg match sho / validate_round |
| CUP-BESTOF3 | 2 | 0x140add8d8, 0x1408f341c | 0xfffffffax7, 0x76cx5, 0x6x3, 0x4x2, 0xffx2, 0x1000000x2, 0xffffffffx2, 0x4152x1 | - | ..\..\code\comp\cup_stage.cpp / CUP_SETTINGS::validate_round - best of 3 games s / validate_round |
| CUP-2ND-LEG-DECIDER | 2 | 0x140317b17, 0x140b410c1 | 0x883d5088x1, 0x3243b70fx1, 0x4152x1, 0x3x1 | - | 2nd leg should have deciding match rule |
| CUP-NO-XMAS | 1 | 0x140beca64 | 0x5x1, 0x2x1, 0x4x1 | - | Cannot have date around Xmas / Invalid fixture date for nation |
| CUP-ALLOC | 1 | 0x140a8c892 | 0xffffffffx1 | - | unable to allocate teams to cup rounds |
| FIX-PLAN-CONFLICT | 1 | 0x140bd59fc | 0x67736670x1, 0x4x1 | - | ..\..\code\comp\group_stage.cpp / Cannot use fixture plan rules and a custom fixtu / import_settings |
| FIX-CUSTOM-NORAND | 1 | 0x140c8eedd | 0xffffffffx5, 0xffx5, 0x2x3, 0x4x2, 0x6d6e6d64x1, 0x68737070x1, 0xa3ex1, 0x67746d70x1 | - | ..\..\code\comp\league_stage.cpp / Could only get [%number#1] dates for [%comp#1-lo / Custom fixture plan set but league rule to not r / LEAGUE_STAGE::set_league_position_playoff() - in |
| FIX-DATE-ORDER | 1 | 0x140b46d1c | 0x4x1 | - | ..\..\code\comp\fixture_manager.cpp / get_fixture / sicomps::FIXTURE_MANAGER::get_fixture() - invali |
| FIX-DAY-OFFSET | 7 | 0x140b5d671, 0x140b5df01, 0x140f889e7, 0x140b75112, 0x140b72e9e, 0x140b747a9, 0x140b74d40 | 0xffffffffx23, 0xcx22, 0x2x21, 0xf4x19, 0xa3ex17, 0x1fx16, 0x673x13, 0x1dx11 | comp, enyr, styr | ..\..\code\comp\fixture_rules.cpp / FIXTURE_RULES::add_registration_date_range() - i / FIXTURE_RULES::add_squad_registration_date_range / FIXTURE_RULES::add_squad_selection_deadline_date |
| FIX-SUBLEAGUE-TABLE | 1 | 0x140c6710b | 0x3x12, 0xffffffffx4, 0xfex3, 0xcx3, 0x2x2, 0x9x2, 0x4x1 | - | There should be at least one sub league table in |
| SQUAD-11 | 1 | 0x140cc19bb | 0xffffffffx6, 0x62746d73x3, 0x696e666fx3, 0x70776274x3, 0x74776274x3, 0x74696363x3, 0x74797065x2, 0x74696362x2 | cash, comp, curr, enyr, info, styr, team, type, valu | Can't have over 11 players in this squad selecti |
| SQUAD-HOMEGROWN | 1 | 0x1400ac12c | 0xffffffffx2, 0x5x1, 0x4x1, 0x9x1 | - | ..\..\code\game_rule_group_manager.cpp / SQUAD_SELECTION_RULE / [%team#1] has homegrown type in squad selection  / adjusted values should be same size |
| SQUAD-INVALID-TYPE | 2 | 0x140d25cd3, 0x140d28cee | 0xffffffffx6, 0x4x1, 0x65787372x1, 0x2x1, 0x5452636ex1 | - | 
 /  ( /  ) / -  |
| SQUAD-NUM | 1 | 0x1414f4358 | 0x756e6964x2, 0x72656173x2, 0x7465616dx1, 0x73716e6dx1, 0x66726e6dx1, 0x73636e6dx1, 0x63x1, 0xffffffffx1 | team | FANS / Invalid squad number / LEGEND / No name set for legend squad number |
| RESERVE-SQUAD | 1 | 0x1408cee96 | 0x8x3, 0x4x2, 0x48000001x1, 0x6x1 | - | ..\..\code\rule_group_rules.cpp / _get_squad_selection_teams / get_squad_selection_teams / should not use domestic division squad selection |
| EDT-NO-DBCHANGES-WHILE-XML | 0 | - | - | - | - |
| EDT-NO-RULES-WHILE-XML | 2 | 0x14001d07c, 0x14030e901 | 0xffffffffx4, 0x4x1, 0x80000000x1, 0x5fe05ab5x1 | - | CONTAINER / Cannot edit these rules whilst an xml file is cu / HORIZONTAL_ADAPTIVE_CONTAINER / buttons/subtle/split/middle/button |
| EDT-SYMBOL | 1 | 0x14010504e | 0x5x1, 0xffffffffx1 | - | ERROR: found unregistered symbol '[%string#1]' i / format |
| EDT-DBC-ENCRYPTED | 1 | 0x140f57644 | 0x54444544x2, 0xffffffffx2, 0x49534c46x2, 0x1bx1 | - | Attempting to load a non-encrypted DBC from a fo |
| EDT-SAVE-FIRST | 2 | 0x140012f08, 0x1416e12d9 | 0x19x7, 0xffffffffx7, 0x3x3, 0x43526c61x2, 0x12x2, 0x4554736cx1, 0x45547374x1, 0x45547379x1 | AdHR, CRCm, CROt, CRSt, CRay, CRla, Cgcc, CtRq, Ctoa, Ctua, EDcc, EDdo, EDed, EDen, EDif, EDin, EDmf, Exdt, eosd, sosd | Save all unsaved files first before running stan / U20_WORLD_CUP_HELPER::setup_group_stage - too ma |
| EDT-NOTEST-NOLEAGUES | 3 | 0x14004701f, 0x140c74221, 0x1416d9edc | 0xffffffffx15, 0x2x3, 0x4x2, 0x186x2, 0x64x1, 0x2fdx1, 0xbcfx1, 0x5f4x1 | - |  (Specified start date of [%date#1]) / %s-%d / ..\..\code\comp_editor.cpp / COPA_AMERICA_HELPER::setup_group_stage() - no ho |
| EDT-TEST-NODB | 2 | 0x14009cf0c, 0x142276a5d | 0xffffffffx7, 0x1ffx4, 0x2x3, 0x4x2, 0x26259ffx1, 0x241c8b4cx1 | - |  (%d:%02d) /  quick matches played, average match time:  /  random matches played, average match time:  / ..\..\code\game_rule_group_manager.cpp |
| EDT-ARRAY-OOB | 1 | 0x14139ae8e | 0xffffffffx5, 0x20x2, 0x8x1, 0x60x1, 0x18x1, 0x7x1 | - | - |
| EDT-UNLICENSED-PICS | 2 | 0x140041366 | 0x20x2, 0x800x2, 0x4x2 | - | ..\..\code\comp_editor.cpp / ERROR: Found %d people with pictures who are fro / Found no people with pictures who are from unlic / check_player_pictures |
| EDT-NO-DB | 0 | - | - | - | - |

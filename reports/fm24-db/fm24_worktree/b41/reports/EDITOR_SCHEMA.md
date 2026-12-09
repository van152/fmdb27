# FM24 编辑器字段 Schema 提取报告

- 实体定义文件：32 个（format/database/）
- 规则组定义文件：79 个（format/rule group/）
- 枚举表：289 个
- 全局去重字段代码：3009 个
- 解析错误：0

## 实体字段统计

| 文件 | 顶层记录 | 字段数 |
|---|---|---|
| agent.xml | `agen` | 7 |
| agreement.xml | `agrm` | 8 |
| alternative names.xml | `alnm` | 1 |
| award.xml | `awar` | 38 |
| city.xml | `city` | 15 |
| club b team.xml | `c2tm` | 30 |
| club c team.xml | `c3tm` | 30 |
| club d team.xml | `c4tm` | 30 |
| club.xml | `club` | 433 |
| comp.xml | `comp` | 255 |
| continent.xml | `cont` | 16 |
| contract.xml | `CntF` | 9 |
| currency.xml | `curr` | 7 |
| derby.xml | `drbr` | 22 |
| description.xml | `dscr` | 6 |
| injury.xml | `inju` | 27 |
| journalist.xml | `jour` | 10 |
| language.xml | `lang` | 12 |
| local region.xml | `lcrg` | 11 |
| media source.xml | `mdso` | 22 |
| nation.xml | `nati` | 346 |
| non player.xml | `nnpl` | 129 |
| official.xml | `offc` | 16 |
| person name.xml | `prnm` | 9 |
| person.xml | `pers` | 271 |
| player.xml | `play` | 179 |
| region.xml | `regi` | 6 |
| stadium.xml | `stad` | 60 |
| stage name.xml | `stgn` | 8 |
| team kit.xml | `ktfl` | 12 |
| team.xml | `team` | 25 |
| weather.xml | `weat` | 94 |

## 规则组字段统计

| 文件 | 顶层记录 | 字段数 |
|---|---|---|
| add advanced feature\average points.xml | `AFav` | 0 |
| add advanced feature\fixture schedule across groups.xml | `AFgf` | 0 |
| add advanced feature\opening closing stage.xml | `AFoc` | 0 |
| add advanced feature\promotion playoffs.xml | `AFpp` | 0 |
| advanced\advanced rules.xml | `adva` | 0 |
| advanced\comp.xml | `acmp` | 2 |
| advanced\competitions.xml | `cmps` | 1 |
| advanced\conditional situational tests.xml | `nsts` | 9 |
| advanced\cont cup qual rules.xml | `cnqr` | 0 |
| advanced\continent.xml | `cntr` | 0 |
| advanced\cup fate actions.xml | `cpfa` | 45 |
| advanced\cup match.xml | `cpmt` | 7 |
| advanced\cup rankings.xml | `cprk` | 3 |
| advanced\cup round.xml | `cprn` | 18 |
| advanced\database test\broken stage rules.xml | `bStR` | 1 |
| advanced\database test\club test.xml | `cbts` | 30 |
| advanced\database test\comp rules.xml | `ctru` | 5 |
| advanced\database test\comp test.xml | `cpts` | 28 |
| advanced\database test\continent test.xml | `ctts` | 1 |
| advanced\database test\imported team rules.xml | `imTR` | 9 |
| advanced\database test\nation test.xml | `ntts` | 12 |
| advanced\database test\stadium test.xml | `stts` | 2 |
| advanced\database test\stage rules.xml | `stgr` | 1 |
| advanced\database test\test.xml | `cmpt` | 1 |
| advanced\default cup round.xml | `dfrn` | 10 |
| advanced\discipline rules.xml | `dcrl` | 12 |
| advanced\fixture dates.xml | `fxds` | 1 |
| advanced\fixture rules for year.xml | `fxry` | 5 |
| advanced\fixture rules.xml | `fxrl` | 32 |
| advanced\group data.xml | `grdt` | 7 |
| advanced\group.xml | `grou` | 13 |
| advanced\international.xml | `intr` | 2 |
| advanced\league optional.xml | `lgop` | 4 |
| advanced\league rankings.xml | `lgrl` | 4 |
| advanced\league rankings.xml | `fprl` | 3 |
| advanced\league schedule.xml | `lgsh` | 6 |
| advanced\league.xml | `leag` | 84 |
| advanced\nation.xml | `natn` | 15 |
| advanced\qualified teams.xml | `qlts` | 2 |
| advanced\ranking level info.xml | `rlvi` | 1 |
| advanced\required teams.xml | `rqtm` | 1 |
| advanced\reserves.xml | `rsrl` | 11 |
| advanced\stage teams with pool.xml | `stms` | 1 |
| advanced\stage teams.xml | `Stea` | 108 |
| advanced\stage.xml | `stag` | 25 |
| advanced\start date rule.xml | `stdr` | 10 |
| advanced\subsequent cup match.xml | `scmt` | 1 |
| advanced\transfer rules.xml | `trrl` | 47 |
| advanced\versus rules.xml | `vrsr` | 2 |
| basic child comp.xml | `bscc` | 0 |
| basic continent rules.xml | `bcnr` | 1 |
| basic continental cup.xml | `bctc` | 1 |
| basic cup settings.xml | `bscp` | 1 |
| basic discipline rules.xml | `bscr` | 1 |
| basic international cup.xml | `binc` | 2 |
| basic international rules.xml | `binr` | 1 |
| basic international stage.xml | `bist` | 20 |
| basic league dates.xml | `bsld` | 8 |
| basic league fixture rules.xml | `blfr` | 4 |
| basic league fixtures.xml | `blfx` | 3 |
| basic league format.xml | `bslf` | 24 |
| basic league other rules.xml | `blor` | 1 |
| basic league playoffs.xml | `blpl` | 6 |
| basic league prize money.xml | `bslp` | 0 |
| basic league settings.xml | `bslg` | 1 |
| basic league stage fixtures.xml | `bsfx` | 8 |
| basic nation rules.xml | `bscn` | 3 |
| basic other continental cup.xml | `bocc` | 1 |
| basic reserve cup settings.xml | `brcp` | 1 |
| basic reserve rules.xml | `bsrl` | 16 |
| basic stage.xml | `csst` | 31 |
| basic versus cup.xml | `bvsc` | 1 |
| basic versus rules.xml | `bvsr` | 0 |
| contract rules.xml | `ctrl` | 1 |
| drafts.xml | `draf` | 1 |
| enums.xml | `tvts` | 0 |
| enums.xml | `drty` | 0 |
| enums.xml | `psty` | 0 |
| enums.xml | `rtif` | 0 |
| enums.xml | `ExFt` | 0 |
| enums.xml | `LxEd` | 0 |
| enums.xml | `LxTs` | 0 |
| enums.xml | `SrSt` | 0 |
| enums.xml | `SeMe` | 0 |
| enums.xml | `SeMd` | 0 |
| enums.xml | `pdrs` | 0 |
| enums.xml | `prio` | 0 |
| enums.xml | `cdes` | 0 |
| enums.xml | `dbts` | 0 |
| enums.xml | `ubnt` | 0 |
| enums.xml | `ctty` | 0 |
| enums.xml | `msst` | 0 |
| enums.xml | `mdjz` | 0 |
| enums.xml | `mdbj` | 0 |
| enums.xml | `mdnj` | 0 |
| enums.xml | `mdjc` | 0 |
| enums.xml | `mj+c` | 0 |
| enums.xml | `crrp` | 0 |
| enums.xml | `ftjn` | 0 |
| enums.xml | `jbrl` | 0 |
| enums.xml | `jobp` | 0 |
| enums.xml | `CPco` | 0 |
| enums.xml | `CPso` | 0 |
| enums.xml | `jobc` | 0 |
| enums.xml | `rsty` | 0 |
| enums.xml | `EDti` | 0 |
| enums.xml | `EDra` | 0 |
| enums.xml | `lfta` | 0 |
| enums.xml | `lgft` | 0 |
| enums.xml | `ethn` | 0 |
| enums.xml | `strl` | 0 |
| enums.xml | `StTy` | 0 |
| enums.xml | `nstr` | 0 |
| enums.xml | `sffr` | 0 |
| enums.xml | `Dflg` | 0 |
| enums.xml | `gmvs` | 0 |
| enums.xml | `stfl` | 0 |
| enums.xml | `stfc` | 0 |
| enums.xml | `smtr` | 0 |
| enums.xml | `mtrl` | 0 |
| enums.xml | `srrl` | 0 |
| enums.xml | `uoct` | 0 |
| enums.xml | `bnsc` | 0 |
| enums.xml | `wpdd` | 0 |
| enums.xml | `bwpt` | 0 |
| enums.xml | `DcSq` | 0 |
| enums.xml | `ftex` | 0 |
| enums.xml | `wpdt` | 0 |
| enums.xml | `wpnp` | 0 |
| enums.xml | `btvt` | 0 |
| enums.xml | `spcd` | 0 |
| enums.xml | `tvmt` | 0 |
| enums.xml | `cmty` | 0 |
| enums.xml | `cdbt` | 0 |
| enums.xml | `sfar` | 0 |
| enums.xml | `lgpl` | 0 |
| enums.xml | `mtsl` | 0 |
| enums.xml | `ssqs` | 0 |
| enums.xml | `cdss` | 0 |
| enums.xml | `sqsl` | 0 |
| enums.xml | `MMSQ` | 0 |
| enums.xml | `ssfl` | 0 |
| enums.xml | `ssel` | 0 |
| enums.xml | `SSEL` | 0 |
| enums.xml | `tmty` | 0 |
| enums.xml | `htty` | 0 |
| enums.xml | `rstm` | 0 |
| enums.xml | `CAfT` | 0 |
| enums.xml | `Rsty` | 0 |
| enums.xml | `VART` | 0 |
| enums.xml | `VARH` | 0 |
| enums.xml | `drls` | 0 |
| enums.xml | `srls` | 0 |
| enums.xml | `ctst` | 0 |
| enums.xml | `cnst` | 0 |
| enums.xml | `posm` | 0 |
| enums.xml | `cfpr` | 0 |
| enums.xml | `twen` | 0 |
| enums.xml | `rstt` | 0 |
| enums.xml | `AmbC` | 0 |
| enums.xml | `AmbE` | 0 |
| enums.xml | `hgty` | 0 |
| enums.xml | `CAmE` | 0 |
| enums.xml | `ifdt` | 0 |
| enums.xml | `ahlp` | 0 |
| loan rules.xml | `lrrl` | 1 |
| qualification system.xml | `qusy` | 2 |
| squad selection rules.xml | `sqsr` | 1 |
| work permit rules.xml | `wprl` | 5 |

## 枚举表

| 代码 | 值数量 | 示例 |
|---|---|---|
| `AWap` | 4 | 0=Not Set; 1=Never; 2=Rarely |
| `AWbr` | 9 | 0=Not Set; 1=Foreign Based Nationals; 2=Domestic Based |
| `AWdr` | 8 | 0=Invalid; 1=Of The Week; 2=Of The Month |
| `AWnp` | 4 | 0=Not Set; 1=1st To 3rd Place; 2=1st Place Only |
| `AWpo` | 11 | 0=Not Set; 1=Goalkeeper; 2=Sweeper |
| `AWrb` | 4 | 0=Not Set; 1=Football Association; 2=Media |
| `AWrt` | 8 | 0=Not Set; 1=Player; 2=Non Player |
| `AWsc` | 8 | 1=No Voting; 2=Competition Club Manager; 3=Nation Club Manager |
| `AWsr` | 5 | 0=Any Side; 1=Left Side; 2=Right Side |
| `AWss` | 8 | 0=Not Set; 1=Domestic League; 2=Domestic Cup |
| `AWty` | 20 | -1=Ignore; 0=Not Set; 1=Club |
| `AWvf` | 4 | 0=Not Set; 1=One Vote Each; 2=3 Votes Weighted |
| `AmbC` | 10 | 0=Poor; 1000=Below Average; 2000=Average |
| `AmbE` | 52 | 1=Win Competition; 2=Qualify For Competition; 3=Gain Promotion |
| `Ascp` | 4 | 0=National; 1=Regional; 2=Continental |
| `CAfT` | 14 | 1=Normal Affiliated Club; 2=Sub Team; 3=Feeder Team |
| `CAmE` | 14 | 60=Become Most Reputable In Nation; 61=Become Most Reputable In Continent; 62=Become the most reputable team in the world |
| `CPco` | 6 | 1=Wants to be a; 2=Doesn't want to be a; 3=Has Knowledge Of |
| `CPso` | 2 | 1=Club; 2=International |
| `CRSt` | 2 | 1=; 0= |
| `CScP` | 13 | 1=None; 2=Own Division - Senior; 3=Own Division - All |
| `CTty` | 12 | 0=Not set; 1=Silver Plate; 4=National Cup [%number#1] |
| `Cepr` | 5 | 2=Promise new manager; 4=Promise new players; 8=Promise more money |
| `Chsd` | 5 | 0=None; 1=Foreground; 2=Background |
| `Chti` | 4 | 1=Chairperson; 2=President; 3=General Manager |
| `Cinh` | 16 | 0=Not Set; 1=0 - 1000; 2=1001 - 2500 |
| `Cown` | 8 | 1=Limited Liability Company; 2=Public Limited Company; 3=Member-Owned (Elections/Ltd) |
| `Cpfa` | 6 | 1=Undergoing Takeover; 2=Bankrupt; 4=Global Transfer Ban |
| `Cprs` | 5 | 1=Professional; 2=Semi Professional; 3=Amateur |
| `DBvw` | 4 | 0=; 1=; 2= |
| `DcSq` | 43 | 2_3_4=2, 3, 4, etc; 2_4_6=2, 4, 6, etc; 2_4_5_6=2, 4, 5, 6, etc. |
| `Dflg` | 6 | dont_use_date=Don't Use Date; cwc=Use Date When Club Is Involved In Club World Championship Only; dont_use_dec_world_cup=Don't Use Date For December World Cup Years |
| `EDra` | 3 | 3-Rolling=3-Rolling; 5-Rolling=5-Rolling; 10-Rolling=10-Rolling |
| `EDti` | 7 | No_Autosave=Off; Daily=Daily; Weekly=Weekly |
| `EDvb` | 2 | 1=Order; 0=Record |
| `ETat` | 7 | OFF=No Autosave; Daily=Daily; Weekly=Weekly |
| `ETnr` | 3 | 3-Rolling=3-Rolling; 5-Rolling=5-Rolling; 10-Rolling=10-Rolling |
| `ETtf` | 3 | 0=; 1=; 2= |
| `ExFt` | 5 | None=C; None=; None= |
| `Iagr` | 2 | 2=Any; 1=Over 28 |
| `Icau` | 14 | 0=Invalid; 1=Impact With Player; 2=Fall Impact |
| `Icms` | 3 | 1=Any; 2=Summer; 3=Winter |
| `Jsow` | 4 | 0=Sensationalist; 1=Factual; 2=Bland |
| `Lfam` | 109 | 1=; 2=; 3= |
| `Lgro` | 22 | 1=Albanian[comment: language group type]; 2=Armenian[comment: language group type]; 3=Atlantic_congo[comment: language group type] |
| `Lsub` | 24 | 1=Armenian[comment: language subgroup type]; 2=Atlantic[comment: language subgroup type]; 3=Attic[comment: language subgroup type] |
| `LxEd` | 18 | 1_month=1 Month; 2_months=2 Months; 3_months=3 Months |
| `LxTs` | 14 | 1_month=1 Month; 2_months=2 Months; 3_months=3 Months |
| `MMSQ` | 10 | under_24_players_in_match_squad=U24 Players In Match Squad; under_23_players_in_match_squad=U23 Players In Match Squad; under_22_players_in_match_squad=U22 Players In Match Squad |
| `Mper` | 15 | 1=Anytime; 2=Weekday Morning; 3=Sunday |
| `Mscp` | 7 | 1=Club; 2=Local; 3=Regional |
| `Msty` | 7 | 0=Not Set; 1=Tabloid; 2=Broadsheet |
| `Mtyp` | 12 | 0=Not Set; 1=Newspaper; 2=Magazine |
| `Ngct` | 2 | 1=Continuous; 2=Accumulative |
| `Ngim` | 5 | 0=Not Set; 1=Very Important; 2=Important |
| `Npcs` | 10 | 0=Not Set; 1=General; 2=Goalkeeping |
| `Nsod` | 4 | 0=Not Set; 1=Developed State; 2=Developing State |
| `PLAT` | 4 | 0=Winner; 1=Reach Stage; 3=Promotion |
| `PLfl` | 2 | 512=; 1024= |
| `PLgn` | 2 | male=Male; female=Female |
| `PNty` | 3 | 0=; 1=; 2= |
| `PPAR` | 19 | -10=; -95=; -9= |
| `PPty` | 2 | 1=Transfer; 3=Loan |
| `PUnI` | 57 | 100=Providing Financial Resources; 101=Public Spokesperson; 102=Building the Club's Vision |
| `PUnT` | 17 | 38=All; 0=First Team; 1=Reserves |
| `Pces` | 14 | 1=Full Time; 0=Part Time; 2=Amateur |
| `Pfq0` | 5 | 0=Not set; 1=None; 2=Rivals Games |
| `Pfq1` | 5 | 0=Not set; 1=None; 2=Rivals Games |
| `Pfq2` | 5 | 0=Not set; 1=None; 2=Rivals Games |
| `Pfq3` | 5 | 0=Not set; 1=None; 2=Rivals Games |
| `Pfq4` | 5 | 0=Not set; 1=None; 2=Rivals Games |
| `Pfq5` | 5 | 0=Not set; 1=None; 2=Rivals Games |
| `Phcl` | 19 | 0=Unknown; 1=Blond(e) [%number#1]; 7=Blond(e) [%number#1] |
| `Phln` | 6 | 5=Unknown; 4=Bald; 0=Fuzz |
| `Pife` | 2 | false=Male; true=Female |
| `Plcp` | 8 | 0=Not Set; 1=Right; 2=Left |
| `PnrI` | 12 | 0=No info; 85=Born In Nation; 84=Relative Born In Nation |
| `Pnts` | 2 | 1=Completed; 2=Ineligible |
| `Pskt` | 21 | -1=Unknown; 0=Skin Tone 1; 1=Skin Tone 2 |
| `Rsty` | 18 | 16=2 Team; 17=3 Team; 14=Amateur Team |
| `SPDm` | 4 | zonal=Zonal; balanced=Balanced; tight=Tight |
| `SPaf` | 4 | near_post=Near Post; central=Central; far_post=Far Post |
| `SPan` | 4 | defend_transition=Defend Transition; balanced=Balanced; attack_the_box=Attack the Box |
| `SPdn` | 4 | defend_the_box=Defend the Box; balanced=Balanced; counter_attack=Counter Attack |
| `SPdt` | 3 | inswinging=Inswinging; outswinging=Outswinging; not_set=Not Set |
| `SPpd` | 4 | neither_post=Neither Post; near_post=Near Post; both_posts=Both Posts |
| `SSEL` | 4 | None=Players Always Eligible; None=Players Ineligible; None=Players Cup-Tied |
| `Scns` | 5 | 1=Very Good; 2=Good; 3=Average |
| `Sdtr` | 3 | 1=Slow; 2=Medium; 3=Fast |
| `SeMd` | 12 | same_seeding=All teams get the same seeding; incremental_seeding=Teams get incremental seeding values starting from the seeding value; decremental_seeding=Teams get decremental seeding values starting from the seeding value |
| `SeMe` | 11 | same_seeding=All teams get the same seeding; incremental_seeding=Teams get incremental seeding values starting from the seeding value; decremental_seeding=Teams get decremental seeding values starting from the seeding value |
| `Senv` | 5 | 0=Not Set; 1=Basic; 2=Standard |
| `Soty` | 5 | 1=Club; 2=Council; 3=Private |
| `Spty` | 8 | 1=Grass; 2=Synthetic (New Type - Soft); 3=Synthetic (Old Type - Hard) |
| `SrSt` | 15 | desc_reputation=Reputation (descending); asc_last_position=Last Position (ascending); asc_other_last_position=Last Position In Other Division (ascending) |
| `Sste` | 5 | 1=Very Good; 2=Good; 3=Average |
| `StFl` | 25 | 1=; 2=; 4= |
| `StTy` | 37 | get_division_teams=Get All Teams From Division; get_best_division_teams=Get Best Teams From Division; get_random_division_teams=Get Random Teams From Division |
| `Styp` | 4 | 1=Stadium Move; 3=Training Ground Move; 4=Youth Ground Move |
| `TRdb` | 20 | 0=; 1=; 2= |
| `VARH` | 6 | 1=Referee Review; 2=Remote Review; 3=Referee And/Or Remote Review |
| `VART` | 5 | 1=Referee Review; 2=Remote Review; 3=Referee And/Or Remote Review |
| `actual_comp_flags` | 18 | can_play_on_xmas=Can Play On Xmas Day; show_cont_cup_seedings=Show Continental Cup Seedings; show_coefficients=Show Coefficients |
| `affl` | 4 | 1=Never; 2=Rarely; 3=Sometimes |
| `ahlp` | 7 | None=World; None=Africa; None=Asia |
| `apply_to_savegame` | 8 | replace_rules_with_same_filename=; replace_rules_with_same_filename_and_update_current_year_rules=; replace_rules_with_same_filename_and_update_current_year_rules_if_comp_finished= |
| `away_last_cup_tie_team_index` | 2 | winner=Winning Team; loser=Losing Team |
| `b_club_types` | 3 | create_b_clubs=B Clubs; create_II_clubs=II Clubs; create_2_clubs=2 Clubs |
| `ban_duration` | 4 | ongoing=Ongoing until next calculation is below specified limit; ongoing_monthly=Ongoing until next monthly calculation is below specified limit; 1_season=1 season |
| `bnsc` | 6 | all_comps_in_nation=All Competitions In Nation; leagues=Domestic Leagues; cups=Domestic Cups |
| `bost` | 3 | 0=Same As Front; 1=Square For Number; 2=Plain |
| `btvt` | 4 | shared=Shared Around; big=Big Matches; minor=Minor Matches |
| `bwpt` | 4 | %_of_int_apps_in_last_16=Percentage Of Int. Appearances In Last 16 Matches; weekly_wage=Weekly Wage; potential_ability=Potential Ability |
| `cate` | 6 | 0=All; 1=Main Stages; 2=Later Stages |
| `cbrl` | 4 | 0=Winner; 1=Reach Stage; 3=Promotion |
| `cdbt` | 39 | 0=Domestic Top Division; 1=Domestic Division; 2=Domestic Main Cup |
| `cdes` | 3 | small=Small Environment; medium=Medium Environment; large=Large Environment |
| `cdss` | 48 | senior_internationals=Senior Internationals; discovery_players_in_squad=Discovery Players In Squad; non_eec_players_in_squad=Non-EU Players In Squad |
| `cfpr` | 7 | 1=Player; 2=Manager; 3=Backroom Staff |
| `check_clashes` | 8 | none=None; all=All; domestic_and_continental_cups=All Except Internationals |
| `clfr` | 7 | 0=Yes; 1=Missing Club; 2=Extinct Club |
| `club_type` | 4 | any_club=Any Club; club_from_same_nation=Domestic Based Club; club_from_foreign_nation=Foreign-Based Club |
| `cmty` | 51 | division=Domestic Division; main_cup=Domestic Main Cup; league_cup=Domestic League Cup |
| `cnst` | 6 | 1=Full Time; 0=Part Time; 2=Amateur |
| `compare_type` | 2 | more_than=More Than; less_than=Less Than |
| `competition` | 4 | 309680=; 41004312=; 41042740= |
| `condition` | 2 | inside_city=Inside City; outside_city=Outside City |
| `contract_durations_players_effected_type` | 6 | all_players=All Players; players_under_specified_age=Players Under Specified Age; non_eec_players=Non-EU Players |
| `contract_expiry_type` | 3 | expired_agreement_needed=Expired Contract Requires Agreement; expired_committee_decides_fee=Committee Decides Fee For Expired Contracts; expired_agreement_needed_but_committee_can_be_forced=Committee Decides Fee If No Agreement Reached |
| `contract_renewal_period_for_youth` | 2 | last_sat_in_may_or_7_days_after_last_game=Last Sat In May or 7 Days After Last Game; third_sat_in_may_or_4_days_after_last_game=Third Sat In May or 4 Days After Last Game |
| `ctst` | 6 | 1=Key Player; 2=First Team; 3=Rotation |
| `ctty` | 14 | 1=Full Time; 0=Part Time; 2=Amateur |
| `cup_tie_team` | 2 | winner=Winning Team; loser=Losing Team |
| `date_flags` | 2 | cancel_competition=Cancel Competition This Year; no_replays=No Replays |
| `dbrt` | 20 | 0=Not Set; 1=Won after normal time; 2=Won after extra time |
| `dbts` | 20 | 0=Award; 1=Person; 2=City |
| `deadline_date_flags` | 17 | initialise_all_players=Initialise All Players; applies_to_whole_squad=Applies To Whole Squad; non_selected_players_are_waived=Non-Selected Players Are Waived |
| `decision_date` | 7 | next_day=Next Day; next_week=Next Week; next_tuesday=Next Tuesday |
| `desc` | 60 | 2=Sweeper; 45=Commanding Goalkeeper; 46=Erratic Goalkeeper |
| `description_id` | 1 | sco_cautions_cup_rule_id=Scottish Cautions Cup Rule |
| `draft_allocation_type` | 7 | superdraft=Superdraft; expansion=Expansion Draft; march_waiver_draft=March Waiver Draft |
| `drls` | 47 | lower_division_team_at_home=Lower division team plays at home; higher_division_team_at_home=Higher division team plays at home; seeded_draw=Seeded draw |
| `drty` | 11 | 0=Superdraft; 1=Supplemental; 5=Waived |
| `embargo_duration` | 4 | ongoing=Ongoing until next calculation is below specified limit; ongoing_monthly=Ongoing until next monthly calculation is below specified limit; 1_season=1 season |
| `ethn` | 12 | -1=Unknown; 0=Northern European; 1=Mediterranean/Hispanic |
| `expenditure` | 20 | player_wages=Player wages; bonuses=Bonuses; loyalty_bonuses=Loyalty bonuses |
| `expiry_dates` | 3 | end_of_season=End Of Season; 18_months=[%number#1] Months; 22_months=[%number#1] Months |
| `fate` | 6 | promotion=Promotion; qualification=Qualification; top_playoff=Top Playoff |
| `file_type` | 13 | comp=Competition; comps=Multiple Competitions; parent_comp=Parent Competition |
| `fixture_order` | 10 | random=Slightly Random (e.g. 1, 2, 3, 1, 3, 2); very_random=Random (e.g. 1, 2, 3, 3, 1, 2); straight=Straight (e.g. 1, 2, 3, 1, 2, 3) |
| `fixture_plan` | 27 | mls_games_against_six_non_conference_teams=MLS Games Against Six Non-Conference Teams; mls_games_against_five_non_conference_teams=MLS Games Against Five Non-Conference Teams; mls_games_against_four_non_conference_teams=MLS Games Against Four Non-Conference Teams |
| `format` | 3 | cup=Knockout Rounds; grcp=Group Stage then Knockout Rounds; cust=Custom |
| `ftex` | 11 | cont_cup_qualifiers=Continental Cup Qualifiers; host_nation_of_finals=Host Nation Of Finals; host_nation_of_finals_dont_reallocate=Host Nation Of Finals (Don't Reallocate Place) |
| `ftjn` | 32 | 157=Owner; 1=Chairperson; 2=Managing Director |
| `ftrs` | 7 | 0=0 - From League Stage; 1=1 - Set League Fate; 2=2 - Average Points |
| `gate_money_pooled` | 2 | stage=For This Stage; comp=For Whole Competition |
| `gmvs` | 6 | fm_and_fmc=FM / FMT; fmh=FMH; fmc=FMT |
| `group_name_type` | 9 | letters=Letters; numbers=Numbers; conferences=Conferences (used for MLS) |
| `group_rules` | 27 | european_cup_phase_1=European Cup Phase 1 Style; european_cup_phase_2=European Cup Phase 2 Style; use_seedings=Seeded Group Draw |
| `group_stage_fixture_plan` | 27 | mls_games_against_six_non_conference_teams=MLS Games Against Six Non-Conference Teams; mls_games_against_five_non_conference_teams=MLS Games Against Five Non-Conference Teams; mls_games_against_four_non_conference_teams=MLS Games Against Four Non-Conference Teams |
| `heig` | 3 | 2=Medium; 1=Small; 3=Tall |
| `hgty` | 9 | 1=3 Years Between 15 and 21; 2=3 Years Before 21; 3=3 Years Between 0 and 23 |
| `home_last_cup_tie_team_index` | 2 | winner=Winning Team; loser=Losing Team |
| `hsfl` | 3 | 4=Part Exchange; 8=Draft Allocations; 16=International Slots |
| `htty` | 7 | no_fallback=No Fall-back; next_higher_team=Next Higher Team; next_lower_team=Next Lower Team |
| `icla` | 12 | -3=Any; 12=Internal injury; 11=Foot injury |
| `icom` | 2 | 1=In; 0=Out |
| `id` | 1 | get_division_teams=Get All Teams From Division |
| `ifdt` | 8 | all_matches=All Matches; all_domestic_matches=All Domestic Matches; all_competitive_domestic_matches=All Competitive Domestic Matches |
| `inSr` | 6 | 0=Invalid; 1=Potentially Career Threatening; 2=Serious Injury |
| `inactive_comp_history_flags` | 4 | 2nd_team_is_playoff_winner=2nd team is playoff winner; 3rd_team_is_playoff_winner=3rd team is playoff winner; 4th_team_is_playoff_winner=4th team is playoff winner |
| `income` | 15 | gate_receipts=Gate receipts; season_tickets=Season tickets; tv_revenue=TV revenue |
| `indx` | 8 | 0=Top; 1=Top Right; 2=Right |
| `info` | 13 | -2=Undisc.; -3=Nom. Fee; -5=Superdraft |
| `info_1` | 4 | pick_manager=Pick Manager For Team; pick_players_using_stats=Pick Players Using Competition Stats; manager_picks_subs_only=Manager Picks Subs Only |
| `info_2` | 4 | domestic_average_rating=Domestic Average Rating; use_current_ability=Use Current Ability; use_potential=Use Potential Ability |
| `info_3` | 1 | pick_trial_players_from_team_based_nation=Pick Trial Players from Team-Based Nation |
| `iscl` | 46 | -3=Any; 1=Brain injury; 2=Head injury |
| `jbrl` | 18 | 0=Manager; 1=Assistant Manager; 2=Coach |
| `jobc` | 31 | 0=Unknown; 4=Chairperson; 66=Owner |
| `jobp` | 11 | 1=Player; 16=Manager; 20=Assistant Manager |
| `ktpr` | 5 | 1=Shirt; 2=Icon; 3=Text |
| `league_fate_priority` | 6 | pro_top_rel_bottom=Promotion > Top Playoff > Relegated > Bottom Playoff; pro_rel_top_bottom=Promotion > Relegation > Top Playoff > Bottom Playoff; pro_rel_bottom_top=Promotion > Relegation > Bottom Playoff > Top Playoff |
| `league_rules` | 28 | no_promotion_for_b_teams=B/Reserve Teams cannot be promoted; no_promotion_for_c_teams=C/Reserve Teams cannot be promoted; top_playoff_for_period_winners=Playoff places are awarded from a Periods group stage |
| `lfta` | 9 | champions=Champions; do_not_rank=Do Not Rank; promoted=Promoted |
| `lgft` | 9 | champions=Champions; do_not_rank=Do Not Rank; promoted=Promoted |
| `lgpl` | 6 | promotion=Promotion; qualification=Qualification; top_playoff=Top Playoff |
| `loan_players_can_be_recalled` | 4 | always=Loan players are always allowed to be recalled; default_on=Loan players are often allowed to be recalled; default_off=Loan players are rarely allowed to be recalled |
| `loan_players_can_have_loans_terminated` | 4 | always=Loan players are always allowed to have their contracts terminated; default_on=Loan players are often allowed to have their contracts terminated; default_off=Loan players are rarely allowed to have their contracts terminated |
| `loan_players_can_play_against_own_club` | 4 | always=Players are always allowed to play against their own club; default_on=Players are often allowed to play against their own club; default_off=Players are rarely allowed to play against their own club |
| `loan_players_can_play_against_own_club_b_team` | 4 | always=Players are always allowed to play against their parent club's B team; default_on=Players are often allowed to play against their parent club's B team; default_off=Players are rarely allowed to play against their parent club's B team |
| `loan_players_can_play_for_main_club_cup_matches` | 4 | always=Players are always allowed to play for their parent club in cup matches; default_on=Players are often allowed to play for their parent club in cup matches; default_off=Players are rarely allowed to play for their parent club in cup matches |
| `loan_players_can_play_for_main_club_reserve_team` | 4 | always=Players are always allowed to play for their parent club's reserve team; default_on=Players are often allowed to play for their parent club's reserve team; default_off=Players are rarely allowed to play for their parent club's reserve team |
| `loan_players_can_play_in_cup_matches` | 4 | always=Players are always allowed to play in the cup; default_on=Players are often allowed to play in the cup; default_off=Players are rarely allowed to play in the cup |
| `ltrs` | 20 | no_promotion=; relegation_could_be_forced=; relegation_forced_because_main_team_relegated= |
| `match_day_rule` | 5 | use_match_day=Use Specified Match Day; day_before=Day Before Main Team Match; day_after=Day After Main Team Match |
| `minimum_stadium_condition` | 5 | very_good=Very Good; good=Good; average=Average |
| `msst` | 14 | 0=Not Set; 26=First Team; 23=Reserve Team |
| `mtrl` | 15 | extra_time=Extra Time; pen=Penalties; abba_pen_format=A-B-B-A Penalty Format |
| `mtsl` | 2 | None=Match Squad Rules; None=Playing 11 Rules |
| `news_type` | 5 | competition_squad=Competition Squad; season_roster=Season Roster; players_eligible_for_first_team_only=Players Eligible For First Team Only |
| `next_stage_flags` | 2 | dont_check_stage_name=Don't Check For Matching Stage Name; non_promoted_teams_can_play_in_playoff=Non-Promoted Teams Can Play In Playoff |
| `nstr` | 36 | home=Home; national=National; u21_national=U21 National |
| `ntin` | 11 | 0=No info; 85=Born In Nation; 84=Relative Born In Nation |
| `pdrs` | 8 | 1=Match Fixing; 2=Crowd Disorder; 5=Fielding Ineligible Player |
| `period` | 7 | month_to_month=Month to month; season=1 season; 2_seasons=2 seasons |
| `plac` | 12 | 1=Winner; 2=Runner-Up; 3=Third Place |
| `player_type` | 1 | checkatrade=[%comp#1-long] Rule |
| `playoff_flags` | 1 | teams_with_fewer_goals_play_at_home=Team With Fewer Goals Plays At Home First |
| `posm` | 15 | 1=Goalkeeper; 2=Sweeper; 4=Defender Right |
| `ppty` | 5 | 1=All; 2=Foreigners; 3=Players |
| `prec` | 10 | 0=Dry; 1=Wet; 2=Drizzle |
| `prio` | 10 | friendly=Friendly; league_low=Domestic League - Low; national_cup_low=Domestic Cup - Low |
| `proe` | 4 | 2=Fluent; 3=Good; 4=Basic |
| `professional_status` | 3 | professional=Professional; semi_pro=Semi Professional; amateur=Amateur |
| `psty` | 7 | 2=Player; 1=Non Player; 3=Player / Non Player |
| `pyiv` | 3 | 1=Monthly; 6=6 Monthly; 12=12 Monthly |
| `pzty` | 19 | 0=Initial TV Money; 1=Match Win; 2=Match Draw |
| `qualification` | 3 | winner_qualifies_only=Only winner qualifies; runner_up_can_qualify=Runner-up can qualify; no_team_qualifies=No team qualifies |
| `qualified_type` | 8 | hidden=Hidden; host_nation=Host Nation; past_winner=Past Winner |
| `ranked_team_info` | 14 | league_position=League Position; cup_winner=Cup Winner; cup_runner_up=Cup Runners-Up |
| `rati` | 5 | -1=None; -2=Limited; 6=High profile only |
| `red_card_rule` | 11 | x_match_per_red_card=Fixed Number Games Per Red Card; 3_match_after_3_red_cards=3 Game Ban Per Red Card After 3 Reds; 2_match_after_3_red_cards=2 Game Ban Per Red Card After 3 Reds |
| `relegation_type` | 2 | 1_division=1 division; 2_division=2 divisions |
| `reserve_league_flags` | 2 | pick_teams_using_youth_setup=Pick Teams Using Youth Setup Ratings; check_end_date_against_first_teams=Limit End Date To Main Team Division End Date |
| `reserve_leagues` | 3 | shadow=Use main team divisions; regional=Use regional divisions; custom=Custom divisions/cups |
| `reserve_team_type` | 1 | first_youth_team_disabled=Disabled until needed |
| `reserve_teams` | 15 | create_reserves=Reserves; create_b_teams=B Teams; create_u23s=U23s |
| `rrea` | 3 | 1=Local; 2=Competitive; 3=Historic |
| `rsnr` | 4 | 1=Posthumous; 2=Legend; 3=Fans |
| `rstm` | 16 | 16=2 Team; 17=3 Team; 14=Amateur Team |
| `rstt` | 4 | first_youth_team=First Youth Team; second_youth_team=Second Youth Team; first_youth_team_disabled=First Youth Team (disabled until needed) |
| `rsty` | 7 | reserves=Reserves; u23=U23s; u21=U21s |
| `rtif` | 21 | 0=; 1=; 2= |
| `sanction_condition` | 5 | if_promoted=If promoted; if_same_division=If stay in same division; if_relegated=If relegated |
| `sckn` | 4 | 0=None; 6=Partial; 12=Good |
| `seed_type` | 2 | higher_seeded=Higher Seeded Team; lower_seeded=Lower Seeded Team |
| `seeding_method` | 2 | 0=Seeded By Division Reputation; 1=Random Teams |
| `send_news` | 1 | chosen=Chosen To Play In Competition |
| `sequence` | 32 | 2_3_4=2, 3, 4, etc; 2_4_6=2, 4, 6, etc; 3_4_5_6_7=3, 4, 5, 6, etc |
| `sfar` | 10 | send_teams_to_cont_cup_seedings=Send teams to continental cup seedings; add_history_record=Add History Record; process_league_finshed_into_records=Process Finished League into Records |
| `sffr` | 3 | home=Home; neutral=Neutral; stadium_0=Stadium 0 |
| `side` | 4 | 0=Not Set; 1=Left; 2=Right |
| `smtr` | 6 | extra_time=Extra Time; pen=Penalties; abba_pen_format=A-B-B-A Penalty Format |
| `sort_rules` | 2 | capacity=Capacity; random=Random |
| `sort_teams` | 4 | seeding=Seeding (ascending); desc_seeding=Seeding (descending); matches_this_round=Matches In This Round |
| `sour` | 15 | 2=Chairperson; 3=CVA; 1=Bank |
| `spcd` | 36 | easter_saturday=Easter Saturday; easter_sunday=Easter Sunday; easter_monday=Easter Monday |
| `sqsl` | 7 | None=Match Squad Rules; None=Playing 11 Rules; None=Starting 11 Rules |
| `squad_number_rules_flag` | 5 | allow_any_numbers=Allow any squad numbers; b_teams_use_1_to_11_numbers=B teams use 1-11 numbers; players_on_month_to_month_contracts_cannot_be_registered=Players On Month To Month Contracts Cannot Be Registered |
| `squad_reward_rules` | 5 | 7483354=Belarusian Highest League; 7860000=Israeli Foreign Registration Bonus; 129558=Polish League |
| `squad_selection_rules` | 3 | over_21_domestic_players_including_hk_macau_taipei_in_season=Over-21 Domestic Players In Season (Including [%nation#1-nationality], [%nation#2-nationality] and [%nation#3-nationality]); foreign_players_registered_per_season=Foreign Players In Season; foreign_players_except_hk_macau_taipei_in_season=Foreign Players In Season (Except [%nation#1-nationality], [%nation#2-nationality] and [%nation#3-nationality]) |
| `squad_selection_value` | 37 | domestic_division=Domestic Division; domestic_other_division=Domestic Other Division; domestic_cup=Domestic Cup [%number#1] |
| `srls` | 7 | best_of_3=Best Of 3 Games, 2 Wins Needed; brazilian_best_of_3=Best Of 3 Games, 6 Points Needed (3 pts for win, 1 for draw); only_play_if_rankings_differ=Only Play Cup Tie If Winner and Loser Rankings Differ (used in Dutch top flight) |
| `srrl` | 43 | goal_difference=Goal Difference; goal_difference_own_match=Goal Difference (For Matches Between Teams On Same Points); goal_difference_home=Goal Difference In Home Matches |
| `ssel` | 4 | None=Players Always Eligible; None=Players Ineligible; None=Players Cup-Tied |
| `ssfl` | 42 | do_not_send_news_on_start_day=Do not send news on start day; do_not_send_news_on_end_day=Do not send news on end day; allow_any_numbers=Allow any squad numbers |
| `ssqs` | 23 | less_than_yearly_wage=Maximum Annual Wage; less_than_non_eec_players_in_squad=Maximum Of Non-EU Players In Squad; less_than_all_foreign_players_in_squad=Maximum Of Foreign Players In Squad |
| `stadium_rules` | 2 | pick_from_participants=Pick From Participating Teams; use_host_nation=Use Host Nation |
| `start_date` | 8 | immediate=Immediate; 7_days=7 Days' Time; 9_days=9 Days' Time |
| `stfc` | 1 | dont_include_goals_for_awards=Don't Include Goals In Competition Awards |
| `stfl` | 12 | store_stats_for_stage=Store Stats; permanent_stage=Permanent; store_stage_name_with_history=Store Stage Name With History |
| `strl` | 33 | home=Home; national=National; u21_national=U21 National |
| `subtype` | 1 | away_win=Away Team Win |
| `team` | 2 | winner=Winning Team; loser=Losing Team |
| `team_2` | 2 | winner=Winning Team; loser=Losing Team |
| `tmty` | 18 | 0=First Team; 16=2 Team; 17=3 Team |
| `tv_money_pooled` | 2 | stage=For This Stage; comp=For Whole Competition |
| `tvmt` | 35 | shared=Shared Around; big=Big Matches; rival_matches_only=Rival Matches (Only) |
| `tvts` | 5 | none=None; satellite=Satellite; national=National |
| `tvty` | 5 | 0=; 1=Sat; 2=Nat |
| `twen` | 2 | 0=Start of Window; 2=End of Window |
| `txty` | 9 | 1=Income Tax; 2=Employer Tax; 3=Corporation Tax |
| `type` | 27 | 1=Nationality Name; 2=Regionality Name; 3=Male Name |
| `ubnt` | 7 | 0=No Matches; 1=All Matches; 2=Major Matches |
| `uoct` | 6 | 0=None; 1=European Elite Group; 2=European Elite Development Group |
| `use_game_rules` | 3 | active_comp=; lower_division=; not_in_game= |
| `use_higher_team_type` | 7 | no_fallback=No Fall-back; next_higher_team=Next Higher Team; next_lower_team=Next Lower Team |
| `venu` | 3 | 1=Home Matches; 2=Away Matches; 3=All Matches |
| `version` | 2 | 999=Flexible Format Rules; 1000=Fixed Format Rules (Disables Extra Promotions/Relegations) |
| `wage_cap` | 2 | league_has_wage_cap=League Has Wage Cap; released_players_count_towards_wage_cap=Released Players Count Towards Wage Cap |
| `wage_rules_wage_type` | 7 | all_players=All Players; domestic=Domestic Players; foreign=Foreign Players |
| `wind` | 5 | 0=Calm; 1=Breezy; 2=Gusty |
| `window_type` | 2 | mind_season_break_period=Mid-Season Break Period; mid_season_big_friendly_period=Mid-Season Big Friendly Period |
| `work_permit_appeal_flags` | 1 | ESC_players=Nation has ESC Slots |
| `wpdd` | 5 | immediate=Immediate; up_to_1_week=Up To 1 Week; 2_weeks=2 Weeks |
| `wpdt` | 20 | %_of_int_apps_in_last_16=Percentage Of Int. Appearances In Last 16 Matches; pct_of_int_apps_in_last_16_based_on_ranking=Percentage Of Int. Appearances In Last 16 Matches Dependent On Ranking; pct_of_int_apps_in_last_16_based_on_ranking_75_percent=Percentage Of Int. Appearances In Last 16 Matches Dependent On Ranking ([%number#1] percentage of normal threshold) |
| `wpnp` | 2 | weekly_wage=Weekly Wage; uk_non_player_system=[%nation#1-nationality] Staff Work Permit System |
| `year` | 7 | -3=; -2=; -1= |
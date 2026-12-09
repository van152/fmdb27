# FM24 编辑器全字段手册（机器提取）

> 来源：comp editor.fmf 的 format/ 定义树，24.4.2 版本。
> 与编辑器 UI 对应：`字段代码` 是 XML/数据库里的真实标识，名称为编辑器显示名。

## 一、数据库实体字段（format/database/）

### agent（记录标识 `agen`，7 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `Abnt` | Based Nation | database_record_unique_id |（可选；表:nation） |
| `Ascp` | Scope | enum |（可选） |
| `Apat` | Patience | integer | |
| `Agre` | Business | integer | |
| `Asoa` | Size Of Agency | integer | |
| `Apim` | Touting Clients | integer | |
| `Acli` | Clients | database_record_list |（表:person） |

### agreement（记录标识 `agrm`，8 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:agreement） |
| `AGna` | Name | string | |
| `AGsn` | Short Name | string | |
| `Anti` | Nations | database_record_list |（表:nation） |

### alternative names（记录标识 `alnm`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `alnm` | Alternative Names | list | |
| 　　↳ 列表项字段（alnm） | | | |
| 　　`name` | Name | string | |
| 　　`type` | Type | enum | |
| 　　`numb` | Number | integer | |

### award（记录标识 `awar`，38 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:award） |
| `dAPw` | Name | string |（表:award） |
| `AWna` | Name | string | |
| `AWsn` | Short Name | string |（max_len=25） |
| `AWci` | Continent | database_record_unique_id |（可选；表:continent） |
| `AWni` | Nation | database_record_unique_id |（可选；表:nation） |
| `AWmi` | Competition | database_record_unique_id |（可选；表:competition） |
| `AWre` | Reputation | integer | |
| `AWwh` | Winner Home Reputation | integer |（可选） |
| `AWwr` | Winner World Reputation | integer |（可选） |
| `AWfc` | Foreground Colour | colour | |
| `AWbc` | Background Colour | colour | |
| `AWtc` | Trim Colour | colour | |
| `AWrt` | Award Recipient Type | enum | |
| `AWty` | Award Type | enum | |
| `AWdr` | Award Period | enum | |
| `AWda` | Award Date | date | |
| `AWad` | Announcement Date | date | |
| `AWnp` | Number Of Placings | enum | |
| `AWma` | Minimum Age | integer |（可选） |
| `AWxa` | Maximum Age | integer |（可选） |
| `AWpo` | Position | enum | |
| `AWsr` | Side | enum | |
| `AWfo` | Formation | enum |（枚举:foms） |
| `AWus` | Use Subs For Team Award | boolean | |
| `AWsc` | Voting | enum | |
| `AWvf` | Voting Format | enum | |
| `AWop` | Can Vote For Own Player | boolean | |
| `AWrb` | Run By | enum | |
| `AWbr` | Based | enum | |
| `AWss` | Use Stats From | enum | |
| `AWap` | Allow Previous Winner | enum | |
| `AWmg` | Minimum Percentage Of Games Played | integer |（可选） |
| `AWsh` | History | list | |
| 　　↳ 列表项字段（AWsh） | | | |
| 　　`AHye` | Year | integer | |
| 　　`AH1p` | First Placed | database_record_unique_id |（可选；表:person） |
| 　　`AH1n` | First Placed Name | string | |
| 　　`AH1t` | First Placed Team | database_record_unique_id |（可选；表:team） |
| 　　`AH1i` | First Placed Info | integer |（可选） |
| 　　`A1i2` | First Placed Info 2 | integer |（可选） |
| 　　`A1ag` | First Placed Age | integer |（可选） |
| 　　`AH1c` | First Placed Nation | database_record_unique_id |（可选；表:nation） |
| 　　`AHp1` | First Placed Position | enum |（可选；枚举:posm） |
| 　　`AH2p` | Second Placed | database_record_unique_id |（可选；表:person） |
| 　　`AH2n` | Second Placed Name | string | |
| 　　`AH2t` | Second Placed Team | database_record_unique_id |（可选；表:team） |
| 　　`AH2i` | Second Placed Info | integer |（可选） |
| 　　`A2i2` | Second Placed Info 2 | integer |（可选） |
| 　　`A2ag` | Second Placed Age | integer |（可选） |
| 　　`AH2c` | Second Placed Nation | database_record_unique_id |（可选；表:nation） |
| 　　`AHp2` | Second Placed Position | enum |（可选；枚举:posm） |
| 　　`AH3p` | Third Placed | database_record_unique_id |（可选；表:person） |
| 　　`AH3n` | Third Placed Name | string | |
| 　　`AH3t` | Third Placed Team | database_record_unique_id |（可选；表:team） |
| 　　`AH3i` | Third Placed Info | integer |（可选） |
| 　　`A3i2` | Third Placed Info 2 | integer |（可选） |
| 　　`A3ag` | Third Placed Age | integer |（可选） |
| 　　`AH3c` | Third Placed Nation | database_record_unique_id |（可选；表:nation） |
| 　　`AHp3` | Third Placed Position | enum |（可选；枚举:posm） |
| 　　`AHnd` | No Data For Year | boolean | |
| 　　`Ahnt` | Did Not Take Place | boolean | |

### city（记录标识 `city`，15 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:city） |
| `Cnam` | Name | string | |
| `Cnti` | Nation | database_record_unique_id |（可选；表:nation） |
| `Clgi` | Language | database_record_unique_id |（可选；表:language） |
| `Clri` | Local Region | database_record_unique_id |（可选；表:local_region） |
| `Catt` | Attraction | integer | |
| `Cinh` | Inhabitants Range | enum | |
| `Clat` | Latitude | real | |
| `Clon` | Longitude | real | |
| `Calt` | Altitude | integer | |
| `Cwea` | Weather | database_record_unique_id |（可选；表:weather） |

### club b team（记录标识 `c2tm`，30 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `C2ds` | Disabled | boolean | |
| `C2un` | Unique ID | integer | |
| `C2ri` | Random ID | integer |（只读） |
| `C2nt` | New Team | boolean |（只读） |
| `C2nm` | Name | string | |
| `C2sn` | Short Name | string | |
| `C2ty` | Team Type | enum |（枚举:rstm） |
| `C2sx` | Six Letter Name | string |（max_len=6） |
| `C2rp` | Reputation | integer | |
| `C2si` | Stadium | database_record_unique_id |（可选；表:stadium） |
| `C2at` | Attendance | integer | |
| `C2na` | Minimum Attendance | integer | |
| `C2xa` | Maximum Attendance | integer | |
| `C2dv` | Division | database_record_unique_id |（可选；表:competition） |
| `C2od` | Secondary Division | database_record_unique_id |（可选；表:competition） |
| `C2ld` | Last Division | database_record_unique_id |（可选；表:competition） |
| `C2lp` | Last Position | integer | |
| `C2nd` | Next Division | database_record_unique_id |（可选；表:competition） |
| `C2o1` | Colours/Kits | list | |
| `C2g1` | Colours/Kits | list | |
| `C2o2` | Colours/Kits | list | |
| `C2g2` | Colours/Kits | list | |
| `C2o3` | Colours/Kits | list | |
| `C2g3` | Colours/Kits | list | |
| `C2mn` | Manager | database_record_unique_id |（可选；表:person） |
| `C2sq` | Players | database_record_list |（表:person） |
| `2lgp` | Logo | picture | |
| `2icp` | Icon | picture | |
| `2lgs` | Logo | string | |
| `2ics` | Icon | string | |

### club c team（记录标识 `c3tm`，30 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `C3ds` | Disabled | boolean | |
| `C3un` | Unique ID | integer | |
| `C3ri` | Random ID | integer |（只读） |
| `C3nt` | New Team | boolean |（只读） |
| `C3nm` | Name | string | |
| `C3sn` | Short Name | string | |
| `C3ty` | Team Type | enum |（枚举:rstm） |
| `C3sx` | Six Letter Name | string |（max_len=6） |
| `C3rp` | Reputation | integer | |
| `C3si` | Stadium | database_record_unique_id |（可选；表:stadium） |
| `C3at` | Attendance | integer | |
| `C3na` | Minimum Attendance | integer | |
| `C3xa` | Maximum Attendance | integer | |
| `C3dv` | Division | database_record_unique_id |（可选；表:competition） |
| `C3od` | Secondary Division | database_record_unique_id |（可选；表:competition） |
| `C3ld` | Last Division | database_record_unique_id |（可选；表:competition） |
| `C3lp` | Last Position | integer | |
| `C3nd` | Next Division | database_record_unique_id |（可选；表:competition） |
| `C3o1` | Colours/Kits | list | |
| `C3g1` | Colours/Kits | list | |
| `C3o2` | Colours/Kits | list | |
| `C3g2` | Colours/Kits | list | |
| `C3o3` | Colours/Kits | list | |
| `C3g3` | Colours/Kits | list | |
| `C3mn` | Manager | database_record_unique_id |（可选；表:person） |
| `C3sq` | Players | database_record_list |（表:person） |
| `3lgp` | Logo | picture | |
| `3icp` | Icon | picture | |
| `3lgs` | Logo | string | |
| `3ics` | Icon | string | |

### club d team（记录标识 `c4tm`，30 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `C4ds` | Disabled | boolean | |
| `C4un` | Unique ID | integer | |
| `C4ri` | Random ID | integer |（只读） |
| `C4nt` | New Team | boolean |（只读） |
| `C4nm` | Name | string | |
| `C4sn` | Short Name | string | |
| `C4ty` | Team Type | enum |（枚举:rstm） |
| `C4sx` | Six Letter Name | string |（max_len=6） |
| `C4rp` | Reputation | integer | |
| `C4si` | Stadium | database_record_unique_id |（可选；表:stadium） |
| `C4at` | Attendance | integer | |
| `C4na` | Minimum Attendance | integer | |
| `C4xa` | Maximum Attendance | integer | |
| `C4dv` | Division | database_record_unique_id |（可选；表:competition） |
| `C4od` | Secondary Division | database_record_unique_id |（可选；表:competition） |
| `C4ld` | Last Division | database_record_unique_id |（可选；表:competition） |
| `C4lp` | Last Position | integer | |
| `C4nd` | Next Division | database_record_unique_id |（可选；表:competition） |
| `C4o1` | Colours/Kits | list | |
| `C4g1` | Colours/Kits | list | |
| `C4o2` | Colours/Kits | list | |
| `C4g2` | Colours/Kits | list | |
| `C4o3` | Colours/Kits | list | |
| `C4g3` | Colours/Kits | list | |
| `C4mn` | Manager | database_record_unique_id |（可选；表:person） |
| `C4sq` | Players | database_record_list |（表:person） |
| `4lgp` | Logo | picture | |
| `4icp` | Icon | picture | |
| `4lgs` | Logo | string | |
| `4ics` | Icon | string | |

### club（记录标识 `club`，433 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:club） |
| `dAPw` | Name | string |（表:club） |
| `Cnam` | Name | string | |
| `Csnm` | Short Name | string |（max_len=25） |
| `Csxn` | Six Letter Name | string |（max_len=6） |
| `Cl3n` | Three Letter Name | string |（max_len=4） |
| `Ca3n` | Alternative Three Letter Name | string |（max_len=4） |
| `TCnn` | Nickname | string | |
| `TCht` | Hashtag | string | |
| `Cext` | Extinct | boolean | |
| `PLgn` | Player Gender | enum | |
| `Cedp` | Extra Designated Player slot (MLS clubs only) | boolean | |
| `Cnti` | Nation | database_record_unique_id |（可选；表:nation） |
| `Cbni` | Based Nation | database_record_unique_id |（可选；表:nation） |
| `Cccn` | Continental Cup Nation | database_record_unique_id |（可选；表:nation） |
| `CLat` | Latitude | real |（只读） |
| `CLon` | Longitude | real |（只读） |
| `Cncl` | New Club | database_record_unique_id |（可选；表:club） |
| `Ccty` | City | database_record_unique_id |（可选；表:city） |
| `Clri` | Local Region | database_record_unique_id |（只读；可选；表:local_region） |
| `ttcl` | Foreground Colour | colour | |
| `tbcl` | Background Colour | colour | |
| `Cyfn` | Year Founded | integer |（可选） |
| `Cprs` | Status | enum | |
| `Cmag` | Maximum Age | integer |（可选） |
| `Cnag` | Minimum Age | integer |（可选） |
| `Cmle` | Morale | integer | |
| `Crep` | Reputation | integer | |
| `CIns` | Is Institute | boolean | |
| `CASt` | Is All-Star Club | boolean | |
| `CScP` | Scouting Package | enum |（可选） |
| `lpRP` | Logo | picture | |
| `ipRP` | Icon | picture | |
| `hpRP` | Home Kit | picture | |
| `apRP` | Away Kit | picture | |
| `tpRP` | Third Kit | picture | |
| `lpRS` | Logo | string | |
| `ipRS` | Icon | string | |
| `hpRS` | Home Kit | string | |
| `apRS` | Away Kit | string | |
| `tpRS` | Third Kit | string | |
| `CNtp` | Nation Transfer Preferences | list | |
| 　　↳ 列表项字段（CNtp） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`rati` | Rating | enum |（可选） |
| 　　`mina` | Minimum Age | integer | |
| 　　`maxa` | Maximum Age | integer | |
| `CNse` | Nation Newgen Specifications | list | |
| 　　↳ 列表项字段（CNse） | | | |
| 　　`Fnat` | First Nation | database_record_unique_id |（可选；表:nation） |
| 　　`Snat` | Second Nation | database_record_unique_id |（可选；表:nation） |
| 　　`perc` | Percentage | integer | |
| 　　`igno` | Ignore Second Nationality for Names | boolean | |
| `Cown` | Ownership Type | enum | |
| `Cebd` | Election Date | date | |
| `Cepr` | Promises | multiple_enum | |
| `Cetl` | Max Length of Term | integer | |
| `Cmtm` | Max Number of Terms | integer | |
| `Cect` | Current Number of Terms | integer | |
| `Cemn` | Minimum Turnout | integer | |
| `Cemx` | Maximum Turnout | integer | |
| `Chti` | Chairperson Title | enum | |
| `Csot` | Stop Outside Takeovers | boolean | |
| `Csti` | Stadium | database_record_unique_id |（可选；表:stadium） |
| `Ctsi` | Training Ground | database_record_unique_id |（可选；表:stadium） |
| `Twhm` | Weekend Home Match Day | day_of_week |（可选） |
| `Tmhm` | Midweek Home Match Day | day_of_week |（可选） |
| `Catd` | Attendance | integer | |
| `Cmna` | Minimum Attendance | integer | |
| `Cmxa` | Maximum Attendance | integer | |
| `Ctlv` | Training | integer | |
| `Cytv` | Youth Coaching | integer | |
| `Cyfb` | Youth Facilities | integer | |
| `Crcb` | Youth Recruitment | integer | |
| `Cyim` | Youth Importance | integer | |
| `CcfE` | Corporate Facilities | integer | |
| `1scl` | Shirt Foreground Colour 1 | colour | |
| `1sbc` | Shirt Background Colour 1 | colour | |
| `2scl` | Shirt Foreground Colour 2 | colour | |
| `2sbc` | Shirt Background Colour 2 | colour | |
| `3scl` | Shirt Foreground Colour 3 | colour | |
| `3sbc` | Shirt Background Colour 3 | colour | |
| `ttcl` | Title Foreground Colour 1 | colour | |
| `tbcl` | Title Background Colour 1 | colour | |
| `2tcl` | Title Foreground Colour 2 | colour | |
| `2tbc` | Title Background Colour 2 | colour | |
| `3tcl` | Title Foreground Colour 3 | colour | |
| `3tbc` | Title Background Colour 3 | colour | |
| `Crty` | Reserve Teams | list | |
| 　　↳ 列表项字段（Crty） | | | |
| 　　`Ttyp` | Team Type | enum |（枚举:rstm） |
| `CSrs` | Reserve Teams To Create | list | |
| 　　↳ 列表项字段（CSrs） | | | |
| 　　`Ttyp` | Team Type | enum |（可选；枚举:Rsty） |
| 　　`Tdvi` | Division | database_record_unique_id |（可选；表:competition） |
| 　　`tmno` | Not Used | boolean | |
| 　　`tmnv` | Never Used | boolean | |
| 　　`Tsti` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Twhm` | Weekend Home Match Day | day_of_week |（可选） |
| 　　`Tmhm` | Midweek Home Match Day | day_of_week |（可选） |
| 　　`Catd` | Attendance | integer | |
| 　　`Cmna` | Minimum Attendance | integer | |
| 　　`Cmxa` | Maximum Attendance | integer | |
| `Cstc` | Stadium Change | list | |
| 　　↳ 列表项字段（Cstc） | | | |
| 　　`Styp` | Type | enum | |
| 　　`Snew` | New Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Snew` | New Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Salt` | Alternative Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Slea` | Start Date | date | |
| 　　`Ssta` | Leave Date | date | |
| 　　`Ssta` | Leave Date | date | |
| 　　`Slmd` | Latest Move Date | date | |
| 　　`Scpm` | Is Potential Move | boolean | |
| 　　`Slhm` | Likelihood of Stadium Move | integer |（可选） |
| 　　`Snxa` | New Expected Attendance | integer |（可选） |
| 　　`Stks` | Expected Season Tickets Sold | integer |（可选） |
| 　　`Scam` | Stadium Rental Cash Amount | integer |（可选） |
| 　　`Snmn` | Expected Minimum Attendance | integer |（可选） |
| 　　`Snmx` | Expected Maximum Attendance | integer |（可选） |
| 　　`Sceb` | Future Stadium Development Fund | integer |（可选） |
| 　　`Sold` | Current Training Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Sold` | Current Training Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Snew` | New Training Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`ScTL` | New Training Level | integer |（可选） |
| 　　`ScYL` | New Youth Level | integer |（可选） |
| 　　`Sold` | Current Youth Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Snew` | New Youth Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Sold` | Current Reserve Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Snew` | New Reserve Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`Scap` | New Capacity | integer |（可选） |
| 　　`Sscp` | New Seating Capacity | integer |（可选） |
| 　　`Scns` | Stadium Condition | enum |（可选） |
| `Calt` | Alternative Stadiums | list | |
| 　　↳ 列表项字段（Calt） | | | |
| 　　`cmid` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`stid` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`year` | Year | integer |（可选） |
| 　　`cate` | Stage Type | enum | |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date | |
| `Cspb` | Supporter Bans | list | |
| 　　↳ 列表项字段（Cspb） | | | |
| 　　`cmid` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`type` | Ban Type | enum |（可选） |
| 　　`venu` | Venue | enum | |
| 　　`matc` | Number Matches | integer |（可选） |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date | |
| `Csmn` | New Stadium | database_record_unique_id |（可选；表:stadium） |
| `Csna` | Alternative Stadium | database_record_unique_id |（可选；表:stadium） |
| `Csld` | Leave Date | date | |
| `Csjd` | Move In Date | date | |
| `Ccba` | Balance | cash | |
| `Ctbu` | Transfer Budget | cash |（可选） |
| `CMWE` | Maximum Wage Allowed | cash |（可选） |
| `Crmb` | Remaining Player Wage Budget | cash |（可选） |
| `Cadm` | In Administration | boolean | |
| `Cpfa` | Transfer Embargo Type | multiple_enum | |
| `Cesd` | Transfer Embargo Start Date | date | |
| `Ceed` | Transfer Embargo End Date | date | |
| `Cead` | Transfer Embargo Appeal Date (Must Be Before Start) | date | |
| `CteA` | Transfer Embargo Age Restriction | integer | |
| `Chsd` | Rich Benefactor | enum | |
| `Chaf` | Rich Benefactor Increases Starting Finances | boolean | |
| `Coin` | Other Income | list | |
| 　　↳ 列表项字段（Coin） | | | |
| 　　`cash` | Total Value | cash | |
| 　　`type` | Income Type | enum | |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date | |
| 　　`rnin` | Renew Income | boolean | |
| 　　`fxin` | Fixed Value | boolean | |
| `Cscm` | Season Ticket Cup Matches | list | |
| 　　↳ 列表项字段（Cscm） | | | |
| 　　`stco` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`stnm` | No. Matches | integer | |
| 　　`slsn` | Last Stage | database_record_unique_id |（可选；表:stage_name） |
| `Csme` | Starting Media Expectations | list | |
| 　　↳ 列表项字段（Csme） | | | |
| 　　`Msid` | Media Source | database_record_unique_id |（可选；表:media_source） |
| 　　`Melf` | Predicted League Finish | integer | |
| `Csry` | Stadium Rental Per Year | cash | |
| `Cmtp` | Average Match Ticket Price | cash | |
| `Casp` | Average Season Ticket Price | cash | |
| `CssT` | Special Season Tickets Sold | integer | |
| `CssP` | Special Season Ticket Price | cash | |
| `CssS` | Special Season Tickets Start Datee | date | |
| `CssE` | Special Season Tickets End Date | date | |
| `CsGA` | Starting General Allocation Money (MLS clubs only) | cash | |
| `CsTA` | Starting Target Allocation Money (MLS clubs only) | cash | |
| `Csth` | Number Of Season Ticket Holders | integer | |
| `Chdb` | Has Debts | boolean | |
| `Cdbt` | Debts | list | |
| 　　↳ 列表项字段（Cdbt） | | | |
| 　　`cash` | Original Debt | cash | |
| 　　`sour` | Source | enum | |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date | |
| 　　`inrt` | Interest Rate | real |（可选） |
| `Cffp` | Financial Fair Play Records | list | |
| 　　↳ 列表项字段（Cffp） | | | |
| 　　`cash` | Amount | cash | |
| 　　`year` | Year | integer | |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| `Cbbl` | Player Buy Back Clauses | list | |
| 　　↳ 列表项字段（Cbbl） | | | |
| 　　`play` | Player | database_record_unique_id |（可选；表:person） |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`cash` | Buy Back Fee | cash | |
| `Csoc` | Sell On Clauses | list | |
| 　　↳ 列表项字段（Csoc） | | | |
| 　　`play` | Player | database_record_unique_id |（可选；表:person） |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`perc` | Percentage | integer | |
| `Camc` | Conditional Fees | list | |
| 　　↳ 列表项字段（Camc） | | | |
| 　　`play` | Player | database_record_unique_id |（可选；表:person） |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`type` | Condition | enum | |
| 　　`cash` | Fee | cash | |
| 　　`apps` | Amount Required | integer | |
| 　　`apfr` | Amount So Far | integer | |
| `Cmti` | Instalments | list | |
| 　　↳ 列表项字段（Cmti） | | | |
| 　　`icom` | Direction | enum | |
| 　　`play` | Player | database_record_unique_id |（可选；表:person） |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`cash` | Payable (per month) | cash | |
| 　　`mths` | Number Months | integer | |
| 　　`pyiv` | Payment Interval | enum | |
| `Cwcl` | Wage Contributions | list | |
| 　　↳ 列表项字段（Cwcl） | | | |
| 　　`icom` | Direction | enum | |
| 　　`play` | Player | database_record_unique_id |（可选；表:person） |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`wage` | Wage | cash | |
| 　　`wend` | Contributions Paid Till | date | |
| `levl` | Division Level | integer |（只读；可选） |
| `Cdvi` | Division | database_record_unique_id |（可选；表:competition） |
| `Cldi` | Last Division | database_record_unique_id |（可选；表:competition） |
| `Clps` | Last Position | integer | |
| `Cndi` | Next Division | database_record_unique_id |（可选；表:competition） |
| `Clpn` | Last Position For Next Division | integer | |
| `Codi` | Secondary Division | database_record_unique_id |（可选；表:competition） |
| `Cnod` | Next Secondary Division | database_record_unique_id |（可选；表:competition） |
| `Clpo` | Last Position For Next Secondary Division | integer | |
| `Cuf1` | — | real | |
| `Cuf2` | — | real | |
| `Cuf3` | — | real | |
| `Cuf4` | — | real | |
| `Cuf5` | — | real | |
| `Cuf6` | — | real | |
| `Cuf7` | — | real | |
| `Cuf8` | — | real | |
| `Cuf9` | — | real | |
| `Cf10` | — | real | |
| `Chrd` | Has Regional Division | string | |
| `Crdl` | Regional Divisions | list | |
| 　　↳ 列表项字段（Crdl） | | | |
| 　　`leve` | Level | integer | |
| 　　`comp` | Division | database_record_unique_id |（可选；表:competition） |
| 　　`year` | Year | integer |（可选） |
| `Cpfr` | Preferred Formation | enum |（可选；枚举:pfms） |
| `C2pf` | Second Preferred Formation | enum |（可选；枚举:sfms） |
| `Cdfo` | Defensive Formation | enum |（可选；枚举:dfms） |
| `Cafo` | Attacking Formation | enum |（可选；枚举:afms） |
| `Csly` | Loyalty | integer | |
| `Csps` | Passion | integer | |
| `Cspt` | Patience | integer | |
| `Csaf` | Affluence | integer | |
| `Cste` | Temperament | integer | |
| `Cspe` | Expectations | integer | |
| `Ccsp` | Star Player | enum |（枚举:cnst） |
| `Ccsk` | Star Player | enum |（枚举:cnst） |
| `Ccsf` | Regular Starter | enum |（枚举:cnst） |
| `Ccsr` | Squad Player | enum |（枚举:cnst） |
| `Ccsb` | Fringe Player | enum |（枚举:cnst） |
| `Ccsh` | Hot Prospect | enum |（枚举:cnst） |
| `Ccsy` | Youngster | enum |（枚举:cnst） |
| `Ccjm` | Manager | enum |（枚举:cnst） |
| `Ccja` | Assistant Manager | enum |（枚举:cnst） |
| `Ccjc` | Coach | enum |（枚举:cnst） |
| `Ccji` | Fitness Coach | enum |（枚举:cnst） |
| `Ccjg` | Goalkeeping Coach | enum |（枚举:cnst） |
| `Ccpc` | Set Piece Coach | enum |（枚举:cnst） |
| `Ccjy` | Youth Team Coach | enum |（枚举:cnst） |
| `Ccjs` | Scout | enum |（枚举:cnst） |
| `Ccjp` | Physio | enum |（枚举:cnst） |
| `Ccjd` | Director of football | enum |（枚举:cnst） |
| `Ccjt` | Technical Director | enum |（枚举:cnst） |
| `Ccjh` | Loan Manager | enum |（枚举:cnst） |
| `Ccda` | Data Analyst | enum |（枚举:cnst） |
| `Ccss` | Sports Scientist | enum |（枚举:cnst） |
| `Ccdr` | Doctor | enum |（枚举:cnst） |
| `Crkt` | Randomise Kits | boolean | |
| `Tko1` | Colours/Kits | list | |
| `Tkg1` | Colours/Kits | list | |
| `Tko2` | Colours/Kits | list | |
| `Tkg2` | Colours/Kits | list | |
| `Tko3` | Colours/Kits | list | |
| `Tkg3` | Colours/Kits | list | |
| `Ccri` | Chairperson | database_record_unique_id |（可选；表:person） |
| `Cdof` | Director Of Football | database_record_unique_id |（可选；表:person） |
| `Cdri` | Board | database_record_list |（表:person） |
| `Cmni` | Manager | database_record_unique_id |（可选；表:person） |
| `Tcap` | Captain | database_record_unique_id |（可选；表:person） |
| `Tvcp` | Vice-Captain | database_record_unique_id |（可选；表:person） |
| `Cchi` | Coaches | database_record_list |（表:person） |
| `Csci` | Scouting Team | list |（表:person） |
| `Cphi` | Medical Team | list |（表:person） |
| `C1sq` | Players | database_record_list |（表:person） |
| `Clnp` | Players On Loan | database_record_list |（表:person） |
| `Calo` | Players Away On Loan | database_record_list |（表:person） |
| `pcpt` | Player Testimonial List | list | |
| 　　↳ 列表项字段（pcpt） | | | |
| 　　`PtPl` | Player | database_record_unique_id |（可选；表:person） |
| 　　`PtLy` | Date | date |（可选） |
| `CPsL` | Player Partnerships | list | |
| 　　↳ 列表项字段（CPsL） | | | |
| 　　`per1` | Player 1 | database_record_unique_id |（可选；表:person） |
| 　　`per2` | Player 2 | database_record_unique_id |（可选；表:person） |
| `CpTI` | Trades | list | |
| 　　↳ 列表项字段（CpTI） | | | |
| 　　`ottm` | Other Team | database_record_unique_id |（可选；表:team） |
| 　　`date` | Date | date | |
| 　　`alls` | Allocation Money Given | cash |（可选） |
| 　　`allr` | Allocation Money Received | cash |（可选） |
| 　　`plar` | Players Arriving | database_record_list |（表:person） |
| 　　`plde` | Players Departing | database_record_list |（表:person） |
| 　　`plrr` | Player Rights Received | database_record_list |（表:person） |
| 　　`plrl` | Player Rights Lost | database_record_list |（表:person） |
| 　　`edal` | Draft Allocations Outgoing | list | |
| 　　↳ 列表项字段（edal） | | | |
| 　　　　`type` | MLS Draft Type | enum |（可选） |
| 　　　　`year` | Year | integer |（可选） |
| 　　　　`roun` | Round | integer |（可选） |
| 　　　　`pick` | Pick | integer | |
| 　　`dral` | Draft Allocations Incoming | list | |
| 　　↳ 列表项字段（dral） | | | |
| 　　　　`type` | MLS Draft Type | enum |（可选） |
| 　　　　`year` | Year | integer |（可选） |
| 　　　　`roun` | Round | integer |（可选） |
| 　　　　`pick` | Pick | integer | |
| 　　`exis` | International Slots Outgoing | list | |
| 　　↳ 列表项字段（exis） | | | |
| 　　　　`expi` | Expiry Date | date |（可选） |
| 　　`insl` | International Slots Incoming | list | |
| 　　↳ 列表项字段（insl） | | | |
| 　　　　`expi` | Expiry Date | date |（可选） |
| `Cren` | Retired Squad Numbers | list | |
| 　　↳ 列表项字段（Cren） | | | |
| 　　`rsnp` | Player | database_record_unique_id |（可选；表:person） |
| 　　`rsnn` | Squad Number | integer |（可选） |
| 　　`rsnr` | Retired Squad Number Reason | enum |（可选） |
| `CrcS` | Has Rival Club | string | |
| `TCrs` | Responsibilities | list | |
| 　　↳ 列表项字段（TCrs） | | | |
| 　　`PUnI` | Responsibility | enum |（可选） |
| 　　`PUnT` | Team Type | enum |（可选） |
| 　　`PUnP` | Person | database_record_unique_id |（可选；表:person） |
| 　　`PUnJ` | Expected Job | enum |（可选；枚举:ftjn） |
| `Crvc` | Rival Clubs | list | |
| 　　↳ 列表项字段（Crvc） | | | |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`leve` | Level | integer | |
| 　　`rrea` | Reason | enum |（可选） |
| 　　`rcdt` | Clubs Don't Transfer Players | boolean | |
| `Cnec` | New Club Link | list | |
| 　　↳ 列表项字段（Cnec） | | | |
| 　　`club` | New Club | database_record_unique_id |（可选；表:club） |
| `Cfvp` | Favourite People | list | |
| 　　↳ 列表项字段（Cfvp） | | | |
| 　　`pers` | Person | database_record_unique_id |（可选；表:person） |
| 　　`leve` | Level | integer | |
| 　　`rrea` | Reason | enum |（可选；枚举:cfpr） |
| 　　`perm` | Permanent | boolean | |
| 　　`rnsp` | Can Name Stadium After Person | boolean | |
| `Clgl` | Club Legends | list | |
| 　　↳ 列表项字段（Clgl） | | | |
| 　　`stnm` | Name | string |（可选） |
| 　　`stid` | Person | database_record_unique_id |（可选；表:person） |
| 　　`rati` | Level | integer | |
| 　　`rrea` | Reason | enum |（可选；枚举:cfpr） |
| 　　`cnst` | Can Name Stadium After Person | boolean | |
| `CIcl` | Club Icons | list | |
| 　　↳ 列表项字段（CIcl） | | | |
| 　　`stnm` | Name | string |（可选） |
| 　　`stid` | Person | database_record_unique_id |（可选；表:person） |
| 　　`rati` | Level | integer | |
| 　　`rrea` | Reason | enum |（可选；枚举:cfpr） |
| 　　`cnst` | Can Name Stadium After Person | boolean | |
| `Cdsp` | Disliked People | list | |
| 　　↳ 列表项字段（Cdsp） | | | |
| 　　`pers` | Person | database_record_unique_id |（可选；表:person） |
| 　　`leve` | Level | integer | |
| 　　`perm` | Permanent | boolean | |
| `ChAf` | Has Affiliated Club | multiple_enum | |
| `Cafl` | Current Affiliations | list | |
| 　　↳ 列表项字段（Cafl） | | | |
| 　　`affl` | Affiliated Club | database_record_unique_id |（可选；表:club） |
| 　　`ismc` | Is Main Club | boolean | |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date | |
| 　　`type` | Affiliation Type | enum | |
| 　　`yfee` | Yearly Fee | cash | |
| 　　`fri%` | Percentage Chance Of Friendly Each Year | integer |（可选） |
| 　　`frly` | Players Move Freely | boolean | |
| 　　`golo` | Players Go On Loan | boolean | |
| 　　`fotb` | First Option To Buy | boolean | |
| 　　`UsSK` | Uses Same Kit | boolean | |
| 　　`plfr` | Play Friendlies | boolean | |
| 　　`smbo` | Same Board | boolean | |
| 　　`fnhl` | Financial Help | boolean | |
| 　　`perm` | Permanent Deal | boolean | |
| 　　`yutr` | Youth Players Training | boolean | |
| 　　`hlwf` | Help With Facilities | boolean | |
| 　　`mrrl` | Marketing Relations | boolean | |
| 　　`scks` | Scouting Knowledge Shared | boolean | |
| 　　`cpsd` | Cannot Play In Same Division | boolean | |
| 　　`ualf` | Uses All Parent Club Facilities | boolean | |
| 　　`lpfs` | Loan Players from Sub Team | boolean | |
| 　　`ustf` | Uses Sub Team Training Facilities | boolean | |
| 　　`msls` | Maximum No. Players Loaned | integer |（可选） |
| 　　`yout` | Sends youth players to gain experience | boolean | |
| 　　`rsrv` | Link used to showcase reserve players | boolean | |
| 　　`pfpr` | Sends first team players to aid affiliate club with promotion | boolean | |
| 　　`pwgp` | Percentage of loan player wage paid by parent club | integer |（可选） |
| 　　`bttr` | Players with the B Team train alongside players from the main club | boolean | |
| `Cvfl` | Validated Current Affiliations | list | |
| 　　↳ 列表项字段（Cvfl） | | | |
| 　　`affl` | Affiliated Club | database_record_unique_id |（只读；可选；表:club） |
| 　　`ismc` | Is Main Club | boolean |（只读） |
| 　　`clfr` | Validated? | enum |（只读） |
| 　　`stdt` | Start Date | date |（只读；可选） |
| 　　`type` | Affiliation Type | enum |（只读） |
| 　　`yfee` | Yearly Fee | cash |（只读） |
| 　　`fri%` | Percentage Chance Of Friendly Each Year | integer |（只读；可选） |
| 　　`frly` | Players Move Freely | boolean |（只读） |
| 　　`golo` | Players Go On Loan | boolean |（只读） |
| 　　`fotb` | First Option To Buy | boolean |（只读） |
| 　　`plfr` | Play Friendlies | boolean |（只读） |
| 　　`smbo` | Same Board | boolean |（只读） |
| 　　`fnhl` | Financial Help | boolean |（只读） |
| 　　`perm` | Permanent Deal | boolean |（只读） |
| 　　`yutr` | Youth Players Training | boolean |（只读） |
| 　　`hlwf` | Help With Facilities | boolean |（只读） |
| 　　`mrrl` | Marketing Relations | boolean |（只读） |
| 　　`scks` | Scouting Knowledge Shared | boolean |（只读） |
| 　　`cpsd` | Cannot Play In Same Division | boolean |（只读） |
| `CBWo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CBWf` | Team Goals | integer |（可选） |
| `CBWa` | Opposition Goals | integer |（可选） |
| `CBWd` | Date | date |（可选） |
| `CBWc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CBDo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CBDf` | Team Goals | integer |（可选） |
| `CBDa` | Opposition Goals | integer |（可选） |
| `CBDd` | Date | date |（可选） |
| `CBDc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CHSo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CHSf` | Team Goals | integer |（可选） |
| `CHSa` | Opposition Goals | integer |（可选） |
| `CHSd` | Date | date |（可选） |
| `CHSc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CHLo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CHLf` | Team Goals | integer |（可选） |
| `CHLa` | Opposition Goals | integer |（可选） |
| `CHLd` | Date | date |（可选） |
| `CHLc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CWRg` | Games | integer | |
| `CWRs` | Start Date | date |（可选） |
| `CWRe` | End Date | date |（可选） |
| `CLRg` | Games | integer | |
| `CLRs` | Start Date | date |（可选） |
| `CLRe` | End Date | date |（可选） |
| `CWLg` | Games | integer | |
| `CWLs` | Start Date | date |（可选） |
| `CWLe` | End Date | date |（可选） |
| `CWWg` | Games | integer | |
| `CWWs` | Start Date | date |（可选） |
| `CWWe` | End Date | date |（可选） |
| `CWSg` | Games | integer | |
| `CWSs` | Start Date | date |（可选） |
| `CWSe` | End Date | date |（可选） |
| `CWCg` | Games | integer | |
| `CWCs` | Start Date | date |（可选） |
| `CWCe` | End Date | date |（可选） |
| `CHAa` | Highest Attendance | integer |（可选） |
| `CHAo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CHAd` | Date | date |（可选） |
| `CHAc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CLAa` | Lowest Attendance | integer |（可选） |
| `CLAo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CLAd` | Date | date |（可选） |
| `CLAc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CAAa` | Average Attendance | integer |（可选） |
| `CAAd` | Season Date | date | |
| `CMAp` | Player | database_record_unique_id |（可选；表:person） |
| `CMAn` | Player Name | string | |
| `CMAa` | Apps | integer | |
| `CMGp` | Player | database_record_unique_id |（可选；表:person） |
| `CMGn` | Player Name | string | |
| `CMGg` | Goals | integer | |
| `CMOp` | Player | database_record_unique_id |（可选；表:person） |
| `CMOn` | Player Name | string | |
| `CMOg` | Goals | integer | |
| `CMCp` | Player | database_record_unique_id |（可选；表:person） |
| `CMCn` | Player Name | string | |
| `CMCs` | Clean Sheets | integer | |
| `CMCd` | Season Date | date | |
| `CHGp` | Player | database_record_unique_id |（可选；表:person） |
| `CHGn` | Player Name | string | |
| `CHGc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CHGg` | Goals | integer | |
| `CYPp` | Player | database_record_unique_id |（可选；表:person） |
| `CYPn` | Player Name | string | |
| `CYPd` | Date Of Birth | date | |
| `CYPm` | Match Date | date | |
| `CYPo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CYPc` | Competition | database_record_unique_id |（可选；表:competition） |
| `COPp` | Player | database_record_unique_id |（可选；表:person） |
| `COPn` | Player Name | string | |
| `COPd` | Date Of Birth | date | |
| `COPm` | Match Date | date | |
| `COPo` | Opposition | database_record_unique_id |（可选；表:team） |
| `COPc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CYSp` | Player | database_record_unique_id |（可选；表:person） |
| `CYSn` | Player Name | string | |
| `CYSd` | Date Of Birth | date | |
| `CYSm` | Match Date | date | |
| `CYSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CYSc` | Competition | database_record_unique_id |（可选；表:competition） |
| `COSp` | Player | database_record_unique_id |（可选；表:person） |
| `COSn` | Player Name | string | |
| `COSd` | Date Of Birth | date | |
| `COSm` | Match Date | date | |
| `COSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `COSc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CGMp` | Player | database_record_unique_id |（可选；表:person） |
| `CGMn` | Player Name | string | |
| `CGMg` | Goals | integer | |
| `CGMd` | Match Date | date | |
| `CGMo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CGMc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CGLp` | Player | database_record_unique_id |（可选；表:person） |
| `CGLn` | Player Name | string | |
| `CGLg` | Goals | integer | |
| `CGLd` | Match Date | date | |
| `CGLo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CGLc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CFGp` | Player | database_record_unique_id |（可选；表:person） |
| `CFGn` | Player Name | string | |
| `CFGo` | Opposition | database_record_unique_id |（可选；表:club） |
| `CFGd` | Match Date | date | |
| `CFGm` | Competition | database_record_unique_id |（可选；表:competition） |
| `CFGs` | Seconds | integer | |
| `CHFp` | Player | database_record_unique_id |（可选；表:person） |
| `CHFn` | Player Name | string | |
| `CHFs` | Selling Club | database_record_unique_id |（可选；表:club） |
| `CHFf` | Fee | cash | |
| `CHFd` | Date | date | |
| `CHRp` | Player | database_record_unique_id |（可选；表:person） |
| `CHRn` | Player Name | string | |
| `CHRb` | Buying Club | database_record_unique_id |（可选；表:club） |
| `CHRf` | Fee | cash | |
| `CHRd` | Date | date | |
| `CnCV` | No Supporter Objectives | boolean | |
| `Clhs` | Team League History | list | |
| 　　↳ 列表项字段（Clhs） | | | |
| 　　`year` | Year | integer | |
| 　　`orde` | Order | integer |（可选） |
| 　　`divi` | Division | database_record_unique_id |（可选；表:competition） |
| 　　`posi` | Position | integer |（可选） |
| 　　`mxtm` | Max Teams | integer |（可选） |
| 　　`poin` | Points | integer |（可选） |
| 　　`play` | Games Played | integer |（可选） |
| 　　`wins` | Games Won | integer |（可选） |
| 　　`draw` | Games Drawn | integer |（可选） |
| 　　`lost` | Games Lost | integer |（可选） |
| 　　`gfor` | Goals For | integer |（可选） |
| 　　`gaga` | Goals Against | integer |（可选） |
| `CAmb` | Supporter Objectives | list | |
| 　　↳ 列表项字段（CAmb） | | | |
| 　　`type` | Type | enum |（可选） |
| 　　`levl` | Importance | integer | |
| 　　`styr` | Start Year | integer |（可选） |
| 　　`enyr` | End Year | integer |（可选） |
| 　　`mage` | Max Age | integer |（可选） |
| 　　`mlen` | Min Length | integer |（可选） |
| 　　`isog` | Is Ongoing Club Vision | boolean | |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`wrcl` | World Reputation Classification | enum | |
| `Tchl` | Team Cup History | list | |
| 　　↳ 列表项字段（Tchl） | | | |
| 　　`tchc` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`styr` | Start Year | integer | |
| 　　`edyr` | End Year | integer | |
| 　　`mstn` | Last Stage | database_record_unique_id |（可选；表:stage_name） |
| 　　`sstn` | Last Sub-Stage | database_record_unique_id |（可选；表:stage_name） |
| 　　`dbrt` | Result | enum |（可选） |
| 　　`posi` | Position Achieved | integer |（可选） |
| 　　`cquf` | Competition Qualified For | database_record_unique_id |（可选；表:competition） |
| 　　`tcop` | Opposition | database_record_unique_id |（可选；表:team） |
| `RP00` | Person | database_record_unique_id |（可选；表:person） |
| `RJ00` | Expected Job | enum |（枚举:mdjc） |
| `RP01` | Person | database_record_unique_id |（可选；表:person） |
| `RJ01` | Expected Job | enum |（枚举:mdjc） |
| `RP02` | Person | database_record_unique_id |（可选；表:person） |
| `RJ02` | Expected Job | enum |（枚举:mdjc） |
| `RP03` | Person | database_record_unique_id |（可选；表:person） |
| `RJ03` | Expected Job | enum |（枚举:mdjc） |
| `RP04` | Person | database_record_unique_id |（可选；表:person） |
| `RJ04` | Expected Job | enum |（枚举:mdjc） |
| `RP05` | Person | database_record_unique_id |（可选；表:person） |
| `RJ05` | Expected Job | enum |（枚举:mdjc） |
| `RP06` | Person | database_record_unique_id |（可选；表:person） |
| `RJ06` | Expected Job | enum |（枚举:mdjc） |
| `RP07` | Person | database_record_unique_id |（可选；表:person） |
| `RJ07` | Expected Job | enum |（枚举:mdjc） |
| `RP08` | Person | database_record_unique_id |（可选；表:person） |
| `RJ08` | Expected Job | enum |（枚举:mdjc） |
| `RP09` | Person | database_record_unique_id |（可选；表:person） |
| `RJ09` | Expected Job | enum |（枚举:mdjc） |
| `RP10` | Person | database_record_unique_id |（可选；表:person） |
| `RJ10` | Expected Job | enum |（枚举:mdjc） |
| `RP11` | Person | database_record_unique_id |（可选；表:person） |
| `RJ11` | Expected Job | enum |（枚举:mdjc） |
| `RP12` | Person | database_record_unique_id |（可选；表:person） |
| `RJ12` | Expected Job | enum |（枚举:mdjc） |
| `RP13` | Person | database_record_unique_id |（可选；表:person） |
| `RJ13` | Expected Job | enum |（枚举:mdjc） |
| `RP14` | Person | database_record_unique_id |（可选；表:person） |
| `RJ14` | Expected Job | enum |（枚举:mdjc） |
| `RP15` | Person | database_record_unique_id |（可选；表:person） |
| `RJ15` | Expected Job | enum |（枚举:mdjc） |
| `RP16` | Person | database_record_unique_id |（可选；表:person） |
| `RJ16` | Expected Job | enum |（枚举:mdjc） |
| `RP17` | Person | database_record_unique_id |（可选；表:person） |
| `RJ17` | Expected Job | enum |（枚举:mdjc） |
| `RP18` | Person | database_record_unique_id |（可选；表:person） |
| `RJ18` | Expected Job | enum |（枚举:mdjc） |
| `RP19` | Person | database_record_unique_id |（可选；表:person） |
| `RJ19` | Expected Job | enum |（枚举:mdjc） |
| `RP20` | Person | database_record_unique_id |（可选；表:person） |
| `RJ20` | Expected Job | enum |（枚举:mdjc） |
| `RP21` | Person | database_record_unique_id |（可选；表:person） |
| `RJ21` | Expected Job | enum |（枚举:mdjc） |
| `RP22` | Person | database_record_unique_id |（可选；表:person） |
| `RJ22` | Expected Job | enum |（枚举:mdjc） |
| `RP23` | Person | database_record_unique_id |（可选；表:person） |
| `RJ23` | Expected Job | enum |（枚举:mdjc） |
| `RP24` | Person | database_record_unique_id |（可选；表:person） |
| `RJ24` | Expected Job | enum |（枚举:mdjc） |
| `RP25` | Person | database_record_unique_id |（可选；表:person） |
| `RJ25` | Expected Job | enum |（枚举:mdjc） |
| `RP26` | Person | database_record_unique_id |（可选；表:person） |
| `RJ26` | Expected Job | enum |（枚举:mdjc） |
| `RP27` | Person | database_record_unique_id |（可选；表:person） |
| `RJ27` | Expected Job | enum |（枚举:mdjc） |
| `RP28` | Person | database_record_unique_id |（可选；表:person） |
| `RJ28` | Expected Job | enum |（枚举:mdjc） |
| `RP29` | Person | database_record_unique_id |（可选；表:person） |
| `RJ29` | Expected Job | enum |（枚举:mdjc） |
| `RP30` | Person | database_record_unique_id |（可选；表:person） |
| `RJ30` | Expected Job | enum |（枚举:mdjc） |
| `RP31` | Person | database_record_unique_id |（可选；表:person） |
| `RJ31` | Expected Job | enum |（枚举:mdjc） |
| `RP32` | Person | database_record_unique_id |（可选；表:person） |
| `RJ32` | Expected Job | enum |（枚举:mdjc） |
| `RP33` | Person | database_record_unique_id |（可选；表:person） |
| `RJ33` | Expected Job | enum |（枚举:mdjc） |
| `RP34` | Person | database_record_unique_id |（可选；表:person） |
| `RJ34` | Expected Job | enum |（枚举:mdjc） |
| `RP35` | Person | database_record_unique_id |（可选；表:person） |
| `RJ35` | Expected Job | enum |（枚举:mdjc） |
| `RP36` | Person | database_record_unique_id |（可选；表:person） |
| `RJ36` | Expected Job | enum |（枚举:mdjc） |
| `RP37` | Person | database_record_unique_id |（可选；表:person） |
| `RJ37` | Expected Job | enum |（枚举:mdjc） |
| `RP38` | Person | database_record_unique_id |（可选；表:person） |
| `RJ38` | Expected Job | enum |（枚举:mdjc） |
| `RP39` | Person | database_record_unique_id |（可选；表:person） |
| `RJ39` | Expected Job | enum |（枚举:mdjc） |
| `RP40` | Person | database_record_unique_id |（可选；表:person） |
| `RJ40` | Expected Job | enum |（枚举:mdjc） |
| `RP41` | Person | database_record_unique_id |（可选；表:person） |
| `RJ41` | Expected Job | enum |（枚举:mdjc） |
| `RP42` | Person | database_record_unique_id |（可选；表:person） |
| `RJ42` | Expected Job | enum |（枚举:mdjc） |
| `RP43` | Person | database_record_unique_id |（可选；表:person） |
| `RJ43` | Expected Job | enum |（枚举:mdjc） |
| `RP44` | Person | database_record_unique_id |（可选；表:person） |
| `RJ44` | Expected Job | enum |（枚举:mdjc） |
| `RP45` | Person | database_record_unique_id |（可选；表:person） |
| `RJ45` | Expected Job | enum |（枚举:mdjc） |
| `RP46` | Person | database_record_unique_id |（可选；表:person） |
| `RJ46` | Expected Job | enum |（枚举:mdjc） |
| `RP47` | Person | database_record_unique_id |（可选；表:person） |
| `RJ47` | Expected Job | enum |（枚举:mdjc） |
| `RP48` | Person | database_record_unique_id |（可选；表:person） |
| `RJ48` | Expected Job | enum |（枚举:mdjc） |
| `RP64` | Person | database_record_unique_id |（可选；表:person） |
| `RJ64` | Expected Job | enum |（枚举:mdjc） |
| `Cmls` | Is MLS Club | boolean | |

### comp（记录标识 `comp`，255 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `DBvw` | — | enum | |
| `duni` | Unique ID | unique_id | |
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `EFBR` | Advanced Rules Field | string |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:competition） |
| `dAPw` | Name | string |（表:competition） |
| `cnam` | Name | string | |
| `csnm` | Short Name | string | |
| `c3ln` | Three Letter Name | string | |
| `cfcl` | Foreground Colour | colour | |
| `cbcl` | Background Colour | colour | |
| `ctcl` | Trim Colour | colour | |
| `cnti` | Nation | database_record_unique_id |（可选；表:nation） |
| `ccti` | Continent | database_record_unique_id |（可选；表:continent） |
| `PLgn` | Player Gender | enum | |
| `LAUC` | Lowest Official Category Allowed | enum |（可选；枚举:uoct） |
| `cpcm` | Parent Competition | database_record_unique_id |（可选；表:competition） |
| `cnor` | North Boundary (Regional Division) | database_record_unique_id |（可选；表:city） |
| `csou` | South Boundary (Regional Division) | database_record_unique_id |（可选；表:city） |
| `ceas` | East Boundary (Regional Division) | database_record_unique_id |（可选；表:city） |
| `cwes` | West Boundary (Regional Division) | database_record_unique_id |（可选；表:city） |
| `wbcl` | Winter Ball Colour | colour |（可选） |
| `wbst` | Winter Ball Start Date | date | |
| `wben` | Winter Ball End Date | date | |
| `VARt` | Video Assistant Referee | enum |（枚举:VART） |
| `VARv` | VAR - TV Matches Only | boolean | |
| `VARm` | VAR - From Stage Onwards (Main Stage Name) | database_record_unique_id |（表:stage_name） |
| `VARs` | VAR - From Stage Onwards (Sub Stage Name) | database_record_unique_id |（表:stage_name） |
| `VARd` | VAR - From Date | date | |
| `HKEt` | Uses Goal-line Technology | boolean | |
| `HKEv` | Uses Goal-line Technology - TV Matches Only | boolean | |
| `HKEm` | Uses Goal-line Technology - From Stage Onwards (Main Stage Name) | database_record_unique_id |（表:stage_name） |
| `HKEs` | Uses Goal-line Technology - From Stage Onwards (Sub Stage Name) | database_record_unique_id |（表:stage_name） |
| `HKEd` | Uses Goal-line Technology - From Date | date | |
| `crep` | Reputation | integer | |
| `CpRp` | Percentage Of Top Division Reputation (DEBUG) | integer |（只读；可选） |
| `CTty` | Trophy Type | enum | |
| `WpBn` | Band | integer |（只读；可选） |
| `IsAC` | Is Active Division (Exclude Parent Comps) | boolean | |
| `HsAR` | Has Advanced Rules | boolean |（只读） |
| `NoBR` | Broken Rules | integer |（只读） |
| `cuae` | Uses Extra Officials | boolean | |
| `csso` | Uses Seated Stadiums Only | boolean | |
| `cext` | Is Extinct | boolean | |
| `dbty` | Type | enum |（可选；枚举:cdbt） |
| `levl` | Competition Level | integer |（可选） |
| `cusn` | Uses Squad Numbers (Used for inactive competitions only) | boolean | |
| `culn` | Uses Team Long Names | boolean | |
| `cmnl` | Minimum Pitch Length | short_distance |（可选） |
| `cmnw` | Minimum Pitch Width | short_distance |（可选） |
| `cmxl` | Maximum Pitch Length | short_distance |（可选） |
| `cmxw` | Maximum Pitch Width | short_distance |（可选） |
| `cmtc` | Teams (This Year) | integer |（只读；可选） |
| `nytc` | Teams (Next Year) | integer |（只读；可选） |
| `ctms` | Teams | database_record_list |（表:team） |
| `CTMS` | Teams | database_record_list |（只读；表:team） |
| `Pcsp` | Star Player | enum |（枚举:cnst） |
| `Pcsk` | Star Player | enum |（枚举:cnst） |
| `Pcsf` | Regular Starter | enum |（枚举:cnst） |
| `Pcsr` | Squad Player | enum |（枚举:cnst） |
| `Pcsb` | Fringe Player | enum |（枚举:cnst） |
| `Pcsh` | Hot Prospect | enum |（枚举:cnst） |
| `Pcsy` | Youngster | enum |（枚举:cnst） |
| `Pcjm` | Manager | enum |（枚举:cnst） |
| `Pcja` | Assistant Manager | enum |（枚举:cnst） |
| `Pcjc` | Coach | enum |（枚举:cnst） |
| `Pcji` | Fitness Coach | enum |（枚举:cnst） |
| `Pcjg` | Goalkeeping Coach | enum |（枚举:cnst） |
| `Pcsc` | Set Piece Coach | enum |（枚举:cnst） |
| `Pcjy` | Youth Team Coach | enum |（枚举:cnst） |
| `Pcdf` | Director of football | enum |（枚举:cnst） |
| `Pctd` | Technical Director | enum |（枚举:cnst） |
| `Pchd` | Loan Manager | enum |（枚举:cnst） |
| `Pcda` | Data Analyst | enum |（枚举:cnst） |
| `Pcss` | Sports Scientist | enum |（枚举:cnst） |
| `Pcdr` | Doctor | enum |（枚举:cnst） |
| `Pcjs` | Scout | enum |（枚举:cnst） |
| `Pcjp` | Physio | enum |（枚举:cnst） |
| `sfCi` | Min Wage | cash |（可选） |
| `sfCx` | Max Wage | cash |（可选） |
| `ssCi` | Min Wage | cash |（可选） |
| `ssCx` | Max Wage | cash |（可选） |
| `syCi` | Min Wage | cash |（可选） |
| `syCx` | Max Wage | cash |（可选） |
| `sfMi` | Min Wage | cash |（可选） |
| `sfMx` | Max Wage | cash |（可选） |
| `ssMi` | Min Wage | cash |（可选） |
| `ssMx` | Max Wage | cash |（可选） |
| `syMi` | Min Wage | cash |（可选） |
| `syMx` | Max Wage | cash |（可选） |
| `sfSi` | Min Wage | cash |（可选） |
| `sfSx` | Max Wage | cash |（可选） |
| `sySi` | Min Wage | cash |（可选） |
| `sySx` | Max Wage | cash |（可选） |
| `Pfq0` | Frequency | enum | |
| `Pob0` | Obligatory | boolean | |
| `Pat0` | Manager Only | boolean | |
| `Pmn0` | Minimum Questions | integer | |
| `Pmx0` | Maximum Questions | integer | |
| `Pfq1` | Frequency | enum | |
| `Pob1` | Obligatory | boolean | |
| `Pat1` | Manager Only | boolean | |
| `Pmn1` | Minimum Questions | integer | |
| `Pmx1` | Maximum Questions | integer | |
| `Pfq2` | Frequency | enum | |
| `Pob2` | Obligatory | boolean | |
| `Pat2` | Manager Only | boolean | |
| `Pmn2` | Minimum Questions | integer | |
| `Pmx2` | Maximum Questions | integer | |
| `Pfq3` | Frequency | enum | |
| `Pob3` | Obligatory | boolean | |
| `Pat3` | Manager Only | boolean | |
| `Pmn3` | Minimum Questions | integer | |
| `Pmx3` | Maximum Questions | integer | |
| `Pfq4` | Frequency | enum | |
| `Pob4` | Obligatory | boolean | |
| `Pat4` | Manager Only | boolean | |
| `Pmn4` | Minimum Questions | integer | |
| `Pmx4` | Maximum Questions | integer | |
| `Pfq5` | Frequency | enum | |
| `Pob5` | Obligatory | boolean | |
| `Pat5` | Manager Only | boolean | |
| `Pmn5` | Minimum Questions | integer | |
| `Pmx5` | Maximum Questions | integer | |
| `cntm` | Teams For Next Season | database_record_list |（表:team） |
| `CNTM` | Teams For Next Season | database_record_list |（只读；表:team） |
| `otms` | Teams (Secondary Division) | database_record_list |（表:team） |
| `OTMS` | Teams (Secondary Division) | database_record_list |（只读；表:team） |
| `nsod` | Teams For Next Season (Secondary Division) | database_record_list |（表:team） |
| `NSOD` | Teams For Next Season (Secondary Division) | database_record_list |（只读；表:team） |
| `rgts` | Teams In Region | database_record_list |（只读；表:team） |
| `crgt` | Registered Teams | list | |
| 　　↳ 列表项字段（crgt） | | | |
| 　　`Ttea` | Team | database_record_unique_id |（可选；表:team） |
| 　　`nati` | Nation | database_record_unique_id |（只读；可选；表:nation） |
| 　　`year` | Year | integer |（可选） |
| 　　`info` | Info | integer |（可选） |
| `RsL0` | Level 1 Reserve Teams | integer |（只读） |
| `RsL0` | Level 1 Reserve Teams | integer |（只读） |
| `RsL1` | Level 2 Reserve Teams | integer |（只读） |
| `RsL2` | Level 3 Reserve Teams | integer |（只读） |
| `RsL3` | Level 4 Reserve Teams | integer |（只读） |
| `RsL4` | Level 5 Reserve Teams | integer |（只读） |
| `RsL5` | Level 6 Reserve Teams | integer |（只读） |
| `CRtm` | Reserve Teams | list |（只读） |
| 　　↳ 列表项字段（CRtm） | | | |
| 　　`Cclu` | Club | database_record_unique_id |（只读；可选；表:club） |
| 　　`Cdvi` | Division | database_record_unique_id |（只读；可选；表:competition） |
| 　　`Ttyp` | Team Type | enum |（只读；枚举:rstm） |
| 　　`Clri` | Local Region | database_record_unique_id |（只读；可选；表:local_region） |
| 　　`Ttea` | Team Created | database_record_unique_id |（可选；表:team） |
| 　　`Todo` | Division Entered In | database_record_unique_id |（可选；表:competition） |
| `CBWc` | Team | database_record_unique_id |（可选；表:team） |
| `CBWo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CBWf` | Team Goals | integer | |
| `CBWa` | Opposition Goals | integer | |
| `CBWd` | Date | date |（可选） |
| `CHSc` | Team | database_record_unique_id |（可选；表:team） |
| `CHSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CHSf` | Team Goals | integer | |
| `CHSa` | Opposition Goals | integer | |
| `CHSd` | Date | date |（可选） |
| `CGMp` | Player | database_record_unique_id |（可选；表:person） |
| `CGMn` | Player Name | string | |
| `CGMg` | Goals | integer | |
| `CGMc` | Team | database_record_unique_id |（可选；表:team） |
| `CGMo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CGMd` | Date | date |（可选） |
| `CWRc` | Team | database_record_unique_id |（可选；表:team） |
| `CWRg` | Games | integer | |
| `CWRs` | Start Date | date |（可选） |
| `CWRe` | End Date | date |（可选） |
| `CLRc` | Team | database_record_unique_id |（可选；表:team） |
| `CLRg` | Games | integer | |
| `CLRs` | Start Date | date |（可选） |
| `CLRe` | End Date | date |（可选） |
| `CWLc` | Team | database_record_unique_id |（可选；表:team） |
| `CWLg` | Games | integer | |
| `CWLs` | Start Date | date |（可选） |
| `CWLe` | End Date | date |（可选） |
| `CWWc` | Team | database_record_unique_id |（可选；表:team） |
| `CWWg` | Games | integer | |
| `CWWs` | Start Date | date |（可选） |
| `CWWe` | End Date | date |（可选） |
| `CWSc` | Team | database_record_unique_id |（可选；表:team） |
| `CWSg` | Games | integer | |
| `CWSs` | Start Date | date |（可选） |
| `CWSe` | End Date | date |（可选） |
| `CWCc` | Team | database_record_unique_id |（可选；表:team） |
| `CWCg` | Games | integer | |
| `CWCs` | Start Date | date |（可选） |
| `CWCe` | End Date | date |（可选） |
| `CHAc` | Team | database_record_unique_id |（可选；表:team） |
| `CHAa` | Highest Attendance | integer | |
| `CHAo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CHAd` | Date | date |（可选） |
| `CLAc` | Team | database_record_unique_id |（可选；表:team） |
| `CLAa` | Lowest Attendance | integer | |
| `CLAo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CLAd` | Date | date |（可选） |
| `CAAc` | Team | database_record_unique_id |（可选；表:team） |
| `CAAa` | Average Attendance | integer | |
| `CAAd` | Season Date | date | |
| `HCAa` | Average Attendance | integer | |
| `HCAd` | Season Date | date | |
| `LCAa` | Average Attendance | integer | |
| `LCAd` | Season Date | date | |
| `CMAp` | Player | database_record_unique_id |（可选；表:person） |
| `CMAn` | Player Name | string | |
| `CMAa` | Apps | integer | |
| `CMGp` | Player | database_record_unique_id |（可选；表:person） |
| `CMGn` | Player Name | string | |
| `CMGg` | Goals | integer | |
| `CMCp` | Player | database_record_unique_id |（可选；表:person） |
| `CMCn` | Player Name | string | |
| `CMCc` | Team | database_record_unique_id |（可选；表:team） |
| `CMCs` | Clean Sheets | integer | |
| `CMCd` | Season Date | date | |
| `CHGp` | Player | database_record_unique_id |（可选；表:person） |
| `CHGn` | Player Name | string | |
| `CHGt` | Club | database_record_unique_id |（可选；表:club） |
| `CHGg` | Goals | integer | |
| `CHGs` | Start Date | date |（可选） |
| `CHGe` | End Date | date |（可选） |
| `CYPp` | Player | database_record_unique_id |（可选；表:person） |
| `CYPn` | Player Name | string | |
| `CYPc` | Team | database_record_unique_id |（可选；表:team） |
| `CYPd` | Date Of Birth | date | |
| `CYPm` | Match Date | date | |
| `CYPo` | Opposition | database_record_unique_id |（可选；表:team） |
| `COPp` | Player | database_record_unique_id |（可选；表:person） |
| `COPn` | Player Name | string | |
| `COPc` | Team | database_record_unique_id |（可选；表:team） |
| `COPd` | Date Of Birth | date | |
| `COPm` | Match Date | date | |
| `COPo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CYSp` | Player | database_record_unique_id |（可选；表:person） |
| `CYSn` | Player Name | string | |
| `CYSc` | Team | database_record_unique_id |（可选；表:team） |
| `CYSd` | Date Of Birth | date | |
| `CYSm` | Match Date | date | |
| `CYSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `COPc` | Team | database_record_unique_id |（可选；表:team） |
| `COSp` | Player | database_record_unique_id |（可选；表:person） |
| `COSc` | Team | database_record_unique_id |（可选；表:team） |
| `COSn` | Player Name | string | |
| `COSd` | Date Of Birth | date | |
| `COSm` | Match Date | date | |
| `COSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CFGp` | Player | database_record_unique_id |（可选；表:person） |
| `CFGn` | Player Name | string | |
| `CFGc` | Team | database_record_unique_id |（可选；表:team） |
| `CFGo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CFGd` | Match Date | date | |
| `CFGs` | Seconds | integer | |
| `CtRq` | — | button | |
| `Cgcc` | — | button | |
| `AdHR` | — | button | |
| `Ctoa` | — | button | |
| `Ctua` | — | button | |
| `chst` | History | list | |
| 　　↳ 列表项字段（chst） | | | |
| 　　`year` | Year | integer | |
| 　　`chsy` | Start Year | integer | |
| 　　`chey` | End Year | integer | |
| 　　`pla1` | First Placed | database_record_unique_id |（可选；表:team） |
| 　　`pla2` | Second Placed | database_record_unique_id |（可选；表:team） |
| 　　`pla3` | Third Placed | database_record_unique_id |（可选；表:team） |
| 　　`plwn` | Playoff Winner | database_record_unique_id |（可选；表:team） |
| 　　`hst1` | Host Nation | database_record_unique_id |（可选；表:team） |
| 　　`hst2` | Host Nation | database_record_unique_id |（可选；表:team） |
| 　　`hst3` | Host Nation | database_record_unique_id |（可选；表:team） |
| 　　`host` | Hosts (Stadium) | database_record_unique_id |（可选；表:stadium） |
| 　　`stgn` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`yror` | Year Order | integer | |
| 　　`dtdc` | Date Decided | date | |
| 　　`sing` | Took Place In Single Year | boolean | |
| 　　`acro` | Took Place Across Years | boolean | |
| 　　`cnod` | No Data For Year | boolean | |
| 　　`cdnt` | Did Not Take Place | boolean | |
| 　　`cdnf` | Did Not Finish | boolean | |
| `AdLe` | Alternative Division Levels | list | |
| 　　↳ 列表项字段（AdLe） | | | |
| 　　`aLdL` | Competition Level | integer |（可选） |
| 　　`dLsY` | Start Year | integer |（可选） |
| 　　`dLeY` | End Year | integer |（可选） |
| `csap` | Average Points | list | |
| 　　↳ 列表项字段（csap） | | | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`gam1` | — | integer |（可选） |
| 　　`pts1` | — | integer |（可选） |
| 　　`gam2` | — | integer |（可选） |
| 　　`pts2` | — | integer |（可选） |
| 　　`gam3` | — | integer |（可选） |
| 　　`pts3` | — | integer |（可选） |
| `AXML` | Advanced Rules | list | |

### continent（记录标识 `cont`，16 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `DBvw` | — | enum | |
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:continent） |
| `Cnam` | Name | string | |
| `C3ln` | Three Letter Name | string |（max_len=3） |
| `Ccty` | Continentality Name | string | |
| `Cfdn` | Federation Name | string | |
| `Csfn` | Short Federation Name | string | |
| `Crgs` | Regional Strength | real | |
| `CTfc` | Foreground Colour | colour | |
| `CTbc` | Background Colour | colour | |
| `CTtc` | Trim Colour | colour | |
| `AXML` | Advanced Rules | list | |

### contract（记录标识 `CntF`，9 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `PFjo` | Job | enum |（枚举:mdjz） |
| `PFdt` | Date When Contract Signed | date | |
| `PFed` | Contract Expires | date | |
| `PFcs` | Contract Type | enum |（可选） |
| `PFwa` | Wage | cash | |
| `PFrc` | On Rolling Contract | boolean | |
| `PFms` | Squad Status | enum |（可选） |
| `PFsq` | Squad Number | integer |（可选） |
| `FTbl` | Competition Bonuses | list | |
| 　　↳ 列表项字段（FTbl） | | | |
| 　　`cbcp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`cbrl` | Ranking | enum |（可选） |
| 　　`cbms` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`cbss` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`cbch` | Cash | cash |（可选） |

### currency（记录标识 `curr`，7 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:currency） |
| `Cnam` | Name | string |（只读） |
| `Cexr` | Exchange Rate | real | |

### derby（记录标识 `drbr`，22 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:derby） |
| `Dnam` | Name | string | |
| `Dsnm` | Short Name | string | |
| `Danm` | Alternative Name | string | |
| `Dasn` | Alternative Short Name | string | |
| `Dtm1` | Team 1 | database_record_unique_id |（可选；表:team） |
| `Dtm2` | Team 2 | database_record_unique_id |（可选；表:team） |
| `Dfmd` | First Match Date | date | |
| `Dfmc` | First Match Competition | database_record_unique_id |（可选；表:competition） |
| `Dfms` | First Match Stadium | database_record_unique_id |（可选；表:stadium） |
| `Dfma` | First Match Attendance | integer |（可选） |
| `Dfg1` | First Match Team 1 Goals | integer |（可选） |
| `Dfg2` | First Match Team 2 Goals | integer |（可选） |
| `D1tw` | Team 1 Total Games Won | integer |（可选） |
| `D1td` | Team 1 Total Games Drawn | integer |（可选） |
| `D1tl` | Team 1 Total Games Lost | integer |（可选） |
| `Dwdr` | World Reputation | integer | |
| `Dntr` | National Reputation | integer | |

### description（记录标识 `dscr`，6 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:description） |
| `PTna` | Name | string |（只读） |

### injury（记录标识 `inju`，27 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:injury） |
| `Inam` | Name | string | |
| `Isnm` | Sentence Name | string | |
| `Imnd` | Minimum Days | integer | |
| `Iexd` | Extra Days | integer | |
| `Iiar` | Inactive Ratio | integer | |
| `Iocr` | Occurrence Ratio | real | |
| `Imip` | Match Injury Percentage | integer | |
| `Igpr` | Goalkeeper Percentage | integer |（可选） |
| `Icdp` | Central Defender Percentage | integer |（可选） |
| `Irec` | Recurring | boolean | |
| `Icon` | Contagious | boolean | |
| `icla` | Classification | enum | |
| `iscl` | Sub-Classification | enum | |
| `Icau` | Cause | multiple_enum | |
| `inSr` | Seriousness | enum | |
| `Iagr` | Age Rule | enum | |
| `Icms` | Season | enum | |
| `Ibph` | By Physio | boolean | |
| `Ibsp` | By Specialist | boolean | |
| `Ibin` | By Injection | boolean | |
| `Ibis` | By Isolation | boolean | |
| `Ibpg` | Allow To Play With Protective Equipment | boolean | |

### journalist（记录标识 `jour`，10 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `Jcem` | Current Employer | database_record_unique_id |（可选；表:media_source） |
| `Jsow` | Style Of Writing | enum |（可选） |
| `Jcex` | Experienced | boolean | |
| `Jccn` | Cunning | boolean | |
| `Jcnc` | Nice | boolean | |
| `Jcdh` | Dishonest | boolean | |
| `Jcit` | Ill Tempered | boolean | |
| `Jcdl` | Dull | boolean | |
| `Jhon` | Honesty | integer | |
| `Jcur` | Curiosity | integer | |

### language（记录标识 `lang`，12 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:language） |
| `Lnam` | Name | string | |
| `Linf` | Language Influence | integer | |
| `Ldff` | Language Difficulty | integer | |
| `Lnat` | Nation | database_record_unique_id |（可选；表:nation） |
| `Lfam` | Language Family | enum | |
| `Lgro` | Language Group | enum | |
| `Lsub` | Language Sub Group | enum | |

### local region（记录标识 `lcrg`，11 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:local_region） |
| `Lnam` | Name | string | |
| `Lnat` | Nation | database_record_unique_id |（可选；表:nation） |
| `Lpop` | Population | integer | |
| `Lwea` | Weather | database_record_unique_id |（可选；表:weather） |
| `Lcit` | Cities | database_record_list |（表:city） |
| `Lrll` | Languages | list | |
| 　　↳ 列表项字段（Lrll） | | | |
| 　　`Llgl` | Language | database_record_unique_id |（可选；表:language） |
| 　　`Llgp` | Percentage | integer | |

### media source（记录标识 `mdso`，22 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（只读；表:media_source） |
| `Mnam` | Name | string | |
| `Murl` | URL | string | |
| `Mhtg` | Hashtag | string | |
| `Mtyp` | Types | list | |
| 　　↳ 列表项字段（Mtyp） | | | |
| 　　`Mtyp` | Type | enum | |
| `Mper` | Period | enum | |
| `Mscp` | Scope | enum | |
| `Mnti` | Nations | database_record_list |（表:nation） |
| `Mcti` | Continent | database_record_unique_id |（可选；表:continent） |
| `Mcyi` | City | database_record_unique_id |（可选；表:city） |
| `Mrgi` | Local Region | database_record_list |（表:local_region） |
| `Mcli` | Clubs | list | |
| 　　↳ 列表项字段（Mcli） | | | |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`curl` | URL | string | |
| `Mcmi` | Competitions | database_record_list |（表:competition） |
| `Msty` | Style | enum | |
| `Mdlp` | Date Last Published | date |（可选） |
| `Misf` | Is Fake | boolean | |
| `Mapc` | Attends Press Conferences | boolean | |
| `Mlnm` | Linked Media | database_record_list |（表:media_source） |

### nation（记录标识 `nati`，346 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `DBvw` | — | enum | |
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `EFBR` | Advanced Rules Field | string |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:nation） |
| `Nnam` | Name | string | |
| `Nsnm` | Short Name | string | |
| `TCnn` | Nickname | string | |
| `TCht` | Hashtag | string | |
| `N3ln` | Three Letter Name | string |（max_len=3） |
| `Nnty` | Nationality Name | string | |
| `Nafy` | Year Association Formed | integer | |
| `NCTC` | Number Cities | integer | |
| `NCTB` | Number Valid Cities Of Birth | integer | |
| `Ncti` | Continent | database_record_unique_id |（只读；可选；表:continent） |
| `Nrgi` | Region | database_record_unique_id |（可选；表:region） |
| `ttcl` | Foreground Colour | colour | |
| `tbcl` | Background Colour | colour | |
| `Ncur` | Currency | database_record_unique_id |（可选；表:currency） |
| `Nnsi` | National Stadium | database_record_unique_id |（可选；表:stadium） |
| `Nrep` | Reputation | integer | |
| `Catd` | Attendance | integer | |
| `Cmna` | Minimum Attendance | integer | |
| `Cmxa` | Maximum Attendance | integer | |
| `Necf` | Economic Factor | integer | |
| `Nfap` | FA Financial Power | integer | |
| `Nygn` | Years To Gain Nationality | integer | |
| `Nndn` | Does Not Allow Dual Nationality | boolean | |
| `Numa` | Allow Multiple Assistant Managers | boolean | |
| `Nmya` | Max. Youth Age | integer | |
| `Ngct` | Gain Nationality Type | enum | |
| `Nsod` | State Of Development | enum | |
| `Ngim` | Game Importance | enum | |
| `Nffm` | Worldwide Governing Body Full Member | boolean | |
| `Nfay` | Year Affiliated | integer | |
| `Nfrp` | Ranking Points | integer | |
| `Nfdy` | Year Affiliated to Federation | integer | |
| `Neu1` | — | real | |
| `Neu2` | — | real | |
| `Neu3` | — | real | |
| `Neu4` | — | real | |
| `Neu5` | — | real | |
| `Neu6` | — | real | |
| `Neu7` | — | real | |
| `Neu8` | — | real | |
| `Neu9` | — | real | |
| `Ne10` | — | real | |
| `Ne11` | — | real | |
| `Nagr` | Agreements | list | |
| 　　↳ 列表项字段（Nagr） | | | |
| 　　`NGag` | Agreement | database_record_unique_id |（表:agreement） |
| 　　`NGsd` | Start Date | date |（可选） |
| 　　`NGed` | End Date | date |（可选） |
| `NYRt` | Youth Rating | integer | |
| `Natt` | Attacking | integer | |
| `Ndep` | Depth | integer | |
| `Ndir` | Directness | integer | |
| `Nflm` | Flamboyancy | integer | |
| `Nflx` | Flexibility | integer | |
| `Nfrl` | Free Roles | integer | |
| `Nmar` | Marking | integer | |
| `Noff` | Offside | integer | |
| `Nprs` | Pressing | integer | |
| `Nstb` | Sitting Back | integer | |
| `Ntpo` | Tempo | integer | |
| `Nupm` | Use of Playmaker | integer | |
| `TCrs` | Responsibilities | list | |
| 　　↳ 列表项字段（TCrs） | | | |
| 　　`PUnI` | Responsibility | enum |（可选） |
| 　　`PUnT` | Team Type | enum |（可选） |
| 　　`PUnP` | Person | database_record_unique_id |（可选；表:person） |
| 　　`PUnJ` | Expected Job | enum |（可选；枚举:ftjn） |
| `Nfpa` | FA Patience | integer | |
| `Nfml` | Foreign Manager Likelihood | integer | |
| `Nwid` | Width | integer | |
| `Nprf` | Preferred Formation | enum |（枚举:pfms） |
| `Nspf` | Second Preferred Formation | enum |（枚举:sfms） |
| `Ndfm` | Defensive Formation | enum |（枚举:dfms） |
| `Nafm` | Attacking Formation | enum |（枚举:afms） |
| `Nmni` | Manager | database_record_unique_id |（可选；表:person） |
| `Tcap` | Captain | database_record_unique_id |（可选；表:person） |
| `Tvcp` | Vice-Captain | database_record_unique_id |（可选；表:person） |
| `Nchi` | Coaches | list |（表:person） |
| `Nphi` | Medical Team | list |（表:person） |
| `Tko1` | Colours/Kits | list | |
| `Tkg1` | Colours/Kits | list | |
| `Tko2` | Colours/Kits | list | |
| `Tkg2` | Colours/Kits | list | |
| `Tko3` | Colours/Kits | list | |
| `Tkg3` | Colours/Kits | list | |
| `CBWo` | Opposition | database_record_unique_id |（可选；表:nation） |
| `CBWf` | Team Goals | integer |（可选） |
| `CBWa` | Opposition Goals | integer |（可选） |
| `CBWd` | Date | date |（可选） |
| `CBWc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CBDo` | Opposition | database_record_unique_id |（可选；表:nation） |
| `CBDf` | Team Goals | integer |（可选） |
| `CBDa` | Opposition Goals | integer |（可选） |
| `CBDd` | Date | date |（可选） |
| `CBDc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CHSo` | Opposition | database_record_unique_id |（可选；表:nation） |
| `CHSf` | Team Goals | integer |（可选） |
| `CHSa` | Opposition Goals | integer |（可选） |
| `CHSd` | Date | date |（可选） |
| `CHSc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CWRg` | Games | integer | |
| `CWRs` | Start Date | date |（可选） |
| `CWRe` | End Date | date |（可选） |
| `CLRg` | Games | integer | |
| `CLRs` | Start Date | date |（可选） |
| `CLRe` | End Date | date |（可选） |
| `CWLg` | Games | integer | |
| `CWLs` | Start Date | date |（可选） |
| `CWLe` | End Date | date |（可选） |
| `CWWg` | Games | integer | |
| `CWWs` | Start Date | date |（可选） |
| `CWWe` | End Date | date |（可选） |
| `CWSg` | Games | integer | |
| `CWSs` | Start Date | date |（可选） |
| `CWSe` | End Date | date |（可选） |
| `CWCg` | Games | integer | |
| `CWCs` | Start Date | date |（可选） |
| `CWCe` | End Date | date |（可选） |
| `CHAa` | Highest Attendance | integer |（可选） |
| `CHAo` | Opposition | database_record_unique_id |（可选；表:nation） |
| `CHAd` | Date | date |（可选） |
| `CHAc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CLAa` | Lowest Attendance | integer |（可选） |
| `CLAo` | Opposition | database_record_unique_id |（可选；表:nation） |
| `CLAd` | Date | date |（可选） |
| `CLAc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CMAp` | Player | database_record_unique_id |（可选；表:person） |
| `CMAn` | Player Name | string | |
| `CMAa` | Apps | integer | |
| `CMGp` | Player | database_record_unique_id |（可选；表:person） |
| `CMGn` | Player Name | string | |
| `CMGg` | Goals | integer | |
| `CMCp` | Player | database_record_unique_id |（可选；表:person） |
| `CMCn` | Player Name | string | |
| `CMCs` | Clean Sheets | integer | |
| `CMCd` | Season Date | date | |
| `CHGp` | Player | database_record_unique_id |（可选；表:person） |
| `CHGn` | Player Name | string | |
| `CHGc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CHGg` | Goals | integer | |
| `CYPp` | Player | database_record_unique_id |（可选；表:person） |
| `CYPn` | Player Name | string | |
| `CYPd` | Date Of Birth | date | |
| `CYPm` | Match Date | date | |
| `CYPo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CYPc` | Competition | database_record_unique_id |（可选；表:competition） |
| `COPp` | Player | database_record_unique_id |（可选；表:person） |
| `COPn` | Player Name | string | |
| `COPd` | Date Of Birth | date | |
| `COPm` | Match Date | date | |
| `COPo` | Opposition | database_record_unique_id |（可选；表:team） |
| `COPc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CYSp` | Player | database_record_unique_id |（可选；表:person） |
| `CYSn` | Player Name | string | |
| `CYSd` | Date Of Birth | date | |
| `CYSm` | Match Date | date | |
| `CYSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CYSc` | Competition | database_record_unique_id |（可选；表:competition） |
| `COSp` | Player | database_record_unique_id |（可选；表:person） |
| `COSn` | Player Name | string | |
| `COSd` | Date Of Birth | date | |
| `COSm` | Match Date | date | |
| `COSo` | Opposition | database_record_unique_id |（可选；表:team） |
| `COSc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CGMp` | Player | database_record_unique_id |（可选；表:person） |
| `CGMn` | Player Name | string | |
| `CGMg` | Goals | integer | |
| `CGMd` | Match Date | date | |
| `CGMo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CGMc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CGLp` | Player | database_record_unique_id |（可选；表:person） |
| `CGLn` | Player Name | string | |
| `CGLg` | Goals | integer | |
| `CGLd` | Match Date | date | |
| `CGLo` | Opposition | database_record_unique_id |（可选；表:team） |
| `CGLc` | Competition | database_record_unique_id |（可选；表:competition） |
| `CFGp` | Player | database_record_unique_id |（可选；表:person） |
| `CFGn` | Player Name | string | |
| `CFGo` | Opposition | database_record_unique_id |（可选；表:nation） |
| `CFGd` | Match Date | date | |
| `CFGm` | Competition | database_record_unique_id |（可选；表:competition） |
| `CFGs` | Seconds | integer | |
| `CHFp` | Player | database_record_unique_id |（可选；表:person） |
| `CHFn` | Player Name | string | |
| `CHFs` | Selling Club | database_record_unique_id |（可选；表:club） |
| `CHFf` | Fee | cash | |
| `CHFd` | Date | date | |
| `CHRp` | Player | database_record_unique_id |（可选；表:person） |
| `CHRn` | Player Name | string | |
| `CHRb` | Buying Club | database_record_unique_id |（可选；表:club） |
| `CHRf` | Fee | cash | |
| `CHRd` | Date | date | |
| `NGpe` | Player | database_record_unique_id |（可选；表:person） |
| `NGfn` | First Name | string | |
| `NGsn` | Second Name | string | |
| `NGgl` | Goals | integer | |
| `NApe` | Player | database_record_unique_id |（可选；表:person） |
| `NAfn` | First Name | string | |
| `NAsn` | Second Name | string | |
| `NAgl` | Apps | integer | |
| `NMEp` | Player | database_record_unique_id |（可选；表:person） |
| `NMEn` | Player Name | string | |
| `NMEs` | Selling Club | database_record_unique_id |（可选；表:club） |
| `NMEb` | Buying Club | database_record_unique_id |（可选；表:club） |
| `NMEf` | Fee | cash | |
| `NMEd` | Date | date | |
| `NHPp` | Player | database_record_unique_id |（可选；表:person） |
| `NHPn` | Player Name | string | |
| `NHPs` | Selling Club | database_record_unique_id |（可选；表:club） |
| `NHPb` | Buying Club | database_record_unique_id |（可选；表:club） |
| `NHPf` | Fee | cash | |
| `NHPd` | Date | date | |
| `NHRp` | Player | database_record_unique_id |（可选；表:person） |
| `NHRn` | Player Name | string | |
| `NHRs` | Selling Club | database_record_unique_id |（可选；表:club） |
| `NHRb` | Buying Club | database_record_unique_id |（可选；表:club） |
| `NHRf` | Fee | cash | |
| `NHRd` | Date | date | |
| `Nrvn` | Rival Nations | list | |
| 　　↳ 列表项字段（Nrvn） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`leve` | Level | integer | |
| `cwsd` | Current Transfer Window Start Date | date | |
| `cwed` | Current Transfer Window End Date | date | |
| `nwsd` | Next Transfer Window Start Date | date | |
| `nwed` | Next Transfer Window End Date | date | |
| `nhrl` | Has Rules | boolean | |
| `Nefr` | Nations Treated as EU | list | |
| 　　↳ 列表项字段（Nefr） | | | |
| 　　`nfrn` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`nfrc` | Continent | database_record_unique_id |（可选；表:continent） |
| 　　`fren` | Excluded Nation | database_record_unique_id |（可选；表:nation） |
| 　　`nfrr` | Region | database_record_unique_id |（可选；表:region） |
| 　　`nfra` | Agreement | database_record_unique_id |（可选；表:agreement） |
| 　　`stdt` | Start Date | date |（可选） |
| 　　`endt` | End Date | date |（可选） |
| `Nnfr` | Nations Treated as Non-Foreign | list | |
| 　　↳ 列表项字段（Nnfr） | | | |
| 　　`nfrn` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`nfrc` | Continent | database_record_unique_id |（可选；表:continent） |
| 　　`fren` | Excluded Nation | database_record_unique_id |（可选；表:nation） |
| 　　`nfrr` | Region | database_record_unique_id |（可选；表:region） |
| 　　`nfra` | Agreement | database_record_unique_id |（可选；表:agreement） |
| 　　`stdt` | Start Date | date |（可选） |
| 　　`endt` | End Date | date |（可选） |
| `Nntp` | Nation Transfer Preferences | list | |
| 　　↳ 列表项字段（Nntp） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`rati` | Rating | enum | |
| 　　`sckn` | Scouting Knowledge | enum | |
| 　　`mina` | Minimum Age | integer | |
| 　　`maxa` | Maximum Age | integer | |
| 　　`affl` | Affiliation Frequency | enum |（可选） |
| `Nctp` | Continent Transfer Preferences | list | |
| 　　↳ 列表项字段（Nctp） | | | |
| 　　`cont` | Continent | database_record_unique_id |（可选；表:continent） |
| 　　`rati` | Rating | integer | |
| 　　`mina` | Minimum Age | integer | |
| 　　`maxa` | Maximum Age | integer | |
| 　　`affl` | Affiliation Frequency | enum |（可选） |
| `Nrtp` | Region Transfer Preferences | list | |
| 　　↳ 列表项字段（Nrtp） | | | |
| 　　`regi` | Region | database_record_unique_id |（可选；表:region） |
| 　　`rati` | Rating | integer | |
| 　　`mina` | Minimum Age | integer | |
| 　　`maxa` | Maximum Age | integer | |
| 　　`affl` | Affiliation Frequency | enum |（可选） |
| `Nlns` | Languages | list | |
| 　　↳ 列表项字段（Nlns） | | | |
| 　　`lang` | Language | database_record_unique_id |（表:language） |
| 　　`perc` | Percentage | integer | |
| `NTRv` | Transfer Values | list | |
| 　　↳ 列表项字段（NTRv） | | | |
| 　　`repu` | Reputation Range | enum |（枚举:crrp） |
| 　　`valu` | Amount | cash | |
| `NWGv` | Weekly Wage Values | list | |
| 　　↳ 列表项字段（NWGv） | | | |
| 　　`repu` | Reputation Range | enum |（枚举:crrp） |
| 　　`valu` | Amount | cash | |
| `NSps` | Sponsorship | list | |
| 　　↳ 列表项字段（NSps） | | | |
| 　　`repu` | Reputation Range | enum |（枚举:crrp） |
| 　　`valu` | Amount | cash | |
| `NCro` | Competition Reputation Overrides | list | |
| 　　↳ 列表项字段（NCro） | | | |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`crep` | Reputation | integer | |
| `Ntxr` | Tax Rules | list | |
| 　　↳ 列表项字段（Ntxr） | | | |
| 　　`lowa` | Lower Amount | cash | |
| 　　`uppa` | Upper Amount | cash | |
| 　　`capa` | Capped Amount | cash |（可选） |
| 　　`perc` | Percentage | real | |
| 　　`txty` | Type | enum | |
| 　　`ppty` | Person Type | enum | |
| 　　`year` | Year | integer | |
| 　　`fram` | Time Frame (Years) | integer |（可选） |
| 　　`leve` | Division Level | integer |（可选） |
| `Nfmp` | Famous Players | list | |
| 　　↳ 列表项字段（Nfmp） | | | |
| 　　`pers` | Player | database_record_unique_id |（可选；表:person） |
| 　　`desc` | Description | enum | |
| 　　`heig` | Height | enum | |
| 　　`side` | Side | enum | |
| 　　`perm` | Permanent | boolean | |
| 　　`rtng` | Rating | integer | |
| `Nftb` | Future Board Takeover Regens | list | |
| 　　↳ 列表项字段（Nftb） | | | |
| 　　`NbPi` | Buyer | database_record_unique_id |（可选；表:person） |
| 　　`NpFn` | First Name | string | |
| 　　`NpSn` | Second Name | string | |
| 　　`NbPd` | Date Of Birth | date | |
| 　　`NbPn` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`NbFt` | Favourite Club Name | database_record_unique_id |（可选；表:club） |
| 　　`NbCn` | Company Name | string | |
| `Calt` | Alternative Stadiums | list | |
| 　　↳ 列表项字段（Calt） | | | |
| 　　`cmid` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`stid` | Stadium | database_record_unique_id |（可选；表:stadium） |
| `RP00` | Person | database_record_unique_id |（可选；表:person） |
| `RJ00` | Expected Job | enum |（枚举:mdjc） |
| `RP01` | Person | database_record_unique_id |（可选；表:person） |
| `RJ01` | Expected Job | enum |（枚举:mdjc） |
| `RP02` | Person | database_record_unique_id |（可选；表:person） |
| `RJ02` | Expected Job | enum |（枚举:mdjc） |
| `RP03` | Person | database_record_unique_id |（可选；表:person） |
| `RJ03` | Expected Job | enum |（枚举:mdjc） |
| `RP04` | Person | database_record_unique_id |（可选；表:person） |
| `RJ04` | Expected Job | enum |（枚举:mdjc） |
| `RP05` | Person | database_record_unique_id |（可选；表:person） |
| `RJ05` | Expected Job | enum |（枚举:mdjc） |
| `RP06` | Person | database_record_unique_id |（可选；表:person） |
| `RJ06` | Expected Job | enum |（枚举:mdjc） |
| `RP07` | Person | database_record_unique_id |（可选；表:person） |
| `RJ07` | Expected Job | enum |（枚举:mdjc） |
| `RP08` | Person | database_record_unique_id |（可选；表:person） |
| `RJ08` | Expected Job | enum |（枚举:mdjc） |
| `RP09` | Person | database_record_unique_id |（可选；表:person） |
| `RJ09` | Expected Job | enum |（枚举:mdjc） |
| `RP10` | Person | database_record_unique_id |（可选；表:person） |
| `RJ10` | Expected Job | enum |（枚举:mdjc） |
| `RP11` | Person | database_record_unique_id |（可选；表:person） |
| `RJ11` | Expected Job | enum |（枚举:mdjc） |
| `RP12` | Person | database_record_unique_id |（可选；表:person） |
| `RJ12` | Expected Job | enum |（枚举:mdjc） |
| `RP13` | Person | database_record_unique_id |（可选；表:person） |
| `RJ13` | Expected Job | enum |（枚举:mdjc） |
| `RP14` | Person | database_record_unique_id |（可选；表:person） |
| `RJ14` | Expected Job | enum |（枚举:mdjc） |
| `RP15` | Person | database_record_unique_id |（可选；表:person） |
| `RJ15` | Expected Job | enum |（枚举:mdjc） |
| `RP16` | Person | database_record_unique_id |（可选；表:person） |
| `RJ16` | Expected Job | enum |（枚举:mdjc） |
| `RP17` | Person | database_record_unique_id |（可选；表:person） |
| `RJ17` | Expected Job | enum |（枚举:mdjc） |
| `RP18` | Person | database_record_unique_id |（可选；表:person） |
| `RJ18` | Expected Job | enum |（枚举:mdjc） |
| `RP19` | Person | database_record_unique_id |（可选；表:person） |
| `RJ19` | Expected Job | enum |（枚举:mdjc） |
| `RP20` | Person | database_record_unique_id |（可选；表:person） |
| `RJ20` | Expected Job | enum |（枚举:mdjc） |
| `RP21` | Person | database_record_unique_id |（可选；表:person） |
| `RJ21` | Expected Job | enum |（枚举:mdjc） |
| `RP22` | Person | database_record_unique_id |（可选；表:person） |
| `RJ22` | Expected Job | enum |（枚举:mdjc） |
| `RP23` | Person | database_record_unique_id |（可选；表:person） |
| `RJ23` | Expected Job | enum |（枚举:mdjc） |
| `RP24` | Person | database_record_unique_id |（可选；表:person） |
| `RJ24` | Expected Job | enum |（枚举:mdjc） |
| `RP25` | Person | database_record_unique_id |（可选；表:person） |
| `RJ25` | Expected Job | enum |（枚举:mdjc） |
| `RP26` | Person | database_record_unique_id |（可选；表:person） |
| `RJ26` | Expected Job | enum |（枚举:mdjc） |
| `RP27` | Person | database_record_unique_id |（可选；表:person） |
| `RJ27` | Expected Job | enum |（枚举:mdjc） |
| `RP28` | Person | database_record_unique_id |（可选；表:person） |
| `RJ28` | Expected Job | enum |（枚举:mdjc） |
| `RP29` | Person | database_record_unique_id |（可选；表:person） |
| `RJ29` | Expected Job | enum |（枚举:mdjc） |
| `RP30` | Person | database_record_unique_id |（可选；表:person） |
| `RJ30` | Expected Job | enum |（枚举:mdjc） |
| `RP31` | Person | database_record_unique_id |（可选；表:person） |
| `RJ31` | Expected Job | enum |（枚举:mdjc） |
| `RP32` | Person | database_record_unique_id |（可选；表:person） |
| `RJ32` | Expected Job | enum |（枚举:mdjc） |
| `RP33` | Person | database_record_unique_id |（可选；表:person） |
| `RJ33` | Expected Job | enum |（枚举:mdjc） |
| `RP34` | Person | database_record_unique_id |（可选；表:person） |
| `RJ34` | Expected Job | enum |（枚举:mdjc） |
| `RP35` | Person | database_record_unique_id |（可选；表:person） |
| `RJ35` | Expected Job | enum |（枚举:mdjc） |
| `RP36` | Person | database_record_unique_id |（可选；表:person） |
| `RJ36` | Expected Job | enum |（枚举:mdjc） |
| `RP37` | Person | database_record_unique_id |（可选；表:person） |
| `RJ37` | Expected Job | enum |（枚举:mdjc） |
| `RP38` | Person | database_record_unique_id |（可选；表:person） |
| `RJ38` | Expected Job | enum |（枚举:mdjc） |
| `RP39` | Person | database_record_unique_id |（可选；表:person） |
| `RJ39` | Expected Job | enum |（枚举:mdjc） |
| `RP40` | Person | database_record_unique_id |（可选；表:person） |
| `RJ40` | Expected Job | enum |（枚举:mdjc） |
| `RP41` | Person | database_record_unique_id |（可选；表:person） |
| `RJ41` | Expected Job | enum |（枚举:mdjc） |
| `RP42` | Person | database_record_unique_id |（可选；表:person） |
| `RJ42` | Expected Job | enum |（枚举:mdjc） |
| `RP43` | Person | database_record_unique_id |（可选；表:person） |
| `RJ43` | Expected Job | enum |（枚举:mdjc） |
| `RP44` | Person | database_record_unique_id |（可选；表:person） |
| `RJ44` | Expected Job | enum |（枚举:mdjc） |
| `RP45` | Person | database_record_unique_id |（可选；表:person） |
| `RJ45` | Expected Job | enum |（枚举:mdjc） |
| `RP46` | Person | database_record_unique_id |（可选；表:person） |
| `RJ46` | Expected Job | enum |（枚举:mdjc） |
| `RP47` | Person | database_record_unique_id |（可选；表:person） |
| `RJ47` | Expected Job | enum |（枚举:mdjc） |
| `RP48` | Person | database_record_unique_id |（可选；表:person） |
| `RJ48` | Expected Job | enum |（枚举:mdjc） |
| `EDsd` | Start Date | date | |
| `EDed` | End Date | date | |
| `EDdo` | Show Domestic Dates | boolean | |
| `EDcc` | Show Club Continental Dates | boolean | |
| `EDin` | Show International Dates | boolean | |
| `EDif` | Show International Finals Dates | boolean | |
| `EDal` | Show All Dates | boolean | |
| `EDsr` | Show Stadiums | boolean | |
| `EDfx` | Fixture Dates | list | |
| 　　↳ 列表项字段（EDfx） | | | |
| 　　`date` | Date | date | |
| 　　`day_of_week` | Day Of Week | day_of_week | |
| 　　`time` | Time | time |（可选） |
| 　　`stadium_rules` | Stadium | enum |（可选；枚举:nstr） |
| 　　`text` | Description | string | |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| `Tchl` | Team Cup History | list | |
| 　　↳ 列表项字段（Tchl） | | | |
| 　　`tchc` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`styr` | Start Year | integer | |
| 　　`edyr` | End Year | integer | |
| 　　`mstn` | Last Stage | database_record_unique_id |（可选；表:stage_name） |
| 　　`sstn` | Last Sub-Stage | database_record_unique_id |（可选；表:stage_name） |
| 　　`dbrt` | Result | enum |（可选） |
| 　　`posi` | Position Achieved | integer |（可选） |
| 　　`cquf` | Competition Qualified For | database_record_unique_id |（可选；表:competition） |
| 　　`tcop` | Opposition | database_record_unique_id |（可选；表:team） |
| `EDsc` | Schedule | list | |
| 　　↳ 列表项字段（EDsc） | | | |
| 　　`date` | Date | date | |
| 　　`day_of_week` | Day Of Week | day_of_week | |
| 　　`time` | Time | time | |
| 　　`stadium_rules` | Stadium | enum |（可选；枚举:nstr） |
| 　　`competition` | Competition | string | |
| 　　`text` | Description | string | |
| `AXML` | Advanced Rules | list | |

### non player（记录标识 `nnpl`，129 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `EDpr` | Tactical Roles | list | |
| 　　↳ 列表项字段（EDpr） | | | |
| 　　`PRDp` | Position | enum |（枚举:Posi） |
| 　　`PRDr` | Role | enum |（枚举:nprl） |
| `Ncra` | Current Ability | integer | |
| `Npta` | Potential Ability | integer | |
| `NRCA` | Recommended Current Ability | integer | |
| `NRCJ` | Recommended Current Ability - Job Role | enum |（枚举:jbrl） |
| `Ncrr` | Current Reputation | integer | |
| `Nhmr` | Home Reputation | integer | |
| `Nwrr` | World Reputation | integer | |
| `NSCR` | Game Reputations (Scaled Up To 10000) | string |（只读） |
| `NPAT` | All Attributes | list | |
| 　　↳ 列表项字段（NPAT） | | | |
| 　　`name` | Attribute | string |（只读） |
| 　　`valu` | Value | integer | |
| 　　`weig` | Weighting | real |（只读） |
| 　　`cont` | Controlled Attribute | real |（只读） |
| 　　`cond` | Controlled Attribute Difference | real |（只读） |
| `NDat` | Attacking | integer | |
| `NDdp` | Depth | integer | |
| `NDde` | Determination | integer | |
| `NDdi` | Directness | integer | |
| `NDda` | Physicality Of Play | integer | |
| `NDfm` | Flamboyancy | integer | |
| `NDfx` | Flexibility | integer | |
| `NDpr` | Pressing | integer | |
| `NDtk` | Tactical Knowledge | integer | |
| `NDto` | Tempo | integer | |
| `NDwd` | Width | integer | |
| `Nppf` | Preferred Formation | enum |（枚举:pfms） |
| `Npsf` | Second Preferred Formation | enum |（枚举:sfms） |
| `Npdf` | Defensive Formation | enum |（枚举:dfms） |
| `Npaf` | Attacking Formation | enum |（枚举:afms） |
| `Npcs` | Coaching Style | enum | |
| `SPdt` | Preferred Set Piece Delivery Type | enum | |
| `SPpd` | Preferred Set Piece Post Defence | enum | |
| `SPaf` | Preferred Set Piece Delivery Target | enum | |
| `SPDm` | Preferred Set Piece Defensive Marking | enum | |
| `SPan` | Preferred Set Piece Attacking Numbers | enum | |
| `SPdn` | Preferred Set Piece Defensive Numbers | enum | |
| `NpBs` | Ban - Start Date | date | |
| `NpBe` | Ban - End Date | date | |
| `NDbp` | Buying Players | integer | |
| `NDec` | Eccentricity | integer | |
| `NDht` | Hardness of Training | integer | |
| `NDja` | Judging Player Ability | integer | |
| `NDjp` | Judging Player Potential | integer | |
| `NDjd` | Judging Player Data[comment - Fr 21119 Judging Player Data; Data Analyst Attribute] | integer | |
| `NDjs` | Judging Staff Ability | integer | |
| `NDld` | Level Of Discipline | integer | |
| `NDmm` | People Management | integer | |
| `NDmg` | Mind Games | integer | |
| `NDmo` | Motivating | integer | |
| `NDvr` | Versatility | integer | |
| `NDsr` | Squad Rotation | integer | |
| `NDwy` | Working With Youngsters | integer | |
| `NDca` | Coaching Attacking | integer | |
| `NDdf` | Coaching Defending | integer | |
| `NDfi` | Coaching Fitness | integer | |
| `NDgd` | Coaching GK Distribution | integer | |
| `NDgh` | Coaching GK Handling | integer | |
| `NDgs` | Coaching GK Shot Stopping | integer | |
| `NDmn` | Coaching Mental | integer | |
| `NDtc` | Coaching Tactical | integer | |
| `NDth` | Coaching Technical | integer | |
| `NDsp` | Coaching Set Pieces | integer | |
| `NDbs` | Business | integer | |
| `NNeg` | Negotiating | integer | |
| `NDin` | Interference | integer | |
| `NDpt` | Patience | integer | |
| `NDrs` | Resources | integer | |
| `NDph` | Physiotherapy | integer | |
| `NDim` | Sports Science | integer | |
| `Nsbc` | Board Confidence | integer | |
| `Nsfc` | Fan Confidence | integer | |
| `NT01` | Signs Domestic Based Players | integer |（可选） |
| `NT02` | Spends A Lot On Youth Signings | integer |（可选） |
| `NT03` | Signs A Lot Of Youth Players | integer |（可选） |
| `NT93` | Signs U22 Players For The First Team | integer |（可选） |
| `NT04` | Signs U24 Players For The First Team | integer |（可选） |
| `NT05` | Uses Budget On One Player | integer |（可选） |
| `NT06` | Has A Large Senior Squad | integer |（可选） |
| `NT15` | Will Use Young Players In Low Priority Cup Matches | integer |（可选） |
| `NT16` | Select a substitute Goalkeeper | integer |（可选） |
| `NT17` | Will Make Early Tactical Changes | integer |（可选） |
| `NT19` | Will Fit Players Into Preferred Tactic | integer |（可选） |
| `NT21` | Will Use Counter-Attacking | integer |（可选） |
| `NT22` | Domestic Player Bias for National Team | integer |（可选） |
| `NT24` | Signs Lower League Players | integer |（可选） |
| `NT66` | Signs Players For Second Team | integer |（可选） |
| `NT67` | Loans Out Hot Prospects | integer |（可选） |
| `NT25` | Tendency to use Loan Market | integer |（可选） |
| `NT27` | Hires Experienced Managers | integer |（可选） |
| `NT30` | Hires Attacking Managers | integer |（可选） |
| `NT33` | Hires Manager from Within Club | integer |（可选） |
| `NT34` | Hires Young Managers | integer |（可选） |
| `NT35` | Hires Former Players as Managers | integer |（可选） |
| `NT36` | Hires Managers from same Nation as Club | integer |（可选） |
| `NT37` | Hires Managers from same Nation as Chairman | integer |（可选） |
| `NT38` | Tendency to rely on Set Pieces | integer |（可选） |
| `NT39` | Hires Director of Football for First Team | integer |（可选） |
| `NT40` | Hires Director of Football for Youth Team | integer |（可选） |
| `NT48` | Gesture: Gets Crowd Going | integer |（可选） |
| `NT49` | Gesture: Argues With Officials | integer |（可选） |
| `NT50` | Gesture: Sits Quietly | integer |（可选） |
| `NT51` | Gesture: Roams Technical Area | integer |（可选） |
| `NT52` | Gesture: Sits In Stands | integer |（可选） |
| `NT53` | Attire: Suit | integer |（可选） |
| `NT54` | Attire: Tracksuit | integer |（可选） |
| `NT55` | Attire: Casual | integer |（可选） |
| `NT57` | Operate without an Assistant Manager | integer |（可选） |
| `NT58` | Pay fees upfront | integer |（可选） |
| `NT59` | Target high-profile signings | integer |（可选） |
| `NT60` | Offer high Promotion wage percentage increases | integer |（可选） |
| `NT61` | Offer high Relegation wage percentage decreases | integer |（可选） |
| `NT62` | Have a willingness to work in the lower leagues | integer |（可选） |
| `NT63` | Uses Non First Team Keeper for Domestic Cup Games | integer |（可选） |
| `NT64` | Is Frugal with Transfer Budget | integer |（可选） |
| `NT65` | Uses Non First Team Keeper for Continental Cup Games | integer |（可选） |
| `NT69` | Doesn't use Data Analysts | integer |（可选） |
| `NT75` | Allow creative freedom | integer |（可选） |
| `NT76` | Will use man-marking | integer |（可选） |
| `NT77` | Will use offside trap | integer |（可选） |
| `NT78` | Will sit back and defend a lead | integer |（可选） |
| `NT79` | Will use subs | integer |（可选） |
| `NT89` | Will focus play down flanks | integer |（可选） |
| `NT82` | Will look for overlaps | integer |（可选） |
| `NT81` | Will look for underlaps | integer |（可选） |
| `NT85` | Will look to play out of defence | integer |（可选） |
| `NT80` | Will use crosses | integer |（可选） |
| `NT84` | Will work the ball into the box | integer |（可选） |
| `NT91` | Will counter-press | integer |（可选） |
| `NT90` | Will press intensely | integer |（可选） |
| `NT87` | Will try to prevent crosses | integer |（可选） |
| `NT94` | Influenced by supporters | integer |（可选） |
| `NT96` | Delegates to a Set Piece Coach | integer |（可选） |
| `NRLS` | Role Scores | list | |
| 　　↳ 列表项字段（NRLS） | | | |
| 　　`jobr` | Role | enum |（只读；枚举:jbrl） |
| 　　`scor` | Recommended Current Ability | integer |（只读） |

### official（记录标识 `offc`，16 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `Ocra` | Current Ability | integer | |
| `Opta` | Potential Ability | integer | |
| `Orep` | Reputation | integer | |
| `OfUC` | European Category | enum |（枚举:uoct） |
| `Offo` | Elite List Official | boolean | |
| `Ocno` | Continental Official | boolean | |
| `Oalf` | Allowing Flow | integer | |
| `Odis` | Discipline | integer | |
| `Oimm` | Important Matches | integer | |
| `Oprs` | Pressure | integer | |
| `Oref` | Refereeing | integer | |
| `Orun` | Running Line | integer | |
| `Otkp` | Time Keeping | integer | |
| `Octi` | City | database_record_unique_id |（可选；表:city） |
| `Ocar` | Competitions As Referee | database_record_list |（表:competition） |
| `Ocaa` | Competitions As Assistant | database_record_list |（表:competition） |

### person name（记录标识 `prnm`，9 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `dbnm` | Name | string |（只读） |
| `Pife` | — | boolean |（只读） |
| `Pnti` | — | database_record_unique_id |（只读；可选；表:nation） |
| `Pnti` | — | database_record_unique_id |（只读；表:nation） |
| `Plcr` | — | database_record_unique_id |（只读；表:local_region） |
| `Peth` | — | enum |（只读；枚举:ethn） |
| `Pcou` | — | integer |（只读） |
| `Pufr` | — | boolean |（只读） |
| `Pabb` | — | boolean |（只读） |

### person（记录标识 `pers`，271 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `ReAR` | Retained For Active Leagues | boolean |（只读） |
| `PeTR` | People To Randomise | boolean |（只读） |
| `Pfna` | First Name | string | |
| `Psna` | Second Name | string | |
| `Pcna` | Common Name | string | |
| `PAfn` | Translated First Name | string |（只读） |
| `PAna` | Translated Second Name | string |（只读） |
| `PAcn` | Translated Common Name | string |（只读） |
| `PnRV` | Full Name | string | |
| `Pfln` | Full Name | string | |
| `PCDB` | Visible | boolean | |
| `dbnm` | Name | string |（表:person） |
| `Ptyp` | Person Type | enum | |
| `Pife` | Gender | enum | |
| `PFCS` | Forced Date For Initial Contract | date | |
| `Pdob` | Date Of Birth | date | |
| `PhEb` | Is Earliest Date Of Birth | boolean | |
| `Peth` | Ethnicity | enum |（枚举:ethn） |
| `Phcl` | Hair Colour | enum | |
| `Phce` | Hair Colour Example | colour | |
| `Phln` | Hair Length | enum | |
| `Pskt` | Skin Tone | enum | |
| `Pske` | Skin Tone Example | colour | |
| `Phes` | Height | integer | |
| `Pwes` | Weight | integer | |
| `Page` | Age | integer | |
| `Pcbi` | City Of Birth | database_record_unique_id |（可选；表:city） |
| `Prbi` | Region Of Birth | database_record_unique_id |（只读；可选；表:local_region） |
| `Pnbi` | Nation Of Birth | database_record_unique_id |（只读；可选；表:nation） |
| `Pnti` | Nation | database_record_unique_id |（可选；表:nation） |
| `Pbni` | Based Nation | database_record_unique_id |（只读；可选；表:nation） |
| `Pdvi` | Division | database_record_unique_id |（只读；可选；表:competition） |
| `Pagt` | Agent | database_record_unique_id |（可选；表:person） |
| `Pahd` | Agent Hired Date | date | |
| `Pdfn` | Declared For Nation | boolean | |
| `Pdny` | Declared For Nation | database_record_unique_id |（可选；表:nation） |
| `Pndf` | Nation Declared For | database_record_unique_id |（只读；可选；表:nation） |
| `PnrI` | Nationality Info | enum | |
| `Pndy` | Nation Declared For At Youth Level | database_record_unique_id |（可选；表:nation） |
| `Prid` | International Retirement | boolean | |
| `Pird` | International Retirement Date | date | |
| `Pslr` | Retiring After Spell At Current Club | boolean | |
| `P2ni` | Second Nations | database_record_list |（表:nation） |
| `PNRs` | Second Nations | list | |
| 　　↳ 列表项字段（PNRs） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`ntin` | Nationality Info | enum | |
| `Piap` | International Apps | integer | |
| `Pigl` | International Goals | integer | |
| `Puia` | U21 International Apps | integer | |
| `Puig` | U21 International Goals | integer | |
| `Pidd` | International Debut Date | date | |
| `PIDo` | International Debut Against | database_record_unique_id |（可选；表:nation） |
| `Pigd` | Date Of First International Goal | date | |
| `PIGo` | First International Goal Against | database_record_unique_id |（可选；表:nation） |
| `Tdph` | — | button | |
| `TSHR` | — | button | |
| `Tdpd` | — | button | |
| `Tspt` | — | button | |
| `RRND` | — | button | |
| `GOcs` | — | button | |
| `MYpc` | Max Years For Playing Contract At Club | integer | |
| `Pcti` | Club | database_record_unique_id |（可选；表:team） |
| `PCJO` | Job | enum |（枚举:mdbj） |
| `PSJO` | Secondary Job | enum |（枚举:mdjz） |
| `Ptaj` | Club | database_record_unique_id |（表:team） |
| `Pcjd` | Date Joined | date | |
| `PCNj` | Date When Moved To Based Nation | date | |
| `Pcsd` | Date Last Contract Signed | date | |
| `Pcex` | Contract Expires | date | |
| `PFTa` | First Full-Time Contract Age | integer |（可选） |
| `PcHC` | Has Contract | boolean | |
| `Pces` | Contract Type | enum | |
| `EDap` | Asking Price | cash |（只读） |
| `Pcwg` | Wage | cash | |
| `Pirc` | On Rolling Contract | boolean | |
| `PMsq` | Squad Status | enum | |
| `Psnu` | Squad Number | integer |（可选） |
| `Ppsq` | Preferred Squad Number | integer |（可选） |
| `Pcap` | Appearance Fee | cash | |
| `Pcgb` | Goal Bonus | cash | |
| `PcAb` | Assist Bonus | cash | |
| `Pccb` | Clean Sheet Bonus | cash | |
| `Ptyb` | Team Of The Year Bonus (Division) | cash | |
| `Pusb` | Unused Substitute Fee | cash | |
| `Ptgs` | Top Goalscorer Bonus (Division) | cash | |
| `Picb` | International Cap Bonus | cash | |
| `Pcpi` | Promotion Wage Rise | integer |（可选） |
| `Ptpi` | — | integer |（可选） |
| `Pcrd` | Relegation Wage Drop | integer |（可选） |
| `Ptrd` | — | integer |（可选） |
| `Pywi` | Yearly Wage Rise | integer |（可选） |
| `Prrf` | Relegation Release Clause | cash |（可选） |
| `Pnpr` | Non Promotion Release Clause | cash |（可选） |
| `Psof` | Sell On Fee Percentage | integer |（可选） |
| `Psfp` | Sell On Fee Profit Percentage | integer |（可选） |
| `Psfc` | Sell On Fee Profit Percentage - Original Transfer Fee | cash | |
| `Pfag` | Seasonal Landmark Goal Bonus | cash | |
| `Pfgg` | Seasonal Landmark Goal Bonus - Number Of Goals | integer | |
| `pebg` | Seasonal Landmark Goal Bonus | list | |
| 　　↳ 列表项字段（pebg） | | | |
| 　　`Ccbv` | Cash | cash | |
| 　　`Ccgl` | Goals | integer | |
| `PABF` | Seasonal Landmark Assist Bonus | cash | |
| `PABA` | Seasonal Landmark Assist Bonus - Number Of Assists | integer | |
| `peba` | Seasonal Landmark Assist Bonus | list | |
| 　　↳ 列表项字段（peba） | | | |
| 　　`Ccbv` | Cash | cash | |
| 　　`Ccas` | Assists | integer | |
| `PXBF` | Seasonal Landmark Combined Goal and Assist Bonus | cash | |
| `PXBG` | Seasonal Landmark Combined Goal and Assist Bonus - Number Of Combined Goals and Assists | integer | |
| `pebx` | Seasonal Landmark Combined Goal and Assist Bonus | list | |
| 　　↳ 列表项字段（pebx） | | | |
| 　　`Ccbv` | Cash | cash | |
| 　　`Ccga` | Goals + Assists | integer | |
| `Pcxl` | One-Year Extension After League Games (Final Season) | integer |（可选） |
| `Pypr` | One-Year Extension After League Games (Promoted Final Season) | integer |（可选） |
| `Pyar` | One-Year Extension After League Games (Avoid Relegation Final Season) | integer |（可选） |
| `Paco` | Optional Contract Extension By Club | integer |（可选） |
| `Pacp` | Contract Extension After Promotion | integer |（可选） |
| `Pmfr` | Minimum Fee Release Clause | cash |（可选） |
| `Pmfe` | Minimum Fee Release Clause - Expiry Date | date | |
| `Pfcf` | Minimum Fee Release Clause (Foreign Clubs) | cash |（可选） |
| `Pfce` | Minimum Fee Release Clause (Foreign Clubs) - Expiry Date | date | |
| `Pdcf` | Minimum Fee Release Clause (Domestic Clubs) | cash |（可选） |
| `Pdex` | Minimum Fee Release Clause (Domestic Clubs) - Expiry Date | date | |
| `Phdr` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) | cash |（可选） |
| `Phde` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) - Expiry Date | date | |
| `Pccr` | Minimum Fee Release Clause (Clubs in a Major Continental Competition) | cash |（可选） |
| `Pcce` | Minimum Fee Release Clause (Clubs in a Major Continental Competition) - Expiry Date | date | |
| `Pccc` | Minimum Fee Release Clause (Clubs in a Continental Competition) | cash |（可选） |
| `Pcae` | Minimum Fee Release Clause (Clubs in a Continental Competition) - Expiry Date | date | |
| `Pwwg` | Wage After Reaching Club League Games | cash | |
| `Pwwl` | Wage After Reaching Club League Games - Number Of Games | integer | |
| `pewg` | Wage After Reaching Club League Games | list | |
| 　　↳ 列表项字段（pewg） | | | |
| 　　`Ccwv` | Wage | cash | |
| 　　`Ccgv` | Apps | integer | |
| `PinW` | Wage After Reaching International Appearances | cash | |
| `PinG` | Wage After Reaching International Appearances - Number Of Appearances | integer | |
| `peig` | Wage After Reaching International Appearances | list | |
| 　　↳ 列表项字段（peig） | | | |
| 　　`Ccwv` | Wage | cash | |
| 　　`Cciv` | International Apps | integer | |
| `Ppcl` | Percentage Of Club Compensation Required For Managerial Role | integer |（可选） |
| `Pmhe` | Match Highest Earner Clause | boolean | |
| `Picr` | Injury Release Clause | boolean | |
| `Pmcr` | Non-Playing Job Offer Release Clause | boolean | |
| `Pwcm` | Waive Club Compensation For Managerial Role | boolean | |
| `Plec` | Will Leave At End Of Contract | boolean | |
| `Prdc` | Will Explore Options At End Of Contract | boolean | |
| `Pcbl` | Competition Bonuses | list | |
| 　　↳ 列表项字段（Pcbl） | | | |
| 　　`cbcp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`cbrl` | Ranking | enum |（可选） |
| 　　`cbms` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`cbss` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`cbch` | Cash | cash |（可选） |
| `Pmrg` | MLS Rights Club | database_record_unique_id |（可选；表:club） |
| `Pmrd` | MLS Rights Expiry Date | date |（可选） |
| `Pmdt` | MLS Draft Type | enum |（可选） |
| `Pmgp` | MLS Guaranteed Contract | boolean | |
| `Pmlc` | MLS Last Draft Club | database_record_unique_id |（可选；表:club） |
| `Pmly` | MLS Last Draft Year | integer |（可选） |
| `Pmlr` | MLS Last Draft Round | integer |（可选） |
| `Pmlp` | MLS Last Draft Pick | integer |（可选） |
| `Pnai` | Nation | database_record_unique_id |（可选；表:nation） |
| `PNJO` | Job | enum |（可选；枚举:mdnj） |
| `Pnaj` | Nation | database_record_unique_id |（表:team） |
| `Pnjd` | Date Joined | date | |
| `Pnsd` | Date Last Contract Signed | date | |
| `Pnex` | Contract Expires | date | |
| `Pnww` | Wage | cash | |
| `Pion` | On Loan | boolean | |
| `Phij` | Has Injury | boolean | |
| `Phbn` | Has Ban | boolean | |
| `PLcl` | Club | database_record_unique_id |（可选；表:team） |
| `Elsd` | Start Date | date | |
| `Eled` | End Date | date | |
| `Elex` | Expiry Date | enum |（枚举:LxEd） |
| `PLsd` | Start Date | date | |
| `PLed` | End Date | date | |
| `PLbr` | Can Be Recalled | boolean | |
| `PLoc` | Can Play Against Parent Club | boolean | |
| `PLob` | Can Play Against Parent Club B Team | boolean | |
| `PLic` | Can Play In Cup | boolean | |
| `PLmc` | Can Play For Parent Club | boolean | |
| `PLcr` | Can Play for Parent Club Reserve Team | boolean | |
| `PLcm` | Can Play for Parent Club in Cup Matches | boolean | |
| `PLct` | Loan cannot be terminated | boolean | |
| `PLfl` | Flags | multiple_enum | |
| `PLsn` | Squad Number | integer |（可选） |
| `PLmf` | Monthly Fee | cash |（可选） |
| `PLfb` | Fee To Buy | cash |（可选） |
| `PLwc` | % Wages Paid By Loaning Club | integer |（可选） |
| `PLwg` | Wages Paid By Loaning Club | cash |（可选） |
| `PLNG` | Purchase After Matches Played | integer |（可选） |
| `PLAC` | Competition for Purchase After Achievement | database_record_unique_id |（可选；表:competition） |
| `PLAT` | Purchase After Achievement | enum | |
| `PLAS` | Stage Name for Purchase After Achievement | database_record_unique_id |（可选；表:stage_name） |
| `PPsT` | Past Transfers | list | |
| 　　↳ 列表项字段（PPsT） | | | |
| 　　`PPfr` | From | database_record_unique_id |（可选；表:team） |
| 　　`PPto` | To | database_record_unique_id |（可选；表:team） |
| 　　`PPty` | Type | enum | |
| 　　`PPdt` | Date | date |（可选） |
| 　　`PPde` | Date Is Estimate | boolean | |
| 　　`PPfe` | Transfer Fee | cash |（可选） |
| 　　`PPfo` | Transfer Fee Is Estimate | boolean | |
| 　　`PPtf` | Tribunal Fee | boolean | |
| 　　`PPpx` | Is Part Exchange | boolean | |
| 　　`Pmdt` | MLS Draft Type | enum |（可选） |
| 　　`PPwp` | Arrives Without WP | boolean | |
| 　　`PPcn` | Contracts At [%string#PPto] | list | |
| 　　`PPda` | Draft Allocations | list | |
| 　　`PPis` | International Slots | list | |
| `PFcl` | Club | database_record_unique_id |（可选；表:team） |
| `PFdt` | Transfer Date | date | |
| `PFed` | Contract End Date | date | |
| `PFtf` | Transfer Fee | cash |（可选） |
| `PFwa` | Wage | cash |（可选） |
| `PFjo` | New Job | enum |（可选；枚举:mdbj） |
| `PFcs` | Contract Type | enum | |
| `PFap` | Appearance Fee | cash |（可选） |
| `PFgb` | Goal Bonus | cash |（可选） |
| `PFab` | Assist Bonus | cash |（可选） |
| `PFcb` | Clean Sheet Bonus | cash |（可选） |
| `PFib` | International Cap Bonus | cash |（可选） |
| `PFTY` | Team Of The Year Bonus (Division) | cash |（可选） |
| `PFTG` | Top Goalscorer Bonus (Division) | cash |（可选） |
| `PFpi` | Promotion Wage Rise | integer |（可选） |
| `PFrd` | Relegation Wage Drop | integer |（可选） |
| `PFwi` | Yearly Wage Rise | integer |（可选） |
| `PFGR` | Percentage of Gate Receipts paid to Player | integer |（可选） |
| `PFSp` | Percentage of Wages paid by Sponsor | integer |（可选） |
| `PFfr` | Minimum Fee Release Clause | cash |（可选） |
| `PFfF` | Minimum Fee Release Clause (Foreign Clubs) | cash |（可选） |
| `PFfD` | Minimum Fee Release Clause (Domestic Clubs) | cash |（可选） |
| `PFfC` | Minimum Fee Release Clause (Clubs in a Continental Competition) | cash |（可选） |
| `PFfH` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) | cash |（可选） |
| `PFrf` | Relegation Release Clause | cash |（可选） |
| `PFpr` | Non Promotion Release Clause | cash |（可选） |
| `PFec` | Waive Club Compensation For Managerial Role | boolean | |
| `PFmh` | Match Highest Earner Clause | boolean | |
| `PFWC` | Will Leave At End Of Contract | boolean | |
| `PFns` | Next Sale Percentage | integer |（可选） |
| `PFSF` | Sell On Fee Percentage | integer |（可选） |
| `PFCm` | Percentage Of Club Compensation Required For Managerial Role | integer |（可选） |
| `PF1A` | One-Year Extension After League Games (Avoid Relegation Final Season) | integer |（可选） |
| `PF1P` | One-Year Extension After League Games (Promoted Final Season) | integer |（可选） |
| `PFxP` | Contract Extension After Promotion | integer |（可选） |
| `PFCX` | Optional Contract Extension By Club | integer |（可选） |
| `PWgB` | Seasonal Landmark Goal Bonus | list | |
| 　　↳ 列表项字段（PWgB） | | | |
| 　　`PWgG` | Seasonal Landmark Goal Bonus - Number Of Goals | integer |（可选） |
| 　　`PWgC` | Seasonal Landmark Goal Bonus | cash |（可选） |
| `PYgB` | Seasonal Landmark Assist Bonus | list | |
| 　　↳ 列表项字段（PYgB） | | | |
| 　　`PYgA` | Seasonal Landmark Assist Bonus - Number Of Assists | integer |（可选） |
| 　　`PYgC` | Seasonal Landmark Assist Bonus | cash |（可选） |
| `PZgB` | Seasonal Landmark Combined Goal and Assist Bonus | list | |
| 　　↳ 列表项字段（PZgB） | | | |
| 　　`PZgG` | Seasonal Landmark Combined Goal and Assist Bonus - Number Of Combined Goals and Assists | integer |（可选） |
| 　　`PZgC` | Seasonal Landmark Combined Goal and Assist Bonus | cash |（可选） |
| `PWiC` | Wage After Reaching International Appearances | list | |
| 　　↳ 列表项字段（PWiC） | | | |
| 　　`PWim` | Wage After Reaching International Appearances - Number Of Appearances | integer |（可选） |
| 　　`PWic` | Wage After Reaching International Appearances | cash |（可选） |
| `PLiC` | Wage After Reaching Club League Games | list | |
| 　　↳ 列表项字段（PLiC） | | | |
| 　　`PLim` | Wage After Reaching Club League Games - Number Of Games | integer |（可选） |
| 　　`PLIc` | Wage After Reaching Club League Games | cash |（可选） |
| `PFiC` | — | list | |
| 　　↳ 列表项字段（PFiC） | | | |
| 　　`PFim` | Fee After International Appearances - Number Of Matches | integer |（可选） |
| 　　`PFic` | Fee After International Appearances - Cash | cash |（可选） |
| `PFlC` | — | list | |
| 　　↳ 列表项字段（PFlC） | | | |
| 　　`PFlm` | Fee After League Appearances - Number Of Matches | integer |（可选） |
| 　　`PFlc` | Fee After League Appearances - Cash | cash |（可选） |
| `PFpC` | — | list | |
| 　　↳ 列表项字段（PFpC） | | | |
| 　　`PFpm` | Fee Per League Appearances - Max Matches | integer |（可选） |
| 　　`PFpc` | Fee Per League Appearances - Cash | cash |（可选） |
| `PFgC` | — | list | |
| 　　↳ 列表项字段（PFgC） | | | |
| 　　`PFgn` | Fee After League Goals - Number Of Goals | integer |（可选） |
| 　　`PFgc` | Fee After League Goals - Cash | cash |（可选） |
| `PFmC` | — | list | |
| 　　↳ 列表项字段（PFmC） | | | |
| 　　`PFmm` | Monthly Instalments - Number Of Months | integer |（可选） |
| 　　`PFmc` | Monthly Instalments - Cash | cash |（可选） |
| `PFbC` | — | list | |
| 　　↳ 列表项字段（PFbC） | | | |
| 　　`PFbb` | Buy Back Cash | cash |（可选） |
| `Pada` | Adaptability | integer | |
| `Pamb` | Ambition | integer | |
| `Pcvy` | Controversy | integer | |
| `Ploy` | Loyalty | integer | |
| `Ppre` | Pressure | integer | |
| `Ppro` | Professionalism | integer | |
| `Pspo` | Sportsmanship | integer | |
| `Ptem` | Temperament | integer | |
| `PPam` | Assistant Manager | integer | |
| `PPco` | Coach | integer | |
| `PPfc` | Fitness Coach | integer | |
| `PPgk` | Goalkeeping Coach | integer | |
| `PPpc` | Set Piece Coach | integer | |
| `PPmn` | Manager | integer | |
| `PPph` | Physio | integer | |
| `PPdf` | Director of football | integer | |
| `PPtd` | Technical Director | integer | |
| `PPpd` | Loan Manager | integer | |
| `PPch` | Chairperson | integer | |
| `PPhy` | Head of Youth Development | integer | |
| `PPsc` | Scout | integer | |
| `PPda` | Chief Data Analyst | integer | |
| `PPss` | Head of Sports Science | integer | |
| `PnCV` | No Personal Objectives | boolean | |
| `PErt` | Retirements | list | |
| 　　↳ 列表项字段（PErt） | | | |
| 　　`type` | Type | enum | |
| 　　`date` | Date | date | |
| `dfln` | Default Language | database_record_unique_id |（可选；表:language） |
| `PcbV` | — | list | |
| 　　↳ 列表项字段（PcbV） | | | |
| 　　`type` | Type | enum |（可选） |
| 　　`levl` | Importance | integer | |
| 　　`isog` | Maintain | boolean |（可选） |
| 　　`styr` | Start Year | integer |（可选） |
| 　　`enyr` | End Year | integer |（可选） |
| 　　`mage` | Max Age | integer |（可选） |
| 　　`mlen` | Min Length | integer |（可选） |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`wrcl` | World Reputation Classification | enum | |
| `PElg` | Additional Languages | list | |
| 　　↳ 列表项字段（PElg） | | | |
| 　　`lang` | Language | database_record_unique_id |（可选；表:language） |
| 　　`prof` | Proficiency | integer | |
| 　　`proe` | Proficiency Description | enum |（只读） |
| 　　`csln` | Cannot Speak Language | boolean | |
| `Pdcn` | Days At Club/In Nation | list | |
| 　　↳ 列表项字段（Pdcn） | | | |
| 　　`Ttea` | Club Or Nation | database_record_unique_id |（可选；表:team） |
| 　　`days` | Days | integer | |
| 　　`0t21` | Between Age Of 0 And 21 Only | boolean | |
| 　　`bfat` | Between Age Of 15 And 21 Only | boolean | |
| 　　`etto` | Between Age Of 18 And 23 Only | boolean | |
| 　　`0t19` | Between Age Of [%number#1] And [%number#2] Only | boolean | |
| 　　`d152` | Days Contracted Between Age Of 15 And 21 Only | boolean | |
| 　　`d021` | Days Contracted Between Age Of 0 And 21 Only | boolean | |
| 　　`mnag` | Min Age Between Age Of 18 And 23 Only | integer | |
| 　　`mxag` | Max Age Between Age Of 18 And 23 Only | integer | |
| `Pfvp` | Favourite People | list | |
| 　　↳ 列表项字段（Pfvp） | | | |
| 　　`pers` | Person | database_record_unique_id |（可选；表:person） |
| 　　`leve` | Level | integer | |
| 　　`rrea` | Reason | enum |（可选） |
| 　　`perm` | Permanent | boolean | |
| `Pdsp` | Disliked People | list | |
| 　　↳ 列表项字段（Pdsp） | | | |
| 　　`pers` | Person | database_record_unique_id |（可选；表:person） |
| 　　`leve` | Level | integer | |
| 　　`perm` | Permanent | boolean | |
| `Pfvc` | Favourite Clubs | list | |
| 　　↳ 列表项字段（Pfvc） | | | |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`rrea` | Reason | enum |（可选） |
| 　　`leve` | Level | integer | |
| `Pdsc` | Disliked Clubs | list | |
| 　　↳ 列表项字段（Pdsc） | | | |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`leve` | Level | integer | |
| `Prls` | Other | list | |
| 　　↳ 列表项字段（Prls） | | | |
| 　　`type` | Club | enum | |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`leve` | Level | integer | |
| 　　`days` | Games | integer | |
| `Ponc` | Other Nation Caps | list | |
| 　　↳ 列表项字段（Ponc） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`caps` | International Apps | integer | |
| 　　`goal` | International Goals | integer | |
| `Pony` | Other Nation Youth Caps | list | |
| 　　↳ 列表项字段（Pony） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`caps` | U21 International Apps | integer | |
| 　　`goal` | U21 International Goals | integer | |
| `Pcpl` | Career Plans | list | |
| 　　↳ 列表项字段（Pcpl） | | | |
| 　　`PcPc` | Condition | enum |（枚举:CPco） |
| 　　`PcPj` | Job | enum |（可选；枚举:jobp） |
| 　　`CPcl` | Club | database_record_unique_id |（可选；表:club） |
| 　　`CPcm` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`CPnt` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`CPco` | Continent | database_record_unique_id |（可选；表:continent） |
| 　　`PcPs` | Scope | enum |（枚举:CPso） |
| `Plhs` | Playing History | list | |
| 　　↳ 列表项字段（Plhs） | | | |
| 　　`year` | Year | integer | |
| 　　`yror` | Order | integer | |
| 　　`clid` | Club | database_record_unique_id |（可选；表:team） |
| 　　`divi` | Division | database_record_unique_id |（可选；表:competition） |
| 　　`join` | Date Joined | date |（可选） |
| 　　`leav` | Date Left | date |（可选） |
| 　　`onln` | On Loan | boolean | |
| 　　`trib` | Tribunal Fee | boolean | |
| 　　`ytht` | Youth Team | boolean | |
| 　　`apps` | Apps | integer |（可选） |
| 　　`gols` | Goals | integer |（可选） |
| 　　`cash` | Transfer Fee | cash |（可选） |
| 　　`hsfl` | Extras | multiple_enum | |
| 　　`info` | Other | enum |（可选） |
| `port` | Picture | picture | |
| `Pnhs` | Has Non-Playing History At Club | string | |
| `Phsp` | Has Picture | boolean | |
| `Pnph` | Non Playing History | list | |
| 　　↳ 列表项字段（Pnph） | | | |
| 　　`team` | Club | database_record_unique_id |（可选；表:team） |
| 　　`join` | Date Joined | date | |
| 　　`left` | Date Left | date | |
| 　　`tjob` | Job | enum |（枚举:mj+c） |
| `Pacl` | Achievements | list | |
| 　　↳ 列表项字段（Pacl） | | | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`otea` | Opposition | database_record_unique_id |（可选；表:team） |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`plac` | Type | enum | |
| 　　`wgps` | In Penalty Shootout? | boolean | |
| 　　`date` | Date | date |（可选） |
| 　　`year` | Year | integer |（可选） |
| 　　`ajob` | Job | enum |（可选；枚举:jobc） |

### player（记录标识 `play`，179 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `PShN` | Shirt Name | string | |
| `PCAB` | Current Ability | integer | |
| `ERCL` | Recommended Current Ability | integer | |
| `ERCA` | Recommended Current Ability | label | |
| `ORCA` | Recommended Current Ability - via ORDB Tools DLL | integer | |
| `PCRD` | CA/RCA % Difference | integer |（可选） |
| `PRDF` | CA/RCA Difference | integer |（可选） |
| `PPAB` | Potential Ability | integer | |
| `PPMX` | Potential Ability | min_and_max |（可选） |
| `PPAR` | Potential Ability Range | enum |（可选） |
| `PPPA` | Perceived Potential Ability | integer | |
| `PkCA` | Peak Current Ability | integer |（可选） |
| `PkPA` | Peak Potential Ability | integer |（可选） |
| `PCRP` | Current Reputation | integer | |
| `PHRP` | Home Reputation | integer | |
| `PWRP` | World Reputation | integer | |
| `PSCR` | Game Reputations (Scaled Up To 10000) | string |（只读） |
| `PGRP` | Game Reputation For Retaining Players | integer |（只读） |
| `Pgoa` | Goalkeeper | integer | |
| `Pdls` | Defender Left | integer | |
| `Pdce` | Defender Central | integer | |
| `Pdrs` | Defender Right | integer | |
| `Pdmc` | Defensive Midfielder | integer | |
| `Pwbl` | Wing Back Left | integer | |
| `Pwbr` | Wing Back Right | integer | |
| `Pmls` | Midfielder Left | integer | |
| `Pmce` | Midfielder Central | integer | |
| `Pmrs` | Midfielder Right | integer | |
| `Paml` | Attacking Midfielder Left | integer | |
| `Pamc` | Attacking Midfielder Central | integer | |
| `Pamr` | Attacking Midfielder Right | integer | |
| `Pace` | Striker | integer | |
| `Plcp` | Preferred Central Position | enum | |
| `PDag` | Aggression | player_attribute | |
| `PDan` | Anticipation | player_attribute | |
| `PDbr` | Bravery | player_attribute | |
| `PDcp` | Composure | player_attribute | |
| `PDcc` | Concentration | player_attribute | |
| `PDcy` | Consistency | player_attribute | |
| `PDvs` | Vision | player_attribute | |
| `PDdc` | Decisions | player_attribute | |
| `PDde` | Determination | player_attribute | |
| `PDdt` | Dirtiness | player_attribute | |
| `PDfl` | Flair | player_attribute | |
| `PDim` | Important Matches | player_attribute | |
| `PDld` | Leadership | player_attribute | |
| `PDmv` | Movement | player_attribute | |
| `PDpt` | Positioning | player_attribute | |
| `PDtm` | Team Work | player_attribute | |
| `PDwr` | Work Rate | player_attribute | |
| `PDac` | Acceleration | player_attribute | |
| `PDal` | Agility | player_attribute | |
| `PDbl` | Balance | player_attribute | |
| `PDij` | Injury Proneness | player_attribute | |
| `PDjm` | Jumping Reach | player_attribute | |
| `PDnf` | Natural Fitness | player_attribute | |
| `PDpc` | Pace | player_attribute | |
| `PDsm` | Stamina | player_attribute | |
| `PDst` | Strength | player_attribute | |
| `PATL` | All Attributes | list | |
| 　　↳ 列表项字段（PATL） | | | |
| 　　`name` | Attribute | string |（只读） |
| 　　`valu` | Value | player_attribute | |
| 　　`weig` | Weighting | real |（只读） |
| 　　`WeGK` | Weighting - GK | string | |
| 　　`WeDL` | Weighting - DL | string | |
| 　　`WeDR` | Weighting - DR | string | |
| 　　`WeDC` | Weighting - DC | string | |
| 　　`WWBL` | Weighting - WBL | string | |
| 　　`WWBR` | Weighting - WBR | string | |
| 　　`WDMC` | Weighting - DMC | string | |
| 　　`WeML` | Weighting - ML | string | |
| 　　`WeMR` | Weighting - MR | string | |
| 　　`WeMC` | Weighting - MC | string | |
| 　　`WAML` | Weighting - AML | string | |
| 　　`WAMR` | Weighting - AMR | string | |
| 　　`WAMC` | Weighting - AMC | string | |
| 　　`WeST` | Weighting - ST | string | |
| 　　`cont` | Controlled Attribute | string |（只读） |
| 　　`cond` | New Controlled Attribute | string |（只读） |
| 　　`exco` | Controlled Attribute (1-100) | string |（只读） |
| 　　`excd` | New Controlled Attribute (1-100) | string |（只读） |
| `PWEI` | Weightings | list | |
| 　　↳ 列表项字段（PWEI） | | | |
| 　　`name` | Attribute | string |（只读） |
| 　　`valu` | Value | player_attribute | |
| 　　`WeGK` | GK | string | |
| 　　`WeDL` | DL | string | |
| 　　`WeDR` | DR | string | |
| 　　`WeDC` | DC | string | |
| 　　`WWBL` | WBL | string | |
| 　　`WWBR` | WBR | string | |
| 　　`WDMC` | DMC | string | |
| 　　`WeML` | ML | string | |
| 　　`WeMR` | MR | string | |
| 　　`WeMC` | MC | string | |
| 　　`WAML` | AML | string | |
| 　　`WAMR` | AMR | string | |
| 　　`WAMC` | AMC | string | |
| 　　`WeST` | ST | string | |
| `PDcs` | Corners | player_attribute | |
| `PDcr` | Crossing | player_attribute | |
| `PDdr` | Dribbling | player_attribute | |
| `PDfn` | Finishing | player_attribute | |
| `PDft` | First Touch | player_attribute | |
| `PDfk` | Free Kicks | player_attribute | |
| `PDhd` | Heading | player_attribute | |
| `PDls` | Long Shots | player_attribute | |
| `PDlt` | Long Throws | player_attribute | |
| `PDmr` | Marking | player_attribute | |
| `PDps` | Passing | player_attribute | |
| `PDpn` | Penalty Taking | player_attribute | |
| `PDtk` | Tackling | player_attribute | |
| `PDtc` | Technique | player_attribute | |
| `PDvt` | Versatility | player_attribute | |
| `PDae` | Aerial Ability | player_attribute | |
| `PDca` | Command Of Area | player_attribute | |
| `PDcm` | Communication | player_attribute | |
| `PDec` | Eccentricity | player_attribute | |
| `PDhn` | Handling | player_attribute | |
| `PDkc` | Kicking | player_attribute | |
| `PDoo` | One On Ones | player_attribute | |
| `PDrf` | Reflexes | player_attribute | |
| `PDro` | Rushing Out (Tendency) | player_attribute | |
| `PDtp` | Tendency To Punch | player_attribute | |
| `PDth` | Throwing | player_attribute | |
| `PDlf` | Left Foot | player_attribute | |
| `PDri` | Right Foot | player_attribute | |
| `PMrl` | Runs With Ball Down Left | boolean | |
| `PMrr` | Runs With Ball Down Right | boolean | |
| `PMrc` | Runs With Ball Through The Centre | boolean | |
| `PMoa` | Gets Into Opposition Area | boolean | |
| `PMmc` | Moves Into Channels | boolean | |
| `PMgf` | Gets Forward Whenever Possible | boolean | |
| `PMss` | Plays Short Simple Passes | boolean | |
| `PMkb` | Tries Killer Balls Often | boolean | |
| `PMsl` | Shoots From Distance | boolean | |
| `PMsp` | Shoots With Power | boolean | |
| `PMps` | Places Shots | boolean | |
| `PMcb` | Curls Ball | boolean | |
| `PMrk` | Likes To Round Keeper | boolean | |
| `PMot` | Likes To Try To Break Offside Trap | boolean | |
| `PMao` | Argues With Officials | boolean | |
| `PMlk` | Likes To Lob Keeper | boolean | |
| `PMnt` | Plays No Through Balls | boolean | |
| `PMdb` | Dwells On Ball | boolean | |
| `PMaa` | Arrives Late In Opposition Area | boolean | |
| `PMpw` | Tries To Play Way Out Of Trouble | boolean | |
| `PMsb` | Stays Back At All Times | boolean | |
| `PMdt` | Dives Into Tackles | boolean | |
| `PMnd` | Does Not Dive Into Tackles | boolean | |
| `PMfp` | Hits Free Kicks With Power | boolean | |
| `PMro` | Runs With Ball Often | boolean | |
| `PMbr` | Runs With Ball Rarely | boolean | |
| `PMaw` | Avoids Using Weaker Foot | boolean | |
| `PMlr` | Tries Long Range Free Kicks | boolean | |
| `PMci` | Cuts Inside From Both Wings | boolean | |
| `PM12` | Plays One-Twos | boolean | |
| `PMdi` | Dictates Tempo | boolean | |
| `PMok` | Attempts Overhead Kicks | boolean | |
| `PMpo` | Knocks Ball Past Opponent | boolean | |
| `PMrp` | Tries Long Range Passes | boolean | |
| `PMof` | Likes To Switch Ball To Wide Areas | boolean | |
| `PMcd` | Comes Deep To Get Ball | boolean | |
| `PMhl` | Hugs Line | boolean | |
| `PMlp` | Looks For Pass Rather Than Attempting To Score | boolean | |
| `PMmt` | Marks Opponent Tightly | boolean | |
| `PMbg` | Plays With Back To Goal | boolean | |
| `PMlf` | Possesses Long Flat Throw | boolean | |
| `PMst` | Stops Play | boolean | |
| `PMft` | Tries First Time Shots | boolean | |
| `PMul` | Uses Long Throw To Start Counter Attacks | boolean | |
| `PMrf` | Refrains From Taking Long Shots | boolean | |
| `PMbp` | Penalty Box Player | boolean | |
| `PMcl` | Cuts Inside From Left Wing | boolean | |
| `PMcr` | Cuts Inside From Right Wing | boolean | |
| `PMce` | Crosses Early | boolean | |
| `PMbb` | Bring Ball Out of Defence | boolean | |
| `PMb2` | Likes Ball Played Into Feet | boolean | |
| `PMoo` | Uses Outside Of Foot | boolean | |
| `PMWu` | Winds Up Opponents | boolean | |
| `PMMR` | Moves Ball To Right Foot Before Dribble Attempt | boolean | |
| `PMML` | Moves Ball To Left Foot Before Dribble Attempt | boolean | |
| `PMtt` | Tries Tricks | boolean | |
| `PMGc` | Gets Crowd Going | boolean | |
| `PMBM` | Likes To Beat Opponent Repeatedly | boolean | |
| `PMpf` | Plays Ball With Feet | boolean | |
| `Ppos` | Position | integer | |
| `Ppsr` | Position | string_and_sort_order | |
| `Pbrl` | Best Roles | string | |
| `BR01` | Goalkeeper | string | |
| `BR02` | Defender Left | string | |
| `BR03` | Defender Right | string | |
| `BR04` | Defender CEntral | string | |
| `BR05` | Defensive Midfielder | string | |
| `BR06` | Wingback - Left | string | |
| `BR07` | Wingback - Right | string | |
| `BR08` | Midfielder - Left | string | |
| `BR09` | Midfielder - Right | string | |
| `BR10` | Midfielder - Central | string | |
| `BR11` | Attacking Midfielder - Left | string | |
| `BR12` | Attacking Midfielder - Right | string | |
| `BR13` | Attacking Midfielder - Central | string | |
| `BR14` | Attacker | string | |
| `PBrI` | Best Role ID | large |（可选） |
| `Porl` | Role Used To Fill Empty Attributes | enum |（枚举:ovrl） |
| `Phij` | Is Injured | boolean |（只读） |
| `PRLS` | Role Scores | list | |
| 　　↳ 列表项字段（PRLS） | | | |
| 　　`posi` | Position | enum |（只读；枚举:posm） |
| 　　`role` | Role | string |（只读） |
| 　　`duty` | Duty | string |（只读） |
| 　　`scor` | Score | integer |（只读） |
| `PRSS` | Position Scores | list | |
| 　　↳ 列表项字段（PRSS） | | | |
| 　　`posi` | Position | enum |（只读；枚举:posm） |
| 　　`scor` | Score | string |（只读） |
| `Phgn` | Trained in nation | list | |
| 　　↳ 列表项字段（Phgn） | | | |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`hgty` | Type | enum |（枚举:hgty） |
| `Phgc` | Trained at club | list | |
| 　　↳ 列表项字段（Phgc） | | | |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| 　　`hgty` | Type | enum |（枚举:hgty） |
| `Pijl` | Injuries | list | |
| 　　↳ 列表项字段（Pijl） | | | |
| 　　`inju` | Injury | database_record_unique_id |（可选；表:injury） |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date | |
| 　　`futu` | Future | boolean | |
| 　　`perm` | Permanent | boolean | |
| 　　`seve` | Severity | integer | |
| 　　`side` | Side | enum |（可选） |
| 　　`pret` | Prevents Training | boolean | |
| `Pbnl` | Bans | list | |
| 　　↳ 列表项字段（Pbnl） | | | |
| 　　`type` | Ban Type | enum | |
| 　　`stdt` | Start Date | date | |
| 　　`endt` | End Date | date |（可选） |
| 　　`matc` | Number Matches | integer |（可选） |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`nati` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`club` | Club | database_record_unique_id |（可选；表:club） |
| `Phnp` | Has Work Permit | boolean | |
| `PbvE` | Transfer Value | cash | |
| `PFDv` | Fantasy Draft Value | cash | |
| `NEUI` | Treated As Non-EU In Italy | boolean | |
| `Pnts` | National Service Status | enum |（可选） |

### region（记录标识 `regi`，6 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:region） |
| `Rnam` | Name | string |（只读） |

### stadium（记录标识 `stad`，60 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:stadium） |
| `Snam` | Name | string | |
| `Scti` | City | database_record_unique_id |（可选；表:city） |
| `Snti` | Nation | database_record_unique_id |（只读；可选；表:nation） |
| `Sowi` | Owner | database_record_unique_id |（可选；表:club） |
| `Soty` | Owner Type | enum |（可选） |
| `Sscl` | Seat Colour | colour | |
| `Sitg` | Is Training Ground | boolean | |
| `Scpy` | Capacity | integer | |
| `Sscy` | Seating Capacity | integer | |
| `Scas` | Capacity For All-Seater Competitions | integer |（可选） |
| `Secy` | Expansion Capacity | integer | |
| `Sucy` | Used Capacity | integer |（可选） |
| `Spty` | Pitch Type | enum | |
| `Spln` | Pitch Length | short_distance | |
| `Spwd` | Pitch Width | short_distance | |
| `SlIM` | Pitch Length for International Matches | short_distance |（可选） |
| `SwIM` | Pitch Width for International Matches | short_distance |（可选） |
| `Smnl` | Minimum Pitch Length | short_distance | |
| `Smnw` | Minimum Pitch Width | short_distance | |
| `Smxl` | Maximum Pitch Length | short_distance | |
| `Smxw` | Maximum Pitch Width | short_distance | |
| `Sptc` | Pitch Condition | integer | |
| `Sdtr` | Pitch Deterioration Rate | enum | |
| `Sprr` | Pitch Recovery Rate | integer | |
| `Splr` | Date Pitch Last Relaid | date | |
| `Sprl` | Pitch Relay Required Date | date | |
| `Sbld` | Build Date | date | |
| `Srbd` | Re-Build Date | date | |
| `Doco` | Date Of Current Ownership | date | |
| `Slat` | Latitude | real | |
| `Slon` | Longitude | real | |
| `Sste` | State | enum | |
| `Senv` | Environment | enum | |
| `Sdcy` | Decay | integer | |
| `Sunt` | Used By National Team | enum |（枚举:ubnt） |
| `Su21` | Used By National U21 Team | enum |（枚举:ubnt） |
| `Su19` | Used By National U19 Team | enum |（枚举:ubnt） |
| `Nucf` | Not Used In Continental Final | boolean | |
| `Sext` | Extinct | boolean | |
| `Scov` | Is Covered | boolean | |
| `Srrf` | Retractable Roof | boolean | |
| `Shts` | Has Top Stand | boolean | |
| `Shtr` | Has Top Right Stand | boolean | |
| `Shrs` | Has Right Stand | boolean | |
| `Shbr` | Has Bottom Right Stand | boolean | |
| `Shbs` | Has Bottom Stand | boolean | |
| `Shbl` | Has Bottom Left Stand | boolean | |
| `Shls` | Has Left Stand | boolean | |
| `Shtl` | Has Top Left Stand | boolean | |
| `Sush` | Has Undersoil Heating | boolean | |
| `Sdah` | Has Digital Ad Hoarding | boolean | |
| `Snbs` | Nearby Stadium | database_record_unique_id |（可选；表:stadium） |
| `Shcc` | Has Capacity Changes | boolean | |
| `Ssds` | Stadium Sides | list | |
| 　　↳ 列表项字段（Ssds） | | | |
| 　　`indx` | Side | enum | |
| 　　`exis` | Exists | boolean | |
| 　　`capc` | Capacity | integer | |
| 　　`cond` | Condition | integer | |
| 　　`sage` | Age | integer | |
| 　　`iuse` | In Use | boolean | |
| 　　`tclo` | Temporarily Closed | boolean | |
| 　　`seat` | Seated | boolean | |
| 　　`roof` | Has Roof | boolean | |
| 　　`rofs` | Has Roof Support | boolean | |
| 　　`tunn` | Has Tunnel | boolean | |
| 　　`reno` | Is Renovation | boolean | |
| `Scpc` | Capacity Changes | list | |
| 　　↳ 列表项字段（Scpc） | | | |
| 　　`Scap` | New Capacity | integer | |
| 　　`Sscp` | New Seating Capacity | integer | |
| 　　`Ssta` | Date | date | |
| 　　`Scns` | Stadium Condition | enum | |

### stage name（记录标识 `stgn`，8 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:stage_name） |
| `SNna` | Name | string | |
| `SNsn` | Short Name | string | |
| `SNpn` | Plural Name | string | |

### team kit（记录标识 `ktfl`，12 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `ktpr` | Type | enum | |
| `kits` | Kit Style | kit_style | |
| `bost` | Back Of Shirt Style | enum | |
| `ksfg` | Foreground | colour | |
| `ksbg` | Background | colour | |
| `ksou` | Outline | colour | |
| `ksou` | Outline (Used For Team Logo) | colour | |
| `nmcl` | Number Colour | colour | |
| `nmoc` | Number Outline Colour | colour | |
| `comp` | Competition | database_record_unique_id |（可选；表:competition） |
| `year` | Year | integer |（可选） |
| `ktal` | Alternative Kit Number | integer | |

### team（记录标识 `team`，25 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:team） |
| `dAPw` | Name | string |（表:team） |
| `Tlna` | Name | string | |
| `Tsna` | Short Name | string | |
| `PLgn` | Player Gender | enum | |
| `Tsti` | Stadium | database_record_unique_id |（可选；表:stadium） |
| `Clri` | Local Region | database_record_unique_id |（只读；可选；表:local_region） |
| `Cnti` | Nation | database_record_unique_id |（可选；表:nation） |
| `Ccti` | Continent | database_record_unique_id |（只读；可选；表:continent） |
| `Ttyp` | Team Type | enum |（枚举:tmty） |
| `Tisn` | Is National Team | boolean |（只读） |
| `Trep` | Reputation | integer | |
| `Tdvi` | Division | database_record_unique_id |（可选；表:competition） |
| `Tndi` | Next Division | database_record_unique_id |（可选；表:competition） |
| `Todo` | Other Division | database_record_unique_id |（可选；表:competition） |
| `Tnod` | Next Other Division | database_record_unique_id |（可选；表:competition） |
| `Tmtd` | Main Team Division | database_record_unique_id |（可选；表:competition） |
| `Ccba` | Balance | cash | |
| `Ctbu` | Transfer Budget | cash |（可选） |
| `Crmb` | Remaining Player Wage Budget | cash |（可选） |
| `Crkt` | Randomised Kit | integer | |

### weather（记录标识 `weat`，94 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `duni` | Unique ID | unique_id | |
| `rdui` | Random ID | integer |（只读） |
| `NDBC` | Number Of Changes | integer |（只读） |
| `FDBC` | Number Of Failed Changes | integer |（只读） |
| `dbnm` | Name | string |（表:weather） |
| `wnam` | Name | string | |
| `w0sd` | Start Day | integer | |
| `w0p0` | Dry | integer | |
| `w0p1` | Wet | integer | |
| `w0p2` | Drizzle | integer | |
| `w0p3` | Shower | integer | |
| `w0p4` | Down Pour | integer | |
| `w0w0` | Calm | integer | |
| `w0w1` | Breezy | integer | |
| `w0w2` | Gusty | integer | |
| `w0w3` | Strong | integer | |
| `w0w4` | Gale | integer | |
| `w0te` | Extremely Freezing (-16 Celsius and below) | integer | |
| `w0tv` | Very Freezing (-15 to -8 Celsius) | integer | |
| `w0t0` | Freezing (-7 to 0 Celsius) | integer | |
| `w0t1` | Cold (1 to 6 Celsius) | integer | |
| `w0t2` | Mild (7 to 13 Celsius) | integer | |
| `w0t3` | Fine (14 to 21 Celsius) | integer | |
| `w0t4` | Warm (22 to 28 Celsius) | integer | |
| `w0t5` | Hot (29 to 34 Celsius) | integer | |
| `w0t6` | Very Hot (35 to 42 Celsius) | integer | |
| `w0t7` | Extremely Hot (43 Celsius and above) | integer | |
| `w0dn` | Day/Night Variance | integer |（可选） |
| `w1sd` | Start Day | integer | |
| `w1p0` | Dry | integer | |
| `w1p1` | Wet | integer | |
| `w1p2` | Drizzle | integer | |
| `w1p3` | Shower | integer | |
| `w1p4` | Down Pour | integer | |
| `w1w0` | Calm | integer | |
| `w1w1` | Breezy | integer | |
| `w1w2` | Gusty | integer | |
| `w1w3` | Strong | integer | |
| `w1w4` | Gale | integer | |
| `w1te` | Extremely Freezing (-16 Celsius and below) | integer | |
| `w1tv` | Very Freezing (-15 to -8 Celsius) | integer | |
| `w1t0` | Freezing (-7 to 0 Celsius) | integer | |
| `w1t1` | Cold (1 to 6 Celsius) | integer | |
| `w1t2` | Mild (7 to 13 Celsius) | integer | |
| `w1t3` | Fine (14 to 21 Celsius) | integer | |
| `w1t4` | Warm (22 to 28 Celsius) | integer | |
| `w1t5` | Hot (29 to 34 Celsius) | integer | |
| `w1t6` | Very Hot (35 to 42 Celsius) | integer | |
| `w1t7` | Extremely Hot (43 Celsius and above) | integer | |
| `w1dn` | Day/Night Variance | integer |（可选） |
| `w2sd` | Start Day | integer | |
| `w2p0` | Dry | integer | |
| `w2p1` | Wet | integer | |
| `w2p2` | Drizzle | integer | |
| `w2p3` | Shower | integer | |
| `w2p4` | Down Pour | integer | |
| `w2w0` | Calm | integer | |
| `w2w1` | Breezy | integer | |
| `w2w2` | Gusty | integer | |
| `w2w3` | Strong | integer | |
| `w2w4` | Gale | integer | |
| `w2te` | Extremely Freezing (-16 Celsius and below) | integer | |
| `w2tv` | Very Freezing (-15 to -8 Celsius) | integer | |
| `w2t0` | Freezing (-7 to 0 Celsius) | integer | |
| `w2t1` | Cold (1 to 6 Celsius) | integer | |
| `w2t2` | Mild (7 to 13 Celsius) | integer | |
| `w2t3` | Fine (14 to 21 Celsius) | integer | |
| `w2t4` | Warm (22 to 28 Celsius) | integer | |
| `w2t5` | Hot (29 to 34 Celsius) | integer | |
| `w2t6` | Very Hot (35 to 42 Celsius) | integer | |
| `w2t7` | Extremely Hot (43 Celsius and above) | integer | |
| `w2dn` | Day/Night Variance | integer |（可选） |
| `w3sd` | Start Day | integer | |
| `w3p0` | Dry | integer | |
| `w3p1` | Wet | integer | |
| `w3p2` | Drizzle | integer | |
| `w3p3` | Shower | integer | |
| `w3p4` | Down Pour | integer | |
| `w3w0` | Calm | integer | |
| `w3w1` | Breezy | integer | |
| `w3w2` | Gusty | integer | |
| `w3w3` | Strong | integer | |
| `w3w4` | Gale | integer | |
| `w3te` | Extremely Freezing (-16 Celsius and below) | integer | |
| `w3tv` | Very Freezing (-15 to -8 Celsius) | integer | |
| `w3t0` | Freezing (-7 to 0 Celsius) | integer | |
| `w3t1` | Cold (1 to 6 Celsius) | integer | |
| `w3t2` | Mild (7 to 13 Celsius) | integer | |
| `w3t3` | Fine (14 to 21 Celsius) | integer | |
| `w3t4` | Warm (22 to 28 Celsius) | integer | |
| `w3t5` | Hot (29 to 34 Celsius) | integer | |
| `w3t6` | Very Hot (35 to 42 Celsius) | integer | |
| `w3t7` | Extremely Hot (43 Celsius and above) | integer | |
| `w3dn` | Day/Night Variance | integer |（可选） |

## 二、顶级文件结构（format.xml）

### 顶级记录 `fmat`

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `rule_group` | Nation | record |（可选） |
| `continent_rule_group` | Continent | record |（可选） |
| `international_rule_group` | International | record |（可选） |
| `versus_rules` | Versus Rules | record |（可选） |
| `AXML` | Changed XML Files | list | |
| `files` | List | list | |
| `dbls` | Database | record | |

## 三、规则组字段（format/rule group/）

### add advanced feature\average points（记录标识 `AFav`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### add advanced feature\fixture schedule across groups（记录标识 `AFgf`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### add advanced feature\opening closing stage（记录标识 `AFoc`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### add advanced feature\promotion playoffs（记录标识 `AFpp`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### advanced\advanced rules（记录标识 `adva`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### advanced\comp（记录标识 `acmp`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stages` | Stages | list |（可选） |
| `helpers` | Additional Helpers | list |（可选） |
| 　　↳ 列表项字段（helpers） | | | |
| 　　`type` | Type | enum |（可选；枚举:ahlp） |
| 　　`historical_prize_money` | Historical Performance Prize Money | list |（可选） |
| 　　↳ 列表项字段（historical_prize_money） | | | |
| 　　　　`id` | Ranking | integer | |
| 　　　　`prize_money` | Cash | cash | |
| 　　`finals_comp` | Finals Competition | database_record_unique_id |（可选；表:competition） |
| 　　`competition` | Super Cup Competition | database_record_unique_id |（可选；表:competition） |
| 　　`competition_2` | League Competition | database_record_unique_id |（可选；表:competition） |
| 　　`competition_3` | Cup Competition | database_record_unique_id |（可选；表:competition） |
| 　　`use_league_runner_cup` | Use League Runner-Up As Backup | boolean | |
| 　　`home_team` | League Winner Plays At Home | boolean | |
| 　　`stadium_rules` | Stadium Rules | enum |（可选；枚举:nstr） |
| 　　`time` | Time | time |（可选） |
| 　　`date` | Initial Market Pool Payment Date | date_fields | |
| 　　`date` | Date To Check | date_fields | |
| 　　`base_year_offset` | Base Year Offset | integer |（可选） |
| 　　`info_1` | Reason | enum |（可选） |
| 　　`year` | Year | integer |（可选） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`sequence` | Replacement Yellow Card Accumulative Method | enum |（可选） |
| 　　`subs_rules` | Substitution Rules | enum |（可选；枚举:subs） |
| 　　`date_flags` | Flags | multiple_enum |（可选） |
| 　　`number_rounds` | Number Of Rounds | integer |（可选） |
| 　　`number_dates` | Number Of Dates | integer |（可选） |
| 　　`number_dates_before_cutoff_date` | Number Of Dates Before Cutoff Date | integer |（可选） |
| 　　`ignore_competitions` | Competitions To Ignore When Generating Dates | list |（可选） |
| 　　↳ 列表项字段（ignore_competitions） | | | |
| 　　　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　　　`main_stage_name` | Main Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　　　`sub_stage_name` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`date_range` | Date Range | record |（可选） |
| 　　`alternative_dates` | Alternative Dates | list | |
| 　　↳ 列表项字段（alternative_dates） | | | |
| 　　　　`fixture_dates` | Fixture Date To Change | fixture_date |（可选） |
| 　　　　`day_offset` | Number Of Days To Move By | integer |（可选） |
| 　　　　`base_year_offset` | New Date Base Year Offset | integer |（可选） |
| 　　　　`fixture_dates_flags` | Flags | enum |（可选；枚举:Dflg） |
| 　　　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| 　　　　`stadium_rules` | Stadium Rules | enum |（可选；枚举:nstr） |
| 　　`number_teams` | Number Of Teams | integer | |
| 　　`number_matches` | Number of matches to store | integer | |
| 　　`competition` | Competition to store matches under | database_record_unique_id |（可选；表:competition） |
| 　　`index_1` | From Stage Index | integer |（可选） |
| 　　`index_3` | To Stage Index | integer |（可选） |
| 　　`index_2` | From Cup Round Index | integer |（可选） |
| 　　`index_4` | To Cup Round Index | integer |（可选） |
| 　　`number_players` | Number of players who played in other matches that should play | integer | |
| 　　`previous_matches` | Number of previous matches to check | integer | |
| 　　`following_matches` | Number of following matches to check | integer | |
| 　　`player_type` | Other Qualifications | enum |（可选） |
| 　　`cash` | Fine Amount | cash | |
| 　　`nclp` | Points | list | |
| 　　↳ 列表项字段（nclp） | | | |
| 　　　　`nation` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　　　`seeding` | Seeding | integer | |
| 　　　　`pts1` | — | integer | |
| 　　　　`pts2` | — | integer | |
| 　　　　`pts3` | — | integer | |
| 　　　　`pts4` | — | integer | |
| 　　　　`pts5` | — | integer | |
| 　　`g19p` | Points | list | |
| 　　↳ 列表项字段（g19p） | | | |
| 　　　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　　　`pts1` | — | integer | |
| 　　　　`pts2` | — | integer | |
| 　　　　`pts3` | — | integer | |
| 　　`competition` | Competition | enum |（可选） |
| 　　`index` | Stage Index | integer |（可选） |
| 　　`index` | Stage Index | integer | |
| 　　`sub_stage_name` | Sub Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`info_1` | Order | list | |
| 　　↳ 列表项字段（info_1） | | | |
| 　　　　`nation` | Nation Position | integer |（可选） |
| 　　　　`team` | Team Position | integer |（可选） |
| 　　　　`seeding_1` | Highest Seeding | integer |（可选） |
| 　　　　`seeding_2` | Lowest Seeding | integer |（可选） |
| 　　　　`seeding_to_set` | Seeding To Set | integer |（可选） |
| 　　`top_position` | Top Position | integer |（可选） |
| 　　`bottom_position` | Bottom Position | integer |（可选） |
| 　　`ecCp` | Continental Cup Places | list | |
| 　　↳ 列表项字段（ecCp） | | | |
| 　　　　`nCcP` | Number Of Continental Cup Places To Check | integer | |
| 　　　　`ettp` | New Top Position | integer |（可选） |
| 　　　　`etbp` | New Bottom Position | integer |（可选） |
| 　　`team_order` | Team Order | list | |
| 　　↳ 列表项字段（team_order） | | | |
| 　　　　`team` | — | integer | |
| 　　　　`group_index` | Group Index | integer |（可选） |
| 　　`competition` | Points from Competition | database_record_unique_id |（表:competition） |
| 　　`index_3` | Points to Competition Stage Index | integer | |
| 　　`subtype` | Extra Points Type | enum | |
| 　　`points` | Extra Points | integer | |
| 　　`number_matches` | Maximum Number of Matches | integer |（可选） |
| 　　`NtGB` | Good Behaviour Rule uses per Season | integer |（可选） |
| 　　`D24i` | Young Designated Player Full Season Salary Cap Impact (Under 24) | cash |（可选） |
| 　　`D21i` | Young Designated Player Full Season Salary Cap Impact (Under 21) | cash |（可选） |
| 　　`YDhs` | Young Designated Player Half Season Salary Cap Impact | cash |（可选） |
| 　　`AmaO` | Outside Playoffs Allocation Money | cash |（可选） |
| 　　`AcQf` | Continental Cup Qualification Allocation Money | cash |（可选） |
| 　　`spps` | Percentage of transfer MLS takes - Default | integer |（可选） |
| 　　`agps` | Percentage of transfer MLS takes - Academy Graduates and Reserve contract | integer |（可选） |
| 　　`dpps` | Percentage of transfer MLS takes - Designated Players | integer |（可选） |
| 　　`bdps` | Percentage of transfer MLS takes - Bought Down Designated Player | integer |（可选） |
| 　　`doth` | Percentage of transfer MLS takes - Drafted with 3+ years in MLS | integer |（可选） |
| 　　`dtwp` | Percentage of transfer MLS takes - Drafted with 2 years in MLS | integer |（可选） |
| 　　`donp` | Percentage of transfer MLS takes - Drafted with 1 year in MLS | integer |（可选） |
| 　　`MLsC` | MLS Salary Cap per Year | list | |
| 　　↳ 列表项字段（MLsC） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`MsCv` | Salary Cap - Amount | cash | |
| 　　`MgaM` | MLS General Allocation Money | list | |
| 　　↳ 列表项字段（MgaM） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`MgaV` | General Allocation Money - Amount | cash | |
| 　　`MtaM` | MLS Targeted Allocation Money | list | |
| 　　↳ 列表项字段（MtaM） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`MtaV` | Targeted Allocation Money - Amount | cash | |
| 　　`PciL` | MLS Maximum Player Cap Impact | list | |
| 　　↳ 列表项字段（PciL） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`PciV` | MLS Maximum Player Cap Impact - Amount | cash | |
| 　　`SmSL` | MLS Senior Minimum Salary | list | |
| 　　↳ 列表项字段（SmSL） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`SmSV` | MLS Senior Minimum Salary - Amount | cash | |
| 　　`RmSL` | MLS Reserve Minimum Salary | list | |
| 　　↳ 列表项字段（RmSL） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`RmSV` | MLS Reserve Minimum Salary - Amount | cash | |
| 　　`competition` | Points from Competition | database_record_unique_id |（表:competition） |
| 　　`extra_points_stage_finished_list` | Points from Competition Stage Finished | list | |
| 　　↳ 列表项字段（extra_points_stage_finished_list） | | | |
| 　　　　`index` | Stage Index | integer | |
| 　　`extra_points_list` | Extra Points | list | |
| 　　↳ 列表项字段（extra_points_list） | | | |
| 　　　　`is_extra_points_winner` | Is Winner Points | boolean | |
| 　　　　`points` | Points | integer | |
| 　　　　`teams` | Teams | list |（可选） |
| 　　`competition_2` | Points to Competition | database_record_unique_id |（表:competition） |
| 　　`index_3` | Points to Competition Stage Index | integer | |
| 　　`is_extra_points_update` | Is Points Update | boolean | |

### advanced\competitions（记录标识 `cmps`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `competitions` | Competitions | list |（可选） |
| 　　↳ 列表项字段（competitions） | | | |
| 　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　`division_level_required` | If Selected Division Level Is At Least | integer |（可选） |
| 　　`type` | Game Version | enum |（可选） |
| 　　`db_verson_start` | DB Version Start | string |（可选） |
| 　　`db_verson_end` | DB Version End | string |（可选） |
| 　　`dont_use_if_comp_not_found` | Don't Use If Competition Doesn't Exist | database_record_unique_id |（可选；表:competition） |

### advanced\conditional situational tests（记录标识 `nsts`，9 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `name` | Description | string |（可选） |
| `inac` | Disable Test | boolean | |
| `year` | Number Of Years | integer | |
| `lwdl` | Division Level | integer |（可选） |
| `Bktm` | Backup Teams | boolean |（可选） |
| `lwdv` | Custom Lower Division | boolean |（可选） |
| `Cstd` | Second Year Start Date | boolean |（可选） |
| `ETtw` | Forced Team Results | integer |（只读） |
| `ETtw` | Forced Team Results | list |（可选） |
| 　　↳ 列表项字段（ETtw） | | | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`reserve_type_1` | Team Type | enum |（可选；枚举:tmty） |
| 　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`stage_name` | Stage | database_record_unique_id |（可选；表:stage_name） |
| 　　`rsty` | Result | enum | |
| 　　`rpri` | Priority | integer |（可选） |

### advanced\cont cup qual rules（记录标识 `cnqr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### advanced\continent（记录标识 `cntr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### advanced\cup fate actions（记录标识 `cpfa`，45 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `type` | Type | enum | |
| `start_year` | Start Year | integer |（可选） |
| `end_year` | End Year | integer |（可选） |
| `minimum_number_teams` | Minimum Number Of Teams In Round | integer |（可选） |
| `maximum_number_teams` | Maximum Number Of Teams In Round | integer |（可选） |
| `stage_name` | Round Name | database_record_unique_id |（可选；表:stage_name） |
| `team` | Team | enum | |
| `seed_type` | Seed Type | enum |（可选） |
| `competition` | Competition | database_record_unique_id |（可选；表:competition） |
| `competition` | Continental Cup | database_record_unique_id |（可选；表:competition） |
| `reserve_type_1` | Team Type | enum |（可选；枚举:tmty） |
| `seeding` | Continental Cup Seeding | integer |（可选） |
| `seeding` | Seeding | integer |（可选） |
| `seeding_to_set` | Seeding To Set | integer |（可选） |
| `seeding` | Seeding To Match | integer |（可选） |
| `seeding` | Placing | integer |（可选） |
| `number_teams` | Number Of Teams | integer |（可选） |
| `playoff_winner` | Playoff Winner | boolean |（可选） |
| `new_fate` | League Fate To Allocate In Other Stage | enum |（枚举:lgft） |
| `next_division` | Division For Promoted Teams | database_record_unique_id |（可选；表:competition） |
| `next_division` | Division For Relegated Teams | database_record_unique_id |（可选；表:competition） |
| `search_child_comps` | Find Stage In Child Comps | boolean | |
| `increment_fate_places` | Increase Number Of Places For Fate | boolean |（可选） |
| `stage` | Stage[COMP stage type for menu] | id | |
| `backup_stage` | Backup Stage | id |（可选） |
| `stage` | Next Stage - Stage Index | integer |（可选） |
| `next_stage_main_stage_name` | Main Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `next_stage_main_stage_name` | Round Name | database_record_unique_id |（表:stage_name） |
| `next_stage_sub_stage_name` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `joint_competition` | Joint Competition | database_record_unique_id |（可选；表:competition） |
| `ranking_levels` | Ranking Levels | boolean | |
| `sort_teams` | Sort teams | enum |（可选） |
| `use_seeding_for_round` | Use Seeding For Round | boolean |（可选） |
| `qualified_type` | Qualification Type | enum | |
| `for_this_year` | For This Year | boolean |（可选） |
| `year` | Year Offset | integer |（可选） |
| `index_1` | Position | integer |（可选） |
| `hide_stage` | Hidden | boolean |（可选） |
| `base_year` | Use Rule In Year - Base Year | integer |（可选） |
| `base_year_interval` | Use Rule In Year - Base Year Interval | integer |（可选） |
| `add_duplicate_teams` | Allow Duplicate Teams | boolean |（可选） |
| `number_teams` | Number Of Teams | integer |（可选） |
| `number_teams_2` | Number Of Best Teams | integer |（可选） |
| `sort_teams` | Sort teams | enum |（可选） |
| `use_seeding_for_round` | Use Seeding For Round | boolean |（可选） |

### advanced\cup match（记录标识 `cpmt`，7 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `time` | Time | time |（可选） |
| `find_earliest_date` | Use Earliest Date Possible | boolean |（可选） |
| `day_of_week` | Day Of Week For Earliest Date | day_of_week | |
| `cup_special_date` | Special Date | enum |（可选；枚举:spcd） |
| `year` | Special Date Year | integer | |
| `match_rules` | Match Rules | multiple_enum |（可选；枚举:mtrl） |
| `offset_dates` | Offset Dates | list |（可选） |
| 　　↳ 列表项字段（offset_dates） | | | |
| 　　`day_offset` | Day Offset | integer |（可选） |
| 　　`time` | Time | time |（可选） |
| 　　`stadium_rules` | Stadium | enum |（可选；枚举:strl） |
| 　　`stadium` | Specific Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`number_matches` | No. Of Matches | integer |（可选） |

### advanced\cup rankings（记录标识 `cprk`，3 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `current` | Current Ranking | integer | |
| `high` | Highest Ranking | integer |（可选） |
| `low` | Lowest Ranking | integer |（可选） |

### advanced\cup round（记录标识 `cprn`，18 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stage_name` | Name | database_record_unique_id |（可选；表:stage_name） |
| `number_teams` | Number Of Teams | integer |（可选） |
| `number_extra_teams` | Number Of Teams Added To This Round | integer |（可选） |
| `number_matches` | Number Of Matches | integer |（可选） |
| `number_legs` | Number Of Legs | integer |（可选） |
| `number_replays` | Number Of Replays | integer |（可选） |
| `priority` | Fixture Priority | enum |（可选；枚举:prio） |
| `stadium_rules` | Stadium | enum |（可选；枚举:strl） |
| `draw_rules` | Draw Rules | multiple_enum |（可选；枚举:drls） |
| `subs_rules` | Substitution Rules | enum |（可选；枚举:subs） |
| `tv_dates` | TV Dates | list |（可选） |
| 　　↳ 列表项字段（tv_dates） | | | |
| 　　`number_matches` | No. Of Matches | integer | |
| 　　`day_offset` | Day Offset | integer |（可选） |
| 　　`new_day_of_week` | New Day | day_of_week |（可选） |
| 　　`new_time` | New Time | time |（可选） |
| 　　`leg_index` | Leg Index | integer |（可选） |
| 　　`tv_type` | TV Type | enum |（枚举:tvts） |
| 　　`matches_type` | Match Type | enum |（枚举:tvmt） |
| 　　`min_clash_days` | Minimum Clash Days | integer |（可选） |
| 　　`televise_replay` | Televise Replay | boolean |（可选） |
| `cup_tie_mappings` | Cup Tie Mappings | list |（可选） |
| 　　↳ 列表项字段（cup_tie_mappings） | | | |
| 　　`cup_tie_index` | Tie Index (0 = first) | integer | |
| 　　`home_team_index` | Home Team Index | integer |（可选） |
| 　　`away_team_index` | Away Team Index | integer |（可选） |
| 　　`home_last_cup_tie_team_index` | Home Team Last Round Tie Team Index | enum | |
| 　　`home_last_cup_tie` | Home Team Last Round Tie Index | integer |（可选） |
| 　　`away_last_cup_tie_team_index` | Away Team Last Round Tie Team Index | enum | |
| 　　`away_last_cup_tie` | Away Team Last Round Tie Index | integer |（可选） |
| `child_region_limits` | Regional Draw Groups | list |（可选） |
| 　　↳ 列表项字段（child_region_limits） | | | |
| 　　`number_teams` | Number Of Teams | integer |（可选） |
| 　　`north_limit` | North Limit | database_record_unique_id |（可选；表:city） |
| 　　`south_limit` | South Limit | database_record_unique_id |（可选；表:city） |
| 　　`east_limit` | East Limit | database_record_unique_id |（可选；表:city） |
| 　　`west_limit` | West Limit | database_record_unique_id |（可选；表:city） |
| 　　`child_region_limits` | Advanced Rules | list |（可选） |
| 　　↳ 列表项字段（child_region_limits） | | | |
| 　　　　`city` | City To Use As Boundary | database_record_unique_id |（可选；表:city） |
| 　　　　`type` | City Boundary Type | enum | |
| 　　　　`local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| 　　　　`regional_division` | Regional Division | database_record_unique_id |（可选；表:competition） |
| 　　　　`info_1` | Chance | integer |（可选） |
| `stage_seedings` | Seedings For Round | list |（可选） |
| `losing_team_ranking_order` | Rankings For Losing Teams | record |（可选） |
| `valid_rules` | Valid Cup Draw Rules | list |（可选） |
| 　　↳ 列表项字段（valid_rules） | | | |
| 　　`type` | Type | enum | |
| 　　`info_1` | Division 1 | database_record_unique_id |（表:competition） |
| 　　`info_2` | Division 2 | database_record_unique_id |（表:competition） |
| 　　`info_1` | Nation 1 | database_record_unique_id |（可选；表:nation） |
| 　　`info_2` | Nation 2 | database_record_unique_id |（可选；表:nation） |
| 　　`distance` | Distance In Miles | integer | |
| 　　`seeding_1` | Seeding 1 | integer |（可选） |
| 　　`seeding_list_1` | Seeding 1 | list |（可选） |
| 　　`seeding_2` | Seeding 2 | integer |（可选） |
| 　　`seeding_list_2` | Seeding 2 | list |（可选） |
| 　　`use_seedings_for_round` | Use seeding for round instead of overall seeding | boolean |（可选） |
| 　　`index_1` | Cup Team Index 1 | integer | |
| 　　`index_2` | Cup Team Index 2 | integer | |
| 　　`index_1` | Cup Team Start Index | integer | |
| 　　`index_2` | Cup Team End Index | integer | |
| 　　`start_cup_tie_index` | First Cup Tie Index | integer |（可选） |
| 　　`end_cup_tie_index` | Last Cup Tie Index | integer |（可选） |
| 　　`assert_if_used` | Warn If Rule Isn't Used | boolean |（可选） |
| `offset_dates` | Offset Dates | list |（可选） |
| 　　↳ 列表项字段（offset_dates） | | | |
| 　　`day_offset` | Day Offset | integer |（可选） |
| 　　`time` | Time | time |（可选） |
| 　　`leg_index` | Leg Index | integer |（可选） |
| 　　`main_stage_name` | Key Fixture Date - Main Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`sub_stage_name` | Key Fixture Date - Sub-Stage Name | database_record_unique_id |（表:stage_name） |
| 　　`info_1` | Key Fixture Date - Info 1 | integer |（可选） |
| 　　`info_2` | Key Fixture Date - Info 2 | integer |（可选） |
| 　　`stadium_rules` | Stadium Rules | enum |（可选；枚举:strl） |
| 　　`stadium` | Specific Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`number_matches` | No. Of Matches | integer | |
| `fixture_order` | Cup Tie Order | list |（可选） |
| 　　↳ 列表项字段（fixture_order） | | | |
| 　　`type` | Type | enum | |
| 　　`nation` | Nation | database_record_unique_id |（表:nation） |

### advanced\database test\broken stage rules（记录标识 `bStR`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `ETbr` | Broken Rules | list | |
| 　　↳ 列表项字段（ETbr） | | | |
| 　　`CRid` | ID | integer |（只读） |
| 　　`competition` | Competition | database_record_unique_id |（只读；表:competition） |
| 　　`year` | Year | string |（只读） |
| 　　`cmsi` | Main Stage Index | integer |（只读） |
| 　　`cssi` | Sub Stage Index | integer |（只读） |
| 　　`titl` | Heading | string |（只读） |
| 　　`CRtx` | Rule | string |（只读） |
| 　　`CRSt` | Status | enum |（可选） |
| 　　`CROt` | Correct Rule | string | |
| 　　`CRCm` | Editor Comment | string |（可选） |
| 　　`CROm` | ORDB Comment | string |（可选） |
| 　　`CRla` | Lock For All Game Types | boolean | |
| 　　`CRay` | For All Years | boolean | |
| 　　`CRbn` | Bug Number | integer |（可选） |

### advanced\database test\club test（记录标识 `cbts`，30 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `pssd` | Pre-Season Start Date | string | |
| `sosd` | Season Start Date | string | |
| `eosd` | Season End Date | string | |
| `mssd` | Mid-Season Start Date | string | |
| `msed` | Mid-Season End Date | string | |
| `frsd` | Next Friendly Start Date | date | |
| `fred` | Next Friendly End Date | date | |
| `cwsd` | Current Transfer Window Start Date | date | |
| `cwed` | Current Transfer Window End Date | date | |
| `nwsd` | Next Transfer Window Start Date | date | |
| `nwed` | Next Transfer Window End Date | date | |
| `ETev` | Events | list |（只读） |
| 　　↳ 列表项字段（ETev） | | | |
| 　　`date` | Date | date | |
| 　　`text` | Description | string | |
| `EDlp` | Loan Players | database_record_list |（表:person） |
| `EDlr` | Buying Team Loan Rules | list |（只读） |
| 　　↳ 列表项字段（EDlr） | | | |
| 　　`text` | Rule | string | |
| `Estr` | Selling Team Loan Rules | list |（只读） |
| 　　↳ 列表项字段（Estr） | | | |
| 　　`text` | Rule | string | |
| `Eslp` | Player To Add | database_record_unique_id |（可选；表:person） |
| `Eslc` | Player To Add - Main Club | database_record_unique_id |（只读；可选；表:club） |
| `Exdt` | Loan Expiry Date | enum |（枚举:LxTs） |
| `Epxd` | Possible Expiry Dates | multiple_enum |（只读；可选；枚举:LxEd） |
| `Ealp` | — | button | |
| `Elpe` | Loan Player Error | string | |
| `EDid` | Int. Duty Players | list | |
| 　　↳ 列表项字段（EDid） | | | |
| 　　`Cstd` | Date | date | |
| 　　`Cend` | Date | date | |
| 　　`numb` | Count | integer | |
| `EDpz` | TV/Prize Money | list | |
| 　　↳ 列表项字段（EDpz） | | | |
| 　　`date` | Date | date | |
| 　　`cash` | Prize Money | cash | |
| 　　`tota` | Total | cash | |
| 　　`fxnm` | Competition | database_record_unique_id |（可选；表:fixture_name） |
| 　　`pzty` | Type | enum | |
| 　　`otem` | Other Team | database_record_unique_id |（可选；表:team） |
| `EDkt` | Other Teams To Check | database_record_list |（表:team） |
| `EDkc` | Competition | database_record_unique_id |（可选；表:competition） |
| `EDkh` | Kit Selection - Home | list | |
| 　　↳ 列表项字段（EDkh） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`hhti` | Home Index | integer |（只读） |
| 　　`hhts` | Home Shirt | colours_example | |
| 　　`hhth` | Home Shorts | colours_example | |
| 　　`hhtk` | Home Socks | colours_example | |
| 　　`hati` | Away Index | integer |（只读） |
| 　　`hats` | Away Shirt | colours_example | |
| 　　`hath` | Away Shorts | colours_example | |
| 　　`hatk` | Away Socks | colours_example | |
| 　　`hhtx` | Home Title | colours_example | |
| 　　`hatx` | Away Title | colours_example | |
| 　　`hhic` | Home Icon | colours_example | |
| 　　`haic` | Away Icon | colours_example | |
| 　　`hgic` | Home GK Icon | colours_example |（可选） |
| 　　`agic` | Away GK Icon | colours_example |（可选） |
| 　　`hgsh` | Home GK Shirt | colours_example | |
| 　　`agsh` | Away GK Shirt | colours_example | |
| 　　`offs` | Official Shirt | colours_example | |
| `EDka` | Kit Selection - Away | list | |
| 　　↳ 列表项字段（EDka） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`hhti` | Home Index | integer |（只读） |
| 　　`hhts` | Home Shirt | colours_example | |
| 　　`hhth` | Home Shorts | colours_example | |
| 　　`hhtk` | Home Socks | colours_example | |
| 　　`hati` | Away Index | integer |（只读） |
| 　　`hats` | Away Shirt | colours_example | |
| 　　`hath` | Away Shorts | colours_example | |
| 　　`hatk` | Away Socks | colours_example | |
| 　　`hhtx` | Home Title | colours_example | |
| 　　`hatx` | Away Title | colours_example | |
| 　　`hhic` | Home Icon | colours_example | |
| 　　`haic` | Away Icon | colours_example | |
| 　　`hgic` | Home GK Icon | colours_example |（可选） |
| 　　`agic` | Away GK Icon | colours_example |（可选） |
| 　　`hgsh` | Home GK Shirt | colours_example | |
| 　　`agsh` | Away GK Shirt | colours_example | |
| 　　`offs` | Official Shirt | colours_example | |
| `EDkn` | Kit Selection - Neutral | list | |
| 　　↳ 列表项字段（EDkn） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`hhti` | Home Index | integer |（只读） |
| 　　`hhts` | Home Shirt | colours_example | |
| 　　`hhth` | Home Shorts | colours_example | |
| 　　`hhtk` | Home Socks | colours_example | |
| 　　`hati` | Away Index | integer |（只读） |
| 　　`hats` | Away Shirt | colours_example | |
| 　　`hath` | Away Shorts | colours_example | |
| 　　`hatk` | Away Socks | colours_example | |
| 　　`hhtx` | Home Title | colours_example | |
| 　　`hatx` | Away Title | colours_example | |
| 　　`hhic` | Home Icon | colours_example | |
| 　　`haic` | Away Icon | colours_example | |
| 　　`hgic` | Home GK Icon | colours_example |（可选） |
| 　　`agic` | Away GK Icon | colours_example |（可选） |
| 　　`hgsh` | Home GK Shirt | colours_example | |
| 　　`agsh` | Away GK Shirt | colours_example | |
| 　　`offs` | Official Shirt | colours_example | |
| `EDcp` | Competitions | list |（可选） |
| 　　↳ 列表项字段（EDcp） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`comp` | Competition | database_record_unique_id |（表:fixture_name） |
| 　　`orgh` | Original Ranking | string | |
| 　　`curr` | Current Ranking | string | |
| `EDtf` | Fixtures | list |（可选） |
| 　　↳ 列表项字段（EDtf） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`year` | Years | list | |
| 　　↳ 列表项字段（year） | | | |
| 　　　　`year` | Year | integer | |
| 　　　　`fixs` | Fixtures | list | |
| 　　↳ 列表项字段（fixs） | | | |
| 　　　　　　`date` | Date | date | |
| 　　　　　　`time` | Time | time | |
| 　　　　　　`EDDP` | Days To Last | string |（可选） |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`comp` | Competition | database_record_unique_id |（表:fixture_name） |
| 　　　　　　`stad` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　　　　　`scor` | Score | string | |
| 　　　　　　`venu` | Venue | enum | |
| 　　　　　　`tvty` | TV | enum | |
| 　　　　　　`dtcr` | Created | date | |
| 　　　　　　`text` | History | string |（可选） |
| 　　　　　　`prio` | Priority | integer | |
| 　　　　　　`lpnd` | Last Possible Date | string | |
| 　　　　　　`fbst` | Fixture Block Start Date | date | |
| 　　　　　　`fben` | Fixture Block End Date | date | |
| 　　　　　　`fbff` | Fixture Block First Fixture Date | date | |
| 　　　　　　`fblf` | Fixture Block Last Fixture Date | date | |
| 　　　　　　`EDmf` | — | button | |

### advanced\database test\comp rules（记录标识 `ctru`，5 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `index` | Index | integer | |
| `type` | Type | enum | |
| `stnm` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| `grps` | Groups | list |（只读） |
| 　　↳ 列表项字段（grps） | | | |
| 　　`stnm` | Group | database_record_unique_id |（表:fixture_name） |
| `stgs` | Rounds[COMP stage type for panel] | list |（只读） |
| 　　↳ 列表项字段（stgs） | | | |
| 　　`stnm` | Round[COMP stage type for panel] | database_record_unique_id |（表:fixture_name） |

### advanced\database test\comp test（记录标识 `cpts`，28 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `EDlk` | Licensed Kits | list | |
| 　　↳ 列表项字段（EDlk） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`indx` | Kit | enum |（只读） |
| 　　`lcsh` | Licensed Shirt | colours_example | |
| 　　`dbsh` | Database Shirt | colours_example | |
| 　　`dbst` | Database Shorts | colours_example | |
| 　　`dbsk` | Database Socks | colours_example | |
| `EDtc` | Colours / Badges | list | |
| 　　↳ 列表项字段（EDtc） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`indx` | Kit | enum | |
| 　　`titl` | Title | colours_example | |
| 　　`icon` | Pitch Icon | colours_example | |
| 　　`badg` | Badge | colours_example | |
| 　　`icnp` | Icon | colours_example | |
| `EDst` | Start Year | integer | |
| `EDen` | End Year | integer | |
| `EDic` | Show Draw Dates | boolean | |
| `EDfd` | Show Failed Dates | boolean | |
| `EDs1` | Show Saturdays | boolean | |
| `EDs2` | Show Sundays | boolean | |
| `EDs3` | Show Mondays | boolean | |
| `EDs4` | Show Tuesdays | boolean | |
| `EDs5` | Show Wednesdays | boolean | |
| `EDs6` | Show Thursdays | boolean | |
| `EDs7` | Show Fridays | boolean | |
| `EDsr` | Show Stadiums | boolean | |
| `ELfm` | Limit Fixtures Moved Displayed | boolean | |
| `EDo1` | Other Competition To Include | database_record_unique_id |（可选；表:competition） |
| `EDo2` | Other Competition To Include | database_record_unique_id |（可选；表:competition） |
| `EDo3` | Other Competition To Include | database_record_unique_id |（可选；表:competition） |
| `EDo4` | Other Competition To Include | database_record_unique_id |（可选；表:competition） |
| `EDo5` | Other Competition To Include | database_record_unique_id |（可选；表:competition） |
| `EDer` | Errors | list | |
| 　　↳ 列表项字段（EDer） | | | |
| 　　`text` | Error | string | |
| `EDsp` | Special Dates | list | |
| 　　↳ 列表项字段（EDsp） | | | |
| 　　`index` | Special Date | enum |（枚举:spcd） |
| 　　`date` | Date | date | |
| `EDsc` | Schedule | list |（只读） |
| 　　↳ 列表项字段（EDsc） | | | |
| 　　`date` | Date | date | |
| 　　`day_of_week` | Day Of Week | day_of_week | |
| 　　`time` | Time | time | |
| 　　`stadium_rules` | Stadium | enum |（可选；枚举:strl） |
| 　　`IsSp` | Is Specified Date | boolean |（可选） |
| 　　`comp` | Competition | database_record_unique_id |（表:competition） |
| 　　`year` | Year | integer | |
| 　　`file` | File | string |（只读；可选） |
| 　　`text` | Description | string | |
| `ETad` | This button adds a rule group / division level | button | |
| `ETrd` | Date when new league is added | date |（只读） |
| `Eccn` | Nation Qualification Systems | list |（只读） |
| 　　↳ 列表项字段（Eccn） | | | |
| 　　`year` | Year | integer | |
| 　　`natl` | Nations | list | |
| 　　↳ 列表项字段（natl） | | | |
| 　　　　`indx` | Position | integer |（可选） |
| 　　　　`ETcn` | Nation | database_record_unique_id |（表:nation） |
| 　　　　`in_1` | Cup 1 Places | string |（可选） |
| 　　　　`in_2` | Cup 2 Places | string |（可选） |
| 　　　　`in_3` | Cup 3 Places | string |（可选） |
| 　　　　`quls` | Qualifications | list | |
| 　　↳ 列表项字段（quls） | | | |
| 　　　　　　`comp` | Competition | database_record_unique_id |（表:competition） |
| 　　　　　　`seed` | Seeding | integer | |
| 　　　　　　`stnm` | Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`StFl` | Flags | multiple_enum | |
| 　　　　　　`ntms` | Number Of Places | integer | |
| 　　　　　　`team` | Qualified Teams | integer | |
| 　　　　　　`Cmp2` | Other Competition | database_record_unique_id |（表:competition） |
| 　　　　　　`in_2` | Other Competition Year | integer | |
| 　　　　　　`Cmp3` | Other Competition 2 | database_record_unique_id |（表:competition） |
| 　　　　　　`in_3` | Other Competition 2 Year | integer | |
| 　　　　　　`low` | Lowest League Place | integer | |
| 　　　　　　`team` | Teams | list | |
| 　　↳ 列表项字段（team） | | | |
| 　　　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　　　`info` | Info | enum |（枚举:rtif） |
| 　　　　`tpds` | Top Division Teams | list | |
| 　　↳ 列表项字段（tpds） | | | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`info` | Info | enum |（枚举:rtif） |
| 　　　　　　`posn` | League Position | integer | |
| 　　　　　　`high` | Highest Position | integer | |
| 　　　　　　`low` | Lowest Position | integer | |
| `ETcs` | Nation Club Co-Efficient scores | list |（只读） |
| 　　↳ 列表项字段（ETcs） | | | |
| 　　`ETcn` | Nation | database_record_unique_id |（表:nation） |
| 　　`ET1y` | Year 1 | real |（只读） |
| 　　`ET2y` | Year 2 | real |（只读） |
| 　　`ET3y` | Year 3 | real |（只读） |
| 　　`ET4y` | Year 4 | real |（只读） |
| 　　`ET5y` | Year 5 | real |（只读） |
| 　　`ETcy` | Current Year Coefficient Total | real |（只读） |
| 　　`ETny` | Next Year Coefficient Total | real |（只读） |
| `ETar` | Years | list | |
| 　　↳ 列表项字段（ETar） | | | |
| 　　`year` | Year | integer | |
| 　　`file` | File | string | |
| 　　`branch` | Branch | integer | |
| 　　`version` | Version | integer | |
| 　　`description` | Description | string | |
| 　　`ETtm` | Current Teams | integer | |
| 　　`ETsg` | Stages | list |（只读） |
| 　　↳ 列表项字段（ETsg） | | | |
| 　　　　`index` | Index | integer | |
| 　　　　`type` | Type | enum | |
| 　　　　`stnm` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`stfn` | Finished | boolean | |
| 　　　　`number_teams` | Number Of Teams | integer | |
| 　　　　`ETtm` | Rankings | list |（只读） |
| 　　↳ 列表项字段（ETtm） | | | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`orgh` | Est. High | integer | |
| 　　　　　　`orgl` | Est. Low | integer | |
| 　　　　　　`curr` | Current | integer | |
| 　　　　　　`higr` | Highest | integer | |
| 　　　　　　`lowr` | Lowest | integer | |
| 　　　　　　`ahgr` | Adj. Highest | integer | |
| 　　　　　　`pror` | Projected | integer | |
| 　　　　　　`hpro` | High Proj. | integer | |
| 　　　　　　`lpro` | Low Proj. | integer | |
| 　　　　　　`orlg` | Orig Lge. | integer | |
| 　　　　　　`crlg` | Curr Lg.Rank | integer | |
| 　　　　　　`sslr` | Starting Stage Rank | integer | |
| 　　　　　　`EdTr` | Stage | button | |
| 　　　　　　`lpos` | Pos | integer | |
| 　　　　　　`pots` | Pts[(points)] | integer | |
| 　　　　　　`rksc` | Ranking Score | integer | |
| 　　　　　　`rkin` | Info | string | |
| 　　　　　　`ccql` | Continental Cup Qualification | string | |
| 　　　　　　`fsst` | First Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`lsst` | Last Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`start_date` | Start Date | date |（可选） |
| 　　　　　　`hist` | History | list | |
| 　　↳ 列表项字段（hist） | | | |
| 　　　　　　　　`date` | Date | date | |
| 　　　　　　　　`curr` | Current | integer | |
| 　　　　　　　　`higr` | Highest | integer | |
| 　　　　　　　　`lowr` | Lowest | integer | |
| 　　　　　　　　`EdTr` | Stage | integer | |
| 　　　　　　　　`name` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`ETcr` | Ranking Levels | list |（只读） |
| 　　↳ 列表项字段（ETcr） | | | |
| 　　　　　　`curr` | Ranking | integer | |
| 　　　　　　`number_teams` | Number Of Teams | integer | |
| 　　　　　　`rkin` | Info | string | |
| 　　　　`grps` | Groups[COMP stage type for panel] | list |（只读） |
| 　　↳ 列表项字段（grps） | | | |
| 　　　　　　`stnm` | Group[COMP stage type for menu] | database_record_unique_id |（表:fixture_name） |
| 　　　　　　`lgtb` | League Table | list | |
| 　　↳ 列表项字段（lgtb） | | | |
| 　　　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　　　`comp` | Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　　　`Cmp2` | Other Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　　　`mntd` | Main Team Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　　　`fate` | Fate | enum | |
| 　　　　　　　　`ftrs` | Fate Reason | enum |（可选） |
| 　　　　　　　　`plac` | Place | enum | |
| 　　　　　　　　`exft` | Extra Fate | multiple_enum |（枚举:ExFt） |
| 　　　　　　　　`ltrs` | Flags | multiple_enum | |
| 　　　　　　　　`cncp` | Continental Cup | string | |
| 　　　　　　　　`cncm` | Cont. Cup Map Place | database_record_unique_id |（表:fixture_name） |
| 　　　　　　　　`seeding` | Seeding | integer | |
| 　　　　　　　　`play` | Pld | integer | |
| 　　　　　　　　`mxlg` | Max Games | integer | |
| 　　　　　　　　`gwon` | W | integer | |
| 　　　　　　　　`gdrn` | D | integer | |
| 　　　　　　　　`glst` | L | integer | |
| 　　　　　　　　`gfor` | For | integer | |
| 　　　　　　　　`gaga` | Ag | integer | |
| 　　　　　　　　`pots` | Pts[(points)] | string | |
| 　　　　　　　　`mpts` | Max Pts | string | |
| 　　　　　　　　`gfaw` | For (A) | integer | |
| 　　　　　　　　`higp` | Highest | integer | |
| 　　　　　　　　`lowp` | Lowest | integer | |
| 　　　　　　　　`higr` | High Rank | integer | |
| 　　　　　　　　`lowr` | Low Rank | integer | |
| 　　　　　　　　`rkin` | Info | string | |
| 　　　　　　　　`ccql` | Continental Cup Qualification | string | |
| 　　　　　　　　`fsst` | First Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　　　`lsst` | Last Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　　　`nxht` | Next Higher Team | database_record_unique_id |（表:team） |
| 　　　　　　　　`nxhd` | Next Higher Team Division | database_record_unique_id |（表:competition） |
| 　　　　　　`ETmp` | Map | widget | |
| 　　　　`cptm` | Teams | list | |
| 　　↳ 列表项字段（cptm） | | | |
| 　　　　　　`indx` | Index | integer | |
| 　　　　　　`round_index` | Round[COMP stage type for menu] | integer | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`seeding` | Seeding | integer | |
| 　　　　　　`Cdvi` | Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　`CmpL` | Division Level | integer |（只读；可选） |
| 　　　　　　`Cldi` | Last Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　`Clps` | Last Position | integer |（可选） |
| 　　　　　　`Cnti` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　　　`rnds` | Rounds[COMP stage type for panel] | list |（只读） |
| 　　↳ 列表项字段（rnds） | | | |
| 　　　　　　`stnm` | Round[COMP stage type for menu] | database_record_unique_id |（表:stage_name） |
| 　　　　　　`number_matches` | Number Of Matches | integer | |
| 　　　　　　`number_teams` | Number Of Teams | integer | |
| 　　　　　　`number_extra_teams` | Number Of Teams Added To This Round | integer | |
| 　　　　　　`number_legs` | Number Of Legs | integer | |
| 　　　　　　`matc` | Cup Ties | list | |
| 　　↳ 列表项字段（matc） | | | |
| 　　　　　　　　`hmtm` | Home Team | database_record_unique_id |（可选；表:team） |
| 　　　　　　　　`hmdv` | Home Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　　　`hmts` | Home Seeding | integer | |
| 　　　　　　　　`hmgp` | Home Group | integer | |
| 　　　　　　　　`awtm` | Away Team | database_record_unique_id |（可选；表:team） |
| 　　　　　　　　`awdv` | Away Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　　　`awts` | Away Seeding | integer | |
| 　　　　　　　　`awgp` | Away Group | integer | |
| 　　　　　　　　`vctu` | Valid Rules Tries | integer | |
| 　　　　　　　　`winr` | Winning Team | database_record_unique_id |（可选；表:team） |
| 　　　　　　　　`stad` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　　　　　　　`fxsr` | Stadium | enum |（可选；枚举:strl） |
| 　　　　　　　　`dstm` | Distance Between Teams | integer |（可选） |
| 　　　　　　　　`hmds` | Home Team To Stadium | integer |（可选） |
| 　　　　　　　　`awds` | Away Team To Stadium | integer |（可选） |
| 　　　　　　　　`ctdr` | Drawn | boolean | |
| 　　　　`lgtb` | League Table | list | |
| 　　↳ 列表项字段（lgtb） | | | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`comp` | Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　`mntd` | Main Team Division | database_record_unique_id |（可选；表:competition） |
| 　　　　　　`fate` | Fate | enum | |
| 　　　　　　`ftrs` | Fate Reason | enum |（可选） |
| 　　　　　　`plac` | Place | enum | |
| 　　　　　　`exft` | Extra Fate | multiple_enum |（枚举:ExFt） |
| 　　　　　　`ltrs` | Flags | multiple_enum | |
| 　　　　　　`cncp` | Continental Cup | string | |
| 　　　　　　`cncm` | Cont. Cup Map Place | database_record_unique_id |（表:fixture_name） |
| 　　　　　　`seeding` | Seeding | integer | |
| 　　　　　　`play` | Pld | integer | |
| 　　　　　　`mxlg` | Max Games | integer | |
| 　　　　　　`gwon` | W | integer | |
| 　　　　　　`gdrn` | D | integer | |
| 　　　　　　`glst` | L | integer | |
| 　　　　　　`gfor` | For | integer | |
| 　　　　　　`gaga` | Ag | integer | |
| 　　　　　　`pots` | Pts[(points)] | string | |
| 　　　　　　`mpts` | Max Pts | string | |
| 　　　　　　`higp` | Highest | integer | |
| 　　　　　　`lowp` | Lowest | integer | |
| 　　　　　　`gfaw` | For (A) | integer | |
| 　　　　　　`higr` | High Rank | integer | |
| 　　　　　　`lowr` | Low Rank | integer | |
| 　　　　　　`rkin` | Info | string | |
| 　　　　　　`ccql` | Continental Cup Qualification | string | |
| 　　　　　　`fsst` | First Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`lsst` | Last Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`nxht` | Next Higher Team | database_record_unique_id |（表:team） |
| 　　　　　　`nxhd` | Next Higher Team Division | database_record_unique_id |（表:competition） |
| 　　　　`avpt` | Average Points | list | |
| 　　↳ 列表项字段（avpt） | | | |
| 　　　　　　`year` | Years | list | |
| 　　↳ 列表项字段（year） | | | |
| 　　　　　　　　`year` | Year | string | |
| 　　　　　　　　`play` | Pld | integer | |
| 　　　　　　　　`pots` | Pts[(points)] | string | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`play` | Pld | integer | |
| 　　　　　　`plty` | Played This Year | string | |
| 　　　　　　`ptty` | Points This Year | string | |
| 　　　　　　`pots` | Pts[(points)] | string | |
| 　　　　　　`orgh` | Est. High | integer | |
| 　　　　　　`orgl` | Est. Low | integer | |
| 　　　　　　`curr` | Current | integer | |
| 　　　　　　`higp` | Highest | integer | |
| 　　　　　　`lowp` | Lowest | integer | |
| 　　　　　　`higr` | High Rank | integer | |
| 　　　　　　`lowr` | Low Rank | integer | |
| 　　　　　　`ahgr` | Adj. Highest | integer | |
| 　　　　　　`pror` | Projected | integer | |
| 　　　　　　`hpro` | High Proj. | integer | |
| 　　　　　　`lpro` | Low Proj. | integer | |
| 　　　　　　`orlg` | Orig Lge. | integer | |
| 　　　　　　`crlg` | Curr Lg.Rank | integer | |
| 　　　　　　`sslr` | Starting Stage Rank | integer | |
| 　　　　　　`EdTr` | Stage | button | |
| 　　　　　　`lpos` | Pos | integer | |
| 　　　　　　`rksc` | Ranking Score | integer | |
| 　　　　　　`rkin` | Info | string | |
| 　　　　　　`ccql` | Continental Cup Qualification | string | |
| 　　　　　　`fsst` | First Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`lsst` | Last Stage | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`start_date` | Start Date | date |（可选） |
| 　　　　　　`hist` | History | list | |
| 　　↳ 列表项字段（hist） | | | |
| 　　　　　　　　`date` | Date | date | |
| 　　　　　　　　`curr` | Current | integer | |
| 　　　　　　　　`higr` | Highest | integer | |
| 　　　　　　　　`lowr` | Lowest | integer | |
| 　　　　　　　　`EdTr` | Stage | integer | |
| 　　　　　　　　`name` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`ETmp` | Map | widget | |
| 　　　　`EDtr` | Team Rules | list | |
| 　　　　`Espl` | Stadium Pool | database_record_list |（表:stadium） |
| 　　`ETsr` | Rules | list | |
| 　　`ETns` | Next Season Rules | list |（只读） |
| 　　`Erch` | Next Season Rules Changes | list |（只读） |
| 　　↳ 列表项字段（Erch） | | | |
| 　　　　`titl` | Heading | string |（只读） |
| 　　　　`text` | Rule | string |（只读） |
| 　　`Eftr` | Team Rules | list | |
| 　　`ETfx` | Fixtures | list |（只读） |
| 　　↳ 列表项字段（ETfx） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`fixs` | Number Of Fixtures | integer | |
| 　　　　`fxnm` | Stage[COMP stage type for menu] | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`rndi` | Round[COMP stage type for menu] | string |（只读；可选） |
| 　　　　`prio` | Priority | string |（只读；可选） |
| 　　　　`text` | Matches Moved | integer |（可选） |
| 　　　　`fixs` | Fixtures | list | |
| 　　↳ 列表项字段（fixs） | | | |
| 　　　　　　`time` | Time | time |（只读） |
| 　　　　　　`hmtm` | Home Team | database_record_unique_id |（只读；表:team） |
| 　　　　　　`awtm` | Away Team | database_record_unique_id |（只读；表:team） |
| 　　　　　　`fxnm` | Stage[COMP stage type for menu] | database_record_unique_id |（只读；可选；表:fixture_name） |
| 　　　　　　`fxst` | Stadium | database_record_unique_id |（只读；可选；表:stadium） |
| 　　　　　　`fxsr` | Stadium Rules | enum |（只读；可选；枚举:nstr） |
| 　　　　　　`subs_rules` | Substitution Rules | enum |（只读；枚举:subs） |
| 　　　　　　`rndi` | Round[COMP stage type for menu] | integer |（只读；可选） |
| 　　　　　　`scor` | Score | string |（只读） |
| 　　　　　　`tvty` | TV | enum |（只读；可选） |
| 　　　　　　`hmmn` | Home TV Money | cash |（只读） |
| 　　　　　　`awmn` | Away TV Money | cash |（只读） |
| 　　　　　　`prio` | Priority | integer |（只读） |
| 　　　　　　`dtcr` | Created | date | |
| 　　　　　　`text` | History | string |（只读；可选） |
| 　　`ETmf` | Fixtures Moved | list |（只读） |
| 　　↳ 列表项字段（ETmf） | | | |
| 　　　　`date` | Original Date | date | |
| 　　　　`new_date` | New Date | date | |
| 　　　　`hmtm` | Home Team | database_record_unique_id |（只读；表:team） |
| 　　　　`awtm` | Away Team | database_record_unique_id |（只读；表:team） |
| 　　　　`fxst` | Stadium | database_record_unique_id |（只读；可选；表:stadium） |
| 　　　　`text` | History | string |（只读；可选） |
| 　　`ETtm` | Prize Money | list |（只读） |
| 　　↳ 列表项字段（ETtm） | | | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`nati` | Nation | database_record_unique_id |（表:nation） |
| 　　　　`cash` | Prize Money | cash | |
| 　　　　`intv` | Initial TV Money | cash | |
| 　　　　`fntv` | Final TV Money | cash | |
| 　　　　`tvmn` | Other TV Money | cash | |
| 　　`ETtm` | Dates | list |（只读） |
| 　　↳ 列表项字段（ETtm） | | | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`cosd` | Competition Start Date | date | |
| 　　　　`pssd` | Pre-Season Start Date | string | |
| 　　　　`sosd` | Season Start Date | string | |
| 　　　　`eosd` | Season End Date | string | |
| 　　　　`mssd` | Mid-Season Start Date | string | |
| 　　　　`msed` | Mid-Season End Date | string | |
| 　　`ETss` | Squad Selection Rules | list |（只读） |
| 　　↳ 列表项字段（ETss） | | | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`ETss` | Squad Selection Rules | integer | |
| 　　　　`fail` | Rules Failed | integer | |
| 　　　　`ETss` | Squad Selection Rules | list | |
| 　　↳ 列表项字段（ETss） | | | |
| 　　　　　　`match_fixture_rules` | Is Match Rule | boolean | |
| 　　　　　　`text` | Description | string | |
| 　　　　　　`in_1` | Total | integer | |
| 　　　　　　`in_2` | Adjusted Total | integer | |
| 　　　　　　`description` | Description | string | |
| 　　　　　　`plys` | Players | database_record_list |（表:person） |
| 　　`ETrg` | Regional Division Scoring | list |（只读） |
| 　　↳ 列表项字段（ETrg） | | | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`city` | City | database_record_unique_id |（可选；表:city） |
| 　　　　`local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| 　　　　`CLat` | Latitude | real |（只读；可选） |
| 　　　　`CLon` | Longitude | real |（只读；可选） |
| 　　　　`Cldi` | Last Division | database_record_unique_id |（可选；表:competition） |
| 　　　　`Cdvi` | Division | database_record_unique_id |（可选；表:competition） |
| 　　　　`bscm` | Best Competition | database_record_unique_id |（可选；表:competition） |
| 　　　　`info_2` | Combined Score | integer |（只读） |
| 　　　　`child_competitions` | Regional Divisions | list | |
| 　　↳ 列表项字段（child_competitions） | | | |
| 　　　　　　`comp` | Competition | database_record_unique_id |（表:competition） |
| 　　　　　　`info_1` | Score | integer |（只读） |
| 　　　　　　`info_2` | Combined Score | integer |（只读） |
| 　　`ETrc` | Regional Division Co-ords | list |（只读） |
| 　　↳ 列表项字段（ETrc） | | | |
| 　　　　`comp` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　　　`type` | City Boundary Type | enum | |
| 　　　　`info_1` | Position | real |（只读；可选） |
| 　　　　`CLat` | Latitude | string |（只读；可选） |
| 　　　　`CLon` | Longitude | string |（只读；可选） |
| 　　`ETot` | Regional Division Calculation | list |（只读） |
| 　　↳ 列表项字段（ETot） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`stage_name` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`teams` | Teams | list |（只读） |
| 　　↳ 列表项字段（teams） | | | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`city` | City | database_record_unique_id |（可选；表:city） |
| 　　　　　　`local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| 　　　　　　`CLat` | Latitude | real |（只读；可选） |
| 　　　　　　`CLon` | Longitude | real |（只读；可选） |
| 　　　　　　`bscm` | Best Region | integer |（可选） |
| 　　　　　　`info_1` | Best Region Score | integer |（只读） |
| 　　　　　　`rgch` | Region Chosen | integer |（可选） |
| 　　　　　　`info_2` | Region Chosen Score | integer |（只读） |
| 　　　　　　`child_competitions` | Regional Divisions | list | |
| 　　↳ 列表项字段（child_competitions） | | | |
| 　　　　　　　　`comp` | Competition | database_record_unique_id |（表:competition） |
| 　　　　　　　　`info_1` | Score | integer |（只读） |
| 　　　　　　　　`info_2` | Combined Score | integer |（只读） |
| 　　　　`ETrc` | Region Limits | list |（只读） |
| 　　↳ 列表项字段（ETrc） | | | |
| 　　　　　　`index` | Index | integer | |
| 　　　　　　`comp` | Competition | database_record_unique_id |（只读；可选；表:competition） |
| 　　　　　　`minimum_number_teams` | Minimum Number of Teams | integer |（只读；可选） |
| 　　　　　　`maximum_number_teams` | Maximum Number of Teams | integer |（只读；可选） |
| 　　　　　　`type` | City Boundary Type | enum |（只读） |
| 　　　　　　`info_1` | Position | real |（只读；可选） |
| 　　　　　　`CLat` | Latitude | string |（只读；可选） |
| 　　　　　　`CLon` | Longitude | string |（只读；可选） |
| 　　　　　　`ETmp` | Map | widget | |
| 　　　　`child_competitions` | Regions | list |（只读） |
| 　　↳ 列表项字段（child_competitions） | | | |
| 　　　　　　`index` | Index | integer | |
| 　　　　　　`ETmp` | Map | widget | |
| 　　`ETqu` | Qualified Teams | record | |
| 　　`MnPl` | Minutes Played | list |（只读；可选） |
| 　　↳ 列表项字段（MnPl） | | | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`MnMs` | Minutes | integer | |
| 　　　　`stag` | Rule Index | integer | |
| 　　`EDst` | Stage Tree | list |（只读） |
| 　　↳ 列表项字段（EDst） | | | |
| 　　　　`cmsi` | Stage Index | integer |（只读） |
| 　　　　`cssi` | Sub Stage Index | integer |（只读） |
| 　　　　`stnm` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`stdt` | Start Date | date |（只读） |
| 　　　　`endt` | End Date | date |（只读） |
| 　　　　`StWn` | Competition Won | database_record_unique_id |（只读；可选；表:competition） |
| 　　　　`strq` | Requirements | integer |（只读） |
| 　　　　`strq` | Requirements | list |（只读） |
| 　　↳ 列表项字段（strq） | | | |
| 　　　　　　`comp` | Competition | database_record_unique_id |（只读；表:competition） |
| 　　　　　　`cmsi` | Stage Index | integer |（只读；可选） |
| 　　　　　　`cssi` | Sub Stage Index | integer |（只读；可选） |
| 　　　　`Sstg` | Sub Stages | integer |（只读） |
| 　　　　`Sstg` | Sub Stages | list | |
| 　　↳ 列表项字段（Sstg） | | | |
| 　　　　　　`cmsi` | Stage Index | integer |（只读；可选） |
| 　　　　　　`cssi` | Sub Stage Index | integer |（只读；可选） |
| 　　　　　　`stnm` | Stage Name | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`strq` | Requirements | list |（只读） |
| 　　↳ 列表项字段（strq） | | | |
| 　　　　　　　　`cmsi` | Stage Index | integer |（只读；可选） |
| 　　　　　　　　`cssi` | Sub Stage Index | integer |（只读；可选） |
| 　　　　　　`stdt` | Start Date | date |（只读） |
| 　　　　　　`endt` | End Date | date |（只读） |
| 　　`ETft` | Fixture Times | list |（只读） |
| 　　↳ 列表项字段（ETft） | | | |
| 　　　　`dyow` | Day Of Week | day_of_week | |
| 　　　　`tim2` | Time | time | |
| 　　　　`fixs` | Number Of Fixtures | integer | |
| 　　　　`fixs` | Fixtures | list | |
| 　　↳ 列表项字段（fixs） | | | |
| 　　　　　　`date` | Date | date | |
| 　　　　　　`time` | Time | time |（只读） |
| 　　　　　　`hmtm` | Home Team | database_record_unique_id |（只读；表:team） |
| 　　　　　　`awtm` | Away Team | database_record_unique_id |（只读；表:team） |
| 　　　　　　`fxnm` | Stage[COMP stage type for menu] | database_record_unique_id |（只读；可选；表:fixture_name） |
| 　　　　　　`fxst` | Stadium | database_record_unique_id |（只读；可选；表:stadium） |
| 　　　　　　`subs_rules` | Substitution Rules | enum |（只读；枚举:subs） |
| 　　　　　　`rndi` | Round[COMP stage type for menu] | integer |（只读；可选） |
| 　　　　　　`scor` | Score | string |（只读） |
| 　　　　　　`tvty` | TV | enum |（只读；可选） |
| 　　　　　　`dtcr` | Created | date | |
| 　　　　　　`text` | History | string |（只读；可选） |
| 　　`ETev` | Events | list |（只读） |
| 　　↳ 列表项字段（ETev） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`nation` | Nation | database_record_unique_id |（表:nation） |
| 　　　　`text` | Description | string | |
| 　　`ETsc` | Schedule | list |（只读） |
| 　　↳ 列表项字段（ETsc） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`time` | Time | time | |
| 　　　　`cmsi` | Stage Index | integer |（可选） |
| 　　　　`cssi` | Sub Stage Index | integer |（可选） |
| 　　　　`text` | Description | string | |
| 　　　　`tvds` | Date Processed TV Matches | date |（可选） |

### advanced\database test\continent test（记录标识 `ctts`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `ETar` | Fixtures | list | |
| 　　↳ 列表项字段（ETar） | | | |
| 　　`year` | Year | integer | |
| 　　`ETfx` | Fixtures | list |（只读） |
| 　　↳ 列表项字段（ETfx） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`fixs` | Number Of Fixtures | integer | |
| 　　　　`fxnm` | Stage[COMP stage type for menu] | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　`fixs` | Fixtures | list | |
| 　　↳ 列表项字段（fixs） | | | |
| 　　　　　　`time` | Time | time | |
| 　　　　　　`hmtm` | Home Team | database_record_unique_id |（表:team） |
| 　　　　　　`awtm` | Away Team | database_record_unique_id |（表:team） |
| 　　　　　　`fxnm` | Stage[COMP stage type for menu] | database_record_unique_id |（可选；表:fixture_name） |
| 　　　　　　`fxst` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　　　　　`rndi` | Round[COMP stage type for menu] | integer |（可选） |
| 　　　　　　`scor` | Score | string | |
| 　　　　　　`text` | History | string |（可选） |

### advanced\database test\imported team rules（记录标识 `imTR`，9 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `date` | Date | date | |
| `type` | Type | enum | |
| `rule` | Index | integer | |
| `desc` | Description | string | |
| `id` | Type | enum | |
| `topp` | Starting Index | integer | |
| `tems` | Teams | integer | |
| `ignore_teams` | Ignore Teams | boolean | |
| `tems` | Teams | list | |
| 　　↳ 列表项字段（tems） | | | |
| 　　`index` | Index | integer | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`Cdvi` | Division | database_record_unique_id |（可选；表:competition） |
| 　　`Cldi` | Last Division | database_record_unique_id |（可选；表:competition） |
| 　　`seeding` | Seeding | integer |（可选） |
| 　　`group_index` | Group | integer |（可选） |

### advanced\database test\nation test（记录标识 `ntts`，12 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `ETev` | Events | list |（只读） |
| 　　↳ 列表项字段（ETev） | | | |
| 　　`date` | Date | date | |
| 　　`text` | Description | string | |
| `EDnf` | World Rankings | list | |
| 　　↳ 列表项字段（EDnf） | | | |
| 　　`mont` | Month | month |（只读） |
| 　　`year` | Year | integer |（只读） |
| 　　`pots` | Points | integer |（只读） |
| 　　`posn` | Position | integer |（只读） |
| `EDkt` | Other Teams To Check | database_record_list |（表:team） |
| `EDkc` | Competition | database_record_unique_id |（可选；表:competition） |
| `EDkh` | Kit Selection - Home | list | |
| 　　↳ 列表项字段（EDkh） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`hhti` | Home Index | integer |（只读） |
| 　　`hhts` | Home Shirt | colours_example | |
| 　　`hhth` | Home Shorts | colours_example | |
| 　　`hhtk` | Home Socks | colours_example | |
| 　　`hati` | Away Index | integer |（只读） |
| 　　`hats` | Away Shirt | colours_example | |
| 　　`hath` | Away Shorts | colours_example | |
| 　　`hatk` | Away Socks | colours_example | |
| 　　`hhtx` | Home Title | colours_example | |
| 　　`hatx` | Away Title | colours_example | |
| 　　`hhic` | Home Icon | colours_example | |
| 　　`haic` | Away Icon | colours_example | |
| 　　`hgic` | Home GK Icon | colours_example |（可选） |
| 　　`agic` | Away GK Icon | colours_example |（可选） |
| `EDka` | Kit Selection - Away | list | |
| 　　↳ 列表项字段（EDka） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`hhti` | Home Index | integer |（只读） |
| 　　`hhts` | Home Shirt | colours_example | |
| 　　`hhth` | Home Shorts | colours_example | |
| 　　`hhtk` | Home Socks | colours_example | |
| 　　`hati` | Away Index | integer |（只读） |
| 　　`hats` | Away Shirt | colours_example | |
| 　　`hath` | Away Shorts | colours_example | |
| 　　`hatk` | Away Socks | colours_example | |
| 　　`hhtx` | Home Title | colours_example | |
| 　　`hatx` | Away Title | colours_example | |
| 　　`hhic` | Home Icon | colours_example | |
| 　　`haic` | Away Icon | colours_example | |
| 　　`hgic` | Home GK Icon | colours_example |（可选） |
| 　　`agic` | Away GK Icon | colours_example |（可选） |
| `EDkn` | Kit Selection - Neutral | list | |
| 　　↳ 列表项字段（EDkn） | | | |
| 　　`team` | Team | database_record_unique_id |（只读；表:team） |
| 　　`hhti` | Home Index | integer |（只读） |
| 　　`hhts` | Home Shirt | colours_example | |
| 　　`hhth` | Home Shorts | colours_example | |
| 　　`hhtk` | Home Socks | colours_example | |
| 　　`hati` | Away Index | integer |（只读） |
| 　　`hats` | Away Shirt | colours_example | |
| 　　`hath` | Away Shorts | colours_example | |
| 　　`hatk` | Away Socks | colours_example | |
| 　　`hhtx` | Home Title | colours_example | |
| 　　`hatx` | Away Title | colours_example | |
| 　　`hhic` | Home Icon | colours_example | |
| 　　`haic` | Away Icon | colours_example | |
| 　　`hgic` | Home GK Icon | colours_example |（可选） |
| 　　`agic` | Away GK Icon | colours_example |（可选） |
| `EDdu` | Clubs Used From Divisions | list | |
| 　　↳ 列表项字段（EDdu） | | | |
| 　　`comp` | Division | database_record_unique_id |（表:competition） |
| 　　`info` | Number Of Clubs Used | integer | |
| 　　`mntm` | Minimum Of Clubs Needed | integer | |
| 　　`mxtm` | Maximum Of Clubs Needed | integer | |
| `EDac` | Clubs | list | |
| 　　↳ 列表项字段（EDac） | | | |
| 　　`Cclu` | Club | database_record_unique_id |（表:club） |
| 　　`Cdvi` | Division | database_record_unique_id |（表:competition） |
| 　　`levl` | Division Level | integer | |
| 　　`C2dv` | 2nd Team Division | database_record_unique_id |（可选；表:competition） |
| 　　`C3dv` | 3rd Team Division | database_record_unique_id |（可选；表:competition） |
| 　　`C4dv` | 4th Team Division | database_record_unique_id |（可选；表:competition） |
| `EDcp` | Competitions | list |（可选） |
| 　　↳ 列表项字段（EDcp） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`comp` | Competition | database_record_unique_id |（表:fixture_name） |
| 　　`orgh` | Original Ranking | string | |
| 　　`curr` | Current Ranking | string | |
| `EDtf` | Fixtures | list |（可选） |
| 　　↳ 列表项字段（EDtf） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`year` | Years | list | |
| 　　↳ 列表项字段（year） | | | |
| 　　　　`year` | Year | integer | |
| 　　　　`fixs` | Fixtures | list | |
| 　　↳ 列表项字段（fixs） | | | |
| 　　　　　　`date` | Date | date | |
| 　　　　　　`time` | Time | time | |
| 　　　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　　　`comp` | Competition | database_record_unique_id |（表:fixture_name） |
| 　　　　　　`stad` | Stadium | database_record_unique_id |（表:stadium） |
| 　　　　　　`venu` | Venue | enum | |
| 　　　　　　`tvty` | TV | enum | |
| 　　　　　　`dtcr` | Created | date | |
| 　　　　　　`text` | History | string |（可选） |
| 　　　　　　`prio` | Priority | integer | |
| 　　　　　　`fbst` | Fixture Block Start Date | date | |
| 　　　　　　`fben` | Fixture Block End Date | date | |
| 　　　　　　`fbff` | Fixture Block First Fixture Date | date | |
| 　　　　　　`fblf` | Fixture Block Last Fixture Date | date | |
| `EDpf` | Postponements | list | |
| 　　↳ 列表项字段（EDpf） | | | |
| 　　`date` | Date | date | |
| 　　`hmtm` | Home Team | database_record_unique_id |（表:team） |
| 　　`awtm` | Away Team | database_record_unique_id |（表:team） |
| 　　`comp` | Competition | database_record_unique_id |（表:fixture_name） |
| 　　`text` | History | string |（可选） |

### advanced\database test\stadium test（记录标识 `stts`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `EDwf` | Weather Forecast | list |（只读） |
| 　　↳ 列表项字段（EDwf） | | | |
| 　　`date` | Date | date | |
| 　　`temp` | Temperature | integer | |
| 　　`prec` | Precipitation | enum | |
| 　　`wind` | Wind | enum | |
| `EDtf` | Fixtures | list |（只读） |
| 　　↳ 列表项字段（EDtf） | | | |
| 　　`year` | Year | integer | |
| 　　`fixs` | Fixtures | list |（只读） |
| 　　↳ 列表项字段（fixs） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`time` | Time | time | |
| 　　　　`hmtm` | Home Team | database_record_unique_id |（表:team） |
| 　　　　`awtm` | Away Team | database_record_unique_id |（表:team） |
| 　　　　`comp` | Fixture Name | database_record_unique_id |（表:fixture_name） |
| 　　　　`tvty` | TV | enum | |
| 　　　　`dtcr` | Created | date | |
| 　　　　`text` | History | string |（可选） |
| 　　　　`prio` | Priority | integer | |

### advanced\database test\stage rules（记录标识 `stgr`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `ETsr` | Rules | list | |
| 　　↳ 列表项字段（ETsr） | | | |
| 　　`CRtt` | Heading | string |（只读） |
| 　　`title` | Heading | string |（只读） |
| 　　`CRtx` | Rule | string |（只读） |
| 　　`CRSt` | Status | enum |（可选） |
| 　　`CROt` | Correct Rule | string | |
| 　　`CRla` | For All Game Types | boolean | |
| 　　`CRay` | For All Years | boolean | |
| 　　`CRCm` | Editor Comment | string |（可选） |
| 　　`CROm` | ORDB Comment | string |（可选） |
| 　　`CRbn` | Bug Number | integer |（可选） |

### advanced\database test\test（记录标识 `cmpt`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `cmpt` | Test Competitions | record | |

### advanced\default cup round（记录标识 `dfrn`，10 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `draw_date` | Draw Date | record |（可选） |
| `subs_rules` | Substitution Rules | enum |（可选；枚举:subs） |
| `number_check_days` | Clash Days | integer |（可选） |
| `priority` | Fixture Priority | enum |（可选；枚举:prio） |
| `draw_environment_size` | Cup Draw Environment Size | enum |（可选；枚举:cdes） |
| `stadium_rules` | Stadium | enum |（可选；枚举:nstr） |
| `draw_rules` | Draw Rules | multiple_enum |（可选；枚举:drls） |
| `series_rules` | Series Rules | multiple_enum |（可选；枚举:srls） |
| `fixture_rules_index` | Fixture Rules Index | integer |（可选） |
| `tv_type` | TV Type | enum |（可选；枚举:tvts） |

### advanced\discipline rules（记录标识 `dcrl`，12 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `name` | Description | string |（可选） |
| `competition` | Competition | database_record_unique_id |（可选；表:competition） |
| `two_yellows_as_red` | 2 Yellow Cards Are Treated As A Red? | boolean |（可选） |
| `can_play_in_reserve_matches_when_banned` | Can Play In Reserve Matches When Banned | boolean |（可选） |
| `can_update_other_discipline_rules_bans` | Can Update Other Discipline Rules Bans | boolean |（可选） |
| `transfer_red_card_bans_to_league_at_end_of_comp` | Transfer Red Card Bans To League At End Of Competition | boolean |（可选） |
| `other_discipline_rule_indices_bans_apply_to` | Other Discipline Rules Bans From This Rule Applies To | list |（可选） |
| `accumulative_method` | Yellow Card/Points Rules | record |（可选） |
| `ban_info` | Yellow Card/Points Ban Rules | record |（可选） |
| `red_card_info` | Red Card Ban Rules | record |（可选） |
| `serious_red_card_info` | Serious Red Card Offence Rules | record |（可选） |
| `season_comp_ban_info` | Season Long Competition Ban Info | record |（可选） |

### advanced\fixture dates（记录标识 `fxds`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `fixture_dates` | Fixture Dates | list |（可选） |
| 　　↳ 列表项字段（fixture_dates） | | | |
| 　　`special_date` | Special Date | enum |（可选；枚举:spcd） |
| 　　`special_date_offset` | Special Date Day Offset | integer | |
| 　　`year` | Year | integer | |
| 　　`calculate_from_other_date` | Calculate Date From Other Fixture Date | record |（可选） |
| 　　`time` | Time | time |（可选） |
| 　　`backup_date` | Backup Date | boolean |（可选） |
| 　　`stadium_rules` | Stadium Rules | enum |（枚举:nstr） |
| 　　`fixture_dates_flags` | Flags | enum |（可选；枚举:Dflg） |
| 　　`check_clashes` | Assert If Clash | boolean |（可选） |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| 　　`base_year` | Base Year | integer |（可选） |
| 　　`base_year_interval` | Base Year Interval | integer |（可选） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`base_year_offset` | Base Year Offset | integer |（可选） |
| 　　`MVFD` | Move Date By Number Of Days | string | |
| 　　`text` | Description | string |（可选） |
| 　　`valid_before` | Valid If Date Is On Or Before | record |（可选） |
| 　　`valid_after` | Valid If Date Is On Or After | record |（可选） |

### advanced\fixture rules for year（记录标识 `fxry`，5 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `index` | Index | integer | |
| `start_year` | Start Year | integer |（可选） |
| `end_year` | End Year | integer |（可选） |
| `db_verson_start` | DB Version Start | string |（可选） |
| `db_verson_end` | DB Version End | string |（可选） |

### advanced\fixture rules（记录标识 `fxrl`，32 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `name` | Description | string |（可选） |
| `competition` | Competition | database_record_unique_id |（可选；表:competition） |
| `highest_division_level` | Highest Division Level | integer |（可选） |
| `lowest_division_level` | Lowest Division Level | integer | |
| `use_squad_numbers` | Use Squad Numbers | boolean |（可选） |
| `trialists_can_play_in_competitive_fixtures` | Trialists Can Play In Fixtures | boolean |（可选） |
| `domestic_trialists_can_play_in_competitive_fixtures` | Domestic Trialists Can Play In Fixtures | boolean |（可选） |
| `foreign_trialists_can_play_in_competitive_fixtures` | Foreign Trialists Can Play In Fixtures | boolean |（可选） |
| `wage_cap` | Wage Cap Rules | multiple_enum |（可选） |
| `wage_budget_turnover` | Wage Budget Turnover Percentage | integer |（可选） |
| `max_wage_for_salary_cap` | Max wage for salary cap consideration | cash |（可选） |
| `players_below_min_age_cannot_play_in_senior_fixtures` | Players Below Min Age Cannot Play In Senior Matches | boolean |（可选） |
| `youth_contract_players_can_play_in_competitive_fixtures` | Youth Contract Players Can Play In Fixtures | boolean |（可选） |
| `max_matches_allowed_for_youth_contract_players` | Maximum Number Of Matches Allowed For Youth Contract Players | integer |（可选） |
| `max_matches_allowed_for_amateur_contract_players` | Maximum Number Of Matches Allowed For Amateur Contract Players | integer |（可选） |
| `high_potential_player_age_exemption` | High Potential Youth Player Age Exemption | boolean |（可选） |
| `high_potential_player_age_exemption_min_age` | Minimum Age | integer |（可选） |
| `high_potential_player_age_exemption_pa_threshold` | Minimum Potential Ability | integer |（可选） |
| `high_potential_player_age_exemption_rep_threshold` | Minimum Home Reputation | integer |（可选） |
| `squad_selection_eligibility` | Squad Selection Eligibility (Old Format) | multiple_enum |（可选；枚举:ssel） |
| `squad_selection_eligibility_new` | Squad Selection Eligibility | list |（可选） |
| `squad_selection_value` | Squad Selection Value | enum |（可选） |
| `league_registrations_apply_to_these_fixture_rules` | League Registrations Apply To These Fixture Rules | boolean |（可选） |
| `squad_number_rules_flag` | Squad Number Rules Flag | multiple_enum |（可选） |
| `max_games_for_long_term_injury_replacements` | Max Number Of Games for Long-Term Injury Replacements | integer |（可选） |
| `store_has_been_registered_for_players` | Store 'Has Been Registered At Team' Relationship for All Registered Players | boolean |（可选） |
| `squad_selection_deadline_date` | Squad Selection Deadline Dates | list |（可选） |
| 　　↳ 列表项字段（squad_selection_deadline_date） | | | |
| 　　`max_squad_size` | Max squad size | integer | |
| 　　`max_players_to_exchange` | Max. players to exchange | integer |（可选） |
| 　　`recommended_squad_size` | Recommended Squad Size | integer |（可选） |
| 　　`max_new_players` | Max. New Players | integer |（可选） |
| 　　`use_before_expansion_year` | Use This Selection Date On Year Before League Expansion Only | boolean |（可选） |
| 　　`index_1` | Date Index | integer |（可选） |
| 　　`number_days_warning` | Number Of Days' Warning | integer |（可选） |
| 　　`deadline_date_flags` | Flags | multiple_enum | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`squad_selection_eligibility` | Squad Selection Eligibility (Old Format) | multiple_enum |（可选；枚举:ssel） |
| 　　`squad_selection_eligibility_new` | Squad Selection Eligibility | list |（可选） |
| 　　`news_type` | News Type | enum |（可选） |
| `squad_number_registration_periods` | Squad Registration Periods | record |（可选） |
| `team_squad_selection_values` | Squad Selection Rule Changes For Team | list |（可选） |
| 　　↳ 列表项字段（team_squad_selection_values） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`squad_selection_rules` | Squad Selection Rules | list | |
| 　　↳ 列表项字段（squad_selection_rules） | | | |
| 　　　　`type` | Type | enum |（枚举:sqsl） |
| 　　　　`value` | Value | integer |（可选） |
| `squad_selection_rules_changes` | Match Squad Selection Rule Changes | list |（可选） |
| 　　↳ 列表项字段（squad_selection_rules_changes） | | | |
| 　　`subs_allowed` | Subs Allowed | integer |（可选） |
| 　　`max_subs` | Max Subs | integer |（可选） |
| `squad_reward_rules` | Squad Reward Rules | record |（可选） |
| `financial_fair_play` | Financial Fair Play Rules | list |（可选） |
| 　　↳ 列表项字段（financial_fair_play） | | | |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`period` | Period To Check | enum | |
| 　　`income` | Income Types To Use | multiple_enum | |
| 　　`expenditure` | Expenditure Types To Use | multiple_enum | |
| 　　`income_percentage` | Percentage Of Income To Use In Calculation | integer |（可选） |
| 　　`investment_max` | Maximum Investment To Use In Calculation | cash |（可选） |
| 　　`lowest_income_minus_expenditure` | Lowest (Income - Expenditure) Allowed | cash |（可选） |
| 　　`lowest_percentage_of_income` | Lowest Percentage Of Income Against Expenditure Allowed | integer |（可选） |
| 　　`expenditure_cap` | Expenditure Cap | cash |（可选） |
| 　　`non_foreign_player_wage_cap_percentage` | Domestic Player Wage Cap Percentage | integer |（可选） |
| 　　`bonus_cap` | Player Bonus Cap | cash |（可选） |
| 　　`allowed_yearly_wage_rise` | Yearly Player Wage Rise Allowed | cash |（可选） |
| 　　`yearly_wage_rise_threshold` | Yearly Player Wage Rise Allowed Threshold | cash |（可选） |
| 　　`sanctions` | Sanctions | list | |
| 　　↳ 列表项字段（sanctions） | | | |
| 　　　　`type` | Type | enum | |
| 　　　　`start_date` | Sanction Start Date | enum | |
| 　　　　`sanction_condition` | Condition | enum |（可选） |
| 　　　　`embargo_duration` | Embargo - Duration | enum | |
| 　　　　`ban_duration` | Ban - Duration | enum | |
| 　　　　`cash` | Fine - Amount | cash | |
| 　　　　`fine_percentage_overspend` | Fine - Percentage Of Amount Overspent | integer | |
| 　　　　`relegation_type` | Forced Relegation - Number Of Divisions | enum | |
| 　　　　`points` | Points Deduction - Number Of Points | integer | |
| 　　　　`max_player_rules` | Changes To Maximum Player Rules | list |（可选） |
| 　　↳ 列表项字段（max_player_rules） | | | |
| 　　　　　　`type` | Type | enum | |
| 　　　　　　`value` | Maximum Players Change | integer | |
| 　　　　　　`squad_selection_rules` | Rule Type | enum | |

### advanced\group data（记录标识 `grdt`，7 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `group_index` | Group Index | integer |（可选） |
| `group_indices` | Group Indices | list |（可选） |
| `teams` | Teams | list |（可选） |
| `number_group_teams` | Number Of Teams In Group | integer |（可选） |
| `competition` | Other Competition To Use | database_record_unique_id |（可选；表:competition） |
| `stage_name` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `schedule` | League Schedule | list | |

### advanced\group（记录标识 `grou`，13 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `number_groups` | Number Of Groups | integer | |
| `group_rules` | Rules | multiple_enum | |
| `group_name_type` | Group Names | enum | |
| `sub_stage_name` | First Group Name | database_record_unique_id |（表:stage_name） |
| `store_results` | Store Results (used when calculating sub tables) | boolean |（可选） |
| `group_stage_fixture_plan` | Group Stage Fixture Plan | enum |（可选） |
| `child_region_limits` | Group Regions (old system) | list |（可选） |
| 　　↳ 列表项字段（child_region_limits） | | | |
| 　　`group_index` | Group | integer | |
| 　　`north_limit` | North Limit | database_record_unique_id |（可选；表:city） |
| 　　`south_limit` | South Limit | database_record_unique_id |（可选；表:city） |
| 　　`east_limit` | East Limit | database_record_unique_id |（可选；表:city） |
| 　　`west_limit` | West Limit | database_record_unique_id |（可选；表:city） |
| 　　`competition` | Regional Division | database_record_unique_id |（可选；表:competition） |
| 　　`child_region_limits` | Advanced Rules | list |（可选） |
| 　　↳ 列表项字段（child_region_limits） | | | |
| 　　　　`city` | City To Use As Boundary | database_record_unique_id |（可选；表:city） |
| 　　　　`type` | City Boundary Type | enum | |
| 　　　　`local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| 　　　　`regional_division` | Regional Division | database_record_unique_id |（可选；表:competition） |
| 　　　　`info_1` | Chance | integer |（可选） |
| `child_region_limits_new` | Group Regions (new system) | list |（可选） |
| 　　↳ 列表项字段（child_region_limits_new） | | | |
| 　　`group_index` | Group | integer | |
| 　　`city` | City To Use As Boundary | database_record_unique_id |（可选；表:city） |
| 　　`type` | City Boundary Type | enum | |
| 　　`local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| 　　`regional_division` | Regional Division | database_record_unique_id |（可选；表:competition） |
| 　　`info_1` | Chance | integer |（可选） |
| `valid_rules` | Valid Group Rules | list |（可选） |
| 　　↳ 列表项字段（valid_rules） | | | |
| 　　`type` | Type | enum | |
| 　　`info_1` | Nation 1 | database_record_unique_id |（可选；表:nation） |
| 　　`info_2` | Nation 2 | database_record_unique_id |（可选；表:nation） |
| 　　`nation` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`continent` | Continent | database_record_unique_id |（可选；表:continent） |
| 　　`seeding` | Seeding | integer |（可选） |
| 　　`maximum_number_teams` | Maximum Teams | integer | |
| 　　`maximum_number_teams` | Maximum Teams | integer | |
| 　　`maximum_number_teams` | Maximum Allowed In Group | integer | |
| 　　`maximum_number_teams` | Maximum Teams | integer | |
| 　　`info_1` | Stage Index | integer | |
| 　　`info_1` | Start Index | integer | |
| 　　`info_2` | End Index | integer | |
| 　　`info_1` | First Group Index | integer |（可选） |
| 　　`info_2` | Last Group Index | integer |（可选） |
| `sub_league_table` | Use Sub-League Table | list |（可选） |
| 　　↳ 列表项字段（sub_league_table） | | | |
| 　　`stage` | League Stage Index | integer | |
| 　　`team` | Position | integer |（可选） |
| 　　`fate` | League Fate | enum |（可选） |
| 　　`league_team_order` | Check Teams In Ascending Order | boolean |（可选） |
| 　　`max_places` | Maximum Teams To Take Into Account | integer | |
| 　　`minimum_number_teams` | Minimum Group Size | integer |（可选） |
| 　　`maximum_number_teams` | Maximum Group Size | integer |（可选） |
| 　　`sub_league_start_position` | Start Position | integer |（可选） |
| `group_custom_fixture_plan` | Fixture Plan Rules | list |（可选） |
| 　　↳ 列表项字段（group_custom_fixture_plan） | | | |
| 　　`group_index` | Group | integer | |
| 　　`other_group_index` | Other Group | integer | |
| 　　`number_teams` | Number Of Teams In Other Group To Play | integer |（可选） |
| 　　`number_rounds` | Number Of Rounds | integer | |
| `group_teams` | Group Teams | list | |
| 　　↳ 列表项字段（group_teams） | | | |
| 　　`year` | Year | integer | |
| 　　`group_index` | Group | integer | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`info` | All Registered Teams Which Match Info | integer |（可选） |
| `extra_fate_places` | Extra Fate Places | list |（可选） |
| 　　↳ 列表项字段（extra_fate_places） | | | |
| 　　`number_places` | Number Of Places | integer | |
| 　　`old_place` | Original League Place | enum |（枚举:lgpl） |
| 　　`new_place` | New League Place | enum |（枚举:lgpl） |
| 　　`number_places_to_check` | Maximum Teams In Group To Check | integer |（可选） |
| 　　`number_group_teams` | Number Of Teams In Group | integer |（可选） |
| 　　`info_1` | First Group Index | integer |（可选） |
| 　　`info_2` | Last Group Index | integer |（可选） |

### advanced\international（记录标识 `intr`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `fixture_rules` | Fixture Rules | list | |
| `discipline_rules` | Discipline Rules | list | |

### advanced\league optional（记录标识 `lgop`，4 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `number_group_teams` | Number Of Teams Per Group | integer |（可选） |
| `min_number_group_teams` | Minimum Number Of Teams Per Group | integer |（可选） |
| `max_number_group_teams` | Maximum Number Of Teams Per Group | integer |（可选） |
| `real_life_number_group_teams` | Number Of Teams In This Group Using Real Life Teams | integer |（可选） |

### advanced\league rankings（记录标识 `lgrl`，4 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `team` | Position | integer | |
| `current` | Current Ranking | integer | |
| `high` | Highest Ranking | integer |（可选） |
| `low` | Lowest Ranking | integer |（可选） |

### advanced\league rankings（记录标识 `fprl`，3 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `current` | Current Ranking | integer |（可选） |
| `high` | Highest Ranking | integer |（可选） |
| `low` | Lowest Ranking | integer |（可选） |

### advanced\league schedule（记录标识 `lgsh`，6 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `match_days` | Match Days | list |（可选） |
| 　　↳ 列表项字段（match_days） | | | |
| 　　`day_of_week` | Day Of Week | day_of_week | |
| 　　`time` | Time | time |（可选） |
| 　　`new_day_of_week` | Alternative Day Of Week | day_of_week |（可选） |
| 　　`new_time` | Alternative Time | time |（可选） |
| 　　`percentage` | Percentage Chance Of Using Alternative Date | integer |（可选） |
| `dates` | Dates | list |（可选） |
| 　　↳ 列表项字段（dates） | | | |
| 　　`time` | Time | time |（可选） |
| 　　`special_date` | Special Date | enum |（可选；枚举:spcd） |
| 　　`special_date_offset` | Special Date Day Offset | integer | |
| 　　`year` | Special Date Year | integer | |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`holiday_day_type` | Holiday Day Type | enum |（可选；枚举:spcd） |
| 　　`priority` | Fixture Priority | enum |（可选；枚举:prio） |
| 　　`fixture_order` | Fixture Order | integer |（可选） |
| 　　`stadium_rules` | Stadium | enum |（可选；枚举:nstr） |
| 　　`offset_dates` | Offset Dates | list |（可选） |
| 　　↳ 列表项字段（offset_dates） | | | |
| 　　　　`day_offset` | Day Offset | integer |（可选） |
| 　　　　`time` | Time | time |（可选） |
| 　　　　`stadium_rules` | Stadium | enum |（可选；枚举:strl） |
| 　　　　`stadium` | Specific Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　　　`number_matches` | No. Of Matches | integer |（可选） |
| 　　`if_day_of_week_is` | Only If Day Is | day_of_week |（可选） |
| 　　`date_flags` | Flags | multiple_enum |（可选） |
| 　　`id` | ID | integer |（可选） |
| 　　`remove_if_clash` | Remove If Clash | boolean |（可选） |
| 　　`remove_if_not_needed` | Remove If Not Needed | boolean |（可选） |
| 　　`removed_date_priority` | Priority | integer | |
| 　　`all_matches_at_same_time` | All Matches At Same Time | boolean |（可选） |
| 　　`cont_cup_high_priority` | Use High Continental Cup Priority | boolean |（可选） |
| `break_periods` | Break Periods | list |（可选） |
| 　　↳ 列表项字段（break_periods） | | | |
| 　　`start_date` | Start Date | date_fields |（可选） |
| 　　`end_date` | End Date | date_fields |（可选） |
| 　　`start_date_fixture_date` | Start Date (from Fixture Dates list) | record |（可选） |
| 　　`end_date_fixture_date` | End Date (from Fixture Dates list) | record |（可选） |
| 　　`block_postponed_matches` | Block Postponements | boolean |（可选） |
| 　　`allow_specified_date` | Allow Specified Dates | boolean |（可选） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| `offset_dates` | Offset Dates | list |（可选） |
| 　　↳ 列表项字段（offset_dates） | | | |
| 　　`day_offset` | Day Offset | integer | |
| 　　`time` | Time | time |（可选） |
| 　　`stadium_rules` | Stadium | enum |（可选；枚举:strl） |
| 　　`stadium` | Specific Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`number_matches` | No. Of Matches | integer | |
| 　　`day_offset_first_date_index` | First Date Index | integer | |
| 　　`day_offset_last_date_index` | Last Date Index | integer | |
| `tv_dates` | TV Dates | list |（可选） |
| 　　↳ 列表项字段（tv_dates） | | | |
| 　　`valid_month` | Valid Month | month |（可选） |
| 　　`day_of_week` | Original Day | day_of_week |（可选） |
| 　　`start_day_of_week` | Original Start Day | day_of_week |（可选） |
| 　　`end_day_of_week` | Original End Day | day_of_week |（可选） |
| 　　`number_matches` | No. Of Matches | integer | |
| 　　`new_day_of_week` | New Day | day_of_week |（可选） |
| 　　`day_offset` | Day Offset | integer |（可选） |
| 　　`new_time` | New Time | time |（可选） |
| 　　`backup_day_of_week` | Backup Day | day_of_week |（可选） |
| 　　`backup_time` | Backup Time | time |（可选） |
| 　　`tv_type` | TV Type | enum |（枚举:tvts） |
| 　　`matches_type` | Match Type | enum |（枚举:tvmt） |
| 　　`id` | League Date ID | integer |（可选） |
| 　　`first_date_index` | First Date Index | integer |（可选） |
| 　　`last_date_index` | Last Date Index | integer |（可选） |
| 　　`limit_tv_date` | Overall number of dates to move | integer |（可选） |
| 　　`date_flags` | Flags | multiple_enum |（可选） |
| 　　`date` | Date To Debug | date |（可选） |
| `special_tv_dates` | Special TV Dates | list |（可选） |
| 　　↳ 列表项字段（special_tv_dates） | | | |
| 　　`special_date` | Special Date | enum |（枚举:spcd） |
| 　　`day_to_avoid` | Day To Avoid | day_of_week |（可选） |
| 　　`number_matches` | No. Of Matches | integer | |
| 　　`new_day_of_week` | New Day | day_of_week |（可选） |
| 　　`day_offset` | Day Offset | integer |（可选） |
| 　　`new_time` | New Time | time | |
| 　　`backup_day_of_week` | Backup Day | day_of_week |（可选） |
| 　　`backup_time` | Backup Time | time |（可选） |
| 　　`first_date_index` | First Date Index | integer |（可选） |
| 　　`last_date_index` | Last Date Index | integer |（可选） |
| 　　`tv_type` | TV Type | enum |（枚举:tvts） |
| 　　`matches_type` | Match Type | enum |（枚举:tvmt） |

### advanced\league（记录标识 `leag`，84 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `number_rounds` | Number Of Rounds | integer |（可选） |
| `calculated_number_rounds_from_matches` | Set Number Of Rounds From Maximum Matches | integer |（可选） |
| `calculated_number_rounds_from_dates` | Set Number Of Rounds From Dates | boolean |（可选） |
| `sort_rules` | League Sorting Rules | list | |
| `top_team_are_champions` | Top Team Are Champions | boolean |（可选） |
| `schedule_fixtures` | Create Fixtures | boolean |（可选） |
| `win_prize_money` | Prize Money For Win | cash |（可选） |
| `draw_prize_money` | Prize Money For Draw | cash |（可选） |
| `defeat_prize_money` | Prize Money For Defeat | cash |（可选） |
| `gate_money_pooled` | Gate Receipt Money Added To Overall Pool | enum |（可选） |
| `tv_money_pooled` | TV Money Added To Pool | enum |（可选） |
| `percentage_of_pool_money_per_team` | Percentage Of Overall Pool Money To Share Out In Stage | real |（可选） |
| `points_for_win` | Points For Win | integer |（可选） |
| `points_for_extra_time_win` | Points For Extra Time Win | integer |（可选） |
| `points_for_penalties_win` | Points For Penalties Win | integer |（可选） |
| `points_for_draw` | Points For Draw | integer |（可选） |
| `points_for_defeat` | Points For Defeat | integer |（可选） |
| `points_for_penalties_defeat` | Points For Penalties Defeat | integer |（可选） |
| `extra_points_for_two_legged_results` | Extra Points For Two-Legged Aggregate Wins | integer |（可选） |
| `match_rules_for_two_legged_results` | Second Leg Match Rules For Two-Legged Aggregate Wins | multiple_enum |（可选；枚举:mtrl） |
| `points_to_deduct_for_administration` | Points To Deduct For Administration | integer |（可选） |
| `administration_cut_off_date` | Administration cut-off Date | date_fields |（可选） |
| `tv_type` | TV Type | enum |（可选；枚举:tvts） |
| `fixture_order` | Fixture Order | enum |（可选） |
| `fixture_plan` | Fixture Plan | enum |（可选） |
| `number_end_dates_with_no_tv_games` | Number Of Last Matchdays Played On Same Day | integer |（可选） |
| `swap_teams` | Swap Fixture Venues | boolean |（可选） |
| `use_league_stage_to_change_venues` | Use Other League Stage To Bias Venues | integer |（可选） |
| `minimum_stadium_capacity` | Minimum Stadium Capacity | integer |（可选） |
| `minimum_b_team_stadium_capacity` | Minimum B-Team Stadium Capacity | integer |（可选） |
| `minimum_stadium_seating_capacity` | Minimum Stadium Seating Capacity | integer |（可选） |
| `maximum_stadium_capacity` | Maximum Stadium Capacity | integer |（可选） |
| `minimum_stadium_used_capacity` | Minimum Stadium Used Capacity | integer |（可选） |
| `minimum_stadium_condition` | Minimum Stadium Condition | enum |（可选） |
| `store_league_history` | Store League History | boolean |（可选） |
| `store_league_history_until_future_stage_is_added` | Use For Current League History Until Future Stage Is Added (Index Of Future Stage) | integer |（可选） |
| `store_league_history_add_table_stats_from_stage` | Store League History - Add Totals From Other League Stage | integer |（可选） |
| `store_league_history_discount_points_carried_over_to_this_stage` | Store League History - Discount Points Carried Over To This Stage | boolean |（可选） |
| `store_league_history_position_offset` | Store League History - Position Offset | integer |（可选） |
| `store_league_history_sort_group_teams_in_same_positions` | Store League History - Sort Teams In Same Positions In Groups | boolean |（可选） |
| `store_league_history_start_team_index` | Store League History - First Team | integer |（可选） |
| `store_league_history_end_team_index` | Store League History - Last Team | integer |（可选） |
| `store_league_history_number_teams` | Store League History - Number Of Teams In League | integer |（可选） |
| `store_league_history_store_stage_name` | Store League History - Store Stage Name | boolean | |
| `hide_stage` | Hidden Stage | boolean |（可选） |
| `schedule_start_date_index` | League Schedule First Date Index | integer |（可选） |
| `process_results_into_stage` | Process Results Into Stage | integer |（可选） |
| `process_results_into_stage_start_index` | Process Results Into Stage - First Round Index | integer |（可选） |
| `process_results_into_stage_end_index` | Process Results Into Stage - Last Round Index | integer |（可选） |
| `process_results_into_stage_start_cycle_index` | Process Results Into Stage - First Cycle Index | integer |（可选） |
| `process_results_into_stage_end_cycle_index` | Process Results Into Stage - Last Cycle Index | integer |（可选） |
| `has_standard_position_playoff` | Use Standard Position Playoff | boolean |（可选） |
| `league_fate_priority` | League Fate Priority | enum |（可选） |
| `subs_rules` | Substitution Rules | enum |（枚举:subs） |
| `priority` | Fixture Priority | enum |（枚举:prio） |
| `draw_environment_size` | Cup Draw Environment Size | enum |（可选；枚举:cdes） |
| `priority_for_last_few_league_dates` | Priority For Last Few League Dates | enum |（可选；枚举:prio） |
| `match_rules` | Match Rules | multiple_enum |（可选；枚举:mtrl） |
| `process_early_finish` | Process Early Finish | boolean |（可选） |
| `add_split_at_early_finish` | League Separator At Early Finish | integer |（可选） |
| `add_split_at_early_finish_num_matches` | League Separator At Early Finish Number Of Matches | integer |（可选） |
| `add_split2_at_early_finish` | Second League Separator At Early Finish | integer |（可选） |
| `number_post_split_rounds_1` | Number Of Rounds After Split (1st section) | integer | |
| `number_post_split_rounds_2` | Number Of Rounds After Split (2nd section) | integer | |
| `points_multiplier` | Points Multiplier | integer |（可选） |
| `first_fixture_date` | First Fixture Date | date_fields |（可选） |
| `first_fixture_date_from_fixture_dates` | First Fixture Date | fixture_date |（可选） |
| `last_fixture_date` | Last Fixture Date | date_fields |（可选） |
| `last_fixture_date_from_fixture_dates` | Last Fixture Date | fixture_date |（可选） |
| `last_possible_end_date` | Last Possible End Date | date_fields |（可选） |
| `last_possible_end_date_fixture_date` | Last Possible End Fixture Date | fixture_date |（可选） |
| `league_rules` | Other League Stage Flags | multiple_enum |（可选） |
| `points_deductions` | Points Deductions | list |（可选） |
| 　　↳ 列表项字段（points_deductions） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`year` | Year | integer | |
| 　　`points` | Points | integer | |
| 　　`reason` | Reason | enum |（可选；枚举:pdrs） |
| 　　`game_start_year_only` | Game Start Year Only | boolean |（可选） |
| `extra_home_game` | Teams To Get Extra Home Game | list |（可选） |
| `prize_money` | Prize Money | list |（可选） |
| 　　↳ 列表项字段（prize_money） | | | |
| 　　`position` | Position | integer | |
| `is_prize_money_for_current_positions` | Is Prize Money For Current Positions | boolean |（可选） |
| `no_promotion_teams` | Teams That Cannot Be Promoted | list |（可选） |
| `no_relegation_teams` | Teams That Cannot Be Relegated | list |（可选） |
| `dont_take_up_relegated_place` | Force-Relegated Teams Don't Take Up Relegated Places | boolean | |
| `force_relegate_teams` | Teams That Must Be Relegated | list |（可选） |
| `include_teams_for_friendlies` | Include Teams In League Schedule (Playing Friendlies) | list |（可选） |
| `position_playoff` | Position Playoff | record |（可选） |
| `specific_fixture_stadiums_for_league_stage` | Specific Alternative Stadiums Used For Fixtures In League Stage | list |（可选） |
| 　　↳ 列表项字段（specific_fixture_stadiums_for_league_stage） | | | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`num_fixtures` | Number Of Fixtures | integer | |
| 　　`stadium` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`stadium_rules` | Stadium Rules | enum |（可选；枚举:nstr） |
| `tv_decision_dates` | TV Decision Dates | list |（可选） |
| 　　↳ 列表项字段（tv_decision_dates） | | | |
| 　　`start_date` | Announcement Date | date_fields |（可选） |
| 　　`start_date_fixture_date` | Announcement Date - Set Using Fixture Date | fixture_date |（可选） |
| 　　`day_offset` | Announcement Date - Day Offset | integer |（可选） |
| 　　`days_to_look_ahead` | Days To Look Ahead For Matches | integer | |
| 　　`tv_decision_period` | Repeating Period (Days) | integer |（可选） |

### advanced\nation（记录标识 `natn`，15 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `conditional_tests` | Situational Tests | list |（可选） |
| `fixture_rules` | Fixture Rules | list |（可选） |
| `fixture_rules_for_year` | Fixture Rules For Year | list |（可选） |
| `discipline_rules` | Discipline Rules | list |（可选） |
| `regular_friendlies` | Regular Friendlies | list |（可选） |
| 　　↳ 列表项字段（regular_friendlies） | | | |
| 　　`home_team_id` | Home Team | database_record_unique_id |（可选；表:club） |
| 　　`home_team_index` | Home Team Type | enum |（可选；枚举:tmty） |
| 　　`away_team_id` | Away Team | database_record_unique_id |（可选；表:club） |
| 　　`away_team_index` | Away Team Type | enum |（可选；枚举:tmty） |
| 　　`time` | Time | time |（可选） |
| 　　`day_of_month` | Day Of Month | integer | |
| 　　`month` | Month | month | |
| 　　`day_of_week` | Day Of Week | day_of_week |（可选） |
| `agreement_change` | Agreement Change | record |（可选） |
| `pre_season_windows` | Pre-Season Periods (Old System) | list |（可选） |
| 　　↳ 列表项字段（pre_season_windows） | | | |
| 　　`start_date` | Start Date | date_fields | |
| 　　`end_date` | End Date | date_fields | |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| `season_windows` | Season Periods (New System) | list |（可选） |
| 　　↳ 列表项字段（season_windows） | | | |
| 　　`start_date` | Start Date | date_fields | |
| 　　`end_date` | End Date | date_fields | |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| 　　`year` | Year | integer |（可选） |
| 　　`year_interval` | Year Interval | integer | |
| 　　`preseason_max_days_for_friendlies` | Maximum Days Before Season Start For Friendlies | integer |（可选） |
| `mid_season_windows` | Mid-Season Breaks | list |（可选） |
| 　　↳ 列表项字段（mid_season_windows） | | | |
| 　　`start_date` | Start Date | date_fields | |
| 　　`end_date` | End Date | date_fields | |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| 　　`window_type` | Type | enum |（可选） |
| 　　`mid_season_preparation_days` | Mid-Season Preparation Days | integer |（可选） |
| 　　`year` | Year | integer |（可选） |
| 　　`year_interval` | Year Interval | integer | |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| `training_camp_windows` | Training Camp Windows | list |（可选） |
| 　　↳ 列表项字段（training_camp_windows） | | | |
| 　　`start_date` | Start Date | date_fields | |
| 　　`end_date` | End Date | date_fields | |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| 　　`year` | Year | integer |（可选） |
| 　　`year_interval` | Year Interval | integer | |
| `start_date_rules` | Start Dates | list |（可选） |
| `generated_start_date_rules` | Generaed Start Dates | list |（只读；可选） |
| `fixture_times` | Fixture Times | list |（可选） |
| 　　↳ 列表项字段（fixture_times） | | | |
| 　　`start_day_of_month` | Start Day Of Month | integer |（可选） |
| 　　`start_month` | Start Month | month |（可选） |
| 　　`end_day_of_month` | End Day Of Month | integer |（可选） |
| 　　`end_month` | End Month | month |（可选） |
| 　　`day_of_week` | Day Of Week | day_of_week |（可选） |
| 　　`backup_day_of_week` | Other Day Of Week | day_of_week |（可选） |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`index` | Stage Index | integer |（可选） |
| 　　`home_team_division` | Home Division | database_record_unique_id |（可选；表:competition） |
| 　　`home_team` | Home Teams | database_record_list |（可选；表:team） |
| 　　`away_team` | Away Teams | database_record_list |（可选；表:team） |
| 　　`schedule_fixtures` | Scheduled Fixture? | boolean |（可选） |
| 　　`first_date_index` | First Date Index | integer |（可选） |
| 　　`last_date_index` | Last Date Index | integer |（可选） |
| 　　`minimum_reputation` | Minimum Total Club Reputation | integer |（可选） |
| 　　`maximum_reputation` | Maximum Total Club Reputation | integer |（可选） |
| 　　`time` | Time | time |（可选） |
| 　　`times_to_use_list` | Alternative Times To Use | list |（可选） |
| 　　↳ 列表项字段（times_to_use_list） | | | |
| 　　　　`time_to_use` | Time | time | |
| `national_service` | National Service | record |（可选） |
| `helpers` | Additional Helpers | list |（可选） |
| 　　↳ 列表项字段（helpers） | | | |
| 　　`type` | Type | enum |（可选） |
| 　　`nation` | Nation | database_record_unique_id |（表:nation） |
| 　　`year` | Year | integer | |
| 　　`fixture_rules_index` | Fixture Rules Index | integer | |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`base_year_interval` | Year Interval | integer |（可选） |
| 　　`squad_selection_eligibility` | Squad Selection Eligibility (Old Format) | multiple_enum |（可选；枚举:ssel） |
| 　　`squad_selection_eligibility_new` | Squad Selection Eligibility | list |（可选） |
| 　　`squad_reward_rules` | Competition Format To Use | enum | |
| 　　`prize_money` | Prize Money | list |（可选） |
| 　　`index_1` | Maximum Foreign Players Registration for Bonus | integer |（可选） |
| 　　`prize_money` | Foreign Player Registration Bonus | cash | |
| 　　`MLsC` | MLS Salary Cap per Year | list | |
| 　　↳ 列表项字段（MLsC） | | | |
| 　　　　`MlsY` | Year | integer |（可选） |
| 　　　　`MsCv` | Salary Cap - Amount | cash | |

### advanced\qualified teams（记录标识 `qlts`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `all_qualified_teams_play` | All Qualified Teams Play In Competition | boolean |（可选） |
| `import_qualified_teams_before_setup` | Import Qualified Teams Before Competition Setup | boolean |（可选） |

### advanced\ranking level info（记录标识 `rlvi`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `ranking_level_info` | Ranking Level Info | list |（可选） |
| 　　↳ 列表项字段（ranking_level_info） | | | |
| 　　`level` | Ranking | integer |（可选） |
| 　　`top_level` | Top | integer |（可选） |
| 　　`bottom_level` | Bottom | integer |（可选） |
| 　　`number_teams` | No. Teams | integer | |
| 　　`main_stage_name` | Main Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`sub_stage_name` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`type` | Type | enum | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`teams` | Use If Overall Team Count Matches | integer |（可选） |
| 　　`count_teams_from_stage_1` | Count Number Of Teams From Stage (1) | integer |（可选） |
| 　　`count_teams_from_stage_2` | Count Number Of Teams From Stage (2) | integer |（可选） |
| 　　`count_teams_from_stage_3` | Count Number Of Teams From Stage (3) | integer |（可选） |
| 　　`count_teams_from_stage_4` | Count Number Of Teams From Stage (4) | integer |（可选） |
| 　　`count_teams_from_stage_5` | Count Number Of Teams From Stage (5) | integer |（可选） |
| 　　`count_teams_from_stage_6` | Count Number Of Teams From Stage (6) | integer |（可选） |
| 　　`count_current_rankings` | Count Current Rankings | boolean |（可选） |
| 　　`requirements` | Don't Use Ranking Level If Stage Isn't Used | integer |（可选） |

### advanced\required teams（记录标识 `rqtm`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `required_teams` | Required Teams | list |（可选） |
| 　　↳ 列表项字段（required_teams） | | | |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`stadium` | Stadium | database_record_unique_id |（可选；表:stadium） |
| 　　`competition` | Division | database_record_unique_id |（可选；表:competition） |
| 　　`nation` | Nation | database_record_unique_id |（可选；表:nation） |
| 　　`minimum_number_teams` | Minimum Teams | integer |（可选） |
| 　　`maximum_number_teams` | Maximum Teams | integer |（可选） |
| 　　`number_teams` | Number Of Teams | integer |（可选） |
| 　　`backup_teams` | Fallback Number Of Teams | integer |（可选） |
| 　　`first_year_backup_teams` | First Season Fallback Teams | integer |（可选） |
| 　　`reserve_team_type` | Team Type | enum |（可选；枚举:rsty） |
| 　　`ignore_minor_teams` | First Teams Only? | boolean | |
| 　　`use_min_or_max` | Use Minimum Or Maximum Only? | boolean | |
| 　　`next_season` | Use For Next Season? | boolean | |
| 　　`type` | Game Version | enum |（可选） |
| 　　`PLgn` | Gender | enum |（可选） |
| 　　`comp_exists` | Exists In DB | database_record_unique_id |（可选；表:competition） |
| 　　`parent_competition` | Parent Division | database_record_unique_id |（可选；表:competition） |
| 　　`set_parent_competition` | Set Parent Competition | boolean |（可选） |
| 　　`db_verson_start` | DB Version Start | string |（可选） |
| 　　`db_verson_end` | DB Version End | string |（可选） |

### advanced\reserves（记录标识 `rsrl`，11 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `reserve_teams` | Reserve Teams To Create | multiple_enum |（可选） |
| `reserve_team_type` | Reserve Team Type | enum |（可选） |
| `u23_team_type` | U23 Team Type | enum |（可选；枚举:rstt） |
| `u21_team_type` | U21 Team Type | enum |（可选；枚举:rstt） |
| `u20_team_type` | U20 Team Type | enum |（可选；枚举:rstt） |
| `u19_team_type` | U19 Team Type | enum |（可选；枚举:rstt） |
| `u18_team_type` | U18 Team Type | enum |（可选；枚举:rstt） |
| `u17_team_type` | U17 Team Type | enum |（可选；枚举:rstt） |
| `b_club_types` | Type of B Club | enum |（可选） |
| `reserve_leagues_with_non_optional_reserves` | Leagues With Non-Optional Reserve Teams | database_record_list |（可选；表:competition） |
| `reserve_leagues` | Reserve Leagues | list |（可选） |
| 　　↳ 列表项字段（reserve_leagues） | | | |
| 　　`reserve_teams` | Teams | enum |（枚举:rsty） |
| 　　`version` | Game Version | enum |（可选） |
| 　　`type` | Type | enum | |
| 　　`rsid` | Custom Reserves Competition | database_record_unique_id |（表:competition） |
| 　　`comp_exists` | Exists In DB | database_record_unique_id |（可选；表:competition） |
| 　　`highest_div_level_required` | Minimum Division Level Required | integer |（可选） |
| 　　`lowest_div_level_required` | Maximum Division Level Required | integer |（可选） |
| 　　`level` | Division Level | integer | |
| 　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　`competition_2` | Reserve Competition | database_record_unique_id |（可选；表:competition） |
| 　　`local_region_list` | Local Regions | database_record_list |（可选；表:local_region） |
| 　　`number_dates` | Maximum Number Of Dates | integer |（可选） |
| 　　`number_teams` | Number Of Teams | integer |（可选） |
| 　　`minimum_number_teams` | Minimum Number Of Teams | integer |（可选） |
| 　　`maximum_number_teams` | Maximum Number Of Teams | integer |（可选） |
| 　　`number_rounds` | Maximum Number Of Rounds | integer |（可选） |
| 　　`highest_division_level` | Highest Division Level | integer | |
| 　　`lowest_division_level` | Lowest Division Level | integer | |
| 　　`fixture_rules_index` | Fixture Rules Index | integer |（可选） |
| 　　`stadium_rules` | Stadium Rules | enum |（可选；枚举:nstr） |
| 　　`discipline_index` | Discipline Rules Index | integer |（可选） |
| 　　`start_date` | Start Date | record |（可选） |
| 　　`end_date` | End Date | record |（可选） |
| 　　`reserve_cup_final_stadium_rules` | Reserve Cup Final Stadium Rules | enum |（可选；枚举:nstr） |
| 　　`match_day_rule` | Match Day Rule | enum |（可选） |
| 　　`match_days` | Match Day | record | |
| 　　`points_for_win` | Points For Win | integer |（可选） |
| 　　`points_for_draw` | Points For Draw | integer |（可选） |
| 　　`points_for_defeat` | Points For Defeat | integer |（可选） |
| 　　`subs_rules` | Substitution Rules | enum |（可选；枚举:subs） |
| 　　`ingore_if_team_type_active` | Don't Use Team If Team Type Is Active | enum |（可选；枚举:tmty） |
| 　　`block_team_type_from_other_reserves` | Block Team Type From Other Reserves? | enum |（可选；枚举:tmty） |
| 　　`use_teams_in_reserve_cup` | Use Teams In Reserve Cup? | boolean |（可选） |
| 　　`lowest_division_level_for_new_teams` | Lowest Division Level For Optional Team Participation News | integer |（可选） |
| 　　`use_all_reserve_teams_from_division_level` | Use All Teams From This Division Level? | boolean |（可选） |
| 　　`copy_main_fixtures` | Copy Fixtures From Main Comp? | boolean |（可选） |
| 　　`swap_teams` | Swap Home and Away Teams? | boolean |（可选） |
| 　　`reserve_league_flags` | Reserve League Flags | enum |（可选） |
| 　　`reserve_league_specific_team_list` | Specific Teams | list |（可选） |
| 　　↳ 列表项字段（reserve_league_specific_team_list） | | | |
| 　　　　`team` | Team | database_record_unique_id |（表:team） |
| 　　　　`reserve_league_ignore_specific_team` | Ignore this team? | boolean |（可选） |
| 　　`break_periods` | Break Periods | list |（可选） |
| 　　↳ 列表项字段（break_periods） | | | |
| 　　　　`start_date` | Start Date | date_fields | |
| 　　　　`end_date` | End Date | date_fields | |
| 　　`sort_rules` | League Sorting Rules | list |（可选） |
| 　　`reserve_league_extra_league_games` | Extra League Games | list |（可选） |
| 　　↳ 列表项字段（reserve_league_extra_league_games） | | | |
| 　　　　`stage` | Stage[COMP stage type for menu] | integer | |
| 　　　　`minimum_matches` | Minimum Games | integer |（可选） |
| 　　　　`maximum_matches` | Maximum Games | integer |（可选） |
| 　　　　`top_position` | Top Position | integer |（可选） |
| 　　　　`bottom_position` | Bottom Position | integer |（可选） |

### advanced\stage teams with pool（记录标识 `stms`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `team_pool` | Team Pool | list |（可选） |

### advanced\stage teams（记录标识 `Stea`，108 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `desc` | Description | string | |
| `ignore_teams` | Ignore Teams | boolean | |
| `assert_if_used` | Assert If Rule Is Used | boolean | |
| `game_type` | Game Version | enum |（可选） |
| `inactive_division_teams` | Inactive Division Teams Only | boolean | |
| `id` | Type | enum | |
| `use_runner_up` | Use Runner-Up Team As Backup | boolean |（可选） |
| `use_third_placed` | Use Third Placed Team As Backup | boolean |（可选） |
| `fifa_member` | Worldwide Governing Body Full Member | boolean |（可选） |
| `reserve_type_1` | Team Type | enum |（可选；枚举:tmty） |
| `use_higher_team_type` | Fall-back Team Type | enum | |
| `ignore_disabled_teams` | Ignore Disabled Teams | boolean |（可选） |
| `competition` | Competition | database_record_unique_id |（可选；表:competition） |
| `competition_3` | Division Qualified From | database_record_unique_id |（可选；表:competition） |
| `competition` | Division[comment - team's league division] | database_record_unique_id |（可选；表:competition） |
| `competition_2` | Division[comment - team's league division] | database_record_unique_id |（可选；表:competition） |
| `competition` | Competition | database_record_unique_id |（表:competition） |
| `competition_2` | Continental Competition | database_record_unique_id |（可选；表:competition） |
| `future_continental_cup_teams_only` | Future Continental Teams Only | boolean | |
| `sub_stage_name` | Sub Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `sub_stage_competition` | Sub Stage Competition | database_record_unique_id |（可选；表:competition） |
| `next_division` | Next Division | database_record_unique_id |（可选；表:competition） |
| `last_division` | Last Division | database_record_unique_id |（可选；表:competition） |
| `last_division_isnt` | Last Division Is Not | database_record_unique_id |（可选；表:competition） |
| `based_nation` | Based Nation | database_record_unique_id |（可选；表:nation） |
| `continental_cup_nation` | Continental Cup Nation | database_record_unique_id |（可选；表:nation） |
| `local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| `local_region_list` | Local Region | database_record_unique_id |（可选；表:local_region） |
| `region` | Region | database_record_unique_id |（可选；表:region） |
| `regional_division` | Has Regional Division | database_record_unique_id |（可选；表:competition） |
| `professional_status` | Professional Status | multiple_enum |（可选） |
| `nation` | Nation | database_record_unique_id |（可选；表:nation） |
| `host_nations` | Use Host Nation | boolean |（可选） |
| `continent` | Continent | database_record_unique_id |（可选；表:continent） |
| `team` | Team | database_record_unique_id |（表:team） |
| `cup_tie_team` | Team | enum |（可选） |
| `info` | Info | integer |（可选） |
| `info` | Youth Level | integer |（可选） |
| `set_continental_cup` | Set Continental Cup | boolean |（可选） |
| `for_this_year` | For This Year | boolean |（可选） |
| `qualified_teams_seeding` | Seeding Of Qualified Teams | integer |（可选） |
| `level` | Ranking | integer | |
| `maximum_number_teams` | Maximum Number Of Teams | integer |（可选） |
| `maximum_number_teams_overall` | Maximum Number Of Teams In Overall List | integer |（可选） |
| `maximum_number_teams_with_seeding_overall` | Maximum Number Of Teams With Seeding In Overall List | integer |（可选） |
| `maximum_number_teams_with_seeding_overall_seeding` | Seeding | integer | |
| `dont_use_later_rounds_minimum` | Don't Use Later Rules If Number Of Teams Found Is At Least | integer |（可选） |
| `dont_use_if_not_all_teams_found_from_previous_rules` | Don't Use Team Rule If Not Enough Teams Found From Previous Rules | integer |（可选） |
| `dont_use_if_not_all_teams_found` | Don't Use Team Rule If Not Enough Teams Found | boolean |（可选） |
| `clear_teams_if_not_all_teams_found` | Clear All Teams If Minimum Number Of Teams For Rule Not Found | boolean |（可选） |
| `minimum_number_teams` | Minimum Number of Teams | integer | |
| `clear_all_teams_if_max_teams_overall_exceeded` | Clear All Teams If Maximum Expected Number Of Teams In Overall List Is Exceeded | boolean |（可选） |
| `maximum_overall_number_teams` | Maximum Overall Number of Teams Expected | integer | |
| `search_for_round_seeding` | Cup Team Seeding To Search For | integer |（可选） |
| `remove_qualified_teams` | Remove Picked Qualified Teams | boolean |（可选） |
| `remove_qualified_teams` | Remove Picked Qualified Teams | boolean |（可选） |
| `ransomise_teams_slighty` | Randomize Teams Slightly | boolean |（可选） |
| `stage` | Stage[COMP stage type for menu] | id | |
| `sub_stage_name` | Round Name | database_record_unique_id |（可选；表:stage_name） |
| `minor_teams_get_senior_teams_seeding` | Reserve/B/Youth Teams Get Senior Team's Seeding | boolean |（可选） |
| `ignore_minor_teams` | Don't Use Reserve/B/Youth Teams | boolean |（可选） |
| `ignore_minor_affiliated_teams` | Don't Use Minor Affiliated Teams | boolean |（可选） |
| `ignore_affiliated_teams_with_same_board_as_main` | Don't Use Affiliate Teams With Same Board As Main Team | boolean |（可选） |
| `ignore_teams_in_unfinished_division` | Don't Use Teams From Unfinished Divisions | boolean |（可选） |
| `human_teams_only` | Use human controlled teams only | boolean |（可选） |
| `count_existing_teams` | Count Previously Added Teams | boolean |（可选） |
| `pick_top_division_teams_only` | Pick Top Division Teams Only | boolean |（可选） |
| `next_stage_competition` | Competition Qualified For | database_record_unique_id |（可选；表:competition） |
| `next_stage_main_stage_name` | Main Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `next_stage_sub_stage_name` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `joint_competition` | Joint Competition | database_record_unique_id |（可选；表:competition） |
| `get_winning_teams_from_empty_stage` | Use Teams That Qualified For Hidden Stage | boolean |（可选） |
| `base_year_offset` | Year Offset | integer |（可选） |
| `index` | Team Index | integer |（可选） |
| `top_position` | Top Position | integer |（可选） |
| `top_position` | Top Position | integer |（可选） |
| `top_position` | Start Index | integer |（可选） |
| `top_position` | Start Index | integer |（可选） |
| `bottom_position` | End Index | integer |（可选） |
| `bottom_position` | End Index | integer |（可选） |
| `bottom_position` | Bottom Position | integer |（可选） |
| `bottom_position` | Bottom Position | integer |（可选） |
| `fate` | League Fate | enum |（可选；枚举:lgft） |
| `top_position` | Top Position | integer |（可选） |
| `bottom_position` | Bottom Position | integer |（可选） |
| `number_promoted_teams` | Number Of Promoted Teams To Skip | integer |（可选） |
| `promoted_teams_to_include` | Number Of Promoted Teams To Include | integer |（可选） |
| `number_playoff_teams` | Number Of Playoff Teams | integer | |
| `ignore_default_teams_sort` | Ignore Default Teams Sort | boolean |（可选） |
| `sort_teams` | Sort teams | enum |（可选） |
| `sort_cup_results_competition` | Sort By Results In Cup Rounds - Competition | database_record_unique_id |（表:competition） |
| `sort_cup_results_stage_index` | Sort By Results In Cup Rounds - Stage Index | id | |
| `sort_cup_results_first_round` | Sort By Results In Cup Rounds - First Round Name | database_record_unique_id |（表:stage_name） |
| `sort_cup_results_last_round` | Sort By Results In Cup Rounds - Last Round Name | database_record_unique_id |（表:stage_name） |
| `reverse_teams` | Reverse the order of teams in this list | boolean |（可选） |
| `seeding_method` | Seeding Method | enum |（可选；枚举:SeMe） |
| `seeding_method` | Seeding Method | enum |（可选；枚举:SeMd） |
| `seeding` | Max Seeding | integer | |
| `seeding` | Seeding To Give Teams | integer | |
| `points_from_specified_stage` | Stage To Get Points From | id | |
| `position_from_specified_stage` | Stage To Get Position From | id | |
| `group_index` | Group Index To Set For Teams | integer |（可选） |
| `base_year` | Use Team Rule In Year - Base Year | integer |（可选） |
| `base_year_interval` | Use Team Rule In Year - Base Year Interval | integer |（可选） |
| `start_year` | Use Team Rule In Year - Start Year | integer |（可选） |
| `end_year` | Use Team Rule In Year - End Year | integer |（可选） |
| `start_year_offset` | Use Team Rule In Year - Start Year Offset | integer |（可选） |
| `end_year_offset` | Use Team Rule In Year - End Year Offset | integer |（可选） |

### advanced\stage（记录标识 `stag`，25 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `id` | Stage ID | id | |
| `index` | Index | integer | |
| `description` | Description | string |（可选） |
| `competition` | Other Competition To Use | database_record_unique_id |（可选；表:competition） |
| `stage_name` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `sub_stage_name` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `joint_competition` | Joint Competition | database_record_unique_id |（可选；表:competition） |
| `type` | Type | enum | |
| `number_teams` | Number Of Teams | integer |（可选） |
| `minimum_number_teams` | Minimum Number Of Teams | integer |（可选） |
| `maximum_number_teams` | Maximum Number Of Teams | integer |（可选） |
| `requirements` | Requirements | list | |
| 　　↳ 列表项字段（requirements） | | | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`stage` | Stage[COMP stage type for menu] | id |（可选） |
| 　　`sub_stage_name` | Sub Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`sub_stage_competition` | Sub Stage Competition | database_record_unique_id |（可选；表:competition） |
| 　　`only_require_stage_setup` | Only Requires Stage to be Setup | boolean |（可选） |
| 　　`show_in_stage_tree` | Show Under Stage Rules Tree | boolean |（可选） |
| 　　`process_early_finish` | Check For Early Finish | boolean | |
| 　　`base_year_offset` | Year Offset | integer |（可选） |
| 　　`check_if_empty_stage` | Only Create If Stage Is Empty | boolean |（可选） |
| 　　`ignore_position_playoffs` | Ignore Position Playoffs | boolean |（可选） |
| 　　`base_year` | Base Year | integer |（可选） |
| 　　`base_year_interval` | Base Year Interval | integer |（可选） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`minimum_number_teams` | Minimum Number of Teams | integer |（可选） |
| 　　`maximum_number_teams` | Maximum Number of Teams | integer |（可选） |
| `real_life_teams` | Real Life Teams | record |（可选） |
| `add_virtual_stage` | Other Comps To Add Stage To | list |（可选） |
| 　　↳ 列表项字段（add_virtual_stage） | | | |
| 　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　`index` | Stage Index | integer |（可选） |
| 　　`stage_name` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `team_pool` | Team Pool | list |（可选） |
| `teams` | Teams | list | |
| `teams` | Teams | list |（可选） |
| `schedule` | League Schedule | list | |
| `position_playoff` | Position Playoff | record |（可选） |
| `schedule` | League Schedule (All Groups) | list | |
| `group_data` | Individual Group Rules | list | |
| `shared_round_data` | Round Defaults | record | |
| `cup_team_league_links` | Team Mappings From Previous Stage | list |（可选） |
| 　　↳ 列表项字段（cup_team_league_links） | | | |
| 　　`index_1` | Team Index | integer | |
| 　　`competition` | Other Competition To Use | database_record_unique_id |（可选；表:competition） |
| 　　`other_stage_index` | Previous Stage Index | integer |（可选） |
| 　　`stage_name` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`previous_round_name` | Round Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`top_position` | Position (If Previous Stage Is a League) | integer |（可选） |
| 　　`cup_tie_index` | Cup Tie Index (If Previous Stage Is A Cup Round) | integer |（可选） |
| 　　`team` | Team | enum |（可选） |
| `rounds` | Rounds[COMP stage type for panel] | list | |
| `fate_actions` | Fate Actions | list | |

### advanced\start date rule（记录标识 `stdr`，10 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `type` | Type | enum | |
| `competition` | Competition (For Finding Earliest Date) | database_record_unique_id |（表:competition） |
| `check_nation_in_comp` | Not Used If No Team In Competition | boolean | |
| `year_2` | Competition Year Offset | integer | |
| `index` | Main Stage Index | integer |（可选） |
| `index_2` | Sub-Stage Index | integer |（可选） |
| `base_year_offset` | Year Offset | integer | |
| `base_year_interval` | Season Overlaps Years | boolean | |
| `start_date` | Start Date | date |（可选） |
| `start_year` | Start Year | integer |（可选） |

### advanced\subsequent cup match（记录标识 `scmt`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `day_offset` | Number Of Days After First Match | integer |（可选） |

### advanced\transfer rules（记录标识 `trrl`，47 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `uses_bosman_rules` | Use Bosman Rule? | boolean |（可选） |
| `bosman_highest_division_level` | Bosman Rule Divisions - Highest Division Level | integer |（可选） |
| `bosman_lowest_division_level` | Bosman Rule Divisions - Lowest Division Level | integer |（可选） |
| `bosman_number_days` | Number Of Days Before Contract Expiry For Pre-Contracts | integer |（可选） |
| `bosman_number_days_same_nation_player` | Days Before Contract Expiry For Pre-Contracts (Domestic Players) | integer |（可选） |
| `bosman_number_days_selling_abroad` | Days Before Contract Expiry For Pre-Contracts (Players Moving Abroad) | integer |（可选） |
| `uses_chinese_first_contract_priority_rule` | Uses [%nation#1-nationality] 'First Contract Priority' Rule | boolean |（可选） |
| `main_contract_end_month` | Contract Expiry Month | month |（可选） |
| `alternative_contract_end_month` | Alternative Contract Expiry Month | month |（可选） |
| `loan_contract_end_month` | Loan Contract Expiry Month | month |（可选） |
| `loan_players_can_play_against_own_club` | Loan Players Can Play Against Own Club? | enum |（可选） |
| `loan_players_can_play_against_own_club_b_team` | Loan Players Can Play Against Parent Club's B Team? | enum |（可选） |
| `loan_players_can_play_in_cup_matches` | Loan Players Can Play In Cup? | enum |（可选） |
| `loan_players_can_be_recalled` | Loan Players Can Be Recalled? | enum |（可选） |
| `loan_players_can_have_loans_terminated` | Loan Players Can Have Their Loan Contracts Terminated? | enum |（可选） |
| `free_transfers_can_join_outside_window` | Free Transfers Can Join At Any Time | boolean |（可选） |
| `amateur_players_can_join_outside_window` | Amateur Players Can Join At Any Time | boolean |（可选） |
| `loan_players_can_join_outside_window` | Players Already On Loan Can Join Permanently At Any Time | boolean |（可选） |
| `amateurs_from_outside_eu_need_work_permits` | Amateur Players From Outside The EU Need Work Permits | boolean |（可选） |
| `alternative_window_close_time` | Alternative Transfer Window Close Time | time |（可选） |
| `verify_contract_renewals` | Verify Contract Renewals | boolean |（可选） |
| `new_foreigner_fee` | Fee For Signing Foreigner | cash |（可选） |
| `contract_renewal_period_for_youth` | Contract Renewal Period For Youth Compensation | enum |（可选） |
| `youth_regen_min_age` | Youth Player Minimum Age | integer |（可选） |
| `youth_contract_max_age` | Youth Contract Maximum Age | integer |（可选） |
| `full_contract_min_age` | Full Contract Minimum Age | integer |（可选） |
| `min_age_for_senior_matches` | Minimum Age For Senior Matches | integer |（可选） |
| `min_age_for_loan_contract` | Minimum Age For Loan Contract | integer |（可选） |
| `developmental_contract_max_age` | Developmental Contract Maximum Age | integer |（可选） |
| `reserves_max_age` | Reserves Maximum Age | integer |（可选） |
| `disable_min_release_fee_rules` | Disable Minimum Release Clauses | boolean |（可选） |
| `max_trialist_matches` | Maximum Matches For Trialists In A Season | integer |（可选） |
| `has_trial_day` | Are Trial Days Allowed? | boolean | |
| `trial_day_number_days` | Number Of Trial Days Per Year | integer |（可选） |
| `trial_day_top_player_current_rep` | Trial Day Top Player Current Reputation | integer |（可选） |
| `trial_day_top_div_level` | Trial Day Top Division Level | integer |（可选） |
| `trial_day_player_div_level` | Trial Day Division Level of Participants | integer |（可选） |
| `trial_day_max_age` | Trial Day Maximum Age | integer |（可选） |
| `trial_day_for_players_set_for_release` | Trial Day Only For Players Set For Release | boolean |（可选） |
| `age_check_date_senior_matches` | Age Check Date For Senior Matches | record |（可选） |
| `age_check_date` | Age Check Date | record |（可选） |
| `max_player_rules` | Maximum Player Rules | list |（可选） |
| 　　↳ 列表项字段（max_player_rules） | | | |
| 　　`type` | Type | enum | |
| 　　`value` | Maximum Players (-1 = no limit) | integer |（可选） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`id` | Window ID | id | |
| 　　`squad_selection_rules` | Rule Type | enum | |
| `max_wage_rules` | Maximum Player Wage Rules | list |（可选） |
| 　　↳ 列表项字段（max_wage_rules） | | | |
| 　　`cash` | Maximum Wage | cash | |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`type` | Player Type | enum |（可选） |
| 　　`num_max_wage_exempt_players` | Number Of Players Exempt From Maximum Wage | integer |（可选） |
| 　　`exempt_max_wage` | Exempt Players Maximum Wage | cash | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`max_wage_rules_apply_to_relegated_teams` | Should Rule Apply To Teams Relegated To Lower Division (First Season Only)? | boolean |（可选） |
| `release_fee_rules` | Mandatory Minimum Release Fees | list |（可选） |
| 　　↳ 列表项字段（release_fee_rules） | | | |
| 　　`cash` | Fee | cash | |
| 　　`type` | Type | enum | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| `caretaker_max_days` | Max Time For Caretaker Managers | list |（可选） |
| 　　↳ 列表项字段（caretaker_max_days） | | | |
| 　　`time` | Days | integer |（可选） |
| 　　`type` | Coaching Badges | enum |（可选） |
| `comp_transfer_rules` | Competition Rules | list |（可选） |
| 　　↳ 列表项字段（comp_transfer_rules） | | | |
| 　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　`type` | Rule | multiple_enum | |
| `wage_rules` | Player Wage Rules | list |（可选） |
| 　　↳ 列表项字段（wage_rules） | | | |
| 　　`type` | Type | enum | |
| 　　`wage_rules_above_age` | Above Age | integer |（可选） |
| 　　`wage_rules_below_age` | Below Age | integer |（可选） |
| 　　`cash` | Wage | cash | |
| 　　`wage_rules_wage_type` | Wage Type | enum | |
| 　　`wage_rules_division_level` | Division Level | integer |（可选） |
| 　　`local_region_list` | Local Region | — |（可选） |

### advanced\versus rules（记录标识 `vrsr`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `minimum_number_teams` | Minimum Teams | integer |（可选） |
| `maximum_number_teams` | Maximum Teams | integer |（可选） |

### basic child comp（记录标识 `bscc`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### basic continent rules（记录标识 `bcnr`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `other_cup_comps` | Other Cups | list | |

### basic continental cup（记录标识 `bctc`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stages` | Stages | list | |

### basic cup settings（记录标识 `bscp`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stages` | Stages | list | |

### basic discipline rules（记录标识 `bscr`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `discipline_rules` | Discipline Rules | record | |

### basic international cup（记录标识 `binc`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `teams` | Teams | list | |
| 　　↳ 列表项字段（teams） | | | |
| 　　`id` | Type | enum | |
| 　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　`continent` | Continent | database_record_unique_id |（可选；表:continent） |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`number_teams` | Number Of Teams | integer |（可选） |
| `stages` | Stages | list | |

### basic international rules（记录标识 `binr`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `cup_comps` | Competitions | list | |

### basic international stage（记录标识 `bist`，20 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `type` | Type | enum | |
| `stage_name` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `number_extra_teams` | Number Of Teams Starting At This Stage | integer |（可选） |
| `number_qualifying_teams` | Number Of Teams Qualifying For Next Stage | integer |（可选） |
| `number_matches` | Number Of Matches | integer | |
| `match_rules` | Match Rules | multiple_enum |（可选；枚举:smtr） |
| `seeding_method` | Seeding Rules | enum | |
| `number_legs` | Number Of Legs | integer |（可选） |
| `number_replays` | Number Of Replays | integer |（可选） |
| `date` | Date | date | |
| `time` | Time | time | |
| `date_2` | Date Of Second Leg | date | |
| `time_2` | Time Of Second Leg | time | |
| `number_groups` | Number Of Groups | integer | |
| `number_rounds` | Number Of Rounds In League/Group Stage | integer | |
| `sort_rules` | League Sorting Rules | list | |
| `dates` | Dates | list | |
| 　　↳ 列表项字段（dates） | | | |
| 　　`date` | Date | date | |
| 　　`time` | Time | time | |
| `group_data` | Individual Group Dates | list | |
| 　　↳ 列表项字段（group_data） | | | |
| 　　`group_index` | Group Index (1-20) | integer | |
| 　　`dates` | Dates | list | |
| 　　↳ 列表项字段（dates） | | | |
| 　　　　`date` | Date | date | |
| 　　　　`time` | Time | time | |
| `first_leg_offset_dates` | Individual Cup Tie Dates (1 Match Per Date) | list | |
| 　　↳ 列表项字段（first_leg_offset_dates） | | | |
| 　　`date` | Date | date | |
| 　　`time` | Time | time | |
| `second_leg_offset_dates` | Individual Cup Tie Dates - Second Leg (1 Match Per Date) | list | |
| 　　↳ 列表项字段（second_leg_offset_dates） | | | |
| 　　`date` | Date | date | |
| 　　`time` | Time | time | |

### basic league dates（记录标识 `bsld`，8 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `start_date` | Start Date | date | |
| `split_date` | Date Of Split | date | |
| `end_date` | End Date | date | |
| `match_days` | Match Day | record | |
| `check_clashes` | Check For Clashes With | enum |（可选） |
| `break_periods` | Break Period | record |（可选） |
| `can_play_on_xmas_day` | Can Play On Christmas Day | boolean | |
| `tv_dates` | TV Dates | list | |
| 　　↳ 列表项字段（tv_dates） | | | |
| 　　`day_of_week` | Original Day | day_of_week | |
| 　　`number_matches` | No. Of Matches | integer | |
| 　　`new_day_of_week` | New Day | day_of_week | |
| 　　`new_time` | New Time | time |（可选） |
| 　　`tv_type` | TV Type | enum |（枚举:tvts） |
| 　　`matches_type` | Match Type | enum |（枚举:btvt） |

### basic league fixture rules（记录标识 `blfr`，4 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `subs_rules` | Substitution Rules | enum |（枚举:subs） |
| `match_fixture_rules` | Match Rules | list | |
| 　　↳ 列表项字段（match_fixture_rules） | | | |
| 　　`type` | Type | enum |（枚举:mtsl） |
| 　　`value` | Value | integer | |
| `max_squad_size` | Max Squad Size | integer |（可选） |
| `squad_fixture_rules` | Squad Rules | list | |
| 　　↳ 列表项字段（squad_fixture_rules） | | | |
| 　　`type` | Type | enum |（枚举:ssqs） |
| 　　`value` | Value | integer | |
| 　　`cash` | Wage | cash | |

### basic league fixtures（记录标识 `blfx`，3 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `league_fixtures` | Fixtures | list | |
| `opening_league_fixtures` | Opening Stage Fixtures | list | |
| `closing_league_fixtures` | Closing Stage Fixtures | list | |

### basic league format（记录标识 `bslf`，24 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `type` | Type | enum | |
| `minimum_number_teams` | Min Number Of Teams | integer | |
| `maximum_number_teams` | Maximum Number Of Teams | integer | |
| `number_groups` | Number Of Groups | integer | |
| `number_rounds` | Number Of Rounds | integer | |
| `number_rounds` | Number Of Rounds | integer | |
| `add_split_at_early_finish` | League Split Position | integer | |
| `number_post_split_rounds_1` | Number Of Rounds After Split (1st section) | integer | |
| `number_post_split_rounds_2` | Number Of Rounds After Split (2nd section) | integer | |
| `points_for_win` | Points For Win | integer |（可选） |
| `points_for_draw` | Points For Draw | integer |（可选） |
| `points_for_defeat` | Points For Defeat | integer |（可选） |
| `priority` | Fixture Priority | enum |（枚举:prio） |
| `promotion_places` | Number Of Promotion Places | integer | |
| `relegation_places` | Number Of Relegation Places | integer | |
| `b_teams_cannot_be_promoted` | B/Reserve Teams cannot be promoted | boolean | |
| `c_teams_cannot_be_promoted` | C/Reserve Teams cannot be promoted | boolean | |
| `b_teams_cannot_be_promoted_if_main_team_is_2_divisions_above` | B/Reserve Teams not promoted if main team within 2 division levels above | boolean | |
| `teams_not_for_promotion` | Block Teams From Promotion | list |（可选） |
| 　　↳ 列表项字段（teams_not_for_promotion） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| `sort_rules` | League Sorting Rules | list | |
| `initial_tv_money` | Television Money (Per Club) | cash | |
| `parachute_money` | Relegation Parachute Payment | cash | |
| `use_specified_fixtures` | Use Specified Fixtures | boolean | |
| `bottom_playoff` | Relegation Playoff | record |（可选） |

### basic league other rules（记录标识 `blor`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `points_deductions` | Points Deductions | list |（可选） |
| 　　↳ 列表项字段（points_deductions） | | | |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`year` | Year | integer | |
| 　　`points` | Points | integer | |

### basic league playoffs（记录标识 `blpl`，6 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `champ_playoff` | Championship Playoff | record |（可选） |
| `champ_playoff` | Championship Playoff | record |（可选） |
| `top_playoff` | Promotion Playoff | record |（可选） |
| `top_playoff` | Promotion Playoff | record |（可选） |
| `bottom_playoff` | Relegation Playoff | record |（可选） |
| `bottom_playoff` | Relegation Playoff | record |（可选） |

### basic league prize money（记录标识 `bslp`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### basic league settings（记录标识 `bslg`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `child_competitions` | Sub Divisions | list | |

### basic league stage fixtures（记录标识 `bsfx`，8 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `date` | Date | date | |
| `time` | Time | time |（可选） |
| `home_team_id` | Home Team | database_record_unique_id |（可选；表:team） |
| `away_team_id` | Away Team | database_record_unique_id |（可选；表:team） |
| `home_goals` | Home Goals | integer |（可选） |
| `away_goals` | Away Goals | integer |（可选） |
| `tv_type` | TV Type | enum |（可选；枚举:tvts） |
| `fixture_order` | Date Index | integer |（可选） |

### basic nation rules（记录标识 `bscn`，3 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `league_comps` | Divisions | list | |
| `secondary_league_comps` | Secondary Divisions | list | |
| `cup_comps` | Cups | list | |

### basic other continental cup（记录标识 `bocc`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stages` | Stages | list | |

### basic reserve cup settings（记录标识 `brcp`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stages` | Stages | list | |

### basic reserve rules（记录标识 `bsrl`，16 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `type` | Team Type | enum |（枚举:rsty） |
| `reserve_leagues` | Division Format | enum | |
| `number_teams` | Number Of Teams | integer | |
| `number_rounds` | Number Of Rounds | integer | |
| `day_of_week` | Match Day | day_of_week | |
| `time` | Match Time | time | |
| `league_comps` | Reserve Divisions | list | |
| `cup_comps` | Reserve Cups | list | |
| `league_comps` | U21 Divisions | list | |
| `cup_comps` | U21 Cups | list | |
| `league_comps` | U20 Divisions | list | |
| `cup_comps` | U20 Cups | list | |
| `league_comps` | U19 Divisions | list | |
| `cup_comps` | U19 Cups | list | |
| `league_comps` | U18 Divisions | list | |
| `cup_comps` | U18 Cups | list | |

### basic stage（记录标识 `csst`，31 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `type` | Type | enum | |
| `stage_name` | Stage Name | database_record_unique_id |（可选；表:stage_name） |
| `number_extra_teams` | Number Of Teams Starting At This Stage | integer |（可选） |
| `number_qualifying_teams` | Number Of Teams Qualifying For Next Stage | integer |（可选） |
| `number_matches` | Number Of Matches | integer | |
| `match_rules` | Match Rules | multiple_enum |（可选；枚举:smtr） |
| `seeding_method` | Seeding Rules | enum | |
| `number_legs` | Number Of Legs | integer |（可选） |
| `number_replays` | Number Of Replays | integer |（可选） |
| `date` | Date | date | |
| `time` | Time | time | |
| `date_2` | Date Of Second Leg | date | |
| `time_2` | Time Of Second Leg | time | |
| `stadium_rules` | Stadium | enum | |
| `stadium` | Specific Stadium | database_record_unique_id |（表:stadium） |
| `number_groups` | Number Of Groups | integer | |
| `number_rounds` | Number Of Rounds In League/Group Stage | integer | |
| `win_prize_money` | Prize Money For Win | cash |（可选） |
| `draw_prize_money` | Prize Money For Draw | cash |（可选） |
| `defeat_prize_money` | Prize Money For Defeat | cash |（可选） |
| `winner_prize_money` | Prize Money For Winner | cash |（可选） |
| `loser_prize_money` | Prize Money For Loser | cash |（可选） |
| `appearance_money` | Appearance Money | cash |（可选） |
| `sort_rules` | League Sorting Rules | list | |
| `start_date` | Start Date | date |（可选） |
| `end_date` | End Date | date |（可选） |
| `match_days` | Match Days | list | |
| 　　↳ 列表项字段（match_days） | | | |
| 　　`day_of_week` | Day Of Week | day_of_week | |
| 　　`time` | Time | time |（可选） |
| `dates` | Dates | list | |
| 　　↳ 列表项字段（dates） | | | |
| 　　`date` | Date | date | |
| 　　`time` | Time | time | |
| `coefficient_points_for_win` | Coefficient Points For Match Win | integer |（可选） |
| `coefficient_points_for_draw` | Coefficient Points For Match Draw | integer |（可选） |
| `coefficient_points_for_stage_achievement` | Coefficient Points For Reaching This Stage | integer |（可选） |

### basic versus cup（记录标识 `bvsc`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `stages` | Stages | list | |

### basic versus rules（记录标识 `bvsr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### contract rules（记录标识 `ctrl`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `contract_rules` | Contract Rules | record | |

### drafts（记录标识 `draf`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `drafts` | Drafts | list | |
| 　　↳ 列表项字段（drafts） | | | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`use_before_expansion_year` | Use This Draft On Year Before League Expansion Only | boolean |（可选） |
| 　　`number_players` | Number Of Players In Draft | integer | |
| 　　`setup_date` | Selection Date | date_fields |（可选） |
| 　　`date` | Draft Date | date_fields |（可选） |
| 　　`number_rounds` | Number Of Rounds | integer | |
| 　　`min_age` | Minimum Age | integer |（可选） |
| 　　`max_age` | Maximum Age | integer |（可选） |
| 　　`draft_allocation_type` | Draft Allocation Type | enum | |
| 　　`competition_2` | Competition To Use For Pre-Draft Trials | database_record_unique_id |（可选；表:competition） |
| 　　`draft_player_from_selected_leagues` | Competitions | database_record_list |（可选；表:competition） |
| 　　`start_year_offset` | Start Year Offset | integer | |
| 　　`team` | Team To Use For Generation Adidas Players | database_record_unique_id |（可选；表:team） |
| 　　`number_star_players` | Number Of Generation Adidas Players To Choose | integer | |
| 　　`date_flags` | Flags | multiple_enum | |

### enums（记录标识 `tvts`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `drty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `psty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `rtif`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ExFt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `LxEd`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `LxTs`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `SrSt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `SeMe`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `SeMd`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `pdrs`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `prio`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `cdes`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `dbts`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ubnt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ctty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `msst`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mdjz`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mdbj`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mdnj`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mdjc`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mj+c`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `crrp`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ftjn`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `jbrl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `jobp`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `CPco`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `CPso`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `jobc`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `rsty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `EDti`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `EDra`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `lfta`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `lgft`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ethn`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `strl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `StTy`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `nstr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `sffr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `Dflg`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `gmvs`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `stfl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `stfc`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `smtr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mtrl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `srrl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `uoct`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `bnsc`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `wpdd`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `bwpt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `DcSq`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ftex`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `wpdt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `wpnp`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `btvt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `spcd`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `tvmt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `cmty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `cdbt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `sfar`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `lgpl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `mtsl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ssqs`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `cdss`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `sqsl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `MMSQ`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ssfl`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ssel`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `SSEL`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `tmty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `htty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `rstm`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `CAfT`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `Rsty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `VART`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `VARH`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `drls`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `srls`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ctst`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `cnst`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `posm`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `cfpr`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `twen`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `rstt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `AmbC`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `AmbE`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `hgty`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `CAmE`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ifdt`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### enums（记录标识 `ahlp`，0 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|

### loan rules（记录标识 `lrrl`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `loan_rules` | Loan Rules | list |（可选） |
| 　　↳ 列表项字段（loan_rules） | | | |
| 　　`type` | Type | enum | |
| 　　`subtype` | Max Players Type | enum | |
| 　　`subtype` | Division Rule | enum | |
| 　　`loan_players_can_be_recalled` | Loan Players Can Be Recalled By Own Club? | enum | |
| 　　`loan_players_can_play_against_own_club` | Loan Players Can Play Against Own Club? | enum | |
| 　　`loan_players_can_play_against_own_club_b_team` | Loan Players Can Play Against Parent Club's B Team? | enum | |
| 　　`loan_players_can_play_for_main_club_reserve_team` | Loan Players Can Play For Main Club Reserve Team? | enum | |
| 　　`info_1` | Maximum Age | integer |（可选） |
| 　　`loan_players_can_play_for_main_club_cup_matches` | Loan Players Can Play For Main Club In Cup Matches? | enum | |
| 　　`info_1` | Maximum Age | integer |（可选） |
| 　　`subtype` | Max Days Rule | enum | |
| 　　`value` | Number Players (-1 = no limit) | integer | |
| 　　`value` | Number Months | integer | |
| 　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　`spdi` | Specified Competition | database_record_unique_id |（可选；表:competition） |
| 　　`condition` | Other Condition | enum |（可选） |
| 　　`condition_list` | Cities | database_record_list |（表:city） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`player_type` | Player Type | enum | |
| 　　`club_type` | Club Type | enum | |
| 　　`expiry_dates` | Expiry Dates | multiple_enum |（枚举:LxEd） |
| 　　`player_type` | Player Type | enum | |
| 　　`highest_division_level` | Highest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level | integer |（可选） |
| 　　`lowest_division_level` | Lowest Division Level Of Parent Club | integer |（可选） |

### qualification system（记录标识 `qusy`，2 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `nation_list` | Nations | database_record_list |（表:nation） |
| `teams` | Teams | list | |
| 　　↳ 列表项字段（teams） | | | |
| 　　`id` | Type | enum | |
| 　　`number_teams` | Number | integer |（可选） |
| 　　`top_position` | First Nation | integer |（可选） |
| 　　`bottom_position` | Last Nation | integer |（可选） |
| 　　`parent_competition` | Other Competition | database_record_unique_id |（表:competition） |
| 　　`team` | Team | database_record_unique_id |（表:team） |
| 　　`competition` | Qualified Competition | database_record_unique_id |（表:competition） |
| 　　`seeding` | Seeding To Give Teams | integer | |
| 　　`main_stage_name` | Main Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`sub_stage_name` | Sub-Stage Name | database_record_unique_id |（可选；表:stage_name） |
| 　　`info` | Total | integer |（只读） |
| 　　`skipped_place_rule` | Skipped Place Rule | list |（可选） |
| 　　↳ 列表项字段（skipped_place_rule） | | | |
| 　　　　`competition` | Competition | database_record_unique_id |（表:competition） |
| 　　　　`old_seeding` | Old Seeding | integer | |
| 　　　　`number_of_old_seeds` | Number Of Places For Old Seed | integer |（可选） |
| 　　　　`competition_2` | Competition For New Seeding | database_record_unique_id |（可选；表:competition） |
| 　　　　`new_seeding` | New Seeding | integer | |
| 　　　　`number_of_new_seeds` | Number Of Places For New Seed | integer |（可选） |
| 　　　　`number_of_new_seeds_or_higher` | Number Of Places For New Seed Or Higher | integer |（可选） |
| 　　　　`max_teams_from_nation` | Max Number Of Teams For Nation | integer |（可选） |

### squad selection rules（记录标识 `sqsr`，1 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `squad_selection_rules` | Squad Selection Rules | list | |
| 　　↳ 列表项字段（squad_selection_rules） | | | |
| 　　`type` | Type | enum |（枚举:sqsl） |
| 　　`value` | Value | integer |（可选） |
| 　　`start_year` | Start Year | integer |（可选） |
| 　　`end_year` | End Year | integer |（可选） |
| 　　`base_year_interval` | Year Interval | integer |（可选） |
| 　　`compare_type` | Criteria | enum | |
| 　　`game_type` | Game Version | enum |（可选） |
| 　　`info` | Conditions | list |（可选） |
| 　　↳ 列表项字段（info） | | | |
| 　　　　`type` | Type | enum | |
| 　　　　`competition` | Competition | database_record_unique_id |（可选；表:competition） |
| 　　　　`team` | Team | database_record_unique_id |（可选；表:team） |
| 　　　　`info` | Is True | boolean | |
| 　　　　`info` | Matches | integer | |
| 　　`teams_relegated_from` | For Teams Relegated From | database_record_unique_id |（可选；表:competition） |
| 　　`except_teams_relegated_from` | Except Teams Relegated From | database_record_unique_id |（可选；表:competition） |
| 　　`teams_from_division` | Teams In Division | database_record_unique_id |（可选；表:competition） |
| 　　`teams_based_in_nation` | Teams based In Nation | database_record_unique_id |（可选；表:nation） |
| 　　`highest_team_division` | Highest Division Of 2 Teams | database_record_unique_id |（可选；表:competition） |
| 　　`lowest_team_division` | Lowest Division Of 2 Teams | database_record_unique_id |（可选；表:competition） |
| 　　`one_team_below_division` | Lowest Division Of 2 Teams Below This Division | database_record_unique_id |（可选；表:competition） |
| 　　`specified_team` | For Team | database_record_unique_id |（可选；表:team） |
| 　　`except_specified_team` | Not For Team | database_record_unique_id |（可选；表:team） |
| 　　`home_team_division` | Home Division | database_record_unique_id |（可选；表:competition） |
| 　　`teams_from_division_or_below` | Teams From This Division and Below | database_record_unique_id |（可选；表:competition） |
| 　　`against_upper_division_team` | Against Teams In Upper Division | database_record_unique_id |（可选；表:competition） |
| 　　`team_with_b_team` | Clubs With B Teams | boolean |（可选） |
| 　　`b_teams_only` | B Teams or B Clubs Only | boolean |（可选） |
| 　　`portuguese_with_b_team` | Portuguese Club with B Teams | boolean |（可选） |
| 　　`portuguese_with_b_team_no_u23_team` | Portuguese Club with B Teams (Without U23 Team) | boolean |（可选） |
| 　　`portuguese_with_no_b_and_u23_team` | Portuguese Club with no B or U23 Team | boolean |（可选） |
| 　　`portuguese_with_u23_team` | Portuguese Club with U23 Team (Without B Teams) | boolean |（可选） |
| 　　`except_national_service_clubs` | Excluding National Service Teams | boolean |（可选） |
| 　　`match_is_playoff_match` | Playoff Matches | boolean |（可选） |
| 　　`youth_teams_only` | Youth Teams Only | boolean |（可选） |
| 　　`nation_inside_eu` | Nation In EU | boolean |（可选） |
| 　　`include_int_duty_players` | International Duty Players count towards Rule | boolean |（可选） |
| 　　`ai_teams_only` | AI Teams Only | boolean |（可选） |
| 　　`cannot_make_changes` | Cannot Change Players | boolean |（可选） |
| 　　`teams_in_continental_comp` | Teams In Continental Competitions | boolean |（可选） |

### work permit rules（记录标识 `wprl`，5 个字段）

| 字段代码 | 名称 | 类型 | 约束 |
|---|---|---|---|
| `initial_without_permit` | Transfer For Player Without Current Permit | record |（可选） |
| `initial_with_permit` | Transfer For Player With Current Permit | record |（可选） |
| `appeal_bid` | Appeal Bid | record |（可选） |
| `contract_renewal` | Contract Renewal | record |（可选） |
| `staff_work_permit` | Staff | record |（可选） |

## 四、枚举表

> 值为编辑器资源里定义的显示名；未在此列出的被引用枚举见 master.json meta.enum_refs_unresolved。

### `AWap`（4 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → Never
- `2` → Rarely
- `3` → Yes

### `AWbr`（9 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → Foreign Based Nationals
- `2` → Domestic Based
- `3` → Domestic Based Foreigners
- `4` → Domestic Based Nationals
- `5` → Based Anywhere Nationals
- `6` → Based Anywhere Anyone
- `7` → Domestic Based African
- `8` → Based Continent Anyone

### `AWdr`（8 个值，定义于 format\database\award.xml）

- `0` → Invalid
- `1` → Of The Week
- `2` → Of The Month
- `3` → Of The Season
- `4` → Of The Competition
- `5` → Of The Year
- `6` → On Specified Date
- `8` → Of The Opening Or Closing Season

### `AWnp`（4 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → 1st To 3rd Place
- `2` → 1st Place Only
- `3` → 1st And 2nd Place

### `AWpo`（11 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → Goalkeeper
- `2` → Sweeper
- `12` → Full Back
- `30` → Defender
- `96` → Wing Back
- `128` → Defensive Midfielder
- `16256` → Midfielder
- `14336` → Attacking Midfielder
- `6144` → Winger
- `16384` → Striker

### `AWrb`（4 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → Football Association
- `2` → Media
- `3` → Players

### `AWrt`（8 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → Player
- `2` → Non Player
- `3` → Player or Non Player
- `4` → Referee
- `6` → Rookie Player
- `7` → Squad Of Players
- `8` → Club or Nation

### `AWsc`（8 个值，定义于 format\database\award.xml）

- `1` → No Voting
- `2` → Competition Club Manager
- `3` → Nation Club Manager
- `4` → Continent Club Manager
- `5` → Continent Nation Manager
- `6` → World Club Manager
- `7` → World Nation Manager
- `8` → Any Manager

### `AWsr`（5 个值，定义于 format\database\award.xml）

- `0` → Any Side
- `1` → Left Side
- `2` → Right Side
- `3` → Centre
- `4` → Left or Right Side

### `AWss`（8 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → Domestic League
- `2` → Domestic Cup
- `3` → Domestic Overall
- `4` → Continental
- `5` → Overall Club
- `6` → International
- `7` → Overall

### `AWty`（20 个值，定义于 format\database\award.xml）

- `-1` → Ignore
- `0` → Not Set
- `1` → Club
- `3` → Manager
- `4` → Top Goalscorer
- `5` → Most Player Of The Match
- `14` → Personality
- `15` → Goal
- `16` → Referee
- `19` → Recruitment Policy
- `30` → Most Assists
- `31` → Quickest Goal
- `33` → Flair Player
- `37` → Highest Average Rating
- `38` → Highest Reputation
- `39` → Least Goals Conceded
- `44` → Most Clean Sheets
- `41` → Most Improved
- `42` → Fair Play Team
- `43` → Comeback

### `AWvf`（4 个值，定义于 format\database\award.xml）

- `0` → Not Set
- `1` → One Vote Each
- `2` → 3 Votes Weighted
- `3` → 5 Votes Weighted

### `AmbC`（10 个值，定义于 enums.xml）

- `0` → Poor
- `1000` → Below Average
- `2000` → Average
- `3000` → Decent
- `4000` → Fairly Good
- `5000` → Good
- `6000` → Impressive
- `7000` → Excellent
- `8000` → Superb
- `9000` → First Class

### `AmbE`（52 个值，定义于 enums.xml）

- `1` → Win Competition
- `2` → Qualify For Competition
- `3` → Gain Promotion
- `4` → Become recognised as the 'best of the rest'
- `5` → Title Challenge
- `6` → Reach Playoffs
- `7` → Record a top-half finish
- `8` → Establish In League
- `9` → Reach Final Of Cup
- `10` → Reach Later Stages Of Cup
- `11` → Reach Knockout Stages Of Cup
- `12` → Reach Proper Stages Of Cup
- `13` → Win silverware
- `14` → Challenge for silverware
- `15` → Yo-Yo Between Divisions
- `16` → Achieve automatic promotion
- `40` → Become self-sustainable
- `41` → Repair the club's financial damage
- `42` → Increase commercial revenue
- `45` → Sign young players to develop for profit
- `46` → Spend the initial transfer budget
- `60` → Become Most Reputable In Nation
- `61` → Become Most Reputable In Continent
- `62` → Become the most reputable team in the world
- `63` → Grow the club's global reputation
- `64` → Grow the club's reputation
- `80` → Break even in the transfer market
- `81` → Max Contract Length Of One Year for Players Aged X and Over
- `82` → Max Contract Length Of Two Years for Players Aged X and Over
- `83` → Max Contract Length Of Three Years for Players Aged X and Over
- `84` → Min Contract Length Of X Years for First-Team Players
- `85` → Sign players to sell for a profit
- `100` → Sign Players Of Nationality
- `101` → Sign Players Based In Nation
- `102` → Sign players from the lower levels of the domestic game
- `103` → Sign high-reputation players
- `104` → Sign Players Under X Age For First Team
- `105` → Sign Players Under X Age For Future
- `106` → Sign players from domestic rivals
- `107` → Don't Sign Players Over X Age
- `120` → Develop players using the club's youth system
- `121` → Develop the best youth system in the country
- `122` → Develop Best Youth System In Current League
- `123` → Develop the best youth system in the world
- `150` → Play attacking football
- `151` → Play defensive football
- `152` → Play possession football
- `153` → Play direct football
- `154` → Make the most of set pieces
- `155` → Play entertaining football
- `156` → Play counter-attacking football
- `157` → Play high-tempo pressing football

### `Ascp`（4 个值，定义于 format\database\agent.xml）

- `0` → National
- `1` → Regional
- `2` → Continental
- `3` → Worldwide

### `CAfT`（14 个值，定义于 enums.xml）

- `1` → Normal Affiliated Club
- `2` → Sub Team
- `3` → Feeder Team
- `4` → B Club
- `5` → C Club
- `6` → 2 Club
- `7` → 3 Club
- `8` → II Club
- `16` → Good Relations
- `17` → Likely Friendly
- `18` → Shared Youth Club
- `22` → Regional Academy
- `24` → Extinct B or C Club
- `25` → Women's Club

### `CAmE`（14 个值，定义于 enums.xml）

- `60` → Become Most Reputable In Nation
- `61` → Become Most Reputable In Continent
- `62` → Become the most reputable team in the world
- `100` → Sign Players Of Nationality
- `103` → Sign high-reputation players
- `150` → Play attacking football
- `151` → Play defensive football
- `152` → Play possession football
- `153` → Play direct football
- `154` → Make the most of set pieces
- `155` → Play entertaining football
- `156` → Play counter-attacking football
- `157` → Play high-tempo pressing football
- `120` → Develop players using the club's youth system

### `CPco`（6 个值，定义于 enums.xml）

- `1` → Wants to be a
- `2` → Doesn't want to be a
- `3` → Has Knowledge Of
- `4` → Doesn't Have Knowledge Of
- `5` → Prefers to scout in
- `6` → Doesn't want to scout in

### `CPso`（2 个值，定义于 enums.xml）

- `1` → Club
- `2` → International

### `CRSt`（2 个值，定义于 format\rule group\advanced\database test\broken stage rules.xml）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `0` → （名称未还原，见 EXE_ENUMS.md）

### `CScP`（13 个值，定义于 format\database\club.xml）

- `1` → None
- `2` → Own Division - Senior
- `3` → Own Division - All
- `4` → Surrounding Divisions - Senior
- `5` → Surrounding Divisions - All
- `6` → Nation - Senior
- `7` → Nation - All
- `8` → Region - Senior
- `9` → Region - All
- `10` → Continent - Senior
- `11` → Continent - All
- `12` → World - Senior
- `13` → World - All

### `CTty`（12 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → Silver Plate
- `4` → National Cup [%number#1]
- `3` → National Cup [%number#1]
- `2` → National Cup [%number#1]
- `7` → National Championship [%number#1]
- `6` → National Championship [%number#1]
- `5` → National Championship [%number#1]
- `9` → International Cup [%number#1]
- `8` → International Cup [%number#1]
- `11` → Continental Cup [%number#1]
- `10` → Continental Cup [%number#1]

### `Cepr`（5 个值，定义于 format\database\club.xml）

- `2` → Promise new manager
- `4` → Promise new players
- `8` → Promise more money
- `16` → Promise promotion
- `32` → Promise new stadium

### `Chsd`（5 个值，定义于 format\database\club.xml）

- `0` → None
- `1` → Foreground
- `2` → Background
- `3` → Underwriter
- `4` → Underwriter (Expects Returns)

### `Chti`（4 个值，定义于 format\database\club.xml）

- `1` → Chairperson
- `2` → President
- `3` → General Manager
- `4` → Founder

### `Cinh`（16 个值，定义于 format\database\city.xml）

- `0` → Not Set
- `1` → 0 - 1000
- `2` → 1001 - 2500
- `3` → 2501 - 5000
- `4` → 5001 - 10000
- `5` → 10001 - 25000
- `6` → 25001 - 50000
- `7` → 50001 - 100000
- `8` → 100001 - 250000
- `9` → 250001 - 500000
- `10` → 500001 - 1000000
- `11` → 1000001 - 2500000
- `12` → 2500001 - 5000000
- `13` → 5000001 - 10000000
- `14` → 10000001 - 20000000
- `15` → 20000001 +

### `Cown`（8 个值，定义于 format\database\club.xml）

- `1` → Limited Liability Company
- `2` → Public Limited Company
- `3` → Member-Owned (Elections/Ltd)
- `4` → Member-Owned (No Elections/Ltd)
- `5` → Consortium Private Limited
- `6` → Consortium Public Limited
- `7` → Member-Owned (Elections/PLC)
- `8` → Member-Owned (No Elections/PLC)

### `Cpfa`（6 个值，定义于 format\database\club.xml）

- `1` → Undergoing Takeover
- `2` → Bankrupt
- `4` → Global Transfer Ban
- `8` → FFP Sanction
- `16` → Attached Player Ban
- `32` → Transfers Disabled

### `Cprs`（5 个值，定义于 format\database\club.xml）

- `1` → Professional
- `2` → Semi Professional
- `3` → Amateur
- `20` → Always Amateur
- `0` → Not Set

### `DBvw`（4 个值，定义于 format\database\comp.xml）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）

### `DcSq`（43 个值，定义于 enums.xml）

- `2_3_4` → 2, 3, 4, etc
- `2_4_6` → 2, 4, 6, etc
- `2_4_5_6` → 2, 4, 5, 6, etc.
- `3_4_5_6_7` → 3, 4, 5, 6, etc
- `3_5_6_7_8` → 3, 5, 6, 7, etc
- `3_5_7_9` → 3, 5, 7, 9, etc
- `3_6_9` → 3, 6, 9, etc
- `4_5_6_7` → 4, 5, 6, 7, etc
- `4_6_7_8` → 4, 6, 7, 8, etc
- `4_6_8_10_12` → 4, 6, 8, 10, etc
- `4_7_9_10_11_12` → 4, 7, 9, 10, 11, etc
- `4_7_9_11` → 4, 7, 9, 11, etc
- `4_7_10_11` → 4, 7, 10, 11, etc
- `4_7_10_13` → 4, 7, 10, 13, etc
- `4_7_10_12_14` → 4, 7, 10, 12, 14, etc
- `4_8_10_12` → 4, 8, 10, 12, etc.
- `4_8_11_13_14` → 4, 8, 11, 13, 14, etc
- `4_8_12_13_14` → 4, 8, 12, 13, 14, etc.
- `4_8_12_16` → 4, 8, 12, 16, etc
- `4_8_12_15_17_18` → 4, 8, 12, 15, 17, 18, etc
- `4_8_12_16_20` → 4, 8, 12, 16, 20, etc
- `5_7_9_11` → 5, 7, 9, 11, etc
- `5_8_10_12` → 5, 8, 10, 12, etc
- `5_8_11_14_17` → 5, 8, 11, 14, etc
- `5_9_12_14_15` → 5, 9, 12, 14, 15, etc
- `5_9_12_14_16` → 5, 9, 12, 14, 16, etc
- `5_9_12_15` → 5, 9, 12, 15, etc
- `5_9_13_15` → 5, 9, 13, 15, etc
- `5_9_13_17` → 5, 9, 13, 17, etc
- `5_10_11` → 5, 10, 11, etc
- `5_10_14_17_19_20` → 5, 10, 14, 17, 19, 20, etc
- `5_10_15` → 5, 10, 15, etc
- `6_12_18` → 6, 12, 18, etc
- `12_24_36` → 12, 24, 36, etc
- `15_30_44_58_72` → 15, 30, 44, 58, etc
- `16_32_48` → 16, 32, 48, etc
- `18_36_54` → 18, 36, 54, etc
- `19_36_52_68` → 19, 36, 52, etc
- `20_32_42_51` → 20, 32, 42, 51, etc
- `england` → English System
- `wales` → Welsh System
- `usa_mls` → USA MLS System
- `no_ban` → No Ban

### `Dflg`（6 个值，定义于 enums.xml）

- `dont_use_date` → Don't Use Date
- `cwc` → Use Date When Club Is Involved In Club World Championship Only
- `dont_use_dec_world_cup` → Don't Use Date For December World Cup Years
- `dont_use_in_tv_match_checks` → Don't Use In TV Match Checks
- `use_next_weekday` → Use Next Weekday
- `dont_check_date_for_clashes` → Don't Check Date For Clashes

### `EDra`（3 个值，定义于 enums.xml）

- `3-Rolling` → 3-Rolling
- `5-Rolling` → 5-Rolling
- `10-Rolling` → 10-Rolling

### `EDti`（7 个值，定义于 enums.xml）

- `No_Autosave` → Off
- `Daily` → Daily
- `Weekly` → Weekly
- `Monthly` → Monthly
- `Yearly` → Yearly
- `5 Years` → 5 Years
- `No_Rolling_Autosave` → Standard Autosave (Saves once a year)

### `EDvb`（2 个值，定义于 format\format.xml）

- `1` → Order
- `0` → Record

### `ETat`（7 个值，定义于 format\rule group\advanced\database test\test.xml）

- `OFF` → No Autosave
- `Daily` → Daily
- `Weekly` → Weekly
- `Monthly` → Monthly
- `Yearly` → Yearly
- `5 Years` → 5 Years
- `No Rolling Autosave` → No Rolling Autosave (Saves once a year)

### `ETnr`（3 个值，定义于 format\rule group\advanced\database test\test.xml）

- `3-Rolling` → 3-Rolling
- `5-Rolling` → 5-Rolling
- `10-Rolling` → 10-Rolling

### `ETtf`（3 个值，定义于 format\rule group\advanced\database test\test.xml）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）

### `ExFt`（5 个值，定义于 enums.xml）

- `1` → C
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `4` → PQ

### `Iagr`（2 个值，定义于 format\database\injury.xml）

- `2` → Any
- `1` → Over 28

### `Icau`（14 个值，定义于 format\database\injury.xml）

- `0` → Invalid
- `1` → Impact With Player
- `2` → Fall Impact
- `4` → Lifting Weights
- `8` → Turning Sharply
- `16` → Sprinting
- `32` → Jumping
- `64` → Wear and Tear
- `128` → Kicking Ball
- `256` → Catching Ball
- `512` → Saving Ball
- `1024` → Tackling
- `2048` → Tackled
- `4096` → Violent Conduct

### `Icms`（3 个值，定义于 format\database\injury.xml）

- `1` → Any
- `2` → Summer
- `3` → Winter

### `Jsow`（4 个值，定义于 format\database\journalist.xml）

- `0` → Sensationalist
- `1` → Factual
- `2` → Bland
- `3` → Flamboyant

### `Lfam`（109 个值，定义于 format\database\language.xml）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `11` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `13` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `17` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `28` → （名称未还原，见 EXE_ENUMS.md）
- `29` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `33` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `37` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `39` → （名称未还原，见 EXE_ENUMS.md）
- `40` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）
- `43` → （名称未还原，见 EXE_ENUMS.md）
- `44` → （名称未还原，见 EXE_ENUMS.md）
- `45` → （名称未还原，见 EXE_ENUMS.md）
- `46` → （名称未还原，见 EXE_ENUMS.md）
- `47` → （名称未还原，见 EXE_ENUMS.md）
- `48` → （名称未还原，见 EXE_ENUMS.md）
- `49` → （名称未还原，见 EXE_ENUMS.md）
- `50` → （名称未还原，见 EXE_ENUMS.md）
- `51` → （名称未还原，见 EXE_ENUMS.md）
- `52` → （名称未还原，见 EXE_ENUMS.md）
- `53` → （名称未还原，见 EXE_ENUMS.md）
- `54` → （名称未还原，见 EXE_ENUMS.md）
- `55` → （名称未还原，见 EXE_ENUMS.md）
- `56` → （名称未还原，见 EXE_ENUMS.md）
- `57` → （名称未还原，见 EXE_ENUMS.md）
- `58` → （名称未还原，见 EXE_ENUMS.md）
- `59` → （名称未还原，见 EXE_ENUMS.md）
- `60` → （名称未还原，见 EXE_ENUMS.md）
- `61` → （名称未还原，见 EXE_ENUMS.md）
- `62` → （名称未还原，见 EXE_ENUMS.md）
- `63` → （名称未还原，见 EXE_ENUMS.md）
- `64` → （名称未还原，见 EXE_ENUMS.md）
- `65` → （名称未还原，见 EXE_ENUMS.md）
- `66` → （名称未还原，见 EXE_ENUMS.md）
- `67` → （名称未还原，见 EXE_ENUMS.md）
- `68` → （名称未还原，见 EXE_ENUMS.md）
- `69` → （名称未还原，见 EXE_ENUMS.md）
- `70` → （名称未还原，见 EXE_ENUMS.md）
- `71` → （名称未还原，见 EXE_ENUMS.md）
- `72` → （名称未还原，见 EXE_ENUMS.md）
- `73` → （名称未还原，见 EXE_ENUMS.md）
- `74` → （名称未还原，见 EXE_ENUMS.md）
- `75` → （名称未还原，见 EXE_ENUMS.md）
- `76` → （名称未还原，见 EXE_ENUMS.md）
- `77` → （名称未还原，见 EXE_ENUMS.md）
- `78` → （名称未还原，见 EXE_ENUMS.md）
- `79` → （名称未还原，见 EXE_ENUMS.md）
- `80` → （名称未还原，见 EXE_ENUMS.md）
- `81` → （名称未还原，见 EXE_ENUMS.md）
- `82` → （名称未还原，见 EXE_ENUMS.md）
- `83` → （名称未还原，见 EXE_ENUMS.md）
- `84` → （名称未还原，见 EXE_ENUMS.md）
- `85` → （名称未还原，见 EXE_ENUMS.md）
- `86` → （名称未还原，见 EXE_ENUMS.md）
- `87` → （名称未还原，见 EXE_ENUMS.md）
- `88` → （名称未还原，见 EXE_ENUMS.md）
- `89` → （名称未还原，见 EXE_ENUMS.md）
- `90` → （名称未还原，见 EXE_ENUMS.md）
- `91` → （名称未还原，见 EXE_ENUMS.md）
- `92` → （名称未还原，见 EXE_ENUMS.md）
- `93` → （名称未还原，见 EXE_ENUMS.md）
- `94` → （名称未还原，见 EXE_ENUMS.md）
- `95` → （名称未还原，见 EXE_ENUMS.md）
- `96` → （名称未还原，见 EXE_ENUMS.md）
- `97` → （名称未还原，见 EXE_ENUMS.md）
- `98` → （名称未还原，见 EXE_ENUMS.md）
- `99` → （名称未还原，见 EXE_ENUMS.md）
- `100` → （名称未还原，见 EXE_ENUMS.md）
- `101` → （名称未还原，见 EXE_ENUMS.md）
- `102` → （名称未还原，见 EXE_ENUMS.md）
- `103` → （名称未还原，见 EXE_ENUMS.md）
- `104` → （名称未还原，见 EXE_ENUMS.md）
- `105` → （名称未还原，见 EXE_ENUMS.md）
- `106` → （名称未还原，见 EXE_ENUMS.md）
- `107` → （名称未还原，见 EXE_ENUMS.md）
- `108` → （名称未还原，见 EXE_ENUMS.md）
- `109` → （名称未还原，见 EXE_ENUMS.md）

### `Lgro`（22 个值，定义于 format\database\language.xml）

- `1` → Albanian[comment: language group type]
- `2` → Armenian[comment: language group type]
- `3` → Atlantic_congo[comment: language group type]
- `4` → Baltic[comment: language group type]
- `5` → Chinese[comment: language group type]
- `6` → Cushitic[comment: language group type]
- `7` → Finno Ugric[comment: language group type]
- `8` → Georgian[comment: language group type]
- `9` → Germanic[comment: language group type]
- `10` → Greek[comment: language group type]
- `11` → Indo Iranian[comment: language group type]
- `12` → Italic[comment: language group type]
- `13` → Japanese[comment: language group type]
- `14` → Kam Tai[comment: language group type]
- `15` → Malayo Polynesian[comment: language group type]
- `16` → Mon Khmer[comment: language group type]
- `17` → Ramu[comment: language group type]
- `18` → Semitic[comment: language group type]
- `19` → Slavic[comment: language group type]
- `20` → Southern[comment: language group type]
- `21` → Tibeto Burman[comment: language group type]
- `22` → Turkic[comment: language group type]

### `Lsub`（24 个值，定义于 format\database\language.xml）

- `1` → Armenian[comment: language subgroup type]
- `2` → Atlantic[comment: language subgroup type]
- `3` → Attic[comment: language subgroup type]
- `4` → Be Tai[comment: language subgroup type]
- `5` → Central[comment: language subgroup type]
- `6` → Chinese[comment: language subgroup type]
- `7` → East[comment: language subgroup type]
- `8` → Finno Permic[comment: language subgroup type]
- `9` → Georgian[comment: language subgroup type]
- `10` → Hungarian[comment: language subgroup type]
- `11` → Indo Aryan[comment: language subgroup type]
- `12` → Iranian[comment: language subgroup type]
- `13` → Japanese[comment: language subgroup type]
- `14` → Korean[comment: language subgroup type]
- `15` → Lolo Burmese[comment: language subgroup type]
- `16` → North[comment: language subgroup type]
- `17` → Romance[comment: language subgroup type]
- `18` → South[comment: language subgroup type]
- `19` → Tamil Kannada[comment: language subgroup type]
- `20` → Tosk[comment: language subgroup type]
- `21` → Viet Muong[comment: language subgroup type]
- `22` → Volta Congo[comment: language subgroup type]
- `23` → West[comment: language subgroup type]
- `24` → Yuat Waibuk[comment: language subgroup type]

### `LxEd`（18 个值，定义于 enums.xml）

- `1_month` → 1 Month
- `2_months` → 2 Months
- `3_months` → 3 Months
- `4_months` → 4 Months
- `5_months` → 5 Months
- `6_months` → 6 Months
- `7_months` → 7 Months
- `8_months` → 8 Months
- `9_months` → 9 Months
- `10_months` → 10 Months
- `11_months` → 11 Months
- `12_months` → 12 Months
- `end_of_season` → End Of Season
- `end_of_next_season` → End Of Next Season
- `all_expiry_dates` → All Dates
- `must_finish_in_season` → Must Finish In Season
- `1_match` → 1 Match
- `until_next_transfer_window` → Until Next Transfer Window

### `LxTs`（14 个值，定义于 enums.xml）

- `1_month` → 1 Month
- `2_months` → 2 Months
- `3_months` → 3 Months
- `4_months` → 4 Months
- `5_months` → 5 Months
- `6_months` → 6 Months
- `7_months` → 7 Months
- `8_months` → 8 Months
- `9_months` → 9 Months
- `10_months` → 10 Months
- `11_months` → 11 Months
- `12_months` → 12 Months
- `end_of_season` → End Of Season
- `end_of_next_season` → End Of Next Season

### `MMSQ`（10 个值，定义于 enums.xml）

- `under_24_players_in_match_squad` → U24 Players In Match Squad
- `under_23_players_in_match_squad` → U23 Players In Match Squad
- `under_22_players_in_match_squad` → U22 Players In Match Squad
- `under_21_players_in_match_squad` → U21 Players In Match Squad
- `under_20_players_in_match_squad` → U20 Players In Match Squad
- `under_19_players_in_match_squad` → U19 Players In Match Squad
- `under_18_players_in_match_squad` → U18 Players In Match Squad
- `under_22_national_players_in_match_squad` → U22 National Players In Match Squad
- `under_21_national_players_in_match_squad` → U21 National Players In Match Squad
- `under_20_national_players_in_match_squad` → U20 National Players In Match Squad

### `Mper`（15 个值，定义于 format\database\media source.xml）

- `1` → Anytime
- `2` → Weekday Morning
- `3` → Sunday
- `4` → Weekly
- `5` → Monthly
- `6` → Bi Monthly
- `7` → Quarterly
- `8` → Yearly
- `9` → Weekday Evening
- `10` → Monday
- `11` → Tuesday
- `12` → Wednesday
- `13` → Thursday
- `14` → Friday
- `15` → Saturday

### `Mscp`（7 个值，定义于 format\database\media source.xml）

- `1` → Club
- `2` → Local
- `3` → Regional
- `4` → National
- `5` → Continental
- `6` → Worldwide
- `7` → Competition

### `Msty`（7 个值，定义于 format\database\media source.xml）

- `0` → Not Set
- `1` → Tabloid
- `2` → Broadsheet
- `3` → Formal
- `4` → Casual
- `5` → Popular
- `6` → Analytical

### `Mtyp`（12 个值，定义于 format\database\media source.xml）

- `0` → Not Set
- `1` → Newspaper
- `2` → Magazine
- `3` → Fanzine
- `4` → Radio
- `5` → TV
- `6` → Website
- `7` → Bookmaker
- `8` → Injury Sponsor
- `9` → Kit Sponsor
- `10` → Social Media
- `11` → Podcast

### `Ngct`（2 个值，定义于 format\database\nation.xml）

- `1` → Continuous
- `2` → Accumulative

### `Ngim`（5 个值，定义于 format\database\nation.xml）

- `0` → Not Set
- `1` → Very Important
- `2` → Important
- `3` → Fairly Unimportant
- `4` → Unimportant

### `Npcs`（10 个值，定义于 format\database\non player.xml）

- `0` → Not Set
- `1` → General
- `2` → Goalkeeping
- `3` → Fitness
- `4` → Attacking
- `5` → Defending
- `6` → Technical
- `7` → Technical
- `8` → Mental
- `9` → Set Pieces

### `Nsod`（4 个值，定义于 format\database\nation.xml）

- `0` → Not Set
- `1` → Developed State
- `2` → Developing State
- `3` → Lower Developed State

### `PLAT`（4 个值，定义于 format\database\person.xml）

- `0` → Winner
- `1` → Reach Stage
- `3` → Promotion
- `6` → Avoid Relegation

### `PLfl`（2 个值，定义于 format\database\person.xml）

- `512` → （名称未还原，见 EXE_ENUMS.md）
- `1024` → （名称未还原，见 EXE_ENUMS.md）

### `PLgn`（2 个值，定义于 format\database\club.xml）

- `male` → Male
- `female` → Female

### `PNty`（3 个值，定义于 format\extractor\extractor.xml）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）

### `PPAR`（19 个值，定义于 format\database\player.xml）

- `-10` → （名称未还原，见 EXE_ENUMS.md）
- `-95` → （名称未还原，见 EXE_ENUMS.md）
- `-9` → （名称未还原，见 EXE_ENUMS.md）
- `-85` → （名称未还原，见 EXE_ENUMS.md）
- `-8` → （名称未还原，见 EXE_ENUMS.md）
- `-75` → （名称未还原，见 EXE_ENUMS.md）
- `-7` → （名称未还原，见 EXE_ENUMS.md）
- `-65` → （名称未还原，见 EXE_ENUMS.md）
- `-6` → （名称未还原，见 EXE_ENUMS.md）
- `-55` → （名称未还原，见 EXE_ENUMS.md）
- `-5` → （名称未还原，见 EXE_ENUMS.md）
- `-45` → （名称未还原，见 EXE_ENUMS.md）
- `-4` → （名称未还原，见 EXE_ENUMS.md）
- `-35` → （名称未还原，见 EXE_ENUMS.md）
- `-3` → （名称未还原，见 EXE_ENUMS.md）
- `-25` → （名称未还原，见 EXE_ENUMS.md）
- `-2` → （名称未还原，见 EXE_ENUMS.md）
- `-15` → （名称未还原，见 EXE_ENUMS.md）
- `-1` → （名称未还原，见 EXE_ENUMS.md）

### `PPty`（2 个值，定义于 format\database\person.xml）

- `1` → Transfer
- `3` → Loan

### `PUnI`（57 个值，定义于 format\database\club.xml）

- `100` → Providing Financial Resources
- `101` → Public Spokesperson
- `102` → Building the Club's Vision
- `110` → Handling Scouting Meetings
- `111` → Providing Scout Feedback
- `112` → Assigning Scouts
- `113` → Providing Scouting Opposition Reports
- `114` → Providing Own Team Analysis Reports
- `115` → Providing Opposition Analysis Reports
- `122` → Hiring and Firing the Director Of Football
- `123` → Renewing the Director Of Football's Contract
- `124` → Hiring and Firing the Technical Director
- `125` → Renewing the Technical Director's Contract
- `128` → Hiring and Firing the Loan Manager
- `129` → Renewing the Loan Manager's Contract
- `130` → Hiring and Firing the Head of Youth Development
- `131` → Renewing the Head of Youth Development's Contract
- `134` → Hiring and Firing the Chief Scout
- `135` → Renewing the Chief Scout's Contract
- `138` → Hiring and Firing the Manager
- `139` → Renewing the Manager's Contract
- `140` → Managing Coaching Staff
- `141` → Renewing Coaching Staff Contracts
- `142` → Managing Medical Staff
- `143` → Renewing Medical Staff Contracts
- `144` → Managing Scouting Staff
- `145` → Renewing Scouting Staff Contracts
- `150` → Initiating Player Signings
- `151` → Negotiating Player Signings
- `152` → Finalising Player Signings
- `153` → Initiating Player Sales
- `154` → Negotiating Player Sales
- `155` → Finalising Player Sales
- `156` → Player Contract Discussions
- `157` → Providing Loan Feedback
- `158` → Finding Development Loans for Young Players
- `160` → Leads General Training
- `161` → Leads Individual Training
- `162` → Provides Player Reports
- `163` → Provides Youth Development Information
- `164` → Provides Reports on Staff
- `165` → Decide which staff should undertake courses
- `170` → Handles Team Selection
- `171` → Leads Friendly Matches
- `172` → Provides Team Selection Advice
- `173` → Leads Tactical Briefings
- `174` → Handles Touchline Instructions
- `175` → Provides Opposition Instructions
- `176` → Leads Team Talks
- `180` → Attends Press Conferences
- `181` → Attends New Signing Press Conferences
- `182` → Attends Tunnel Interviews
- `183` → Attends Domestic Cup Press Conferences
- `184` → Attends Continental Press Conferences
- `185` → Provides Commercial News
- `186` → Provides Facilities News
- `187` → Provides Financial News

### `PUnT`（17 个值，定义于 format\database\club.xml）

- `38` → All
- `0` → First Team
- `1` → Reserves
- `9` → U23 Team
- `33` → U22 Team
- `10` → U21 Team
- `18` → U20 Team
- `11` → U19 Team
- `36` → U19 B Team
- `12` → U18 Team
- `37` → U18 B Team
- `3` → B Team
- `13` → C Team
- `39` → All Youth Teams
- `40` → Highest Youth Team
- `41` → Lowest Youth Team
- `42` → All Non-First Teams

### `Pces`（14 个值，定义于 format\database\person.xml）

- `1` → Full Time
- `0` → Part Time
- `2` → Amateur
- `3` → Youth
- `4` → Non-Contract
- `5` → Future Professional
- `7` → Generation Adidas (USA)
- `8` → Senior Minimum Salary (USA)
- `9` → Reserve (USA)
- `11` → Designated Player (USA)
- `13` → Designated Player
- `16` → Guest Player (Australia)
- `18` → Mature Age Rookie Player (Australia)
- `19` → Scholarship Player (Australia)

### `Pfq0`（5 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → None
- `2` → Rivals Games
- `3` → Big Games
- `4` → All Games

### `Pfq1`（5 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → None
- `2` → Rivals Games
- `3` → Big Games
- `4` → All Games

### `Pfq2`（5 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → None
- `2` → Rivals Games
- `3` → Big Games
- `4` → All Games

### `Pfq3`（5 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → None
- `2` → Rivals Games
- `3` → Big Games
- `4` → All Games

### `Pfq4`（5 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → None
- `2` → Rivals Games
- `3` → Big Games
- `4` → All Games

### `Pfq5`（5 个值，定义于 format\database\comp.xml）

- `0` → Not set
- `1` → None
- `2` → Rivals Games
- `3` → Big Games
- `4` → All Games

### `Phcl`（19 个值，定义于 format\database\person.xml）

- `0` → Unknown
- `1` → Blond(e) [%number#1]
- `7` → Blond(e) [%number#1]
- `8` → Blond(e) [%number#1]
- `2` → Light Brown [%number#1]
- `9` → Light Brown [%number#1]
- `10` → Light Brown [%number#1]
- `3` → Dark Brown [%number#1]
- `11` → Dark Brown [%number#1]
- `12` → Dark Brown [%number#1]
- `4` → Red [%number#1]
- `13` → Red [%number#1]
- `14` → Red [%number#1]
- `5` → Black [%number#1]
- `15` → Black [%number#1]
- `16` → Black [%number#1]
- `6` → Grey [%number#1]
- `17` → Grey [%number#1]
- `18` → Grey [%number#1]

### `Phln`（6 个值，定义于 format\database\person.xml）

- `5` → Unknown
- `4` → Bald
- `0` → Fuzz
- `1` → Short
- `2` → Medium
- `3` → Long

### `Pife`（2 个值，定义于 format\database\person.xml）

- `false` → Male
- `true` → Female

### `Plcp`（8 个值，定义于 format\database\player.xml）

- `0` → Not Set
- `1` → Right
- `2` → Left
- `3` → Right Or Central When Three
- `4` → Left Or Central When Three
- `5` → Central When Three
- `6` → Right Of Two Or Right/Central When Three
- `7` → Left Of Two Or Left/Central When Three

### `PnrI`（12 个值，定义于 format\database\person.xml）

- `0` → No info
- `85` → Born In Nation
- `84` → Relative Born In Nation
- `83` → Declared For Nation
- `80` → Eligible For Nation
- `86` → Not Eligible For Nation
- `81` → Has Played For Nation
- `87` → Gained Citizenship Through Relative
- `88` → Gained Citizenship But Not Eligible For Nation Yet
- `82` → Gained Citizenship But Treated As Foreign
- `89` → Gained Citizenship And Declared For Nation
- `90` → Gained Citizenship Through Relative But Not Eligible For Nation Yet

### `Pnts`（2 个值，定义于 format\database\player.xml）

- `1` → Completed
- `2` → Ineligible

### `Posi`（15 个值，定义于 input/editor.exe builder function 0x1400312c0 (property Posi set at 0x1400315f8)）

- `0` → None
- `1` → GK
- `4` → D
- `8` → WB
- `16` → DM
- `32` → M
- `64` → AM
- `128` → ST
- `256` → L
- `512` → R
- `1024` → C
- `2048` → （名称未还原，见 EXE_ENUMS.md）
- `4096` → （名称未还原，见 EXE_ENUMS.md）
- `8192` → （名称未还原，见 EXE_ENUMS.md）
- `16384` → （名称未还原，见 EXE_ENUMS.md）

### `Pskt`（21 个值，定义于 format\database\person.xml）

- `-1` → Unknown
- `0` → Skin Tone 1
- `1` → Skin Tone 2
- `2` → Skin Tone 3
- `3` → Skin Tone 4
- `4` → Skin Tone 5
- `5` → Skin Tone 6
- `6` → Skin Tone 7
- `7` → Skin Tone 8
- `8` → Skin Tone 9
- `9` → Skin Tone 10
- `10` → Skin Tone 11
- `11` → Skin Tone 12
- `12` → Skin Tone 13
- `13` → Skin Tone 14
- `14` → Skin Tone 15
- `15` → Skin Tone 16
- `16` → Skin Tone 17
- `17` → Skin Tone 18
- `18` → Skin Tone 19
- `19` → Skin Tone 20

### `Rsty`（18 个值，定义于 enums.xml）

- `16` → 2 Team
- `17` → 3 Team
- `14` → Amateur Team
- `3` → B Team
- `13` → C Team
- `15` → II Team
- `1` → Reserve Team
- `9` → U23 Team
- `10` → U21 Team
- `18` → U20 Team
- `11` → U19 Team
- `36` → U19 B Team
- `12` → U18 Team
- `37` → U18 B Team
- `30` → Dutch 'Jung' Team
- `21` → Youth U21 Team
- `100` → No Reserve Team
- `101` → No Youth Team

### `SPDm`（4 个值，定义于 format\database\non player.xml）

- `zonal` → Zonal
- `balanced` → Balanced
- `tight` → Tight
- `not_set` → Not Set

### `SPaf`（4 个值，定义于 format\database\non player.xml）

- `near_post` → Near Post
- `central` → Central
- `far_post` → Far Post
- `not_set` → Not Set

### `SPan`（4 个值，定义于 format\database\non player.xml）

- `defend_transition` → Defend Transition
- `balanced` → Balanced
- `attack_the_box` → Attack the Box
- `not_set` → Not Set

### `SPdn`（4 个值，定义于 format\database\non player.xml）

- `defend_the_box` → Defend the Box
- `balanced` → Balanced
- `counter_attack` → Counter Attack
- `not_set` → Not Set

### `SPdt`（3 个值，定义于 format\database\non player.xml）

- `inswinging` → Inswinging
- `outswinging` → Outswinging
- `not_set` → Not Set

### `SPpd`（4 个值，定义于 format\database\non player.xml）

- `neither_post` → Neither Post
- `near_post` → Near Post
- `both_posts` → Both Posts
- `not_set` → Not Set

### `SSEL`（4 个值，定义于 enums.xml）

- `None` → Players Always Eligible
- `None` → Players Ineligible
- `None` → Players Cup-Tied
- `None` → Temporary Restrictions

### `Scns`（5 个值，定义于 format\database\club.xml）

- `1` → Very Good
- `2` → Good
- `3` → Average
- `4` → Poor
- `5` → Very Poor

### `Sdtr`（3 个值，定义于 format\database\stadium.xml）

- `1` → Slow
- `2` → Medium
- `3` → Fast

### `SeMd`（12 个值，定义于 enums.xml）

- `same_seeding` → All teams get the same seeding
- `incremental_seeding` → Teams get incremental seeding values starting from the seeding value
- `decremental_seeding` → Teams get decremental seeding values starting from the seeding value
- `using_position_in_stage` → Use position in previous stage
- `using_position_from_other_stage` → Use position from specified stage
- `using_position_in_stage_check_equal_points` → Use position in previous stage (same seeds for same points)
- `get_seedings_from_stage` → Get seedings from previous stage
- `using_points_in_stage` → Use points in previous stage
- `using_points_from_other_stage` → Use points from specified stage
- `using_division` → Use division
- `using_position_in_overall_array` → Use position in overall teams list (starting from 0)
- `random` → Randomise from 0 to Max Seeding

### `SeMe`（11 个值，定义于 enums.xml）

- `same_seeding` → All teams get the same seeding
- `incremental_seeding` → Teams get incremental seeding values starting from the seeding value
- `decremental_seeding` → Teams get decremental seeding values starting from the seeding value
- `using_position_in_stage` → Use position in previous stage
- `using_position_from_other_stage` → Use position from specified stage
- `using_position_in_stage_check_equal_points` → Use position in previous stage (same seeds for same points)
- `using_points_in_stage` → Use points in previous stage
- `using_points_from_other_stage` → Use points from specified stage
- `using_division` → Use division
- `using_position_in_overall_array` → Use position in overall teams list (starting from 0)
- `random` → Randomise from 0 to Max Seeding

### `Senv`（5 个值，定义于 format\database\stadium.xml）

- `0` → Not Set
- `1` → Basic
- `2` → Standard
- `3` → High End
- `4` → State Of The Art

### `Soty`（5 个值，定义于 format\database\stadium.xml）

- `1` → Club
- `2` → Council
- `3` → Private
- `4` → Chairperson
- `5` → Fans

### `Spty`（8 个值，定义于 format\database\stadium.xml）

- `1` → Grass
- `2` → Synthetic (New Type - Soft)
- `3` → Synthetic (Old Type - Hard)
- `4` → Gravel/Clay/Sand
- `5` → Gravel
- `6` → Clay
- `7` → Sand
- `8` → Grass/Synthetic Mix

### `SrSt`（15 个值，定义于 enums.xml）

- `desc_reputation` → Reputation (descending)
- `asc_last_position` → Last Position (ascending)
- `asc_other_last_position` → Last Position In Other Division (ascending)
- `last_position_promoted_teams_ahead_of_relegated_teams` → Last Position (promoted teams ahead of relegated teams)
- `desc_division_reputation` → Division Reputation (descending)
- `desc_last_division_reputation` → Last Division Reputation (descending)
- `asc_fifa_ranking` → World Ranking (ascending)
- `desc_uefa_coefficient` → European Club Coefficient (descending)
- `random` → Random
- `desc_longitude` → Longitude (descending)
- `desc_latitude` → Latitude (descending)
- `league_stage_stats` → League Stage Stats
- `league_stage_stats_average` → League Stage Stats Averaged
- `asc_seeding` → Seeding (ascending)
- `desc_seeding` → Seeding (descending)

### `Sste`（5 个值，定义于 format\database\stadium.xml）

- `1` → Very Good
- `2` → Good
- `3` → Average
- `4` → Poor
- `5` → Very Poor

### `StFl`（25 个值，定义于 format\rule group\advanced\database test\comp test.xml）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `64` → （名称未还原，见 EXE_ENUMS.md）
- `128` → （名称未还原，见 EXE_ENUMS.md）
- `256` → （名称未还原，见 EXE_ENUMS.md）
- `512` → （名称未还原，见 EXE_ENUMS.md）
- `1024` → （名称未还原，见 EXE_ENUMS.md）
- `2048` → （名称未还原，见 EXE_ENUMS.md）
- `4096` → （名称未还原，见 EXE_ENUMS.md）
- `8192` → （名称未还原，见 EXE_ENUMS.md）
- `16384` → （名称未还原，见 EXE_ENUMS.md）
- `32768` → （名称未还原，见 EXE_ENUMS.md）
- `65536` → （名称未还原，见 EXE_ENUMS.md）
- `131072` → （名称未还原，见 EXE_ENUMS.md）
- `262144` → （名称未还原，见 EXE_ENUMS.md）
- `524288` → （名称未还原，见 EXE_ENUMS.md）
- `1048576` → （名称未还原，见 EXE_ENUMS.md）
- `2097152` → （名称未还原，见 EXE_ENUMS.md）
- `4194304` → （名称未还原，见 EXE_ENUMS.md）
- `8388608` → （名称未还原，见 EXE_ENUMS.md）
- `16777216` → （名称未还原，见 EXE_ENUMS.md）

### `StTy`（37 个值，定义于 enums.xml）

- `get_division_teams` → Get All Teams From Division
- `get_best_division_teams` → Get Best Teams From Division
- `get_random_division_teams` → Get Random Teams From Division
- `get_reserve_teams` → Get Reserve/B Teams From Division
- `get_best_teams_in_competition` → Get Best Teams In Competition
- `get_qualified_teams` → Get Qualified Teams From Stage
- `get_qualified_teams_for_comp` → Get Qualified Teams For Comp
- `get_registered_teams` → Get Registered Teams For This Comp and Year
- `get_inactive_lower_division_playoff_teams` → Get Promotion Playoff Teams From Lower Division If Inactive
- `get_league_stage_teams` → Get League Stage Teams
- `get_final_position_league_stage_teams` → Get League Stage Teams (In Final Positions)
- `get_cup_round_teams` → Get Cup Round Teams
- `get_relegated_league_stage_teams` → Get Relegated League Stage Teams
- `get_specific_team` → Get Specific Team
- `get_last_winner` → Get Last Winner Of Competition
- `get_last_winner_from_this_season_only` → Get Last Winner Of Competition (This Season Only)
- `get_last_runnerup` → Get Last Runners-Up Of Competition
- `get_last_third_placed` → Get Last Third Placed Of Competition
- `get_lowest_seeded_qualified_teams` → Lowest Seeded Qualified Teams
- `get_qualified_teams_from_end` → Lowest Qualified Teams From End Of List
- `get_best_national_teams` → Get Best National Teams
- `get_random_national_teams` → Get Random National Teams
- `get_best_youth_setup_teams` → Get Best Youth Setup Teams
- `get_best_eppp_teams` → Get Best EPPP Teams
- `get_best_eppp_teams_boosting_human_controlled` → Get Best EPPP Teams (With Human Team Boost)
- `get_versus_teams` → Get Versus Teams
- `get_best_reserve_teams` → Get Best Reserve Teams (Use Reserve League)
- `get_best_reserve_cup_teams` → Get Best Reserve Teams (Use Reserve Cup)
- `get_teams_from_pool` → Get Teams From Team Pool
- `get_random_teams_from_pool` → Get Random Teams From Team Pool
- `get_host_nation_team` → Get Host Nation Team
- `get_opposition_for_all_star_team` → Get Opposition For All-Star Team
- `get_continental_cup_qualifiers` → Get Continental Cup Qualifiers
- `get_best_local_region_teams` → Get Best Local Region Teams
- `get_teams_that_can_achieve_ranking_level` → Get Teams That Can Achieve Ranking Level
- `get_stage_teams` → Get Teams From Stage
- `add_null_team` → Add Space For Team

### `Styp`（4 个值，定义于 format\database\club.xml）

- `1` → Stadium Move
- `3` → Training Ground Move
- `4` → Youth Ground Move
- `5` → Reserve Stadium Move

### `TRdb`（20 个值，定义于 format\extractor\extractor.xml）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `47` → （名称未还原，见 EXE_ENUMS.md）
- `56` → （名称未还原，见 EXE_ENUMS.md）

### `VARH`（6 个值，定义于 enums.xml）

- `1` → Referee Review
- `2` → Remote Review
- `3` → Referee And/Or Remote Review
- `4` → Unknown VAR Type
- `5` → No VAR
- `100` → Uses Goal-line Technology

### `VART`（5 个值，定义于 enums.xml）

- `1` → Referee Review
- `2` → Remote Review
- `3` → Referee And/Or Remote Review
- `4` → Unknown VAR Type
- `5` → No VAR

### `actual_comp_flags`（18 个值，定义于 format\rule group\advanced\comp.xml）

- `can_play_on_xmas` → Can Play On Xmas Day
- `show_cont_cup_seedings` → Show Continental Cup Seedings
- `show_coefficients` → Show Coefficients
- `dont_use_home_match_days` → Don't Use Home Match Days
- `uses_team_division_fixture_rules` → Uses Team Division Fixture Rules
- `show_qualifiers` → Show Qualifiers
- `is_preseason_comp` → Is Pre-Season Cup
- `can_play_on_xmas_eve` → Can Play On Xmas Eve
- `friendly_comp_cant_be_cancelled` → Friendly Competition Can't Be Cancelled
- `record_friendly_history` → Friendly Competition Stores Histories
- `dont_mention_winner_and_runnerup` → Don't Use Winner + Runner-Up In News
- `use_cup_for_double` → Use Cup For the 'Double'
- `dont_cut_fixture_block_early` → Don't Cut Fixture Block Early For Eliminated Teams
- `create_fixture_block_for_comp` → Create Fixture Block For Competition
- `reserve_teams_cant_opt_out` → Reserve/Youth Teams Can't Opt Out Of Reserve League
- `can_play_during_holiday` → Can Be Played During Club Holiday
- `uses_based_nation_clubs_only` → Uses Clubs Based In Nation Only
- `dont_arrange_ai_friendlies` → Don't Arrange AI Friendlies

### `affl`（4 个值，定义于 format\database\nation.xml）

- `1` → Never
- `2` → Rarely
- `3` → Sometimes
- `4` → Often

### `afms`（38 个值，定义于 input/editor.exe formation builder VA 0x141cf6580 (list_type 2; cmp ebp,0x61666d73 @0x141cf65b3)）

- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `11` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `28` → （名称未还原，见 EXE_ENUMS.md）
- `29` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `33` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `39` → （名称未还原，见 EXE_ENUMS.md）
- `40` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）

### `ahlp`（7 个值，定义于 enums.xml）

- `None` → World
- `None` → Africa
- `None` → Asia
- `None` → Europe
- `None` → North America
- `None` → South America
- `None` → Miscellaneous

### `apply_to_savegame`（8 个值，定义于 format\rule group\advanced\advanced rules.xml）

- `replace_rules_with_same_filename` → （名称未还原，见 EXE_ENUMS.md）
- `replace_rules_with_same_filename_and_update_current_year_rules` → （名称未还原，见 EXE_ENUMS.md）
- `replace_rules_with_same_filename_and_update_current_year_rules_if_comp_finished` → （名称未还原，见 EXE_ENUMS.md）
- `replace_rules_with_same_filename_and_update_current_year_rules_if_comp_finished_or_has_no_stages` → （名称未还原，见 EXE_ENUMS.md）
- `merge_rules_with_same_filename` → （名称未还原，见 EXE_ENUMS.md）
- `merge_rules_with_same_filename_and_update_current_year_rules` → （名称未还原，见 EXE_ENUMS.md）
- `clear_old_rules` → （名称未还原，见 EXE_ENUMS.md）
- `delete_rules_with_same_filename` → （名称未还原，见 EXE_ENUMS.md）

### `away_last_cup_tie_team_index`（2 个值，定义于 format\rule group\advanced\cup round.xml）

- `winner` → Winning Team
- `loser` → Losing Team

### `b_club_types`（3 个值，定义于 format\rule group\advanced\reserves.xml）

- `create_b_clubs` → B Clubs
- `create_II_clubs` → II Clubs
- `create_2_clubs` → 2 Clubs

### `ban_duration`（4 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `ongoing` → Ongoing until next calculation is below specified limit
- `ongoing_monthly` → Ongoing until next monthly calculation is below specified limit
- `1_season` → 1 season
- `2_seasons` → 2 seasons

### `bnsc`（6 个值，定义于 enums.xml）

- `all_comps_in_nation` → All Competitions In Nation
- `leagues` → Domestic Leagues
- `cups` → Domestic Cups
- `one_competition` → Single Competition
- `global` → Global
- `all_comps_which_use_these_disc_rules` → All Competitions With This Discipline Rules

### `bost`（3 个值，定义于 format\database\team kit.xml）

- `0` → Same As Front
- `1` → Square For Number
- `2` → Plain

### `btvt`（4 个值，定义于 enums.xml）

- `shared` → Shared Around
- `big` → Big Matches
- `minor` → Minor Matches
- `big_away_team_attendance` → Big Away Team Attendance Matches

### `bwpt`（4 个值，定义于 enums.xml）

- `%_of_int_apps_in_last_16` → Percentage Of Int. Appearances In Last 16 Matches
- `weekly_wage` → Weekly Wage
- `potential_ability` → Potential Ability
- `%_first_team_apps` → Percentage Of First Team Games Played In

### `cate`（6 个值，定义于 format\database\club.xml）

- `0` → All
- `1` → Main Stages
- `2` → Later Stages
- `3` → Prelim Stages
- `4` → Final
- `5` → Clashing Match

### `cbrl`（4 个值，定义于 format\database\contract.xml）

- `0` → Winner
- `1` → Reach Stage
- `3` → Promotion
- `6` → Avoid Relegation

### `cdbt`（39 个值，定义于 enums.xml）

- `0` → Domestic Top Division
- `1` → Domestic Division
- `2` → Domestic Main Cup
- `3` → Domestic League Cup
- `4` → Domestic Cup
- `5` → Super Cup
- `8` → Reserve Division
- `33` → U23 Division
- `34` → U22 Division
- `35` → U21 Division
- `36` → U20 Division
- `37` → U19 Division
- `38` → U18 Division
- `23` → Reserve Cup
- `39` → Youth Cup
- `6` → International Finals
- `7` → International Qualifiers
- `10` → Main Continental International Finals
- `11` → Main Continental International Qualifiers
- `12` → Club Finals
- `14` → Domestic Other Division
- `19` → U23 International Finals
- `31` → U22 International Finals
- `15` → U21 International Finals
- `25` → U20 International Finals
- `17` → U19 International Finals
- `20` → U23 International Qualifiers
- `32` → U22 International Qualifiers
- `16` → U21 International Qualifiers
- `27` → U20 International Qualifiers
- `18` → U19 International Qualifiers
- `21` → Club Champions Cup
- `22` → Cup Winners Cup
- `26` → All Stars Cup
- `9` → Club Friendly
- `13` → Friendly
- `24` → International Friendly
- `28` → Inactive Competition
- `29` → Inactive Other Division

### `cdes`（3 个值，定义于 enums.xml）

- `small` → Small Environment
- `medium` → Medium Environment
- `large` → Large Environment

### `cdss`（48 个值，定义于 enums.xml）

- `senior_internationals` → Senior Internationals
- `discovery_players_in_squad` → Discovery Players In Squad
- `non_eec_players_in_squad` → Non-EU Players In Squad
- `all_foreign_players_in_squad` → Foreign Players In Squad
- `all_foreign_players_except_asian_in_squad` → Foreign Players Except Asian In Squad
- `all_foreign_players_except_southeast_asian_in_squad` → Foreign Players Except South-East Asian In Squad
- `loan_same_nation_players_in_squad` → Loans Of Players From Same Nation In Squad
- `loan_foreign_nation_players_in_squad` → Loans Of Foreign Players In Squad
- `homegrown_players_from_club_or_nation` → Homegrown Players From Club or Nation (3 Years Between 0 and 21)
- `homegrown_players_15_21_from_club_or_nation` → Homegrown Players From Club or Nation (3 Years Between 15 and 21)
- `homegrown_players_0_21_from_club` → Homegrown Players From Club (3 Years Between 0 and 21)
- `homegrown_players_0_21_from_nation` → Homegrown Players From Nation (3 Years Between 0 and 21)
- `homegrown_players_15_21_from_club` → Homegrown Players From Club (3 Years Between 15 and 21)
- `homegrown_players_15_21_from_nation` → Homegrown Players From Nation (3 Years Between 15 and 21)
- `homegrown_players_15_21_ignore_loans_from_club_in_squad` → Homegrown Players From Club (3 Years Between 15 and 21) - Ignore Loans
- `homegrown_players_0_21_ignore_loans_from_club_in_squad` → Homegrown Players From Club (3 Years Between 0 and 21) - Ignore Loans
- `homegrown_players_0_19_from_nation_4_years` → Homegrown Players From Nation ([%number#1] Years Between [%number#2] and [%number#3])
- `all_foreign_gks_in_squad` → Foreign Goalkeepers In Squad
- `under_24_players_in_squad` → U24 Players In Squad
- `under_23_players_in_squad` → U23 Players In Squad
- `under_22_players_in_squad` → U22 Players In Squad
- `under_21_players_in_squad` → U21 Players In Squad
- `under_20_players_in_squad` → U20 Players In Squad
- `under_19_players_in_squad` → U19 Players In Squad
- `over_24_players_in_squad` → O24 Players In Squad
- `over_23_players_in_squad` → O23 Players In Squad
- `over_22_players_in_squad` → O22 Players In Squad
- `over_21_players_in_squad` → O21 Players In Squad
- `over_20_players_in_squad` → O20 Players In Squad
- `over_19_players_in_squad` → O19 Players In Squad
- `over_18_players_in_squad` → Over-18 Players In Squad
- `under_22_national_players_in_squad` → U[%number#1] National Players In Squad
- `under_23_national_players_in_squad` → U23 National Players In Squad
- `under_30_national_players_in_squad` → U30 National Players In Squad
- `under_21_national_players_in_squad` → U21 National Players In Squad
- `under_21_national_players_including_hk_macau_taipei_in_season` → U21 National Players In Squad including Hong Kong(China PR), Macao (China PR) or Chinese Taipei(China PR)
- `same_nation_players_in_squad` → Same Nation Players In Squad
- `chinese_players_in_squad` → Chinese Players In Squad
- `all_foreign_players_except_chinese_in_squad` → Foreign Players Except Chinese In Squad
- `20_years_old_players_in_squad` → Players Aged 20 In Squad
- `hong_kong_players_in_squad` → Hong Kong (China PR) Players In Squad
- `goalkeepers_in_squad` → Goalkeepers In Squad
- `outfield_players_in_squad` → Outfield Players In Squad
- `non_homegrown_players_in_squad` → Non Homegrown Players In Squad
- `over_23_players_or_over_25_gks_in_squad` → O23 Players/O25 Goalkeepers In Squad
- `mls_designated_players_in_squad` → MLS Designated Players
- `aus_marquee_players_in_squad` → Designated Players
- `players_on_youth_contract_in_squad` → Youth Contract Players In Squad

### `cfpr`（7 个值，定义于 enums.xml）

- `1` → Player
- `2` → Manager
- `3` → Backroom Staff
- `4` → Chairperson
- `5` → Player And Manager
- `6` → Owner
- `7` → Club Staff

### `check_clashes`（8 个值，定义于 format\rule group\advanced\league schedule.xml）

- `none` → None
- `all` → All
- `domestic_and_continental_cups` → All Except Internationals
- `domestic_and_international` → All Except Continental Cups
- `domestic` → Domestic Comps Only
- `all_and_seven_days_before_international` → All + 7 Days Before International
- `internationals_only` → Internationals Only
- `internationals_competitive_games_only` → Competitive Internationals Only

### `clfr`（7 个值，定义于 format\database\club.xml）

- `0` → Yes
- `1` → Missing Club
- `2` → Extinct Club
- `3` → Cannot Use Financial Help Option With Non B-Club Link
- `4` → Cannot Use Same Board Option With Non B-Club Link
- `5` → No Reasons Found For Affiliation
- `6` → Club In The Same Division

### `club_type`（4 个值，定义于 format\rule group\loan rules.xml）

- `any_club` → Any Club
- `club_from_same_nation` → Domestic Based Club
- `club_from_foreign_nation` → Foreign-Based Club
- `club_from_same_division` → Same Division Club

### `cmty`（51 个值，定义于 enums.xml）

- `division` → Domestic Division
- `main_cup` → Domestic Main Cup
- `league_cup` → Domestic League Cup
- `cup` → Cup
- `super_cup` → Super Cup
- `international_finals` → International Finals
- `international_qualifiers` → International Qualifiers
- `main_continental_international_finals` → Main Continental International Finals
- `main_continental_international_qualifiers` → Main Continental International Qualifiers
- `club_finals` → Club Finals
- `other_division` → Domestic Other Division
- `u23_international_finals` → U23 International Finals
- `u22_international_finals` → U22 International Finals
- `u21_international_finals` → U21 International Finals
- `u20_international_finals` → U20 International Finals
- `u19_international_finals` → U19 International Finals
- `u23_international_qualifiers` → U23 International Qualifiers
- `u22_international_qualifiers` → U22 International Qualifiers
- `u21_international_qualifiers` → U21 International Qualifiers
- `u20_international_qualifiers` → U20 International Qualifiers
- `u19_international_qualifiers` → U19 International Qualifiers
- `u18_international_qualifiers` → U18 International Qualifiers
- `club_champions_cup` → Club Champions Cup
- `cup_winners_cup` → Cup Winners Cup
- `all_stars_cup` → All Stars Cup
- `reserve_division` → Reserve Division
- `u23_division` → U23 Division
- `u22_division` → U22 Division
- `u21_division` → U21 Division
- `u20_division` → U20 Division
- `u19_division` → U19 Division
- `u18_division` → U18 Division
- `reserve_cup` → Reserve Cup
- `u23_cup` → U23 Cup
- `u22_cup` → U22 Cup
- `u21_cup` → U21 Cup
- `u20_cup` → U20 Cup
- `u19_cup` → U19 Cup
- `u18_cup` → U18 Cup
- `rivalry_cup` → Rivalry Cup
- `other_international_comp` → Other International
- `other_international_finals` → Other International (Finals)
- `friendly_comp` → Friendly Comp
- `international_friendly` → International Friendly
- `international_friendly_finals` → International Friendly Finals
- `u18_club_finals` → U18 Club Finals
- `u19_club_finals` → U19 Club Finals
- `u20_club_finals` → U20 Club Finals
- `u21_club_finals` → U21 Club Finals
- `u22_club_finals` → U22 Club Finals
- `u23_club_finals` → U23 Club Finals

### `cnst`（6 个值，定义于 enums.xml）

- `1` → Full Time
- `0` → Part Time
- `2` → Amateur
- `4` → Non-Contract
- `3` → Youth
- `6` → -

### `compare_type`（2 个值，定义于 format\rule group\advanced\league.xml）

- `more_than` → More Than
- `less_than` → Less Than

### `competition`（4 个值，定义于 format\rule group\advanced\comp.xml）

- `309680` → （名称未还原，见 EXE_ENUMS.md）
- `41004312` → （名称未还原，见 EXE_ENUMS.md）
- `41042740` → （名称未还原，见 EXE_ENUMS.md）
- `5290551` → （名称未还原，见 EXE_ENUMS.md）

### `condition`（2 个值，定义于 format\rule group\loan rules.xml）

- `inside_city` → Inside City
- `outside_city` → Outside City

### `contract_durations_players_effected_type`（6 个值，定义于 format\rule group\contract rules.xml）

- `all_players` → All Players
- `players_under_specified_age` → Players Under Specified Age
- `non_eec_players` → Non-EU Players
- `foreign_players` → Foreign Players
- `youth_players` → Current Youth Players
- `players_on_part_time_contracts_on_specific_wage_or_less` → Players Signing Part Time Contracts For Specified Wage Or Less

### `contract_expiry_type`（3 个值，定义于 format\rule group\contract rules.xml）

- `expired_agreement_needed` → Expired Contract Requires Agreement
- `expired_committee_decides_fee` → Committee Decides Fee For Expired Contracts
- `expired_agreement_needed_but_committee_can_be_forced` → Committee Decides Fee If No Agreement Reached

### `contract_renewal_period_for_youth`（2 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `last_sat_in_may_or_7_days_after_last_game` → Last Sat In May or 7 Days After Last Game
- `third_sat_in_may_or_4_days_after_last_game` → Third Sat In May or 4 Days After Last Game

### `crrp`（0 个值，定义于 input/editor.exe .reloc region builder (reversed-4cc immediate prrc at file 0x1b8ab35 / VA 0x141cf6135)）

- （无值集：见 EXE_ENUMS.md 的 UNRESOLVED 标注）

### `ctst`（6 个值，定义于 enums.xml）

- `1` → Key Player
- `2` → First Team
- `3` → Rotation
- `4` → Backup
- `5` → Hot Prospect
- `6` → Youngster

### `ctty`（14 个值，定义于 enums.xml）

- `1` → Full Time
- `0` → Part Time
- `2` → Amateur
- `3` → Youth
- `4` → Non-Contract
- `5` → Future Professional
- `7` → Generation Adidas (USA)
- `8` → Senior Minimum Salary (USA)
- `9` → Reserve (USA)
- `11` → Designated Player (USA)
- `13` → Designated Player
- `16` → Guest Player (Australia)
- `18` → Mature Age Rookie Player (Australia)
- `19` → Scholarship Player (Australia)

### `cup_tie_team`（2 个值，定义于 format\rule group\advanced\stage teams.xml）

- `winner` → Winning Team
- `loser` → Losing Team

### `date_flags`（2 个值，定义于 format\rule group\advanced\comp.xml）

- `cancel_competition` → Cancel Competition This Year
- `no_replays` → No Replays

### `dbrt`（20 个值，定义于 format\database\club.xml）

- `0` → Not Set
- `1` → Won after normal time
- `2` → Won after extra time
- `3` → Won on penalties
- `4` → Won on shootouts
- `5` → Won on away goals
- `6` → Won on golden goal
- `7` → Won on aggregate
- `8` → Won as higher seed
- `9` → Won on silver goal
- `10` → Lost after normal time
- `11` → Lost after extra time
- `12` → Lost on penalties
- `13` → Lost on shootouts
- `14` → Lost on away goals
- `15` → Lost on golden goal
- `16` → Lost on aggregate
- `17` → Lost as lower seed
- `18` → Lost on silver goal
- `19` → Did not qualify

### `dbts`（20 个值，定义于 enums.xml）

- `0` → Award
- `1` → Person
- `2` → City
- `3` → Club
- `5` → Continent
- `6` → Injury
- `7` → Media Source
- `8` → Language
- `9` → Nation
- `18` → Derby Name
- `19` → Region
- `21` → Stadium
- `23` → Stage Name
- `24` → Team
- `25` → Competition
- `27` → Weather
- `35` → Description
- `41` → Currency
- `47` → Local Region
- `56` → Agreement

### `deadline_date_flags`（17 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `initialise_all_players` → Initialise All Players
- `applies_to_whole_squad` → Applies To Whole Squad
- `non_selected_players_are_waived` → Non-Selected Players Are Waived
- `non_selected_players_go_to_march_waiver_draft` → Non-Selected Players Go To Waiver Draft
- `do_not_select_squad` → Do Not Select Squad
- `change_current_squad_selection_rules` → Change Current Squad Selection Rules
- `change_squad_selection_rules_at_midnight` → Change Squad Selection Rules At Midnight
- `under_16_can_play` → Under 16s Can Play
- `allow_registration_at_any_time` → Allow Registration At Any Time
- `allow_registration_at_any_time_within_window` → Allow Registration At Any Time During Window
- `injury_lists_players_dont_count` → Players On Injury List Don't Count
- `use_released_player_wages_for_cap` → Use Released Player Wages For Cap
- `guaranteed_contract_date` → Is MLS Guaranteed Contract Date
- `expansion_draft` → Expansion Draft
- `dont_allow_saturday` → Don't Allow Saturday Dates
- `dont_allow_sunday` → Don't Allow Sunday Dates
- `players_waived_on_final_squad_registration_date_and_no_waiver_draft` → Non-Selected Players Are Waived And Don't Count As Guaranteed Contracted Players

### `decision_date`（7 个值，定义于 format\rule group\advanced\discipline rules.xml）

- `next_day` → Next Day
- `next_week` → Next Week
- `next_tuesday` → Next Tuesday
- `next_wednesday` → Next Wednesday
- `next_thursday` → Next Thursday
- `15th_of_month` → 15th Of Month
- `24th_of_month` → 24th Of Month

### `desc`（60 个值，定义于 format\database\nation.xml）

- `2` → Sweeper
- `45` → Commanding Goalkeeper
- `46` → Erratic Goalkeeper
- `54` → Decisive Fullback
- `55` → Commanding Fullback
- `56` → Strong Fullback
- `57` → Solid Fullback
- `58` → Cultured Fullback
- `59` → Explosive Fullback
- `67` → Decisive Centreback
- `68` → Commanding Centreback
- `69` → Strong Centreback
- `70` → Solid Centreback
- `71` → Cultured Centreback
- `72` → Explosive Centreback
- `81` → Tenacious Midfielder
- `82` → Industrious Midfielder
- `83` → Tireless Midfielder
- `84` → Cultured Midfielder
- `90` → Midfield Playmaker
- `91` → Midfield General
- `92` → Flamboyant Midfielder
- `95` → Cultured Attacking Midfielder
- `96` → Flamboyant Attacking Midfielder
- `97` → Explosive Attacking Midfielder
- `105` → Cultured Winger
- `106` → Flamboyant Winger
- `107` → Explosive Winger
- `115` → Playmaker Forward
- `116` → Cultured Forward
- `117` → Flamboyant Forward
- `118` → Explosive Forward
- `126` → Powerful Striker
- `127` → Cultured Striker
- `128` → Clinical Striker
- `129` → Explosive Striker
- `130` → Flamboyant Striker
- `200` → Decisive Rightback
- `201` → Commanding Rightback
- `202` → Strong Rightback
- `203` → Solid Rightback
- `204` → Cultured Rightback
- `205` → Explosive Rightback
- `206` → Decisive Leftback
- `207` → Commanding Leftback
- `208` → Strong Leftback
- `209` → Solid Leftback
- `210` → Cultured Leftback
- `211` → Explosive Leftback
- `212` → Cultured Right Winger
- `213` → Flamboyant Right Winger
- `214` → Explosive Right Winger
- `215` → Cultured Left Winger
- `216` → Flamboyant Left Winger
- `217` → Explosive Left Winger
- `218` → Cultured Defensive Midfielder
- `219` → Strong Defensive Midfielder
- `220` → Tenacious Defensive Midfielder
- `221` → Tireless Defensive Midfielder
- `222` → Industrious Defensive Midfielder

### `description_id`（1 个值，定义于 format\rule group\advanced\discipline rules.xml）

- `sco_cautions_cup_rule_id` → Scottish Cautions Cup Rule

### `dfms`（19 个值，定义于 input/editor.exe formation builder VA 0x141cf6580 (list_type 3; cmp ebp,0x64666d73 @0x141cf65ab)）

- `2` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `33` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）
- `47` → （名称未还原，见 EXE_ENUMS.md）
- `52` → （名称未还原，见 EXE_ENUMS.md）

### `draft_allocation_type`（7 个值，定义于 format\rule group\drafts.xml）

- `superdraft` → Superdraft
- `expansion` → Expansion Draft
- `march_waiver_draft` → March Waiver Draft
- `december_waiver_draft` → December Waiver Draft
- `stage_one_re_entry_draft` → Re-Entry Draft - Stage One
- `stage_two_re_entry_draft` → Re-Entry Draft - Stage Two
- `generic_draft` → Generic Amateur Draft

### `drls`（47 个值，定义于 enums.xml）

- `lower_division_team_at_home` → Lower division team plays at home
- `higher_division_team_at_home` → Higher division team plays at home
- `seeded_draw` → Seeded draw
- `fixed_draw` → Fixed draw (1v2, 3v4, etc)
- `use_reputation` → Use reputation to seed the teams
- `avoid_teams_from_same_nation` → Teams from same nation kept apart
- `avoid_teams_from_same_nation_except_if_more_than_two_teams` → Teams from same nation kept apart (unless there are more than two teams)
- `avoid_teams_from_same_other_division` → Teams from same 'other division' are kept apart (Brazil)
- `same_nation_games` → Teams from same nation play each other
- `geographical_draw` → Geographical draw
- `do_not_swap_teams` → Don't randomise home and away teams
- `lower_seeded_team_at_home` → Lower seeded team plays at home
- `higher_seeded_team_at_home` → Higher seeded team plays at home
- `lower_seeded_team_at_home_using_round_seeding` → Lower seeded team plays at home (using seeding for round)
- `higher_seeded_team_at_home_using_round_seeding` → Higher seeded team plays at home (using seeding for round)
- `previous_season_worst_team_at_home` → Worst team from last season plays at home
- `previous_season_best_team_at_home` → Best team from last season plays at home
- `2_divisions_lower_team_at_home` → If team is 2 divisions lower, it plays at home
- `3_divisions_lower_team_at_home` → If team is 3 divisions lower, it plays at home
- `lower_reputation_same_division_team_at_home` → Lower rep. team plays at home if teams are in same division
- `team_with_least_home_games_at_home` → Team with fewer home games so far plays at home
- `lower_division_team_outside_top_two_division_at_home` → Lower division team plays at home if outside top 2 divisions
- `lower_division_team_outside_top_three_division_at_home` → Lower division team plays at home if outside top 3 divisions
- `allow_fixed_draw_viewing` → Allow viewing of draw if fixed?
- `display_seeds_during_draw` → Show team seed values during draw
- `half_ties_have_lower_seed_at_home` → Half the ties in the round have the lowest seed at home
- `biggest_stadium_team_at_home` → Team with biggest stadium plays at home
- `dont_allow_viewing_of_draw` → Don't Allow Viewing Of Draw
- `wait_until_all_teams_are_known_before_draw` → Wait Until All Teams Are Known Before Draw
- `teams_play_within_same_group` → Teams Play Within Same Group
- `away_team_can_buy_home_advantage` → Away Team Can Buy Home Advantage
- `best_placed_team_decides_home_away` → Best-Placed Team Decides Home Or Away
- `team_with_more_points_at_home_in_second_leg` → Team With More Points At Home In Second Leg
- `team_with_better_finish_in_league_division_stage_at_home_in_second_leg` → Team With Better Finish In League Division Stage At Home In Second Leg
- `lower_division_team_at_home_or_previous_season_worst_team_at_home` → Lower division team plays at home (or worst team from last season if same division)
- `lower_division_team_at_home_if_from_fourth_tier_or_below` → Lower division team plays at home if from the fourth tier or below
- `higher_division_team_at_home_or_previous_season_best_team_at_home` → Higher division team plays at home (or best team from last season if same division)
- `clear_yellow_cards` → Clear Yellow Cards In This Stage
- `dont_bye_teams_twice` → Don't Give Byes To Teams Previously Afforded Byes
- `team_not_based_in_comp_nation_should_play_away` → Teams not based in competition nation should be drawn away
- `fixtures_organised_by_other_comp` → Fixtures organised by other comp
- `winner_takes_higher_seeding` → Winning Team Takes Seeding
- `dont_move_last_teams_to_next_round_when_fixing_up_rounds` → Don't Move Teams At End To Next Round When Fixing Up Rounds
- `first_team_plays_youth_team_at_home` → First Teams Play At Home Against Reserve/Youth Teams
- `losing_team_from_last_round_plays_away` → Losing Teams from previous round play Away from home this Cup Round
- `keep_fixtures_on_same_day` → Keep Matches on the same day for this Cup Round
- `highest_cont_cup_nation_coefficient_plays_at_home` → Team from nation with highest continental cup coefficient plays at home

### `drty`（11 个值，定义于 enums.xml）

- `0` → Superdraft
- `1` → Supplemental
- `5` → Waived
- `2` → Inaugural
- `8` → Allocation
- `7` → Draft Lottery
- `10` → Not Drafted
- `9` → Not Drafted - Youth Academy
- `12` → Not Drafted - Designated Player
- `16` → Not Drafted - Young Designated Player
- `18` → Not Drafted - From Another Club Youth Academy

### `embargo_duration`（4 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `ongoing` → Ongoing until next calculation is below specified limit
- `ongoing_monthly` → Ongoing until next monthly calculation is below specified limit
- `1_season` → 1 season
- `2_seasons` → 2 seasons

### `ethn`（12 个值，定义于 enums.xml）

- `-1` → Unknown
- `0` → Northern European
- `1` → Mediterranean/Hispanic
- `2` → North African/Middle Eastern
- `3` → African/Caribbean
- `4` → Asian
- `5` → South East Asian
- `6` → Pacific Islander
- `7` → Native American
- `8` → Native Australian
- `9` → Mixed Race (Black/White)
- `10` → East Asian

### `expenditure`（20 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `player_wages` → Player wages
- `bonuses` → Bonuses
- `loyalty_bonuses` → Loyalty bonuses
- `football_staff_wages` → Football staff wages
- `non_football_staff_wages` → Non football staff wages
- `players_bought` → Players bought
- `agent_fees` → Agent fees
- `matchday` → Matchday
- `ground_maintenance` → Ground Maintenance
- `league_fines` → League fines
- `youth_scheme` → Youth scheme
- `scouting_costs` → Scouting costs
- `dividends` → Dividends
- `interest` → Interest
- `tax` → Tax
- `affiliate_clubs` → Affiliate clubs
- `travel_costs` → Travel costs
- `director_emoluments` → Travel costs
- `average_first_team_domestic_player` → Average first team domestic player wage
- `other` → Other

### `expiry_dates`（3 个值，定义于 format\rule group\advanced\nation.xml）

- `end_of_season` → End Of Season
- `18_months` → [%number#1] Months
- `22_months` → [%number#1] Months

### `fate`（6 个值，定义于 format\rule group\advanced\comp.xml）

- `promotion` → Promotion
- `qualification` → Qualification
- `top_playoff` → Top Playoff
- `bottom_playoff` → Bottom Playoff
- `relegation` → Relegation
- `other` → Other

### `file_type`（13 个值，定义于 format\rule group\advanced\advanced rules.xml）

- `comp` → Competition
- `comps` → Multiple Competitions
- `parent_comp` → Parent Competition
- `nation` → Nation
- `nation_comps` → Nation (Competitions)
- `nation_reserves` → Nation (Reserves)
- `nation_rules` → Nation (Rules)
- `nation_agreement_change` → Nation (Agreement Change)
- `continent` → Continent
- `international` → International
- `international_comps` → International (Competitions)
- `international_rules` → International (Rules)
- `versus` → Versus Rules

### `fixture_order`（10 个值，定义于 format\rule group\advanced\league.xml）

- `random` → Slightly Random (e.g. 1, 2, 3, 1, 3, 2)
- `very_random` → Random (e.g. 1, 2, 3, 3, 1, 2)
- `straight` → Straight (e.g. 1, 2, 3, 1, 2, 3)
- `french` → French (e.g. 1, 2, 3, 2, 3, 1)
- `home_away` → Back To Back(e.g. 1, 1, 2, 2, 3, 3)
- `reverse` → Reverse(e.g. 1, 2, 3, 3, 2, 1)
- `double_last_game` → Double Last Game(e.g. 1, 2, 3, 3, 1, 2)
- `winner_rests_next_round` → Winner Of First Match Rests On Second Date
- `double_header_around_xmas` → Double Header Around Christmas
- `double_header_on_xmas_and_new_year` → Double Header On Boxing Day And New Year

### `fixture_plan`（27 个值，定义于 format\rule group\advanced\league.xml）

- `mls_games_against_six_non_conference_teams` → MLS Games Against Six Non-Conference Teams
- `mls_games_against_five_non_conference_teams` → MLS Games Against Five Non-Conference Teams
- `mls_games_against_four_non_conference_teams` → MLS Games Against Four Non-Conference Teams
- `games_against_eleven_other_group_teams` → Games Against Eleven Other Group Teams
- `games_against_eight_other_group_teams` → Games Against Eight Other Group Teams
- `games_against_six_other_group_teams` → Games Against Six Other Group Teams
- `games_against_four_other_group_teams` → Games Against Four Other Group Teams
- `games_against_other_2_groups_of_4_teams` → Games Against 2 Other Groups Of Four Teams
- `bahia_state_group_format` → Bahia State Group Format
- `mls_reserve_schedule` → MLS Reserve Schedule
- `u20_south_american_championship_teams` → U20 South American Championship
- `serbian_super_league_six_team_format` → Serbian Super League Six Team Format
- `16_team_bergers_table_format` → 16 Team Bergers Table
- `croatia_final_stage_format` → Croatia Final Stage
- `aus_chal_cup_bonus_round` → Australian Challenge Cup Bonus Round
- `mexican_first_a_opening_phase` → Mexican First A Opening Phase
- `mexican_first_a_closing_phase` → Mexican First A Closing Phase
- `turkish_cup_group_stage_format` → Turkish Cup Group Stage
- `israel_final_stage_format` → Israel Final Stage
- `bel_second_promotion_stage` → Belgian Second Promotion Stage
- `dont_play_every_team_same_number_times` → Don't Play Every Team Same Number of Times
- `israel_six_team_format` → Israel Six Team Format
- `israel_four_team_format` → Israel Four Team Format
- `israel_eight_team_format` → Israel Eight Team Format
- `polish_top_place_playoff_fixtures` → Polish Top Place Playoff Fixtures
- `polish_relegation_playoff_fixtures` → Polish Relegation Playoff Fixtures
- `colombian_20_team_one_extra_match` → 20 Teams With Extra Rivals Match

### `foms`（32 个值，定义于 input/editor.exe formation builder VA 0x141cf6580 (thunk 0x140032740; called with key foms at 0x14000fc5e)）

- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `28` → （名称未还原，见 EXE_ENUMS.md）
- `29` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `33` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `40` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）

### `format`（3 个值，定义于 format\rule group\basic cup settings.xml）

- `cup` → Knockout Rounds
- `grcp` → Group Stage then Knockout Rounds
- `cust` → Custom

### `ftex`（11 个值，定义于 enums.xml）

- `cont_cup_qualifiers` → Continental Cup Qualifiers
- `host_nation_of_finals` → Host Nation Of Finals
- `host_nation_of_finals_dont_reallocate` → Host Nation Of Finals (Don't Reallocate Place)
- `qualified_for_finals` → Teams Qualified For Finals
- `promoted_teams` → Promoted Teams
- `relegated_teams` → Relegated Teams
- `reserve_and_b_teams` → Reserve/B Teams
- `non_fifa_member` → Non-Worldwide Governing Body Full Member
- `forced_relegated_teams_above_count_towards` → Force-Relegated Teams Above Place Removed From Number Of Places
- `team_outwith_continental_cup_nation` → Teams From Different Continental Cup Nation
- `failed_squad_rule` → Failed Squad Rule

### `ftjn`（32 个值，定义于 enums.xml）

- `157` → Owner
- `1` → Chairperson
- `2` → Managing Director
- `38` → Director
- `4` → Director of football
- `239` → Technical Director
- `34` → Chief Scout
- `9` → Scout
- `259` → Chief Data Analyst
- `240` → Head of Player Development
- `36` → Head Physio
- `173` → Head of Sports Science
- `5` → Manager First Team
- `7` → Manager Reserve Team
- `255` → Manager Third Team
- `101` → Manager (U23 Team)
- `221` → Manager (U22 Team)
- `107` → Manager (U21 Team)
- `113` → Manager (U20 Team)
- `119` → Manager (U19 Team)
- `24` → Manager (U18 Team)
- `63` → Interim Manager
- `62` → Caretaker Manager
- `6` → Assistant Manager First Team
- `159` → Assistant Manager Reserve Team
- `102` → Assistant Manager (U23 Team)
- `29` → Assistant Manager (U22 Team)
- `108` → Assistant Manager (U21 Team)
- `114` → Assistant Manager (U20 Team)
- `120` → Assistant Manager (U19 Team)
- `125` → Assistant Manager (U18 Team)
- `262` → Set Piece Coach

### `ftrs`（7 个值，定义于 format\rule group\advanced\database test\comp test.xml）

- `0` → 0 - From League Stage
- `1` → 1 - Set League Fate
- `2` → 2 - Average Points
- `3` → 3 - Forced Minor Team
- `5` → 5 - Forced Relegation
- `6` → 6 - Extra Promotion
- `7` → 7 - Won Opening + Closing Stages

### `gate_money_pooled`（2 个值，定义于 format\rule group\advanced\cup round.xml）

- `stage` → For This Stage
- `comp` → For Whole Competition

### `gmvs`（6 个值，定义于 enums.xml）

- `fm_and_fmc` → FM / FMT
- `fmh` → FMH
- `fmc` → FMT
- `fm` → FM
- `fmc_and_fmh` → FMT / FMH
- `disabled` → Disabled

### `group_name_type`（9 个值，定义于 format\rule group\advanced\group.xml）

- `letters` → Letters
- `numbers` → Numbers
- `conferences` → Conferences (used for MLS)
- `periods` → Periods (used for Dutch First)
- `north_south_region` → North/South Regions
- `letters_from_d` → Letters Starting From 'First Group Name'
- `letters_from_previous_stage` → Letters Starting From Previous Group Stage
- `east_west_region` → East/West Regions
- `no_names` → No Names

### `group_rules`（27 个值，定义于 format\rule group\advanced\group.xml）

- `european_cup_phase_1` → European Cup Phase 1 Style
- `european_cup_phase_2` → European Cup Phase 2 Style
- `use_seedings` → Seeded Group Draw
- `usa_mls_3_groups` → MLS 3 Groups Style
- `usa_mls_2_groups` → MLS 2 Groups Style
- `league_stage_periods` → League Stage Period Groups (used for Dutch First Division)
- `north_to_south` → North To South Regional Groups
- `use_previous_groups` → Keep Teams From Same Previous Group Apart
- `get_groups_from_comp` → Ask Competition For Groups
- `use_reputation` → Use Reputations To Seed Teams
- `use_a_league_groups` → USA A-League Style
- `use_specified_fixture_plan` → Use Specified Fixture Plan For Fixtures
- `get_fixtures_from_comp` → Get Fixtures From the Competition
- `regional_groups` → Regionalise Groups
- `seeded_regional_groups` → Regionalise Groups(Max one seed per group)
- `avoid_teams_from_same_nations` → Avoid Teams From Same Nations
- `avoid_teams_from_same_continent_except_europe` → Avoid Teams From Same Continent Except Europe
- `avoid_teams_from_same_continent_except_euro_host` → Avoid Teams From Same Continent Except European Host
- `avoid_teams_from_same_continent` → Avoid Teams From Same Continent
- `treat_seedings_as_pots` → Treat Seedings As Pots
- `use_local_regions` → Use Local Regions
- `league_stage_snapshot` → League Stage Period Group Snapshot
- `use_fifa_rankings` → Seeded By World Ranking
- `dont_send_draw_news` → Don't Send Draw News
- `set_team_divisions` → Set Team Divisions To Groups
- `larger_groups_at_end` → Larger Groups At The End
- `dont_show_seedings` → Don't Show Seedings

### `group_stage_fixture_plan`（27 个值，定义于 format\rule group\advanced\group.xml）

- `mls_games_against_six_non_conference_teams` → MLS Games Against Six Non-Conference Teams
- `mls_games_against_five_non_conference_teams` → MLS Games Against Five Non-Conference Teams
- `mls_games_against_four_non_conference_teams` → MLS Games Against Four Non-Conference Teams
- `games_against_eleven_other_group_teams` → Games Against Eleven Other Group Teams
- `games_against_eight_other_group_teams` → Games Against Eight Other Group Teams
- `games_against_six_other_group_teams` → Games Against Six Other Group Teams
- `games_against_four_other_group_teams` → Games Against Four Other Group Teams
- `games_against_other_2_groups_of_4_teams` → Games Against 2 Other Groups Of Four Teams
- `bahia_state_group_format` → Bahia State Group Format
- `mls_reserve_schedule` → MLS Reserve Schedule
- `u20_south_american_championship_teams` → U20 South American Championship
- `serbian_super_league_six_team_format` → Serbian Super League Six Team Format
- `16_team_bergers_table_format` → 16 Team Bergers Table
- `croatia_final_stage_format` → Croatia Final Stage
- `aus_chal_cup_bonus_round` → Australian Challenge Cup Bonus Round
- `mexican_first_a_opening_phase` → Mexican First A Opening Phase
- `mexican_first_a_closing_phase` → Mexican First A Closing Phase
- `turkish_cup_group_stage_format` → Turkish Cup Group Stage
- `israel_final_stage_format` → Israel Final Stage
- `bel_second_promotion_stage` → Belgian Second Promotion Stage
- `dont_play_every_team_same_number_times` → Don't Play Every Team Same Number of Times
- `israel_six_team_format` → Israel Six Team Format
- `israel_four_team_format` → Israel Four Team Format
- `israel_eight_team_format` → Israel Eight Team Format
- `polish_top_place_playoff_fixtures` → Polish Top Place Playoff Fixtures
- `polish_relegation_playoff_fixtures` → Polish Relegation Playoff Fixtures
- `colombian_20_team_one_extra_match` → 20 Teams With Extra Rivals Match

### `heig`（3 个值，定义于 format\database\nation.xml）

- `2` → Medium
- `1` → Small
- `3` → Tall

### `hgty`（9 个值，定义于 enums.xml）

- `1` → 3 Years Between 15 and 21
- `2` → 3 Years Before 21
- `3` → 3 Years Between 0 and 23
- `4` → [%number#1] Years Between [%number#2] and [%number#3]
- `5` → [%number#1] Years Between [%number#2] and [%number#3] (Ignoring Loans)
- `6` → [%number#1] Years Between [%number#2] and [%number#3]
- `7` → [%number#1] Years Between [%number#2] and [%number#3]
- `10` → [%number#1] Years Between [%number#2] and [%number#3]
- `11` → [%number#1] Years Between [%number#2] and [%number#3]

### `home_last_cup_tie_team_index`（2 个值，定义于 format\rule group\advanced\cup round.xml）

- `winner` → Winning Team
- `loser` → Losing Team

### `hsfl`（3 个值，定义于 format\database\person.xml）

- `4` → Part Exchange
- `8` → Draft Allocations
- `16` → International Slots

### `htty`（7 个值，定义于 enums.xml）

- `no_fallback` → No Fall-back
- `next_higher_team` → Next Higher Team
- `next_lower_team` → Next Lower Team
- `next_higher_then_lower` → Next Higher Team First, Then Next Lower
- `next_lower_then_higher` → Next Lower Team First, Then Next Higher
- `closest_team` → Closest Team Type
- `reserve_team` → Reserve Team

### `icla`（12 个值，定义于 format\database\injury.xml）

- `-3` → Any
- `12` → Internal injury
- `11` → Foot injury
- `10` → Knee injury
- `9` → Thigh injury
- `8` → Groin injury
- `6` → Upper body injury
- `5` → Hand injury
- `4` → Arm injury
- `3` → Shoulder injury
- `1` → Head injury
- `14` → Rehabilitation

### `icom`（2 个值，定义于 format\database\club.xml）

- `1` → In
- `0` → Out

### `id`（1 个值，定义于 format\rule group\advanced\comp.xml）

- `get_division_teams` → Get All Teams From Division

### `ifdt`（8 个值，定义于 enums.xml）

- `all_matches` → All Matches
- `all_domestic_matches` → All Domestic Matches
- `all_competitive_domestic_matches` → All Competitive Domestic Matches
- `all_competitive_domestic_matches_and_no_training` → All Competitive Domestic Matches + No Training
- `all_top_division_matches` → All Top Division Matches
- `main_cup_matches` → Main Cup Matches
- `club_continental_matches` → Club Continental Matches
- `international_matches` → International Matches

### `inSr`（6 个值，定义于 format\database\injury.xml）

- `0` → Invalid
- `1` → Potentially Career Threatening
- `2` → Serious Injury
- `3` → Moderate Injury
- `4` → Minor Injury
- `5` → Walking Wounded

### `inactive_comp_history_flags`（4 个值，定义于 format\rule group\advanced\comp.xml）

- `2nd_team_is_playoff_winner` → 2nd team is playoff winner
- `3rd_team_is_playoff_winner` → 3rd team is playoff winner
- `4th_team_is_playoff_winner` → 4th team is playoff winner
- `no_third_placed_team` → No third placed team

### `income`（15 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `gate_receipts` → Gate receipts
- `season_tickets` → Season tickets
- `tv_revenue` → TV revenue
- `merchandising` → Merchandising
- `players_sold` → Players sold
- `prize_money` → Prize money
- `investments` → Investments
- `interest` → Interest
- `sponsorship` → Sponsorship
- `matchday` → Matchday
- `grants` → Grants
- `fundraising` → Fundraising
- `affiliate_clubs` → Affiliate clubs
- `other` → Other
- `players_sold_net_income` → Players sold (net income)

### `indx`（8 个值，定义于 format\database\stadium.xml）

- `0` → Top
- `1` → Top Right
- `2` → Right
- `3` → Bottom Right
- `4` → Bottom
- `5` → Bottom Left
- `6` → Left
- `7` → Top Left

### `info`（13 个值，定义于 format\database\person.xml）

- `-2` → Undisc.
- `-3` → Nom. Fee
- `-5` → Superdraft
- `-6` → Supplemental draft
- `-7` → March Waiver draft
- `-8` → December Waiver draft
- `-9` → Re-Entry Draft (Stage One)
- `-10` → Re-Entry Draft (Stage Two)
- `-11` → Draft Lottery
- `-12` → Allocation
- `-13` → Expansion draft
- `-14` → Waivers
- `-15` → Inaugural draft

### `info_1`（4 个值，定义于 format\rule group\advanced\comp.xml）

- `pick_manager` → Pick Manager For Team
- `pick_players_using_stats` → Pick Players Using Competition Stats
- `manager_picks_subs_only` → Manager Picks Subs Only
- `dont_use_players_selected_before` → Don't Use Players Selected Before

### `info_2`（4 个值，定义于 format\rule group\advanced\comp.xml）

- `domestic_average_rating` → Domestic Average Rating
- `use_current_ability` → Use Current Ability
- `use_potential` → Use Potential Ability
- `ignore_condition` → Ignore Condition

### `info_3`（1 个值，定义于 format\rule group\advanced\comp.xml）

- `pick_trial_players_from_team_based_nation` → Pick Trial Players from Team-Based Nation

### `iscl`（46 个值，定义于 format\database\injury.xml）

- `-3` → Any
- `1` → Brain injury
- `2` → Head injury
- `3` → Face injury
- `4` → Jaw injury
- `5` → Skull injury
- `6` → Nose injury
- `7` → Neck injury
- `8` → Shoulder injury
- `9` → Wrist injury
- `10` → Radius injury
- `11` → Elbow injury
- `12` → Ulna injury
- `13` → Humerus injury
- `14` → Arm injury
- `15` → Hand injury
- `16` → Finger injury
- `17` → Rib injury
- `18` → Spine injury
- `19` → Core injury
- `20` → Back injury
- `21` → Pectoral injury
- `22` → General injury
- `23` → Adductor injury
- `24` → Hip injury
- `25` → Pelvis injury
- `27` → Thigh injury
- `28` → Hamstring injury
- `29` → Quadricep injury
- `30` → Femur injury
- `31` → Upper leg injury
- `32` → Knee injury
- `33` → Cruciate or collateral injury
- `34` → Cruciate injury
- `35` → Joint injury
- `36` → Knee injury
- `38` → Shin injury
- `39` → Calf injury
- `40` → Lower leg injury
- `41` → Tibia or fibula injury
- `43` → Achilles injury
- `44` → Ankle injury
- `45` → Toe injury
- `46` → Heel injury
- `47` → Foot injury
- `48` → Illness

### `jbrl`（18 个值，定义于 enums.xml）

- `0` → Manager
- `1` → Assistant Manager
- `2` → Coach
- `3` → Physio
- `4` → Scout
- `5` → Goalkeeping Coach
- `6` → Fitness Coach
- `7` → Director Of Football
- `8` → Head of Youth Development
- `9` → Chairperson
- `10` → Data Analyst
- `11` → Doctor
- `12` → Sports Scientist
- `13` → Head of Player Development
- `14` → Technical Director
- `10` → Performance Analyst
- `15` → Set Piece Coach
- `10` → Recruitment Analyst

### `jobc`（31 个值，定义于 enums.xml）

- `0` → Unknown
- `4` → Chairperson
- `66` → Owner
- `24` → General Manager
- `10` → Director Of Football
- `8` → Managing Director
- `6` → Director
- `16` → Manager
- `130` → Interim Manager
- `20` → Assistant Manager
- `18` → Head Coach
- `2` → Coach
- `54` → First Team Coach
- `26` → Fitness Coach
- `34` → Goalkeeping Coach
- `22` → Set Piece Coach
- `48` → Youth Team Coach
- `44` → Chief Scout
- `14` → Scout
- `50` → Head Physio
- `12` → Physio
- `1` → Player
- `17` → Player / Manager
- `21` → Player / Assistant Manager
- `19` → Player / Head Coach
- `3` → Player / Coach
- `55` → Player / First Team Coach
- `27` → Player / Fitness Coach
- `23` → Player / Set Piece Coach
- `35` → Player / Goalkeeping Coach
- `49` → Player / Youth Team Coach

### `jobp`（11 个值，定义于 enums.xml）

- `1` → Player
- `16` → Manager
- `20` → Assistant Manager
- `2` → Coach
- `54` → First Team Coach
- `26` → Fitness Coach
- `34` → Goalkeeping Coach
- `48` → Youth Team Coach
- `14` → Scout
- `12` → Physio
- `22` → Set Piece Coach

### `ktpr`（5 个值，定义于 format\database\team kit.xml）

- `1` → Shirt
- `2` → Icon
- `3` → Text
- `4` → Shorts
- `5` → Socks

### `league_fate_priority`（6 个值，定义于 format\rule group\advanced\league.xml）

- `pro_top_rel_bottom` → Promotion > Top Playoff > Relegated > Bottom Playoff
- `pro_rel_top_bottom` → Promotion > Relegation > Top Playoff > Bottom Playoff
- `pro_rel_bottom_top` → Promotion > Relegation > Bottom Playoff > Top Playoff
- `rel_bottom_pro_top` → Relegation > Bottom Playoff > Promotion > Top Playoff
- `rel_pro_bottom_top` → Relegation > Promotion > Bottom Playoff > Top Playoff
- `rel_pro_top_bottom` → Relegation > Promotion > Top Playoff > Bottom Playoff

### `league_rules`（28 个值，定义于 format\rule group\advanced\league.xml）

- `no_promotion_for_b_teams` → B/Reserve Teams cannot be promoted
- `no_promotion_for_c_teams` → C/Reserve Teams cannot be promoted
- `top_playoff_for_period_winners` → Playoff places are awarded from a Periods group stage
- `give_byed_team_win_in_period` → Odd team out who doesn't play on a matchday is given a win
- `minor_champions` → Winner of league stage is given minor champions status (Australia)
- `only_check_fates_on_query` → Only give league fates out when the stage is finished
- `do_not_rank_teams` → Don't rank teams using this stage
- `do_not_use_positions_for_rankings` → Don't set league positions for ranking levels
- `swiss_style_second_legs` → If a team does better over home and away legs, award 2 bonus points
- `possible_promotion_place_for_playoff_team` → Some of the playoff teams will get a promotion place instead
- `check_2_divisions_up_for_b_teams` → If a B team's main club is in a division 2 levels up, don't allow promotion
- `dont_randomise_teams` → Don't randomise the team order when scheduling the league
- `create_fixture_blocks` → Create fixture blocks
- `halfway_prize_money_stage` → Halfway prize money stage (e.g. Danish Superliga)
- `league_finished_when_final_positions_are_set` → League Finishes When Final Positions Are Set
- `dont_treat_champions_as_comp_champions` → Don't Treat Champions As Comp Champions
- `points_before_split_halved` → Points Before Split Halved
- `sort_half_points` → Sort by half points if points have been halved
- `show_qualification_places` → Show Q1/Q2/Q3 etc for qualified teams
- `promotion_overrides_average_points_relegation` → Promotion overrides relegation by average points
- `first_team_plays_youth_team_at_home` → First Teams Play At Home Against Reserve/Youth Teams
- `lower_division_team_plays_at_home` → Lower Division Team Plays At Home
- `lowest_seeded_team_drawn_first` → Lowest Seeded Team Drawn First
- `check_fates_using_extra_league_games` → Check Fates Using Extra League Games If Future Stages Not Created Yet
- `delay_stage_finish_for_b_team_fates` → Delay Stage Finish For B Team Fates
- `dont_delay_stage_finish_for_b_team_fates` → Don't Delay Stage Finish For B Team Fates
- `dont_use_as_latest_stage` → Don't Allow Stage To Be Shown As Latest Stage
- `allow_random_team_order_for_custom_fixture_plan` → Allow Random Team Order For Custom Fixture Plan

### `lfta`（9 个值，定义于 enums.xml）

- `champions` → Champions
- `do_not_rank` → Do Not Rank
- `promoted` → Promoted
- `qualified` → Qualified
- `top_playoff` → Top Playoff
- `bottom_playoff` → Bottom Playoff
- `relegated` → Relegated
- `none` → No Fate
- `not_relegated` → Not Relegated

### `lgft`（9 个值，定义于 enums.xml）

- `champions` → Champions
- `do_not_rank` → Do Not Rank
- `promoted` → Promoted
- `qualified` → Qualified
- `top_playoff` → Top Playoff
- `bottom_playoff` → Bottom Playoff
- `relegated` → Relegated
- `none` → No Fate
- `not_relegated` → Not Relegated

### `lgpl`（6 个值，定义于 enums.xml）

- `promotion` → Promotion
- `qualification` → Qualification
- `top_playoff` → Top Playoff
- `bottom_playoff` → Bottom Playoff
- `relegation` → Relegation
- `other` → Other

### `loan_players_can_be_recalled`（4 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `always` → Loan players are always allowed to be recalled
- `default_on` → Loan players are often allowed to be recalled
- `default_off` → Loan players are rarely allowed to be recalled
- `never` → Loan players are never allowed to be recalled

### `loan_players_can_have_loans_terminated`（4 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `always` → Loan players are always allowed to have their contracts terminated
- `default_on` → Loan players are often allowed to have their contracts terminated
- `default_off` → Loan players are rarely allowed to have their contracts terminated
- `never` → Loan players are never allowed to have their contracts terminated

### `loan_players_can_play_against_own_club`（4 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `always` → Players are always allowed to play against their own club
- `default_on` → Players are often allowed to play against their own club
- `default_off` → Players are rarely allowed to play against their own club
- `never` → Players are never allowed to play against their own club

### `loan_players_can_play_against_own_club_b_team`（4 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `always` → Players are always allowed to play against their parent club's B team
- `default_on` → Players are often allowed to play against their parent club's B team
- `default_off` → Players are rarely allowed to play against their parent club's B team
- `never` → Players are never allowed to play against their parent club's B team

### `loan_players_can_play_for_main_club_cup_matches`（4 个值，定义于 format\rule group\loan rules.xml）

- `always` → Players are always allowed to play for their parent club in cup matches
- `default_on` → Players are often allowed to play for their parent club in cup matches
- `default_off` → Players are rarely allowed to play for their parent club in cup matches
- `never` → Players are never allowed to play for their parent club in cup matches

### `loan_players_can_play_for_main_club_reserve_team`（4 个值，定义于 format\rule group\loan rules.xml）

- `always` → Players are always allowed to play for their parent club's reserve team
- `default_on` → Players are often allowed to play for their parent club's reserve team
- `default_off` → Players are rarely allowed to play for their parent club's reserve team
- `never` → Players are never allowed to play for their parent club's reserve team

### `loan_players_can_play_in_cup_matches`（4 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `always` → Players are always allowed to play in the cup
- `default_on` → Players are often allowed to play in the cup
- `default_off` → Players are rarely allowed to play in the cup
- `never` → Players are never allowed to play in the cup

### `ltrs`（20 个值，定义于 format\rule group\advanced\database test\comp test.xml）

- `no_promotion` → （名称未还原，见 EXE_ENUMS.md）
- `relegation_could_be_forced` → （名称未还原，见 EXE_ENUMS.md）
- `relegation_forced_because_main_team_relegated` → （名称未还原，见 EXE_ENUMS.md）
- `no_promotion_could_be_forced` → （名称未还原，见 EXE_ENUMS.md）
- `no_promotion_forced_because_main_team_relegated` → （名称未还原，见 EXE_ENUMS.md）
- `in_position_playoff` → （名称未还原，见 EXE_ENUMS.md）
- `team_not_drawn` → （名称未还原，见 EXE_ENUMS.md）
- `no_relegation` → （名称未还原，见 EXE_ENUMS.md）
- `no_promotion_forced_because_main_team_not_promoted` → （名称未还原，见 EXE_ENUMS.md）
- `do_not_rank_team` → （名称未还原，见 EXE_ENUMS.md）
- `standings_transferred_to_other_league` → （名称未还原，见 EXE_ENUMS.md）
- `matches_need_to_be_played_fully_detailed` → （名称未还原，见 EXE_ENUMS.md）
- `plus_half_point` → （名称未还原，见 EXE_ENUMS.md）
- `minus_half_point` → （名称未还原，见 EXE_ENUMS.md）
- `used_in_top_playoff` → （名称未还原，见 EXE_ENUMS.md）
- `waiting_for_higher_team_to_finish_comp` → （名称未还原，见 EXE_ENUMS.md）
- `using_own_match_rule_to_sort` → （名称未还原，见 EXE_ENUMS.md）
- `set_relative_position` → （名称未还原，见 EXE_ENUMS.md）
- `fate_map_place_is_possible_place` → （名称未还原，见 EXE_ENUMS.md）
- `failed_minutes_check` → （名称未还原，见 EXE_ENUMS.md）

### `match_day_rule`（5 个值，定义于 format\rule group\advanced\league.xml）

- `use_match_day` → Use Specified Match Day
- `day_before` → Day Before Main Team Match
- `day_after` → Day After Main Team Match
- `belgian` → Belgian Style (Friday If Main Team Match Is On The Weekend, Otherwise Day Before Main Team Match)
- `day_after_except_last_match` → Day After Main Team Match Except Final Matchday

### `mdbj`（177 个值，定义于 input/editor.exe builder function 0x14002fc50 (called with key mdbj at VA 0x141CAC820)）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `157` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `100` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `55` → （名称未还原，见 EXE_ENUMS.md）
- `264` → （名称未还原，见 EXE_ENUMS.md）
- `245` → （名称未还原，见 EXE_ENUMS.md）
- `247` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `239` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `243` → （名称未还原，见 EXE_ENUMS.md）
- `240` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `173` → （名称未还原，见 EXE_ENUMS.md）
- `179` → （名称未还原，见 EXE_ENUMS.md）
- `172` → （名称未还原，见 EXE_ENUMS.md）
- `178` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `501` → （名称未还原，见 EXE_ENUMS.md）
- `101` → （名称未还原，见 EXE_ENUMS.md）
- `159` → （名称未还原，见 EXE_ENUMS.md）
- `160` → （名称未还原，见 EXE_ENUMS.md）
- `162` → （名称未还原，见 EXE_ENUMS.md）
- `161` → （名称未还原，见 EXE_ENUMS.md）
- `249` → （名称未还原，见 EXE_ENUMS.md）
- `163` → （名称未还原，见 EXE_ENUMS.md）
- `185` → （名称未还原，见 EXE_ENUMS.md）
- `184` → （名称未还原，见 EXE_ENUMS.md）
- `102` → （名称未还原，见 EXE_ENUMS.md）
- `103` → （名称未还原，见 EXE_ENUMS.md）
- `104` → （名称未还原，见 EXE_ENUMS.md）
- `105` → （名称未还原，见 EXE_ENUMS.md）
- `251` → （名称未还原，见 EXE_ENUMS.md）
- `106` → （名称未还原，见 EXE_ENUMS.md）
- `191` → （名称未还原，见 EXE_ENUMS.md）
- `190` → （名称未还原，见 EXE_ENUMS.md）
- `221` → （名称未还原，见 EXE_ENUMS.md）
- `222` → （名称未还原，见 EXE_ENUMS.md）
- `224` → （名称未还原，见 EXE_ENUMS.md）
- `223` → （名称未还原，见 EXE_ENUMS.md）
- `225` → （名称未还原，见 EXE_ENUMS.md）
- `261` → （名称未还原，见 EXE_ENUMS.md）
- `226` → （名称未还原，见 EXE_ENUMS.md）
- `229` → （名称未还原，见 EXE_ENUMS.md）
- `228` → （名称未还原，见 EXE_ENUMS.md）
- `107` → （名称未还原，见 EXE_ENUMS.md）
- `108` → （名称未还原，见 EXE_ENUMS.md）
- `109` → （名称未还原，见 EXE_ENUMS.md）
- `110` → （名称未还原，见 EXE_ENUMS.md）
- `111` → （名称未还原，见 EXE_ENUMS.md）
- `253` → （名称未还原，见 EXE_ENUMS.md）
- `112` → （名称未还原，见 EXE_ENUMS.md）
- `197` → （名称未还原，见 EXE_ENUMS.md）
- `196` → （名称未还原，见 EXE_ENUMS.md）
- `113` → （名称未还原，见 EXE_ENUMS.md）
- `114` → （名称未还原，见 EXE_ENUMS.md）
- `115` → （名称未还原，见 EXE_ENUMS.md）
- `116` → （名称未还原，见 EXE_ENUMS.md）
- `117` → （名称未还原，见 EXE_ENUMS.md）
- `255` → （名称未还原，见 EXE_ENUMS.md）
- `118` → （名称未还原，见 EXE_ENUMS.md）
- `203` → （名称未还原，见 EXE_ENUMS.md）
- `202` → （名称未还原，见 EXE_ENUMS.md）
- `119` → （名称未还原，见 EXE_ENUMS.md）
- `120` → （名称未还原，见 EXE_ENUMS.md）
- `121` → （名称未还原，见 EXE_ENUMS.md）
- `122` → （名称未还原，见 EXE_ENUMS.md）
- `123` → （名称未还原，见 EXE_ENUMS.md）
- `257` → （名称未还原，见 EXE_ENUMS.md）
- `124` → （名称未还原，见 EXE_ENUMS.md）
- `209` → （名称未还原，见 EXE_ENUMS.md）
- `208` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `125` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `126` → （名称未还原，见 EXE_ENUMS.md）
- `127` → （名称未还原，见 EXE_ENUMS.md）
- `259` → （名称未还原，见 EXE_ENUMS.md）
- `43` → （名称未还原，见 EXE_ENUMS.md）
- `215` → （名称未还原，见 EXE_ENUMS.md）
- `214` → （名称未还原，见 EXE_ENUMS.md）
- `170` → （名称未还原，见 EXE_ENUMS.md）
- `11` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `39` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `129` → （名称未还原，见 EXE_ENUMS.md）
- `263` → （名称未还原，见 EXE_ENUMS.md）
- `13` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `58` → （名称未还原，见 EXE_ENUMS.md）
- `246` → （名称未还原，见 EXE_ENUMS.md）
- `248` → （名称未还原，见 EXE_ENUMS.md）
- `128` → （名称未还原，见 EXE_ENUMS.md）
- `241` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `242` → （名称未还原，见 EXE_ENUMS.md）
- `37` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `176` → （名称未还原，见 EXE_ENUMS.md）
- `182` → （名称未还原，见 EXE_ENUMS.md）
- `175` → （名称未还原，见 EXE_ENUMS.md）
- `181` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `500` → （名称未还原，见 EXE_ENUMS.md）
- `164` → （名称未还原，见 EXE_ENUMS.md）
- `165` → （名称未还原，见 EXE_ENUMS.md）
- `167` → （名称未还原，见 EXE_ENUMS.md）
- `166` → （名称未还原，见 EXE_ENUMS.md）
- `250` → （名称未还原，见 EXE_ENUMS.md）
- `168` → （名称未还原，见 EXE_ENUMS.md）
- `188` → （名称未还原，见 EXE_ENUMS.md）
- `187` → （名称未还原，见 EXE_ENUMS.md）
- `130` → （名称未还原，见 EXE_ENUMS.md）
- `131` → （名称未还原，见 EXE_ENUMS.md）
- `132` → （名称未还原，见 EXE_ENUMS.md）
- `133` → （名称未还原，见 EXE_ENUMS.md）
- `134` → （名称未还原，见 EXE_ENUMS.md）
- `252` → （名称未还原，见 EXE_ENUMS.md）
- `135` → （名称未还原，见 EXE_ENUMS.md）
- `194` → （名称未还原，见 EXE_ENUMS.md）
- `193` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）
- `45` → （名称未还原，见 EXE_ENUMS.md）
- `46` → （名称未还原，见 EXE_ENUMS.md）
- `47` → （名称未还原，见 EXE_ENUMS.md）
- `48` → （名称未还原，见 EXE_ENUMS.md）
- `49` → （名称未还原，见 EXE_ENUMS.md）
- `59` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `136` → （名称未还原，见 EXE_ENUMS.md）
- `137` → （名称未还原，见 EXE_ENUMS.md）
- `138` → （名称未还原，见 EXE_ENUMS.md）
- `139` → （名称未还原，见 EXE_ENUMS.md）
- `140` → （名称未还原，见 EXE_ENUMS.md）
- `254` → （名称未还原，见 EXE_ENUMS.md）
- `141` → （名称未还原，见 EXE_ENUMS.md）
- `200` → （名称未还原，见 EXE_ENUMS.md）
- `199` → （名称未还原，见 EXE_ENUMS.md）
- `142` → （名称未还原，见 EXE_ENUMS.md）
- `143` → （名称未还原，见 EXE_ENUMS.md）
- `144` → （名称未还原，见 EXE_ENUMS.md）
- `145` → （名称未还原，见 EXE_ENUMS.md）
- `146` → （名称未还原，见 EXE_ENUMS.md）
- `256` → （名称未还原，见 EXE_ENUMS.md）
- `147` → （名称未还原，见 EXE_ENUMS.md）
- `206` → （名称未还原，见 EXE_ENUMS.md）
- `205` → （名称未还原，见 EXE_ENUMS.md）
- `148` → （名称未还原，见 EXE_ENUMS.md）
- `149` → （名称未还原，见 EXE_ENUMS.md）
- `150` → （名称未还原，见 EXE_ENUMS.md）
- `151` → （名称未还原，见 EXE_ENUMS.md）
- `152` → （名称未还原，见 EXE_ENUMS.md）
- `258` → （名称未还原，见 EXE_ENUMS.md）
- `153` → （名称未还原，见 EXE_ENUMS.md）
- `212` → （名称未还原，见 EXE_ENUMS.md）
- `211` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `154` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `155` → （名称未还原，见 EXE_ENUMS.md）
- `156` → （名称未还原，见 EXE_ENUMS.md）
- `44` → （名称未还原，见 EXE_ENUMS.md）
- `260` → （名称未还原，见 EXE_ENUMS.md）
- `218` → （名称未还原，见 EXE_ENUMS.md）
- `217` → （名称未还原，见 EXE_ENUMS.md）

### `mdjc`（87 个值，定义于 input/editor.exe builder function 0x140030570 (property mdjc set at 0x140030a3d)）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `157` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `100` → （名称未还原，见 EXE_ENUMS.md）
- `245` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `239` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `243` → （名称未还原，见 EXE_ENUMS.md）
- `240` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `172` → （名称未还原，见 EXE_ENUMS.md）
- `173` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `55` → （名称未还原，见 EXE_ENUMS.md）
- `264` → （名称未还原，见 EXE_ENUMS.md）
- `247` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `178` → （名称未还原，见 EXE_ENUMS.md）
- `179` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `501` → （名称未还原，见 EXE_ENUMS.md）
- `249` → （名称未还原，见 EXE_ENUMS.md）
- `184` → （名称未还原，见 EXE_ENUMS.md）
- `185` → （名称未还原，见 EXE_ENUMS.md）
- `101` → （名称未还原，见 EXE_ENUMS.md）
- `102` → （名称未还原，见 EXE_ENUMS.md）
- `103` → （名称未还原，见 EXE_ENUMS.md）
- `104` → （名称未还原，见 EXE_ENUMS.md）
- `105` → （名称未还原，见 EXE_ENUMS.md）
- `251` → （名称未还原，见 EXE_ENUMS.md）
- `106` → （名称未还原，见 EXE_ENUMS.md）
- `190` → （名称未还原，见 EXE_ENUMS.md）
- `191` → （名称未还原，见 EXE_ENUMS.md）
- `221` → （名称未还原，见 EXE_ENUMS.md）
- `222` → （名称未还原，见 EXE_ENUMS.md）
- `224` → （名称未还原，见 EXE_ENUMS.md）
- `223` → （名称未还原，见 EXE_ENUMS.md）
- `225` → （名称未还原，见 EXE_ENUMS.md）
- `261` → （名称未还原，见 EXE_ENUMS.md）
- `226` → （名称未还原，见 EXE_ENUMS.md）
- `228` → （名称未还原，见 EXE_ENUMS.md）
- `229` → （名称未还原，见 EXE_ENUMS.md）
- `107` → （名称未还原，见 EXE_ENUMS.md）
- `108` → （名称未还原，见 EXE_ENUMS.md）
- `109` → （名称未还原，见 EXE_ENUMS.md）
- `110` → （名称未还原，见 EXE_ENUMS.md）
- `111` → （名称未还原，见 EXE_ENUMS.md）
- `253` → （名称未还原，见 EXE_ENUMS.md）
- `112` → （名称未还原，见 EXE_ENUMS.md）
- `196` → （名称未还原，见 EXE_ENUMS.md）
- `197` → （名称未还原，见 EXE_ENUMS.md）
- `113` → （名称未还原，见 EXE_ENUMS.md）
- `114` → （名称未还原，见 EXE_ENUMS.md）
- `115` → （名称未还原，见 EXE_ENUMS.md）
- `116` → （名称未还原，见 EXE_ENUMS.md）
- `117` → （名称未还原，见 EXE_ENUMS.md）
- `255` → （名称未还原，见 EXE_ENUMS.md）
- `118` → （名称未还原，见 EXE_ENUMS.md）
- `202` → （名称未还原，见 EXE_ENUMS.md）
- `203` → （名称未还原，见 EXE_ENUMS.md）
- `119` → （名称未还原，见 EXE_ENUMS.md）
- `120` → （名称未还原，见 EXE_ENUMS.md）
- `121` → （名称未还原，见 EXE_ENUMS.md）
- `122` → （名称未还原，见 EXE_ENUMS.md）
- `123` → （名称未还原，见 EXE_ENUMS.md）
- `257` → （名称未还原，见 EXE_ENUMS.md）
- `124` → （名称未还原，见 EXE_ENUMS.md）
- `208` → （名称未还原，见 EXE_ENUMS.md）
- `209` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `125` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `126` → （名称未还原，见 EXE_ENUMS.md）
- `127` → （名称未还原，见 EXE_ENUMS.md）
- `259` → （名称未还原，见 EXE_ENUMS.md）
- `43` → （名称未还原，见 EXE_ENUMS.md）
- `214` → （名称未还原，见 EXE_ENUMS.md）
- `215` → （名称未还原，见 EXE_ENUMS.md）
- `170` → （名称未还原，见 EXE_ENUMS.md）
- `63` → （名称未还原，见 EXE_ENUMS.md）
- `62` → （名称未还原，见 EXE_ENUMS.md）

### `mdjz`（178 个值，定义于 input/editor.exe builder function 0x14002fc50 (cmp ebp,0x6d646a7a @0x14002fc73)）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `157` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `100` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `55` → （名称未还原，见 EXE_ENUMS.md）
- `264` → （名称未还原，见 EXE_ENUMS.md）
- `245` → （名称未还原，见 EXE_ENUMS.md）
- `247` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `239` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `243` → （名称未还原，见 EXE_ENUMS.md）
- `240` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `173` → （名称未还原，见 EXE_ENUMS.md）
- `179` → （名称未还原，见 EXE_ENUMS.md）
- `172` → （名称未还原，见 EXE_ENUMS.md）
- `178` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `501` → （名称未还原，见 EXE_ENUMS.md）
- `101` → （名称未还原，见 EXE_ENUMS.md）
- `159` → （名称未还原，见 EXE_ENUMS.md）
- `160` → （名称未还原，见 EXE_ENUMS.md）
- `162` → （名称未还原，见 EXE_ENUMS.md）
- `161` → （名称未还原，见 EXE_ENUMS.md）
- `249` → （名称未还原，见 EXE_ENUMS.md）
- `163` → （名称未还原，见 EXE_ENUMS.md）
- `185` → （名称未还原，见 EXE_ENUMS.md）
- `184` → （名称未还原，见 EXE_ENUMS.md）
- `102` → （名称未还原，见 EXE_ENUMS.md）
- `103` → （名称未还原，见 EXE_ENUMS.md）
- `104` → （名称未还原，见 EXE_ENUMS.md）
- `105` → （名称未还原，见 EXE_ENUMS.md）
- `251` → （名称未还原，见 EXE_ENUMS.md）
- `106` → （名称未还原，见 EXE_ENUMS.md）
- `191` → （名称未还原，见 EXE_ENUMS.md）
- `190` → （名称未还原，见 EXE_ENUMS.md）
- `221` → （名称未还原，见 EXE_ENUMS.md）
- `222` → （名称未还原，见 EXE_ENUMS.md）
- `224` → （名称未还原，见 EXE_ENUMS.md）
- `223` → （名称未还原，见 EXE_ENUMS.md）
- `225` → （名称未还原，见 EXE_ENUMS.md）
- `261` → （名称未还原，见 EXE_ENUMS.md）
- `226` → （名称未还原，见 EXE_ENUMS.md）
- `229` → （名称未还原，见 EXE_ENUMS.md）
- `228` → （名称未还原，见 EXE_ENUMS.md）
- `107` → （名称未还原，见 EXE_ENUMS.md）
- `108` → （名称未还原，见 EXE_ENUMS.md）
- `109` → （名称未还原，见 EXE_ENUMS.md）
- `110` → （名称未还原，见 EXE_ENUMS.md）
- `111` → （名称未还原，见 EXE_ENUMS.md）
- `253` → （名称未还原，见 EXE_ENUMS.md）
- `112` → （名称未还原，见 EXE_ENUMS.md）
- `197` → （名称未还原，见 EXE_ENUMS.md）
- `196` → （名称未还原，见 EXE_ENUMS.md）
- `113` → （名称未还原，见 EXE_ENUMS.md）
- `114` → （名称未还原，见 EXE_ENUMS.md）
- `115` → （名称未还原，见 EXE_ENUMS.md）
- `116` → （名称未还原，见 EXE_ENUMS.md）
- `117` → （名称未还原，见 EXE_ENUMS.md）
- `255` → （名称未还原，见 EXE_ENUMS.md）
- `118` → （名称未还原，见 EXE_ENUMS.md）
- `203` → （名称未还原，见 EXE_ENUMS.md）
- `202` → （名称未还原，见 EXE_ENUMS.md）
- `119` → （名称未还原，见 EXE_ENUMS.md）
- `120` → （名称未还原，见 EXE_ENUMS.md）
- `121` → （名称未还原，见 EXE_ENUMS.md）
- `122` → （名称未还原，见 EXE_ENUMS.md）
- `123` → （名称未还原，见 EXE_ENUMS.md）
- `257` → （名称未还原，见 EXE_ENUMS.md）
- `124` → （名称未还原，见 EXE_ENUMS.md）
- `209` → （名称未还原，见 EXE_ENUMS.md）
- `208` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `125` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `126` → （名称未还原，见 EXE_ENUMS.md）
- `127` → （名称未还原，见 EXE_ENUMS.md）
- `259` → （名称未还原，见 EXE_ENUMS.md）
- `43` → （名称未还原，见 EXE_ENUMS.md）
- `215` → （名称未还原，见 EXE_ENUMS.md）
- `214` → （名称未还原，见 EXE_ENUMS.md）
- `170` → （名称未还原，见 EXE_ENUMS.md）
- `11` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `39` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `129` → （名称未还原，见 EXE_ENUMS.md）
- `263` → （名称未还原，见 EXE_ENUMS.md）
- `13` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `58` → （名称未还原，见 EXE_ENUMS.md）
- `246` → （名称未还原，见 EXE_ENUMS.md）
- `248` → （名称未还原，见 EXE_ENUMS.md）
- `128` → （名称未还原，见 EXE_ENUMS.md）
- `241` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `242` → （名称未还原，见 EXE_ENUMS.md）
- `37` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `176` → （名称未还原，见 EXE_ENUMS.md）
- `182` → （名称未还原，见 EXE_ENUMS.md）
- `175` → （名称未还原，见 EXE_ENUMS.md）
- `181` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `500` → （名称未还原，见 EXE_ENUMS.md）
- `164` → （名称未还原，见 EXE_ENUMS.md）
- `165` → （名称未还原，见 EXE_ENUMS.md）
- `167` → （名称未还原，见 EXE_ENUMS.md）
- `166` → （名称未还原，见 EXE_ENUMS.md）
- `250` → （名称未还原，见 EXE_ENUMS.md）
- `168` → （名称未还原，见 EXE_ENUMS.md）
- `188` → （名称未还原，见 EXE_ENUMS.md）
- `187` → （名称未还原，见 EXE_ENUMS.md）
- `130` → （名称未还原，见 EXE_ENUMS.md）
- `131` → （名称未还原，见 EXE_ENUMS.md）
- `132` → （名称未还原，见 EXE_ENUMS.md）
- `133` → （名称未还原，见 EXE_ENUMS.md）
- `134` → （名称未还原，见 EXE_ENUMS.md）
- `252` → （名称未还原，见 EXE_ENUMS.md）
- `135` → （名称未还原，见 EXE_ENUMS.md）
- `194` → （名称未还原，见 EXE_ENUMS.md）
- `193` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）
- `45` → （名称未还原，见 EXE_ENUMS.md）
- `46` → （名称未还原，见 EXE_ENUMS.md）
- `47` → （名称未还原，见 EXE_ENUMS.md）
- `48` → （名称未还原，见 EXE_ENUMS.md）
- `49` → （名称未还原，见 EXE_ENUMS.md）
- `59` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `136` → （名称未还原，见 EXE_ENUMS.md）
- `137` → （名称未还原，见 EXE_ENUMS.md）
- `138` → （名称未还原，见 EXE_ENUMS.md）
- `139` → （名称未还原，见 EXE_ENUMS.md）
- `140` → （名称未还原，见 EXE_ENUMS.md）
- `254` → （名称未还原，见 EXE_ENUMS.md）
- `141` → （名称未还原，见 EXE_ENUMS.md）
- `200` → （名称未还原，见 EXE_ENUMS.md）
- `199` → （名称未还原，见 EXE_ENUMS.md）
- `142` → （名称未还原，见 EXE_ENUMS.md）
- `143` → （名称未还原，见 EXE_ENUMS.md）
- `144` → （名称未还原，见 EXE_ENUMS.md）
- `145` → （名称未还原，见 EXE_ENUMS.md）
- `146` → （名称未还原，见 EXE_ENUMS.md）
- `256` → （名称未还原，见 EXE_ENUMS.md）
- `147` → （名称未还原，见 EXE_ENUMS.md）
- `206` → （名称未还原，见 EXE_ENUMS.md）
- `205` → （名称未还原，见 EXE_ENUMS.md）
- `148` → （名称未还原，见 EXE_ENUMS.md）
- `149` → （名称未还原，见 EXE_ENUMS.md）
- `150` → （名称未还原，见 EXE_ENUMS.md）
- `151` → （名称未还原，见 EXE_ENUMS.md）
- `152` → （名称未还原，见 EXE_ENUMS.md）
- `258` → （名称未还原，见 EXE_ENUMS.md）
- `153` → （名称未还原，见 EXE_ENUMS.md）
- `212` → （名称未还原，见 EXE_ENUMS.md）
- `211` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `154` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `155` → （名称未还原，见 EXE_ENUMS.md）
- `156` → （名称未还原，见 EXE_ENUMS.md）
- `44` → （名称未还原，见 EXE_ENUMS.md）
- `260` → （名称未还原，见 EXE_ENUMS.md）
- `218` → （名称未还原，见 EXE_ENUMS.md）
- `217` → （名称未还原，见 EXE_ENUMS.md）

### `mdnj`（85 个值，定义于 input/editor.exe builder function 0x140030570 (property mdnj set at 0x1400309d5)）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `157` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `100` → （名称未还原，见 EXE_ENUMS.md）
- `245` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `239` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `243` → （名称未还原，见 EXE_ENUMS.md）
- `240` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `172` → （名称未还原，见 EXE_ENUMS.md）
- `173` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `55` → （名称未还原，见 EXE_ENUMS.md）
- `264` → （名称未还原，见 EXE_ENUMS.md）
- `247` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `178` → （名称未还原，见 EXE_ENUMS.md）
- `179` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `501` → （名称未还原，见 EXE_ENUMS.md）
- `249` → （名称未还原，见 EXE_ENUMS.md）
- `184` → （名称未还原，见 EXE_ENUMS.md）
- `185` → （名称未还原，见 EXE_ENUMS.md）
- `101` → （名称未还原，见 EXE_ENUMS.md）
- `102` → （名称未还原，见 EXE_ENUMS.md）
- `103` → （名称未还原，见 EXE_ENUMS.md）
- `104` → （名称未还原，见 EXE_ENUMS.md）
- `105` → （名称未还原，见 EXE_ENUMS.md）
- `251` → （名称未还原，见 EXE_ENUMS.md）
- `106` → （名称未还原，见 EXE_ENUMS.md）
- `190` → （名称未还原，见 EXE_ENUMS.md）
- `191` → （名称未还原，见 EXE_ENUMS.md）
- `221` → （名称未还原，见 EXE_ENUMS.md）
- `222` → （名称未还原，见 EXE_ENUMS.md）
- `224` → （名称未还原，见 EXE_ENUMS.md）
- `223` → （名称未还原，见 EXE_ENUMS.md）
- `225` → （名称未还原，见 EXE_ENUMS.md）
- `261` → （名称未还原，见 EXE_ENUMS.md）
- `226` → （名称未还原，见 EXE_ENUMS.md）
- `228` → （名称未还原，见 EXE_ENUMS.md）
- `229` → （名称未还原，见 EXE_ENUMS.md）
- `107` → （名称未还原，见 EXE_ENUMS.md）
- `108` → （名称未还原，见 EXE_ENUMS.md）
- `109` → （名称未还原，见 EXE_ENUMS.md）
- `110` → （名称未还原，见 EXE_ENUMS.md）
- `111` → （名称未还原，见 EXE_ENUMS.md）
- `253` → （名称未还原，见 EXE_ENUMS.md）
- `112` → （名称未还原，见 EXE_ENUMS.md）
- `196` → （名称未还原，见 EXE_ENUMS.md）
- `197` → （名称未还原，见 EXE_ENUMS.md）
- `113` → （名称未还原，见 EXE_ENUMS.md）
- `114` → （名称未还原，见 EXE_ENUMS.md）
- `115` → （名称未还原，见 EXE_ENUMS.md）
- `116` → （名称未还原，见 EXE_ENUMS.md）
- `117` → （名称未还原，见 EXE_ENUMS.md）
- `255` → （名称未还原，见 EXE_ENUMS.md）
- `118` → （名称未还原，见 EXE_ENUMS.md）
- `202` → （名称未还原，见 EXE_ENUMS.md）
- `203` → （名称未还原，见 EXE_ENUMS.md）
- `119` → （名称未还原，见 EXE_ENUMS.md）
- `120` → （名称未还原，见 EXE_ENUMS.md）
- `121` → （名称未还原，见 EXE_ENUMS.md）
- `122` → （名称未还原，见 EXE_ENUMS.md）
- `123` → （名称未还原，见 EXE_ENUMS.md）
- `257` → （名称未还原，见 EXE_ENUMS.md）
- `124` → （名称未还原，见 EXE_ENUMS.md）
- `208` → （名称未还原，见 EXE_ENUMS.md）
- `209` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `125` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `126` → （名称未还原，见 EXE_ENUMS.md）
- `127` → （名称未还原，见 EXE_ENUMS.md）
- `259` → （名称未还原，见 EXE_ENUMS.md）
- `43` → （名称未还原，见 EXE_ENUMS.md）
- `214` → （名称未还原，见 EXE_ENUMS.md）
- `215` → （名称未还原，见 EXE_ENUMS.md）
- `170` → （名称未还原，见 EXE_ENUMS.md）

### `minimum_stadium_condition`（5 个值，定义于 format\rule group\advanced\comp.xml）

- `very_good` → Very Good
- `good` → Good
- `average` → Average
- `poor` → Poor
- `very_poor` → Very Poor

### `mj+c`（179 个值，定义于 input/editor.exe builder function 0x14002fc50 (cmp ebp,0x6d6a2b63 @0x1400304d8)）

- `1` → （名称未还原，见 EXE_ENUMS.md）
- `157` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `100` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `55` → （名称未还原，见 EXE_ENUMS.md）
- `264` → （名称未还原，见 EXE_ENUMS.md）
- `245` → （名称未还原，见 EXE_ENUMS.md）
- `247` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `239` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `243` → （名称未还原，见 EXE_ENUMS.md）
- `240` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `173` → （名称未还原，见 EXE_ENUMS.md）
- `179` → （名称未还原，见 EXE_ENUMS.md）
- `172` → （名称未还原，见 EXE_ENUMS.md）
- `178` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `501` → （名称未还原，见 EXE_ENUMS.md）
- `101` → （名称未还原，见 EXE_ENUMS.md）
- `159` → （名称未还原，见 EXE_ENUMS.md）
- `160` → （名称未还原，见 EXE_ENUMS.md）
- `162` → （名称未还原，见 EXE_ENUMS.md）
- `161` → （名称未还原，见 EXE_ENUMS.md）
- `249` → （名称未还原，见 EXE_ENUMS.md）
- `163` → （名称未还原，见 EXE_ENUMS.md）
- `185` → （名称未还原，见 EXE_ENUMS.md）
- `184` → （名称未还原，见 EXE_ENUMS.md）
- `102` → （名称未还原，见 EXE_ENUMS.md）
- `103` → （名称未还原，见 EXE_ENUMS.md）
- `104` → （名称未还原，见 EXE_ENUMS.md）
- `105` → （名称未还原，见 EXE_ENUMS.md）
- `251` → （名称未还原，见 EXE_ENUMS.md）
- `106` → （名称未还原，见 EXE_ENUMS.md）
- `191` → （名称未还原，见 EXE_ENUMS.md）
- `190` → （名称未还原，见 EXE_ENUMS.md）
- `221` → （名称未还原，见 EXE_ENUMS.md）
- `222` → （名称未还原，见 EXE_ENUMS.md）
- `224` → （名称未还原，见 EXE_ENUMS.md）
- `223` → （名称未还原，见 EXE_ENUMS.md）
- `225` → （名称未还原，见 EXE_ENUMS.md）
- `261` → （名称未还原，见 EXE_ENUMS.md）
- `226` → （名称未还原，见 EXE_ENUMS.md）
- `229` → （名称未还原，见 EXE_ENUMS.md）
- `228` → （名称未还原，见 EXE_ENUMS.md）
- `107` → （名称未还原，见 EXE_ENUMS.md）
- `108` → （名称未还原，见 EXE_ENUMS.md）
- `109` → （名称未还原，见 EXE_ENUMS.md）
- `110` → （名称未还原，见 EXE_ENUMS.md）
- `111` → （名称未还原，见 EXE_ENUMS.md）
- `253` → （名称未还原，见 EXE_ENUMS.md）
- `112` → （名称未还原，见 EXE_ENUMS.md）
- `197` → （名称未还原，见 EXE_ENUMS.md）
- `196` → （名称未还原，见 EXE_ENUMS.md）
- `113` → （名称未还原，见 EXE_ENUMS.md）
- `114` → （名称未还原，见 EXE_ENUMS.md）
- `115` → （名称未还原，见 EXE_ENUMS.md）
- `116` → （名称未还原，见 EXE_ENUMS.md）
- `117` → （名称未还原，见 EXE_ENUMS.md）
- `255` → （名称未还原，见 EXE_ENUMS.md）
- `118` → （名称未还原，见 EXE_ENUMS.md）
- `203` → （名称未还原，见 EXE_ENUMS.md）
- `202` → （名称未还原，见 EXE_ENUMS.md）
- `119` → （名称未还原，见 EXE_ENUMS.md）
- `120` → （名称未还原，见 EXE_ENUMS.md）
- `121` → （名称未还原，见 EXE_ENUMS.md）
- `122` → （名称未还原，见 EXE_ENUMS.md）
- `123` → （名称未还原，见 EXE_ENUMS.md）
- `257` → （名称未还原，见 EXE_ENUMS.md）
- `124` → （名称未还原，见 EXE_ENUMS.md）
- `209` → （名称未还原，见 EXE_ENUMS.md）
- `208` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `125` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `126` → （名称未还原，见 EXE_ENUMS.md）
- `127` → （名称未还原，见 EXE_ENUMS.md）
- `259` → （名称未还原，见 EXE_ENUMS.md）
- `43` → （名称未还原，见 EXE_ENUMS.md）
- `215` → （名称未还原，见 EXE_ENUMS.md）
- `214` → （名称未还原，见 EXE_ENUMS.md）
- `170` → （名称未还原，见 EXE_ENUMS.md）
- `11` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `39` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `129` → （名称未还原，见 EXE_ENUMS.md）
- `263` → （名称未还原，见 EXE_ENUMS.md）
- `13` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `58` → （名称未还原，见 EXE_ENUMS.md）
- `246` → （名称未还原，见 EXE_ENUMS.md）
- `248` → （名称未还原，见 EXE_ENUMS.md）
- `128` → （名称未还原，见 EXE_ENUMS.md）
- `241` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `242` → （名称未还原，见 EXE_ENUMS.md）
- `37` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `176` → （名称未还原，见 EXE_ENUMS.md）
- `182` → （名称未还原，见 EXE_ENUMS.md）
- `175` → （名称未还原，见 EXE_ENUMS.md）
- `181` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `500` → （名称未还原，见 EXE_ENUMS.md）
- `164` → （名称未还原，见 EXE_ENUMS.md）
- `165` → （名称未还原，见 EXE_ENUMS.md）
- `167` → （名称未还原，见 EXE_ENUMS.md）
- `166` → （名称未还原，见 EXE_ENUMS.md）
- `250` → （名称未还原，见 EXE_ENUMS.md）
- `168` → （名称未还原，见 EXE_ENUMS.md）
- `188` → （名称未还原，见 EXE_ENUMS.md）
- `187` → （名称未还原，见 EXE_ENUMS.md）
- `130` → （名称未还原，见 EXE_ENUMS.md）
- `131` → （名称未还原，见 EXE_ENUMS.md）
- `132` → （名称未还原，见 EXE_ENUMS.md）
- `133` → （名称未还原，见 EXE_ENUMS.md）
- `134` → （名称未还原，见 EXE_ENUMS.md）
- `252` → （名称未还原，见 EXE_ENUMS.md）
- `135` → （名称未还原，见 EXE_ENUMS.md）
- `194` → （名称未还原，见 EXE_ENUMS.md）
- `193` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）
- `45` → （名称未还原，见 EXE_ENUMS.md）
- `46` → （名称未还原，见 EXE_ENUMS.md）
- `47` → （名称未还原，见 EXE_ENUMS.md）
- `48` → （名称未还原，见 EXE_ENUMS.md）
- `49` → （名称未还原，见 EXE_ENUMS.md）
- `59` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `136` → （名称未还原，见 EXE_ENUMS.md）
- `137` → （名称未还原，见 EXE_ENUMS.md）
- `138` → （名称未还原，见 EXE_ENUMS.md）
- `139` → （名称未还原，见 EXE_ENUMS.md）
- `140` → （名称未还原，见 EXE_ENUMS.md）
- `254` → （名称未还原，见 EXE_ENUMS.md）
- `141` → （名称未还原，见 EXE_ENUMS.md）
- `200` → （名称未还原，见 EXE_ENUMS.md）
- `199` → （名称未还原，见 EXE_ENUMS.md）
- `142` → （名称未还原，见 EXE_ENUMS.md）
- `143` → （名称未还原，见 EXE_ENUMS.md）
- `144` → （名称未还原，见 EXE_ENUMS.md）
- `145` → （名称未还原，见 EXE_ENUMS.md）
- `146` → （名称未还原，见 EXE_ENUMS.md）
- `256` → （名称未还原，见 EXE_ENUMS.md）
- `147` → （名称未还原，见 EXE_ENUMS.md）
- `206` → （名称未还原，见 EXE_ENUMS.md）
- `205` → （名称未还原，见 EXE_ENUMS.md）
- `148` → （名称未还原，见 EXE_ENUMS.md）
- `149` → （名称未还原，见 EXE_ENUMS.md）
- `150` → （名称未还原，见 EXE_ENUMS.md）
- `151` → （名称未还原，见 EXE_ENUMS.md）
- `152` → （名称未还原，见 EXE_ENUMS.md）
- `258` → （名称未还原，见 EXE_ENUMS.md）
- `153` → （名称未还原，见 EXE_ENUMS.md）
- `212` → （名称未还原，见 EXE_ENUMS.md）
- `211` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `154` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `155` → （名称未还原，见 EXE_ENUMS.md）
- `156` → （名称未还原，见 EXE_ENUMS.md）
- `44` → （名称未还原，见 EXE_ENUMS.md）
- `260` → （名称未还原，见 EXE_ENUMS.md）
- `218` → （名称未还原，见 EXE_ENUMS.md）
- `217` → （名称未还原，见 EXE_ENUMS.md）
- `63` → （名称未还原，见 EXE_ENUMS.md）
- `62` → （名称未还原，见 EXE_ENUMS.md）

### `msst`（14 个值，定义于 enums.xml）

- `0` → Not Set
- `26` → First Team
- `23` → Reserve Team
- `4` → U25 Team
- `5` → U23 Team
- `21` → U22 Team
- `6` → U21 Team
- `7` → U20 Team
- `8` → U19 Team
- `27` → U19 B Team
- `9` → U18 Team
- `28` → U18 B Team
- `10` → U17 Team
- `11` → U16 Team

### `mtrl`（15 个值，定义于 enums.xml）

- `extra_time` → Extra Time
- `pen` → Penalties
- `abba_pen_format` → A-B-B-A Penalty Format
- `silver_goal` → Silver Goal
- `golden_goal` → Golden Goal
- `away_goals_after_90_mins` → Away Goals After 90 Min
- `away_goals_after_extra_time` → Away Goals After Extra Time
- `away_goals` → Away Goals After 90 Min and Extra Time
- `5_min_extra_time` → Use 5 Mins Of Extra Time
- `higher_league_position_wins` → Team In Higher Position In The League Wins If Draw
- `higher_league_position_wins_after_et` → Team In Higher Position In The League Wins If Drawn After Extra Time
- `higher_seed_wins` → Team With Higher Seed Wins If Draw
- `10_yards_for_dissent` → Uses 10 Yards Penalty For Dissent Rule
- `away_team_through_in_1st_leg_if_win_by_2` → Away Team Wins In 1st Leg If They Win By 2 Goals
- `allow_cancelling_of_extra_time` → Allow Arranging Of Extra Time

### `mtsl`（2 个值，定义于 enums.xml）

- `None` → Match Squad Rules
- `None` → Playing 11 Rules

### `news_type`（5 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `competition_squad` → Competition Squad
- `season_roster` → Season Roster
- `players_eligible_for_first_team_only` → Players Eligible For First Team Only
- `players_eligible_for_first_team_and_b_club` → Players Eligible For First Team And B Club
- `players_to_treat_as_non_foreign` → Players To Treat As Non-Foreign

### `next_stage_flags`（2 个值，定义于 format\rule group\advanced\league.xml）

- `dont_check_stage_name` → Don't Check For Matching Stage Name
- `non_promoted_teams_can_play_in_playoff` → Non-Promoted Teams Can Play In Playoff

### `nprl`（44 个值，定义于 input/editor.exe builder function 0x140030eb0 (property nprl set at 0x14003127f)）

- `0` → None
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `4096` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `68719476736` → （名称未还原，见 EXE_ENUMS.md）
- `274877906944` → （名称未还原，见 EXE_ENUMS.md）
- `17592186044416` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `16384` → （名称未还原，见 EXE_ENUMS.md）
- `16777216` → （名称未还原，见 EXE_ENUMS.md）
- `536870912` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `32768` → （名称未还原，见 EXE_ENUMS.md）
- `65536` → （名称未还原，见 EXE_ENUMS.md）
- `268435456` → （名称未还原，见 EXE_ENUMS.md）
- `8589934592` → （名称未还原，见 EXE_ENUMS.md）
- `34359738368` → （名称未还原，见 EXE_ENUMS.md）
- `137438953472` → （名称未还原，见 EXE_ENUMS.md）
- `549755813888` → （名称未还原，见 EXE_ENUMS.md）
- `70368744177664` → （名称未还原，见 EXE_ENUMS.md）
- `140737488355328` → （名称未还原，见 EXE_ENUMS.md）
- `1125899906842624` → （名称未还原，见 EXE_ENUMS.md）
- `64` → （名称未还原，见 EXE_ENUMS.md）
- `128` → （名称未还原，见 EXE_ENUMS.md）
- `512` → （名称未还原，见 EXE_ENUMS.md）
- `131072` → （名称未还原，见 EXE_ENUMS.md）
- `134217728` → （名称未还原，见 EXE_ENUMS.md）
- `562949953421312` → （名称未还原，见 EXE_ENUMS.md）
- `1073741824` → （名称未还原，见 EXE_ENUMS.md）
- `4294967296` → （名称未还原，见 EXE_ENUMS.md）
- `4398046511104` → （名称未还原，见 EXE_ENUMS.md）
- `8796093022208` → （名称未还原，见 EXE_ENUMS.md）
- `35184372088832` → （名称未还原，见 EXE_ENUMS.md）
- `281474976710656` → （名称未还原，见 EXE_ENUMS.md）
- `1024` → （名称未还原，见 EXE_ENUMS.md）
- `2048` → （名称未还原，见 EXE_ENUMS.md）
- `262144` → （名称未还原，见 EXE_ENUMS.md）
- `524288` → （名称未还原，见 EXE_ENUMS.md）
- `1048576` → （名称未还原，见 EXE_ENUMS.md）
- `2147483648` → （名称未还原，见 EXE_ENUMS.md）
- `1099511627776` → （名称未还原，见 EXE_ENUMS.md）
- `2199023255552` → （名称未还原，见 EXE_ENUMS.md）

### `nstr`（36 个值，定义于 enums.xml）

- `home` → Home
- `national` → National
- `u21_national` → U21 National
- `neutral` → Neutral
- `host` → Host
- `ask_competition` → Ask Competition Neutral
- `ask_competition_2` → Ask Competition Neutral 2
- `ask_competition_excluding_home_stadium` → Ask Competition Neutral (Exclude Home)
- `ask_competition_home` → Ask Competition Home
- `stadium_0` → Stadium 0
- `stadium_1` → Stadium 1
- `stadium_2` → Stadium 2
- `stadium_3` → Stadium 3
- `stadium_4` → Stadium 4
- `stadium_5` → Stadium 5
- `stadium_6` → Stadium 6
- `stadium_7` → Stadium 7
- `stadium_8` → Stadium 8
- `stadium_9` → Stadium 9
- `stadium_10` → Stadium 10
- `stadium_11` → Stadium 11
- `stadium_12` → Stadium 12
- `stadium_13` → Stadium 13
- `stadium_14` → Stadium 14
- `stadium_15` → Stadium 15
- `u19_national` → U19 National
- `league_stadium_1` → League Stage Stadium 1
- `league_stadium_2` → League Stage Stadium 2
- `league_stadium_3` → League Stage Stadium 3
- `host_nation_and_team_in_same_group` → Host Nation Stadium From Team In Same Group
- `host_nation_and_team_in_same_comp` → Host Nation Stadium From Team In Competition
- `main_team_stadium` → Main Team Stadium
- `reserve_team_stadium` → Reserve Team Stadium
- `youth_team_stadium` → Youth Team Stadium
- `same_cup_seeds_in_same_stadium` → Same Seed Teams Play in Same Stadium
- `neutral_unless_shared_stadium` → Neutral Stadium Unless Shared Stadium

### `ntin`（11 个值，定义于 format\database\person.xml）

- `0` → No info
- `85` → Born In Nation
- `84` → Relative Born In Nation
- `80` → Eligible For Nation
- `86` → Not Eligible For Nation
- `81` → Has Played For Nation
- `87` → Gained Citizenship Through Relative
- `88` → Gained Citizenship But Not Eligible For Nation Yet
- `82` → Gained Citizenship But Treated As Foreign
- `89` → Gained Citizenship And Declared For Nation
- `90` → Gained Citizenship Through Relative But Not Eligible For Nation Yet

### `ovrl`（45 个值，定义于 input/editor.exe builder function 0x140030a70 (property ovrl set at 0x140030e71)）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `4096` → （名称未还原，见 EXE_ENUMS.md）
- `16384` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `68719476736` → （名称未还原，见 EXE_ENUMS.md）
- `4503599627370496` → （名称未还原，见 EXE_ENUMS.md）
- `274877906944` → （名称未还原，见 EXE_ENUMS.md）
- `17592186044416` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `16777216` → （名称未还原，见 EXE_ENUMS.md）
- `536870912` → （名称未还原，见 EXE_ENUMS.md）
- `2251799813685248` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `32768` → （名称未还原，见 EXE_ENUMS.md）
- `8589934592` → （名称未还原，见 EXE_ENUMS.md）
- `34359738368` → （名称未还原，见 EXE_ENUMS.md）
- `549755813888` → （名称未还原，见 EXE_ENUMS.md）
- `268435456` → （名称未还原，见 EXE_ENUMS.md）
- `70368744177664` → （名称未还原，见 EXE_ENUMS.md）
- `64` → （名称未还原，见 EXE_ENUMS.md）
- `1073741824` → （名称未还原，见 EXE_ENUMS.md）
- `8796093022208` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `65536` → （名称未还原，见 EXE_ENUMS.md）
- `131072` → （名称未还原，见 EXE_ENUMS.md）
- `128` → （名称未还原，见 EXE_ENUMS.md）
- `134217728` → （名称未还原，见 EXE_ENUMS.md）
- `4398046511104` → （名称未还原，见 EXE_ENUMS.md）
- `35184372088832` → （名称未还原，见 EXE_ENUMS.md）
- `512` → （名称未还原，见 EXE_ENUMS.md）
- `137438953472` → （名称未还原，见 EXE_ENUMS.md）
- `2199023255552` → （名称未还原，见 EXE_ENUMS.md）
- `4294967296` → （名称未还原，见 EXE_ENUMS.md）
- `2147483648` → （名称未还原，见 EXE_ENUMS.md）
- `1024` → （名称未还原，见 EXE_ENUMS.md）
- `1099511627776` → （名称未还原，见 EXE_ENUMS.md）
- `2048` → （名称未还原，见 EXE_ENUMS.md）
- `262144` → （名称未还原，见 EXE_ENUMS.md）
- `524288` → （名称未还原，见 EXE_ENUMS.md）
- `1048576` → （名称未还原，见 EXE_ENUMS.md）
- `140737488355328` → （名称未还原，见 EXE_ENUMS.md）
- `1125899906842624` → （名称未还原，见 EXE_ENUMS.md）
- `281474976710656` → （名称未还原，见 EXE_ENUMS.md）

### `pdrs`（8 个值，定义于 enums.xml）

- `1` → Match Fixing
- `2` → Crowd Disorder
- `5` → Fielding Ineligible Player
- `6` → Violation of Budget Rules
- `7` → Financial Mismanagement
- `8` → Forfeiting Match
- `9` → Breaking Match Day Squad Rules
- `10` → Administration

### `period`（7 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `month_to_month` → Month to month
- `season` → 1 season
- `2_seasons` → 2 seasons
- `3_seasons` → 3 seasons
- `4_seasons` → 4 seasons
- `calender` → Calendar Year
- `financial_year` → Financial Year

### `pfms`（32 个值，定义于 input/editor.exe formation builder VA 0x141cf6580 (list_type 0; called with key pfms at 0x14000fc6c)）

- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `28` → （名称未还原，见 EXE_ENUMS.md）
- `29` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `33` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `40` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）

### `plac`（12 个值，定义于 format\database\person.xml）

- `1` → Winner
- `2` → Runner-Up
- `3` → Third Place
- `4` → Fourth Place
- `5` → Playoff Winner
- `6` → Reached Playoffs
- `50` → Relegated
- `51` → Senior Club Debut
- `52` → Promoted
- `53` → First Senior Club Goal
- `54` → Winning Goalscorer in Final
- `56` → Saved Team From Relegation

### `player_type`（1 个值，定义于 format\rule group\advanced\comp.xml）

- `checkatrade` → [%comp#1-long] Rule

### `playoff_flags`（1 个值，定义于 format\rule group\advanced\league.xml）

- `teams_with_fewer_goals_play_at_home` → Team With Fewer Goals Plays At Home First

### `posm`（15 个值，定义于 enums.xml）

- `1` → Goalkeeper
- `2` → Sweeper
- `4` → Defender Right
- `8` → Defender Left
- `16` → Defender Central
- `32` → Wing Back Right
- `64` → Wing Back Left
- `128` → Defensive Midfielder
- `256` → Midfielder Right
- `512` → Midfielder Left
- `1024` → Midfielder Central
- `2048` → Attacking Midfielder Right
- `4096` → Attacking Midfielder Left
- `8192` → Attacking Midfielder Central
- `16384` → Striker

### `ppty`（5 个值，定义于 format\database\nation.xml）

- `1` → All
- `2` → Foreigners
- `3` → Players
- `4` → Non Players
- `5` → Other Staff

### `prec`（10 个值，定义于 format\rule group\advanced\database test\stadium test.xml）

- `0` → Dry
- `1` → Wet
- `2` → Drizzle
- `3` → Shower
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `5` → Down Pour
- `6` → Sleet
- `7` → Hail
- `8` → Light Snow
- `9` → Heavy Snow

### `prio`（10 个值，定义于 enums.xml）

- `friendly` → Friendly
- `league_low` → Domestic League - Low
- `national_cup_low` → Domestic Cup - Low
- `league_high` → Domestic League - High
- `national_cup_high` → Domestic Cup - High
- `continental_cup_low` → Continental Cup - Low
- `continental_cup_high` → Continental Cup - High
- `international_friendly` → International Friendly
- `international` → International
- `highest` → Highest

### `proe`（4 个值，定义于 format\database\person.xml）

- `2` → Fluent
- `3` → Good
- `4` → Basic
- `5` → None

### `professional_status`（3 个值，定义于 format\rule group\advanced\comp.xml）

- `professional` → Professional
- `semi_pro` → Semi Professional
- `amateur` → Amateur

### `psty`（7 个值，定义于 enums.xml）

- `2` → Player
- `1` → Non Player
- `3` → Player / Non Player
- `4` → Official
- `5` → Retired Person
- `6` → Journalist
- `18` → Agent

### `pyiv`（3 个值，定义于 format\database\club.xml）

- `1` → Monthly
- `6` → 6 Monthly
- `12` → 12 Monthly

### `pzty`（19 个值，定义于 format\rule group\advanced\database test\club test.xml）

- `0` → Initial TV Money
- `1` → Match Win
- `2` → Match Draw
- `3` → Round Appearance
- `4` → Round Win
- `5` → Round Defeat
- `6` → Final Ranking Prize
- `7` → Stage Winner Prize
- `8` → Final TV Money
- `9` → Participation Money
- `10` → Parachute Money
- `11` → Offensive Table Money
- `12` → League Position
- `13` → Fair Play Prize
- `14` → Domestic Champion Knocked Out Consolation
- `15` → Solidarity Payment
- `16` → Halfway Prize Money
- `17` → Allocation Money Award
- `18` → TV Money For Match

### `qualification`（3 个值，定义于 format\rule group\advanced\cont cup qual rules.xml）

- `winner_qualifies_only` → Only winner qualifies
- `runner_up_can_qualify` → Runner-up can qualify
- `no_team_qualifies` → No team qualifies

### `qualified_type`（8 个值，定义于 format\rule group\advanced\comp.xml）

- `hidden` → Hidden
- `host_nation` → Host Nation
- `past_winner` → Past Winner
- `continental_qualifier` → Continental Qualifier
- `qualified` → Qualified
- `hidden_send_news` → Hidden Send News
- `promotion` → Promotion
- `relegation` → Relegation

### `ranked_team_info`（14 个值，定义于 format\rule group\advanced\cont cup qual rules.xml）

- `league_position` → League Position
- `cup_winner` → Cup Winner
- `cup_runner_up` → Cup Runners-Up
- `opening_stage_winner` → Opening Stage Winner
- `closing_stage_winner` → Closing Stage Winner
- `closing_stage_runner_up` → Closing Stage Runners-Up
- `champions` → Champions
- `league_performance` → League Performance
- `phase_1_winner` → Phase 1 Winner
- `phase_2_winner` → Phase 2 Winner
- `cup_performance` → Cup Performance
- `calendar_league_performance` → Calendar League Performance
- `cont_cup_playoff_winner` → Continental Cup Playoff Winner
- `aus_champ_winner` → Australian A-League Champions

### `rati`（5 个值，定义于 format\database\club.xml）

- `-1` → None
- `-2` → Limited
- `6` → High profile only
- `12` → Fairly high profile
- `18` → Most players

### `red_card_rule`（11 个值，定义于 format\rule group\advanced\discipline rules.xml）

- `x_match_per_red_card` → Fixed Number Games Per Red Card
- `3_match_after_3_red_cards` → 3 Game Ban Per Red Card After 3 Reds
- `2_match_after_3_red_cards` → 2 Game Ban Per Red Card After 3 Reds
- `2_match_after_2_red_cards` → 2 Game Ban Per Red Card After 2 Reds
- `chinese_rules` → Chinese System
- `2_match_for_straight_red_else_1` → 2 Game Ban For Straight Red, Otherwise 1
- `x_match_per_red_card_so_far` → Fixed Number Games For Every Red Card Picked Up
- `2_match_after_1_red_card_inc_by_1` → 2 Game Ban For 1st Red Card, Then Increment By 1
- `x_minus_one_match_per_red_card_so_far` → 1 Game Ban For First 2 Red Cards, Then Increment By 1
- `x_match_per_red_card_so_far_perm_ban_after_3` → Fixed Number Games For Every Red Card Picked Up, Permenant Ban After 3rd Red; FR-BN: FM-19851; TONE: Informal; CHARLIMIT: None; REF-ID: n/a; NOTE: displayed on league rules page]
- `no_ban_after_red_card` → No Ban For Red Card

### `relegation_type`（2 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `1_division` → 1 division
- `2_division` → 2 divisions

### `reserve_league_flags`（2 个值，定义于 format\rule group\advanced\reserves.xml）

- `pick_teams_using_youth_setup` → Pick Teams Using Youth Setup Ratings
- `check_end_date_against_first_teams` → Limit End Date To Main Team Division End Date

### `reserve_leagues`（3 个值，定义于 format\rule group\basic reserve rules.xml）

- `shadow` → Use main team divisions
- `regional` → Use regional divisions
- `custom` → Custom divisions/cups

### `reserve_team_type`（1 个值，定义于 format\rule group\advanced\reserves.xml）

- `first_youth_team_disabled` → Disabled until needed

### `reserve_teams`（15 个值，定义于 format\rule group\advanced\reserves.xml）

- `create_reserves` → Reserves
- `create_b_teams` → B Teams
- `create_u23s` → U23s
- `create_u21s` → U21s
- `create_u20s` → U20s
- `create_u19s` → U19s
- `create_u18s` → U18s
- `create_u17s` → U17s
- `create_dutch_young_teams` → Dutch Young Teams
- `create_youth_u21_teams` → Youth (U21) Teams
- `create_2_teams` → Create 2 Teams
- `create_II_teams` → II Teams
- `create_teams_in_basic_detail` → Create Teams When Using Basic Detail
- `no_optional_reserve_teams` → Don't Allow Optional Reserve Teams
- `reserve_teams_use_main_team_stadium` → Reserve Teams Use Main Team Stadium

### `rrea`（3 个值，定义于 format\database\club.xml）

- `1` → Local
- `2` → Competitive
- `3` → Historic

### `rsnr`（4 个值，定义于 format\database\club.xml）

- `1` → Posthumous
- `2` → Legend
- `3` → Fans
- `4` → Famous

### `rstm`（16 个值，定义于 enums.xml）

- `16` → 2 Team
- `17` → 3 Team
- `14` → Amateur Team
- `3` → B Team
- `13` → C Team
- `15` → II Team
- `1` → Reserve Team
- `12` → U18 Team
- `37` → U18 B Team
- `11` → U19 Team
- `36` → U19 B Team
- `18` → U20 Team
- `10` → U21 Team
- `9` → U23 Team
- `30` → Dutch 'Jung' Team
- `21` → Youth U21 Team

### `rstt`（4 个值，定义于 enums.xml）

- `first_youth_team` → First Youth Team
- `second_youth_team` → Second Youth Team
- `first_youth_team_disabled` → First Youth Team (disabled until needed)
- `second_youth_team_disabled` → Second Youth Team (disabled until needed)

### `rsty`（7 个值，定义于 enums.xml）

- `reserves` → Reserves
- `u23` → U23s
- `u21` → U21s
- `u20` → U20s
- `u19` → U19s
- `u18` → U18s
- `youth_u21` → Youths (U21)

### `rtif`（21 个值，定义于 enums.xml）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `5` → （名称未还原，见 EXE_ENUMS.md）
- `6` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `9` → （名称未还原，见 EXE_ENUMS.md）
- `10` → （名称未还原，见 EXE_ENUMS.md）
- `11` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `13` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `17` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）

### `sanction_condition`（5 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `if_promoted` → If promoted
- `if_same_division` → If stay in same division
- `if_relegated` → If relegated
- `if_fail_wage_rise_rule` → If failed wage rise rule (wage increase from previous season)
- `if_expenditure_cap` → If failed expenditure cap rule

### `sckn`（4 个值，定义于 format\database\nation.xml）

- `0` → None
- `6` → Partial
- `12` → Good
- `18` → Full

### `seed_type`（2 个值，定义于 format\rule group\advanced\cup fate actions.xml）

- `higher_seeded` → Higher Seeded Team
- `lower_seeded` → Lower Seeded Team

### `seeding_method`（2 个值，定义于 format\rule group\basic cup settings.xml）

- `0` → Seeded By Division Reputation
- `1` → Random Teams

### `send_news`（1 个值，定义于 format\rule group\advanced\stage.xml）

- `chosen` → Chosen To Play In Competition

### `sequence`（32 个值，定义于 format\rule group\basic discipline rules.xml）

- `2_3_4` → 2, 3, 4, etc
- `2_4_6` → 2, 4, 6, etc
- `3_4_5_6_7` → 3, 4, 5, 6, etc
- `3_5_6_7_8` → 3, 5, 6, 7, etc
- `3_5_7_9` → 3, 5, 7, 9, etc
- `3_6_9` → 3, 6, 9, etc
- `4_5_6_7` → 4, 5, 6, 7, etc
- `4_6_7_8` → 4, 6, 7, 8, etc
- `4_6_8_10_12` → 4, 6, 8, 10, etc
- `4_7_9_10_11_12` → 4, 7, 9, 10, 11, etc
- `4_7_9_11` → 4, 7, 9, 11, etc
- `4_7_10_11` → 4, 7, 10, 11, etc
- `4_7_10_13` → 4, 7, 10, 13, etc
- `4_8_11_13_14` → 4, 8, 11, 13, 14, etc
- `4_8_12_16` → 4, 8, 12, 16, etc
- `4_8_12_15_17_18` → 4, 8, 12, 15, 17, 18, etc
- `5_7_9_11` → 5, 7, 9, 11, etc
- `5_8_10_12` → 5, 8, 10, 12, etc
- `5_8_11_14_17` → 5, 8, 11, 14, etc
- `5_9_12_14_15` → 5, 9, 12, 14, 15, etc
- `5_10_14_17_19_20` → 5, 10, 14, 17, 19, 20, etc
- `5_9_12_15` → 5, 9, 12, 15, etc
- `5_9_13_15` → 5, 9, 13, 15, etc
- `5_9_13_17` → 5, 9, 13, 17, etc
- `5_10_15` → 5, 10, 15, etc
- `6_12_18` → 6, 12, 18, etc
- `12_24_36` → 12, 24, 36, etc
- `15_30_44_58_72` → 15, 30, 44, 58, etc
- `16_32_48` → 16, 32, 48, etc
- `18_36_54` → 18, 36, 54, etc
- `20_32_42_51` → 20, 32, 42, 51, etc
- `4_7_10_12_14` → 4, 7, 10, 12, 14, etc

### `sfar`（10 个值，定义于 enums.xml）

- `send_teams_to_cont_cup_seedings` → Send teams to continental cup seedings
- `add_history_record` → Add History Record
- `process_league_finshed_into_records` → Process Finished League into Records
- `automatic_champion_without_playoff_when_inactive` → Champion Without Playoff When Inactive
- `check_average_points_fates` → Check Average Points Fates
- `comp_qualification` → Qualify Teams For Competition
- `add_cup_points` → Add Cup Points
- `set_update_date_after_stage_finish_day` → Set Update Day To Days After Stage Finish
- `move_teams_to_division` → Move Teams To Division Before Stage Is Created
- `set_league_fate` → Set League Fate

### `sffr`（3 个值，定义于 enums.xml）

- `home` → Home
- `neutral` → Neutral
- `stadium_0` → Stadium 0

### `sfms`（32 个值，定义于 input/editor.exe formation builder VA 0x141cf6580 (list_type 1; cmp ebp,0x73666d73 @0x141cf65a3)）

- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）
- `4` → （名称未还原，见 EXE_ENUMS.md）
- `7` → （名称未还原，见 EXE_ENUMS.md）
- `8` → （名称未还原，见 EXE_ENUMS.md）
- `12` → （名称未还原，见 EXE_ENUMS.md）
- `14` → （名称未还原，见 EXE_ENUMS.md）
- `15` → （名称未还原，见 EXE_ENUMS.md）
- `16` → （名称未还原，见 EXE_ENUMS.md）
- `18` → （名称未还原，见 EXE_ENUMS.md）
- `19` → （名称未还原，见 EXE_ENUMS.md）
- `20` → （名称未还原，见 EXE_ENUMS.md）
- `21` → （名称未还原，见 EXE_ENUMS.md）
- `22` → （名称未还原，见 EXE_ENUMS.md）
- `23` → （名称未还原，见 EXE_ENUMS.md）
- `24` → （名称未还原，见 EXE_ENUMS.md）
- `25` → （名称未还原，见 EXE_ENUMS.md）
- `26` → （名称未还原，见 EXE_ENUMS.md）
- `27` → （名称未还原，见 EXE_ENUMS.md）
- `28` → （名称未还原，见 EXE_ENUMS.md）
- `29` → （名称未还原，见 EXE_ENUMS.md）
- `30` → （名称未还原，见 EXE_ENUMS.md）
- `31` → （名称未还原，见 EXE_ENUMS.md）
- `32` → （名称未还原，见 EXE_ENUMS.md）
- `33` → （名称未还原，见 EXE_ENUMS.md）
- `34` → （名称未还原，见 EXE_ENUMS.md）
- `35` → （名称未还原，见 EXE_ENUMS.md）
- `36` → （名称未还原，见 EXE_ENUMS.md）
- `38` → （名称未还原，见 EXE_ENUMS.md）
- `40` → （名称未还原，见 EXE_ENUMS.md）
- `41` → （名称未还原，见 EXE_ENUMS.md）
- `42` → （名称未还原，见 EXE_ENUMS.md）

### `side`（4 个值，定义于 format\database\nation.xml）

- `0` → Not Set
- `1` → Left
- `2` → Right
- `4` → Central

### `smtr`（6 个值，定义于 enums.xml）

- `extra_time` → Extra Time
- `pen` → Penalties
- `abba_pen_format` → A-B-B-A Penalty Format
- `away_goals` → Away Goals
- `silver_goal` → Silver Goal
- `golden_goal` → Golden Goal

### `sort_rules`（2 个值，定义于 format\rule group\advanced\comp.xml）

- `capacity` → Capacity
- `random` → Random

### `sort_teams`（4 个值，定义于 format\rule group\advanced\cup fate actions.xml）

- `seeding` → Seeding (ascending)
- `desc_seeding` → Seeding (descending)
- `matches_this_round` → Matches In This Round
- `matches_all_rounds` → Matches In All Rounds

### `sour`（15 个值，定义于 format\database\club.xml）

- `2` → Chairperson
- `3` → CVA
- `1` → Bank
- `4` → PFA
- `5` → State
- `6` → Supporters Trust
- `7` → Gift Repayable Once Profitable
- `8` → Gift Repayable On Departure
- `9` → Gift Non-Repayable
- `10` → Loan Repayable On Promotion To Top Division
- `11` → Loan Repayable When Established In Top Division
- `12` → Director
- `13` → PIK Loan (Total amount of loan repayable on maturity)
- `14` → Lump Sum Paid On Promotion To Top Division
- `15` → Miscellaneous

### `spcd`（36 个值，定义于 enums.xml）

- `easter_saturday` → Easter Saturday
- `easter_sunday` → Easter Sunday
- `easter_monday` → Easter Monday
- `easter_tuesday` → Easter Tuesday
- `easter_thursday` → Easter Thursday
- `easter_friday` → Easter Friday
- `boxing_day` → Boxing Day
- `new_years_day` → New Year's Day
- `new_years_bank_holiday` → New Year's Bank Holiday
- `national_day_holiday` → National Day Holiday
- `epiphany` → Epiphany
- `ascension` → Ascension
- `rosh_hashanah` → Rosh Hashanah
- `pass_over` → Pass Over
- `yom_kippur` → Yom Kippur
- `ash_monday` → Ash Monday
- `whit_monday` → Whit Monday
- `eastern_orthodox_easter_saturday` → Easter Saturday (Eastern Orthodox)
- `eastern_orthodox_easter_sunday` → Easter Sunday (Eastern Orthodox)
- `eastern_orthodox_easter_monday` → Easter Monday (Eastern Orthodox)
- `eastern_orthodox_easter_tuesday` → Easter Tuesday (Eastern Orthodox)
- `eastern_orthodox_easter_thursday` → Easter Thursday (Eastern Orthodox)
- `eastern_orthodox_easter_friday` → Easter Friday (Eastern Orthodox)
- `eastern_orthodox_ascension` → Ascension (Eastern Orthodox)
- `eastern_orthodox_ash_monday` → Ash Monday (Eastern Orthodox)
- `international_march_1` → International - March - 1
- `international_march_2` → International - March - 2
- `international_june_1` → International - June - 1
- `international_june_2` → International - June - 2
- `international_september_1` → International - September - 1
- `international_september_2` → International - September - 2
- `international_october_1` → International - October - 1
- `international_october_2` → International - October - 2
- `international_november_1` → International - November - 1
- `international_november_2` → International - November - 2
- `european_champions_cup_final` → （名称未还原，见 EXE_ENUMS.md）

### `sqsl`（7 个值，定义于 enums.xml）

- `None` → Match Squad Rules
- `None` → Playing 11 Rules
- `None` → Starting 11 Rules
- `None` → Bench Rules
- `None` → Overall Squad Rules
- `None` → Season Rules
- `None` → Adjustment Rules

### `squad_number_rules_flag`（5 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `allow_any_numbers` → Allow any squad numbers
- `b_teams_use_1_to_11_numbers` → B teams use 1-11 numbers
- `players_on_month_to_month_contracts_cannot_be_registered` → Players On Month To Month Contracts Cannot Be Registered
- `allow_first_team_squad_numbers` → Allow first team squad numbers for reserve teams
- `optional_squad_numbers` → Squad numbers are optional

### `squad_reward_rules`（5 个值，定义于 format\rule group\advanced\nation.xml）

- `7483354` → Belarusian Highest League
- `7860000` → Israeli Foreign Registration Bonus
- `129558` → Polish League
- `130286` → Turkish Super League
- `463481` → Turkish 2. League

### `squad_selection_rules`（3 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `over_21_domestic_players_including_hk_macau_taipei_in_season` → Over-21 Domestic Players In Season (Including [%nation#1-nationality], [%nation#2-nationality] and [%nation#3-nationality])
- `foreign_players_registered_per_season` → Foreign Players In Season
- `foreign_players_except_hk_macau_taipei_in_season` → Foreign Players In Season (Except [%nation#1-nationality], [%nation#2-nationality] and [%nation#3-nationality])

### `squad_selection_value`（37 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `domestic_division` → Domestic Division
- `domestic_other_division` → Domestic Other Division
- `domestic_cup` → Domestic Cup [%number#1]
- `domestic_cup_2` → Domestic Cup [%number#1]
- `domestic_cup_3` → Domestic Cup [%number#1]
- `domestic_cup_4` → Domestic Cup [%number#1]
- `domestic_cup_5` → Domestic Cup [%number#1]
- `domestic_cup_6` → Domestic Cup [%number#1]
- `domestic_cup_7` → Domestic Cup [%number#1]
- `domestic_cup_8` → Domestic Cup [%number#1]
- `domestic_cup_9` → Domestic Cup [%number#1]
- `domestic_cup_10` → Domestic Cup [%number#1]
- `national_team` → National Team
- `fifa_world_club_cup` → World Club Cup
- `custom_competition` → Custom Competition
- `european_squad` → European squad
- `brazilian_state_league` → Brazilian State League
- `asian_champions_league_squad` → Asian Champions League squad
- `asian_asean_club_champ_squad` → Asian ASEAN Club Champ squad
- `asian_afc_cup_squad` → Asian AFC Cup squad
- `asian_president_cup_squad` → Asian President Cup squad
- `australian_a_league_squad` → Australian A League squad
- `oceania_club_championship_squad` → Oceania Club Championship squad
- `mls_squad` → MLS Squad
- `sudamerican_squad` → Sudamericana squad
- `libertadores_cup_squad` → Libertadores Cup squad
- `sam_recopa_squad` → Sam Recopa squad
- `mexican_first_league` → Mexican First League
- `peruvian_torneo_del_inca_squad` → Peruvian Torneo del Inca squad
- `all_star` → All-Star
- `locked_all_star_squad` → Locked All-Star Squad
- `available_for_first_team_only` → Players Eligible for First-Team Only
- `available_for_first_team_and_b_club` → Players Eligible for First-Team And B Club
- `squad_selection_deadline_dates` → Squad Selection Deadline Dates
- `treated_as_non_foreign` → Players Treated As Non-Foreign
- `u20_youth_super_cup` → U20 Youth Super Cup
- `invalid` → Invalid

### `srls`（7 个值，定义于 enums.xml）

- `best_of_3` → Best Of 3 Games, 2 Wins Needed
- `brazilian_best_of_3` → Best Of 3 Games, 6 Points Needed (3 pts for win, 1 for draw)
- `only_play_if_rankings_differ` → Only Play Cup Tie If Winner and Loser Rankings Differ (used in Dutch top flight)
- `best_losers_progress_to_next_round` → Best Losers Go To Next Round
- `players_cup_tied_if_signed_after_round` → Players Cup Tied If Not Signed Before First Match
- `use_3_and_1_points_for_results` → Use 3/1/0 Points Then Aggregate Goals If Equal
- `friendly_cannot_be_cancelled` → Don't allow friendly match to be cancelled

### `srrl`（43 个值，定义于 enums.xml）

- `goal_difference` → Goal Difference
- `goal_difference_own_match` → Goal Difference (For Matches Between Teams On Same Points)
- `goal_difference_home` → Goal Difference In Home Matches
- `goal_difference_away` → Goal Difference In Away Matches
- `goal_difference_in_previous_stage` → Goal Difference In Previous Stage
- `goals_for` → Goals For
- `goals_for_own_match` → Goals For (For Matches Between Teams On Same Points)
- `goals_for_home` → Goals For At Home
- `goals_for_away` → Goals For Away From Home
- `goals_for_away_in_previous_stage` → Goals For Away From Home In Previous Stage
- `goals_for_home_own_match` → Goals For At Home (For Matches Between Teams On Same Points)
- `goals_for_away_own_match` → Goals For Away From Home (For Matches Between Teams On Same Points)
- `goals_for_home_not_own_match` → Goals For At Home (For Overall Table Only)
- `goals_for_away_not_own_match` → Goals For Away From Home (For Overall Table Only)
- `goal_for_in_previous_stage` → Goal For In Previous Stage
- `goals_against` → Goals Against
- `games_won` → Games Won
- `goal_won_own_match` → Games Won (For Matches Between Teams On Same Points)
- `games_lost` → Games Lost
- `games_lost_at_home` → Games Lost At Home
- `own_match` → Matches Between Teams
- `own_match_when_finished` → Matches Between Teams (Once League Has Finished)
- `own_match_in_previous_stage` → Matches Between Teams in Previous Stage
- `games_won_away` → Games Won Away From Home
- `games_won_away_in_previous_stage` → Games Won Away From Home In Previous Stage
- `uefa_club_coefficient` → European Club Coefficient
- `seeding` → Team Seeding
- `last_league_position` → Previous League Position
- `number_yellow_cards` → Yellow Cards
- `number_red_cards` → Red Cards
- `position_in_previous_stage` → League Position In Previous Stage
- `home_record` → Home Record
- `away_record` → Away Record
- `last_year_history` → Last Year History
- `discipline_red_2_yellow_1` → Discipline Record (Red Card = 2, Yellow Card = 1)
- `discipline_red_3_yellow_1` → Discipline Record (Red Card = 3, Yellow Card = 1)
- `points_in_previous_stage` → League Points In Previous Stage
- `ranking_in_reserve_league` → Ranking In Reserve League
- `average_points` → Average Points
- `points` → Points
- `half_points` → Half Points
- `other_league_position` → League Position In Division
- `none` → Do Not Sort

### `ssel`（4 个值，定义于 enums.xml）

- `None` → Players Always Eligible
- `None` → Players Ineligible
- `None` → Players Cup-Tied
- `None` → Temporary Restrictions

### `ssfl`（42 个值，定义于 enums.xml）

- `do_not_send_news_on_start_day` → Do not send news on start day
- `do_not_send_news_on_end_day` → Do not send news on end day
- `allow_any_numbers` → Allow any squad numbers
- `registered_players_from_reserve_teams_can_play` → Registered players from reserve team can play
- `registered_players_from_other_teams_can_play` → Registered players from other teams can play
- `goalkeepers_must_have_1_13_or_25` → Goalkeepers must have [%number#1], [%number#2] and [%number#3]
- `goalkeepers_must_have_1_12_or_22` → Goalkeepers must have [%number#1], [%number#2] and [%number#3]
- `goalkeepers_must_have_1_13_or_22` → Goalkeepers must have [%number#1], [%number#2] and [%number#3]
- `goalkeepers_must_have_1_13_or_24` → Goalkeepers must have [%number#1], [%number#2] and [%number#3]
- `goalkeepers_must_have_1_16_30_or_40` → Goalkeepers must have 1, 16, 30 or 40
- `goalkeepers_must_have_1_16_40_or_50` → Goalkeepers must have 1, 16, 40 or 50
- `long_term_injured_players_dont_count` → Long term injuries don't need a number
- `b_teams_use_1_to_11_numbers` → B teams use 1-11 numbers
- `unregistered_players_are_waived` → Unregistered players are waived
- `remove_squad_registration_of_player_going_out_on_loan` → Unregister players going out on loan
- `free_transfers_can_be_registered` → Free transfers can be registered at any time
- `free_foreign_transfers_can_be_registered` → Free transfers can be registered at any time (Foreign Players)
- `free_transfers_can_be_registered_in_any_transfer_window` → Free transfers can be registered inside any transfer window
- `new_players_can_be_registered_any_time` → New transfers can be registered at any time
- `players_can_be_deregistered_any_time_if_squad_too_full_for_new_player` → Players can be de-registered to make way for new players
- `registered_players_get_limited_numbers` → Registered players get limited squad numbers
- `long_term_injured_players_can_be_replaced_in_squad_min_one_month` → Long-term injuries can be replaced in squad if registered (Minimum one month)
- `long_term_injured_players_can_be_replaced_in_squad_min_two_months` → Long term injuries can be replaced in squad if registered (Minimum two months)
- `long_term_injured_players_can_be_replaced_in_squad` → Long term injuries can be replaced in squad if registered (Minimum five months)
- `long_term_injured_players_can_be_replaced_in_squad_min_six_months` → Long-term injuries can be replaced in squad if registered (Minimum six months)
- `goalkeepers_assigned_1_13_or_25_if_available` → Goalkeepers will be assigned 1, 13 or 25 if available
- `u19_players_can_be_registered_anytime` → U19 players can be registered at any time
- `u21_players_can_be_registered_anytime` → U21 players can be registered at any time
- `italian_clubs_specific_registration_rules` → Italian Club Specific Registration Rules
- `allow_high_squad_number_if_preferred_number` → Allow high number if preferred number
- `b_clubs_dont_have_squad_registration` → B clubs do not have squad registration
- `released_player_fee_count_towards_the_cap` → Use Released Player Wages For Cap
- `reserve_teams_use_squad_numbers` → Reserve Teams Use Squad Numbers
- `players_on_month_to_month_contracts_cannot_be_registered` → Players On Month To Month Contracts Cannot Be Registered
- `allow_squad_registration_on_saturday` → Allow Squad Registration on a Saturday
- `allow_squad_registration_on_sunday` → Allow Squad Registration on a Sunday
- `deregistered_players_cannot_be_re_registered` → Deregistered Players Ineligible For Rest Of The Season
- `registered_players_cant_be_replaced_if_they_play_one_match` → Registered Players Can't Be Replaced If They Play 1 Match
- `allow_first_team_squad_numbers` → Allow first team squad numbers for reserve teams
- `optional_squad_numbers` → Squad numbers are optional
- `squad_number_can_only_be_assigned_to_one_player_in_a_season` → A Squad number can only be assigned to one player throughout a season
- `squad_number_88_cannot_be_assigned_to_any_player` → No player can be assigned squad number 88

### `ssqs`（23 个值，定义于 enums.xml）

- `less_than_yearly_wage` → Maximum Annual Wage
- `less_than_non_eec_players_in_squad` → Maximum Of Non-EU Players In Squad
- `less_than_all_foreign_players_in_squad` → Maximum Of Foreign Players In Squad
- `more_than_homegrown_players_0_21_from_club` → Minimum Of Homegrown Players From Club (3 Years Between 0 and 21)
- `more_than_homegrown_players_0_21_from_nation` → Minimum Of Homegrown Players From Nation (3 Years Between 0 and 21)
- `more_than_homegrown_players_15_21_from_club` → Minimum Of Homegrown Players From Club (3 Years Between 15 and 21)
- `more_than_homegrown_players_15_21_from_nation` → Minimum Of Homegrown Players From Nation (3 Years Between 15 and 21)
- `more_than_under_24_players_in_squad` → Minimum Of U24 Players In Squad
- `more_than_under_23_players_in_squad` → Minimum Of U23 Players In Squad
- `more_than_under_22_players_in_squad` → Minimum Of U22 Players In Squad
- `more_than_under_21_players_in_squad` → Minimum Of U21 Players In Squad
- `more_than_under_20_players_in_squad` → Minimum Of U20 Players In Squad
- `more_than_under_19_players_in_squad` → Minimum Of U19 Players In Squad
- `more_than_under_18_players_in_squad` → Minimum Of U18 Players In Squad
- `less_than_over_24_players_in_squad` → Maximum Of Over-24 Players In Squad
- `less_than_over_23_players_in_squad` → Maximum Of Over-23 Players In Squad
- `less_than_over_22_players_in_squad` → Maximum Of Over-22 Players In Squad
- `less_than_over_21_players_in_squad` → Maximum Of Over-21 Players In Squad
- `less_than_over_20_players_in_squad` → Maximum Of Over-20 Players In Squad
- `less_than_over_19_players_in_squad` → Maximum Of Over-19 Players In Squad
- `less_than_over_18_players_in_squad` → Maximum Of Over-18 Players In Squad
- `less_than_all_foreign_gks_in_squad` → Maximum Of Foreign Goalkeepers In Squad
- `less_than_loan_players_in_squad` → Maximum Of Loan Players In Squad

### `stadium_rules`（2 个值，定义于 format\rule group\advanced\comp.xml）

- `pick_from_participants` → Pick From Participating Teams
- `use_host_nation` → Use Host Nation

### `start_date`（8 个值，定义于 format\rule group\advanced\discipline rules.xml）

- `immediate` → Immediate
- `7_days` → 7 Days' Time
- `9_days` → 9 Days' Time
- `14_days` → 14 Days' Time
- `21_days` → 21 Days' Time
- `next_monday` → Next Monday
- `next_tuesday` → Next Tuesday
- `after_1_game` → After 1 Game

### `stfc`（1 个值，定义于 enums.xml）

- `dont_include_goals_for_awards` → Don't Include Goals In Competition Awards

### `stfl`（12 个值，定义于 enums.xml）

- `store_stats_for_stage` → Store Stats
- `permanent_stage` → Permanent
- `store_stage_name_with_history` → Store Stage Name With History
- `use_playoff_rankings` → Use Playoff Rankings
- `use_cup_scope_for_stats` → Player Stats Stored Under Cups Scope
- `dont_include_goals_for_awards` → Don't Include Goals In Competition Awards
- `stage_not_linked_to_child_comps` → Parent Competition Stage Not Linked To Child Comps
- `stage_sets_final_positions` → Set Final Positions From This Stage
- `dont_use_for_overall_club_end_of_season_date` → Don't Include Stage For Overall Club End Of Season Date
- `start_fixture_block_at_stage` → Start New Fixture Block This Stage
- `end_fixture_block_at_stage` → Don't Extend Fixture Block Past Stage
- `dont_include_for_max_games` → Don't Include Stage When Estimating Max Games

### `strl`（33 个值，定义于 enums.xml）

- `home` → Home
- `national` → National
- `u21_national` → U21 National
- `neutral` → Neutral
- `host` → Host
- `ask_competition` → Ask Competition Neutral
- `ask_competition_excluding_home_stadium` → Ask Competition Neutral (Exclude Home)
- `ask_competition_home` → Ask Competition Home
- `stadium_0` → Stadium 0
- `stadium_1` → Stadium 1
- `stadium_2` → Stadium 2
- `stadium_3` → Stadium 3
- `stadium_4` → Stadium 4
- `stadium_5` → Stadium 5
- `stadium_6` → Stadium 6
- `stadium_7` → Stadium 7
- `stadium_8` → Stadium 8
- `stadium_9` → Stadium 9
- `stadium_10` → Stadium 10
- `stadium_11` → Stadium 11
- `stadium_12` → Stadium 12
- `stadium_13` → Stadium 13
- `stadium_14` → Stadium 14
- `stadium_15` → Stadium 15
- `u19_national` → U19 National
- `league_stadium_1` → League Stage Stadium 1
- `league_stadium_2` → League Stage Stadium 2
- `league_stadium_3` → League Stage Stadium 3
- `specific` → Specific Stadium
- `host_nation_and_same_group` → Host Nation Stadium From Same Group
- `main_team_stadium` → Main Team Stadium
- `reserve_team_stadium` → Reserve Team Stadium
- `youth_team_stadium` → Youth Team Stadium

### `subs`（82 个值，定义于 input/editor.exe .rdata table @file 0x1867660-0x1867b80 (VA 0x141868060-0x141868580)）

- `three_from_three` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_five` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_five` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_four` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_four` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_six` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `seven_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_nine` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_ten` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_five_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_five_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_five_and_2_extra_time_subs` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_five_and_2_extra_time_subs` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_six` → （名称未还原，见 EXE_ENUMS.md）
- `four_and_gk_from_four_subs` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_eight` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_nine` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_ten` → （名称未还原，见 EXE_ENUMS.md）
- `all_from_all` → （名称未还原，见 EXE_ENUMS.md）
- `none` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `four_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `four_from_seven_plus_one_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_seven_home/five_away` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_five` → （名称未还原，见 EXE_ENUMS.md）
- `six_from_nine` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_eleven` → （名称未还原，见 EXE_ENUMS.md）
- `four_from_nine` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_five_and_gk` → （名称未还原，见 EXE_ENUMS.md）
- `all_from_ten_home_twelve_away` → （名称未还原，见 EXE_ENUMS.md）
- `six_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `use_lowest_division_rules` → （名称未还原，见 EXE_ENUMS.md）
- `five_and_gk_from_seven` → （名称未还原，见 EXE_ENUMS.md）
- `three_and_gk_from_nine` → （名称未还原，见 EXE_ENUMS.md）
- `six_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `six_from_eleven` → （名称未还原，见 EXE_ENUMS.md）
- `seven_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `seven_from_twelve_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `eight_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `nine_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `ten_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `eleven_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `twelve_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `use_highest_division_rules` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_nine_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_seven_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_seven_and_two_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_twelve_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `seven_from_nine` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_nine_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `four_from_twelve` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_seven_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `use_home_team_rules` → （名称未还原，见 EXE_ENUMS.md）
- `four_from_twelve_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_nine_plus_three_half_time` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_seven_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_nine_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_ten_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_twelve_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_twelve_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_ten_max_three_stoppages_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_seven_max_three_stoppages_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_nine_max_three_stoppages_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_eleven` → （名称未还原，见 EXE_ENUMS.md）
- `ten_from_eleven` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_twelve_max_three_stoppages_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_ten_plus_one_extra_time` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_eleven_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_six_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_six` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_eleven_plus_one_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_fifteen_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_fifteen` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_fifteen_max_three_stoppages_plus_one_et_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_seven_max_three_stoppages_plus_one_et_sub` → （名称未还原，见 EXE_ENUMS.md）
- `three_from_seven_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_five_max_three_stoppages` → （名称未还原，见 EXE_ENUMS.md）
- `five_from_eleven_max_three_stoppages_and_extra_time_sub` → （名称未还原，见 EXE_ENUMS.md）

### `subtype`（1 个值，定义于 format\rule group\advanced\comp.xml）

- `away_win` → Away Team Win

### `team`（2 个值，定义于 format\rule group\advanced\cont cup qual rules.xml）

- `winner` → Winning Team
- `loser` → Losing Team

### `team_2`（2 个值，定义于 format\rule group\advanced\cont cup qual rules.xml）

- `winner` → Winning Team
- `loser` → Losing Team

### `tmty`（18 个值，定义于 enums.xml）

- `0` → First Team
- `16` → 2 Team
- `17` → 3 Team
- `14` → Amateur Team
- `3` → B Team
- `13` → C Team
- `15` → II Team
- `1` → Reserve Team
- `12` → U18 Team
- `37` → U18 B Team
- `11` → U19 Team
- `36` → U19 B Team
- `18` → U20 Team
- `10` → U21 Team
- `33` → U22 Team
- `9` → U23 Team
- `30` → Dutch 'Jung' Team
- `21` → Youth U21 Team

### `tv_money_pooled`（2 个值，定义于 format\rule group\advanced\cup round.xml）

- `stage` → For This Stage
- `comp` → For Whole Competition

### `tvmt`（35 个值，定义于 enums.xml）

- `shared` → Shared Around
- `big` → Big Matches
- `rival_matches_only` → Rival Matches (Only)
- `rival_matches` → Rival Matches
- `boca_or_river_home` → Boca Or River Home Matches
- `boca_or_river_away` → Boca Or River Away Matches
- `minor` → Minor Matches
- `top_3_portuguese` → Top 3 Portuguese Teams
- `old_firm` → Old Firm Teams
- `top_belgian` → Top Belgian Teams
- `top_4_turkish` → Top 4 Turkish Teams
- `penarol_or_nacional` → Penarol Or Nacional
- `uru_first_shared` → Uruguayan First Division
- `top_3_chile` → Top 3 Chile Teams
- `top_3_chile_cup` → Top 3 Chile Teams (Cup)
- `portuguese_big` → Portuguese Big Matches (except top 3)
- `big_away_team_attendance` → Big Away Team Attendance Matches
- `argentine_opening_friday` → Argentine Opening Friday
- `argentine_closing_friday` → Argentine Closing Friday
- `portugese_second_division` → Portuguese Second Division
- `uefa_cup_teams` → Europa League Teams
- `uefa_cup_teams_only` → Europa League Teams (Only)
- `non_old_firm_home_games` → Non Old Firm Home Games
- `top_league_matches` → Top League Matches
- `non_australia_east_coast_home_games` → Non Australian East Coast Home Games
- `potential_giant_killing_games` → Potential Giant Killing Games
- `big_cup_matches` → Big Cup Matches
- `lower_league_matches` → Lower League Matches
- `bulgaria_top_division_matches` → Bulgaria Top Division Matches
- `czech_top_league_matches` → Czech Top League Matches
- `crucial_matches` → Crucial Matches
- `ask_competition` → Ask Competition
- `english_prem_matches` → English Premier League
- `nothing_to_play_for` → Teams With Nothing To Play For
- `champion_on_first_matchday` → Champion On First Match Day

### `tvts`（5 个值，定义于 enums.xml）

- `none` → None
- `satellite` → Satellite
- `national` → National
- `pay_per_view` → Pay Per View
- `dont_televise` → Don't Televise

### `tvty`（5 个值，定义于 format\rule group\advanced\database test\club test.xml）

- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → Sat
- `2` → Nat
- `3` → PPV
- `4` → （名称未还原，见 EXE_ENUMS.md）

### `twen`（2 个值，定义于 enums.xml）

- `0` → Start of Window
- `2` → End of Window

### `txty`（9 个值，定义于 format\database\nation.xml）

- `1` → Income Tax
- `2` → Employer Tax
- `3` → Corporation Tax
- `4` → VAT
- `5` → National Insurance Employee
- `6` → National Insurance Employer
- `7` → Pension Employee
- `8` → Pension Employer
- `9` → Tax On Transfers

### `type`（27 个值，定义于 format\database\alternative names.xml）

- `1` → Nationality Name
- `2` → Regionality Name
- `3` → Male Name
- `4` → Female Name
- `5` → Continentality Name
- `6` → Name
- `7` → Federation Name
- `8` → Short Federation Name
- `9` → Name
- `10` → Name
- `11` → Short Name
- `12` → Name
- `13` → Short Name
- `14` → Alternative Name
- `15` → Alternative Short Name
- `16` → Name
- `17` → Short Name
- `18` → Name
- `19` → Name
- `20` → Short Name
- `21` → Plural Name
- `22` → Name
- `23` → Short Name
- `24` → Name
- `25` → Short Name
- `24` → Name
- `25` → Short Name

### `ubnt`（7 个值，定义于 enums.xml）

- `0` → No Matches
- `1` → All Matches
- `2` → Major Matches
- `3` → Medium Matches
- `4` → Minor Matches
- `5` → Major Matches And Some Medium Matches
- `6` → Minor Matches and Some Medium Matches

### `uoct`（6 个值，定义于 enums.xml）

- `0` → None
- `1` → European Elite Group
- `2` → European Elite Development Group
- `3` → European First Group
- `4` → European Second Group
- `5` → European Third Group

### `use_game_rules`（3 个值，定义于 format\rule group\basic child comp.xml）

- `active_comp` → （名称未还原，见 EXE_ENUMS.md）
- `lower_division` → （名称未还原，见 EXE_ENUMS.md）
- `not_in_game` → （名称未还原，见 EXE_ENUMS.md）

### `use_higher_team_type`（7 个值，定义于 format\rule group\advanced\comp.xml）

- `no_fallback` → No Fall-back
- `next_higher_team` → Next Higher Team
- `next_lower_team` → Next Lower Team
- `next_higher_then_lower` → Next Higher Team First, Then Next Lower
- `next_lower_then_higher` → Next Lower Team First, Then Next Higher
- `closest_team` → Closest Team Type
- `reserve_team` → Reserve Team

### `venu`（3 个值，定义于 format\database\club.xml）

- `1` → Home Matches
- `2` → Away Matches
- `3` → All Matches

### `version`（2 个值，定义于 format\rule group\advanced\advanced rules.xml）

- `999` → Flexible Format Rules
- `1000` → Fixed Format Rules (Disables Extra Promotions/Relegations)

### `wage_cap`（2 个值，定义于 format\rule group\advanced\fixture rules.xml）

- `league_has_wage_cap` → League Has Wage Cap
- `released_players_count_towards_wage_cap` → Released Players Count Towards Wage Cap

### `wage_rules_wage_type`（7 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `all_players` → All Players
- `domestic` → Domestic Players
- `foreign` → Foreign Players
- `non_eu` → Non-EU Players
- `registered` → Registered Players
- `mls_senior` → MLS Senior Players
- `mls_reserve` → MLS Reserve Players

### `wind`（5 个值，定义于 format\rule group\advanced\database test\stadium test.xml）

- `0` → Calm
- `1` → Breezy
- `2` → Gusty
- `3` → Strong
- `4` → Gale

### `window_type`（2 个值，定义于 format\rule group\advanced\nation.xml）

- `mind_season_break_period` → Mid-Season Break Period
- `mid_season_big_friendly_period` → Mid-Season Big Friendly Period

### `work_permit_appeal_flags`（1 个值，定义于 format\rule group\work permit rules.xml）

- `ESC_players` → Nation has ESC Slots

### `wpdd`（5 个值，定义于 enums.xml）

- `immediate` → Immediate
- `up_to_1_week` → Up To 1 Week
- `2_weeks` → 2 Weeks
- `2_to_3_weeks` → 2 To 3 Weeks
- `1_month` → 1 Month

### `wpdt`（20 个值，定义于 enums.xml）

- `%_of_int_apps_in_last_16` → Percentage Of Int. Appearances In Last 16 Matches
- `pct_of_int_apps_in_last_16_based_on_ranking` → Percentage Of Int. Appearances In Last 16 Matches Dependent On Ranking
- `pct_of_int_apps_in_last_16_based_on_ranking_75_percent` → Percentage Of Int. Appearances In Last 16 Matches Dependent On Ranking ([%number#1] percentage of normal threshold)
- `pct_of_int_apps_in_last_16_based_on_ranking_50_percent` → Percentage Of Int. Appearances In Last 16 Matches Dependent On Ranking ([%number#1] percentage of normal threshold)
- `pct_of_int_apps_in_last_8` → Percentage of Int. Appearances In Last 8 Matches
- `pct_of_senior_and_or_youth_int_apps_in_last_8` → Percentage of Int. Appearances In Last 8 Matches (Senior and\or Youth)
- `weekly_wage` → Weekly Wage
- `weekly_wage_or_amateur_contract` → Weekly Wage Or Amateur Contract
- `potential_ability` → Potential Ability
- `%_first_team_apps` → Percentage Of First Team Games Played In
- `australian_current_ability` → Australian Current Ability System (Boost UK Players)
- `norwegian_current_ability` → Norwegian Current Ability System (threshold not used)
- `uk_points_system_original` → UK Points System (original)
- `uk_points_system_alternative_1` → UK Points System (alternative 1)
- `uk_points_system_alternative_2` → UK Points System (alternative 2)
- `uk_wage_system` → UK Post Brexit Wage System
- `uk_post_brexit_points_system` → UK Post-Brexit Points System
- `scottish_appeal_system` → Scottish Appeal Process
- `english_appeal_system` → English Appeal Process
- `swiss_system` → Swiss System

### `wpnp`（2 个值，定义于 enums.xml）

- `weekly_wage` → Weekly Wage
- `uk_non_player_system` → [%nation#1-nationality] Staff Work Permit System

### `year`（7 个值，定义于 format\rule group\advanced\transfer rules.xml）

- `-3` → （名称未还原，见 EXE_ENUMS.md）
- `-2` → （名称未还原，见 EXE_ENUMS.md）
- `-1` → （名称未还原，见 EXE_ENUMS.md）
- `0` → （名称未还原，见 EXE_ENUMS.md）
- `1` → （名称未还原，见 EXE_ENUMS.md）
- `2` → （名称未还原，见 EXE_ENUMS.md）
- `3` → （名称未还原，见 EXE_ENUMS.md）

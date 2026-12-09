# FM27 全量全局单例（MANUAL_SINGLETON）与活跃对象池实机大地图

> **实机采样基线**：`fm.exe` PID `2436` | Profile: `FM27 Steam build 26797085` | `game_plugin.dll` base = `0x7ff9bbe50000` (`SizeOfImage = 0x1849a000`) | 采样时间: `2026-12-04 01:40:30` | 空闲物理内存: `33.28 GB`
> **安全合规**：全程仅使用只读 `OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)` + 全局 `FileLock` 单通道访问，零调试器、零断点、零写内存、零 GB 级全量 Dump。

## 1. 核心发现与总览

| 指标 | 实机实证结果 |
|---|---|
| `game_plugin.dll` 静态 RTTI 总类数 | `6,308`（其中 `MANUAL_SINGLETON<*>` = `132`，`*MANAGER@@` = `132`，含命名空间 `*MANAGER@*` = `214`，`*SYSTEM@*` = `21`） |
| **实机 `.xdata`/`.bss` 活跃全局对象指针槽** | **`326`** 个全局静态指针 → 去重后 **`301`** 个独立活跃实例（`271` 个唯一 C++ 类） |
| **`MANUAL_SINGLETON<*>` 实机验证通过率** | **`127 / 132` (96.2%)**（含 `game_plugin::APPLICATION` 继承自 `siapplication::APPLICATION`） |
| **`.xdata` 实机发现的 `MEMORY_POOL` 总数** | **`273`** 个（活跃 `used > 0`：**`242`** 个；已初始化但 `used == 0`：**`31`** 个） |
| **活跃对象池实机对象总数与内存占用** | **`3,643,315`** 个活跃对象，总计 **`267.64 MB`** |
| **活跃对象池 RTTI 虚表对齐** | **`106`** 个多态对象池直接对齐到精确 C++ RTTI 类；**`136`** 个为无虚表 POD/紧致结构体池 |
| **与 `snapshot_t0/pools_live.json` (224 池) 对齐** | **`211 / 224`** 精确对齐；剩余 `13` 项实证为旧静态目录中的 TLS Guard 偏移误报 |

### 关键结构发现：`MEMORY_POOL` 真实内存布局（修复旧快照 `+0x10` 偏移问题）

通过实机校验 `ACTUAL_PLAYER (0x587f380)`、`ACTUAL_NON_PLAYER (0x587f328)`、`PERSON_NAME (0x587ab40)`、`FINANCE_TOTALS (0x5880db8)` 等对象池，确认 FM27 `MEMORY_POOL` 结构体实际总长为 `0x50` 字节（后接 `+0x50` 处的 4 字节 MSVC 静态局部 TLS 初始化守卫 `0x80000xxx`，相邻池步长 `0x58`）：

```c
struct FM27_MEMORY_POOL { // size = 0x50, stride with TLS guard = 0x58
    const char* name;              // +0x00: 指向堆上 ASCII 池名字符串 (如 "ACTUAL_PLAYER")
    uint64_t    flags;             // +0x08: 0x1000 (启用 freelist) 或 0x0 (bump/无 freelist)
    void**      chunks_beg;        // +0x10: chunk 指针数组起始
    void**      chunks_end;        // +0x18: chunk 指针数组结束 (n_chunks = (end - beg) / 8)
    void**      chunks_cap;        // +0x20: chunk 指针数组容量
    void*       first_free;        // +0x28: freelist 头指针 (空闲槽首 8 字节指向下一空闲槽)
    uint32_t    free_count;        // +0x30: 当前空闲槽数
    uint32_t    used_count;        // +0x34: 当前活跃对象数 (真值!)
    uint32_t    slot_size;         // +0x38: 单对象槽字节数 (如 ACTUAL_PLAYER=968)
    uint32_t    chunk_slots;       // +0x3C: 单 chunk 槽数 (多 chunk 池如 PERSON_NAME=10000)
    uint32_t    first_chunk_slots; // +0x40: 首个 chunk 槽数
    uint32_t    growth_pct;        // +0x44: 扩容百分比 (常见 100)
    uint64_t    extra_flags;       // +0x48: 0 或 0x100
};
```

> 旧版 `t25_live_broker.py` 从 `+0x00` 直接按 `<QQQQIIIII` 解包，漏掉了 `+0x00 name` 与 `+0x08 flags` 这 16 字节，导致旧 `pools_live.json` 中 `used` 读到了指针高 32 位 (`177 = 0xB1`)。本报告与 `active_pools_enriched.json` 已 100% 修正并全量扫描 `.xdata`（1.02 MB），额外发现了 33+ 个旧快照遗漏的活跃池。

---

## 2. FM27 活跃引擎管理器全局单例地址表（按领域分类）

标记 `[MS]` 表示该类拥有 `sicore::MANUAL_SINGLETON<T>` RTTI 模板基类。若同一单例存在多个全局指针别名（如 `GAME_UI` 同时在 `0x586b680` 与 `0x587c470`），均在 `Global RVA(s)` 列完整列出。

### 2.1 Match & Tactics（35 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b2f0` |  | `simatchplayback::PLUGIN_MATCH_INTERFACE` | `0xb0d2990090` | `0x4ca67f8` | 27 | `0x7e7dd0`, `0x1e4dd0`, `0x7e65d0` |
| `0x586b300` |  | `simatchplayback::REC_PLUGIN` | `0xb0d4cbd310` | `0x4c3f558` | 5 | `0x1ed4a0`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b310` |  | `simatchplayback::ANIMATION_UNITY_MATCHES` | `0xb0d2b4cb30` | `0x4c3f418` | 18 | `0x1ed470`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b518` | `[MS]` | `MATCHDAY_MANAGER` | `0xb0af2409f0` | `0x4dfd180` | 1 | `0xc9adc0` |
| `0x586b690` | `[MS]` | `MATCH_COORDINATOR` | `0xafd2ee39c0` | `0x4e1d4e0` | 1 | `0xecc870` |
| `0x586b6a0` | `[MS]` | `GAME_VIEWABLE_MATCH_CLIENT_MANAGER` | `0xb0d2b49950` | `0x4c3f230` | 1 | `0x1ed310` |
| `0x586b6c0` | `[MS]` | `simatch::TACTIC_LOADER` | `0xb0d2674870` | `0x4e1c180` | 1 | `0xe9ac40` |
| `0x586b710` | `[MS]` | `simatch::TRANSLATABLE_MANAGER` | `0xb155456130` | `0x4df6e60` | 1 | `0xbf6700` |
| `0x586ca08` | `[MS]` | `simatch::MATCH_MOMENTUM_MANAGER` | `0xb0d28263c0` | `0x4f81d88` | 1 | `0x4c25fc0` |
| `0x586ce28` | `[MS]` | `GAME_VIEWABLE_MATCH_CLIENT_MANAGER` | `0xb0d2b49958` | `0x4c3f248` | 8 | `0x1ed350`, `0xe5c4c0`, `0xf3fd20` |
| `0x586ed08` | `[MS]` | `simatchshared::MATCH_TEAM_KIT_SYSTEM` | `0xb0d26751f0` | `0x4fc7cf8` | 1 | `0x4c28230` |
| `0x586f868` | `[MS]` | `INJURY_MANAGER` | `0xafd28921d0` | `0x5035848` | 1 | `0x2f43a10` |
| `0x586f940` | `[MS]` | `TACTICS_MANAGER` | `0xb0cfa66f90` | `0x50369f8` | 1 | `0x4c285f0` |
| `0x5872720` | `[MS]` | `simatchshared::MATCH_APPEARANCE_SYSTEM` | `0xb0d2bbc510` | `0x529fb68` | 1 | `0x4c2fff0` |
| `0x5879a08` |  | `GAME_BASIC_GOAL_DESCRIPTION` | `0xb0cfb64200` | `0x4e0f0f8` | 5 | `0xe1b1e0`, `0xe1b210`, `0xe1b220` |
| `0x587b7f8` |  | `DATABASE_TABLE<VINJURY, db, db>` | `0xb0cfa505a0` | `0x4de8af8` | 12 | `0xbab880`, `0xb2e7e0`, `0xb2f160` |
| `0x587bc70` |  | `DATABASE_TABLE<VPLAYING_HISTORY, db, db>` | `0xb0cfa4f7e0` | `0x4de9268` | 12 | `0xbabbb0`, `0xb44f80`, `0xb45570` |
| `0x587bc78` |  | `DATABASE_TABLE<VNON_PLAYING_HISTORY, db, db>` | `0xb0cfa4e970` | `0x4de92d8` | 12 | `0xbabbe0`, `0xb46030`, `0xb46620` |
| `0x587bc90` |  | `DATABASE_TABLE<VSTARTING_INJURY, db, db>` | `0xb0cfa50020` | `0x4de9738` | 12 | `0xbabdc0`, `0xb56ad0`, `0xb56fe0` |
| `0x587c390` |  | `GAME_MATCH_DATABASE_HELPER` | `0xb0aef9b550` | `0x50dee68` | 32 | `0x3ad7730`, `0x36a9030`, `0x3ad6cc0` |
| `0x587c560` | `[MS]` | `simatchshared::PLAYER_INSTRUCTIONS_MANAGER` | `0xb0d260ebd0` | `0x5095750` | 1 | `0x3795110` |
| `0x587c588` | `[MS]` | `TACTIC_SERVER` | `0xb0d01d8a80` | `0x4dfc5e0` | 1 | `0xc56140` |
| `0x587c590` | `[MS]` | `PITCH_CONDITION_MANAGER` | `0xb0d01d8ab0` | `0x5091840` | 1 | `0x36ed810` |
| `0x587c7c0` | `[MS]` | `simatch::weighted::MATCH_WEIGHTS_PROVIDER` | `0xb0d27a5cc0` | `0x50aad60` | 1 | `0x4c2a2f0` |
| `0x587d2b0` | `[MS]` | `MATCH_STATS_MANAGER` | `0xb1557d2fb0` | `0x4f8f7e0` | 1 | `0x2819bf0` |
| `0x587e3e8` | `[MS]` | `simatchshared::STATS_MANAGER` | `0xb0d036e5d0` | `0x4e18a18` | 1 | `0x4c19fd0` |
| `0x587e3f0` | `[MS]` | `simatchshared::STAT_DISTRIBUTION_MANAGER` | `0xb0ae504660` | `0x4e18af0` | 1 | `0xe5bab0` |
| `0x587e3f8` | `[MS]` | `simatch::MATCH_PLAYER_RATINGS_MANAGER` | `0xb0d28262d0` | `0x50e0da8` | 1 | `0x4c2bff0` |
| `0x587e400` | `[MS]` | `simatchshared::QME_STAT_MANAGER` | `0xb0d29ab7e0` | `0x50e0fc0` | 1 | `0x3adf540` |
| `0x587e408` | `[MS]` | `simatch::MATCH_SYSTEM` | `0xb0d2b60150` | `0x50e1640` | 1 | `0x4c2d2d0` |
| `0x587e7f8` | `[MS]` | `siquickmatch::INJURY_INFO` | `0xb0d52c3b90` | `0x50e69b8` | 1 | `0x3b27e80` |
| `0x5882b60` | `[MS]` | `simatchshared::scoring::MATCH_OOP_SCORING_PROVIDER` | `0xb0d2bbce20` | `0x512e1d0` | 1 | `0x4c2da40` |
| `0x5883e00` |  | `simatch::DEFEND_CORNER_ROUTINE` | `0xb0d2b30db0` | `0x4c91fd8` | 26 | `0x5deb20`, `0x4c07da0`, `0x3226f90` |
| `0x58dbf50` | `[MS]` | `simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA` | `0xb0d2423e30` | `0x50e1720` | 1 | `0x3adf650` |
| `0x58dbf58` | `[MS]` | `simatch::pressing::MATCH_PRESSING_FACTORY` | `0xb0d260f3e0` | `0x52a41f8` | 1 | `0x4576270` |

### 2.2 Transfers & Contracts（15 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b520` | `[MS]` | `TRANSFER_MANAGER` | `0xb0ae3b22c0` | `0x4dff2f8` | 1 | `0xde5200` |
| `0x586c740` | `[MS]` | `CONTRACT_MANAGER` | `0xb0d00ca620` | `0x4ef4a88` | 1 | `0x1933320` |
| `0x586ca40` | `[MS]` | `TRANSFER_MANAGER` | `0xb0ae3b22d8` | `0x4dff338` | 30 | `0xde5270`, `0xdbb710`, `0xdbb750` |
| `0x5879a00` |  | `GAME_AGENT_PLAYER_DEMANDS` | `0xb0cfb643a0` | `0x4e0ecd8` | 8 | `0xe1ad80`, `0xe1adb0`, `0xe1adc0` |
| `0x5879a50` |  | `GAME_PLAYER_AGENT_GENERATE_MARKET_INTEREST` | `0xb0cfb63ec0` | `0x4e12d48` | 5 | `0xe1e4e0`, `0xe1e510`, `0xe1e520` |
| `0x587a560` |  | `GAME_CONTRACT` | `0xb0cfb63dc0` | `0x4e10658` | 7 | `0xe1c290`, `0xe1c2c0`, `0xe1c2d0` |
| `0x587a6f0` |  | `GAME_FULL_CONTRACT` | `0xb0cfb63f60` | `0x4e10df8` | 16 | `0xe1ca10`, `0xe1ca40`, `0xe1ca50` |
| `0x587bc88` |  | `DATABASE_TABLE<VSTARTING_LOAN, db, db>` | `0xb0cfa4f940` | `0x4de98f8` | 12 | `0xbabe80`, `0xb5c710`, `0xb5cc20` |
| `0x587bca0` |  | `DATABASE_TABLE<VSTARTING_FUTURE_TRANSFER, db, db>` | `0xb0cfa500d0` | `0x4de96c8` | 12 | `0xbabd90`, `0xb551f0`, `0xb555d0` |
| `0x587bcd8` |  | `DATABASE_TABLE<VSTARTING_CLUB_TRANSFER_PREFERENCE, db, db>` | `0xb0cfa50b20` | `0x4de9578` | 12 | `0xbabd00`, `0xb507a0`, `0xb50cb0` |
| `0x587bd38` |  | `DATABASE_TABLE<VSTARTING_PAST_TRADE, db, db>` | `0xb0cfa4f310` | `0x4de9c78` | 12 | `0xbac000`, `0xb6a820`, `0xb6ad40` |
| `0x587bd40` |  | `DATABASE_TABLE<VSTARTING_PAST_TRANSFER, db, db>` | `0xb0cfa50de0` | `0x4de9ce8` | 12 | `0xbac030`, `0xb6bce0`, `0xb6c1e0` |
| `0x587bd50` |  | `DATABASE_TABLE<VSTARTING_DRAFT_TRANSFER, db, db>` | `0xb0cfa52a10` | `0x4de9658` | 12 | `0xbabd60`, `0xb53db0`, `0xb542c0` |
| `0x587bd58` |  | `DATABASE_TABLE<VSTARTING_MLS_TRADED_SLOT, db, db>` | `0xb0cfa51af0` | `0x4de9b28` | 12 | `0xbabf70`, `0xb65fb0`, `0xb664c0` |
| `0x587c6d0` | `[MS]` | `AGENT_MANAGER` | `0xb0cfa67690` | `0x4dfc6c0` | 1 | `0xc561a0` |

### 2.3 Scouting & Recruitment（4 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b6f0` | `[MS]` | `SHORTLIST_MANAGER` | `0xb0d094e890` | `0x4e1e150` | 1 | `0xf24220` |
| `0x586cdd8` | `[MS]` | `SCOUT_MANAGER` | `0xafd2f29650` | `0x4f8a4f8` | 1 | `0x279a890` |
| `0x5879a68` |  | `GAME_SCOUTED_PERSON` | `0xb0cfb63ea0` | `0x4e13388` | 4 | `0xe1eab0`, `0xe1eae0`, `0xe1eaf0` |
| `0x5879a70` |  | `GAME_SCOUTED_PERSON_TAG` | `0xb0cfb63ee0` | `0x4e13568` | 10 | `0xe1ec80`, `0xe1ecb0`, `0xe1ecc0` |

### 2.4 Finance & Board（12 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b5e0` | `[MS]` | `sidistribution::LEADERBOARDS_MANAGER` | `0xb0af0531e0` | `0x4ca4478` | 1 | `0x7d1030` |
| `0x5879a10` |  | `GAME_CLUB_FINANCE_BASE` | `0xb0cfb63f40` | `0x4e0fb48` | 14 | `0xe1b940`, `0xe1b970`, `0xe1b980` |
| `0x5879a20` |  | `GAME_CLUB_VISION` | `0xb0cfb63e60` | `0x4e0fd78` | 32 | `0xe1bb10`, `0xe1bb40`, `0xe1bb50` |
| `0x5879a28` |  | `GAME_CLUB_VISION_OBJECTIVE` | `0xb0cfb63d40` | `0x4e10098` | 5 | `0xe1bcf0`, `0xe1bd20`, `0xe1bd30` |
| `0x587a620` |  | `GAME_CLUB_FINANCE` | `0xb0cfb64120` | `0x4e0f7f8` | 32 | `0xe1b770`, `0xe1b7a0`, `0xe1b7b0` |
| `0x587bca8` |  | `DATABASE_TABLE<VSTARTING_CLUB_DEBT, db, db>` | `0xb0cfa50180` | `0x4de9498` | 12 | `0xbabca0`, `0xb4d6a0`, `0xb4dba0` |
| `0x587bd18` |  | `DATABASE_TABLE<VSTARTING_WEEKLY_WAGE_CONTRIBUTION, db, db>` | `0xb0cfa4f3c0` | `0x4dea0d8` | 12 | `0xbac1e0`, `0xb79c20`, `0xb7a130` |
| `0x587bd78` |  | `DATABASE_TABLE<VSTARTING_MEDIA_EXPECTATIONS, db, db>` | `0xb0cfa51f10` | `0x4de99d8` | 12 | `0xbabee0`, `0xb60d60`, `0xb615d0` |
| `0x587c600` | `[MS]` | `FINANCE_MANAGER` | `0xb0d27a5100` | `0x4ef65f0` | 1 | `0x1979d10` |
| `0x587c610` | `[MS]` | `GAME_LEADERBOARDS` | `0xb0aef9b5f0` | `0x5090a48` | 1 | `0x36c56f0` |
| `0x587c6f0` | `[MS]` | `FINANCIAL_FAIR_PLAY_MANAGER` | `0xb0d27a5a00` | `0x50920d0` | 1 | `0x3724e30` |
| `0x587c6f8` | `[MS]` | `BOARD_TAKEOVER_MANAGER` | `0xb0aef9b140` | `0x5091d68` | 1 | `0x3715610` |

### 2.5 Training & Youth（6 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586bee8` | `[MS]` | `TRAINING_MANAGER` | `0xafd2f6b600` | `0x4e8c678` | 1 | `0x173d190` |
| `0x58701c0` | `[MS]` | `TRAINING_CAMP_MANAGER` | `0xb0d27a5900` | `0x5052aa0` | 1 | `0x33207f0` |
| `0x587bcb0` |  | `DATABASE_TABLE<VSTARTING_NEWGEN_PARAMETER, db, db>` | `0xb0cfa509c0` | `0x4de9c08` | 12 | `0xbabfd0`, `0xb69320`, `0xb69820` |
| `0x587bcb8` |  | `DATABASE_TABLE<VSTARTING_NEWGEN_PARAMETER, db, db>` | `0xb0cfa504f0` | `0x4de9c08` | 12 | `0xbabfd0`, `0xb69320`, `0xb69820` |
| `0x587bcc0` |  | `DATABASE_TABLE<VSTARTING_NEWGEN_PARAMETER, db, db>` | `0xb0cfa4f100` | `0x4de9c08` | 12 | `0xbabfd0`, `0xb69320`, `0xb69820` |
| `0x587bcc8` |  | `DATABASE_TABLE<VSTARTING_NEWGEN_PARAMETER, db, db>` | `0xb0cfa50a70` | `0x4de9c08` | 12 | `0xbabfd0`, `0xb69320`, `0xb69820` |

### 2.6 Schedule & Competitions（72 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b528` | `[MS]` | `PLAY_FIXTURE_MANAGER` | `0xafd2f6c6e0` | `0x4e0c5b0` | 1 | `0xe0ee00` |
| `0x586b6b0`, `0x5883120` | `[MS]` | `GAME_RULE_GROUP_MANAGER` | `0xb0d00e26f0` | `0x4e19468` | 32 | `0xe91230`, `0xe91260`, `0xe91270` |
| `0x586b738` | `[MS]` | `sicore::EVENT_MANAGER` | `0xb0ae382720` | `0x4ddf900` | 1 | `0xa37090` |
| `0x586cb50` | `[MS]` | `NETWORK_COMPETITION_MANAGER` | `0xb0cfb6b490` | `0x4f89840` | 1 | `0x2756db0` |
| `0x58797f0` |  | `DB_DATE_STRINGS` | `0xafd2f7d1f0` | `0x4df68f8` | 5 | `0xbe9460`, `0x36a76c0`, `0x36a77e0` |
| `0x5879a18` |  | `GAME_CLUB_COMPETITION_VISION_OBJECTIVE` | `0xb0cfb64100` | `0x4e0f5f8` | 8 | `0xe1b590`, `0xe1b5c0`, `0xe1b5d0` |
| `0x5879aa0` |  | `GAME_PLAYER_SEASON_KEY_STATS` | `0xb0cfb64080` | `0x4e14a08` | 5 | `0xe1ff40`, `0xe1ff70`, `0xe1ff80` |
| `0x587a4f8` |  | `GAME_COMP` | `0xb0cfb63d80` | `0x4e10278` | 5 | `0xe1bed0`, `0xe1bf00`, `0xe1bf10` |
| `0x587a688` |  | `GAME_FIXTURE_NAME` | `0xb0cfb641e0` | `0x4e10a38` | 4 | `0xe1c650`, `0xe1c680`, `0xe1c690` |
| `0x587a690` |  | `GAME_FIXTURE_RECORD` | `0xb0cfb63d20` | `0x4e10c18` | 4 | `0xe1c820`, `0xe1c850`, `0xe1c860` |
| `0x587ac50` | `[MS]` | `db::HEIGHT_TABLES` | `0xb0d67459b0` | `0x4df6d28` | 1 | `0xbef6e0` |
| `0x587b7b8` |  | `DATABASE_TABLE<VAWARD, db, db>` | `0xb0cfa4fc00` | `0x4de87e8` | 12 | `0xbab730`, `0xb259b0`, `0xb26330` |
| `0x587b7c0` |  | `DATABASE_TABLE<VCITY, db, db>` | `0xb0cfa4f520` | `0x4de8858` | 12 | `0xbab760`, `0xb26f10`, `0xb274c0` |
| `0x587b7c8` |  | `DATABASE_TABLE<VCLUB, db, db>` | `0xb0cfa50860` | `0x4de88c8` | 12 | `0xbab790`, `0xb27eb0`, `0xb28280` |
| `0x587b7d0` |  | `DATABASE_TABLE<VCOMP, db, db>` | `0xb0cfa4f730` | `0x4de8938` | 12 | `0xbab7c0`, `0xb28c40`, `0xb29030` |
| `0x587b7d8` |  | `DATABASE_TABLE<VCONTINENT, db, db>` | `0xb0cfa4fcb0` | `0x4de89a8` | 12 | `0xbab7f0`, `0xb29c00`, `0xb2a550` |
| `0x587b7e0` |  | `DATABASE_TABLE<VNATION, db, db>` | `0xb0cfa4e6b0` | `0x4de8a18` | 12 | `0xbab820`, `0xb2bb60`, `0xb2c070` |
| `0x587b7e8` |  | `DATABASE_TABLE<VCURRENCY_RECORD, db, db>` | `0xb0cfa50650` | `0x4df6a38` | 12 | `0xbe94c0`, `0xbe94f0`, `0xbe9aa0` |
| `0x587b7f0` |  | `DATABASE_TABLE<VFIXTURE_NAME, db, db>` | `0xb0cfa4e4a0` | `0x4de8a88` | 12 | `0xbab850`, `0xb2d500`, `0xb2da10` |
| `0x587b800` |  | `DATABASE_TABLE<VMEDIA_SOURCE, db, db>` | `0xb0cfa50700` | `0x4de8b68` | 12 | `0xbab8b0`, `0xb301e0`, `0xb305d0` |
| `0x587b808` |  | `DATABASE_TABLE<VLANGUAGE, db, db>` | `0xb0cfa50390` | `0x4de8bd8` | 12 | `0xbab8e0`, `0xb31420`, `0xb31d80` |
| `0x587b810` |  | `DATABASE_TABLE<VLOCAL_REGION, db, db>` | `0xb0cfa4eb80` | `0x4de8c48` | 12 | `0xbab910`, `0xb32c70`, `0xb33520` |
| `0x587b818` |  | `DATABASE_TABLE<VNATIONAL_TEAM_CONTAINER, db, db>` | `0xb0cfa507b0` | `0x4de8cb8` | 12 | `0xbab940`, `0xb343b0`, `0xb34ce0` |
| `0x587b820` |  | `DATABASE_TABLE<VPERSON, db, db>` | `0xb0cfa4e550` | `0x4de8d28` | 12 | `0xbab970`, `0xb359d0`, `0xb35c50` |
| `0x587b828` |  | `DATABASE_TABLE<VPLAYER_TYPE, db, db>` | `0xb0cfa4f890` | `0x4de8d98` | 12 | `0xbab9a0`, `0xb36a10`, `0xb37360` |
| `0x587b830` |  | `DATABASE_TABLE<VREGION, db, db>` | `0xb0cfa4f260` | `0x4de8e08` | 12 | `0xbab9d0`, `0xb38300`, `0xb38c60` |
| `0x587b838` |  | `DATABASE_TABLE<VSTADIUM, db, db>` | `0xb0cfa4ed90` | `0x4de8e78` | 12 | `0xbaba00`, `0xb3a160`, `0xb3a550` |
| `0x587b840` |  | `DATABASE_TABLE<VSTADIUM_CHANGE, db, db>` | `0xb0cfa4f5d0` | `0x4de8ee8` | 12 | `0xbaba30`, `0xb3af60`, `0xb3b340` |
| `0x587b848` |  | `DATABASE_TABLE<VSTAGE_NAME, db, db>` | `0xb0cfa4faa0` | `0x4de8f58` | 12 | `0xbaba60`, `0xb3c260`, `0xb3cae0` |
| `0x587b850` |  | `DATABASE_TABLE<VTEAM_BASE, db, db>` | `0xb0cfa50910` | `0x4de8fc8` | 12 | `0xbaba90`, `0xb3d650`, `0xb3da20` |
| `0x587b858` |  | `DATABASE_TABLE<VWEATHER, db, db>` | `0xb0cfa4fd60` | `0x4de9038` | 12 | `0xbabac0`, `0xb3e560`, `0xb3ef70` |
| `0x587b860` |  | `DATABASE_TABLE<VREMOVED_RECORD, db, db>` | `0xb0cfa4e810` | `0x4de90a8` | 12 | `0xbabaf0`, `0xb3ffd0`, `0xb40390` |
| `0x587b868` |  | `DATABASE_TABLE<VDERBY, db, db>` | `0xb0cfa4e600` | `0x4de9118` | 12 | `0xbabb20`, `0xb41240`, `0xb41b00` |
| `0x587b870` |  | `DATABASE_TABLE<VAGREEMENT, db, db>` | `0xb0cfa4e760` | `0x4de9188` | 12 | `0xbabb50`, `0xb42840`, `0xb431b0` |
| `0x587bc68` |  | `DATABASE_TABLE<VCOMP_HISTORY_RECORD, db, db>` | `0xb0cfa4fe10` | `0x4de91f8` | 12 | `0xbabb80`, `0xb43d90`, `0xb44180` |
| `0x587bc80` |  | `DATABASE_TABLE<VSTARTING_AWARD_HISTORY, db, db>` | `0xb0cfa4f050` | `0x4de9348` | 12 | `0xbabc10`, `0xb47a00`, `0xb48310` |
| `0x587bc98` |  | `DATABASE_TABLE<VSTARTING_CONFIDENCE, db, db>` | `0xb0cfa4ea20` | `0x4de95e8` | 12 | `0xbabd30`, `0xb52410`, `0xb52920` |
| `0x587bcd0` |  | `DATABASE_TABLE<VSTARTING_CLUB_STAFF_JOB_STATUS, db, db>` | `0xb0cfa50bd0` | `0x4de9508` | 12 | `0xbabcd0`, `0xb4ed00`, `0xb4f630` |
| `0x587bce0` |  | `DATABASE_TABLE<VSTARTING_MANAGER_HOF_RECORD, db, db>` | `0xb0cfa4ead0` | `0x4de9968` | 12 | `0xbabeb0`, `0xb5ea50`, `0xb5f320` |
| `0x587bce8` |  | `DATABASE_TABLE<VSTARTING_TEAM_CUP_HISTORY, db, db>` | `0xb0cfa50c80` | `0x4de9f88` | 12 | `0xbac150`, `0xb74e50`, `0xb75370` |
| `0x587bcf0` |  | `DATABASE_TABLE<VSTARTING_TEAM_LEAGUE_HISTORY, db, db>` | `0xb0cfa4eef0` | `0x4de9ff8` | 12 | `0xbac180`, `0xb762d0`, `0xb76cc0` |
| `0x587bcf8` |  | `DATABASE_TABLE<VSTARTING_BAN, db, db>` | `0xb0cfa4e8c0` | `0x4de9428` | 12 | `0xbabc70`, `0xb4bc70`, `0xb4c180` |
| `0x587bd00` |  | `DATABASE_TABLE<VSTARTING_AVERAGE_POINTS, db, db>` | `0xb0cfa4ec30` | `0x4de93b8` | 12 | `0xbabc40`, `0xb49d30`, `0xb4a570` |
| `0x587bd08` |  | `DATABASE_TABLE<VSTARTING_RETIREMENT, db, db>` | `0xb0cfa50e90` | `0x4de9f18` | 12 | `0xbac120`, `0xb73a10`, `0xb73f20` |
| `0x587bd10` |  | `DATABASE_TABLE<VSTARTING_MONTHLY_INSTALLMENT, db, db>` | `0xb0cfa4ee40` | `0x4de9b98` | 12 | `0xbabfa0`, `0xb67940`, `0xb67e50` |
| `0x587bd20` |  | `DATABASE_TABLE<VSTARTING_RECORD, db, db>` | `0xb0cfa50d30` | `0x4de9e38` | 12 | `0xbac0c0`, `0xb70aa0`, `0xb710a0` |
| `0x587bd28` |  | `DATABASE_TABLE<VSTARTING_RECORD, db, db>` | `0xb0cfa4efa0` | `0x4de9e38` | 12 | `0xbac0c0`, `0xb70aa0`, `0xb710a0` |
| `0x587bd30` |  | `DATABASE_TABLE<VSTARTING_RESERVE_TEAM, db, db>` | `0xb0cfa4f1b0` | `0x4de9ea8` | 12 | `0xbac0f0`, `0xb72060`, `0xb72580` |
| `0x587bd48` |  | `DATABASE_TABLE<VSTARTING_PERSON_HISTORY, db, db>` | `0xb0cfa50ff0` | `0x4de9d58` | 12 | `0xbac060`, `0xb6d6a0`, `0xb6dbb0` |
| `0x587bd60` |  | `DATABASE_TABLE<VSTARTING_MLS_GENERAL_ALLOCATION_MONEY, db, db>` | `0xb0cfa53510` | `0x4de9a48` | 12 | `0xbabf10`, `0xb62c60`, `0xb63170` |
| `0x587bd68` |  | `DATABASE_TABLE<VSTARTING_MLS_TARGETED_ALLOCATION_MONEY, db, db>` | `0xb0cfa531a0` | `0x4de9ab8` | 12 | `0xbabf40`, `0xb64640`, `0xb64b50` |
| `0x587bd70` |  | `DATABASE_TABLE<VSTARTING_PLAYER_HAPPINESS, db, db>` | `0xb0cfa528b0` | `0x4de9dc8` | 12 | `0xbac090`, `0xb6f060`, `0xb6f570` |
| `0x587bd80` |  | `DATABASE_TABLE<VSTARTING_ITALIAN_SERIE_A_CLUB_THAT_FREED_UP_NON_EU_SLOT, db, db>` | `0xb0cfa521d0` | `0x4de9818` | 12 | `0xbabe20`, `0xb598f0`, `0xb59e00` |
| `0x587bd88` |  | `DATABASE_TABLE<VSTARTING_ITALIAN_SERIE_A_CLUB_NON_EU_SLOTS_NUMBER, db, db>` | `0xb0cfa51360` | `0x4de97a8` | 12 | `0xbabdf0`, `0xb584b0`, `0xb589c0` |
| `0x587bd90` |  | `DATABASE_TABLE<VSTARTING_ITALIAN_SERIE_A_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT, db, db>` | `0xb0cfa52800` | `0x4de9888` | 12 | `0xbabe50`, `0xb5b2d0`, `0xb5b7e0` |
| `0x587bd98` |  | `DATABASE_TABLE<VSTARTING_VISION_OBJECTIVE, db, db>` | `0xb0cfa52cd0` | `0x4dea068` | 12 | `0xbac1b0`, `0xb78290`, `0xb787a0` |
| `0x587be60` |  | `DATABASE_TABLE<VGAME_DATABASE_RECORD, db, db>` | `0xb0cfa50440` | `0x4df6b08` | 12 | `0xbeb380`, `0xbeb3b0`, `0xbeb400` |
| `0x587be68` |  | `DATABASE_TABLE<VAPP_DATABASE_RECORD, db, db>` | `0xb0cfa4f680` | `0x4df6bd8` | 12 | `0xbece20`, `0xbece50`, `0xbecea0` |
| `0x58803d0` |  | `sicomps::ACTUAL_COMP` | `0xb15a6d0a30` | `0x4e43df8` | 32 | `0x13a4b50`, `0x13a4b80`, `0x1371160` |
| `0x58805c8` | `[MS]` | `sicomps::RESERVES` | `0xb154de4de0` | `0x4f92a88` | 1 | `0x289d770` |
| `0x5880a28` | `[MS]` | `sicomps::COMP_HOSTS_MANAGER` | `0xb1557f3be0` | `0x50fc5b0` | 1 | `0x3c91400` |
| `0x58869c8` | `[MS]` | `sicomps::TV_MANAGER` | `0xb1551c4db0` | `0x4f92b60` | 1 | `0x289d920` |
| `0x588ecf8` |  | `db::COMP` | `0x24132dc82e0` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed00` |  | `db::COMP` | `0x24132e08330` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed08` |  | `db::COMP` | `0x24132e08690` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed10` |  | `db::COMP` | `0x24132efb9f0` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed18` |  | `db::COMP` | `0x24132e15e90` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed20` |  | `db::COMP` | `0x24132dfa110` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed28` |  | `db::COMP` | `0x24132dee770` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed30` |  | `db::COMP` | `0x24132fcb650` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed38` |  | `db::COMP` | `0x24132e10370` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |
| `0x588ed40` |  | `db::COMP` | `0x2413307d370` | `0x4e41b88` | 28 | `0x1247900`, `0x122de00`, `0x12409d0` |

### 2.7 Media & Press & News（6 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586bfa8` | `[MS]` | `NEWS_MANAGER` | `0xafd2de32d0` | `0x4e39a18` | 1 | `0x1116e70` |
| `0x586ed50` | `[MS]` | `MEDIA_MANAGER` | `0xafd2d98280` | `0x4f3f2a0` | 1 | `0x218f820` |
| `0x586fe10` | `[MS]` | `PRESS_CONFERENCE_MANAGER` | `0xafd2892320` | `0x4f97560` | 1 | `0x2a60b70` |
| `0x5879a38` |  | `GAME_JOB_INTERVIEW` | `0xb0cfb63e80` | `0x4e11978` | 6 | `0xe1d440`, `0xe1d470`, `0xe1d480` |
| `0x587a860` |  | `GAME_MEDIA_SOURCE` | `0xb0cfb640c0` | `0x4e11b68` | 6 | `0xe1d610`, `0xe1d640`, `0xe1d650` |
| `0x58dc270` | `[MS]` | `MEDIA_MANAGER` | `0xafd2d98298` | `0x4f3f2e8` | 5 | `0x218f890`, `0x213b2d0`, `0x213b430` |

### 2.8 Awards & History & Records（18 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b5f0` | `[MS]` | `sidistribution::ACHIEVEMENTS_MANAGER` | `0xb0af052ae0` | `0x4ca46d0` | 1 | `0x7d5080` |
| `0x586c2b0` | `[MS]` | `TEAM_CONTAINER_RECORD_MANAGER` | `0xafd2e33840` | `0x4f1f108` | 1 | `0x1cdeb10` |
| `0x586c5c8` | `[MS]` | `AWARD_MANAGER` | `0xb0d011f890` | `0x4f4c7e0` | 1 | `0x22ba530` |
| `0x586eb90` | `[MS]` | `HALL_OF_FAME_MANAGER` | `0xb0aef9b000` | `0x4f96150` | 1 | `0x2932c00` |
| `0x586f870` | `[MS]` | `RETIREMENT_MANAGER` | `0xafd2f6a880` | `0x5036cf0` | 1 | `0x2f8af20` |
| `0x586fb10` | `[MS]` | `PLAYER_STATS_MANAGER` | `0xb1557d3af0` | `0x5096658` | 2 | `0x37d6320`, `0x37d62a0` |
| `0x5871cd0` | `[MS]` | `sidistribution::STEAMWORKS_STATS` | `0xb0d0182bf0` | `0x4cac648` | 1 | `0x80dc50` |
| `0x5879a58` |  | `GAME_PERSON_STATUS_FLAGS` | `0xb0cfb64260` | `0x4e128c8` | 6 | `0xe1e130`, `0xe1e160`, `0xe1e170` |
| `0x587a390` |  | `GAME_AWARD` | `0xb0cfb63d00` | `0x4e0eef8` | 7 | `0xe1b000`, `0xe1b030`, `0xe1b040` |
| `0x587acb8` |  | `GAME_RETIRED_PERSON` | `0xb0af052c60` | `0x4e12f28` | 25 | `0xe1e700`, `0xe1e730`, `0xe1e740` |
| `0x587ad98` |  | `GAME_DB_RECORD` | `0xb0cfb642c0` | `0x4e10848` | 7 | `0xe1c460`, `0xe1c490`, `0xe1c4a0` |
| `0x587c558` | `[MS]` | `ACHIEVEMENTS_MANAGER` | `0xb0d2826750` | `0x4f7dca0` | 1 | `0x262fa10` |
| `0x587c5e8` | `[MS]` | `SIMULATED_STATS_MANAGER` | `0xb0d26749f0` | `0x5091920` | 1 | `0x36f1450` |
| `0x587c618` | `[MS]` | `STATS_OUTPUT_MANAGER` | `0xb0d01d8a90` | `0x5094ed8` | 1 | `0x37720a0` |
| `0x587c6e0` | `[MS]` | `PERSON_RECORD_MANAGER` | `0xb0d27a58c0` | `0x5091348` | 1 | `0x36e6040` |
| `0x587ee00` |  | `INTERNAL_OBJECT_TYPED_TRAITS<VRECORD, sicore, $09, sicore>` | `0xafd2e2dcc8` | `0x4de3028` | 26 | `0xa51b50`, `0x1e8800`, `0xa51b80` |
| `0x5886578` | `[MS]` | `OFFICIAL_STATS_MANAGER` | `0xb1551c48a0` | `0x50e2440` | 1 | `0x3b005d0` |
| `0x58dda78` | `[MS]` | `PERSON_RECORD_MANAGER` | `0xb0d27a58d8` | `0x5091388` | 3 | `0x36e60b0`, `0x36c86a0`, `0x36e60f0` |

### 2.9 National Teams & International（8 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x5879a30` |  | `GAME_INTERNATIONAL_PLAYER_DATA` | `0xb0cfb643e0` | `0x4e11798` | 4 | `0xe1d270`, `0xe1d2a0`, `0xe1d2b0` |
| `0x587a558` |  | `GAME_CONTINENT` | `0xb0cfb63fe0` | `0x4e10458` | 9 | `0xe1c0b0`, `0xe1c0e0`, `0xe1c0f0` |
| `0x587a8c0` |  | `GAME_NATIONAL_TEAM` | `0xb0cfb63d60` | `0x4e11d58` | 7 | `0xe1d7f0`, `0xe1d820`, `0xe1d830` |
| `0x587a920` |  | `GAME_NATIONAL_TEAM_CONTAINER` | `0xb0cfb63f80` | `0x4e11f58` | 22 | `0xe1d9c0`, `0xe1d9f0`, `0xe1da00` |
| `0x588ed50` |  | `db::NATION` | `0xb13467bb00` | `0x4e41708` | 28 | `0x12189b0`, `0x120ca80`, `0x120e9b0` |
| `0x588ed58` |  | `db::NATION` | `0xb13467e100` | `0x4e41708` | 28 | `0x12189b0`, `0x120ca80`, `0x120e9b0` |
| `0x588ed60` |  | `db::NATION` | `0xb134688300` | `0x4e41708` | 28 | `0x12189b0`, `0x120ca80`, `0x120e9b0` |
| `0x588ed68` |  | `db::NATION` | `0xb13467cd00` | `0x4e41708` | 28 | `0x12189b0`, `0x120ca80`, `0x120e9b0` |

### 2.10 Players, Staff, Clubs & Dynamics（67 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586acb0` | `[MS]` | `sidistribution::ADD_ON_MANAGER` | `0xb0cff250f0` | `0x4c9ebb8` | 1 | `0x77c960` |
| `0x586b4c0` | `[MS]` | `siapplication::SETTINGS_MANAGER` | `0xafd2f2a360` | `0x4de3af8` | 1 | `0xa63fe0` |
| `0x586b4e0` | `[MS]` | `sinetwork::LOCAL_MESSAGE_MANAGER` | `0xb0aefdd2b0` | `0x4ca2330` | 1 | `0x7baba0` |
| `0x586b530` | `[MS]` | `UNLOCKABLE_MANAGER` | `0xb0d036e810` | `0x4e0cba8` | 1 | `0xe12c60` |
| `0x586b5c0` | `[MS]` | `siuihandler::UI_HANDLER_MANAGER` | `0xb0ae328670` | `0x4ca1c80` | 1 | `0x7aee40` |
| `0x586b5d0` | `[MS]` | `siuihandler::UI_HANDLER_SERVER_MANAGER` | `0xb0aefdd2f0` | `0x4ca1f00` | 1 | `0x7b9a30` |
| `0x586b600` | `[MS]` | `sicore::FILE_MANAGER` | `0xb0aec8f4c0` | `0x4e158b8` | 1 | `0xe2a580` |
| `0x586b608` | `[MS]` | `siapplication::RESOURCE_MANAGER` | `0xafd2f69200` | `0x4e15e30` | 1 | `0xe39060` |
| `0x586b610` | `[MS]` | `sidistribution::DISTRIBUTION_MANAGER` | `0xb0cfb00c60` | `0x4ca4c88` | 1 | `0x7d7ef0` |
| `0x586b630` | `[MS]` | `SI_LIVE_MANAGER` | `0xb0aef27770` | `0x4e16568` | 1 | `0xe41ca0` |
| `0x586b640` | `[MS]` | `SI_LIVE_DBC_MANAGER` | `0xb0ae510270` | `0x4e168f0` | 1 | `0xe42e40` |
| `0x586b650` | `[MS]` | `game_simulation_audit::GAME_AUDIT_MANAGER` | `0xb0d0149c80` | `0x4de0bc0` | 1 | `0xa45600` |
| `0x586b670` | `[MS]` | `simultiplayer::MULTIPLAYER_MANAGER` | `0xb0cfb64140` | `0x4ca6ec8` | 1 | `0x7ee6f0` |
| `0x586b740` | `[MS]` | `sitranslation::TRANSLATION_MANAGER` | `0xb0cfa15aa0` | `0x4e18d90` | 1 | `0xe60500` |
| `0x586b868` | `[MS]` | `JOB_CENTRE_MANAGER` | `0xb0d27a53c0` | `0x4e254d8` | 1 | `0x1014440` |
| `0x586b8f8` | `[MS]` | `BACKROOM_ADVICE_MANAGER` | `0xb0d28ddd20` | `0x4e32ea8` | 1 | `0x10db340` |
| `0x586b900` | `[MS]` | `ACTIONS_MANAGER` | `0xb0d260ef90` | `0x4e26bd8` | 1 | `0x10c59d0` |
| `0x586ba00` | `[MS]` | `EDIT_SESSION_MANAGER` | `0xb0d27a56c0` | `0x4e42d40` | 1 | `0x124f230` |
| `0x586ba60` | `[MS]` | `sicore::SYMBOL_MANAGER` | `0xb0aecab5b0` | `0x4c582f8` | 1 | `0x2280c0` |
| `0x586bc98` | `[MS]` | `sicore::JOB_SYSTEM` | `0xb0aecc6520` | `0x4e55de8` | 1 | `0x14da300` |
| `0x586be58` | `[MS]` | `INTERACTION_MANAGER` | `0xb0d27e6400` | `0x4e6d2f0` | 1 | `0x15ef320` |
| `0x586cb58` | `[MS]` | `HUMAN_NON_PLAYER_MANAGER` | `0xb0cfa51a40` | `0x4f968d0` | 1 | `0x2950950` |
| `0x586cb98` | `[MS]` | `db::VIRTUAL_MANAGER` | `0xb0d2a83490` | `0x4f8b410` | 1 | `0x27aded0` |
| `0x586cde8` | `[MS]` | `db::WEATHER_MANAGER` | `0xb14c44cf20` | `0x4f92ff8` | 1 | `0x28b4130` |
| `0x586ce18` |  | `db::HUMAN_NON_PLAYER` | `0xb14b7d8d00` | `0x4e21778` | 32 | `0xfa4cc0`, `0xf86bd0`, `0xf82990` |
| `0x586ed70` | `[MS]` | `NETWORK_GAME_MANAGER` | `0xb0d27a50c0` | `0x4f9cdf8` | 1 | `0x2a915c0` |
| `0x586f878` | `[MS]` | `AWOL_MANAGER` | `0xb0cfa67620` | `0x5037560` | 1 | `0x2f97600` |
| `0x586fb70` | `[MS]` | `REGENERATION_MANAGER` | `0xafd2edc530` | `0x504b6e0` | 1 | `0x3181640` |
| `0x586fb78` | `[MS]` | `FOG_OF_WAR_MANAGER` | `0xb0d27a5580` | `0x504d3d8` | 1 | `0x31a80b0` |
| `0x586fb80` | `[MS]` | `DYNAMICS_PIVOTAL_MOMENTS_MANAGER` | `0xb0aef9b500` | `0x504b148` | 1 | `0x314e9b0` |
| `0x586ff30` | `[MS]` | `CHALLENGE_MANAGER` | `0xb0cfb6ba30` | `0x5050020` | 1 | `0x32061d0` |
| `0x5871eb0` | `[MS]` | `sianim::ANIMATION_MANAGER` | `0xb0cfebb310` | `0x4ca25e8` | 1 | `0x7bbef0` |
| `0x58721f0` |  | `simultiplayer::?A0xB1BD82A5::MULTIPLAYER_MANAGER_IMPL` | `0xb0cfa51db0` | `0x4ca7688` | 2 | `0x7ee8e0`, `0x7ee910` |
| `0x5878d90` | `[MS]` | `sicore::TYPED_TRAITS_MANAGER` | `0xafd2e2dc10` | `0x4de2168` | 1 | `0xa4e6d0` |
| `0x5879148` | `[MS]` | `sixml::VARIABLE_MANAGER` | `0xb0d28269f0` | `0x4de41e8` | 1 | `0xa69d50` |
| `0x5879a40` |  | `GAME_PERSON_SEARCH` | `0xb0cfb63e00` | `0x4e126b8` | 9 | `0xe1df60`, `0xe1df90`, `0xe1dfa0` |
| `0x5879a48` |  | `GAME_PLAYER` | `0xb0cfb64000` | `0x4e12ab8` | 22 | `0xe1e300`, `0xe1e330`, `0xe1e340` |
| `0x5879a78` |  | `GAME_STAFF_NUMBERS` | `0xb0cfb64220` | `0x4e13968` | 6 | `0xe1f030`, `0xe1f060`, `0xe1f070` |
| `0x5879a80` |  | `GAME_PLAYER_BIO` | `0xb0cfb63fa0` | `0x4e14238` | 9 | `0xe1f7c0`, `0xe1f7f0`, `0xe1f800` |
| `0x5879a90` |  | `GAME_TEAM_DESCRIPTION` | `0xb0cfb63fc0` | `0x4e14628` | 5 | `0xe1fb80`, `0xe1fbb0`, `0xe1fbc0` |
| `0x5879a98` |  | `GAME_PERSON_BIOPIC_BASE` | `0xb0cfb64060` | `0x4e14808` | 6 | `0xe1fd60`, `0xe1fd90`, `0xe1fda0` |
| `0x587a300` |  | `GAME_ACTUAL_NON_PLAYER` | `0xb0cfb640e0` | `0x4e0e2b8` | 24 | `0xe1a7e0`, `0xe1a810`, `0xe1a820` |
| `0x587a360` |  | `GAME_ACTUAL_PERSON` | `0xb0cfb64280` | `0x4e0e538` | 27 | `0xe1a9c0`, `0xe1a9f0`, `0xe1aa00` |
| `0x587a368` |  | `GAME_ACTUAL_PLAYER` | `0xb0cfb64300` | `0x4e0e7c8` | 32 | `0xe1aba0`, `0xe1abd0`, `0xe1abe0` |
| `0x587a618` |  | `GAME_CLUB` | `0xb0cfb64460` | `0x4e0f2d8` | 32 | `0xe1b3b0`, `0xe1b3e0`, `0xe1b3f0` |
| `0x587a6f8` |  | `GAME_HUMAN_NON_PLAYER` | `0xb0cfb642a0` | `0x4e11438` | 32 | `0xe1d090`, `0xe1d0c0`, `0xe1d0d0` |
| `0x587a988` |  | `GAME_PERSON` | `0xb0cfb63e20` | `0x4e123a8` | 32 | `0xe1dd80`, `0xe1ddb0`, `0xe1ddc0` |
| `0x587ad38` |  | `GAME_STADIUM` | `0xb0cfb64040` | `0x4e13778` | 6 | `0xe1ee50`, `0xe1ee80`, `0xe1ee90` |
| `0x587b588` |  | `GAME_TEAM` | `0xb0cfb64240` | `0x4e13b58` | 32 | `0xe1f200`, `0xe1f230`, `0xe1f240` |
| `0x587b6f0` |  | `GAME_TEAM_CONTAINER` | `0xb0cfb64340` | `0x4e13e58` | 8 | `0xe1f3e0`, `0xe1f410`, `0xe1f420` |
| `0x587b6f8` | `[MS]` | `REGENERATION_MANAGER` | `0xafd2edc548` | `0x504b728` | 9 | `0x31816b0`, `0x3151260`, `0x3155f70` |
| `0x587b700` |  | `GAME_VIRTUAL_PLAYER` | `0xb0cfb63f00` | `0x4e14058` | 4 | `0xe1f5f0`, `0xe1f620`, `0xe1f630` |
| `0x587c038` |  | `db::STADIUM` | `0x241727ce480` | `0x4f52b58` | 28 | `0x23b9020`, `0x23adb20`, `0x23b22c0` |
| `0x587c548` | `[MS]` | `TEAM_BLEND_MANAGER` | `0xb0cfb64b20` | `0x5094f48` | 1 | `0x37740f0` |
| `0x587c550` | `[MS]` | `PLAYER_BUYIN_MANAGER` | `0xb0cfb64bc0` | `0x506bd18` | 1 | `0x3477cc0` |
| `0x587c5d8` | `[MS]` | `PERSON_PROGRESSION_MANAGER` | `0xb0cfb64700` | `0x5095118` | 1 | `0x3792430` |
| `0x587c5e0` | `[MS]` | `FINE_MANAGER` | `0xb0d0149290` | `0x5035158` | 1 | `0x2f05520` |
| `0x587c5f0` | `[MS]` | `OFFICIAL_MANAGER` | `0xb0cfb61070` | `0x5091af8` | 1 | `0x36fc200` |
| `0x587c5f8` | `[MS]` | `DISPUTE_MANAGER` | `0xb0d27a5e40` | `0x5094c30` | 1 | `0x3767730` |
| `0x587c608` | `[MS]` | `TEAM_TALK_MANAGER` | `0xb0d27a4f40` | `0x4fa5b28` | 1 | `0x2baf5d0` |
| `0x587c6d8` | `[MS]` | `MORALE_MANAGER` | `0xb0d27a5700` | `0x4f6cbb8` | 1 | `0x2572100` |
| `0x587c6e8` | `[MS]` | `MANAGER_MANAGER` | `0xb0cfb64360` | `0x4f240e8` | 1 | `0x1d4aaf0` |
| `0x587c700` | `[MS]` | `FEEDER_CLUB_MANAGER` | `0xb0aef9b0f0` | `0x4f1b170` | 1 | `0x1bff640` |
| `0x587deb0` | `[MS]` | `siapplication::RESOURCE_ID_MANAGER` | `0xb0aecaad40` | `0x50de368` | 1 | `0x3aca8f0` |
| `0x5886468` | `[MS]` | `FAN_DAY_MANAGER` | `0xb1551c4fc0` | `0x4f36368` | 1 | `0x1fc30c0` |
| `0x5886588` | `[MS]` | `NARRATIVE_MANAGER` | `0xb160d75080` | `0x4f36878` | 1 | `0x1fd1010` |
| `0x588de20` | `[MS]` | `sicore::STRING_STREAM_NOTIFY_MANAGER` | `0xb0aef89350` | `0x507ccd0` | 1 | `0x35ae110` |

### 2.11 Database & Save & Core（33 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b280`, `0x586b878` |  | `GAME_PLUGIN` | `0xb0aeca9310` | `0x4c40368` | 12 | `0x1f3b70`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b2b0` |  | `sitranslation::TRANSLATOR` | `0xb0cfa15a80` | `0x4c3f758` | 11 | `0x1ee090`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b340` |  | `siservices::AUDIT_MARSHALLING` | `0xb0cfab46b0` | `0x4ca15c8` | 6 | `0x7a9a80`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b398` |  | `sicore__si__core__I_CRASH_REPORTER_MANAGED_WRAPPER` | `0xb0aec8f340` | `0x4c3d2a8` | 4 | `0x1e4de0`, `0x1e4e20`, `0x1e4dc0` |
| `0x586b3c0` |  | `sicore__si__core__I_PLUGIN_LOGGER_MANAGED_WRAPPER` | `0xb0aec8edd0` | `0x4c3d378` | 5 | `0x1e4e30`, `0x1e4e70`, `0x1e4dc0` |
| `0x586b478` |  | `siapplication::APPLICATION_THREAD` | `0xb0aefab070` | `0x4dd9c08` | 7 | `0x9f5180`, `0x9f1a80`, `0x9f1a70` |
| `0x586b4d0` | `[MS]` | `game_plugin::APPLICATION` | `0xb0af023fb0` | `0x4c3def8` | 9 | `0x1e89e0`, `0x1e8a10`, `0x1e9880` |
| `0x586b4f0` | `[MS]` | `EDITOR` | `0xb0d01653c0` | `0x4c9f018` | 32 | `0x7a23f0`, `0x7a2420`, `0x782440` |
| `0x586b500` | `[MS]` | `fm::GAME_PATCHER` | `0xb0cfb00de0` | `0x4c3e418` | 1 | `0x1ec750` |
| `0x586b508` | `[MS]` | `siservices::AUDIT` | `0xafd2edc3b0` | `0x4ca1b68` | 3 | `0x7ab720`, `0x7bf000`, `0x7ab660` |
| `0x586b620` | `[MS]` | `gamesight::GAMESIGHT_SENDER` | `0xb0d005ec20` | `0x4e16190` | 1 | `0xe3de70` |
| `0x586b660` | `[MS]` | `sidistribution::WORKSHOP` | `0xb0cfe3e8d0` | `0x4c3e788` | 3 | `0x1ecff0`, `0x7e3a50`, `0x7e3b10` |
| `0x586b6d0` | `[MS]` | `SAVE_SYSTEM` | `0xb0cfa4e290` | `0x4e1ca70` | 1 | `0xec4360` |
| `0x586b730` | `[MS]` | `siapplication::COMMAND_LINE` | `0xb0aec8f460` | `0x4dddf18` | 1 | `0xa238a0` |
| `0x586ba70` | `[MS]` | `db::DATABASE_SUMMARY` | `0xafd2f699e0` | `0x4e55ab8` | 1 | `0x14cb1f0` |
| `0x586bc90` | `[MS]` | `siapplication::APPLICATION_INFO` | `0xb0aefa9ea0` | `0x4de4520` | 1 | `0xa6b970` |
| `0x586ebd8`, `0x586ebe8`, `0x5872230` |  | `sinetwork::LOCAL_CONNECTION` | `0xb0aec89ec0` | `0x4ca79e8` | 8 | `0x7f1690`, `0x7f1620`, `0x8848f0` |
| `0x5871d90` |  | `sinetwork::MESSAGE` | `0xb0aee520f0` | `0x4ca2408` | 3 | `0x7bae10`, `0x815460`, `0x8154e0` |
| `0x5871e10` |  | `sinetwork::MESSAGE` | `0xb0aee52150` | `0x4ca2408` | 3 | `0x7bae10`, `0x815460`, `0x8154e0` |
| `0x5871fa8` |  | `sidistribution::GAME_SAVE_PROVIDER_LOCAL` | `0xb0d4cbcf90` | `0x4ca42f8` | 25 | `0x7ce8b0`, `0x832c20`, `0x7ce8e0` |
| `0x58745b8` |  | `sinetwork::CLOSED_CONNECTION` | `0xb154f896b0` | `0x4cb6f98` | 8 | `0x884820`, `0x8847a0`, `0x8848f0` |
| `0x5878508` |  | `siapplication::LOG_HANDLER` | `0xb0af1dca10` | `0x506e228` | 8 | `0x349dc50`, `0x349b8b0`, `0x9f78e0` |
| `0x5878888` | `[MS]` | `sicore::STRING_CACHE_NUMBERS` | `0xaf894772e0` | `0x507c208` | 1 | `0x3595820` |
| `0x5879050` | `[MS]` | `siapplication::SPECIAL_ITEMS` | `0xb0af050860` | `0x4e15c28` | 1 | `0xe302a0` |
| `0x5879158` | `[MS]` | `sicore::GLOBAL_STRING_CACHE` | `0xb0af023d80` | `0x507ca38` | 4 | `0x35adf40`, `0x35add30`, `0x35addc0` |
| `0x5879218` | `[MS]` | `siapplication::APPLICATION_MUTEX` | `0xb0aef891d0` | `0x507cdb0` | 1 | `0x35ae360` |
| `0x5879a60` |  | `GAME_SCORELINE` | `0xb0cfb64020` | `0x4e131a8` | 4 | `0xe1e8e0`, `0xe1e910`, `0xe1e920` |
| `0x5879a88` |  | `GAME_BEST_ELEVEN_STRING_CLIENT` | `0xb0cfb642e0` | `0x4e14448` | 5 | `0xe1f9a0`, `0xe1f9d0`, `0xe1f9e0` |
| `0x587a980` |  | `GAME_OFFICIAL` | `0xb0cfb63de0` | `0x4e121c8` | 5 | `0xe1dba0`, `0xe1dbd0`, `0xe1dbe0` |
| `0x587c5d0` | `[MS]` | `DATABASE_ANALYSER` | `0xb0d2826900` | `0x5094ae0` | 1 | `0x3761820` |
| `0x587d2d8` | `[MS]` | `sidistribution::LOCAL_STORE_CACHE` | `0xb0d28267b0` | `0x4e0d020` | 1 | `0xe13310` |
| `0x5880240` |  | `sicrypt::BASE_N_ENCODER::STRING_SINK` | `0xb0aecb0da0` | `0x50fb1b8` | 32 | `0x3c4bed0`, `0x35b2a40`, `0x35b2b20` |
| `0x588b8c8` |  | `sicore::READ_ONLY_MEMORY_MAPPED_BUFFER` | `0xb0aec90330` | `0x52224e8` | 4 | `0x433d510`, `0x1ee310`, `0x1ee320` |

### 2.12 UI & Graphics & Audio（10 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x57e8db8` |  | `game_plugin::GAME_UI_HANDLER_SERVER` | `0xb0d27a5340` | `0x4c723c8` | 6 | `0x3d75b0`, `0x3d5b10`, `0x3d4ef0` |
| `0x586b290` |  | `sianim::UNITY_CHARACTERS` | `0xb0d2675270` | `0x4ca6b18` | 32 | `0x7eb9d0`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b2a0` |  | `sianim::ANIMATION_PACK_ORACLE` | `0xb0af1dcb50` | `0x4c3f948` | 4 | `0x1ee0f0`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586b680`, `0x587c470` | `[MS]` | `game_plugin::GAME_UI` | `0xb0d262a690` | `0x4c3ed08` | 32 | `0x1ed1e0`, `0xc17510`, `0xc45ba0` |
| `0x586ebc0` |  | `sicore::DATA_BUFFER_INPUT_STREAM` | `0xb0aee66690` | `0x4e26548` | 6 | `0x1025da0`, `0x1026110`, `0x1026120` |
| `0x5879d78` |  | `sicore::PATH_ITEM_WINDOWS` | `0xb0aef4f4d0` | `0x52a3528` | 32 | `0x4571c60`, `0x1497a00`, `0x456d490` |
| `0x587c120`, `0x587c150` |  | `sicore::PATH_ITEM_WINDOWS` | `0xb0aef4fa70` | `0x52a3528` | 32 | `0x4571c60`, `0x1497a00`, `0x456d490` |
| `0x587c148` |  | `sicore::PATH_ITEM_WINDOWS` | `0xb0aef503d0` | `0x52a3528` | 32 | `0x4571c60`, `0x1497a00`, `0x456d490` |
| `0x588df20` |  | `sicore::PATH_ITEM_WINDOWS` | `0xb0aef4f470` | `0x52a3528` | 32 | `0x4571c60`, `0x1497a00`, `0x456d490` |
| `0x5890b48` |  | `sicore::PATH_ITEM_WINDOWS` | `0xb0aef4f310` | `0x52a3528` | 32 | `0x4571c60`, `0x1497a00`, `0x456d490` |

### 2.13 Core / Other（15 个独立活跃实例）

| Global RVA(s) | MS | C++ 类名 | 实机指针 | Vtable RVA | Vfuncs | 前 3 个虚函数 RVA |
|---|---|---|---|---|---:|---|
| `0x586b2c0` |  | `sicore::UNITY_SI_DEVICE_INFO` | `0xb0af1dcb70` | `0x4c3f858` | 9 | `0x1ee0c0`, `0x1e4dd0`, `0x1e4dc0` |
| `0x586ebc8` |  | `sicore::DATA_BUFFER_OUTPUT_STREAM` | `0xb0aee66a30` | `0x4e265f8` | 6 | `0x10261c0`, `0x1026530`, `0x1026540` |
| `0x586ed78` | `[MS]` | `sicore::CONNECTION_CHECKER` | `0xb0aec9e2e0` | `0x4fc8768` | 1 | `0x2bd7220` |
| `0x5871900`, `0x5871978`, `0x5871cf0`, `0x5878e18`, `0x587ee18`, `0x587ee30`, `0x587ee48`, `0x588a4e8`, `0x588a510`, `0x588a540`, `0x588a570`, `0x588a5a0`, `0x588a5d0`, `0x588a760`, `0x588a770` |  | `sicore::NULL_TYPED_TRAITS` | `0xafd2e2dc18` | `0x4de2218` | 26 | `0xa4e700`, `0x1e8800`, `0x1e8810` |
| `0x5872358` |  | `RAW_TYPED_TRAITS<_K, sicore>` | `0xafd2e2dc68` | `0x4de2858` | 26 | `0xa4f530`, `0x1e8800`, `0xa4f560` |
| `0x58787a0` |  | `std::_Root_node` | `0xb0aeca8b10` | `0x4dde7d8` | 1 | `0xa2f490` |
| `0x58787a8`, `0x58787d0`, `0x58787f8`, `0x5878820`, `0x5878848`, `0x5878868` |  | `collate<D, std>` | `0xb0aecb3e90` | `0x4dde648` | 6 | `0xa2ef50`, `0x4c34b90`, `0x4c34ba0` |
| `0x58787c8` |  | `std::_Root_node` | `0xb0aeca8c50` | `0x4dde7d8` | 1 | `0xa2f490` |
| `0x58787f0` |  | `std::_Root_node` | `0xb0aeca8fd0` | `0x4dde7d8` | 1 | `0xa2f490` |
| `0x5878818` |  | `std::_Root_node` | `0xb0aeca8e10` | `0x4dde7d8` | 1 | `0xa2f490` |
| `0x5878840` |  | `std::_Root_node` | `0xb0aeca8f50` | `0x4dde7d8` | 1 | `0xa2f490` |
| `0x587c310` | `[MS]` | `sicore::SYMBOL_TO_PCI_MAP` | `0xb0ae2eb360` | `0x4df9eb8` | 1 | `0xc08960` |
| `0x587c540` | `[MS]` | `siservices::IP_GEO_LOCATOR` | `0xb160d74db0` | `0x4dfc3c8` | 8 | `0xc560a0`, `0x82f010`, `0x82f020` |
| `0x5880248` |  | `CryptoPP::Base64Encoder` | `0xb0aec7cf80` | `0x507d508` | 32 | `0x35b2960`, `0x35b2a40`, `0x35b2b20` |
| `0x588b8e8` | `[MS]` | `sicore::LOCALE` | `0xaf894bbe70` | `0x5081d48` | 1 | `0x35d2050` |

### 未在当前非比赛存档态实机实例化的 5 个 `MANUAL_SINGLETON<*>`

| `MANUAL_SINGLETON` RTTI | 内部类名 | 领域 | 说明 |
|---|---|---|---|
| `.?AV?$MANUAL_SINGLETON@VFILE_REPORT@sicore@@@sicore@@` | `sicore::FILE_REPORT` | Database & Save & Core | 按需创建的诊断文件报告单例 |
| `.?AV?$MANUAL_SINGLETON@VHAIR_CONFIGURATION@simatchshared@@@sicore@@` | `simatchshared::HAIR_CONFIGURATION` | Match & Tactics | 仅在 3D 球员模型/比赛渲染初始化时加载 |
| `.?AV?$MANUAL_SINGLETON@VMATCH_CAMERA_SYSTEM@simatch@@@sicore@@` | `simatch::MATCH_CAMERA_SYSTEM` | Match & Tactics | 仅在进入 3D 比赛画面时实例化 |
| `.?AV?$MANUAL_SINGLETON@VSI_DATE_STRINGS@fmdate@@@sicore@@` | `fmdate::SI_DATE_STRINGS` | Schedule & Competitions | 纯静态/非多态或延迟初始化的日期本地化表 |
| `.?AV?$MANUAL_SINGLETON@VUPDATES_MANAGER@siapplication@@@sicore@@` | `siapplication::UPDATES_MANAGER` | Schedule & Competitions | 热更新检查器，离线/启动后释放或为空 |

---

## 3. 242 个活跃对象池实机大地图（按领域汇总 + 全量明细）

### 3.1 按引擎领域汇总

| 领域 | 活跃池数 | 含虚表 RTTI 池数 | 实机活跃对象总数 | 估算内存 (MB) |
|---|---:|---:|---:|---:|
| Players, Staff, Clubs & Dynamics | 59 | 22 | 2,069,184 | 144.14 |
| Awards & History & Records | 25 | 8 | 523,578 | 56.31 |
| National Teams & International | 13 | 7 | 322,087 | 14.87 |
| Scouting & Recruitment | 5 | 0 | 215,078 | 3.36 |
| Schedule & Competitions | 43 | 18 | 201,874 | 17.61 |
| Match & Tactics | 16 | 5 | 72,361 | 10.42 |
| Transfers & Contracts | 29 | 19 | 67,014 | 9.48 |
| Training & Youth | 7 | 0 | 53,225 | 0.78 |
| Finance & Board | 9 | 3 | 48,061 | 2.42 |
| Core / Other | 25 | 16 | 35,904 | 2.00 |
| Media & Press & News | 9 | 6 | 33,232 | 6.20 |
| Database & Save & Core | 2 | 2 | 1,717 | 0.07 |

### 3.2 Top 50 最高活跃对象数对象池

| # | Pool RVA | 池名 | 实机活跃数 `used` | `slot_size` | Chunks | 内存 (MB) | 实机对齐 C++ RTTI 类 | Primary Vtable RVA |
|---:|---|---|---:|---:|---:|---:|---|---|
| 1 | `0x587ab40` | `PERSON_NAME` | 1,065,192 | 24 | 107 | 24.38 | *(POD / 无虚表)* | — |
| 2 | `0x588f600` | `DAYS_AT_CLUB_OR_NATION` | 246,234 | 16 | 216 | 3.76 | *(POD / 无虚表)* | — |
| 3 | `0x587b708` | `TEAM_KIT_FOR_YEAR` | 234,945 | 40 | 108 | 8.96 | *(POD / 无虚表)* | — |
| 4 | `0x587ea90` | `TARGET_DATA` | 151,811 | 8 | 29 | 1.16 | *(POD / 无虚表)* | — |
| 5 | `0x58841e8` | `PLAYER_STATS` | 149,974 | 32 | 138 | 4.58 | *(POD / 无虚表)* | — |
| 6 | `0x588cd10` | `FULL_PLAYER_STATS_ARRAY` | 131,446 | 136 | 129 | 17.05 | *(POD / 无虚表)* | — |
| 7 | `0x586bad8` | `DS_CLUB` | 96,170 | 48 | 91 | 4.40 | *(POD / 无虚表)* | — |
| 8 | `0x586fd18` | `PLAYER_PROGRESS_OBSERVATION` | 80,803 | 24 | 1 | 1.85 | *(POD / 无虚表)* | — |
| 9 | `0x587a230` | `REMOVED_RECORD` | 77,418 | 40 | 1 | 2.95 | `db::REMOVED_RECORD` | `0x4df60a8` |
| 10 | `0x587a3f0` | `CITY` | 58,475 | 88 | 1 | 4.91 | `db::CITY` | `0x4f478c8` |
| 11 | `0x586ba80` | `DS_CITY` | 55,180 | 24 | 51 | 1.26 | *(POD / 无虚表)* | — |
| 12 | `0x5880468` | `TEAM_IN_GAME_DATA` | 48,483 | 288 | 32 | 13.32 | *(POD / 无虚表)* | — |
| 13 | `0x587b5e8` | `TEAM` | 44,897 | 184 | 30 | 7.88 | `db::TEAM` | `0x4e42f38` |
| 14 | `0x5871a78` | `DATE_IN_YEAR_FOR_YEAR` | 44,480 | 16 | 1 | 0.68 | *(POD / 无虚表)* | — |
| 15 | `0x5882410` | `PERSON_PREFERENCES` | 43,623 | 80 | 1 | 3.33 | *(POD / 无虚表)* | — |
| 16 | `0x586c258` | `KNOWLEDGE` | 43,190 | 40 | 1 | 1.65 | *(POD / 无虚表)* | — |
| 17 | `0x586c810` | `FULL_CONTRACT` | 38,778 | 200 | 1 | 7.40 | `db::FULL_CONTRACT` | `0x4c5dfb8` |
| 18 | `0x5880518` | `PLAYER_STATS_INFO` | 32,881 | 168 | 1 | 5.27 | *(POD / 无虚表)* | — |
| 19 | `0x587fb20` | `CLUB_REGIONAL_DIVISION` | 32,495 | 12 | 1 | 0.37 | *(POD / 无虚表)* | — |
| 20 | `0x587f380` | `ACTUAL_PLAYER` | 29,407 | 968 | 1 | 27.15 | `db::ACTUAL_PLAYER` | `0x4e893d8` |
| 21 | `0x5882360` | `PLAYER_CALCULATION` | 27,702 | 20 | 1 | 0.53 | *(POD / 无虚表)* | — |
| 22 | `0x5882308` | `PLAYER_CAREER_STATS` | 27,087 | 30 | 1 | 0.77 | *(POD / 无虚表)* | — |
| 23 | `0x5887518` | `PERSON_COMP_STATS` | 25,470 | 172 | 1 | 4.18 | *(POD / 无虚表)* | — |
| 24 | `0x586f968` | `INTERNATIONAL_PLAYER_HAPPINESS` | 24,738 | 32 | 1 | 0.75 | *(POD / 无虚表)* | — |
| 25 | `0x58834e8` | `JOB_PREFERENCES` | 24,448 | 15 | 1 | 0.35 | *(POD / 无虚表)* | — |
| 26 | `0x587ff88` | `TEAM_CONTAINER_IN_GAME_DATA` | 24,006 | 176 | 1 | 4.03 | *(POD / 无虚表)* | — |
| 27 | `0x587fa70` | `CLUB_IN_GAME_DATA` | 23,504 | 304 | 1 | 6.81 | *(POD / 无虚表)* | — |
| 28 | `0x5882908` | `INDIVIDUAL_TRAINING_INFO` | 23,495 | 10 | 1 | 0.22 | *(POD / 无虚表)* | — |
| 29 | `0x587a448` | `CLUB` | 23,042 | 368 | 1 | 8.09 | `db::CLUB` | `0x4e3c1c8` |
| 30 | `0x587fce0` | `CLUB_FINANCE_BASE` | 22,930 | 56 | 1 | 1.22 | `db::CLUB_FINANCE_BASE` | `0x4e52768` |
| 31 | `0x5882620` | `INTERNATIONAL_PLAYER_DATA` | 22,221 | 192 | 1 | 4.07 | `db::INTERNATIONAL_PLAYER_DATA` | `0x4e8af88` |
| 32 | `0x587acc0` | `RETIRED_PERSON_NAME_STRINGS` | 21,762 | 48 | 1 | 1.00 | `db::RETIRED_PERSON_NAME_STRINGS` | `0x4e233e8` |
| 33 | `0x5886348` | `LEAGUE_TEAM_STATS` | 19,986 | 24 | 1 | 0.46 | *(POD / 无虚表)* | — |
| 34 | `0x587c620` | `TCR_RECORDS_INFO` | 19,978 | 384 | 1 | 7.32 | *(POD / 无虚表)* | — |
| 35 | `0x586c200` | `KNOWLEDGE_ARRAY` | 19,662 | 24 | 1 | 0.45 | *(POD / 无虚表)* | — |
| 36 | `0x5883f10` | `MANAGER_DETAILS` | 18,978 | 120 | 1 | 2.17 | `MANAGER_DETAILS` | `0x4f1b998` |
| 37 | `0x58706b8` | `INDIVIDUAL_GOAL_ANALYSIS` | 18,664 | 24 | 1 | 0.43 | *(POD / 无虚表)* | — |
| 38 | `0x587b760` | `STADIUM` | 18,396 | 192 | 1 | 3.37 | `db::STADIUM` | `0x4f52b58` |
| 39 | `0x5887c48` | `STADIUM_SIDE_LIST` | 18,395 | 68 | 1 | 1.19 | *(POD / 无虚表)* | — |
| 40 | `0x58883d8` | `INTERACTION_COMMENT_TEMPLATE` | 18,162 | 144 | 1 | 2.49 | *(POD / 无虚表)* | — |
| 41 | `0x5882960` | `INDIVIDUAL_OOP_TRAINING` | 17,353 | 12 | 1 | 0.20 | *(POD / 无虚表)* | — |
| 42 | `0x587f328` | `ACTUAL_NON_PLAYER` | 17,104 | 576 | 1 | 9.40 | `db::NON_PLAYING_DATA` | `0x4df6298` |
| 43 | `0x5887620` | `BASE_PERSON_COMP_STATS` | 17,015 | 16 | 1 | 0.26 | *(POD / 无虚表)* | — |
| 44 | `0x587fe48` | `CLUB_OTHER_INCOME` | 16,028 | 24 | 2 | 0.37 | *(POD / 无虚表)* | — |
| 45 | `0x586eb38` | `HOF_MANAGER_RECORD` | 14,939 | 72 | 1 | 1.03 | *(POD / 无虚表)* | — |
| 46 | `0x5886ae8` | `PLAYER_AND_DESCRIPTION` | 14,819 | 48 | 1 | 0.68 | *(POD / 无虚表)* | — |
| 47 | `0x58822b0` | `MATCH_EXPOSURE_DATA` | 14,040 | 224 | 1 | 3.00 | *(POD / 无虚表)* | — |
| 48 | `0x588fc78` | `STADIUM_CHOICE` | 13,360 | 16 | 1 | 0.20 | *(POD / 无虚表)* | — |
| 49 | `0x5871ad0` | `DATE_IN_YEAR` | 12,759 | 96 | 1 | 1.17 | *(POD / 无虚表)* | — |
| 50 | `0x58823b8` | `EXTRA_PLAYING_DATA` | 10,705 | 104 | 1 | 1.06 | *(POD / 无虚表)* | — |

### 3.3 全部 106 个多态对象池（含精确虚表 RTTI 对齐）

| Pool RVA | 池名 | 领域 | `used` | `slot_size` | Chunks | C++ RTTI 类 | Vtable RVA | 样本首 16 字节 Hex |
|---|---|---|---:|---:|---:|---|---|---|
| `0x587a230` | `REMOVED_RECORD` | Awards & History & Records | 77,418 | 40 | 1 | `db::REMOVED_RECORD` | `0x4df60a8` | `a860c4c0f97f00000000000039000000` |
| `0x587a3f0` | `CITY` | Players, Staff, Clubs & Dynamics | 58,475 | 88 | 1 | `db::CITY` | `0x4f478c8` | `c878d9c0f97f00000000000005000000` |
| `0x587b5e8` | `TEAM` | Players, Staff, Clubs & Dynamics | 44,897 | 184 | 30 | `db::TEAM` | `0x4e42f38` | `382fc9c0f97f0000330000003b000000` |
| `0x586c810` | `FULL_CONTRACT` | Transfers & Contracts | 38,778 | 200 | 1 | `db::FULL_CONTRACT` | `0x4c5dfb8` | `b8dfaac0f97f00008003e77341020000` |
| `0x587f380` | `ACTUAL_PLAYER` | Players, Staff, Clubs & Dynamics | 29,407 | 968 | 1 | `db::ACTUAL_PLAYER` | `0x4e893d8` | `d893cdc0f97f0000bc93cdc0f97f0000` |
| `0x587a448` | `CLUB` | Players, Staff, Clubs & Dynamics | 23,042 | 368 | 1 | `db::CLUB` | `0x4e3c1c8` | `c8c1c8c0f97f0000000000003b000000` |
| `0x587fce0` | `CLUB_FINANCE_BASE` | Finance & Board | 22,930 | 56 | 1 | `db::CLUB_FINANCE_BASE` | `0x4e52768` | `6827cac0f97f000000000000f4030000` |
| `0x5882620` | `INTERNATIONAL_PLAYER_DATA` | National Teams & International | 22,221 | 192 | 1 | `db::INTERNATIONAL_PLAYER_DATA` | `0x4e8af88` | `88afcdc0f97f0000770000009c000000` |
| `0x587acc0` | `RETIRED_PERSON_NAME_STRINGS` | Awards & History & Records | 21,762 | 48 | 1 | `db::RETIRED_PERSON_NAME_STRINGS` | `0x4e233e8` | `e833c7c0f97f000018b00000a4b85477` |
| `0x5883f10` | `MANAGER_DETAILS` | Players, Staff, Clubs & Dynamics | 18,978 | 120 | 1 | `MANAGER_DETAILS` | `0x4f1b998` | `98b9d6c0f97f00000000000000000000` |
| `0x587b760` | `STADIUM` | Players, Staff, Clubs & Dynamics | 18,396 | 192 | 1 | `db::STADIUM` | `0x4f52b58` | `582bdac0f97f00000000000058020000` |
| `0x587f328` | `ACTUAL_NON_PLAYER` | Players, Staff, Clubs & Dynamics | 17,104 | 576 | 1 | `db::NON_PLAYING_DATA` | `0x4df6298` | `08cfd3c0f97f00009862c4c0f97f0000` |
| `0x587a5c0` | `COMP` | Schedule & Competitions | 8,249 | 432 | 1 | `db::COMP` | `0x4e41b88` | `881bc9c0f97f00000000000001000000` |
| `0x58ddce0` | `PLAYER_BOOKING_COUNT` | Players, Staff, Clubs & Dynamics | 6,483 | 16 | 1 | `sicomps::PLAYER_BOOKING_COUNT` | `0x5126538` | `3865f7c0f97f000041000100b1000000` |
| `0x587fb78` | `INT_DUTY_PLAYER_COUNT` | Players, Staff, Clubs & Dynamics | 5,873 | 24 | 1 | `db::INT_DUTY_PLAYER_COUNT` | `0x4e3ca08` | `08cac8c0f97f0000144beb07174beb07` |
| `0x5884348` | `TC_EXTENDED_CLUB_RECORDS` | Awards & History & Records | 5,638 | 2136 | 1 | `TC_EXTENDED_CLUB_RECORDS` | `0x4f20298` | `9802d7c0f97f000078f5d6c0f97f0000` |
| `0x586fdb8` | `PRESS_CONFERENCE_ANSWERED_QUESTION` | Media & Press & News | 4,850 | 192 | 5 | `PRESS_CONFERENCE_ANSWERED_QUESTION` | `0x4c90058` | `5800aec0f97f0000d05ceb5eb1000000` |
| `0x586c868` | `INTERACTION_COMMENT` | Media & Press & News | 4,458 | 200 | 1 | `db::INTERACTION_COMMENT` | `0x4c5e648` | `48e6aac0f97f00002921000100000000` |
| `0x587d080` | `FULL_TRANSFER_OFFER` | Transfers & Contracts | 4,003 | 208 | 1 | `FULL_TRANSFER_OFFER` | `0x50b7438` | `3874f0c0f97f000001000000b1000000` |
| `0x587a398` | `AWARD` | Awards & History & Records | 3,902 | 160 | 1 | `db::AWARD` | `0x4e57fe8` | `e87fcac0f97f00000000000006900100` |
| `0x587f278` | `RETIRED_PERSON_NAME_POINTERS` | Awards & History & Records | 3,883 | 48 | 1 | `db::RETIRED_PERSON_NAME_POINTERS` | `0x4e23bf8` | `f83bc7c0f97f00000200000036000000` |
| `0x587f3d8` | `ACTUAL_PLAYER_AND_NON_PLAYER` | Players, Staff, Clubs & Dynamics | 3,613 | 1216 | 1 | `db::ACTUAL_PLAYER_AND_NON_PLAYER` | `0x50eaaf8` | `f8aaf3c0f97f0000d4aaf3c0f97f0000` |
| `0x587b640` | `NATIONAL_TEAM` | National Teams & International | 3,586 | 264 | 1 | `db::NATIONAL_TEAM` | `0x4f23188` | `8831d7c0f97f00000000000005000000` |
| `0x58825c8` | `BASE_INTERNATIONAL_PERSON_DATA` | National Teams & International | 3,552 | 56 | 1 | `db::BASE_INTERNATIONAL_PERSON_DATA` | `0x4e8af48` | `48afcdc0f97f0000a000000091000000` |
| `0x5883f68` | `NATION_MANAGER_DETAILS` | National Teams & International | 3,542 | 912 | 1 | `NATION_MANAGER_DETAILS` | `0x4f1ba18` | `18bad6c0f97f0000509fae5fb1000000` |
| `0x586c7b8` | `BASIC_CONTRACT` | Transfers & Contracts | 3,500 | 40 | 1 | `db::BASIC_CONTRACT` | `0x4c5e528` | `28e5aac0f97f0000c005e77341020000` |
| `0x5887678` | `GAME_TEAM_COMP_STATS` | Schedule & Competitions | 2,600 | 488 | 1 | `GAME_TEAM_COMP_STATS` | `0x4f47f48` | `487fd9c0f97f00000201010102ffffff` |
| `0x587a7b0` | `LOCAL_REGION` | Core / Other | 2,532 | 112 | 1 | `db::LOCAL_REGION` | `0x4fc7f68` | `687fe1c0f97f000000000000a4630200` |
| `0x5871b28` | `FIXTURE` | Schedule & Competitions | 2,125 | 88 | 1 | `sicomps::FIXTURE` | `0x4e17768` | `6877c6c0f97f0000e8e97536b1000000` |
| `0x587f608` | `VIRTUAL_PLAYER` | Players, Staff, Clubs & Dynamics | 2,081 | 80 | 1 | `db::VIRTUAL_PLAYER` | `0x50df2d8` | `d8f2f2c0f97f0000c0f2f2c0f97f0000` |
| `0x587a630` | `DERBY` | Schedule & Competitions | 1,681 | 96 | 1 | `db::DERBY` | `0x5086578` | `7865edc0f97f000000000000b9790200` |
| `0x587cac0` | `APPEARANCE_MONEY_INFO` | Database & Save & Core | 1,591 | 40 | 1 | `db::APPEARANCE_MONEY_INFO` | `0x4f250e8` | `e850d7c0f97f0000a62aa704a62aa704` |
| `0x587c230` | `NEXT_SALE_PERCENTAGE_INFO` | Core / Other | 1,540 | 40 | 1 | `db::NEXT_SALE_PERCENTAGE_INFO` | `0x4e01c88` | `881cc5c0f97f00004848397748483977` |
| `0x5886a90` | `MOTD_MATCH_DATA` | Match & Tactics | 1,528 | 232 | 1 | `db::SCORELINE` | `0x4c595f8` | `f895aac0f97f00000000000000000000` |
| `0x587a698` | `FIXTURE_RECORD` | Schedule & Competitions | 1,508 | 56 | 24 | `db::FIXTURE_RECORD` | `0x4df6388` | `8863c4c0f97f0000ffffffffffffffff` |
| `0x587f538` | `SUPPORT_STAFF` | Players, Staff, Clubs & Dynamics | 1,407 | 168 | 1 | `db::SUPPORT_STAFF` | `0x50eb888` | `88b8f3c0f97f000074b8f3c0f97f0000` |
| `0x5889ad8` | `OBJECT_STORAGE_ENTRY<KEY_CLASS>` | Core / Other | 1,270 | 24 | 5 | `OBJECT_STORAGE_ENTRY<H, db>` | `0x4f8f9e8` | `e8f9ddc0f97f0000af460f002e0c0000` |
| `0x588a858` | `PRESS_CONFERENCE_HISTORY` | Media & Press & News | 1,232 | 184 | 2 | `db::SCORELINE` | `0x4c595f8` | `f895aac0f97f000000000000b1000000` |
| `0x587a1d8` | `PLAYER_TYPE` | Players, Staff, Clubs & Dynamics | 924 | 40 | 1 | `db::PLAYER_TYPE` | `0x4df5f48` | `485fc4c0f97f00000000000001000000` |
| `0x58843a0` | `TC_EXTENDED_NATION_RECORDS` | Awards & History & Records | 916 | 1608 | 1 | `TC_EXTENDED_NATION_RECORDS` | `0x4f20778` | `7807d7c0f97f000078f5d6c0f97f0000` |
| `0x587cd28` | `FAILED_CONTRACT_NEGOTIATION_INFO` | Transfers & Contracts | 889 | 32 | 1 | `db::FAILED_CONTRACT_NEGOTIATION_INFO` | `0x4f24d68` | `684dd7c0f97f000043843b7743843b77` |
| `0x587f4e0` | `OFFICIAL` | Core / Other | 761 | 344 | 1 | `db::OFFICIAL` | `0x508d958` | `58d9edc0f97f000048d9edc0f97f0000` |
| `0x587cb70` | `COMPETITION_BONUS_INFO` | Schedule & Competitions | 750 | 56 | 1 | `db::COMPETITION_BONUS_INFO` | `0x4f24f88` | `884fd7c0f97f00003ab3d7003ab3d700` |
| `0x586be90` | `SCORELINE` | Core / Other | 683 | 96 | 1 | `db::SCORELINE` | `0x4c595f8` | `f895aac0f97f000000000000b1000000` |
| `0x587a928` | `NATIONAL_TEAM_CONTAINER` | National Teams & International | 502 | 2200 | 1 | `db::NATIONAL_TEAM_CONTAINER` | `0x4e4e018` | `18e0c9c0f97f00000000000005000000` |
| `0x587f488` | `JOURNALIST` | Media & Press & News | 478 | 168 | 1 | `db::JOURNALIST` | `0x50428a8` | `a828e9c0f97f00008c28e9c0f97f0000` |
| `0x587a758` | `LEAGUE_BODY_CLUB` | Schedule & Competitions | 462 | 376 | 1 | `db::LEAGUE_BODY_CLUB` | `0x5085808` | `0858edc0f97f00005643000000943577` |
| `0x587a868` | `MEDIA_SOURCE` | Media & Press & News | 445 | 232 | 1 | `db::MEDIA_SOURCE` | `0x5085a38` | `385aedc0f97f00000000000012000000` |
| `0x58864c8` | `EXTENDED_COMP_RECORDS` | Schedule & Competitions | 434 | 1880 | 1 | `EXTENDED_COMP_RECORDS` | `0x4f35f28` | `285fd8c0f97f0000985ed8c0f97f0000` |
| `0x5879f70` | `WEATHER` | Core / Other | 398 | 136 | 1 | `db::WEATHER` | `0x4df42c8` | `c842c4c0f97f00000000000001000000` |
| `0x5884da8` | `EXTRA_TRANSFER_PAYMENT_INFO` | Transfers & Contracts | 338 | 32 | 1 | `db::EXTRA_TRANSFER_PAYMENT_INFO` | `0x4f27618` | `1876d7c0f97f000090a87037b1000000` |
| `0x587f430` | `AGENT` | Transfers & Contracts | 335 | 224 | 1 | `db::AGENT` | `0x4f9e068` | `68e0dec0f97f000054e0dec0f97f0000` |
| `0x586c360` | `LEAGUE_STAGE` | Schedule & Competitions | 327 | 464 | 2 | `sicomps::LEAGUE_STAGE` | `0x4f30088` | `8800d8c0f97f00000000000000000000` |
| `0x5879ec0` | `STAGE_NAME` | Schedule & Competitions | 288 | 64 | 1 | `db::STAGE_NAME` | `0x4df3f08` | `083fc4c0f97f00000000000001000000` |
| `0x587a8c8` | `NATION` | National Teams & International | 251 | 512 | 1 | `db::NATION` | `0x4e41708` | `0817c9c0f97f00000000000005000000` |
| `0x587ca68` | `LOAN_CONTRACT` | Transfers & Contracts | 239 | 256 | 1 | `db::LOAN_CONTRACT` | `0x4f2a0f8` | `f8a0d7c0f97f000008ae557641020000` |
| `0x588a8b0` | `NARRATIVE` | Core / Other | 220 | 160 | 1 | `SQUAD_BALANCE_NARRATIVE` *(+7 子类)* | `0x5093be8` | `982deec0f97f0000230e0001b1000000` |
| `0x5886520` | `GAME_COMP_STATS` | Schedule & Competitions | 217 | 4888 | 1 | `GAME_COMP_STATS` | `0x4f4ec48` | `48ecd9c0f97f00000000000000000000` |
| `0x586bd40` | `BASIC_GOAL_DESCRIPTION` | Match & Tactics | 214 | 56 | 1 | `db::BASIC_GOAL_DESCRIPTION` | `0x4c58e88` | `888eaac0f97f000000000000b1000000` |
| `0x586f798` | `LOAN_OFFER` | Transfers & Contracts | 210 | 296 | 1 | `LOAN_OFFER` | `0x4f82608` | `0826ddc0f97f000001000000b1000000` |
| `0x587ad40` | `STADIUM_CHANGE` | Players, Staff, Clubs & Dynamics | 177 | 112 | 1 | `db::STADIUM_CHANGE` | `0x5052f18` | `182feac0f97f00000000000006000000` |
| `0x587a568` | `CURRENCY_RECORD` | Awards & History & Records | 173 | 88 | 1 | `db::CURRENCY_RECORD` | `0x5049488` | `8894e9c0f97f00000000000002000000` |
| `0x587fef8` | `START_OF_SEASON_SETTINGS_INFO` | Schedule & Competitions | 152 | 16 | 1 | `db::START_OF_SEASON_SETTINGS_INFO` | `0x4e3ca68` | `68cac8c0f97f000001000000b1000000` |
| `0x588a2d0` | `COMPETITION_POSITION_BIO` | Schedule & Competitions | 141 | 744 | 1 | `db::SCORELINE` | `0x4c595f8` | `f895aac0f97f00000000000000000000` |
| `0x5879e68` | `INJURY` | Match & Tactics | 136 | 120 | 1 | `db::INJURY` | `0x4df3db8` | `b83dc4c0f97f00000000000001000000` |
| `0x587c9b8` | `B_CLUB_CONTRACT` | Transfers & Contracts | 134 | 104 | 1 | `db::B_CLUB_CONTRACT` | `0x50d20a8` | `a820f2c0f97f0000a856587641020000` |
| `0x5886410` | `OBJECT_STORAGE_ENTRY<KEY_CLASS>` | Core / Other | 134 | 24 | 1 | `OBJECT_STORAGE_ENTRY<VFIXTURE_GROUP_AND_YEAR, sicomps, db>` | `0x4f36588` | `8865d8c0f97f00000000000010000000` |
| `0x587a700` | `LANGUAGE` | Database & Save & Core | 126 | 64 | 1 | `db::LANGUAGE` | `0x5084718` | `1847edc0f97f00000000000001000000` |
| `0x586cff8` | `PRESS_CONFERENCE_QUESTION` | Media & Press & News | 118 | 176 | 1 | `PRESS_CONFERENCE_QUESTION` | `0x4c68e58` | `588eabc0f97f00001049ee5eb1000000` |
| `0x587fd38` | `CLUB_FINANCE` | Finance & Board | 112 | 2232 | 1 | `db::CLUB_FINANCE` | `0x4e52c38` | `382ccac0f97f0000000000007a8e8400` |
| `0x587d028` | `B_CLUB_MOVE_OFFER` | Transfers & Contracts | 111 | 160 | 1 | `B_CLUB_MOVE_OFFER` | `0x4e00148` | `4801c5c0f97f000001000000b1000000` |
| `0x587e640` | `OBJECT_STORAGE_ENTRY<KEY_CLASS>` | Core / Other | 76 | 24 | 1 | `OBJECT_STORAGE_ENTRY<VACTUAL_COMP_ID, sicomps, db>` | `0x4e1b978` | `78b9c6c0f97f0000000000009a1b0000` |
| `0x58848d8` | `CLUB_CUP_POINTS` | Schedule & Competitions | 69 | 32 | 1 | `db::CLUB_CUP_POINTS` | `0x4f264d8` | `d864d7c0f97f00000000000000000000` |
| `0x587eb98` | `CLUB_MANAGER_DETAILS` | Players, Staff, Clubs & Dynamics | 64 | 216 | 1 | `CLUB_MANAGER_DETAILS` | `0x4f1ba98` | `98bad6c0f97f0000c0b6ae5fb1000000` |
| `0x587cb18` | `PLAYER_BUY_BACK_INFO` | Players, Staff, Clubs & Dynamics | 46 | 40 | 1 | `db::PLAYER_BUY_BACK_INFO` | `0x4f24ed8` | `d84ed7c0f97f000001006c0701006c07` |
| `0x5884b98` | `TEAM_DIVISION_SQUAD_SELECTION_TOTAL_VALUES_INFO` | Schedule & Competitions | 33 | 40 | 1 | `db::TEAM_DIVISION_SQUAD_SELECTION_TOTAL_VALUES_INFO` | `0x4f24cb8` | `b84cd7c0f97f000020e5a24bb1000000` |
| `0x5884c48` | `MLS_CLUB_INFO` | Players, Staff, Clubs & Dynamics | 30 | 80 | 1 | `db::MLS_CLUB_INFO` | `0x4f25348` | `4853d7c0f97f0000e0db8e7741020000` |
| `0x587ac60` | `REGION` | Core / Other | 28 | 112 | 1 | `db::REGION` | `0x4f29b08` | `089bd7c0f97f00000000000001000000` |
| `0x5885380` | `YOUNG_PLAYER_MAX_CONTRACT_LENGTH_EXEMPTIONS_USED_IN_SEASON_INFO` | Transfers & Contracts | 24 | 16 | 1 | `db::YOUNG_PLAYER_MAX_CONTRACT_LENGTH_EXEMPTIONS_USED_IN_SEASON_INFO` | `0x4f28d58` | `588dd7c0f97f0000043feccfb0000000` |
| `0x587cc20` | `ARRANGED_FRIENDLY_INFO` | Core / Other | 23 | 32 | 1 | `db::ARRANGED_FRIENDLY_INFO` | `0x4e04ee8` | `e84ec5c0f97f000060e7dc02e100ec07` |
| `0x5884568` | `MAX_PLAYERS_ON_LOAN_IN_SEASON_INFO` | Transfers & Contracts | 15 | 16 | 1 | `db::MAX_PLAYERS_ON_LOAN_IN_SEASON_INFO` | `0x4f257e8` | `e857d7c0f97f00000000000001006500` |
| `0x5884ae8` | `MAX_PLAYERS_ON_LOAN_FROM_A_TEAM_INFO` | Transfers & Contracts | 13 | 16 | 1 | `db::MAX_PLAYERS_ON_LOAN_FROM_A_TEAM_INFO` | `0x4f26d88` | `886dd7c0f97f0000d202000001005500` |
| `0x58879e0` | `OBJECT_STORAGE_ENTRY<KEY_CLASS>` | Core / Other | 12 | 24 | 1 | `OBJECT_STORAGE_ENTRY<VTEAM_AWARD_HISTORY_ID, db>` | `0x4f4ced8` | `d8ced9c0f97f0000000000002e010000` |
| `0x5884bf0` | `SALARY_CAP_BANKING` | Core / Other | 12 | 40 | 1 | `db::SALARY_CAP_BANKING` | `0x4f27128` | `2871d7c0f97f0000501d1538b1000000` |
| `0x58844f8` | `FAILED_INTERMEDIARY_TRANSFER_NEGOTIATION_INFO` | Transfers & Contracts | 10 | 32 | 1 | `db::FAILED_INTERMEDIARY_TRANSFER_NEGOTIATION_INFO` | `0x4f24e18` | `184ed7c0f97f00002efddc022efddc02` |
| `0x58845c0` | `RECENT_CLUB_SUCCESS` | Players, Staff, Clubs & Dynamics | 10 | 24 | 1 | `db::RECENT_CLUB_SUCCESS` | `0x4f259c8` | `c859d7c0f97f0000803c2355b1000000` |
| `0x5885328` | `FOREIGN_PLAYERS_SIGNED_IN_SEASON_INFO` | Schedule & Competitions | 8 | 32 | 1 | `db::FOREIGN_PLAYERS_SIGNED_IN_SEASON_INFO` | `0x4f28c08` | `088cd7c0f97f000060d61438b1000000` |
| `0x587d180` | `FIXTURE_TO_PLAY_QUICK` | Schedule & Competitions | 7 | 80 | 1 | `FIXTURE_TO_PLAY_QUICK` | `0x4e0c6c8` | `c8c6c5c0f97f0000b06f115bb1000000` |
| `0x5879f18` | `AGREEMENT` | Core / Other | 6 | 56 | 1 | `db::AGREEMENT` | `0x4df4068` | `6840c4c0f97f00000000000001000000` |
| `0x5884618` | `NUMBER_OF_NON_EU_PLAYERS_SIGNED_FROM_ABROAD_PER_SEASON_INFO` | Schedule & Competitions | 6 | 48 | 1 | `db::NUMBER_OF_NON_EU_PLAYERS_SIGNED_FROM_ABROAD_PER_SEASON_INFO` | `0x4f25b18` | `185bd7c0f97f00000000000000000000` |
| `0x587cbc8` | `AWARD_BONUS_INFO` | Awards & History & Records | 4 | 40 | 1 | `db::AWARD_BONUS_INFO` | `0x4f25038` | `3850d7c0f97f0000d9580104d9580104` |
| `0x5884fb8` | `MAX_PLAYERS_OUT_ON_LOAN_IN_SEASON_INFO` | Transfers & Contracts | 4 | 16 | 1 | `db::MAX_PLAYERS_OUT_ON_LOAN_IN_SEASON_INFO` | `0x4f27d78` | `787dd7c0f97f00000100000000000000` |
| `0x586ce50` | `MLS_SLOTS_INFO` | Core / Other | 4 | 24 | 1 | `db::MLS_SLOTS_INFO` | `0x4c8c068` | `68c0adc0f97f000060b38a3241020000` |
| `0x5885170` | `PLAYER_MAX_WAGE_EXEMPTION_INFO` | Finance & Board | 4 | 32 | 1 | `db::PLAYER_MAX_WAGE_EXEMPTION_INFO` | `0x4f283b8` | `b883d7c0f97f0000b0e21438b1000000` |
| `0x5887178` | `MATCH_CONFIDENCE` | Match & Tactics | 3 | 304 | 1 | `db::SCORELINE` *(+1 子类)* | `0x4c595f8` | `f895aac0f97f000000000000b1000000` |
| `0x587ef10` | `HUMAN_NON_PLAYER` | Players, Staff, Clubs & Dynamics | 2 | 1408 | 1 | `db::NON_PLAYING_DATA` | `0x4df6298` | `0c17c7c0f97f00009862c4c0f97f0000` |
| `0x5884b40` | `MAX_OVER_23_PLAYERS_ON_LOAN_FROM_A_TEAM_INFO` | Transfers & Contracts | 2 | 16 | 1 | `db::MAX_OVER_23_PLAYERS_ON_LOAN_FROM_A_TEAM_INFO` | `0x4f26ec8` | `c86ed7c0f97f0000a402000001000000` |
| `0x5885488` | `MAX_PLAYERS_OUT_ON_LOAN_TO_A_TEAM_INFO` | Transfers & Contracts | 2 | 16 | 1 | `db::MAX_PLAYERS_OUT_ON_LOAN_TO_A_TEAM_INFO` | `0x4f29108` | `0891d7c0f97f000029464000014f4e5f` |
| `0x587cf58` | `TRANSFER_CONFIDENCE` | Transfers & Contracts | 2 | 256 | 2 | `db::CLUB_VISION_OBJECTIVE` | `0x4c6bc48` | `48bcabc0f97f0000ffff7fffb1000000` |
| `0x5884cf8` | `TRIALIST_MATCHES_INFO` | Match & Tactics | 2 | 24 | 1 | `db::TRIALIST_MATCHES_INFO` | `0x4f27398` | `9873d7c0f97f0000c09f2038b1000000` |
| `0x58847d0` | `MAX_PLAYERS_ON_LONG_TERM_LOAN_IN_SEASON_INFO` | Transfers & Contracts | 1 | 16 | 1 | `db::MAX_PLAYERS_ON_LONG_TERM_LOAN_IN_SEASON_INFO` | `0x4f26148` | `4861d7c0f97f00000000000001000000` |
| `0x5885010` | `NATIONAL_TEAM_SQUAD_SELECTION_MONEY_INFO` | National Teams & International | 1 | 40 | 1 | `db::NATIONAL_TEAM_SQUAD_SELECTION_MONEY_INFO` | `0x4f27eb8` | `b87ed7c0f97f000070be1438b1000000` |
| `0x587c908` | `OBJECT_STORAGE_ENTRY<KEY_CLASS>` | Core / Other | 1 | 24 | 1 | `OBJECT_STORAGE_ENTRY<G, db>` | `0x4e09738` | `3897c5c0f97f00000000000069000000` |
| `0x586f8e8` | `PERSON_SCORE_AND_JOB` | Players, Staff, Clubs & Dynamics | 1 | 24 | 2 | `db::CLUB_COMPETITION_VISION_OBJECTIVE` *(+3 子类)* | `0x4f2a9f8` | `80311f7441020000e0b27236b1000000` |
| `0x5884ca0` | `PLAYERS_ALLOWED_TO_BE_REGISTERED_INFO` | Players, Staff, Clubs & Dynamics | 1 | 64 | 1 | `db::PLAYERS_ALLOWED_TO_BE_REGISTERED_INFO` | `0x4f27268` | `6872d7c0f97f0000f0271538b1000000` |
| `0x588d280` | `PLAYER_TEAM_FORM_CONCRETE<SIZE>` | Players, Staff, Clubs & Dynamics | 1 | 192 | 1 | `PLAYER_TEAM_FORM_CONCRETE<$M_K0BE, db>` | `0x504d788` | `88d7e9c0f97f0000e081bb36b1000000` |

### 3.4 其余 136 个无虚表 POD 活跃对象池（Top 60，完整 242 池见 `active_pools_enriched.json`）

| Pool RVA | 池名 | 领域 | `used` | `slot_size` | Chunks | 样本首 16 字节 Hex |
|---|---|---|---:|---:|---:|---|
| `0x587ab40` | `PERSON_NAME` | Players, Staff, Clubs & Dynamics | 1,065,192 | 24 | 107 | `6c48ff36b1000000000000007a000100` |
| `0x588f600` | `DAYS_AT_CLUB_OR_NATION` | National Teams & International | 246,234 | 16 | 216 | `d0ed7236b10000001e00bb00b1000000` |
| `0x587b708` | `TEAM_KIT_FOR_YEAR` | Players, Staff, Clubs & Dynamics | 234,945 | 40 | 108 | `080808ff00f0f8ff080808ff080808ff` |
| `0x587ea90` | `TARGET_DATA` | Scouting & Recruitment | 151,811 | 8 | 29 | `03680000b8990000` |
| `0x58841e8` | `PLAYER_STATS` | Awards & History & Records | 149,974 | 32 | 138 | `b0014f5bb10000005400680001010100` |
| `0x588cd10` | `FULL_PLAYER_STATS_ARRAY` | Awards & History & Records | 131,446 | 136 | 129 | `000000000000000028001d0004000400` |
| `0x586bad8` | `DS_CLUB` | Players, Staff, Clubs & Dynamics | 96,170 | 48 | 91 | `0cf9ced4b00000000000000000000000` |
| `0x586fd18` | `PLAYER_PROGRESS_OBSERVATION` | Players, Staff, Clubs & Dynamics | 80,803 | 24 | 1 | `18dce2d2af0000000000000000000000` |
| `0x586ba80` | `DS_CITY` | Players, Staff, Clubs & Dynamics | 55,180 | 24 | 51 | `5a9201001db8b7007cd709d5b0000000` |
| `0x5880468` | `TEAM_IN_GAME_DATA` | Players, Staff, Clubs & Dynamics | 48,483 | 288 | 32 | `00000000000000000000000000000000` |
| `0x5871a78` | `DATE_IN_YEAR_FOR_YEAR` | Schedule & Competitions | 44,480 | 16 | 1 | `00e2444741020000e9078056b1000000` |
| `0x5882410` | `PERSON_PREFERENCES` | Players, Staff, Clubs & Dynamics | 43,623 | 80 | 1 | `9071c0cfb00000001072c0cfb0000000` |
| `0x586c258` | `KNOWLEDGE` | Scouting & Recruitment | 43,190 | 40 | 1 | `e8482225410200000000000000000000` |
| `0x5880518` | `PLAYER_STATS_INFO` | Awards & History & Records | 32,881 | 168 | 1 | `40da2c5bb100000048da2c5bb1000000` |
| `0x587fb20` | `CLUB_REGIONAL_DIVISION` | Schedule & Competitions | 32,495 | 12 | 1 | `f337a800f337a8000000024c` |
| `0x5882360` | `PLAYER_CALCULATION` | Players, Staff, Clubs & Dynamics | 27,702 | 20 | 1 | `ffffffffffffffff010000003101eb07` |
| `0x5882308` | `PLAYER_CAREER_STATS` | Awards & History & Records | 27,087 | 30 | 1 | `100010004800bd00bd000b0248000b02` |
| `0x5887518` | `PERSON_COMP_STATS` | Schedule & Competitions | 25,470 | 172 | 1 | `22240100e00500008d00020200000100` |
| `0x586f968` | `INTERNATIONAL_PLAYER_HAPPINESS` | National Teams & International | 24,738 | 32 | 1 | `10d36336b10000000000000000000000` |
| `0x58834e8` | `JOB_PREFERENCES` | Players, Staff, Clubs & Dynamics | 24,448 | 15 | 1 | `010f14011201010101010b01010101` |
| `0x587ff88` | `TEAM_CONTAINER_IN_GAME_DATA` | Players, Staff, Clubs & Dynamics | 24,006 | 176 | 1 | `c0a77037b1000000c8a77037b1000000` |
| `0x587fa70` | `CLUB_IN_GAME_DATA` | Players, Staff, Clubs & Dynamics | 23,504 | 304 | 1 | `ccffafd4b00000000000000000000000` |
| `0x5882908` | `INDIVIDUAL_TRAINING_INFO` | Training & Youth | 23,495 | 10 | 1 | `01006c070000ff0000ff` |
| `0x5886348` | `LEAGUE_TEAM_STATS` | Schedule & Competitions | 19,986 | 24 | 1 | `00000000000000000000000000000000` |
| `0x587c620` | `TCR_RECORDS_INFO` | Awards & History & Records | 19,978 | 384 | 1 | `d0fb985cb10000000000000000000000` |
| `0x586c200` | `KNOWLEDGE_ARRAY` | Scouting & Recruitment | 19,662 | 24 | 1 | `3012a834b1000000b012a834b1000000` |
| `0x58706b8` | `INDIVIDUAL_GOAL_ANALYSIS` | Match & Tactics | 18,664 | 24 | 1 | `88000000000000068040000001000000` |
| `0x5887c48` | `STADIUM_SIDE_LIST` | Players, Staff, Clubs & Dynamics | 18,395 | 68 | 1 | `f80a00000000141baf04000000001413` |
| `0x58883d8` | `INTERACTION_COMMENT_TEMPLATE` | Media & Press & News | 18,162 | 144 | 1 | `00000000000000000000000000000000` |
| `0x5882960` | `INDIVIDUAL_OOP_TRAINING` | Training & Youth | 17,353 | 12 | 1 | `01006c070000320032000000` |
| `0x5887620` | `BASE_PERSON_COMP_STATS` | Schedule & Competitions | 17,015 | 16 | 1 | `56550000d7b50000c400030301000000` |
| `0x587fe48` | `CLUB_OTHER_INCOME` | Finance & Board | 16,028 | 24 | 2 | `0100ea07b600eb07a503000000000000` |
| `0x586eb38` | `HOF_MANAGER_RECORD` | Awards & History & Records | 14,939 | 72 | 1 | `c089e33241020000283d252541020000` |
| `0x5886ae8` | `PLAYER_AND_DESCRIPTION` | Players, Staff, Clubs & Dynamics | 14,819 | 48 | 1 | `0080000100002000462b000057000000` |
| `0x58822b0` | `MATCH_EXPOSURE_DATA` | Match & Tactics | 14,040 | 224 | 1 | `300ac038b1000000380ac038b1000000` |
| `0x588fc78` | `STADIUM_CHOICE` | Players, Staff, Clubs & Dynamics | 13,360 | 16 | 1 | `00d449724102000000cb6634b1000000` |
| `0x5871ad0` | `DATE_IN_YEAR` | Schedule & Competitions | 12,759 | 96 | 1 | `4050dc32410200000000000000000000` |
| `0x58823b8` | `EXTRA_PLAYING_DATA` | Match & Tactics | 10,705 | 104 | 1 | `8013c038b10000008813c038b1000000` |
| `0x5882fa8` | `NON_PLAYER_TENDENCY_ARRAY` | Players, Staff, Clubs & Dynamics | 10,248 | 24 | 1 | `6086bf38b10000006886bf38b1000000` |
| `0x5880be0` | `NATION_PLAYER_USED` | National Teams & International | 9,487 | 88 | 1 | `9713000011009a199a191a1b1a1b9a0c` |
| `0x5880090` | `NEW_RESPONSIBILITY` | Players, Staff, Clubs & Dynamics | 9,420 | 12 | 1 | `ffffffff970004000201504c` |
| `0x5871db8` | `SERVER_PROPERTIES_FOR_CONTEXT` | Core / Other | 9,182 | 48 | 144 | `00000000000000000000000000000000` |
| `0x588d080` | `NEWGEN_PARAMETER` | Training & Youth | 8,997 | 16 | 1 | `86010000000000000000003f00000000` |
| `0x5881c48` | `AVAILABLE_FRIENDLY_TEAM` | Players, Staff, Clubs & Dynamics | 8,994 | 80 | 1 | `70b6b95ab10000007cb6b95ab1000000` |
| `0x588c7b0` | `TEAM_LAST_TACTICS` | Match & Tactics | 8,927 | 232 | 2 | `7118f318b418b618f7187919fb1b021a` |
| `0x587a4a0` | `CLUB_LINK` | Players, Staff, Clubs & Dynamics | 8,891 | 56 | 1 | `601e2a3241020000c07c453241020000` |
| `0x5882678` | `PLAYER_MATCH_AND_ACHIEVEMENT_ARRAY` | Match & Tactics | 8,408 | 168 | 1 | `0a8064ca8064cc8064ce8064d18064d3` |
| `0x588a358` | `HOF_MANAGER` | Awards & History & Records | 8,336 | 96 | 1 | `b0853b60b1000000b8853b60b1000000` |
| `0x587fc88` | `CAREER_PLAN` | Awards & History & Records | 8,171 | 16 | 1 | `b02b2732410200000101020302000000` |
| `0x5881a98` | `DS_CLUB_DATA` | Players, Staff, Clubs & Dynamics | 8,041 | 328 | 5 | `b5bbb700410200004cc035d0b0000000` |
| `0x587f120` | `MATCH_ANALYSIS` | Match & Tactics | 6,864 | 320 | 1 | `f0c6d936b100000000c7d936b1000000` |
| `0x587cf00` | `NEW_SALE_DATA` | Core / Other | 6,617 | 64 | 1 | `02000000010000008dcbd140df040000` |
| `0x586c748` | `CONTRACT_OFFER` | Transfers & Contracts | 6,144 | 72 | 1 | `01000000b10000000000000000000000` |
| `0x5879db8` | `COMMON_NAME_LINK` | Core / Other | 5,435 | 24 | 1 | `d80c0735b100000020b34336b1000000` |
| `0x587ce50` | `WANTED_STAFF` | Players, Staff, Clubs & Dynamics | 5,283 | 96 | 1 | `10e28e5fb100000010e28e5fb1000000` |
| `0x587fac8` | `OTHER_INCOME_ARRAY` | Finance & Board | 4,739 | 24 | 1 | `f0d14d4cb100000000d24d4cb1000000` |
| `0x58805d0` | `TEAM_FIXTURE_BLOCK` | Schedule & Competitions | 4,697 | 32 | 1 | `3a6feb073d6feb073c6feb073c6feb07` |
| `0x586bf50` | `DATABASE_RECORD_REFERENCE` | Awards & History & Records | 4,584 | 24 | 1 | `9a1f0019b1000000c8dce2d2af000000` |
| `0x5880378` | `COMP_HISTORY` | Schedule & Competitions | 4,429 | 96 | 2 | `4050dc3241020000e8e87136b1000000` |
| `0x587fa18` | `ELECTION` | Core / Other | 4,426 | 24 | 1 | `40c023324102000001006c0701006c07` |

---

## 4. 下一波高价值逆向目标推荐清单（单例 + 对象池成对深挖）

以下清单将本次实证的**全局管理器单例**与**活跃对象池**配对，按逆向投入产出比（核心玩法逻辑密度 × 实机对象丰富度 × 虚表/数据清晰度）分为三个优先级：

### P0：最核心模拟引擎子系统（直接决定转会、财务、青训、比赛与 AI 决策）

1. **转会与合同竞价系统（Transfers & Contracts）**
   - **入口单例**：`TRANSFER_MANAGER` (`0x586b520`), `AGENT_MANAGER` (`0x586bd88`), `LOAN_MANAGER` / 相关合同管理器（见 `live_singletons.json`）
   - **核心对象池**：`FULL_CONTRACT` (`0x586c810`, 38,778 活跃, `db::FULL_CONTRACT`, 200B), `ACCEPTED_BID_PLAYER_DATA` (`0x58824c0`, 499 活跃), `TRANSFER_OFFER` / `CONTRACT_OFFER` / `AGENT` 等 29 个活跃池（其中 19 个带 RTTI 虚表！）
   - **深挖价值**：AI 估价公式、转会费分期/附加条款权重、经纪人要价与合同谈判状态机、解约金/租借买断逻辑。
2. **财务、FFP 与董事会愿景系统（Finance & Board）**
   - **入口单例**：`BOARD_TAKEOVER_MANAGER`, `CLUB_VISION` / 财务与预算相关管理器（`Finance & Board` 域）
   - **核心对象池**：`CLUB_FINANCE_BASE` (`0x587fce0`, 22,930 活跃, `db::CLUB_FINANCE_BASE`, 56B), `FINANCE_TOTALS` (`0x5880db8`, 1,472 活跃, 48B), `CLUB_OTHER_INCOME`, `UEFA_TEAM_COEFFICIENT` 等 11 个活跃池
   - **深挖价值**：赞助商收入生成、工资帽/转会预算分配比例、FFP 财政公平审查、老板注资与俱乐部收购触发条件。
3. **球探、知识度与招募系统（Scouting & Recruitment）**
   - **入口单例**：`SHORTLIST_MANAGER` (`0x586b6f0`), 球探与招募管理器
   - **核心对象池**：`TARGET_DATA` (`0x587ea90`, 151,811 活跃, 8B), `KNOWLEDGE` (`0x586c258`, 43,190 活跃, 40B), `KNOWLEDGE_ARRAY` (`0x586c200`, 19,662 活跃, 24B)
   - **深挖价值**：球探知识度衰减与增长曲线、球员潜能星级评估误差模型、AI 俱乐部引援目标筛选打分公式。
4. **青训、Newgen 生成与球员成长系统（Training, Youth & Progression）**
   - **入口单例**：`TRAINING_MANAGER` (`0x586bee8`), `RETIREMENT_MANAGER` (`0x586f870`), 青训/发展相关管理器
   - **核心对象池**：`PLAYER_PROGRESS_OBSERVATION` (`0x586fd18`, 80,803 活跃, 24B), `INDIVIDUAL_TRAINING_INFO` (`0x5882908`, 23,495 活跃, 10B), `TEAM_TRAINING_INFO` (`0x58804c0`, 135 活跃, 27B), `NEWGEN_PARAMETER`, `RECOVERY`
   - **深挖价值**：CA/PA 成长观测记录、个人位置/专项训练权重、各国 Newgen 刷人参数与退役触发曲线。

### P1：比赛调度、战术与赛程规则引擎

5. **比赛日、战术与伤病负荷系统（Match, Tactics & Workload）**
   - **入口单例**：`TACTICS_MANAGER` (`0x586f940`), `MATCHDAY_MANAGER` (`0x586b518`), `MATCH_COORDINATOR` (`0x586b690`), `PLAY_FIXTURE_MANAGER` (`0x586b528`), `simatch::TACTIC_LOADER` (`0x586b6c0`)
   - **核心对象池**：`MATCH_EXPOSURE_DATA` (`0x58822b0`, 14,040 活跃, 224B), `INDIVIDUAL_GOAL_ANALYSIS` (`0x58706b8`, 18,664 活跃, 24B), `EXTRA_PLAYING_DATA` (`0x58823b8`, 10,705 活跃, 104B)
   - **深挖价值**：比赛日负荷与伤病概率耦合、AI 临场换人与战术调整、快速模拟（Quick Sim）与完整比赛引擎切换。
6. **赛事规则与日程编排系统（Schedule & Competitions）**
   - **入口单例**：`GAME_RULE_GROUP_MANAGER` (`0x586b6b0`, 32 vfuncs!), `sicore::EVENT_MANAGER` (`0x586b738`)
   - **核心对象池**：41 个赛事/赛程活跃池（17 个带虚表），覆盖 `DATE_IN_YEAR_FOR_YEAR` (44,480), `CLUB_REGIONAL_DIVISION` (32,495), `LEAGUE_TEAM_STATS` (19,986) 等
   - **深挖价值**：跨赛季升降级规则、欧战系数与抽签种子编排、赛事注册规则验证。

### P2：动态士气、人际互动、国家队与历史荣誉系统

7. **更衣室动态、承诺与 AI 主帅行为（AI, Dynamics & Staff）**
   - **入口单例**：`BACKROOM_ADVICE_MANAGER`, `JOB_CENTRE_MANAGER` (`0x586b868`), `AWOL_MANAGER` 及动态互动管理器
   - **核心对象池**：`PERSON_PREFERENCES` (`0x5882410`, 43,623 活跃), `JOB_PREFERENCES` (`0x58834e8`, 24,448 活跃), `MANAGER_DETAILS` (`0x5883f10`, 18,978 活跃, `MANAGER_DETAILS`), `INTERACTION_COMMENT_TEMPLATE` (`0x58883d8`, 18,162 活跃), `NON_PLAYER_TENDENCY_ARRAY` (10,248)
8. **国家队与国际赛事（National Teams）**
   - **核心对象池**：`DAYS_AT_CLUB_OR_NATION` (`0x588f600`, 246,234 活跃), `INTERNATIONAL_PLAYER_HAPPINESS` (24,738), `INTERNATIONAL_PLAYER_DATA` (22,221, `db::INTERNATIONAL_PLAYER_DATA`)
9. **媒体、新闻与荣誉历史（Media, Awards & Hall of Fame）**
   - **入口单例**：`AWARD_MANAGER`, `ACHIEVEMENTS_MANAGER`
   - **核心对象池**：`PLAYER_STATS` (149,974), `FULL_PLAYER_STATS_ARRAY` (131,446), `TCR_RECORDS_INFO` (19,978), `HOF_MANAGER_RECORD` (14,939), `HOF_MANAGER` (8,336)

---

## 5. 产物清单与可复现验证

- `live_singletons.json`：全部 326 个实机全局指针（301 个去重活跃实例）、127/132 `MANUAL_SINGLETON` 对齐表、vtable RVA 与前 32 个虚函数列表。
- `active_pools_enriched.json`：全部 273 个 `.xdata` 实机对象池（242 个活跃 `used > 0` + 29/31 个已初始化空池）、修正后 `MEMORY_POOL` 布局、106 个精确 RTTI 虚表对齐及 32 字节实机样本 Hex。
- `verify_live_singletons_pools.py`：只读一键复现校验脚本（约 0.30s 完成全量验证）。
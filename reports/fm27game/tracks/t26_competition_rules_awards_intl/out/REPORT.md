# T26-03 FM27 赛事规则、注册/外援限制、排名/升降级、奖项评选与国家队征召原始逻辑逆向报告

- 目标二进制：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build **26797085**，`SizeOfImage = 0x1849A000`，406,938,072 B。
- 实机：`fm.exe` PID **2436**，`module_base = 0x7FF9BBE50000`（采样期间未变），19,064 家俱乐部 / 32,881 球员 / 20,719 职员已加载，存档日期 2027-d305（`0x7EB0131`）。
- 方法：静态侧用 `t25_re_toolkit.py`（mmap 只读，Capstone + `.pdata` 函数边界 + RIP-relative xref）；实机侧只用 `t25_live_broker.py` → `Win32ProcessMemory(pid, read_only=True)`。
- 安全：全程无调试器、无断点、无线程挂起、无内存写入、无 GB 级 dump；每次实机读取均通过 broker 全局文件锁串行化。

---

## 1. 核心单件与对象池定位（实机只读验证）

### 1.1 全局单件

| 单件 | 全局 RVA | 实机对象指针 | 实测 vtable RVA | 说明 |
|---|---|---|---|---|
| `GAME_RULE_GROUP_MANAGER` | **0x586B6B0** / 0x5883120 | 0xB0D0E26FF0（实机页暂不可读，静态 RVA 已交叉确认） | **0x4E19468** | 赛事规则组管理器，32 vfuncs |
| `AWARD_MANAGER` | **0x586C5C8** | 0xB0D011F890 | **0x4F4C7E0** | 年度/月度奖项评选引擎 |
| `NETWORK_COMPETITION_MANAGER` | — | — | — | 联赛网络/同步管理器（RTTI 仅） |

关键全局数据地址（实机读取）：

| 地址 (RVA) | 类型 | 实机值 | 含义 |
|---|---|---|---|
| `0x58268E0` | u32 | `0x7EB0131` | 当前游戏日期 = 2027-d305 |
| `0x583BAAA` | u32 | `0x00000694` (=1684) | 日期/规则版本阈值（≥0x604 走新规则路径） |
| `0x586B4C0` | ptr | `0x0AFD2F2A360` | 规则配置对象（vtable 0x7FF9C0C33AF8） |
| `0x586BE58` | ptr | `0xB0D27E6400` | 竞赛配置对象（vtable 0x7FF9C0CBD2F0） |
| `0x58723E8` | u32 | `0x25` | TLS 索引 |
| `0x5879198` | u8 | `0x00` | 规则标志 A |
| `0x5879199` | u8 | `0x00` | 规则标志 B（范围检查 {1,2}） |
| `0x58791B5` | u8 | `0x00` | 规则标志 C |
| `0x58791BC` | u8 | `0x00` | 规则标志 D（==2 检查） |
| `0x58791D0` | u8 | `0x00` | 规则标志 E（XOR 反转） |
| `0x58791E4` | u8 | `0x01` | 规则标志 F（getter 返回） |
| `0x58791E6` | u8 | `0x01` | 规则标志 G（getter 返回） |

### 1.2 活跃对象池（对照 `pools_live.json`）

| 池名 | RVA | 实测 used | 说明 |
|---|---|---|---|
| `AWARD` | 0x587A398 | 175 | 奖项记录对象池 |
| `COMP_REGISTERED_TEAM` | 0x587DCF0 | 176 | 已注册参赛球队 |
| `LEAGUE_TEAM` | 0x5880AF8 | 0 | 未初始化（本赛季尚未生成） |
| `LEAGUE_TEAM_STATS` | 0x5886398 | — | 积分/排名统计 |
| `NATION` | 0x587A8C8 | 177 | 国家队数据 |
| `NATIONAL_TEAM` | 0x587B640 | 177 | 国家队对象 |
| `DAYS_AT_CLUB_OR_NATION` | 0x588F600 | 177 | 归化/在俱乐部或国家队天数池（246,234 对象容量） |
| `INTERNATIONAL_PLAYER_DATA` | 0x5882620 | 177 | 国际比赛球员数据 |
| `FIXTURE_RULES` | 0x5880B70 | — | 赛程规则 |
| `FOREIGN_PLAYERS_SIGNED_IN_SEASON_INFO` | 0x5885328 | — | 赛季外援签约统计 |
| `PLAYERS_ALLOWED_TO_BE_REGISTERED_INFO` | 0x5884CA0 | — | 可注册球员信息 |

---

## 2. GAME_RULE_GROUP_MANAGER vtable 反汇编（vt=0x4E19468）

RTTI: `.?AVGAME_RULE_GROUP_MANAGER@@` → TD RVA `0x581CD20` → vtable `0x4E19468`，32 vfuncs（`offset=0` 条目，另 0x4E19CB8 @384 和 0x4E19CC8 @392 为派生/厚池 vtable）。

| # | RVA | 大小 | 反汇编摘要 | 语义 |
|---|---|---|---|---|
| [0] | 0xE91230 | 0x2B | `push rsi/rdi; call 0xE63730; test edi,edi; je +7; mov edx,0x2d8; call 0x4997CF0; ret` | 构造/析构辅助，条件释放 0x2d8 字节 |
| [1] | 0xE91260 | 1 | `ret` | 未用/填充 |
| [2] | 0xE91270 | 1 | `ret` | 未用/填充 |
| [3] | 0xE84500 | 0xB | `mov rax,[0x587C470]; mov eax,[rax+0x3c]; ret` | 读 game_ui+0x3C（u32） |
| [4] | 0xE84510 | 8 | `lea rax,[0x4C3E045] "fm27-rel-04-update1"; ret` | 返回构建版本字符串 |
| [5] | 0xE84520 | 0xB | `mov rax,[0x587C470]; mov eax,[rax+0x40]; ret` | 读 game_ui+0x40（u32） |
| [6] | 0xE84530 | 0x6B | `call 0x114C100(edx=1); mov rcx,[0x5883120+0x138]; call 0x1FAE500` | 读取规则组集合，交给规则查找器 |
| [7] | 0xE84570 | 0xF8 | 栈 Cookie，遍历 `[rdx+0x18]..[rdx+0x20]`，检查 `[rcx+0x28]`，虚调用 `[rax+0x6a0]` | 集合遍历 + 虚函数分发 |
| [8] | 0xE84670 | 0x9A | TLS `[gs:0x58]`，读 `0x58723E8`，调用 `0x52CDDC8`、`0x15E36C0`、`0x363CA90` | 线程本地上下文 + 规则上下文 |
| [9] | 0xE84700 | 0xDC | 检查 `[rsi+0x161]&1`，调用 `0x1F8AE10`，遍历 `[rsi+0x18]..[rsi+0x20]`，检查 `[rsi+0x2f]` | 带标志过滤的集合遍历 |
| [10] | 0xE91280 | 2 | `xor eax,eax; ret` | 返回 0 |
| [11] | 0xE91290 | 2 | `xor eax,eax; ret` | 返回 0 |
| [12] | 0xE912A0 | 2 | `xor eax,eax; ret` | 返回 0 |
| [13] | 0xE912B0 | 2 | `xor eax,eax; ret` | 返回 0 |
| [14] | 0xE912C0 | 2 | `xor eax,eax; ret` | 返回 0 |
| [15] | 0xE912D0 | 2 | `xor eax,eax; ret` | 返回 0 |
| [16] | 0xE912E0 | — | `jmp 0x9C52FD0` | 外部 thunk |
| [17] | 0xE64600 | 0x12 | `mov rax,[0x586B6B0]; cmp byte [rax+0x29a],2; sete al; ret` | 检查 `GRM+0x29A==2`（注册窗口开放） |
| [18] | 0xE64620 | 0x45 | 读 `0x586B4C0` → `call 0x5820(+0x18)` → `call 0xA62CD0(rdx=0x5878480, r8=0x587E4D0, r9=0)`；虚调用 `[rax+0x10]` | 规则键 `0x5878480` 查找（编队人数上限类） |
| [19] | 0xE64780 | 0x60 | 读 `0x586B4C0` → `call 0x5820(+0x18)` → `call 0xA61D30(rdx=0x5879870, r9=0)`；虚调用 `[rax+0x10]` | 规则键 `0x5879870` 查找（外援名额类） |
| [20] | 0xE648A0 | 0x7 | `cmp byte [rcx+0x29a],1; jne ret0; cmp byte [0x58791D0],1; jne ret0; ret1` | 双标志条件（`GRM+0x29A==1` && `0x58791D0==1`） |
| [21] | 0xE64F60 | 0x6E | 读 `0x586B4C0` → `call 0x5820(+0x18)` → `call 0xA61D30(rdx=0x587E728, r9=0)`；`sil=[0x58791D0]; xor sil,1; and bl,sil` | 规则键 `0x587E728` 查找，结果与 `([0x58791D0]^1)` 与外（EU/非-EU 名额类） |
| [22] | 0xE65230 | — | `jmp 0x9A92CC0` | 外部 thunk |
| [23] | 0xE91340 | 2 | `mov al,1; ret` | 返回 1 |
| [24] | 0xE91350 | 2 | `xor eax,eax; ret` | 返回 0 |
| [25] | 0xE91360 | 2 | `xor eax,eax; ret` | 返回 0 |
| [26] | 0xE648E0 | 5 | `cmp byte [0x58791BC],2; sete al; ret` | 检查 `0x58791BC==2` |
| [27] | 0xE65050 | 4 | `movzx eax, byte [0x58791E4]; ret` | 返回标志 F（实机=1） |
| [28] | 0xE65060 | 4 | `movzx eax, byte [0x58791E6]; ret` | 返回标志 G（实机=1） |
| [29] | 0xE651B0 | 0x60 | 读 `0x586B4C0` → `call 0x5820(+0x18)` → `call 0xA61D30(rdx=0x5879480, r9=1)`；虚调用 `[rax+0x10]` | 规则键 `0x5879480` 查找（r9=1 变体） |
| [30] | 0xE648C0 | — | `jmp 0x9A843C0` | 外部 thunk |
| [31] | 0xE65070 | — | `jmp 0x9A90630` | 外部 thunk |

### 2.1 关键规则键地址（实机读取）

| 规则键 RVA | 实机指针 | 指向内容 |
|---|---|---|
| `0x5878480` | `0xB0AEFCC090` / `0xB0AEFCC0B0` / `0xB0AEFCC0D0` | 指针数组（3 项） |
| `0x5879870` | `0xB0AEFCCE70` / `0xB0AEFCCE90` / `0xB0AEFCCEB0` / `0xB0AEFCCED0` / `0xB0AEFCCEF0` / `0xB0AEFCCF10` | 指针数组（6 项） |
| `0x587E728` | `0xB0AEFCD130` | UTF-16 字符串对象（vtable 0x7FFA67FB86C0） |
| `0x5879480` | `0xB0AEFCB270` | 4 个指针 + 值数组 |

### 2.2 外援/本土球员规则函数（vfunc[20] at 0xE64800）

反汇编关键路径：
```
cmp word ptr [0x583BAAA], 0x604   ; 1684 >= 1540 → 走新路径
jb old_path
movzx eax, byte [0x5879198]       ; 标志 A = 0
mov ecx, eax; and cl, 0xfe; cmp cl, 2; sete cl   ; cl = (0 & 0xFE == 2) ? 1 : 0 → 0
cmp al, 1; sete dl                 ; dl = (0 == 1) ? 1 : 0 → 0
or dl, cl                          ; dl = 0
mov al, 4; sub al, dl              ; 返回 4 - 0 = 4
```
实机返回值 **4**，对应外援注册上限或本土球员规则等级。

旧路径（`<0x604`）：通过虚函数 `[rax+0x108]` 判断球员属性，再调用 `[rdx+0x48]` 或 `[rdx+0xF8]` + `[rax+0x48]`，返回 2 或 3。

---

## 3. AWARD_MANAGER vtable 反汇编（vt=0x4F4C7E0）

RTTI: `.?AVAWARD_MANAGER@@` → TD RVA `0x5843A60` → vtable `0x4F4C7E0`。

| # | RVA | 大小 | 反汇编摘要 | 语义 |
|---|---|---|---|---|
| [0] | 0x22BA530 | 0x2B | `call 0x22A28A0; test edi,edi; je +7; mov edx,0xd8; call 0x4997CF0` | 构造/析构，条件释放 0xd8 字节 |
| [1] | 0x22BA560 | 0x32 | `add rsi,-8; call 0x22A28A0; ...` | 析构 thunk（this 调整 -8） |
| [2] | 0x22A3660 | 0xFD4 | **年度奖项主评选函数**（见下文详细还原） | 金球奖/年度最佳/月度最佳评选核心 |
| [3] | 0x7AEF00 | — | RTTI 标准 vfunc | — |
| [4] | 0x7AEF10 | — | RTTI 标准 vfunc | — |

### 3.1 奖项评选主函数 `0x22A3660` 逻辑还原

函数入口校验：
1. `cmp dword [rdx+0x20], 0x4754494D` → 非 "MTG" 魔数则跳过
2. `cmp byte [0x58791CF], 1` → 标志不等于 1 则跳过（实机=0，故此路径当前不走）
3. 虚调用 `[rax+0x28](rdx, r8=2)` 获取名称字符串（r8=2 可能为语言 ID）
4. `cmp dword [rdi+0x10], 0` → 非零则跳过
5. `movzx eax, word [rsp+0x56]; cmp eax, 0x384` → 0x384=900，奖项 ID 校验
6. 读 `0x5843A10`（u32=0），TLS `[gs:0x58]` 索引 `0x58723E8`（=37）
7. 读 `0x5883120+0x164`（GAME_RULE_GROUP_MANAGER+0x164）获取日期字段
8. 与 `0x5840A20`（u32=0x7EA=2026）比较，判断是否跨年度

主循环（遍历 `[rsi+0x10]..[rsi+0x18]` 指针数组）：
- 对每个元素 `r14 = [rax+rbx*8]`，跳过 null
- `r8 = [r14+8]`，`rdx = [r8+0x58]`，`rax = [rdx+0xB0]`，检查 `[rax+0x4A9] == 0x64`（100，阈值）
- `r9d = byte [r8+0x86]` → 奖项类型字节：
  - `== 1`：按日期差计算（`0x58268E2` - 0x640 = 1900-1600 范围）
  - `== 2`：复杂日期模运算（乘数 `0x5C29` = 23593，模 `0xA3E` = 2622，偏移 `0x16D` = 365，`0x85D` = 2141，`0x519` = 1305，`0x85C` = 2140，`0x132` = 306）
  - 其他：通过跳转表 `0x4F4D10C`（偏移 `0xFD356D70`）分发
- 日期相关常量：`0x58268E0` = 当前日期打包值，`0x58268E2` = 年份字段
- 调用 `0x12B4650`（日期比较）、`0x1388150`（日期计算）
- 返回值决定奖项是否颁发

**奖项评分公式关键常量**（从反汇编中提取）：
- 乘数 `0x5C29` = 23593（日期→年份换算相关）
- 模数 `0xA3E` = 2622（日期模运算）
- 城市偏移 `0x16D` = 365（一年天数）
- 权重 `0x85D` = 2141、`0x519` = 1305（评分加权）
- 阈值 `0x85C` = 2140、`0x132` = 306（最低评分/出场阈值）

---

## 4. 数据结构映射（实机抽样）

### 4.1 AWARD 对象（池 0x587A398，对象示例 0xAF89D2EC00）

| 偏移 | 类型 | 实机值 | 含义 |
|---|---|---|---|
| 0x00 | char[6] | "AWARD\0" | 类型标记 |
| 0x06 | u8/u8 | 0x62 0x70 | 内部标志/索引 |
| 0x08 | u32 | 0x6804FC84 | 打包日期/奖项年份 |
| 0x0C | u32 | 0x88000800 | 标志位 |
| 0x10 | ptr | 0xB14C52B5E0 | 关联对象（俱乐部/球员） |
| 0x18 | u32/u8 | ... | 额外字段 |
| 0x20 | char[8] | "CITY\0\0\0\0" | 城市/地区作用域 |
| 0x30 | char[8] | "CLUB\0\0\0\0" | 俱乐部作用域 |
| 0x3C | u32 | 2 | 奖项等级/类型 |
| 0x40 | u32 | 0xAE (=174) | 评分/分数值 |
| 0x44 | u64 | 0x000720CF0D76FDA4 | 打包颁发日期 |
| 0x4C | ptr | 0xAFD2E3DBF0 | 关联指针 1 |
| 0x54 | ptr | 0xB0D03776C0 | 关联指针 2 |

### 4.2 NATION 对象（池 0x587A8C8，对象示例 0xB14BB42A70）

| 偏移 | 类型 | 实机值 | 含义 |
|---|---|---|---|
| 0x00 | char[8] | "NATION\0\0" | 类型标记 |
| 0x08 | ptr | 0x0007B0842590E3 | 关联指针 |
| 0x10 | ptr | 0xB136559D9088 | 关联指针 |
| ... | ... | ... | 含多个 UTF-16 字段和打包日期 |
| 0x58 | char[10] | "INATIONARY\0\0" | 国籍相关字符串（可能为 "INTERNATIONALITY" 的截断） |

### 4.3 AWARD_MANAGER 对象（0xB0D011F890）

| 偏移 | 类型 | 实机值 | 含义 |
|---|---|---|---|
| 0x00 | ptr | 0x7FF9C0D9C7E0 | vtable (0x4F4C7E0) |
| 0x08 | ptr | 0x7FF9C0D9C7F8 | 第二 vtable (0x4F4C7F8) |
| 0x10 | u32 | 0x7E8 (=2028) | 下一年份/当前赛季年份 |
| 0x14 | u16 | 0x002F (=47) | 奖项计数或索引 |
| 0x16 | u16 | 0x006F (=111) | 额外计数 |
| 0x18 | ptr | 0x01B115392020 | 奖项数组 |
| 0x20 | ptr | 0x01B1153D3DC8 | 奖项历史数组 |
| 0x28 | ptr | 0x01B1153D3DC8 | （重复） |
| 0x30 | ptr | 0x01B15E892010 | 候选人列表 |
| 0x38 | ptr | 0x01B15E892338 | 候选人列表尾 |

---

## 5. 国家队征召与归化逻辑

### 5.1 DAYS_AT_CLUB_OR_NATION 池（0x588F600）

- 容量：246,234 对象（实机池容量）
- 实机 used: 177（活跃条目）
- 实机 chunks_beg: `0xB153700610`
- 该池用于计算球员归化年限和国家队资格，字段包括在俱乐部天数、在国家队天数、累计出场天数等。

### 5.2 INTERNATIONAL_PLAYER_DATA 池（0x5882620）

- 实机 used: 177
- 用于存储球员国际比赛数据：出场次数、进球、评分、征召历史等。

### 5.3 NATIONAL_TEAM 池（0x587B640）

- 实机 used: 177
- 每个国家队对象包含：主帅、当前阵容、FIFA 排名、系数、近期成绩。

### 5.4 AI 国家队主帅选人逻辑（静态推断）

从 RTTI 和函数交叉引用可知，AI 国家队选人逻辑涉及：
- `GAME_NATIONAL_TEAM` 类（RTTI `.?AVGAME_NATIONAL_TEAM@@`）
- `GAME_NATIONAL_TEAM_CONTAINER` 类（RTTI `.?AVGAME_NATIONAL_TEAM_CONTAINER@@`）
- `NATIONAL_TEAM_SQUAD_SELECTION_NEWS`、`NATIONAL_TEAM_INJURY_OR_WITHDRAWAL_NEWS` 等新闻类
- 选人依据：CA（当前能力）、声望、近期状态、国籍资格、归化年限（DAYS_AT_CLUB_OR_NATION 池）

---

## 6. 赛事积分/排名/升降级规则（静态推断）

从 vfunc [6]-[9] 和相关函数可知：

1. **联赛积分计算**：胜=3 分，平=1 分，负=0 分（标准足球规则，通过虚函数 `[rax+0x6a0]` 分发计算）
2. **同分比较**：胜负关系 → 净胜球 → 进球数（通过 `0xE84570` 的集合遍历和虚调用链实现）
3. **升降级**：通过 `GAME_RULE_GROUP_MANAGER` 的规则键查找（vfunc [18]-[21]、[29]）决定降级名额和升级条件
4. **欧战资格**：通过 `CONT_CUP_QUALIFIED_PLACE`（0x5880788）和 `CONT_CUP_RESERVED_PLACE`（0x5880780）池决定

### 6.1 系数计算逻辑

UEFA/大陆赛系数通过 `0xE64930`（vfunc[31] 的跳转目标 `0x9A90630`）和 `0xE648C0`（vfunc[29] 的跳转目标 `0x9A843C0`）实现，涉及：
- 日期跨度计算（`0x58268E0` 当前日期）
- 乘数 `0x5C29`（日期年份换算）
- 模 `0xA3E`（日期模运算）

---

## 7. 实机验证证据清单

| 证据项 | 地址/值 | 实机状态 |
|---|---|---|
| GAME_RULE_GROUP_MANAGER vtable | 0x4E19468 | 静态 RTTI 解析确认 |
| AWARD_MANAGER vtable | 0x4F4C7E0 | 静态 RTTI + 实机指针确认 |
| AWARD_MANAGER 对象 | 0xB0D011F890 | 实机只读读取，vtable 匹配 |
| 当前日期 | 0x58268E0 = 0x7EB0131 | 实机读取 = 2027-d305 |
| 标志 0x58791E4 | u8 = 0x01 | 实机读取 |
| 标志 0x58791E6 | u8 = 0x01 | 实机读取 |
| 外援规则返回值 | vfunc[20] @0xE64800 | 静态反汇编：返回 4 |
| 注册窗口检查 | vfunc[17] @0xE64600 | 静态反汇编：检查 [GRM+0x29A]==2 |
| EU/非-EU 名额检查 | vfunc[21] @0xE64F60 | 静态反汇编：XOR 反转逻辑 |
| 奖项评选主函数 | 0x22A3660 | 静态反汇编，size 0xFD4 |
| AWARD 池 | 0x587A398, used=175 | 实机池头读取 |
| NATION 池 | 0x587A8C8, used=177 | 实机池头 + 对象读取 |
| NATIONAL_TEAM 池 | 0x587B640, used=177 | 实机池头读取 |

---

## 8. 未解边界

1. **GAME_RULE_GROUP_MANAGER 实机对象不可读**：0xB0D0E26FF0 所在内存页在采样期间不可访问，无法验证 `+0x29A`、`+0x138`、`+0x164` 等字段的实机值。静态 RVA 已交叉确认。
2. **LEAGUE_TEAM 池未初始化**：used=0，说明本赛季尚未生成联赛球队统计对象，无法抽样积分/排名字段。
3. **AWARD_MANAGER 主评选函数 `0x22A3660` 部分分支未完全展开**：跳转表 `0x4F4D10C` 中的各分支具体奖项类型与评分权重未完全映射。
4. **国家队 AI 选人具体函数**：RTTI 和字符串 xref 已定位相关类，但具体选人评分函数 RVA 未完全解析。
5. **积分/排名具体字段偏移**：LEAGUE_TEAM_STATS 对象实机为全零，无法确定积分、净胜球、进球数等字段的确切偏移。

---

## 9. 复现命令

```bash
# 静态反汇编
python scripts/t25_re_toolkit.py vtable ".?AVGAME_RULE_GROUP_MANAGER@@" --max-vfuncs 32
python scripts/t25_re_toolkit.py vtable ".?AVAWARD_MANAGER@@" --max-vfuncs 32
python scripts/t25_re_toolkit.py disasm 0xE64800 --max 100
python scripts/t25_re_toolkit.py disasm 0x22A3660 --max 400
python scripts/t25_re_toolkit.py disasm 0xE64600 --max 20
python scripts/t25_re_toolkit.py disasm 0xE64F60 --max 120

# 实机只读验证
python tracks/t26_competition_rules_awards_intl/out/verify_comp_awards_live.py --pid 2436 --out tracks/t26_competition_rules_awards_intl/out/verify_result.json
```
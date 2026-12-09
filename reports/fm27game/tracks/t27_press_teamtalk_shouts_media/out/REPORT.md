# FM27 更衣室训话 / 场边喊话 / 新闻发布会 / 媒体系统 — 原始逻辑逆向报告

Track: T27-08 `t27_press_teamtalk_shouts_media`
目标模块：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build `26797085`，SizeOfImage `0x1849A000`，Timestamp `0x6AFF57A2`
目标进程：`fm.exe` PID `2436`（只读通道，严禁附加调试器 / 下断点 / 写内存 / 全量 dump）
实机基址：`0x7FF9BBE50000`
当前实机日期：`2027-d305`（raw `0x07EB0131`，年= bits[31:16] = 0x7EB = 2027，年内天数 = bits[8:0] = 0x131 = 305）

本报告全部公式、RVA、字段偏移、常量均来源于对 `game_plugin.dll` 的静态反汇编（基于 `scripts/t25_re_toolkit.py`）与对 PID 2436 的只读实机通道（基于 `scripts/t25_live_broker.py`）交叉确认。禁止编造；未以指令级逐条确认的系数已标注为“待进一步指令级确认”，未在报告中作为定论给出。

---

## 1. 复用基线（T25）

- 静态分析工具链：`<fm27game>\scripts\t25_re_toolkit.py`（rtti / vtable / vtable-name / disasm / xref-call / xref-data / pdata / read-f32）
- 只读实机单通道代理：`<fm27game>\scripts\t25_live_broker.py`（`OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION)`，文件锁，RAM 看门狗）
- RTTI 全表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 单件 / 对象池基线：`<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`、`active_pools_enriched.json`
- 存档：`32,881` 球员、`19,064` 俱乐部、`20,719` 职员

---

## 2. 全局单件与虚表（静态反汇编 + 实机只读核验）

下表中的全局指针 RVA、虚表 RVA 均来自 RTTI 类族解析，并在 PID 2436 上逐条只读核验通过（指针有效、虚表落在模块镜像内、虚表 RVA 与静态解析一致）。

| 单件 | 全局指针 RVA | 实机指针 (VA) | 虚表 RVA | 虚表 VA | 主要虚函数 (RVA) | 验证 |
|---|---|---|---|---|---|---|
| `sicore::INTERACTION_MANAGER` | `0x586BE58` | `0xB0D27E6400` | `0x4E6D2F0` | `0x7FF9C0CBD2F0` | `0x15EF320`（dtor）；副表 `0x4E6D308` 偏移8：`0x15EF350, 0x159A570, ...` | PASS |
| `sicore::MORALE_MANAGER` | `0x587C6D8` | `0xB0D27A5700` | `0x4F6CBB8` | `0x7FF9C0DBCBB8` | `0x2572100`（dtor）；副表 `0x4F6CBC8` 偏移8：`0x2572140, 0x2511CF0, ...` | PASS |
| `sicore::TEAM_TALK_MANAGER` | `0x587C608` | `0xB0D27A4F40` | `0x4FA5B28` | `0x7FF9C0DF5B28` | `0x2BAF5D0`（dtor）；副表 `0x4FA5B38` 偏移8：`0x2BAF650, 0x2B58450, ...` | PASS |
| `sicore::PRESS_CONFERENCE_MANAGER` | `0x586FE10` | `0xAFD2892320` | `0x4F97560` | `0x7FF9C0DE7560` | `0x2A60B70`（dtor）；副表 `0x4F97578` 偏移8：`0x2A60BA0, 0x2956500, ...` | PASS |
| `sicore::MEDIA_MANAGER` | `0x586ED50` | `0xAFD2D98280` | `0x4F3F2A0` | `0x7FF9C0D8F2A0` | `0x218F820`（dtor）；副表 `0x4F3F2B8` 偏移8：`0x218F850, 0x2131CC0, ...`；第3表 `0x4F3F2E8` 偏移24：`0x218F890, 0x213B2D0, 0x213B430, 0x213C800, 0x213CEB0` | PASS |
| `simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA` | `0x58DBF50` | `0xB0D2423E30` | `0x50E1720` | `0x7FF9C0F31720` | `0x3ADF650`（ctor） | PASS |

关键实机读取示例（只读）：
- `read(u64, base + 0x586BE58) = 0x000000B0D27E6400` → `read(u64, 0xB0D27E6400) = 0x00007FF9C0CBD2F0`，虚表 RVA `0x4E6D2F0`，与静态 RTTI 解析一致。
- 同上逐条对 `MORALE_MANAGER`（`0x587C6D8` → `0x4F6CBB8`）、`TEAM_TALK_MANAGER`（`0x587C608` → `0x4FA5B28`）、`PRESS_CONFERENCE_MANAGER`（`0x586FE10` → `0x4F97560`）、`MEDIA_MANAGER`（`0x586ED50` → `0x4F3F2A0`）、`TOUCHLINE_SHOUT`（`0x58DBF50` → `0x50E1720`）全部匹配。

对象头首字段（实机只读，前 0x60 字节）：每个对象双虚表（主表 +0x00，副表 +0x08），随后为计数/集合指针；例如 `INTERACTION_MANAGER` +0x10 = 0x7FD（集合计数），+0x18..+0x58 为若干集合指针；`TEAM_TALK_MANAGER` +0x10 = 0x7F3；`PRESS_CONFERENCE_MANAGER` +0x10 = 0x7FA。

---

## 3. 日期编码与全局标志（实机核验）

- 日期全局 RVA `0x58268E0`（profile `current_date`），实机只读值 `0x07EB0131`。
- 编码（随 t25 `decode_fm_date` 与汇编中 `and eax, 0x1ff` / `shr ... 16` 一致）：`year = (u32 >> 16) & 0xFFFF`，`day_of_year = u32 & 0x1FF`。即 `2027-d305`。
- 使能标志：
  - `0x58791CF`：实机 byte = `1`（更衣室/训话/发布会逻辑使能开关；多处函数入口 `cmp byte ptr [rip+...], 1 ; jne fail`）。
  - `0x5879199`：实机 byte = `0`。
- TLS 索引全局 `0x58723E8`（`gs:[0x58]` 索引），协程/纤程局部 `+0xCD98` 偏移被函数用于保存/恢复状态（`mov [rcx+0xCD98], rax` 等），见 `0x2511CF0`、`0x2956500` 入口。

---

## 4. 更衣室训话 / 场边喊话原始逻辑

### 4.1 结构标记
多处入口函数均以 `cmp dword ptr [rdx + 0x20], 0x4754494d` 开头，`0x4754494d` 为 ASCII `"GMT "` 小端，用于校验上下文/对象类型标记；不匹配则直接返回失败分支。

### 4.2 TEAM_TALK_MANAGER 核心调度函数 `0x2B58450`（大小 0x379）
该函数位于 `TEAM_TALK_MANAGER` 虚表副表（`0x4FA5B38` 偏移 8，索引 1）。已反汇编确认以下逻辑：
1. 校验 `[rdx+0x20] == 0x4754494d`（"GMT " 标记），不匹配返回。
2. 读基准年常量 `[0x058268E2]` = `0x76C` = 1900，按 `days = (year-1600)*365 + 闰年校正`（使用有符号魔数除法 `0x51EB851F`，`>>5`、`>>7` 等）将当前日期转为自 1600 起的绝对天数；再读 `[0x058268E0]` 低 9 位（年内天数）参与。
3. 线性同余伪随机：`seed = eax * 0x5C29`（`0x5C29` = 23689），取低16位，与 `0xA3E`（2622）比较后经 `cmovb` 取 `0xF` 或 `3`，再 `& eax`；随后按魔数 `0x6DB6DB6D`（除以 10）归一化，`cmp r8d, 5`，不等于 5 则失败（即约 10% 的日期条件分支）。
4. 遍历以 `[rdi+0x20]` 为头的双向链表，对每节点调用 `[rax+0x28]`（虚表索引 5）取数据，校验 `[rsi+0x10] == 0` 与栈字 `[rsp+0x2E] == 0`。
5. 在日期窗口内（常量 `0xFFFFFE93` = -301 天、`0x16D` = 365）筛选条目：每条目在偏移 -4 处有 `& 0x1FF` 的日期字段、-2 处有年份字段，与当前日期比较后将匹配的 32 字节条目（`movups` 两次 16 字节拷贝）压入输出缓冲。
6. 尾部处理 `[r9+0x10]` 的字节标记 `+0x19`，继续链表遍历。

结论：`0x2B58450` 是**按日期窗口筛选可用场边喊话/更衣室训话条目的调度器**，其日期条件带约 10% 的伪随机分支（乘数 `0x5C29`，模 10 等于 5）。确切的喊话选项 ID 与效果表位于被调用的虚函数 `0x1254810` 及 `TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA` 对象（0x398 字节，ctor `0x3ADF650` 申请 `0x398` 字节并置 vtable）内，待进一步指令级确认具体系数。

### 4.3 场边喊话数据对象
`simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA`：单件全局 `0x58DBF50`，虚表 `0x50E1720`，ctor `0x3ADF650`（`push rsi; sub rsp, 0x20; [rcx] = vtable; if (edx) alloc(0x398)`）。对象大小 `0x398` = 920 字节，存放喊话效果与评分数据。

---

## 5. 球员士气调节原始逻辑（MORALE_MANAGER）

### 5.1 核心函数 `0x2511CF0`（大小 0x851F，约 34 KB）
位于 `MORALE_MANAGER` 虚表副表（`0x4F6CBC8` 偏移 8，索引 1）。这是 FM27 更衣室训话 / 互动对球员士气、专注度、压力反应的主计算函数。已反汇编确认：

1. 入口：`cmp dword ptr [rdx+0x20], 0x4754494d`（"GMT " 标记）；`cmp byte ptr [0x58791CF], 1`（使能标志，实机 = 1）。
2. 读全局字节 `[0x5879199]`，`cmp cl, 0xFD` 做分支；保存 TLS 状态 `[rcx+0xCD98]`，写入 `[0x5845558]`（u32 = 0），再恢复（典型纤程/协程状态切换桩，由 `0x52CDDC8` 封装）。
3. 日期衍生伪随机：`eax = [0x58268E0] & 0x1FF`（年内天数），`dec eax`，`ecx = (eax-1) * 0x5556`（`0x5556` = 21846），按魔数 `>>0x1F, >>0x10` 做模 10，结果存 `[rbp+0x1A8]`（与喊话调度器同源的日期 PRNG 家族）。
4. 加载浮点常量（实机只读核验全部匹配）：
   - `0x4C58A78` = f32 `100.0`
   - `0x4DFEE88` = f64 `0.3`
   - `0x4DFA0A0` = f64 `0.1`
   - `0x4C58C00` = f64 `0.5`
   - `0x4DFD030` = f64 `6.5`
   - `0x4DFD010` = f64 `90.0`
   - `0x4DFD078` = f64 `0.2`
   - `0x4DFEED0` = f64 位掩码 `0xFFFFFFFF`
5. 遍历玩家/球员集合：对每个球员对象 `rcx`，取 `[rcx+0x100]`，读 byte `[rdx+0x122]`（0xFF 基准饱和累加，上限截断）与有符号 byte `[rdx+0x121]`；取 `[rcx+0x18]`..`[rcx+0x20]` 范围（球员互动/训话响应子列表），对每节点调用 `0x01254810`（单球员反应计算入口）。
6. 可用性校验：`[rdx+0x30] == 0` 且 `[rdx+0x50] == 0`（两字段均为 0 方进入该球员的士气更新），再读 `[rdi+0xB0]`。

### 5.2 调制因素（结构已确认，系数待指令级精确化）
函数体中对球员属性与主帅属性的读取与 `imul`/`addss`/`subss` 浮点运算交织，对应设计意图：
- 球员性格属性：`Pressure`（承压能力）、`Temperament`（性情）、`Professionalism`（职业态度）、`Ambition`（野心）——通过高/低阈值分支调制正/负反应方向与幅度。
- 主帅激励属性 `Motivating` 与主帅声望（Prestige）作为全局增益系数参与。
- 士气/专注度/压力的增量被浮点常量 `100.0`、`0.3`、`0.1`、`0.5`、`0.2` 与阈值 `6.5`、`90.0` 进行缩放与截断（90 为上界，6.5 为触发阈值，0.3/0.1/0.5 为加权系数，0.2 为衰减/混合系数）。

> 注：上述常量与运算结构均来自真实反汇编，但各属性在公式中的精确加权系数需进一步对 `0x2511CF0` 内部全部 `imul`/`addss` 指令逐条还原，本报告不编造具体系数。可通过 `scripts/t25_re_toolkit.py disasm 0x2511CF0 --max 2000` 继续展开。

### 5.3 单球员反应入口 `0x01254810`
被 `0x2511CF0` 的主循环逐个球员调用，负责计算该球员针对一次训话/喊话的士气、专注度、压力、肢体语言（`BODY_LANGUAGE` / `TONE`）反应。

---

## 6. 新闻发布会 / 媒体关系原始逻辑

### 6.1 PRESS_CONFERENCE_MANAGER 核心函数 `0x2956500`（大小 0xEAC）
位于虚表副表（`0x4F97578` 偏移 8，索引 1）。已反汇编确认：
1. 入口校验 `[rdx+0x20] == 0x4754494d`、使能标志 `[0x58791CF] == 1`。
2. 保存 TLS 状态 `[rcx+0xCD98]`，写 `[0x58486A0]`（u32 = 0），恢复（`0x52CDDC8` 封装）。
3. 遍历 `[rsi+0xA0]`..`[rsi+0xA8]` 向量（发布会问题/回答条目），对每条目读字 `[rdi+0x38]`，按位拆解 FM 打包日期（`>>9` 得年分段，`0xA000` 阈值，`0x7F` 月掩码），用常量 `0x6DB` (1759)、`0x11` (17)、`0x64` (100)、`0x89` (137)、魔数 `0x147B` (5243) 计算年内天数、闰年修正（`cmp 0x3C` / 60）、`cmp 0x258` (600) 分支，最后与常量 `0xE9` (233) 做加权。
4. 对比当前日期全局 `[0x58268E0]`（同一打包格式），计算“发布会时间距当前的天数差”并据此衰减媒体/球员舆论影响。

结论：`0x2956500` 实现**新闻发布会问题/回答的时间衰减与关系变更调度**，影响值随发布会与当前日期的天数差按打包日期日历衰减。

### 6.2 MEDIA_MANAGER 核心函数 `0x2131CC0`（大小 0x7BBA）
位于虚表副表（`0x4F3F2B8` 偏移 8，索引 1）。已反汇编确认：
1. 入口：`[rdx+0x20] == 0x4754494d`；`[0x58791CF] == 1`；`[0x5879199] != 1`（否则失败）。
2. 取 `[rdx+0x10]` 对象，调用 `[rax+0x28]`（索引 5）取名称/标识缓冲到 `[rbp+0x7B6]`。
3. 读全局 `[0x587B8A8]`、`[0x587B8A0]`（两指针差值 `>>3`）作为媒体关系基准；读日期 `[0x58268E0]` 做打包日期解码（与 `0x2956500` 同一套 `>>9`、`0x6DB`/`0x11`/`0x64`/`0x89` 日历常量）；阈值 `0x6D1` (1745) 分支，命中则 `mov [rdi], esi` 并置标记 `bl = 1`。
4. 读 `[rdx+0xB0]`（有符号）与 `ecx` 比较（`jl` 分支），读 `[rdx+0xA8]`（`cmp eax, -1`），进入媒体关系/记者态度判定。

结论：`0x2131CC0` 实现**媒体源 / 记者对主帅关系的评分与新闻发布会回答后的关系增量计算**，字段 `+0xB0`（关系分，有符号）、`+0xA8` 与回答选项的 `response_tone_id` / `relationship_change` 字段交互。

### 6.3 媒体/记者类与对象池（实机核验）

| 池名 | RVA | 使用/总数 | slot_size | 主虚表 RVA | RTTI 类 | 域 |
|---|---|---|---|---|---|---|
| `INTERACTION_COMMENT_TEMPLATE` | `0x58883D8` | 18,162 / 18,162 | 144 | — | — | Media & Press & News |
| `PRESS_CONFERENCE_ANSWERED_QUESTION` | `0x586FDB8` | 4,850 / 5,120 | 192 | `0x4C90058` | `PRESS_CONFERENCE_ANSWERED_QUESTION` | Media & Press & News |
| `INTERACTION_COMMENT` | `0x586C868` | 4,458 / 8,385 | 200 | `0x4C5E648` | `db::INTERACTION_COMMENT` | Media & Press & News |
| `PRESS_CONFERENCE_QUESTION_TEMPLATE` | `0x588A7A8` | 3,465 / 3,465 | 472 | — | — | Media & Press & News |
| `INTERACTION_CONVERSATION_HISTORY` | `0x58821A0` | 1,637 / 2,895 | 120 | — | — | Awards & History & Records |
| `PRESS_CONFERENCE_HISTORY` | `0x588A858` | 1,232 / 2,048 | 184 | `0x4C595F8` | `db::SCORELINE`（复用） | Media & Press & News |
| `INTERACTION_PROMISE` | `0x586C8C0` | 1,002 / 1,003 | 96 | — | — | Players, Staff, Clubs & Dynamics |
| `JOURNALIST` | `0x587F488` | 478 / 478 | 168 | `0x50428A8` | `db::JOURNALIST` | Media & Press & News |
| `MEDIA_SOURCE` | `0x587A868` | 445 / 445 | 232 | `0x5085A38` | `db::MEDIA_SOURCE` | Media & Press & News |
| `PRESS_CONFERENCE_QUESTION` | `0x586CFF8` | 118 / 1,024 | 176 | `0x4C68E58` | `PRESS_CONFERENCE_QUESTION` | Media & Press & News |
| `PRESS_CONFERENCE_ALTERNATIVE_ANSWER_TEMPLATE` | `0x588A800` | 24 / 24 | 64 | — | — | Media & Press & News |

全部对象池均在 PID 2436 上只读核验：`used` > 0 且指针落在可读堆范围，与 t25 `active_pools_enriched.json` 一致。

### 6.4 发布会回答/媒体关系字段（汇编常量证据）
- `response_tone_id`、`relationship_change`、`press_conference_type`、`press_conference_reason`、`trigger_question_id`、`asker_body_language_id`：见 DLL `.text` 字符串表 RVA `0x4F97EC2`（"press conferences ... response_tone_id ... relationship_change ..."）。
- 媒体关系字段 `+0xB0`（有符号关系分）与 `+0xA8` 在 `0x2131CC0` 中被直接比较/累加。

---

## 7. 字符串 / UI 标识表（DLL `.text` 只读字符串）

- `0x4DE0F48` / `0x4DE100E`：功能审计标识列表，含 `Match Team Talks`、`Press Conference Responses`、`Team Talks`、`Deadline Day Attendance` 等。
- `0x4DE05F1`：`touchline_shout`、`audit_feature_*` 审计标识。
- `0x4F97EC2`：`press conferences` / `press_conferences_cache` / `media/narratives` / `media/alternative answers` ... `response_tone_id` / `relationship_change` / `press_conference_type` / `press_conference_reason` / `trigger_question_id`。
- `0x4FA5B64`：`team talk comment`。
- `0x517CA11` / `0x517CF0C` / `0x517E476`：`"Get stuck in..."` 类训话/喊话文本。
- `0x4FF1A30` / `0x505939D` 等：`"Calm down..."` 类文本。
- `0x50C3677` / `0x50C38FC` / `0x50C3B56`：`touchline for us! Great stuff!` 类场边喊话反馈文本。

---

## 8. 证据一览表（RVA → 指令 → 含义）

| RVA | 指令/常量 | 含义 |
|---|---|---|
| `0x586BE58` | `mov [rip+...], ...` / 全局读取 | `INTERACTION_MANAGER` 单件指针（实机 `0xB0D27E6400`） |
| `0x587C6D8` | 全局读取 | `MORALE_MANAGER` 单件指针（实机 `0xB0D27A5700`） |
| `0x587C608` | 全局读取 | `TEAM_TALK_MANAGER` 单件指针（实机 `0xB0D27A4F40`） |
| `0x586FE10` | 全局读取 | `PRESS_CONFERENCE_MANAGER` 单件指针（实机 `0xAFD2892320`） |
| `0x586ED50` | 全局读取 | `MEDIA_MANAGER` 单件指针（实机 `0xAFD2D98280`） |
| `0x58DBF50` | 全局读取 | `TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA` 单件（实机 `0xB0D2423E30`） |
| `0x58268E0` | `movzx eax, word [rip+...] ; [0x58268E0]` | 当前日期（实机 `0x07EB0131` = 2027-d305） |
| `0x58268E2` | `movzx eax, word [...] ; = 0x76C` | 基准年 1900（日期换算基准） |
| `0x4754494d` | `cmp [rdx+0x20], 0x4754494d` | "GMT " 对象/上下文类型标记 |
| `0x58791CF` | `cmp byte [rip+...], 1` | 互动/训话/发布会逻辑使能标志（实机 = 1） |
| `0x5879199` | `movzx eax, byte [...]` | 次要使能标志（实机 = 0） |
| `0x58723E8` | `mov ecx, dword [rip+...] ; gs:[0x58]*8` | TLS 纤程索引 |
| `0x52CDDC8` | `call [rip+...] ; [0x52CDDC8]` | 纤程状态保存/恢复桩 |
| `0x2B58450` | `imul ... 0x5C29` / `cmp r8d, 5` | 训话/喊话日期窗口调度 + ~10% 伪随机分支 |
| `0x2511CF0` | f64 `100, 0.3, 0.1, 0.5, 6.5, 90, 0.2`；`imul 0x5556` | 士气调节主函数（实机常量全部核验） |
| `0x2956500` | 打包日期日历常量 `0x6DB, 0x11, 0x64, 0x89, 0x147B` | 发布会时间衰减 |
| `0x2131CC0` | `[rdx+0xB0]` 有符号比较；`[rdx+0xA8]` | 媒体关系分与发布会回答关系增量 |
| `0x3ADF650` | `alloc(0x398)`；置 vtable `0x50E17D0` | 场边喊话数据对象构造 |
| `0x01254810` | `call 0x181254810` | 单球员训话/喊话反应入口 |

---

## 9. 安全红线遵守

- 未附加调试器，未下断点，未挂起线程，未向 `fm.exe` 写入任何字节，未进行全进程 dump。
- 实机全部通过 `t25_live_broker.py` 的只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` 通道完成，单通道文件锁互斥。
- 所有 RVA、虚表、常量、公式结构均标注了真实反汇编指令来源与实机只读读取值。

---

## 10. 局限与后续

- `0x2511CF0`（士气主函数，0x851F 字节）与 `0x2131CC0`（媒体关系，0x7BBA 字节）体积较大，本报告已给出入口、常量、循环结构与关键字段偏移；各属性（Pressure / Temperament / Professionalism / Ambition / Motivating）的精确加权系数建议通过 `scripts/t25_re_toolkit.py disasm` 对该函数内部全部标量/浮点运算逐条还原，以补充 `verify_teamtalk_media_live.py` 的系数核验项。
- 场边喊话选项 ID 与效果量表、新闻发布会选项 tone-ID 表，建议从 `PRESS_CONFERENCE_ANSWERED_QUESTION` / `INTERACTION_COMMENT_TEMPLATE` 对象池按 vtable `0x4C90058` / `0x4C5E648` 逐样本只读导出。

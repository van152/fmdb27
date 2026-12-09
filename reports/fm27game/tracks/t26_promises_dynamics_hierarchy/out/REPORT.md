# T26-06 FM27 更衣室动力学 / 社交圈 / 球员承诺 / 凝聚力 / 主帅支持度 原始逻辑逆向报告

## 0. 安全与证据纪律

- 静态：`t25_re_toolkit.py` 对 `<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll`（Steam build **26797085**，406,938,072 B，`SizeOfImage=0x1849A000`，`Timestamp=0x6AFF57A2`）做 **只读 mmap** 反汇编（capstone x64）。
- 实机：`t25_live_broker.py` 全局文件锁串行化，`Win32ProcessMemory(pid=2436, read_only=True)`；**无调试器、无断点、无挂起、无写入、无全进程 dump**。
- 基线复用：`runtime/live_t25/rtti_all.txt`（6,307 条 RTTI）、`tracks/t25_live_singletons_pools/out/live_singletons.json`（301 单件）、`active_pools_enriched.json`（242 活跃池，已修正 `+0x10` 结构偏移）。
- 所有 RVA / 偏移 / 常量均给出反汇编指令或实机读值；无法确证的推论列入第 8 节“未解边界”。
- 实机基线：`fm.exe` PID **2436**，module base **0x7FF9BBE50000**，当前游戏日 `0x7EB0131`（2027-d305），32,881 球员 / 19,064 俱乐部 / 20,719 职员。

---

## 1. 类族、vtable、全局单件与活跃池

### 1.1 核心全局单件（实机 4/4 命中）

| 单件 | 全局 RVA | 期望 vtable | 实机对象 | 实机 vtable |
|---|---|---|---|---|
| `MORALE_MANAGER` | `0x587C6D8` | `0x4F6CBB8` | `0xB0D27A5700` | `0x4F6CBB8` ✓ |
| `PLAYER_BUYIN_MANAGER` | `0x587C550` | `0x506BD18` | `0xB0CFB64BC0` | `0x506BD18` ✓ |
| `DYNAMICS_PIVOTAL_MOMENTS_MANAGER` | `0x586FB80` | `0x504B148` | `0xB0AEF9B500` | `0x504B148` ✓ |
| `INTERACTION_MANAGER` | `0x586BE58` | `0x4E6D2F0` | `0xB0D27E6400` | `0x4E6D2F0` ✓ |

RTTI（type descriptor RVA）：`MORALE_MANAGER` `0x5845760`、`MANUAL_SINGLETON<MORALE_MANAGER>` `0x58460B0`、`PLAYER_BUYIN_MANAGER` `0x5851404` 附近、`DYNAMICS_PIVOTAL_MOMENTS_MANAGER` `0x584F904/0x584F958`、`INTERACTION_MANAGER` `0x4E6D080/0x4E6D7BC` 附近。

### 1.2 层级 / 社交圈判定规则类（RTTI → vtable → vfunc）

| 规则类 | TD RVA | vtable | vfunc[0] | 判定函数 vfunc[1] |
|---|---|---|---|---|
| `PLAYER_IS_TEAM_LEADER_IN_SQUAD` | `0x582CDD0` | `0x4E7A288` | `0x15F6410` | **`0x3E21680`** |
| `PLAYER_IS_INFLUENTIAL_MEMBER_OF_SQUAD` | `0x582CE10` | `0x4E7A308` | `0x15F6440` | `0x15C1E380`（经 `0x3E21830` 尾跳） |
| `PLAYER_IS_UNINFLUENTIAL_MEMBER_OF_SQUAD` | `0x582CE50` | `0x4E7A388` | `0x15F6470` | **`0x3E219E0`** |
| `PLAYER_SOCIAL_GROUP_IS_INFLUENTIAL` | `0x582CE90` | `0x4E7A408` | `0x15F64A0` | **`0x3E21DF0`** |
| `PLAYER_IS_INFLUENTIAL_MEMBER_OF_SOCIAL_GROUP` | `0x582CED0` | `0x4E7A488` | `0x15F64D0` | `0x15C1EF30`（经 `0x3E21B90` 尾跳） |
| `PLAYER_IN_MAIN_SOCIAL_GROUP` | `0x582CF20` | `0x4E7A508` | `0x15F6500` | **`0x3E22070`** |

其余相关 RTTI：`PLAYER_WOULD_BE_TEAM_LEADER_IF_HE_JOINED` `0x582D390`、`CLUB_HAS_FEWER_THAN_X_TEAM_LEADERS` `0x5827B60`、`OWN_PLAYER_RULE_PLAYER_IS_TEAM_LEADER` `0x582CDA0`、`PLAYER_HAS_OPINION_UNHAPPY_TEAMMATE` `0x582CF70`、`PLAYER_IS_SUPPORTING_UNHAPPY_TEAMMATE` `0x582CFB0`。

### 1.3 社交圈分类（字符串实证）

DLL 中 `icons/custom/social groups/` 一组连续字符串（RVA）：

| RVA | 字符串 | 含义 |
|---|---|---|
| `0x4E57C66` | `icons/custom/social groups/core` | 核心圈 Core |
| `0x4E57C86` | `icons/custom/social groups/2a` | 次级圈 2a |
| `0x4E57CA4` | `icons/custom/social groups/2` | 次级圈 2 |
| `0x4E57CC1` | `icons/custom/social groups/2b` | 次级圈 2b |
| `0x4E57CDF` | `icons/custom/social groups/other` | 其它 Other |

即 **Core / Secondary(2,2a,2b) / Other** 三层，与项目描述一致；`PLAYER_IN_MAIN_SOCIAL_GROUP` 判定为 `byte [person+0xB0] == 1`（`0x3E221C9`：`cmp byte ptr [r15+0xb0],1; adc dil,1`）。

### 1.4 对象池（静态创建点 + 实机读数）

| 池 | 全局 RVA | 字符串 RVA | 槽大小 | 初始容量 | 实机 used | flags |
|---|---|---|---|---|---|---|
| `PLAYER_HAPPINESS` | `0x5881D68` | `0x4E57D58` | **0x1C (28)** | `0x200 (512)` | **2,783** | `0x0` |
| `INTERACTION_PROMISE` | `0x586C8C0` | `0x4C5EB10` | **0x60 (96)** | `0x400 (1024)` | **1,002** | `0x1000` |
| `PLAYER_CONFIDENCE` | `0x58871D0` | — | 0x70 (112) | 32 | 12 | 0x1000 |
| `INTERACTION_COMMENT` | `0x586C868` | — | 0xC8 (200) | 256 | 4,458 | 0x1000 |
| `INTERNATIONAL_PLAYER_HAPPINESS` | `0x586F968` | `0x4C8D18A` | 0x20 (32) | — | 24,738 | — |

创建证据：

- `0x2F4EC10`：`lea rcx,[0x5881D68]; lea rdx,[0x4E57D58] "PLAYER_HAPPINESS"; mov r8d,0x200; mov r9d,0x1c; call 0x102A3A0(pool_init)`。
- `0x154BD60` 内有 **10 处**同样 `pool_init(...,0x200,0x1c)` 的惰性初始化分支（`0x154CA2D` … `0x154CE1D`），说明“球员不满”按 10 类原因记录复用同一池。
- `0x25C6F60`：`lea rcx,[0x586C8C0]; lea rdx,[0x4C5EB10] "INTERACTION_PROMISE"; mov r8d,0x400; mov r9d,0x60; call 0x102A3A0`；`0x328EF0` 为释放入口 `0x102A7F0`。

池结构（基线 `active_pools_enriched.json`，已修正 +0x10 偏移）：`+0x00 name ptr`、`+0x10 chunks_beg`、`+0x18 chunks_end`、`+0x28 first_free`、`+0x30 free`、`+0x34 used`、`+0x38 slot_size`、`+0x3C chunk_slots`、`+0x40 first_chunk_slots`。

---

## 2. 更衣室层级与社交圈影响力打分

### 2.1 层级判定函数 `0x3E21680`（Team Leader）

```
movzx ecx, byte [rdx+4]        ; 上下文位掩码
mov eax,0x38 ; test cl,1 -> +0x38
mov eax,0x50 ; test cl,2 -> +0x50
mov eax,0x20 ; test cl,4 -> +0x20
mov eax,8    ; test cl,8 -> +8
add rdx,rax; call 0xB8FD20     ; 取对应向量
...
call 0x4C35160 / [vtable+0x3E0] ; 取 squad
遍历多组向量，cmp [obj+0x28], rsi 命中则 dil=1；否则 dil=2；未命中 dil=0
return edi (0/1/2)
```

`0x3E219E0`（Uninfluential）结构相同。`0x3E21830`/`0x3E21B90` 是尾跳到 `0x15C1E380`/`0x15C1EF30` 的 thunk。

### 2.2 社交圈影响力：`0x1539840`（两人关系分）与 `0x3E21DF0`（圈影响力）

`0x1539840`（size `0x1393`）是可实证的配对关系评分函数，关键常量与指令：

| 指令位置 | 指令 | 常量/含义 |
|---|---|---|
| `0x15398B6` | `mov edi,0xFFFFFFCE` | 初始分 **-50** |
| `0x1539936` | `mov eax,0xC8` / `r12d=eax` | 默认满分 **200** |
| `0x1539B88` | `imul r8d,r8d,0x168` | “相处天数” × **360**（一季天数），存于 16 字节条目 `+8` 的有符号字节 |
| `0x1539BC3` | `movss xmm1,[0x4DE54C8]` | **360.0** 归一 |
| `0x1539BCF` | `movss xmm2,[0x4C58C08]` | clamp **[1,10]** |
| `0x1539BED` | `movss xmm6,[0x4C594D0]` | 阈值 **0.75** |
| `0x1539C27` | `ucomiss xmm6,[0x4C5ECE4]` | 阈值 **3.0** |
| `0x1539C54` | `movss xmm1,[0x4C5ECEC]` | **5.0** |
| `0x1539C81` | `mulss xmm2,[0x4E216B0]` | **-10.0** |
| `0x1539C89` | `addss xmm2,[0x4C58A78]` | **+100.0** → `score = 100 - 10*abs(diff)`，`cvttss2si r13d` |
| `0x1539CB2/0x1539CD6` | `mov ecx,0x15; sub ecx,eax; idiv ecx` | **21 - age** 修正（age 来自 `[vtable+0x578]`） |
| `0x1539CF0` | `mulss xmm0,[0x4C58A78]` | ×100 → 比例分 |

`0x3E21DF0`（`PLAYER_SOCIAL_GROUP_IS_INFLUENTIAL`）汇总上述分数：

```
sum = 0; count = 0
for each member in group:
    skip member==NULL or member==subject
    sum += 0x1539840(member, subject)
if count > 0:
    avg = sum / count                 ; idiv at 0x3E21FB9
    dil = (avg >= 0x96) ? 1 : 0        ; 阈值 150 (0x96)
    dil += 1                           ; 返回 1=true / 2=false
else return 0
```

即**社交圈被认为“有影响力”的阈值为成员平均关系分 ≥ 150**。`0x3E22070`（Main Social Group）则读 `byte [person+0xB0]`。

### 2.3 群体占比函数 `0x1539150`

`0x1539150(context, key, key2)` 计算两个向量中匹配 ID 的占比之和：

```
ratio1 = count( [ctx+0x80] 向量元素[+0x28] == key ) / key
ratio2 = count( [ctx+0x80]+0x20 向量元素[+0x28] == key2 ) / key2
return ratio1 + ratio2
```

负数分母走 `(n>>1 | n&1)*2` 的对齐修正（`0x15391E0`），`0x154BF96` 用它把整数基准乘成 [−100,100]：`cvtsi2ss + mulss + cvttss2si + clamp(-100,+100)`。

---

## 3. 球员承诺（Promises）与违约惩罚

### 3.1 承诺理由枚举（75 项，完整解码）

`0x4186590`（size `0x4A2`）读取 `u16 [contract+0x1FC]`，以 75 项跳转表 **`0x51D8AC0`** 分派（索引 0..74，`cmp rax,0x4A; ja default`）。已逐项解码得到 74 条字符串，索引 → 文本见 `dynamics_promises_catalog.json → promise_reason_enum` 与 `out/work/promise_reason_enum.txt`。节选：

| enum | 文本 |
|---|---|
| 0 | `none` |
| 1–3 | play in preferred position / role 未兑现或价值低 |
| 4–9 | squad number / captain / vice captain 承诺 |
| 10–14 | penalty / free kick / set piece taker 承诺 |
| 15–17 | stepping stone 承诺 |
| 18–21 | big pay rise / training facilities / coaching staff / language course |
| 22–27 | play next season / cup matches / first team expectations |
| 28–31 | coaching course 承诺 |
| 32–36 | signing to help settle 承诺 |
| 37–40 | better playing partner 承诺 |
| 41–43 | future non-playing role 承诺 |
| 45–54 | long term / league / cup expectations；strengthen squad |
| 55–58 | strengthen GK/DEF/MID/ATT |
| 60–63 | agreed playing time 降级/移除 |
| 64–74 | agreed playing time pathway 目标（trains/plays well, goals, assists, clean sheets） |

索引 **44** 落到默认 `0x4186A1B`（未分配字符串）。

字段名实证：`promise_id` @ `0x4E84318`、`promise_condition_id` @ `0x4E6D7D0`、`promise_condition/time_frame` @ `0x4F97B35/0x4F97B22`、`broken_promises/new_promises` @ `0x4F97B05/0x4F97B15`、`happiness_reason/category` @ `0x4F97B47/0x4F97B58`（均在 `0x295B090` 注册）。`INTERACTION_MANAGER_seed_promise_progress_counters_fm27` 注册于 `0x15FB729`，注册函数 `0x15FB5C0`；补丁 `INTERACTION_MANAGER_remove_incorrectly_added_unhappiness_when_position_and_role_promise_dropped_fm24` @ `0x4E6D108`。

### 3.2 违约 → 不满记录（核心函数 `0x25C9D80`，size `0x200E`）

入口从栈参读取 `u16 [obj+0x1FC]` 作为 reason（`0x25C9E3E`），保存到 `[rsp+0x88]`。以 `reason-0x33` 为索引的 19 项跳表 **`0x4F72F60`**：

| reason | 跳表目标 | 动作 |
|---|---|---|
| `0x33` (51) | `0x25C9F2F` | `dl=0x1E(30)`, `r8w=0x450`, `r9b=0xFF` → call `0x1AF61F0`；成功后 `word [slot+0x14]=reason`, `byte [slot+0x1B] |= 0xC` |
| `0x3F` (63) | `0x25C9F73` | 同上（level 30 → clamp 6） |
| `0x45` (69) | `0x25CA024` | `dl=0x0C(12)`, `r8w=0x44C`, `r9b=0xFF` → call `0x1AF61F0`；同样写 reason/flags |
| `0x3D` (61) | `0x25C9FB7` | 递归处理 `0x25C9D80` 子调用 |
| 其它 14 项 | `0x25CA073` | 不走创建不满路径 |

`0x1AF61F0` 的初始化指令给出 `PLAYER_HAPPINESS` 槽字段：

```
movabs rax,0x76C0001076C0001 ; [slot+0] 初始哨兵（运行期被日期覆盖）
mov dword [slot+8],  r12d     ; i32 id1
mov dword [slot+0xC],r13d     ; i32 id2
mov qword [slot+0x10],0
mov word  [slot+0x16],bx      ; u16 source/category (0x450 / 0x44C)
mov byte  [slot+0x18],al      ; u8 level = (arg3>=2 ? arg3 : 1)，再 min(6)
mov byte  [slot+0x19],r15b    ; u8 arg4 (0xFF)
```

违约常量：`30` 与 `12` 都被 clamp 成 **等级 6**（上限），说明这两类承诺违约按最高级别注入不满；flags `0xC`。

### 3.3 `PLAYER_HAPPINESS` 槽实机布局（28 B）

对 `0x5881D68` 第一块（`0xB153CC3DB0`）逐槽读取（前 24 槽全部有效）：

| 偏移 | 类型 | 实机样例 | 说明 |
|---|---|---|---|
| `+0x00` | u32 FM date | `0x7EB1202` = 2027-d290 | 起始日 |
| `+0x04` | u32 FM date | `0x7EB1202` | 结束日（有 `0x76C0001` 哨兵） |
| `+0x08` | i32 | `-1` / `8561` / `25906` | 关联 id1（person/team） |
| `+0x0C` | i32 | `-1` / `250` | 关联 id2 |
| `+0x14` | u16 | `0` | 承诺 reason（违约路径写 0x33..0x45） |
| `+0x16` | u16 | `0x256/0x321/0x32B/0x4B2/0x4CE/0x4CF/0x4D0/0x547` | 原因类别 |
| `+0x18` | u8 | `1,2,3,5`；少数 `0xFF` | **等级，已分级记录恒定落在 [1,6]**（与 clamp 一致）；`0xFF` 为未分级哨兵，本存档 8/512 槽出现，且这 8 槽 `reason=0x4A` |
| `+0x19` | u8 | `4,7,19,32,37,43` | 子状态 |
| `+0x1B` | u8 | `0` 或 `4` | 标志位 |

全槽扫描统计与直方图见 `verify_result.json`。

---

## 4. 团队凝聚力 / 更衣室氛围 / 主帅支持度

### 4.1 两个等级计算函数

| 函数 | size | 等级范围 | 字符串表 | 备注 |
|---|---|---|---|---|
| **`0x154BD60`** | `0x12FF` | **0..6**（7 级） | `0x50ECB88`（7×u16 token） | 用 `0x1539150` 比例做浮点缩放；`clamp(-100,+100)`（`0x154BF9E/0x154BFA9`） |
| **`0x154D6E0`** | `0x252` | **0..7**（8 级） | `0x50ECB96`（8×u16 token） | 16 B 条目 `(ptr, i32 value, u8 level@+0xF)`，纯整数平均 |

两者都由同一个汇总函数 `0x3BD60C0` 调用（调用点 `0x3BDD1B4` / `0x3BDD171`），随后按返回结果查 u16 token 表生成 `0x3BD60C0` 内的结果字符串。token 表实机/静态读出：

- `0x50ECB88`：`0x6C,0x50,0x6D,0x51,0x6F,0x70,0x69`
- `0x50ECB96`：`0x69,0x72,0x73,0x71,0x6C,0x6D,0x6F,0x70`

（为本地化字符串键的两字节 token，不是 ASCII 文本；具体文案映射见第 8 节。）

`0x154BD60` 的等级裁剪证据：

```
0x154CEAD: cmp edx,2; setl r9b; mov ebx,1; cmovge ebx,edx  -> lower bound 1/2
0x154CED0: mov r10d,6; cmovle r10d,r9d                      -> upper bound 6
0x154CEEB: mov ebp,5; cmovle ebp,r10d
返回 eax=ebp（0..6）
```

`0x154D6E0`：`0x154D7FA cmp r11d,2; cmovl r11d,1`（下界 1），`0x154D816 mov ebp,7; cmovle ebp,edx`（上界 7），返回 `eax=ebp`。

### 4.2 相关字段/更新动作

- `club_morale`：`0x111D86A movsx r14d,byte [rcx+0x121]`，字段名注册 `0x111D889`（`i8` 偏移 **0x121**）。
- `managerial_support` 字段名 `0x4F241AB`，序列化写点 `0x1D2D264`；`supporter_confidence` `0x4F24185` 写点 `0x1D2CF68`（同函数 `0x1D27CF0` 内）。
- 调试/追踪动作串（存在于 USIM 注册表中，0x48 B 一项，指针表起始 `0x5845560`）：
  `/GAME/MORALE/UPDATING_UNHAPPY_PLAYER_COUNTS`、`UPDATING_CLUB_MORALE`、`UPDATING_MORALE_BASED_UPON_CLUB_SITUATION`、`UPDATING_PLAYER_MOTIVATION_OFFSET`、`UPDATING_ALL_PLAYERS`、`UPDATING_PLAYER_MORALE`、`UPDATING_PLAYER_INTERNATIONAL_MORALE`（`0x4F6CCC8`..`0x4F6CDC2`）。
- 承诺处理追踪：`/GAME/INTERACTION/PROCESSING_INTERACTION_PROMISES` @ `0x4E6D7E5`（指针表 `0x5827110`）。
- `TEAM_IMPROVE_TEAM_COHESION_ACTION`（RTTI `0x5820E00`）、`TEAM_CHANGE_ALL_MORALE_ACTION`（`0x5820E90`）与对应 UI handler；`maximise_team_cohesion` @ `0x5055D40`（注册于 `0x3365E83`）。
- 观察类：`INTERACTION_SUMMARY_DRESSING_ROOM_ATMOSPHERE_CHANGE_OBSERVATION` `0x5845B40`、`INTERACTION_SUMMARY_MANAGER_SUPPORT_CHANGE_OBSERVATION` `0x5845BA0`、`INTERACTION_SUMMARY_MORALE_CHANGE_OBSERVATION` `0x5860430`。
- 建议类：`DRESSING_ROOM_ATMOSPHERE_LEVEL_ADVICE_SUGGESTIONS` `0x585C2A0`、`MANAGER_SUPPORT_LEVEL_ADVICE_SUGGESTIONS` `0x585C4B0`、`TEAM_HIERARCHY_MOVEMENT_ADVICE_SUGGESTION` `0x585CDF0`。

---

## 5. 球员不满 / 出场时间路径（Playing Time Pathway）

### 5.1 字段名与绑定点

| 字符串 | RVA | xref 函数 |
|---|---|---|
| `actual_playing_time` | `0x4F6CBE8` | — |
| `proposed_playing_time` | `0x4F6CBFC` | — |
| `expected_playing_time` | `0x4F6CC12` | `0x25598F0`（`0x2559BA3`） |
| `playing_time` | `0x4F6CC28` | `0x4183F00`、`0x2E30D70` |
| `new_playing_time` | `0x4F6CC35` | — |
| `requested_playing_time` | `0x4F6CDF4` | — |
| `playing_time_id` | `0x4C9D75D` | `0x7648A0`（`0x764B69`） |

出场时间档位 token（连续表 `0x4F87FDF`..`0x4F88023`）：`KEY_PLAYER`、`FIRST_TEAM`、`ROTATION`、`FRINGE`、`EMERGENCY BACKUP`、`HOT_PROSPECT`、`END_OF_CONTRACT`；另有 `FRINGE_PLAYER` `0x4EF71DB`、`Squad Rotation` `0x4F88167`、`First Team Football` `0x4F88FA8`。

### 5.2 承诺违约与 pathway 目标

`play in preferred position`、`captain`、`stepping stone`、`strengthen squad`、`agreed playing time pathway` 等 75 项理由已解码；与 pathway 直接相关的理由 enum 60–74（`lower initial agreed playing time` … `unwanted keep clean sheets agreed playing time pathway target`）。`0x25C9D80` 中 reason `0x45`（69=`unwanted score goals…`）触发等级 6 不满，reason `0x3F`（63=`unwanted agreed playing time pathway`）同样触发等级 6。

`OWN_PLAYER_RULE_PLAYING_TIME_CHANGED_TOO_SOON` `0x582C020`、`PLAYER_FAILED_AGREED_PLAYING_TIME_PROMISE_MATCHES_PLAYING_TIME_RULE` `0x582F4B0`、`PLAYER_HAS_ACTIVE_PLAYING_TIME_PROMISE` `0x582F6E0`、`PLAYER_CLUB_CONTRACT_PLAYING_TIME_OFFERS_REGULAR_STARTS` `0x582E060`、`SET_PREEMPTIVE_PLAYING_TIME_PATHWAY_TARGET_ACTION` `0x5823300` 构成 pathway 的规则族。

---

## 6. 实机验证摘要

`verify_dynamics_live.py` 通过 broker 全局锁串行读取，结果写入 `verify_result.json`。覆盖：PID/基址/build、4 单件 vtable、2 个核心池的槽大小/used/名称、PLAYER_HAPPINESS 全槽等级与日期合法性、承诺理由跳表与字符串、浮点点常量、社交圈 icon 串、RTTI/vtable 互相印证、字段名串、规则类 vfunc 首指令等。详见 `verify_result.json`。

---

## 7. 已确认公式汇总

1. **不满等级**：`level = min(6, max(1, (arg >= 2 ? arg : 1)))`，违约输入 30/12 → 6（`0x1AF61F0`）。
2. **不满影响分**：`clamp(round(base_i32 * ratio_f32), -100, +100)`（`0x154BF92..0x154BFB1`），其中 `ratio = 群体占比和`（`0x1539150`）。
3. **社交圈影响力**：`avg_pair_score = Σ 0x1539840(member,subject)/count`，`influential = (avg >= 150)`（`0x3E21DF0`）。
4. **配对关系分**：初始 −50；相处天数×360/360 后 clamp [1,10]；差异惩罚 `100 − 10·|diff|`；0.75/3.0/5.0 为分段阈值；21−age 修正（`0x1539840`）。
5. **层级等级**：7 级（0..6，`0x154BD60`）与 8 级（0..7，`0x154D6E0`）两套裁剪；等级→本地化 token 表 `0x50ECB88` / `0x50ECB96`。
6. **承诺理由枚举**：75 项，跳转表 `0x51D8AC0`，索引来源 `u16 [contract+0x1FC]`。

---

## 8. 未解边界（诚实列出）

1. **7 级 / 8 级函数与“更衣室氛围 / 主帅支持度”的最终文案映射**：两者只在 `0x3BD60C0` 中被调用并查 u16 token 表；token 对应的本地化文本需 `text_*.bank` 表解码，本次未做，故不把 `0x154BD60` 武断写成某一个 UI 指标。
2. **团队凝聚力（Team Cohesion）数值本身**：只定位到 `TEAM_IMPROVE_TEAM_COHESION_ACTION` / `maximise_team_cohesion` 与 RTTI；未找到从更衣室互动聚合到 cohesion 标量的公式函数与字段偏移。
3. **每日/赛后更新调度**：`/GAME/MORALE/UPDATING_*` 调试动作注册表已定位，但驱动这些动作的定时器/赛后入口 RVA 未定位。
4. **承诺进度跟踪与到期评估**：确认了 `seed_promise_progress_counters_fm27` 的注册（`0x15FB729`）与字段名，但进度计数器字段、时间帧阈值与到期判定函数未唯一定位。
5. **出场时间期望百分比阈值**（Star/Important/Regular Starter/Squad Player/Impact Sub → 具体 % 区间）：找到全部字段名、token 与规则类，但未找到带具体区间常量的比较函数；不臆测阈值。
6. **层级影响力得分的最终权重表**：`0x1539840` 完整公式跨 0x1393 字节、含多个虚调用，本报告确认了所有显式常量与分段阈值，但未逐虚调用还原每个输入语义（如具体性格属性权重）。
7. **`INTERACTION_PROMISE` 96 B 槽的逐字段语义**：实机确认 `u32 +0x00 = 3`、`u32 +0x04 = 177` 等稳定值，但除槽头外未完成全字段解释。

---

## 9. 文件清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本报告 |
| `dynamics_promises_catalog.json` | RTTI/vtable/池/字段/枚举/常量/函数/RVA 结构化目录 |
| `verify_dynamics_live.py` | 可重复运行的实机只读验证脚本 |
| `verify_result.json` | 实机只读验证结果（all_pass） |
| `DONE.md` | 完成摘要与未解边界索引 |

辅助工作文件在 `out/work/`（静态反汇编转储、枚举解码、实机探针原始 JSON）。

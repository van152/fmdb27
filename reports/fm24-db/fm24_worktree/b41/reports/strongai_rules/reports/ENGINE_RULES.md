# FM24 竞赛规则引擎：Hex-Rays 证据报告

- 输入镜像：D:\tmp\fm24\reports\strongai_rules\editor_source.exe
- SHA256：unavailable
- IDA：[9, 4, 260610]
- 分析方式：target-local ranges only; full program auto-analysis not run
- IDB 持久化：否；所有 IDA 分析只在内存进行，主项目数据库未写入。
- 说明：以下是反编译控制流证据；虚函数语义未恢复处明确保留为未知。

## 结论矩阵

| 规则 | 函数 | 证据结论 | 尚未解决 |
| --- | --- | --- | --- |
| LEAGUE-REQ-BACKUP | sub_1408DDCC0 | 规模变化时缺 fallback 会报错 | 运行时结构 +50 槽位与 XML backup_teams 的精确字段映射 |
| STAGE-DUP-INDEX | sub_140981550 | 重复索引错误受既有阶段虚函数谓词控制 | vtable +640 的确切语义 |
| REQ-STAGE-GAMES-RANGE | sub_140C68830 | 实际最小/最大联赛场次必须落入 expected range | expected range 的 XML 字段映射 |
| REQ-TEAMS-RANKING | sub_140934CF0 | 对 ranking rows 解析出的队数求和并与实际队伍列表比较 | 每个 ranking row 的完整运行时解析规则 |
| REQ-RANKING-STAGE-RESOLVE | sub_14093B0C0 | 每条 ranking level 必须解析到适用 league stage | 各虚函数过滤条件与分组/跨阶段细节 |

## 逐条反编译证据

### LEAGUE-REQ-BACKUP

- 函数：sub_1408DDCC0，范围 0x1408DDCC0-0x1408DE313
- 源文件/符号：..\..\code\rule_group_rules.cpp / operator()
- 代码引用：0x1408DE168
- 错误字符串：0x1418DC76B — For divisions which change size, a backup number of teams should be set in the nation's required teams list
- 结论：The engine calculates a team-count change and emits this error when the corresponding required-team row has an unset 0xFFFF sentinel in a 16-bit slot. The required-teams schema independently identifies backup_teams as Fallback Number Of Teams. The exact structure-offset-to-field mapping remains a high-confidence cross-reference, not a fully recovered struct definition.
- 证据等级：high_cross_evidence
- 反编译函数长度：11070 字符

```cpp
0216:             v37 = *(__int64 **)(v36 + 56);
0217:             if ( (int)v31 < *((_DWORD *)v37 + 2) )
0218:             {
0219:               v38 = *v37;
0220:               if ( v38 != 0 )
0221:               {
0222:                 v31 <<= 6;
0223:                 if ( *(_WORD *)(v38 + v31 + 50) == 0xFFFF )
0224:                 {
0225:                   v52 = 0;
0226:                   sub_140809040(a1: &v52, a2: 0x1418DC76BLL, a3: 0xFFFFFFFFLL);
0227:                   LOBYTE(v31) = sub_140AF88B0(a1: &v53, a2: *((_QWORD *)v30 + 36), a3: &v52);
0228:                   v44 = v52;
0229:                   if ( v52 != 0 && _InterlockedDecrement((volatile signed __int32 *)(v52 - 4)) == 0 )
0230:                     LOBYTE(v31) = ((__int64 (__fastcall *)(__int64))unk_1412EC9A0)(a1: v44 - 4);
0231:                   v45 = v53;
0232:                   if ( v53 != nullptr )
0233:                   {
```

### STAGE-DUP-INDEX

- 函数：sub_140981550，范围 0x140981550-0x140981F66
- 源文件/符号：not_resolved_in_this_pass / not_resolved_in_this_pass
- 代码引用：0x140981E38
- 错误字符串：0x1418D9BCC — stage already found at index
- 结论：A negative/invalid stage index is rejected separately. For a non-negative index already in the current stage array, the engine calls an existing-stage virtual predicate at vtable offset +640 and reports a duplicate only when that predicate returns false. This is not a proven unconditional uniqueness rule; the predicate's exact meaning remains to be recovered.
- 证据等级：direct_control_flow_partial_predicate
- 反编译函数长度：15234 字符

```cpp
0362:     goto LABEL_93;
0363:   }
0364:   v48 = a1[56];
0365:   v49 = a1[57];
0366:   if ( v48 != v49 && (v47 & 0x80u) == 0 && (int)(((unsigned __int64)(v49 - v48) >> 3) - 1) >= v47 )
0367:   {
0368:     v50 = *(_QWORD *)(v48 + 8LL * (unsigned __int8)v47);
0369:     if ( v50 != 0 && (*(unsigned __int8 (__fastcall **)(__int64))(*(_QWORD *)v50 + 640LL))(a1: v50) == 0 )
0370:     {
0371:       (**(void (__fastcall ***)(__int64, __int64))v46)(a1: v46, a2: 1);
0372:       v72 = (_QWORD *)qword_141B5AD60;
0373:       v90 = 0;
0374:       sub_140809040(a1: &v90, a2: 0x1418D9BCCLL, a3: 0xFFFFFFFFLL);
0375:       v58 = *v72;
0376:       v59 = v72;
0377: LABEL_93:
0378:       LOBYTE(v56) = 1;
0379:       (*(void (__fastcall **)(_QWORD *, __int64 *, __int64, _QWORD))(v58 + 120))(a1: v59, a2: &v90, a3: v56, a4: 0);
```

### REQ-STAGE-GAMES-RANGE

- 函数：sub_140C68830，范围 0x140C68830-0x140C6921A
- 源文件/符号：..\..\code\comp\league_stage.cpp / calculate_min_and_max_league_games
- 代码引用：0x140C68A35
- 错误字符串：0x14192668F, 0x1419266F7 — Actual max/min games from stage must fit inside expected range
- 结论：The engine independently checks actual maximum and actual minimum league games against the stage's expected lower/upper range, and reports invalid number of league games if the aggregate minimum exceeds the maximum. The runtime expected-range fields have not yet been mapped to exact XML field codes.
- 证据等级：direct_control_flow
- 反编译函数长度：16109 字符

```cpp
0436:   *a6 = v61;
0437:   if ( *a5 > v61 )
0438:   {
0439:     v63 = qword_141B5AD60;
0440:     v77 = 0;
0441:     v64 = ((__int64 (__fastcall *)(__int64, __int64))unk_1412EC810)(a1: 264, a2: 30);
0442:     *(_QWORD *)v64 = 0x1E00000000LL;
0443:     strcpy((char *)(v64 + 8), "invalid number of league games");
0444:     if ( v77 != 0 )
0445:     {
0446:       v66 = v77 - 4;
0447:       if ( _InterlockedDecrement((volatile signed __int32 *)(v77 - 4)) == 0 )
0448:         ((void (__fastcall *)(__int64))unk_1412EC9A0)(a1: v66);
0449:     }
0450:     v77 = 0;
0451:     _InterlockedIncrement((volatile signed __int32 *)v64);
0452:     v77 = v64 + 4;
0453:     LOBYTE(v65) = 1;
```

### REQ-TEAMS-RANKING

- 函数：sub_140934CF0，范围 0x140934CF0-0x140935C27
- 源文件/符号：..\..\code\comp\actual_comp.cpp / rank_teams
- 代码引用：0x140934F90
- 错误字符串：0x14193D710 — Number of teams in competition does not match expected number of teams from rankings
- 结论：The engine resolves each ranking-level row to a matching league stage, obtains that stage's expected team count, sums the resolved counts, and compares the sum with the actual competition team-list count. A mismatch emits this error.
- 证据等级：direct_control_flow
- 反编译函数长度：24169 字符

```cpp
0110:   char v112; // [rsp+3Fh] [rbp-D9h] BYREF
0111:   __int64 v113; // [rsp+40h] [rbp-D8h] BYREF
0112:   int v114; // [rsp+48h] [rbp-D0h]
0113:   __int16 v115; // [rsp+4Ch] [rbp-CCh] BYREF
0114:   unsigned __int16 v116; // [rsp+4Eh] [rbp-CAh] BYREF
0115:   __int64 v117; // [rsp+50h] [rbp-C8h] BYREF
0116:   __int64 v118; // [rsp+58h] [rbp-C0h]
0117:   int v119; // [rsp+60h] [rbp-B8h]
0118:   char v120; // [rsp+64h] [rbp-B4h]
0119:   int v121; // [rsp+68h] [rbp-B0h]
0120:   __int64 v122; // [rsp+70h] [rbp-A8h]
0121:   __int64 v123; // [rsp+78h] [rbp-A0h]
0122:   unsigned __int64 v124; // [rsp+80h] [rbp-98h]
0123:   __int64 v125; // [rsp+88h] [rbp-90h]
0124:   _QWORD *v126; // [rsp+90h] [rbp-88h]
0125:   __int64 v127; // [rsp+98h] [rbp-80h] BYREF
0126:   int v128; // [rsp+A4h] [rbp-74h]
0127:   unsigned __int64 v129; // [rsp+A8h] [rbp-70h]
```

```cpp
0145:   v7 = *(_BYTE *)(a3 + 2040);
0146:   v8 = *(_DWORD *)(a3 + 1984);
0147:   v122 = a3;
0148:   v9 = (unsigned int)(v8 - *(_DWORD *)(a3 + 1976)) >> 3;
0149:   v116 = v9;
0150:   v117 = -1;
0151:   v118 = 0;
0152:   v119 = -1;
0153:   v120 = -1;
0154:   LOBYTE(v6) = -1;
0155:   result = ((__int64 (__fastcall *)(_QWORD *, __int64, _QWORD, __int64 *, unsigned __int8, _QWORD, char))unk_14093AE60)(
0156:              a1,
0157:              a2: v6,
0158:              a3: 0,
0159:              a4: &v113,
0160:              a5: v7,
0161:              a6: 0,
0162:              a7: 1);
```

```cpp
0174:                a1,
0175:                a2: v12,
0176:                a3: &v117,
0177:                a4: 0,
0178:                a5: v104,
0179:                a6: 0,
0180:                a7: v106);
0181:     if ( BYTE2(v119) != 9 )
0182:       v11 = 0;
0183:     v13 += v119;
0184:     LOBYTE(v12) = v12 + 1;
0185:   }
0186:   while ( (char)v12 < (char)v113 );
0187:   v110 = v7;
0188:   v115 = v13;
0189:   if ( v11 != 0 )
0190:     return result;
0191:   LOBYTE(v104) = v110;
```

```cpp
0328:           v65 = 0;
0329:           v66 = 0;
0330:           while ( 1 )
0331:           {
0332:             v117 = -1;
0333:             v118 = 0;
0334:             v120 = -1;
0335:             v119 = -1;
0336:             if ( v47 == -1 )
0337:               goto LABEL_120;
0338:             if ( v47 < 0 )
0339:               break;
0340:             v67 = v42[56];
0341:             if ( (v42[57] - v67) >> 3 <= v64 )
0342:               break;
0343:             v68 = *(_QWORD *)(v67 + 8 * v64);
0344:             if ( v68 == 0 )
0345:               break;
```

```cpp
0368:               if ( (_BYTE)v128 == 0xFF )
0369:                 v75 = v112 - 1;
0370:               *(_BYTE *)(v56 + 40) = v75;
0371:               *(_BYTE *)(v56 + 41) = 0;
0372:               *(_WORD *)(v56 + 43) = -1;
0373:             }
0374: LABEL_136:
0375:             if ( v66 <= (int)v124 && v66 + (__int16)v119 > (int)v124 )
0376:             {
0377:               *(_BYTE *)(v56 + 38) = v65;
0378:               *(_BYTE *)(v56 + 50) = v65;
0379:               if ( (_BYTE)v114 != 0xFF && (char)v114 < (char)v65 )
0380:                 *(_BYTE *)(v56 + 38) = v114;
0381:             }
0382:             if ( v66 <= (int)v125 && v66 + (__int16)v119 > (int)v125 )
0383:             {
0384:               *(_BYTE *)(v56 + 42) = v65;
0385:               *(_BYTE *)(v56 + 51) = v65;
```

```cpp
0408:             if ( (*(unsigned __int8 (__fastcall **)(_QWORD *, _QWORD, __int64 *, _QWORD, int))(*v42 + 272LL))(
0409:                    a1: v42,
0410:                    a2: v65,
0411:                    a3: &v117,
0412:                    a4: 0,
0413:                    a5: v105) != 0 )
0414:             {
0415:               if ( (_BYTE)v65 != HIBYTE(v119) )
0416:               {
0417:                 v70 = qword_141B5AD60;
0418:                 v113 = 0;
0419:                 v71 = ((__int64 (__fastcall *)(__int64, __int64))unk_1412EC810)(a1: 264, a2: 22);
0420:                 *(_QWORD *)v71 = 0x1600000000LL;
0421:                 strcpy((char *)(v71 + 8), "ranking level is wrong");
0422:                 if ( v113 != 0 )
0423:                 {
0424:                   v73 = v113 - 4;
0425:                   if ( _InterlockedDecrement((volatile signed __int32 *)(v113 - 4)) == 0 )
```

```cpp
0572:                   v102 = 0;
0573:                   do
0574:                   {
0575:                     v103 = v102;
0576:                     v117 = -1;
0577:                     v118 = 0;
0578:                     v120 = -1;
0579:                     v119 = -1;
0580:                     LOBYTE(v108) = v90;
0581:                     sub_14093B0C0(a1: v126, a2: v101, a3: &v117, a4: v110, a5: 0, a6: 0, a7: v108);
0582:                     *(_BYTE *)(v94 + 44) = 0;
0583:                     v102 = v103 + (__int16)v119 / v124;
0584:                     if ( v103 <= v100 && v102 > v100 )
0585:                       *(_BYTE *)(v94 + 45) = v101;
0586:                     LOBYTE(v101) = v101 + 1;
0587:                   }
0588:                   while ( (char)v101 < v109 );
0589:                 }
```

### REQ-RANKING-STAGE-RESOLVE

- 函数：sub_14093B0C0，范围 0x14093B0C0-0x14093B675
- 源文件/符号：..\..\code\comp\actual_comp.cpp / rank_teams helper
- 代码引用：0x14093B0C0
- 错误字符串：0x1418F642F — no league stage found for league ranking level info
- 结论：The ranking resolver scans the competition stage array, filters candidate stages by type and several virtual predicates, and calls a stage method to derive the expected count. If no suitable league stage resolves for a ranking-level row, it emits this error. The individual virtual predicate meanings are not yet recovered.
- 证据等级：direct_control_flow_partial_virtual_predicates
- 反编译函数长度：9010 字符

```cpp
0142:                      a3: v43,
0143:                      a4: a5,
0144:                      a5: 0);
0145:           }
0146:           v40 = 0;
0147:           v33 = ((__int64 (__fastcall *)(__int64, __int64))unk_1412EC810)(a1: 264, a2: 51);
0148:           *(_QWORD *)v33 = 0x3300000000LL;
0149:           strcpy((char *)(v33 + 8), "no league stage found for league ranking level info");
0150:           if ( v40 != 0 && _InterlockedDecrement((volatile signed __int32 *)(v40 - 4)) == 0 )
0151:             ((void (__fastcall *)(__int64))unk_1412EC9A0)(a1: v40 - 4);
0152:           v40 = 0;
0153:           _InterlockedIncrement((volatile signed __int32 *)v33);
0154:           v40 = v33 + 4;
0155:           sub_140AF88B0(a1: &v41, a2: *(_QWORD *)(a1 + 288), a3: &v40);
0156:           v35 = v40;
0157:           if ( v40 != 0 && _InterlockedDecrement((volatile signed __int32 *)(v40 - 4)) == 0 )
0158:             ((void (__fastcall *)(__int64))unk_1412EC9A0)(a1: v35 - 4);
0159:           v36 = v41;
```

```cpp
0236:       {
0237:         if ( a6 != nullptr )
0238:           *a6 = v13;
0239:         if ( (a7 & 0x80u) != 0
0240:           || v21 == 0
0241:           || (*(char (__fastcall **)(__int64))(*(_QWORD *)v21 + 784LL))(a1: v21) <= (int)a7 )
0242:         {
0243:           return (*(__int64 (__fastcall **)(__int64, _QWORD, __int64, _BYTE *, _QWORD))(*(_QWORD *)v16 + 312LL))(
0244:                    a1: v16,
0245:                    a2,
0246:                    a3: v43,
0247:                    a4: a5,
0248:                    a5: 0);
0249:         }
0250:         v30 = (*(__int64 (__fastcall **)(__int64, _QWORD))(*(_QWORD *)v21 + 808LL))(a1: v21, a2: a7);
0251:         return (*(__int64 (__fastcall **)(__int64, _QWORD, __int64, _BYTE *, _QWORD))(*(_QWORD *)v30 + 312LL))(
0252:                  a1: v30,
0253:                  a2,
```

## 重要语义修正

1. required_teams 的人数范围不应与 league_comps 做简单逐字段相等比较。Schema 明确区分范围、固定人数和 use_min_or_max 的端点约束；当前解释器改为检查实际范围是否超出允许范围。
2. maximum_number_teams=-1 在 56 国样本中出现 606 次。它按候选 min-only sentinel 保留，不作普通负数上限；Schema 的 min-only 说明可用于解释候选语义，但 raw -1 到运行时字段的精确映射仍未证明。
3. backup_teams 不是所有可变区间都必须静态填写；机器码检查针对的是联赛规模实际发生变化、且运行时 fallback 槽位未设置的条件。
4. 阶段重复 index 不能直接判错。代码还会调用现有阶段对象的 vtable +640 谓词；该方法尚未反编译，解释器只发 review。
5. ranking_level_info.number_teams 的静态求和不能冒充引擎最终 expected count。引擎会逐条解析 ranking level、查找对应 league stage，再比较实际 competition team-list count。

## 下一步最有价值的逆向点

- 恢复 stage vtable +640：确定重复 stage index 的合法互斥条件。
- 恢复 ranking resolver 调用的 stage 虚函数（+312、+616、+632、+656、+784、+808、+1064），把 ranking level 计数从候选静态求和推进到可计算规则。
- 将 sub_140C68830 中对象偏移 +7/+8 对应到具体 Schema/XML 字段。
- 追踪 sub_1408DDCC0 所检查的 +50 16-bit sentinel，验证它是否就是 backup_teams 的运行时槽位。

完整伪代码：reports/ida_rule_decompilation.json。数据统计：reports/REQUIRED_TEAMS_AUDIT.md。

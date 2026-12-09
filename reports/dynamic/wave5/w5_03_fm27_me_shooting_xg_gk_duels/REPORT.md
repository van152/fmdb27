# W5-03　FM27 射门、门将、传球与盘抢

## 结论与基线

[待进一步动态验证] 已读取 11 类射门模型的数值字段并核对比赛引擎局部指令。四类动作均缺少从场上输入、候选选择到同回合原生输出的完整证据。

[L3-静态反汇编确认] FM27 game_plugin.dll，ImageBase `0x180000000`，406,938,072 B，SHA-256 `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee`。全文地址均为 RVA。以异常目录的区间起点解码，并回读机器码与 RIP 目标。核心区锚点及辅助业务区锚点如下。

## 射门与 xG

[待进一步动态验证] 镜像资源记录 17 个版本各 11 类模型。下表列出 27_0_3_26 的原始整数。表源 SHA-256 `387955674a27d3bd1f9d6026b6f59b738bdcf80d84b8844ea9e7c62109550979`。运行时版本选择、单位、缩放及概率链接仍待确定。

|射门类型|数值字段|
|---|---|
|free_kicks|`normalised_distance_to_closest_occluding_player=-37666890`，`normalised_distance_to_goal=76996577`，`normalised_players_between_shot_and_goal=22262684`，`transformed_angle_from_player_facing_to_centre_of_goal=8368247`，`transformed_angle_from_shot_location_to_centre_of_goal=-3454602`，`intercept=-69056495`|
|headers|`fraction_of_goal_visible=-8936140`，`normalised_distance_to_closest_occluding_player=-3223995`，`normalised_distance_to_goal=291841793`，`normalised_height_of_ball=-6854795`，`normalised_players_between_shot_and_goal=-58595869`，`transformed_angle_from_player_facing_to_centre_of_goal=8062364`，`transformed_angle_from_shot_location_to_centre_of_goal=8312408`，`intercept=-264044616`|
|obscured_headers|`fraction_of_goal_visible=-632365`，`normalised_distance_to_closest_occluding_player=-596036`，`normalised_distance_to_goal=334659606`，`normalised_height_of_ball=1711734`，`normalised_players_between_shot_and_goal=-55328110`，`transformed_angle_from_player_facing_to_centre_of_goal=-2803370`，`transformed_angle_from_shot_location_to_centre_of_goal=5819848`，`intercept=-303205710`|
|obscured_regular|`fraction_of_goal_visible=25385600`，`normalised_distance_to_closest_occluding_player=-7108688`，`normalised_distance_to_goal=159430729`，`normalised_players_between_shot_and_goal=-111967772`，`transformed_angle_from_player_facing_to_centre_of_goal=6030848`，`transformed_angle_from_shot_location_to_centre_of_goal=29309125`，`intercept=-154009164`|
|obscured_volleys|`fraction_of_goal_visible=3421148`，`normalised_distance_to_closest_occluding_player=-9304639`，`normalised_distance_to_goal=121223794`，`normalised_height_of_ball=-12452292`，`normalised_players_between_shot_and_goal=-86388225`，`transformed_angle_from_player_facing_to_centre_of_goal=-1493701`，`transformed_angle_from_shot_location_to_centre_of_goal=18663537`，`intercept=-111500129`|
|open_goal_headers|`fraction_of_goal_visible=13056896`，`normalised_distance_to_closest_occluding_player=-10327077`，`normalised_distance_to_goal=165210993`，`normalised_height_of_ball=-6119393`，`normalised_players_between_shot_and_goal=-64754025`，`transformed_angle_from_player_facing_to_centre_of_goal=10763534`，`transformed_angle_from_shot_location_to_centre_of_goal=-4818014`，`intercept=-155413731`|
|open_goal_regular|`fraction_of_goal_visible=42525753`，`normalised_distance_to_closest_occluding_player=-21001547`，`normalised_distance_to_goal=74039353`，`normalised_players_between_shot_and_goal=-125348046`，`transformed_angle_from_player_facing_to_centre_of_goal=8659402`，`transformed_angle_from_shot_location_to_centre_of_goal=7237382`，`intercept=-103052917`|
|open_goal_volleys|`fraction_of_goal_visible=29186797`，`normalised_distance_to_closest_occluding_player=-24555146`，`normalised_distance_to_goal=94583381`，`normalised_height_of_ball=-2745772`，`normalised_players_between_shot_and_goal=-51671922`，`transformed_angle_from_player_facing_to_centre_of_goal=3763193`，`transformed_angle_from_shot_location_to_centre_of_goal=4058544`，`intercept=-105342100`|
|penalties|`normalised_distance_to_closest_occluding_player=38`，`intercept=16065569`|
|regular|`fraction_of_goal_visible=-36464929`，`normalised_distance_to_closest_occluding_player=-20959962`，`normalised_distance_to_goal=126558917`，`normalised_players_between_shot_and_goal=-66650562`，`transformed_angle_from_player_facing_to_centre_of_goal=11499789`，`transformed_angle_from_shot_location_to_centre_of_goal=28396604`，`intercept=-114156049`|
|volleys|`fraction_of_goal_visible=-29296697`，`normalised_distance_to_closest_occluding_player=-19804926`，`normalised_distance_to_goal=121438054`，`normalised_height_of_ball=-15077038`，`normalised_players_between_shot_and_goal=-63079420`，`transformed_angle_from_player_facing_to_centre_of_goal=6102783`，`transformed_angle_from_shot_location_to_centre_of_goal=21991133`，`intercept=-104203338`|

[待进一步动态验证] `raw_score(w,x) = intercept + Σ wᵢxᵢ` 仅计算镜像已解码字段的原始线性分量。头球、凌空、普通、遮挡及空门有独立资源行。远射、单刀调度，以及 Finishing、Long Shots、Composure、Technique、Balance、Decisions、弱脚、朝向、压迫距离对力度和精度的权重未确认。

## 指令与原始字节

### 球门几何候选

[L3-静态反汇编确认] 锚点 `0x48bc3f0`，展开区间 `[0x48bc3f0, 0x48c164d)`。

```asm
0x048bc3f0  4157                     push r15
0x048bc3f2  4156                     push r14
0x048bc3f4  4155                     push r13
0x048bc3f6  4154                     push r12
0x048bc3f8  56                       push rsi
0x048bc3f9  57                       push rdi
0x048bc3fa  55                       push rbp
0x048bc3fb  53                       push rbx
0x048bc3fc  4881eca8010000           sub rsp, 0x1a8
0x048bc403  440f29bc2490010000       movaps xmmword ptr [rsp + 0x190], xmm15
```

### 坐标扰动 A

[L3-静态反汇编确认] 锚点 `0x477a8be`，展开区间 `[0x47797e0, 0x4780709)`。

```asm
0x0477a8b4  0f57c9                   xorps xmm1, xmm1
0x0477a8b7  f30f2ac9                 cvtsi2ss xmm1, ecx
0x0477a8bb  4d01d7                   add r15, r10
0x0477a8be  f30f5e0db2e14d00         divss xmm1, dword ptr [rip + 0x4de1b2] -> 0x4c58a78 f32=100.0
0x0477a8c6  488b8c2480000000         mov rcx, qword ptr [rsp + 0x80]
0x0477a8ce  4c8939                   mov qword ptr [rcx], r15
0x0477a8d1  f30f5e0d2fe34d00         divss xmm1, dword ptr [rip + 0x4de32f] -> 0x4c58c08 f32=10.0
```

### 坐标扰动 B

[L3-静态反汇编确认] 锚点 `0x477a8d1`，展开区间 `[0x47797e0, 0x4780709)`。

```asm
0x0477a8ce  4c8939                   mov qword ptr [rcx], r15
0x0477a8d1  f30f5e0d2fe34d00         divss xmm1, dword ptr [rip + 0x4de32f] -> 0x4c58c08 f32=10.0
0x0477a8d9  4d39c6                   cmp r14, r8
0x0477a8dc  7507                     jne 0x477a8e5
0x0477a8de  4c8b8288530100           mov r8, qword ptr [rdx + 0x15388]
0x0477a8e5  0f57d2                   xorps xmm2, xmm2
0x0477a8e8  f30f58ca                 addss xmm1, xmm2
```

### 坐标写回

[L3-静态反汇编确认] 锚点 `0x477a9cb`，展开区间 `[0x47797e0, 0x4780709)`。

```asm
0x0477a9c3  f30f5cf8                 subss xmm7, xmm0
0x0477a9c7  f30f58f9                 addss xmm7, xmm1
0x0477a9cb  f3410f117f44             movss dword ptr [r15 + 0x44], xmm7
0x0477a9d1  488b8780020000           mov rax, qword ptr [rdi + 0x280]
0x0477a9d8  488b88f8530100           mov rcx, qword ptr [rax + 0x153f8]
0x0477a9df  8b817c020000             mov eax, dword ptr [rcx + 0x27c]
0x0477a9e5  f30f10b974020000         movss xmm7, dword ptr [rcx + 0x274]
```

### 门将属性和比较

[L3-静态反汇编确认] 锚点 `0x1dab001`，展开区间 `[0x1daa810, 0x1db1b73)`。

```asm
0x01daaff8  7528                     jne 0x1dab022
0x01daaffa  440fbece                 movsx r9d, sil
0x01daaffe  4501cb                   add r11d, r9d
0x01dab001  664183fb76               cmp r11w, 0x76
0x01dab006  7c1a                     jl 0x1dab022
0x01dab008  6681bf62020000511c       cmp word ptr [rdi + 0x262], 0x1c51
0x01dab011  7e0f                     jle 0x1dab022
0x01dab013  48b90000000010000000     movabs rcx, 0x1000000000
```

### 接球描述

[L3-静态反汇编确认] 锚点 `0x7da3eb`，展开区间 `[0x7da0a0, 0x7da54f)`。

```asm
0x007da3e1  804c242903               or byte ptr [rsp + 0x29], 3
0x007da3e6  804c242a10               or byte ptr [rsp + 0x2a], 0x10
0x007da3eb  4c8d0de7b54c04           lea r9, [rip + 0x44cb5e7] -> 0x4ca59d9 GK_SAVE_CATCH
0x007da3f2  e909fdffff               jmp 0x7da100
0x007da3f7  c644242801               mov byte ptr [rsp + 0x28], 1
0x007da3fc  804c242931               or byte ptr [rsp + 0x29], 0x31
0x007da401  4c8d0d31b64c04           lea r9, [rip + 0x44cb631] -> 0x4ca5a39 GK_SAVE_BEATEN
```

### 扑挡描述

[L3-静态反汇编确认] 锚点 `0x7da1a5`，展开区间 `[0x7da0a0, 0x7da54f)`。

```asm
0x007da1a0  c644242b2d               mov byte ptr [rsp + 0x2b], 0x2d
0x007da1a5  4c8d0d4eb84c04           lea r9, [rip + 0x44cb84e] -> 0x4ca59fa GK_SAVE_PARRY
0x007da1ac  e94fffffff               jmp 0x7da100
0x007da1b1  c644242800               mov byte ptr [rsp + 0x28], 0
0x007da1b6  804c242903               or byte ptr [rsp + 0x29], 3
0x007da1bb  804c242a11               or byte ptr [rsp + 0x2a], 0x11
```

### 盘抢夹取候选

[L3-静态反汇编确认] 锚点 `0x48667ca`，展开区间 `[0x4865900, 0x487314d)`。

```asm
0x048667c3  8d4f02                   lea ecx, [rdi + 2]
0x048667c6  ffcf                     dec edi
0x048667c8  39fb                     cmp ebx, edi
0x048667ca  0f4ffb                   cmovg edi, ebx
0x048667cd  39cf                     cmp edi, ecx
0x048667cf  0f4df9                   cmovge edi, ecx
0x048667d2  0fb68822070000           movzx ecx, byte ptr [rax + 0x722]
0x048667d9  39cf                     cmp edi, ecx
0x048667db  0f8d5c190000             jge 0x486813d
0x048667e1  31c9                     xor ecx, ecx
0x048667e3  8b9424d0000000           mov edx, dword ptr [rsp + 0xd0]
```

### 铲球 OI

[L3-静态反汇编确认] 锚点 `0x489e427`，展开区间 `[0x489dea0, 0x48a6e20)`。

```asm
0x0489e41f  498d840c00170000         lea rax, [r12 + rcx + 0x1700]
0x0489e427  0fb64001                 movzx eax, byte ptr [rax + 1]
0x0489e42b  2407                     and al, 7
0x0489e42d  3c03                     cmp al, 3
0x0489e42f  0f843c080000             je 0x489ec71
0x0489e435  488b8ee0160000           mov rcx, qword ptr [rsi + 0x16e0]
0x0489e43c  f7c100000020             test ecx, 0x20000000
```

### 逼向弱脚

[L3-静态反汇编确认] 锚点 `0x4970419`，展开区间 `[0x496f840, 0x497c723)`。

```asm
0x04970411  488d840f00170000         lea rax, [rdi + rcx + 0x1700]
0x04970419  0fb64001                 movzx eax, byte ptr [rax + 1]
0x0497041d  c0e002                   shl al, 2
0x04970420  c0f805                   sar al, 5
0x04970423  3c03                     cmp al, 3
0x04970425  0f844b240000             je 0x4972876
0x0497042b  0fb6c0                   movzx eax, al
0x0497042e  83f802                   cmp eax, 2
0x04970431  0f8451240000             je 0x4972888
```

### 射门结果名称

[L3-静态反汇编确认] 锚点 `0x42fdcfa`，展开区间 `[0x42fdcd0, 0x42fdd12)`。

```asm
0x042fdcf3  4889051e1e5e01           mov qword ptr [rip + 0x15e1e1e], rax -> 0x58dfb18
0x042fdcfa  488d0d572ef100           lea rcx, [rip + 0xf12e57] -> 0x5210b58 was_shot_a_goal
0x042fdd01  e84a7b28ff               call 0x3585850
0x042fdd06  488905131e5e01           mov qword ptr [rip + 0x15e1e13], rax -> 0x58dfb20
0x042fdd0d  4883c428                 add rsp, 0x28
0x042fdd11  c3                       ret 
```

### 拦截统计

[L3-静态反汇编确认] 锚点 `0x4bfbe6d`，展开区间 `[0x4bfb570, 0x4bfbff1)`。

```asm
0x04bfbe68  e8e3b652fb               call 0x127550
0x04bfbe6d  488d15cc514e00           lea rdx, [rip + 0x4e51cc] -> 0x50e1040 interceptions
0x04bfbe74  488b4c2470               mov rcx, qword ptr [rsp + 0x70]
0x04bfbe79  41b8ffffffff             mov r8d, 0xffffffff
0x04bfbe7f  e8ccb652fb               call 0x127550
0x04bfbe84  488d15c3514e00           lea rdx, [rip + 0x4e51c3] -> 0x50e104e blocks
```

### 旧 xG 候选键读取

[L3-静态反汇编确认] 锚点 `0x348b31`，展开区间 `[0x348b00, 0x349815)`。

```asm
0x00348b29  4889842400010000         mov qword ptr [rsp + 0x100], rax
0x00348b31  448b7a44                 mov r15d, dword ptr [rdx + 0x44]
0x00348b35  4c8d7118                 lea r14, [rcx + 0x18]
0x00348b39  4c89f1                   mov rcx, r14
0x00348b3c  ba64696e75               mov edx, 0x756e6964
0x00348b41  e8da624300               call 0x77ee20
0x00348b46  89c5                     mov ebp, eax
0x00348b48  e8e3d2edff               call 0x225e30
```

## 动作语义与未闭合项

[L3-静态反汇编确认] 门将属性和、接球和扑挡描述分别定位如上。W3-A3 记录 Aerial Reach、Command of Area、Handling、One On Ones、Reflexes 等属性的累加路径。[待进一步动态验证] 实际球员身高 `+0x22E` 尚未映射至场上扑救半径。缺 Positioning、Agility、出击时刻、触球、扑出、脱手、没收、目送的同次观测。

[待进一步动态验证] 短传、直塞、长传、传中缺少候选队友评分、拦截线及期望和实际落点。坐标写回无法单独确定 Passing、Vision、Technique、Flair、Crossing、Decisions 的误差权重。

[L3-静态反汇编确认] 盘抢夹取候选、OI 铲球与拦截统计见上。[待进一步动态验证] 双方 Dribbling、Agility、Acceleration、Pace、Flair 与 Tackling、Marking、Positioning、Anticipation、Strength 的共同消费者，以及球权、犯规和红黄牌分支尚未确认。

## 量化验证与纠偏

[待进一步动态验证] 原始整数零向量与单位向量共 1306 例，绝对误差频数 {0: 1306}。本轨用于验证的逐球原生配对为 0，比赛动作误差分布无定义。两份断点和两份 RIP 文件的指纹与记录见 out/evidence.json。

[已证伪旧结论] 真值表 F 段确认，22 个 RIP 各 67 次是采集轮次伪影，不能据此推断场上动作频率。[待进一步动态验证] 旧 xG 键读取及门将属性和比较缺少到原生概率和扑救写回的链。W3-A2/A3/A5 的 OI、定位球、动量及 W4-08 的 24 Hz、米制常量提供背景，动作权重仍需逐事件证据。

## 复现

在本轨目录执行。验证器从 DLL、模型镜像和快照重建报告与结果。

```powershell
py -3.14 -B reimpl_me_combat.py
py -3.14 -B verify_w5_03.py
```

# T23H 训练成长函数静态定位报告（新构建 398,661,632 B）

## 结论摘要
- 扫描可执行节函数 144550 个，命中特征候选 141008 个，详细反汇编前 40 个。
- 主候选：0x01407A80（course switch, float dense, age curve，指令 4000，课程比较 207，浮点 1846）。

## 候选函数清单
| RVA | why | score | instr | course_cmp(distinct/total) | jumptable | float | age | ca_pa | calls | 在可执行节 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0x01407A80 | course switch, float dense, age curve | 4026 | 4000 | 9/207 | 0 | 1846 | 1 | 0 | 0 | 是 |
| 0x0471E1C0 | course switch, float dense, age curve | 3787 | 4000 | 13/100 | 0 | 938 | 3 | 0 | 0 | 是 |
| 0x01AA5D30 | course switch, float dense, age curve | 3592 | 4000 | 12/96 | 0 | 657 | 12 | 0 | 0 | 是 |
| 0x03892560 | course switch, float dense, age curve | 3545 | 4000 | 12/95 | 0 | 305 | 22 | 0 | 0 | 是 |
| 0x03B356C0 | course switch | 3421 | 4000 | 15/79 | 0 | 0 | 0 | 0 | 0 | 是 |
| 0x038D2F70 | course switch, float dense, age curve | 3330 | 4000 | 12/85 | 0 | 432 | 9 | 0 | 0 | 是 |
| 0x00B9A080 | course switch, age curve | 3273 | 4000 | 11/109 | 0 | 3 | 21 | 0 | 0 | 是 |
| 0x01411BB0 | course switch, float dense, age curve | 3253 | 3334 | 8/58 | 0 | 958 | 23 | 0 | 0 | 是 |
| 0x0392E170 | course switch, float dense, age curve | 3110 | 4000 | 10/82 | 0 | 769 | 7 | 0 | 0 | 是 |
| 0x01625520 | course switch, float dense, age curve | 3030 | 3073 | 13/45 | 0 | 119 | 4 | 0 | 0 | 是 |
| 0x018D05A0 | course switch, float dense, age curve | 3008 | 3039 | 12/56 | 0 | 165 | 10 | 0 | 0 | 是 |
| 0x024C2590 | course switch, float dense, age curve | 2993 | 4000 | 12/99 | 0 | 134 | 6 | 0 | 0 | 是 |
| 0x01C13410 | course switch, age curve | 2987 | 4000 | 12/46 | 0 | 0 | 3 | 0 | 0 | 是 |
| 0x02975900 | course switch, float dense, age curve | 2987 | 4000 | 12/102 | 0 | 19 | 3 | 0 | 0 | 是 |
| 0x04841FC0 | course switch, float dense | 2960 | 4000 | 10/113 | 0 | 784 | 0 | 0 | 0 | 是 |
| 0x024D2660 | course switch, float dense, age curve | 2947 | 4000 | 12/81 | 0 | 32 | 8 | 0 | 0 | 是 |
| 0x0492FE00 | course switch, float dense | 2923 | 4000 | 9/44 | 0 | 1013 | 0 | 0 | 0 | 是 |
| 0x0472EFD0 | course switch, float dense, age curve | 2898 | 4000 | 8/123 | 0 | 1104 | 2 | 0 | 0 | 是 |
| 0x0387B000 | course switch, float dense, age curve | 2883 | 3678 | 13/42 | 0 | 108 | 1 | 0 | 0 | 是 |
| 0x02F12FE0 | course switch, float dense, age curve | 2867 | 4000 | 11/57 | 0 | 21 | 14 | 0 | 0 | 是 |
| 0x0296C420 | course switch, float dense | 2848 | 4000 | 12/106 | 0 | 51 | 0 | 0 | 0 | 是 |
| 0x0258E3D0 | course switch, float dense | 2825 | 4000 | 12/51 | 0 | 157 | 0 | 0 | 0 | 是 |
| 0x03AE5960 | course switch | 2810 | 4000 | 13/108 | 0 | 0 | 0 | 0 | 0 | 是 |
| 0x03B73AE0 | course switch, float dense | 2806 | 4000 | 12/70 | 0 | 86 | 0 | 0 | 0 | 是 |
| 0x015F5330 | course switch, float dense, age curve | 2791 | 4000 | 11/38 | 0 | 266 | 4 | 0 | 0 | 是 |
| 0x04816270 | course switch, float dense | 2780 | 4000 | 10/138 | 0 | 559 | 0 | 0 | 0 | 是 |
| 0x02582CB0 | course switch, float dense, age curve | 2771 | 3457 | 12/60 | 0 | 71 | 4 | 0 | 0 | 是 |
| 0x047ABA30 | course switch, float dense, age curve | 2744 | 4000 | 10/95 | 0 | 509 | 1 | 0 | 0 | 是 |
| 0x0396BD00 | course switch, float dense, age curve | 2731 | 3693 | 10/92 | 0 | 318 | 8 | 0 | 0 | 是 |
| 0x03773790 | course switch, age curve | 2709 | 4000 | 10/65 | 0 | 2 | 14 | 0 | 0 | 是 |
| 0x04806310 | course switch, float dense | 2708 | 3467 | 11/64 | 0 | 364 | 0 | 0 | 0 | 是 |
| 0x03B6A340 | course switch, float dense, age curve | 2705 | 3504 | 12/41 | 0 | 55 | 2 | 0 | 0 | 是 |
| 0x0487D030 | course switch, float dense | 2689 | 4000 | 9/123 | 0 | 704 | 0 | 0 | 0 | 是 |
| 0x025CDD30 | course switch, age curve | 2688 | 3301 | 12/73 | 0 | 0 | 2 | 0 | 0 | 是 |
| 0x04889F90 | course switch, float dense | 2682 | 4000 | 8/110 | 0 | 891 | 0 | 0 | 0 | 是 |
| 0x03135C80 | course switch, float dense, age curve | 2674 | 2266 | 12/31 | 0 | 28 | 5 | 0 | 0 | 是 |
| 0x02B0BA50 | course switch, age curve | 2664 | 4000 | 11/136 | 0 | 0 | 4 | 0 | 0 | 是 |
| 0x04729AA0 | course switch, float dense, age curve | 2658 | 4000 | 9/94 | 0 | 700 | 2 | 0 | 0 | 是 |
| 0x015BC7F0 | course switch, float dense, age curve | 2654 | 4000 | 8/103 | 0 | 31 | 22 | 0 | 0 | 是 |
| 0x04224630 | course switch | 2629 | 4000 | 9/136 | 0 | 0 | 0 | 0 | 0 | 是 |

## 常量与调用锚点
- course_names RVA: 0x16ae040，现场字符串预览：VWSH|D$(|D$ |D$(|D$ |D$(|D$ |D$(|D$ |D$(|D$ |D$(|D$ |D$(|D$ |D$(|D$ |D$(|D$ |D$(
- attr_name_id RVA: 0x3a12660
- 调用 course_names 的函数数：0；调用 attr_name_id 的函数数：0

## 主候选深拆解（成长函数 0x01407A80；完整产物 deep_01407a80.txt/json）
- 指令数 7778；索引跳转表 3 张：
  * 表 0x... -> 0x04DF59B4 (scale×4, 基址寄存器 RCX, 入表目标 64 个)
  * 表 0x... -> 0x04DF57B4 (scale×4, 基址寄存器 RCX, 入表目标 64 个)
  * 表 0x... -> 0x04DF5A74 (scale×4, 基址寄存器 RAX, 入表目标 64 个)
- 间接跳转 3 处（jmp rax/rcx，即跳转表分发）
- f32 常量 Top（出现次数）： 0x00002041 = 10 (x70); 0x00000000 = 0 (x59); 0x0000803e = 0.25 (x53); 0x0000003f = 0.5 (x41); 0x000000bf = -0.5 (x34); 0x9a99993e = 0.3 (x33); 0xcdcc4c3e = 0.2 (x30); 0x00007a43 = 250 (x28); 0x0000fa43 = 500 (x24); 0x3333b33e = 0.35 (x23); 0xcdcccc3d = 0.1 (x23); 0x0000803f = 1 (x21); 0x00001643 = 150 (x21); 0x0000a040 = 5 (x19); 0x9a99193f = 0.6 (x18); 0x00004843 = 200 (x18)
- 关键证据：0x01407B15 `movzx esi,byte [rbx+0B9h]` 取课程 ID；0x01407B1C `mov r11,[rax+rsi*8+108h]` 索引课程对象表；0x01407BA1–0x01407BD6 属性 ID 范围检查 755–1434 并归一化 (sub 755, cmp 47) 后经跳转表 0x04DF59B4 分发；0x01407BD8 `movss xmm12,[rip]=0.25` 基础系数，`movss xmm12,[rax+rcx*4]` (表 0x04DF3F68) 课程权重查表；0x01407C92 `mulss xmm13,[rip]=2.21`；0x04DC4878 常量 200.0 用于 ucomiss/addss 的 CA 上限 clamp；年龄分支 0x014087D1 `cmp dl,16h`、0x01408A71 `cmp dl,10h`、0x0140BD91 `cmp cl,16h` 及 `cmpltss xmm0,[rip]=100.0`。

## 反汇编证据片段（地址 + 机器码 + 汇编）
### 函数 0x01407A80 (end 0x0141149B, score 4026)
why=['course switch', 'float dense', 'age curve'] stats={"course_cmp": 207, "course_distinct": 9, "jumptable": 0, "float_instr": 1846, "age_cmp": 1, "ca_pa_cmp": 0, "calls": 148, "n_insn": 6000}
0x01407A80: 41 57                    push r15
0x01407A82: 41 56                    push r14
0x01407A84: 41 55                    push r13
0x01407A86: 41 54                    push r12
0x01407A88: 56                       push rsi
0x01407A89: 57                       push rdi
0x01407A8A: 55                       push rbp
0x01407A8B: 53                       push rbx
0x01407A8C: 48 81 EC 78 01 00 00     sub rsp,178h
0x01407A93: 44 0F 29 BC 24 60 01 00 00 movaps [rsp+160h],xmm15
0x01407A9C: 66 44 0F 29 B4 24 50 01 00 00 movapd [rsp+150h],xmm14
0x01407AA6: 44 0F 29 AC 24 40 01 00 00 movaps [rsp+140h],xmm13
0x01407AAF: 66 44 0F 29 A4 24 30 01 00 00 movapd [rsp+130h],xmm12
0x01407AB9: 66 44 0F 29 9C 24 20 01 00 00 movapd [rsp+120h],xmm11
0x01407AC3: 44 0F 29 94 24 10 01 00 00 movaps [rsp+110h],xmm10
0x01407ACC: 66 44 0F 29 8C 24 00 01 00 00 movapd [rsp+100h],xmm9
0x01407AD6: 44 0F 29 84 24 F0 00 00 00 movaps [rsp+0F0h],xmm8
0x01407ADF: 0F 29 BC 24 E0 00 00 00  movaps [rsp+0E0h],xmm7
0x01407AE7: 0F 29 B4 24 D0 00 00 00  movaps [rsp+0D0h],xmm6
0x01407AEF: 48 89 D3                 mov rbx,rdx
0x01407AF2: 48 8B 84 24 E0 01 00 00  mov rax,[rsp+1E0h]
0x01407AFA: 48 8B 15 3F 5B 3A 04     mov rdx,[1857AD640h] ; [rip]=0x057AD640
0x01407B01: 48 31 E2                 xor rdx,rsp
0x01407B04: 48 89 94 24 C8 00 00 00  mov [rsp+0C8h],rdx
0x01407B0C: 48 85 C0                 test rax,rax
0x01407B0F: 0F 84 55 97 00 00        je 000000018141126Ah
0x01407B15: 0F B6 B3 B9 00 00 00     movzx esi,byte ptr [rbx+0B9h]
0x01407B1C: 4C 8B 9C F0 08 01 00 00  mov r11,[rax+rsi*8+108h]
0x01407B24: 4D 85 DB                 test r11,r11
0x01407B27: 0F 84 3D 97 00 00        je 000000018141126Ah
0x01407B2D: 48 89 4C 24 48           mov [rsp+48h],rcx
0x01407B32: 44 0F B6 94 24 28 02 00 00 movzx r10d,byte ptr [rsp+228h]
0x01407B3B: 0F B7 8C 24 18 02 00 00  movzx ecx,word ptr [rsp+218h]
0x01407B43: 48 89 8C 24 88 00 00 00  mov [rsp+88h],rcx
0x01407B4B: 0F B6 8C 24 08 02 00 00  movzx ecx,byte ptr [rsp+208h]
0x01407B53: 4C 89 44 24 38           mov [rsp+38h],r8
0x01407B58: 45 8B 20                 mov r12d,[r8]
0x01407B5B: 45 0F 57 ED              xorps xmm13,xmm13
0x01407B5F: F3 45 0F 2A EC           cvtsi2ss xmm13,r12d
0x01407B64: 0F B6 94 24 F8 01 00 00  movzx edx,byte ptr [rsp+1F8h]
0x01407B6C: 44 0F B6 BC 24 F0 01 00 00 movzx r15d,byte ptr [rsp+1F0h]
0x01407B75: 8D 69 FD                 lea ebp,[rcx-3]
0x01407B78: 40 80 FD 02              cmp bpl,2
0x01407B7C: 0F BF BC 24 E8 01 00 00  movsx edi,word ptr [rsp+1E8h]
0x01407B84: F3 0F 2A C7              cvtsi2ss xmm0,edi
0x01407B88: F3 0F 5E 05 80 8B 98 03  divss xmm0,[184D90710h] ; [rip]=0x04D90710 f32=0x00004842 (50.0)
0x01407B90: F3 44 0F 2C E8           cvttss2si r13d,xmm0
0x01407B95: 41 0F 92 C0              setb r8b
0x01407B99: 44 0F B6 B3 6B 01 00 00  movzx r14d,byte ptr [rbx+16Bh]
0x01407BA1: 8B 40 0C                 mov eax,[rax+0Ch]
0x01407BA4: 3D F2 02 00 00           cmp eax,2F2h
0x01407BA9: 0F 8E 89 00 00 00        jle 0000000181407C38h
0x01407BAF: 3D 9A 05 00 00           cmp eax,59Ah
0x01407BB4: 0F 8F 1B 01 00 00        jg 0000000181407CD5h
0x01407BBA: 05 0D FD FF FF           add eax,0FFFFFD0Dh
0x01407BBF: 83 F8 2F                 cmp eax,2Fh
0x01407BC2: 0F 87 7F 2E 00 00        ja 000000018140AA47h
0x01407BC8: 48 8D 0D E5 DD 9E 03     lea rcx,[184DF59B4h] ; [rip]=0x04DF59B4
0x01407BCF: 48 63 04 81              movsxd rax,[rcx+rax*4]
0x01407BD3: 48 01 C8                 add rax,rcx
0x01407BD6: FF E0                    jmp rax
0x01407BD8: 48 8B 43 18              mov rax,[rbx+18h]
0x01407BDC: F3 44 0F 10 25 4B 45 84 03 movss xmm12,[184C4C130h] ; [rip]=0x04C4C130 f32=0x0000803e (0.25)
0x01407BE5: 48 3B 43 20              cmp rax,[rbx+20h]
0x01407BE9: 0F 84 E0 30 00 00        je 000000018140ACCFh
0x01407BEF: 48 8B 00                 mov rax,[rax]
0x01407BF2: 48 85 C0                 test rax,rax
0x01407BF5: 0F 84 D4 30 00 00        je 000000018140ACCFh
0x01407BFB: 48 83 78 30 00           cmp qword ptr [rax+30h],0
0x01407C00: 0F 94 C1                 sete cl
0x01407C03: 48 8B 40 50              mov rax,[rax+50h]
0x01407C07: 48 85 C0                 test rax,rax
0x01407C0A: 0F 94 C2                 sete dl
0x01407C0D: 08 CA                    or dl,cl
0x01407C0F: 4C 8B 7C 24 38           mov r15,[rsp+38h]
0x01407C14: 0F 85 BA 30 00 00        jne 000000018140ACD4h
0x01407C1A: 31 C9                    xor ecx,ecx
0x01407C1C: 80 B8 AA 01 00 00 00     cmp byte ptr [rax+1AAh],0
0x01407C23: 0F 94 C1                 sete cl
0x01407C26: 48 8D 05 3B C3 9E 03     lea rax,[184DF3F68h] ; [rip]=0x04DF3F68 f32=0x0000803e (0.25)
0x01407C2D: F3 44 0F 10 24 88        movss xmm12,[rax+rcx*4]
0x01407C33: E9 9C 30 00 00           jmp 000000018140ACD4h
0x01407C38: 3D 77 01 00 00           cmp eax,177h
0x01407C3D: 0F 8F 0F 01 00 00        jg 0000000181407D52h
0x01407C43: 83 C0 F0                 add eax,0FFFFFFF0h
0x01407C46: 83 F8 7F                 cmp eax,7Fh
0x01407C49: 0F 87 F8 2D 00 00        ja 000000018140AA47h
0x01407C4F: 48 8D 0D 5E DB 9E 03     lea rcx,[184DF57B4h] ; [rip]=0x04DF57B4
0x01407C56: 48 63 04 81              movsxd rax,[rcx+rax*4]
0x01407C5A: 48 01 C8                 add rax,rcx
0x01407C5D: FF E0                    jmp rax
0x01407C5F: 48 8B 44 24 48           mov rax,[rsp+48h]
0x01407C64: 80 78 34 01              cmp byte ptr [rax+34h],1
0x01407C68: 0F 85 42 0C 00 00        jne 00000001814088B0h
0x01407C6E: 0F B7 84 24 18 02 00 00  movzx eax,word ptr [rsp+218h]
0x01407C76: 98                       cwde
0x01407C77: 3D 71 17 00 00           cmp eax,1771h
0x01407C7C: 0F 9C C0                 setl al
0x01407C7F: 0F B6 8C 24 00 02 00 00  movzx ecx,byte ptr [rsp+200h]
0x01407C87: 80 F1 01                 xor cl,1
0x01407C8A: 08 C1                    or cl,al
0x01407C8C: 0F 85 A4 34 00 00        jne 000000018140B136h
0x01407C92: F3 44 0F 59 2D 41 C4 9E 03 mulss xmm13,[184DF40DCh] ; [rip]=0x04DF40DC f32=0xa4700d40 (2.2100000381469727)
0x01407C9B: 44 0F 2E 2D 3D C4 9E 03  ucomiss xmm13,[184DF40E0h] ; [rip]=0x04DF40E0 f32=0x00504348 (200000.0)
0x01407CA3: 4C 8B 7C 24 38           mov r15,[rsp+38h]
0x01407CA8: 0F 86 DA 8D 00 00        jbe 0000000181410A88h
0x01407CAE: 31 C0                    xor eax,eax
0x01407CB0: 66 41 83 FD 65           cmp r13w,65h
0x01407CB5: 0F 9D C1                 setge cl
0x01407CB8: 41 80 FE 02              cmp r14b,2
0x01407CBC: 0F 84 A7 67 00 00        je 000000018140E469h
0x01407CC2: 88 C8                    mov al,cl
0x01407CC4: 48 8D 0D 1D C4 9E 03     lea rcx,[184DF40E8h] ; [rip]=0x04DF40E8 f32=0x0000803e (0.25)
0x01407CCB: F3 0F 10 04 81           movss xmm0,[rcx+rax*4]
0x01407CD0: E9 9C 67 00 00           jmp 000000018140E471h
0x01407CD5: 8D 88 8F F9 FF FF        lea ecx,[rax-671h]
0x01407CDB: 83 F9 08                 cmp ecx,8
0x01407CDE: 0F 87 DC 00 00 00        ja 0000000181407DC0h
0x01407CE4: 48 8D 05 89 DD 9E 03     lea rax,[184DF5A74h] ; [rip]=0x04DF5A74
0x01407CEB: 48 63 0C 88              movsxd rcx,[rax+rcx*4]

### 函数 0x0471E1C0 (end 0x047250AA, score 3787)
why=['course switch', 'float dense', 'age curve'] stats={"course_cmp": 100, "course_distinct": 13, "jumptable": 0, "float_instr": 938, "age_cmp": 3, "ca_pa_cmp": 0, "calls": 74, "n_insn": 5893}
0x0471E1C0: 41 57                    push r15
0x0471E1C2: 41 56                    push r14
0x0471E1C4: 41 55                    push r13
0x0471E1C6: 41 54                    push r12
0x0471E1C8: 56                       push rsi
0x0471E1C9: 57                       push rdi
0x0471E1CA: 55                       push rbp
0x0471E1CB: 53                       push rbx
0x0471E1CC: B8 58 11 00 00           mov eax,1158h
0x0471E1D1: E8 AA 2E 22 00           call 0000000184941080h
0x0471E1D6: 48 29 C4                 sub rsp,rax
0x0471E1D9: 44 0F 29 BC 24 40 11 00 00 movaps [rsp+1140h],xmm15
0x0471E1E2: 44 0F 29 B4 24 30 11 00 00 movaps [rsp+1130h],xmm14
0x0471E1EB: 44 0F 29 AC 24 20 11 00 00 movaps [rsp+1120h],xmm13
0x0471E1F4: 44 0F 29 A4 24 10 11 00 00 movaps [rsp+1110h],xmm12
0x0471E1FD: 44 0F 29 9C 24 00 11 00 00 movaps [rsp+1100h],xmm11
0x0471E206: 44 0F 29 94 24 F0 10 00 00 movaps [rsp+10F0h],xmm10
0x0471E20F: 44 0F 29 8C 24 E0 10 00 00 movaps [rsp+10E0h],xmm9
0x0471E218: 44 0F 29 84 24 D0 10 00 00 movaps [rsp+10D0h],xmm8
0x0471E221: 0F 29 BC 24 C0 10 00 00  movaps [rsp+10C0h],xmm7
0x0471E229: 0F 29 B4 24 B0 10 00 00  movaps [rsp+10B0h],xmm6
0x0471E231: 4C 89 4C 24 78           mov [rsp+78h],r9
0x0471E236: 4D 89 C5                 mov r13,r8
0x0471E239: 48 89 54 24 68           mov [rsp+68h],rdx
0x0471E23E: 48 89 CF                 mov rdi,rcx
0x0471E241: 4C 8B A4 24 D0 11 00 00  mov r12,[rsp+11D0h]
0x0471E249: 48 8B B4 24 C0 11 00 00  mov rsi,[rsp+11C0h]
0x0471E251: 48 8B 05 E8 F3 08 01     mov rax,[1857AD640h] ; [rip]=0x057AD640
0x0471E258: 48 31 E0                 xor rax,rsp
0x0471E25B: 48 89 84 24 A8 10 00 00  mov [rsp+10A8h],rax
0x0471E263: 4C 8B 7E 60              mov r15,[rsi+60h]
0x0471E267: 4D 85 FF                 test r15,r15
0x0471E26A: 4C 89 44 24 40           mov [rsp+40h],r8
0x0471E26F: 0F 84 AD 01 00 00        je 000000018471E422h
0x0471E275: 4D 8D B7 80 00 00 00     lea r14,[r15+80h]
0x0471E27C: 4C 89 E9                 mov rcx,r13
0x0471E27F: 45 8B AC 24 98 6D 00 00  mov r13d,[r12+6D98h]
0x0471E287: 48 8B 87 80 02 00 00     mov rax,[rdi+280h]
0x0471E28E: 8B 98 EC 54 01 00        mov ebx,[rax+154ECh]
0x0471E294: 48 8D 91 70 01 00 00     lea rdx,[rcx+170h]
0x0471E29B: 41 F7 C5 FF FF FF 7F     test r13d,7FFFFFFFh
0x0471E2A2: 0F 84 36 0A 00 00        je 000000018471ECDEh
0x0471E2A8: 8D 6B 01                 lea ebp,[rbx+1]
0x0471E2AB: 41 83 BF 08 02 00 00 FF  cmp dword ptr [r15+208h],0FFFFFFFFh
0x0471E2B3: 75 0D                    jne short 000000018471E2C2h
0x0471E2B5: 41 39 9F D4 00 00 00     cmp [r15+0D4h],ebx
0x0471E2BC: 0F 8E D7 50 00 00        jle 0000000184723399h
0x0471E2C2: 66 41 0F 6E F5           movd xmm6,r13d
0x0471E2C7: 41 8B 87 00 02 00 00     mov eax,[r15+200h]
0x0471E2CE: 39 C3                    cmp ebx,eax
0x0471E2D0: 0F 84 C1 3A 00 00        je 0000000184721D97h
0x0471E2D6: 39 C3                    cmp ebx,eax
0x0471E2D8: 4C 8B 6C 24 40           mov r13,[rsp+40h]
0x0471E2DD: 0F 8C 59 49 00 00        jl 0000000184722C3Ch
0x0471E2E3: 41 8B 8F 08 02 00 00     mov ecx,[r15+208h]
0x0471E2EA: 39 D9                    cmp ecx,ebx
0x0471E2EC: 41 89 DE                 mov r14d,ebx
0x0471E2EF: 44 0F 4C F1              cmovl r14d,ecx
0x0471E2F3: 85 C9                    test ecx,ecx
0x0471E2F5: 44 0F 48 F3              cmovs r14d,ebx
0x0471E2F9: 49 8B 9F 70 01 00 00     mov rbx,[r15+170h]
0x0471E300: 48 85 DB                 test rbx,rbx
0x0471E303: 0F 84 E5 53 00 00        je 00000001847236EEh
0x0471E309: 41 29 C6                 sub r14d,eax
0x0471E30C: 49 63 CE                 movsxd rcx,r14d
0x0471E30F: 48 C1 E1 05              shl rcx,5
0x0471E313: 48 01 D9                 add rcx,rbx
0x0471E316: 0F 28 39                 movaps xmm7,[rcx]
0x0471E319: 39 C5                    cmp ebp,eax
0x0471E31B: 0F 8C 51 49 00 00        jl 0000000184722C72h
0x0471E321: 41 8B 8F 08 02 00 00     mov ecx,[r15+208h]
0x0471E328: 39 E9                    cmp ecx,ebp
0x0471E32A: 41 89 EE                 mov r14d,ebp
0x0471E32D: 44 0F 4C F1              cmovl r14d,ecx
0x0471E331: 85 C9                    test ecx,ecx
0x0471E333: 44 0F 48 F5              cmovs r14d,ebp
0x0471E337: 49 8B 9F 70 01 00 00     mov rbx,[r15+170h]
0x0471E33E: 48 85 DB                 test rbx,rbx
0x0471E341: 0F 84 49 54 00 00        je 0000000184723790h
0x0471E347: 41 29 C6                 sub r14d,eax
0x0471E34A: 49 63 C6                 movsxd rax,r14d
0x0471E34D: 48 C1 E0 05              shl rax,5
0x0471E351: 48 01 D8                 add rax,rbx
0x0471E354: 66 0F 38 00 35 D3 90 81 00 pshufb xmm6,[184F37430h] ; [rip]=0x04F37430
0x0471E35D: 0F 28 00                 movaps xmm0,[rax]
0x0471E360: 0F 5C C7                 subps xmm0,xmm7
0x0471E363: 0F 59 C6                 mulps xmm0,xmm6
0x0471E366: 0F 58 C7                 addps xmm0,xmm7
0x0471E369: 4C 8B 9C 24 C8 11 00 00  mov r11,[rsp+11C8h]
0x0471E371: F3 0F 7E C8              movq xmm1,xmm0
0x0471E375: F2 0F 10 16              movsd xmm2,[rsi]
0x0471E379: 0F 5C CA                 subps xmm1,xmm2
0x0471E37C: 0F 59 C9                 mulps xmm1,xmm1
0x0471E37F: F3 0F 16 D1              movshdup xmm2,xmm1
0x0471E383: F3 0F 58 D1              addss xmm2,xmm1
0x0471E387: 0F 57 C9                 xorps xmm1,xmm1
0x0471E38A: F3 0F 51 CA              sqrtss xmm1,xmm2
0x0471E38E: F3 41 0F 11 4B 38        movss [r11+38h],xmm1
0x0471E394: 41 0F 5C 84 24 60 6D 00 00 subps xmm0,[r12+6D60h]
0x0471E39D: 0F 59 05 4C 90 81 00     mulps xmm0,[184F373F0h] ; [rip]=0x04F373F0 f32=0x00002041 (10.0)
0x0471E3A4: F3 0F 5B C0              cvttps2dq xmm0,xmm0
0x0471E3A8: 66 0F 7E C2              movd edx,xmm0
0x0471E3AC: 66 0F 3A 16 C0 01        pextrd eax,xmm0,1
0x0471E3B2: 89 D1                    mov ecx,edx
0x0471E3B4: F7 D9                    neg ecx
0x0471E3B6: 0F 48 CA                 cmovs ecx,edx
0x0471E3B9: 41 89 C0                 mov r8d,eax
0x0471E3BC: 41 F7 D8                 neg r8d
0x0471E3BF: 44 0F 48 C0              cmovs r8d,eax
0x0471E3C3: 81 F9 96 00 00 00        cmp ecx,96h
0x0471E3C9: 41 0F 93 C1              setae r9b
0x0471E3CD: 41 81 F8 C8 00 00 00     cmp r8d,0C8h
0x0471E3D4: 41 0F 93 C2              setae r10b
0x0471E3D8: 45 08 CA                 or r10b,r9b
0x0471E3DB: 41 80 FA 01              cmp r10b,1
0x0471E3DF: 0F 84 96 08 00 00        je 000000018471EC7Bh
0x0471E3E5: 48 63 CA                 movsxd rcx,edx
0x0471E3E8: 48 C1 E1 0A              shl rcx,0Ah
0x0471E3EC: 48 8D 15 1D 5D 11 01     lea rdx,[185834110h] ; [rip]=0x05834110
0x0471E3F3: 48 01 CA                 add rdx,rcx

### 函数 0x01AA5D30 (end 0x01AABB10, score 3592)
why=['course switch', 'float dense', 'age curve'] stats={"course_cmp": 96, "course_distinct": 12, "jumptable": 0, "float_instr": 657, "age_cmp": 12, "ca_pa_cmp": 0, "calls": 139, "n_insn": 5320}
0x01AA5D30: 41 57                    push r15
0x01AA5D32: 41 56                    push r14
0x01AA5D34: 41 55                    push r13
0x01AA5D36: 41 54                    push r12
0x01AA5D38: 56                       push rsi
0x01AA5D39: 57                       push rdi
0x01AA5D3A: 55                       push rbp
0x01AA5D3B: 53                       push rbx
0x01AA5D3C: 48 81 EC F8 01 00 00     sub rsp,1F8h
0x01AA5D43: 44 0F 29 9C 24 E0 01 00 00 movaps [rsp+1E0h],xmm11
0x01AA5D4C: 44 0F 29 94 24 D0 01 00 00 movaps [rsp+1D0h],xmm10
0x01AA5D55: 44 0F 29 8C 24 C0 01 00 00 movaps [rsp+1C0h],xmm9
0x01AA5D5E: 44 0F 29 84 24 B0 01 00 00 movaps [rsp+1B0h],xmm8
0x01AA5D67: 0F 29 BC 24 A0 01 00 00  movaps [rsp+1A0h],xmm7
0x01AA5D6F: 66 0F 29 B4 24 90 01 00 00 movapd [rsp+190h],xmm6
0x01AA5D78: 48 89 D7                 mov rdi,rdx
0x01AA5D7B: 48 8B 94 24 90 02 00 00  mov rdx,[rsp+290h]
0x01AA5D83: 4C 8B 9C 24 88 02 00 00  mov r11,[rsp+288h]
0x01AA5D8B: 48 8B 05 AE 78 D0 03     mov rax,[1857AD640h] ; [rip]=0x057AD640
0x01AA5D92: 48 31 E0                 xor rax,rsp
0x01AA5D95: 48 89 84 24 88 01 00 00  mov [rsp+188h],rax
0x01AA5D9D: 48 85 D2                 test rdx,rdx
0x01AA5DA0: 74 06                    je short 0000000181AA5DA8h
0x01AA5DA2: C7 02 00 00 00 00        mov dword ptr [rdx],0
0x01AA5DA8: 4D 85 DB                 test r11,r11
0x01AA5DAB: 75 4D                    jne short 0000000181AA5DFAh
0x01AA5DAD: 48 8B 05 0C 05 D8 03     mov rax,[1858262C0h] ; [rip]=0x058262C0
0x01AA5DB4: 44 0F B7 90 64 01 00 00  movzx r10d,word ptr [rax+164h]
0x01AA5DBC: 41 81 E2 FF 01 00 00     and r10d,1FFh
0x01AA5DC3: 0F B7 15 F0 45 D2 03     movzx edx,word ptr [1857CA3BAh] ; [rip]=0x057CA3BA
0x01AA5DCA: 66 39 90 66 01 00 00     cmp [rax+166h],dx
0x01AA5DD1: 76 0B                    jbe short 0000000181AA5DDEh
0x01AA5DD3: 48 05 64 01 00 00        add rax,164h
0x01AA5DD9: 49 89 C3                 mov r11,rax
0x01AA5DDC: EB 1C                    jmp short 0000000181AA5DFAh
0x01AA5DDE: 4C 8D 1D D3 45 D2 03     lea r11,[1857CA3B8h] ; [rip]=0x057CA3B8
0x01AA5DE5: 72 13                    jb short 0000000181AA5DFAh
0x01AA5DE7: 0F B7 15 CA 45 D2 03     movzx edx,word ptr [1857CA3B8h] ; [rip]=0x057CA3B8
0x01AA5DEE: 81 E2 FF 01 00 00        and edx,1FFh
0x01AA5DF4: 66 41 39 D2              cmp r10w,dx
0x01AA5DF8: 77 D9                    ja short 0000000181AA5DD3h
0x01AA5DFA: 48 85 FF                 test rdi,rdi
0x01AA5DFD: 41 0F 94 C2              sete r10b
0x01AA5E01: 4D 85 C0                 test r8,r8
0x01AA5E04: 0F 94 C2                 sete dl
0x01AA5E07: 31 C0                    xor eax,eax
0x01AA5E09: 44 08 D2                 or dl,r10b
0x01AA5E0C: 0F 85 3C 2C 00 00        jne 0000000181AA8A4Eh
0x01AA5E12: 49 8B 50 18              mov rdx,[r8+18h]
0x01AA5E16: 48 8B 12                 mov rdx,[rdx]
0x01AA5E19: 48 85 D2                 test rdx,rdx
0x01AA5E1C: 0F 84 2C 2C 00 00        je 0000000181AA8A4Eh
0x01AA5E22: 4C 89 9C 24 30 01 00 00  mov [rsp+130h],r11
0x01AA5E2A: 4C 89 8C 24 D8 00 00 00  mov [rsp+0D8h],r9
0x01AA5E32: 48 89 8C 24 00 01 00 00  mov [rsp+100h],rcx
0x01AA5E3A: 4C 8B B4 24 70 02 00 00  mov r14,[rsp+270h]
0x01AA5E42: 44 0F B6 AC 24 68 02 00 00 movzx r13d,byte ptr [rsp+268h]
0x01AA5E4B: 4D 85 F6                 test r14,r14
0x01AA5E4E: 4C 0F 44 F2              cmove r14,rdx
0x01AA5E52: 31 DB                    xor ebx,ebx
0x01AA5E54: 80 7A 2F 00              cmp byte ptr [rdx+2Fh],0
0x01AA5E58: BE 00 00 00 00           mov esi,0
0x01AA5E5D: 75 04                    jne short 0000000181AA5E63h
0x01AA5E5F: 48 8B 72 30              mov rsi,[rdx+30h]
0x01AA5E63: 48 89 94 24 B8 00 00 00  mov [rsp+0B8h],rdx
0x01AA5E6B: 48 8B 07                 mov rax,[rdi]
0x01AA5E6E: 48 89 F9                 mov rcx,rdi
0x01AA5E71: FF 90 80 06 00 00        call qword ptr [rax+680h]
0x01AA5E77: 49 89 C7                 mov r15,rax
0x01AA5E7A: 48 8B 07                 mov rax,[rdi]
0x01AA5E7D: 48 89 F9                 mov rcx,rdi
0x01AA5E80: FF 90 60 06 00 00        call qword ptr [rax+660h]
0x01AA5E86: 48 89 84 24 F0 00 00 00  mov [rsp+0F0h],rax
0x01AA5E8E: 45 84 ED                 test r13b,r13b
0x01AA5E91: 74 17                    je short 0000000181AA5EAAh
0x01AA5E93: 66 0F 57 F6              xorpd xmm6,xmm6
0x01AA5E97: 48 85 F6                 test rsi,rsi
0x01AA5E9A: 75 1B                    jne short 0000000181AA5EB7h
0x01AA5E9C: 48 C7 84 24 20 01 00 00 00 00 00 00 mov qword ptr [rsp+120h],0
0x01AA5EA8: EB 40                    jmp short 0000000181AA5EEAh
0x01AA5EAA: F3 0F 10 35 92 0C 30 03  movss xmm6,[184DA6B44h] ; [rip]=0x04DA6B44 f32=0x0000f042 (120.0)
0x01AA5EB2: 48 85 F6                 test rsi,rsi
0x01AA5EB5: 74 E5                    je short 0000000181AA5E9Ch
0x01AA5EB7: 48 8B 46 18              mov rax,[rsi+18h]
0x01AA5EBB: 48 3B 46 20              cmp rax,[rsi+20h]
0x01AA5EBF: 74 05                    je short 0000000181AA5EC6h
0x01AA5EC1: 48 8B 10                 mov rdx,[rax]
0x01AA5EC4: EB 02                    jmp short 0000000181AA5EC8h
0x01AA5EC6: 31 D2                    xor edx,edx
0x01AA5EC8: 48 8B 9E 50 01 00 00     mov rbx,[rsi+150h]
0x01AA5ECF: C6 44 24 20 00           mov byte ptr [rsp+20h],0
0x01AA5ED4: 48 89 F9                 mov rcx,rdi
0x01AA5ED7: 41 B0 01                 mov r8b,1
0x01AA5EDA: 41 B1 01                 mov r9b,1
0x01AA5EDD: E8 6E A0 4F FF           call 0000000180F9FF50h
0x01AA5EE2: 48 89 84 24 20 01 00 00  mov [rsp+120h],rax
0x01AA5EEA: 48 89 9C 24 A8 00 00 00  mov [rsp+0A8h],rbx
0x01AA5EF2: 48 8B 07                 mov rax,[rdi]
0x01AA5EF5: 48 89 F9                 mov rcx,rdi
0x01AA5EF8: FF 90 E0 03 00 00        call qword ptr [rax+3E0h]
0x01AA5EFE: 48 85 C0                 test rax,rax
0x01AA5F01: 4C 89 B4 24 F8 00 00 00  mov [rsp+0F8h],r14
0x01AA5F09: 4C 89 BC 24 A0 00 00 00  mov [rsp+0A0h],r15
0x01AA5F11: 48 89 84 24 18 01 00 00  mov [rsp+118h],rax
0x01AA5F19: 74 0C                    je short 0000000181AA5F27h
0x01AA5F1B: 80 78 2F 00              cmp byte ptr [rax+2Fh],0
0x01AA5F1F: 75 06                    jne short 0000000181AA5F27h
0x01AA5F21: 4C 8B 60 30              mov r12,[rax+30h]
0x01AA5F25: EB 03                    jmp short 0000000181AA5F2Ah
0x01AA5F27: 45 31 E4                 xor r12d,r12d
0x01AA5F2A: 48 63 6F 08              movsxd rbp,[rdi+8]
0x01AA5F2E: 48 69 DD 67 66 66 66     imul rbx,rbp,66666667h
0x01AA5F35: 49 89 DE                 mov r14,rbx
0x01AA5F38: 49 C1 EE 3F              shr r14,3Fh
0x01AA5F3C: 48 C1 FB 24              sar rbx,24h
0x01AA5F40: 48 8B 07                 mov rax,[rdi]
0x01AA5F43: 48 89 F9                 mov rcx,rdi
0x01AA5F46: 48 8B 94 24 30 01 00 00  mov rdx,[rsp+130h]
0x01AA5F4E: FF 90 30 01 00 00        call qword ptr [rax+130h]
0x01AA5F54: 41 89 C7                 mov r15d,eax

### 函数 0x03892560 (end 0x0389ACCA, score 3545)
why=['course switch', 'float dense', 'age curve'] stats={"course_cmp": 95, "course_distinct": 12, "jumptable": 0, "float_instr": 305, "age_cmp": 22, "ca_pa_cmp": 0, "calls": 195, "n_insn": 6000}
0x03892560: 55                       push rbp
0x03892561: 41 57                    push r15
0x03892563: 41 56                    push r14
0x03892565: 41 55                    push r13
0x03892567: 41 54                    push r12
0x03892569: 56                       push rsi
0x0389256A: 57                       push rdi
0x0389256B: 53                       push rbx
0x0389256C: 48 81 EC 48 02 00 00     sub rsp,248h
0x03892573: 48 8D AC 24 80 00 00 00  lea rbp,[rsp+80h]
0x0389257B: 66 44 0F 7F BD B0 01 00 00 movdqa [rbp+1B0h],xmm15
0x03892584: 66 44 0F 7F B5 A0 01 00 00 movdqa [rbp+1A0h],xmm14
0x0389258D: 66 44 0F 7F AD 90 01 00 00 movdqa [rbp+190h],xmm13
0x03892596: 66 44 0F 7F A5 80 01 00 00 movdqa [rbp+180h],xmm12
0x0389259F: 44 0F 29 9D 70 01 00 00  movaps [rbp+170h],xmm11
0x038925A7: 66 44 0F 7F 95 60 01 00 00 movdqa [rbp+160h],xmm10
0x038925B0: 44 0F 29 8D 50 01 00 00  movaps [rbp+150h],xmm9
0x038925B8: 66 44 0F 7F 85 40 01 00 00 movdqa [rbp+140h],xmm8
0x038925C1: 66 0F 7F BD 30 01 00 00  movdqa [rbp+130h],xmm7
0x038925C9: 66 0F 7F B5 20 01 00 00  movdqa [rbp+120h],xmm6
0x038925D1: 48 C7 85 18 01 00 00 FE FF FF FF mov qword ptr [rbp+118h],0FFFFFFFFFFFFFFFEh
0x038925DC: 41 BD F0 D8 FF FF        mov r13d,0FFFFD8F0h
0x038925E2: 41 80 F9 02              cmp r9b,2
0x038925E6: 0F 82 5C 01 00 00        jb 0000000183892748h
0x038925EC: 45 89 CE                 mov r14d,r9d
0x038925EF: 4C 89 C7                 mov rdi,r8
0x038925F2: 48 89 D3                 mov rbx,rdx
0x038925F5: 48 8B 85 48 02 00 00     mov rax,[rbp+248h]
0x038925FC: 0F B6 8D 40 02 00 00     movzx ecx,byte ptr [rbp+240h]
0x03892603: 4C 8B BD 38 02 00 00     mov r15,[rbp+238h]
0x0389260A: 48 8B 95 30 02 00 00     mov rdx,[rbp+230h]
0x03892611: 44 88 8D A0 00 00 00     mov [rbp+0A0h],r9b
0x03892618: 88 8D A1 00 00 00        mov [rbp+0A1h],cl
0x0389261E: 48 89 95 A8 00 00 00     mov [rbp+0A8h],rdx
0x03892625: 48 89 85 B0 00 00 00     mov [rbp+0B0h],rax
0x0389262C: 48 89 E9                 mov rcx,rbp
0x0389262F: 4C 8D 8D A0 00 00 00     lea r9,[rbp+0A0h]
0x03892636: 48 89 DA                 mov rdx,rbx
0x03892639: E8 82 55 29 00           call 0000000183B27BC0h
0x0389263E: 48 8B 03                 mov rax,[rbx]
0x03892641: 48 63 48 04              movsxd rcx,[rax+4]
0x03892645: F6 44 0B 19 80           test byte ptr [rbx+rcx+19h],80h
0x0389264A: 74 17                    je short 0000000183892663h
0x0389264C: 48 01 D9                 add rcx,rbx
0x0389264F: 48 8B 01                 mov rax,[rcx]
0x03892652: FF 90 D0 04 00 00        call qword ptr [rax+4D0h]
0x03892658: 84 C0                    test al,al
0x0389265A: 0F 84 80 00 00 00        je 00000001838926E0h
0x03892660: 48 8B 03                 mov rax,[rbx]
0x03892663: 48 63 40 08              movsxd rax,[rax+8]
0x03892667: 48 8D 8C 03 20 01 00 00  lea rcx,[rbx+rax+120h]
0x0389266F: 66 0F EF C0              pxor xmm0,xmm0
0x03892673: F3 0F 7F 44 24 20        movdqu [rsp+20h],xmm0
0x03892679: 31 D2                    xor edx,edx
0x0389267B: 45 31 C0                 xor r8d,r8d
0x0389267E: 45 31 C9                 xor r9d,r9d
0x03892681: E8 0A 1D 0D FE           call 0000000181964390h
0x03892686: 84 C0                    test al,al
0x03892688: 74 26                    je short 00000001838926B0h
0x0389268A: 4D 85 FF                 test r15,r15
0x0389268D: 0F 84 B5 00 00 00        je 0000000183892748h
0x03892693: 49 81 C7 C0 00 00 00     add r15,0C0h
0x0389269A: 48 B8 0A 00 00 00 F0 D8 FF FF mov rax,0FFFFD8F00000000Ah
0x038926A4: 48 89 85 D0 00 00 00     mov [rbp+0D0h],rax
0x038926AB: E9 89 00 00 00           jmp 0000000183892739h
0x038926B0: F6 83 EB 00 00 00 06     test byte ptr [rbx+0EBh],6
0x038926B7: 0F 84 F0 00 00 00        je 00000001838927ADh
0x038926BD: 4D 85 FF                 test r15,r15
0x038926C0: 0F 84 82 00 00 00        je 0000000183892748h
0x038926C6: 49 81 C7 C0 00 00 00     add r15,0C0h
0x038926CD: 48 B8 06 00 00 00 F0 D8 FF FF mov rax,0FFFFD8F000000006h
0x038926D7: 48 89 85 D0 00 00 00     mov [rbp+0D0h],rax
0x038926DE: EB 59                    jmp short 0000000183892739h
0x038926E0: 48 39 7D 00              cmp [rbp],rdi
0x038926E4: 75 36                    jne short 000000018389271Ch
0x038926E6: C7 85 D0 00 00 00 00 00 00 00 mov dword ptr [rbp+0D0h],0
0x038926F0: 48 8B 03                 mov rax,[rbx]
0x038926F3: 4C 63 40 04              movsxd r8,[rax+4]
0x038926F7: 49 01 D8                 add r8,rbx
0x038926FA: 48 8D 4D 20              lea rcx,[rbp+20h]
0x038926FE: 48 8D 95 A0 00 00 00     lea rdx,[rbp+0A0h]
0x03892705: 4C 8D 8D D0 00 00 00     lea r9,[rbp+0D0h]
0x0389270C: E8 EF 4C 23 FE           call 0000000181AC7400h
0x03892711: 84 C0                    test al,al
0x03892713: B8 10 27 00 00           mov eax,2710h
0x03892718: 44 0F 49 E8              cmovns r13d,eax
0x0389271C: 4D 85 FF                 test r15,r15
0x0389271F: 74 27                    je short 0000000183892748h
0x03892721: 49 81 C7 C0 00 00 00     add r15,0C0h
0x03892728: C7 85 D0 00 00 00 07 00 00 00 mov dword ptr [rbp+0D0h],7
0x03892732: 44 89 AD D4 00 00 00     mov [rbp+0D4h],r13d
0x03892739: 48 8D 95 D0 00 00 00     lea rdx,[rbp+0D0h]
0x03892740: 4C 89 F9                 mov rcx,r15
0x03892743: E8 68 6F BE FE           call 00000001824796B0h
0x03892748: 44 89 E8                 mov eax,r13d
0x0389274B: 0F 28 B5 20 01 00 00     movaps xmm6,[rbp+120h]
0x03892752: 0F 28 BD 30 01 00 00     movaps xmm7,[rbp+130h]
0x03892759: 44 0F 28 85 40 01 00 00  movaps xmm8,[rbp+140h]
0x03892761: 44 0F 28 8D 50 01 00 00  movaps xmm9,[rbp+150h]
0x03892769: 44 0F 28 95 60 01 00 00  movaps xmm10,[rbp+160h]
0x03892771: 44 0F 28 9D 70 01 00 00  movaps xmm11,[rbp+170h]
0x03892779: 44 0F 28 A5 80 01 00 00  movaps xmm12,[rbp+180h]
0x03892781: 44 0F 28 AD 90 01 00 00  movaps xmm13,[rbp+190h]
0x03892789: 44 0F 28 B5 A0 01 00 00  movaps xmm14,[rbp+1A0h]
0x03892791: 44 0F 28 BD B0 01 00 00  movaps xmm15,[rbp+1B0h]
0x03892799: 48 81 C4 48 02 00 00     add rsp,248h
0x038927A0: 5B                       pop rbx
0x038927A1: 5F                       pop rdi
0x038927A2: 5E                       pop rsi
0x038927A3: 41 5C                    pop r12
0x038927A5: 41 5D                    pop r13
0x038927A7: 41 5E                    pop r14
0x038927A9: 41 5F                    pop r15
0x038927AB: 5D                       pop rbp
0x038927AC: C3                       ret
0x038927AD: 48 8B 03                 mov rax,[rbx]
0x038927B0: 48 63 48 04              movsxd rcx,[rax+4]
0x038927B4: 48 01 D9                 add rcx,rbx
0x038927B7: B2 01                    mov dl,1
0x038927B9: E8 02 10 71 FD           call 0000000180FA37C0h

### 函数 0x03B356C0 (end 0x03B3B5B1, score 3421)
why=['course switch'] stats={"course_cmp": 79, "course_distinct": 15, "jumptable": 0, "float_instr": 0, "age_cmp": 0, "ca_pa_cmp": 0, "calls": 342, "n_insn": 5907}
0x03B356C0: 55                       push rbp
0x03B356C1: 41 57                    push r15
0x03B356C3: 41 56                    push r14
0x03B356C5: 41 55                    push r13
0x03B356C7: 41 54                    push r12
0x03B356C9: 56                       push rsi
0x03B356CA: 57                       push rdi
0x03B356CB: 53                       push rbx
0x03B356CC: 48 83 EC 28              sub rsp,28h
0x03B356D0: 48 8D 6C 24 20           lea rbp,[rsp+20h]
0x03B356D5: 48 C7 45 00 FE FF FF FF  mov qword ptr [rbp],0FFFFFFFFFFFFFFFEh
0x03B356DD: 4C 89 C6                 mov rsi,r8
0x03B356E0: 8B 02                    mov eax,[rdx]
0x03B356E2: 41 89 C0                 mov r8d,eax
0x03B356E5: 41 C1 F8 18              sar r8d,18h
0x03B356E9: 41 83 F8 19              cmp r8d,19h
0x03B356ED: 0F 87 28 5A 00 00        ja 0000000183B3B11Bh
0x03B356F3: 8B 7D 70                 mov edi,[rbp+70h]
0x03B356F6: 4C 8D 15 87 A2 55 01     lea r10,[18508F984h] ; [rip]=0x0508F984
0x03B356FD: 4F 63 04 82              movsxd r8,[r10+r8*4]
0x03B35701: 4D 01 D0                 add r8,r10
0x03B35704: 41 FF E0                 jmp r8
0x03B35707: 48 89 D1                 mov rcx,rdx
0x03B3570A: E8 01 65 26 FD           call 0000000180D9BC10h
0x03B3570F: 48 85 C0                 test rax,rax
0x03B35712: 74 09                    je short 0000000183B3571Dh
0x03B35714: 48 8B 10                 mov rdx,[rax]
0x03B35717: 48 89 C1                 mov rcx,rax
0x03B3571A: FF 52 38                 call qword ptr [rdx+38h]
0x03B3571D: 48 89 F1                 mov rcx,rsi
0x03B35720: BA C8 00 00 00           mov edx,0C8h
0x03B35725: E8 76 A9 00 00           call 0000000183B400A0h
0x03B3572A: 48 89 F1                 mov rcx,rsi
0x03B3572D: BA C9 00 00 00           mov edx,0C9h
0x03B35732: E8 69 A9 00 00           call 0000000183B400A0h
0x03B35737: 48 89 F1                 mov rcx,rsi
0x03B3573A: BA CA 00 00 00           mov edx,0CAh
0x03B3573F: E8 5C A9 00 00           call 0000000183B400A0h
0x03B35744: 83 FF 02                 cmp edi,2
0x03B35747: 0F 84 CE 59 00 00        je 0000000183B3B11Bh
0x03B3574D: 48 8B 16                 mov rdx,[rsi]
0x03B35750: 4C 8B 46 08              mov r8,[rsi+8]
0x03B35754: 4C 89 C0                 mov rax,r8
0x03B35757: 48 29 D0                 sub rax,rdx
0x03B3575A: 83 FF 01                 cmp edi,1
0x03B3575D: 0F 85 1C 12 00 00        jne 0000000183B3697Fh
0x03B35763: 49 89 C1                 mov r9,rax
0x03B35766: 49 C1 F9 02              sar r9,2
0x03B3576A: 48 29 C0                 sub rax,rax
0x03B3576D: 48 83 C0 FC              add rax,0FFFFFFFFFFFFFFFCh
0x03B35771: 4D 89 CA                 mov r10,r9
0x03B35774: 66 2E 0F 1F 84 00 00 00 00 00 nop [rax+rax]
0x03B3577E: 66 90                    xchg ax,ax
0x03B35780: 49 83 EA 01              sub r10,1
0x03B35784: 72 38                    jb short 0000000183B357BEh
0x03B35786: 48 83 C0 04              add rax,4
0x03B3578A: 42 81 3C 92 C9 00 00 00  cmp dword ptr [rdx+r10*4],0C9h
0x03B35792: 75 EC                    jne short 0000000183B35780h
0x03B35794: 4A 8D 0C 92              lea rcx,[rdx+r10*4]
0x03B35798: 4A 8D 54 92 04           lea rdx,[rdx+r10*4+4]
0x03B3579D: 49 89 C0                 mov r8,rax
0x03B357A0: E8 9B 73 0A 01           call 0000000184BDCB40h
0x03B357A5: 48 8B 16                 mov rdx,[rsi]
0x03B357A8: 4C 8B 46 08              mov r8,[rsi+8]
0x03B357AC: 49 83 C0 FC              add r8,0FFFFFFFFFFFFFFFCh
0x03B357B0: 4C 89 46 08              mov [rsi+8],r8
0x03B357B4: 4D 89 C1                 mov r9,r8
0x03B357B7: 49 29 D1                 sub r9,rdx
0x03B357BA: 49 C1 F9 02              sar r9,2
0x03B357BE: 4A 8D 04 8A              lea rax,[rdx+r9*4]
0x03B357C2: 66 2E 0F 1F 84 00 00 00 00 00 nop [rax+rax]
0x03B357CC: 0F 1F 40 00              nop [rax]
0x03B357D0: 49 83 E9 01              sub r9,1
0x03B357D4: 0F 82 41 59 00 00        jb 0000000183B3B11Bh
0x03B357DA: 48 8D 48 FC              lea rcx,[rax-4]
0x03B357DE: 81 78 FC CA 00 00 00     cmp dword ptr [rax-4],0CAh
0x03B357E5: 48 89 C8                 mov rax,rcx
0x03B357E8: 75 E6                    jne short 0000000183B357D0h
0x03B357EA: E9 1B 59 00 00           jmp 0000000183B3B10Ah
0x03B357EF: 48 89 D1                 mov rcx,rdx
0x03B357F2: E8 19 64 26 FD           call 0000000180D9BC10h
0x03B357F7: 48 85 C0                 test rax,rax
0x03B357FA: 74 09                    je short 0000000183B35805h
0x03B357FC: 48 8B 10                 mov rdx,[rax]
0x03B357FF: 48 89 C1                 mov rcx,rax
0x03B35802: FF 52 38                 call qword ptr [rdx+38h]
0x03B35805: 48 89 F1                 mov rcx,rsi
0x03B35808: E8 F3 FD FF FF           call 0000000183B35600h
0x03B3580D: 83 FF 02                 cmp edi,2
0x03B35810: 0F 84 05 59 00 00        je 0000000183B3B11Bh
0x03B35816: 4C 8B 46 08              mov r8,[rsi+8]
0x03B3581A: 83 FF 01                 cmp edi,1
0x03B3581D: 0F 85 D6 0D 00 00        jne 0000000183B365F9h
0x03B35823: 48 8B 16                 mov rdx,[rsi]
0x03B35826: 4D 89 C1                 mov r9,r8
0x03B35829: 49 29 D1                 sub r9,rdx
0x03B3582C: 49 C1 F9 02              sar r9,2
0x03B35830: 48 C7 C0 FC FF FF FF     mov rax,0FFFFFFFFFFFFFFFCh
0x03B35837: 4D 89 CA                 mov r10,r9
0x03B3583A: 66 0F 1F 44 00 00        nop [rax+rax]
0x03B35840: 49 83 EA 01              sub r10,1
0x03B35844: 72 38                    jb short 0000000183B3587Eh
0x03B35846: 48 83 C0 04              add rax,4
0x03B3584A: 42 81 3C 92 21 03 00 00  cmp dword ptr [rdx+r10*4],321h
0x03B35852: 75 EC                    jne short 0000000183B35840h
0x03B35854: 4A 8D 0C 92              lea rcx,[rdx+r10*4]
0x03B35858: 4A 8D 54 92 04           lea rdx,[rdx+r10*4+4]
0x03B3585D: 49 89 C0                 mov r8,rax
0x03B35860: E8 DB 72 0A 01           call 0000000184BDCB40h
0x03B35865: 48 8B 16                 mov rdx,[rsi]
0x03B35868: 4C 8B 46 08              mov r8,[rsi+8]
0x03B3586C: 49 83 C0 FC              add r8,0FFFFFFFFFFFFFFFCh
0x03B35870: 4C 89 46 08              mov [rsi+8],r8
0x03B35874: 4D 89 C1                 mov r9,r8
0x03B35877: 49 29 D1                 sub r9,rdx
0x03B3587A: 49 C1 F9 02              sar r9,2
0x03B3587E: 4A 8D 44 8A 04           lea rax,[rdx+r9*4+4]
0x03B35883: 4D 89 CA                 mov r10,r9
0x03B35886: 66 2E 0F 1F 84 00 00 00 00 00 nop [rax+rax]
0x03B35890: 49 83 EA 01              sub r10,1

### 函数 0x038D2F70 (end 0x038DB180, score 3330)
why=['course switch', 'float dense', 'age curve'] stats={"course_cmp": 85, "course_distinct": 12, "jumptable": 0, "float_instr": 432, "age_cmp": 9, "ca_pa_cmp": 0, "calls": 188, "n_insn": 6000}
0x038D2F70: 41 57                    push r15
0x038D2F72: 41 56                    push r14
0x038D2F74: 41 55                    push r13
0x038D2F76: 41 54                    push r12
0x038D2F78: 56                       push rsi
0x038D2F79: 57                       push rdi
0x038D2F7A: 55                       push rbp
0x038D2F7B: 53                       push rbx
0x038D2F7C: 48 81 EC 18 02 00 00     sub rsp,218h
0x038D2F83: 66 44 0F 7F BC 24 00 02 00 00 movdqa [rsp+200h],xmm15
0x038D2F8D: 66 44 0F 7F B4 24 F0 01 00 00 movdqa [rsp+1F0h],xmm14
0x038D2F97: 66 44 0F 7F AC 24 E0 01 00 00 movdqa [rsp+1E0h],xmm13
0x038D2FA1: 66 44 0F 7F A4 24 D0 01 00 00 movdqa [rsp+1D0h],xmm12
0x038D2FAB: 44 0F 29 9C 24 C0 01 00 00 movaps [rsp+1C0h],xmm11
0x038D2FB4: 66 44 0F 7F 94 24 B0 01 00 00 movdqa [rsp+1B0h],xmm10
0x038D2FBE: 44 0F 29 8C 24 A0 01 00 00 movaps [rsp+1A0h],xmm9
0x038D2FC7: 66 44 0F 29 84 24 90 01 00 00 movapd [rsp+190h],xmm8
0x038D2FD1: 66 0F 29 BC 24 80 01 00 00 movapd [rsp+180h],xmm7
0x038D2FDA: 0F 29 B4 24 70 01 00 00  movaps [rsp+170h],xmm6
0x038D2FE2: 48 8B 05 57 A6 ED 01     mov rax,[1857AD640h] ; [rip]=0x057AD640
0x038D2FE9: 48 31 E0                 xor rax,rsp
0x038D2FEC: 48 89 84 24 68 01 00 00  mov [rsp+168h],rax
0x038D2FF4: 48 89 8C 24 A0 00 00 00  mov [rsp+0A0h],rcx
0x038D2FFC: 48 85 C9                 test rcx,rcx
0x038D2FFF: 74 55                    je short 00000001838D3056h
0x038D3001: 44 89 CD                 mov ebp,r9d
0x038D3004: 4C 89 C7                 mov rdi,r8
0x038D3007: 48 8B 9C 24 98 02 00 00  mov rbx,[rsp+298h]
0x038D300F: 44 0F B6 B4 24 88 02 00 00 movzx r14d,byte ptr [rsp+288h]
0x038D3018: C7 84 24 2C 01 00 00 00 00 00 00 mov dword ptr [rsp+12Ch],0
0x038D3023: 49 89 D4                 mov r12,rdx
0x038D3026: 48 85 DB                 test rbx,rbx
0x038D3029: 74 33                    je short 00000001838D305Eh
0x038D302B: 48 8B 43 08              mov rax,[rbx+8]
0x038D302F: 48 63 40 04              movsxd rax,[rax+4]
0x038D3033: 48 8D 4C 03 08           lea rcx,[rbx+rax+8]
0x038D3038: 48 8B 44 03 08           mov rax,[rbx+rax+8]
0x038D303D: FF 90 38 02 00 00        call qword ptr [rax+238h]
0x038D3043: 48 89 C1                 mov rcx,rax
0x038D3046: 48 89 DA                 mov rdx,rbx
0x038D3049: 45 31 C0                 xor r8d,r8d
0x038D304C: E8 0F 0E EE FE           call 00000001827B3E60h
0x038D3051: 41 89 C3                 mov r11d,eax
0x038D3054: EB 0B                    jmp short 00000001838D3061h
0x038D3056: 45 31 ED                 xor r13d,r13d
0x038D3059: E9 64 7A 00 00           jmp 00000001838DAAC2h
0x038D305E: 45 31 DB                 xor r11d,r11d
0x038D3061: 48 8B B4 24 90 02 00 00  mov rsi,[rsp+290h]
0x038D3069: 44 0F B6 BC 24 80 02 00 00 movzx r15d,byte ptr [rsp+280h]
0x038D3072: 41 80 FE 01              cmp r14b,1
0x038D3076: 0F 8F CF 00 00 00        jg 00000001838D314Bh
0x038D307C: 8B 46 28                 mov eax,[rsi+28h]
0x038D307F: 83 E0 01                 and eax,1
0x038D3082: 0F 85 C3 00 00 00        jne 00000001838D314Bh
0x038D3088: 49 8B 44 24 18           mov rax,[r12+18h]
0x038D308D: 49 3B 44 24 20           cmp rax,[r12+20h]
0x038D3092: 0F 84 B3 00 00 00        je 00000001838D314Bh
0x038D3098: 48 8B 00                 mov rax,[rax]
0x038D309B: 48 85 C0                 test rax,rax
0x038D309E: 0F 84 A7 00 00 00        je 00000001838D314Bh
0x038D30A4: 48 8B 80 80 00 00 00     mov rax,[rax+80h]
0x038D30AB: 48 85 C0                 test rax,rax
0x038D30AE: 0F 84 97 00 00 00        je 00000001838D314Bh
0x038D30B4: 45 89 DD                 mov r13d,r11d
0x038D30B7: 48 8B 08                 mov rcx,[rax]
0x038D30BA: 48 63 51 04              movsxd rdx,[rcx+4]
0x038D30BE: 48 8D 0C 10              lea rcx,[rax+rdx]
0x038D30C2: 48 8B 04 10              mov rax,[rax+rdx]
0x038D30C6: FF 90 98 06 00 00        call qword ptr [rax+698h]
0x038D30CC: 48 85 C0                 test rax,rax
0x038D30CF: 74 5C                    je short 00000001838D312Dh
0x038D30D1: 48 8D 57 08              lea rdx,[rdi+8]
0x038D30D5: 48 8B 4F 08              mov rcx,[rdi+8]
0x038D30D9: 48 63 49 04              movsxd rcx,[rcx+4]
0x038D30DD: 48 01 D1                 add rcx,rdx
0x038D30E0: 45 89 EB                 mov r11d,r13d
0x038D30E3: 74 66                    je short 00000001838D314Bh
0x038D30E5: 48 8B 90 88 03 00 00     mov rdx,[rax+388h]
0x038D30EC: 48 8B 82 18 0B 00 00     mov rax,[rdx+0B18h]
0x038D30F3: 48 8B 92 20 0B 00 00     mov rdx,[rdx+0B20h]
0x038D30FA: 48 39 D0                 cmp rax,rdx
0x038D30FD: 74 4C                    je short 00000001838D314Bh
0x038D30FF: 4C 8B 08                 mov r9,[rax]
0x038D3102: 4D 8B 41 08              mov r8,[r9+8]
0x038D3106: 4D 8B 49 10              mov r9,[r9+10h]
0x038D310A: 4D 39 C8                 cmp r8,r9
0x038D310D: 74 13                    je short 00000001838D3122h
0x038D310F: 90                       nop
0x038D3110: 4D 8B 10                 mov r10,[r8]
0x038D3113: 49 39 4A 08              cmp [r10+8],rcx
0x038D3117: 74 1E                    je short 00000001838D3137h
0x038D3119: 49 83 C0 08              add r8,8
0x038D311D: 4D 39 C8                 cmp r8,r9
0x038D3120: 75 EE                    jne short 00000001838D3110h
0x038D3122: 48 83 C0 08              add rax,8
0x038D3126: 48 39 D0                 cmp rax,rdx
0x038D3129: 75 D4                    jne short 00000001838D30FFh
0x038D312B: EB 1E                    jmp short 00000001838D314Bh
0x038D312D: 89 E8                    mov eax,ebp
0x038D312F: 45 89 EB                 mov r11d,r13d
0x038D3132: 49 89 C5                 mov r13,rax
0x038D3135: EB 17                    jmp short 00000001838D314Eh
0x038D3137: 45 8B 6A 50              mov r13d,[r10+50h]
0x038D313B: 45 85 ED                 test r13d,r13d
0x038D313E: 0F 99 C0                 setns al
0x038D3141: 44 39 ED                 cmp ebp,r13d
0x038D3144: 0F 9F C1                 setg cl
0x038D3147: 84 C8                    test al,cl
0x038D3149: 75 03                    jne short 00000001838D314Eh
0x038D314B: 41 89 ED                 mov r13d,ebp
0x038D314E: 44 0F B6 56 2E           movzx r10d,byte ptr [rsi+2Eh]
0x038D3153: 48 8B 47 08              mov rax,[rdi+8]
0x038D3157: 48 63 40 04              movsxd rax,[rax+4]
0x038D315B: 48 8D 54 07 08           lea rdx,[rdi+rax+8]
0x038D3160: 48 8B AC 24 A0 00 00 00  mov rbp,[rsp+0A0h]
0x038D3168: 0F B6 45 54              movzx eax,byte ptr [rbp+54h]
0x038D316C: 8B 4E 28                 mov ecx,[rsi+28h]
0x038D316F: 4C 8B 45 10              mov r8,[rbp+10h]
0x038D3173: 44 0F B6 4D 26           movzx r9d,byte ptr [rbp+26h]
0x038D3178: 88 44 24 70              mov [rsp+70h],al

